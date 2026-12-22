"""Run with:  python -m unittest discover tests   (no API key needed: the Claude client is faked)"""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from call_insights.cli import main
from call_insights.evals import evaluate, score_call
from call_insights.extract import TOOL_NAME, ClaudeExtractor, SavedExtractor, build_request, extract_all, load_calls, parse_transcript
from call_insights.rollup import build_deals, themes
from call_insights.schema import ELEMENTS, normalise_competitor, validate

EX = Path(__file__).resolve().parent.parent / "examples"
GOOD = json.loads((EX / "extractions" / "northwind-2.json").read_text())


class FakeClient:
    """Stands in for anthropic.Anthropic(): returns queued tool_use payloads and records requests."""
    def __init__(self, payloads):
        self.payloads, self.requests = list(payloads), []
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **req):
        self.requests.append(req)
        data = self.payloads.pop(0)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text="ok"), SimpleNamespace(type="tool_use", name=TOOL_NAME, input=data)])


class TestSchema(unittest.TestCase):
    def test_example_extractions_are_valid(self):
        for p in (EX / "extractions").glob("*.json"):
            self.assertEqual(validate(json.loads(p.read_text())), [], p.name)

    def test_validator_catches_bad_values(self):
        bad = copy.deepcopy(GOOD)
        bad["meddpicc"]["champion"]["score"] = 5
        bad["objections"].append({"category": "vibes", "quote": "x"})
        bad["buyer_sentiment"] = "meh"
        errs = " ".join(validate(bad))
        self.assertIn("champion", errs)
        self.assertIn("vibes", errs)
        self.assertIn("buyer_sentiment", errs)

    def test_competitor_normalisation(self):
        self.assertEqual(normalise_competitor("ClickHouse (build in-house)"), "build in-house")
        self.assertEqual(normalise_competitor("status quo (keep tuning)"), "status quo")
        self.assertEqual(normalise_competitor(" Databricks "), "databricks")


class TestExtraction(unittest.TestCase):
    def setUp(self):
        self.call = parse_transcript(EX / "transcripts" / "northwind-2.txt")

    def test_parse_header(self):
        self.assertEqual((self.call.id, self.call.deal, self.call.date), ("northwind-2", "Northwind Payments", "2026-11-03"))

    def test_request_forces_the_tool(self):
        req = build_request(self.call, "test-model")
        self.assertEqual(req["model"], "test-model")
        self.assertEqual(req["tool_choice"], {"type": "tool", "name": TOOL_NAME})
        self.assertEqual(req["tools"][0]["input_schema"]["required"][1], "meddpicc")
        self.assertIn("Arjun", req["messages"][0]["content"])

    def test_live_extractor_with_fake_client(self):
        client = FakeClient([GOOD])
        out = ClaudeExtractor(client=client, model="m").extract(self.call)
        self.assertEqual(out["meddpicc"]["economic_buyer"]["score"], 3)
        self.assertEqual(len(client.requests), 1)

    def test_retries_once_on_invalid_output_then_fails(self):
        bad = copy.deepcopy(GOOD); bad["meddpicc"]["metrics"]["score"] = 9
        self.assertEqual(ClaudeExtractor(client=FakeClient([bad, GOOD]), retries=1).extract(self.call)["summary"], GOOD["summary"])
        with self.assertRaises(ValueError):
            ClaudeExtractor(client=FakeClient([bad, bad]), retries=1).extract(self.call)


class TestRollupAndEval(unittest.TestCase):
    def setUp(self):
        self.calls = load_calls(EX / "transcripts")
        self.x = extract_all(self.calls, SavedExtractor(EX / "extractions"))
        self.deals = {d.name: d for d in build_deals(self.calls, self.x)}

    def test_deals_are_built_in_date_order(self):
        self.assertEqual([c.id for c in self.deals["Northwind Payments"].calls], ["northwind-1", "northwind-2"])
        self.assertEqual(self.deals["Northwind Payments"].totals(), [11, 21])

    def test_risk_rules(self):
        bp = self.deals["Bluepeak Lending"].risks()
        self.assertTrue(any("economic buyer" in r for r in bp))
        self.assertTrue(any("agreed date" in r for r in bp))
        self.assertEqual(self.deals["Northwind Payments"].risks(), [])
        self.assertEqual(self.deals["Northwind Payments"].status, "Strong")

    def test_themes_count_competitors_once_per_deal(self):
        t = themes(list(self.deals.values()))
        self.assertEqual(t["competitors"]["vertexa"], 1)
        self.assertEqual(t["objections"]["timing"], 3)

    def test_eval_metrics(self):
        gold = json.loads((EX / "labels" / "northwind-1.json").read_text())
        r = score_call(self.x["northwind-1"], gold)
        self.assertAlmostEqual(r["meddpicc_exact"], 7 / 8)
        self.assertEqual(r["competitors"]["f1"], 1.0)
        self.assertEqual(r["misses"], ["champion: got 2, expected 1"])
        res = evaluate(self.x, EX / "labels")
        self.assertEqual(res["calls"], 5)
        self.assertAlmostEqual(res["meddpicc_within_1"], 1.0)

    def test_perfect_extraction_scores_100(self):
        gold = json.loads((EX / "labels" / "kestrel-1.json").read_text())
        x = copy.deepcopy(self.x["kestrel-1"])
        for e in ELEMENTS:
            x["meddpicc"][e]["score"] = gold["meddpicc"][e]
        self.assertEqual(score_call(x, gold)["meddpicc_exact"], 1.0)


class TestCli(unittest.TestCase):
    def test_report_and_eval(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(main(["--out", tmp]), 0)
            self.assertIn("Bluepeak Lending", (Path(tmp) / "report.html").read_text())
            self.assertEqual(main(["eval", "--out", tmp]), 0)
            self.assertIn("exact match", (Path(tmp) / "eval.md").read_text())


if __name__ == "__main__":
    unittest.main()
