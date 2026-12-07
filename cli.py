"""Command-line quoting.

    python cli.py "Hi, need a dry van from Dallas TX to Atlanta GA..."
    python cli.py --samples
"""

import argparse
import json

from tabi_quote.extractor import extract
from tabi_quote.messages import missing_text, notice_text
from tabi_quote.pricing import price
from tabi_quote import catalog

SAMPLE_EMAILS = [s["text"] for s in catalog.load()["sample_requests"]]


def show(email: str) -> None:
    extraction = extract(email)
    result = price(extraction)
    print("=" * 70)
    print("EMAIL:", email)
    print("\nEXTRACTED (LLM):")
    print(json.dumps(extraction.model_dump(mode="json"), indent=2, ensure_ascii=False))
    print(f"\nRESULT: {result.status.value.upper()}")
    if result.origin and result.destination:
        print(f"Lane: {result.origin.label} -> {result.destination.label}")
    for item in result.line_items:
        print(f"  {item.label:<32} ${item.amount:>8,}")
    if result.total is not None:
        print(f"  {'TOTAL':<32} ${result.total:>8,}")
    for m in result.missing:
        print(f"  MISSING: {missing_text(m)}")
    for opt in result.options:
        print(f"  Option {opt.label:<10} ${opt.total:,}")
    for n in result.notices:
        print(f"  NOTE: {notice_text(n)}")
    print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Turn a freight email into a price.")
    parser.add_argument("email", nargs="?", help="Email text")
    parser.add_argument("--samples", action="store_true", help="Run the 3 sample emails")
    args = parser.parse_args()
    if args.samples or not args.email:
        for e in SAMPLE_EMAILS:
            show(e)
    else:
        show(args.email)
