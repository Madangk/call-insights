"""Runs the real Anthropic SDK against a mocked HTTP layer (no network, no key). Skipped if the SDK isn't installed."""
import json
import unittest
from pathlib import Path

try:
    import anthropic
    try:  # anthropic 2.x ships its own HTTP library; 0.x/1.x use httpx
        import httpx2 as httpx
    except ImportError:
        import httpx
except ImportError:
    anthropic = None

from call_insights.extract import TOOL_NAME, ClaudeExtractor, parse_transcript

EX = Path(__file__).resolve().parent.parent / "examples"


@unittest.skipIf(anthropic is None, "anthropic SDK not installed")
class TestSdkIntegration(unittest.TestCase):
    def test_round_trip_through_the_sdk(self):
        payload = json.loads((EX / "extractions" / "kestrel-1.json").read_text())
        seen = {}

        def handler(request: "httpx.Request") -> "httpx.Response":
            seen["url"] = str(request.url)
            seen["body"] = json.loads(request.content)
            return httpx.Response(200, json={
                "id": "msg_test", "type": "message", "role": "assistant", "model": seen["body"]["model"],
                "content": [{"type": "tool_use", "id": "toolu_test", "name": TOOL_NAME, "input": payload}],
                "stop_reason": "tool_use", "stop_sequence": None,
                "usage": {"input_tokens": 10, "output_tokens": 10}})

        client = anthropic.Anthropic(api_key="test-key", http_client=httpx.Client(transport=httpx.MockTransport(handler)))
        out = ClaudeExtractor(client=client, model="test-model").extract(parse_transcript(EX / "transcripts" / "kestrel-1.txt"))
        self.assertTrue(seen["url"].endswith("/v1/messages"))
        self.assertEqual(seen["body"]["tool_choice"], {"type": "tool", "name": TOOL_NAME})
        self.assertEqual(out["competitors"], payload["competitors"])


if __name__ == "__main__":
    unittest.main()
