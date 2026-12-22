#!/usr/bin/env python3
"""Fail a PDF build when pdfTeX or xdvipdfmx reports duplicate destinations."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

PDFTEX_DUPLICATE = re.compile(
    r"pdfTeX warning \(ext\d+\): destination with the same identifier "
    r"\(name\{[^}]+\}\) has\s*(?:\r?\n\s*)?been already used, duplicate ignored",
    re.MULTILINE,
)
XDVIPDFMX_DUPLICATE = re.compile(
    r"xdvipdfmx:warning: Object @(?:page|figure)\.[^ ]+ already defined\."
)


def find_duplicate_destinations(log_text: str) -> list[str]:
    """Return actionable descriptions for duplicate destination warnings."""
    findings: list[str] = []
    for pattern in (PDFTEX_DUPLICATE, XDVIPDFMX_DUPLICATE):
        for match in pattern.finditer(log_text):
            line_number = log_text.count("\n", 0, match.start()) + 1
            message = " ".join(match.group(0).split())
            findings.append(f"line {line_number}: {message}")
    return findings


def check_logs(paths: list[Path]) -> int:
    """Print findings and return a non-zero status if any log is problematic."""
    failed = False
    for path in paths:
        if not path.is_file():
            print(f"ERROR: PDF log not found: {path}", file=sys.stderr)
            failed = True
            continue

        findings = find_duplicate_destinations(
            path.read_text(encoding="utf-8", errors="replace")
        )
        if findings:
            failed = True
            print(f"ERROR: Duplicate PDF destinations in {path}:")
            for finding in findings:
                print(f"  {finding}")
        else:
            print(f"PASS: No duplicate page/figure destinations in {path}")

    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", nargs="+", type=Path, help="LaTeX/driver log files to inspect")
    args = parser.parse_args()
    return check_logs(args.logs)


if __name__ == "__main__":
    raise SystemExit(main())
