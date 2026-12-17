"""CLI: python run_integrity_check.py --input_dir ./dataset --output_dir ./reports"""
import argparse
import logging
from pathlib import Path

from src.pipeline import analyze_folder
from src.reporter import write_reports


def main() -> None:
    ap = argparse.ArgumentParser(description="Submission integrity checker")
    ap.add_argument("--input_dir", required=True, type=Path)
    ap.add_argument("--output_dir", required=True, type=Path)
    ap.add_argument("--kb_dir", type=Path, default=Path("reference_kb"))
    args = ap.parse_args()

    logging.basicConfig(level=logging.WARNING,
                        format="%(levelname)s | %(message)s")
    if not args.input_dir.is_dir():
        raise SystemExit(f"Input folder not found: {args.input_dir}")

    rows = analyze_folder(args.input_dir, args.kb_dir)
    write_reports(rows, args.output_dir)

    print(f"\n{'Document':28} {'Risk':8} {'Peer%':>6} {'Ext%':>6} {'AI%':>6}")
    print("-" * 60)
    for r in rows:
        print(f"{r['file']:28} {r['risk']:8} {r['peer_pct']:6} "
              f"{r['external_pct']:6} {str(r['ai_pct']):>6}")
    print(f"\nReports written to {args.output_dir.resolve()}")


if __name__ == "__main__":
    main()