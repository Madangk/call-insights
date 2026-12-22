"""Evaluation harness: compare extractions with hand-labelled answers, field by field.

Labels live in examples/labels/<call>.json:
  {"meddpicc": {"metrics": 2, ...}, "competitors": [...], "objection_categories": [...],
   "has_dated_next_step": true, "buyer_sentiment": "positive"}
"""
import json
from pathlib import Path
from typing import Dict, List, Set

from .schema import ELEMENTS, normalise_competitor


def _prf(pred: Set[str], gold: Set[str]) -> Dict[str, float]:
    tp = len(pred & gold)
    p = tp / len(pred) if pred else (1.0 if not gold else 0.0)
    r = tp / len(gold) if gold else 1.0
    f = 2 * p * r / (p + r) if (p + r) else 0.0
    return {"precision": p, "recall": r, "f1": f}


def score_call(x: Dict, gold: Dict) -> Dict:
    exact = sum(x["meddpicc"][e]["score"] == gold["meddpicc"][e] for e in ELEMENTS)
    within1 = sum(abs(x["meddpicc"][e]["score"] - gold["meddpicc"][e]) <= 1 for e in ELEMENTS)
    misses = [f"{e}: got {x['meddpicc'][e]['score']}, expected {gold['meddpicc'][e]}"
              for e in ELEMENTS if x["meddpicc"][e]["score"] != gold["meddpicc"][e]]
    comp = _prf({normalise_competitor(c) for c in x["competitors"]}, {normalise_competitor(c) for c in gold["competitors"]})
    objs = _prf({o["category"] for o in x["objections"]}, set(gold["objection_categories"]))
    return {
        "meddpicc_exact": exact / len(ELEMENTS),
        "meddpicc_within_1": within1 / len(ELEMENTS),
        "competitors": comp, "objections": objs,
        "dated_next_step": any(n.get("due") for n in x["next_steps"]) == gold["has_dated_next_step"],
        "sentiment": x["buyer_sentiment"] == gold["buyer_sentiment"],
        "misses": misses,
    }


def evaluate(extractions: Dict[str, Dict], labels_dir: Path) -> Dict:
    per_call = {}
    for path in sorted(Path(labels_dir).glob("*.json")):
        cid = path.stem
        if cid in extractions:
            per_call[cid] = score_call(extractions[cid], json.loads(path.read_text(encoding="utf-8")))
    n = len(per_call) or 1
    avg = lambda f: sum(f(r) for r in per_call.values()) / n
    return {
        "calls": len(per_call),
        "meddpicc_exact": avg(lambda r: r["meddpicc_exact"]),
        "meddpicc_within_1": avg(lambda r: r["meddpicc_within_1"]),
        "competitor_f1": avg(lambda r: r["competitors"]["f1"]),
        "objection_f1": avg(lambda r: r["objections"]["f1"]),
        "dated_next_step_accuracy": avg(lambda r: float(r["dated_next_step"])),
        "sentiment_accuracy": avg(lambda r: float(r["sentiment"])),
        "per_call": per_call,
    }


def to_markdown(res: Dict, source: str) -> str:
    lines = [f"# Extraction evaluation", "", f"Source: {source} · {res['calls']} labelled calls", "",
             "| Metric | Score |", "|---|---|",
             f"| MEDDPICC scores, exact match | {res['meddpicc_exact']:.0%} |",
             f"| MEDDPICC scores, within 1 point | {res['meddpicc_within_1']:.0%} |",
             f"| Competitors, F1 | {res['competitor_f1']:.2f} |",
             f"| Objection categories, F1 | {res['objection_f1']:.2f} |",
             f"| Dated next step detected | {res['dated_next_step_accuracy']:.0%} |",
             f"| Buyer sentiment | {res['sentiment_accuracy']:.0%} |", "", "## Disagreements", ""]
    any_miss = False
    for cid, r in res["per_call"].items():
        for m in r["misses"]:
            lines.append(f"- `{cid}` {m}")
            any_miss = True
    if not any_miss:
        lines.append("None.")
    return "\n".join(lines) + "\n"
