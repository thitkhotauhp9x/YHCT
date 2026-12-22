#!/usr/bin/env python3
"""Lint LaTeX sources for manually numbered table titles/captions.

LaTeX owns table numbering. Authors must provide only the table title in
\caption and must not prefix headings/captions with "Bảng N".
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEX_ROOTS = (ROOT / "sections", ROOT / "symbols")
TABLE_NUMBER = re.compile(r"\bBảng\s*~?\s*\d+\s*[:.)-]?", re.IGNORECASE)
HEADING_COMMAND = re.compile(
    r"\\(?:section|subsection|subsubsection|paragraph|subparagraph|"
    r"textbf|TableHeading)\s*\{([^{}]*)\}",
    re.IGNORECASE,
)
CAPTION_ARGUMENT = re.compile(r"\bcaption\s*=\s*\{([^{}]*)\}", re.IGNORECASE)


def remove_comments(source: str) -> str:
    """Remove unescaped LaTeX comments while preserving line positions."""
    result: list[str] = []
    for line in source.splitlines():
        kept: list[str] = []
        i = 0
        while i < len(line):
            if line[i] == "%" and (i == 0 or line[i - 1] != "\\"):
                break
            kept.append(line[i])
            i += 1
        result.append("".join(kept))
    return "\n".join(result)


def main() -> int:
    files = sorted(
        path
        for root in TEX_ROOTS
        if root.exists()
        for path in root.rglob("*.tex")
    )
    errors: list[str] = []

    for path in files:
        source = remove_comments(path.read_text(encoding="utf-8"))
        for pattern, kind in (
            (HEADING_COMMAND, "heading"),
            (CAPTION_ARGUMENT, "caption"),
        ):
            for match in pattern.finditer(source):
                if TABLE_NUMBER.search(match.group(1)):
                    line = source.count("\n", 0, match.start()) + 1
                    errors.append(
                        f"{path.relative_to(ROOT)}:{line}: "
                        f"manual table number in {kind}: {match.group(1).strip()}"
                    )

    if errors:
        print("LaTeX table-numbering lint: FAIL")
        print("\n".join(errors))
        print('Remove "Bảng N" from headings/captions; let LaTeX number tables.')
        return 1

    print(
        f"LaTeX table-numbering lint: PASS "
        f"({len(files)} .tex files checked; no manual table numbers in headings/captions)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
