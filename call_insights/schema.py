"""The structure every call is extracted into, plus a small validator (no extra dependencies)."""
from typing import Any, Dict, List

ELEMENTS = ["metrics", "economic_buyer", "decision_criteria", "decision_process",
            "paper_process", "identify_pain", "champion", "competition"]
OBJECTION_CATEGORIES = ["price", "timing", "security", "integration", "competition", "internal_priority", "other"]
SENTIMENTS = ["positive", "neutral", "negative"]
OWNERS = ["seller", "buyer", "both"]

_score = {
    "type": "object",
    "properties": {
        "score": {"type": "integer", "minimum": 0, "maximum": 3,
                  "description": "0 unknown, 1 assumed by the seller, 2 confirmed by one buyer contact, 3 confirmed and agreed by the buying group"},
        "evidence": {"type": "string", "description": "A short quote or paraphrase from the transcript. Empty if score is 0."},
    },
    "required": ["score", "evidence"],
}

# Passed to Claude as the tool's input_schema, so the model must answer in exactly this shape.
EXTRACTION_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "summary": {"type": "string", "description": "Two or three plain sentences on what happened in the call."},
        "meddpicc": {"type": "object", "properties": {e: _score for e in ELEMENTS}, "required": ELEMENTS},
        "pains": {"type": "array", "items": {"type": "string"}, "description": "Business problems the buyer stated, in their words."},
        "objections": {"type": "array", "items": {
            "type": "object",
            "properties": {"category": {"type": "string", "enum": OBJECTION_CATEGORIES}, "quote": {"type": "string"}},
            "required": ["category", "quote"]}},
        "competitors": {"type": "array", "items": {"type": "string"},
                        "description": "Named alternatives, including 'status quo' or 'build in-house' when the buyer raises them."},
        "next_steps": {"type": "array", "items": {
            "type": "object",
            "properties": {"action": {"type": "string"}, "owner": {"type": "string", "enum": OWNERS},
                           "due": {"type": ["string", "null"], "description": "YYYY-MM-DD if a date was agreed, else null"}},
            "required": ["action", "owner", "due"]}},
        "risks": {"type": "array", "items": {"type": "string"}, "description": "Things that could stop or delay the deal."},
        "buyer_sentiment": {"type": "string", "enum": SENTIMENTS},
    },
    "required": ["summary", "meddpicc", "pains", "objections", "competitors", "next_steps", "risks", "buyer_sentiment"],
}


def validate(x: Dict[str, Any]) -> List[str]:
    """Return a list of problems; empty means the extraction is usable."""
    errs = []
    for k in EXTRACTION_SCHEMA["required"]:
        if k not in x:
            errs.append(f"missing field: {k}")
    m = x.get("meddpicc", {})
    for e in ELEMENTS:
        s = m.get(e, {}).get("score") if isinstance(m.get(e), dict) else None
        if not isinstance(s, int) or not 0 <= s <= 3:
            errs.append(f"meddpicc.{e}.score must be an integer 0-3 (got {s!r})")
    for o in x.get("objections", []):
        if o.get("category") not in OBJECTION_CATEGORIES:
            errs.append(f"unknown objection category: {o.get('category')!r}")
    for n in x.get("next_steps", []):
        if n.get("owner") not in OWNERS:
            errs.append(f"unknown next-step owner: {n.get('owner')!r}")
    if x.get("buyer_sentiment") not in SENTIMENTS:
        errs.append(f"buyer_sentiment must be one of {SENTIMENTS}")
    return errs


def normalise_competitor(name: str) -> str:
    n = name.strip().lower()
    aliases = {"keep tuning": "status quo", "do nothing": "status quo", "current warehouse": "status quo",
               "build": "build in-house", "in-house": "build in-house", "diy": "build in-house"}
    for k, v in aliases.items():
        if k in n:
            return v
    return n
