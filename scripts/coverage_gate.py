"""Coverage gate for NFR-13 / TC-13: fail when business-rule line coverage is below the minimum.

Reads a Cobertura coverage.xml produced by pytest-cov (measured on app/services and
app/domain only, see src/backend/pyproject.toml). Only LINE coverage is gated; branch
coverage is reported for the PA5 report. When no business-rule lines exist yet, the gate
passes with a notice instead of failing an empty package.

Usage: python scripts/coverage_gate.py coverage.xml --min 70
"""

import argparse
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    parser.add_argument("--min", type=float, default=70.0, dest="minimum")
    args = parser.parse_args()

    root = ET.parse(args.report).getroot()  # noqa: S314
    lines_valid = int(root.get("lines-valid", "0"))
    lines_covered = int(root.get("lines-covered", "0"))
    branches_valid = int(root.get("branches-valid", "0"))
    branches_covered = int(root.get("branches-covered", "0"))

    if lines_valid == 0:
        message = "No business-rule lines to measure yet; coverage gate skipped."
        print(f"::notice title=Coverage gate::{message}")
        summary = f"### Coverage (NFR-13)\n\n{message}\n"
        passed = True
    else:
        line_pct = 100.0 * lines_covered / lines_valid
        branch_pct = 100.0 * branches_covered / branches_valid if branches_valid else 100.0
        passed = line_pct >= args.minimum
        verdict = "passed" if passed else "FAILED"
        summary = (
            "### Coverage of business-rule modules (NFR-13)\n\n"
            "| Metric | Covered | Total | % |\n|---|---|---|---|\n"
            f"| Lines | {lines_covered} | {lines_valid} | **{line_pct:.1f}%** |\n"
            f"| Branches | {branches_covered} | {branches_valid} | {branch_pct:.1f}% |\n\n"
            f"Gate: line coverage ≥ {args.minimum:.0f}% — **{verdict}**\n"
        )
        print(f"Line coverage {line_pct:.1f}% (minimum {args.minimum:.0f}%): {verdict}")
        if not passed:
            print(
                f"::error title=Coverage gate::Line coverage {line_pct:.1f}% is below "
                f"{args.minimum:.0f}% (NFR-13)."
            )

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as handle:
            handle.write(summary)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
