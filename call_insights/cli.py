"""Command line.

  python insights.py                     demo: example extractions, no API key needed
  python insights.py --live              extract with Claude (needs ANTHROPIC_API_KEY)
  python insights.py eval                score extractions against the hand labels
"""
import argparse
import json
import sys
from pathlib import Path

from .evals import evaluate, to_markdown
from .extract import DEFAULT_MODEL, ClaudeExtractor, SavedExtractor, extract_all, load_calls
from .report import write_html
from .rollup import build_deals

ROOT = Path(__file__).resolve().parent.parent
EX = ROOT / "examples"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Turn sales call transcripts into deal insights.")
    p.add_argument("command", nargs="?", choices=["report", "eval"], default="report")
    p.add_argument("--transcripts", default=str(EX / "transcripts"), help="Folder of .txt transcripts")
    p.add_argument("--extractions", default=str(EX / "extractions"), help="Folder of saved extractions (demo and eval)")
    p.add_argument("--labels", default=str(EX / "labels"), help="Folder of hand labels (eval)")
    p.add_argument("--live", action="store_true", help="Extract with Claude instead of using saved extractions")
    p.add_argument("--model", default=DEFAULT_MODEL, help=f"Claude model for --live (default {DEFAULT_MODEL})")
    p.add_argument("--save-extractions", help="With --live: folder to save the new extractions to")
    p.add_argument("--out", default="output", help="Folder for report.html / eval.md")
    args = p.parse_args(argv)

    calls = load_calls(Path(args.transcripts))
    if not calls:
        print(f"No transcripts found in {args.transcripts}", file=sys.stderr)
        return 1
    if args.live:
        extractor, source = ClaudeExtractor(model=args.model), f"live extraction with {args.model}"
    else:
        extractor, source = SavedExtractor(Path(args.extractions)), "example extractions (illustrative, not model output)"
    try:
        extractions = extract_all(calls, extractor, Path(args.save_extractions) if args.save_extractions else None)
    except (FileNotFoundError, ValueError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.command == "eval":
        res = evaluate(extractions, Path(args.labels))
        md = to_markdown(res, source)
        (out / "eval.md").write_text(md, encoding="utf-8")
        (out / "eval.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
        print(md)
        return 0

    deals = build_deals(calls, extractions)
    path = write_html(deals, out, source)
    print(f"{len(calls)} calls, {len(deals)} deals ({source})")
    for d in deals:
        risks = d.risks()
        print(f"  {d.name:<20} {d.status:<17} MEDDPICC {' -> '.join(map(str, d.totals()))}/24"
              f"{'  | ' + risks[0] + (f' (+{len(risks) - 1} more)' if len(risks) > 1 else '') if risks else ''}")
    print(f"\nOpen {path}")
    return 0
