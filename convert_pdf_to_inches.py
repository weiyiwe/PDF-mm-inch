from __future__ import annotations

import argparse
from pathlib import Path

from pdf_inch_converter.pdf_ops import convert_pdf


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Convert CAD PDF dimension labels to inch-only labels.")
    parser.add_argument("input_pdf", help="Input PDF drawing path")
    parser.add_argument("--output", "-o", help="Output inch PDF path")
    parser.add_argument("--log", help="Output CSV conversion log path")
    parser.add_argument(
        "--source-unit",
        choices=["mm", "cm"],
        default="mm",
        help="Unit used by the source drawing numbers. Default: mm",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    result = convert_pdf(
        Path(args.input_pdf),
        output_pdf=Path(args.output) if args.output else None,
        log_path=Path(args.log) if args.log else None,
        source_unit=args.source_unit,
    )
    print(f"Output PDF: {result.output_pdf}")
    print(f"Log CSV: {result.log_path}")
    print(f"Converted labels: {result.converted_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
