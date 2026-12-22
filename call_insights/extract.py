"""Read transcripts and extract insights, either live with Claude or from saved example extractions."""
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from .schema import EXTRACTION_SCHEMA, validate

DEFAULT_MODEL = os.environ.get("CALL_INSIGHTS_MODEL", "claude-sonnet-5-5")
TOOL_NAME = "record_call_insights"

SYSTEM_PROMPT = """You are a sales manager reviewing an enterprise B2B sales call.
Extract what the transcript actually shows. Do not infer facts that are not there.
Score each MEDDPICC element from 0 to 3:
0 = not discussed; 1 = assumed by the seller or only hinted at; 2 = stated by one buyer contact;
3 = confirmed and agreed by the buying group (for example the economic buyer in the room agreeing).
Evidence should be a short quote or close paraphrase. Record competitors by name, and use
"status quo" or "build in-house" when the buyer describes those as the alternative.
Only give a next step a due date if a date was actually agreed."""


@dataclass
class Call:
    id: str
    deal: str
    date: str
    attendees: str
    text: str


def parse_transcript(path: Path) -> Call:
    raw = Path(path).read_text(encoding="utf-8")
    head = dict(re.findall(r"^(CALL|DEAL|DATE|ATTENDEES):\s*(.+)$", raw, flags=re.M))
    if "CALL" not in head or "DEAL" not in head:
        raise ValueError(f"{Path(path).name}: transcript needs CALL: and DEAL: header lines")
    return Call(head["CALL"].strip(), head["DEAL"].strip(), head.get("DATE", "").strip(), head.get("ATTENDEES", "").strip(), raw)


def load_calls(folder: Path) -> List[Call]:
    calls = [parse_transcript(p) for p in sorted(Path(folder).glob("*.txt"))]
    return sorted(calls, key=lambda c: (c.deal, c.date, c.id))


def build_request(call: Call, model: str = DEFAULT_MODEL) -> Dict[str, Any]:
    """The exact Messages API request. Tool use with a forced tool choice makes Claude return schema-shaped JSON."""
    return {
        "model": model,
        "max_tokens": 2000,
        "system": SYSTEM_PROMPT,
        "tools": [{"name": TOOL_NAME, "description": "Record the structured insights from one sales call.",
                   "input_schema": EXTRACTION_SCHEMA}],
        "tool_choice": {"type": "tool", "name": TOOL_NAME},
        "messages": [{"role": "user", "content": f"Transcript:\n\n{call.text}"}],
    }


class ClaudeExtractor:
    """Live extraction through the Anthropic API. Needs `pip install anthropic` and ANTHROPIC_API_KEY."""

    def __init__(self, client=None, model: str = DEFAULT_MODEL, retries: int = 1):
        if client is None:
            import anthropic  # imported here so the offline demo needs no packages
            client = anthropic.Anthropic()
        self.client, self.model, self.retries = client, model, retries

    def extract(self, call: Call) -> Dict[str, Any]:
        last_errors: List[str] = []
        for _ in range(self.retries + 1):
            resp = self.client.messages.create(**build_request(call, self.model))
            block = next((b for b in resp.content if getattr(b, "type", None) == "tool_use"), None)
            if block is None:
                last_errors = ["model did not call the tool"]
                continue
            data = dict(block.input)
            last_errors = validate(data)
            if not last_errors:
                return data
        raise ValueError(f"{call.id}: extraction failed validation: {'; '.join(last_errors)}")


class SavedExtractor:
    """Offline mode: reads example extractions saved as JSON (one file per call id)."""

    def __init__(self, folder: Path):
        self.folder = Path(folder)

    def extract(self, call: Call) -> Dict[str, Any]:
        path = self.folder / f"{call.id}.json"
        if not path.exists():
            raise FileNotFoundError(f"No saved extraction for {call.id} in {self.folder}")
        data = json.loads(path.read_text(encoding="utf-8"))
        errs = validate(data)
        if errs:
            raise ValueError(f"{path.name}: {'; '.join(errs)}")
        return data


def extract_all(calls: List[Call], extractor, save_to: Optional[Path] = None) -> Dict[str, Dict[str, Any]]:
    out = {}
    for c in calls:
        data = extractor.extract(c)
        out[c.id] = data
        if save_to:
            Path(save_to).mkdir(parents=True, exist_ok=True)
            (Path(save_to) / f"{c.id}.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    return out
