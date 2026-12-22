#!/usr/bin/env python3
"""Validate expected page counts and representative searchable PDF text."""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path


def command_output(*command: str) -> str:
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    return result.stdout


def validate_pdf(path: Path, expected_pages: int, phrases: tuple[str, ...]) -> list[str]:
    errors: list[str] = []
    if not path.is_file() or path.stat().st_size == 0:
        return [f"{path}: PDF is missing or empty"]

    metadata = command_output("pdfinfo", str(path))
    match = re.search(r"^Pages:\s+(\d+)\s*$", metadata, re.MULTILINE)
    if match is None:
        errors.append(f"{path}: unable to read page count")
    elif int(match.group(1)) != expected_pages:
        errors.append(f"{path}: expected {expected_pages} pages, found {match.group(1)}")

    extracted = command_output("pdftotext", "-enc", "UTF-8", str(path), "-")
    for phrase in phrases:
        if phrase not in extracted:
            errors.append(f"{path}: required text not found: {phrase!r}")
    return errors


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: validate-pdfs.py MAIN.pdf ACUPUNCTURE.pdf", file=sys.stderr)
        return 2
    main_pages = int(os.environ.get("YHCT_MAIN_EXPECTED_PAGES", "79"))
    acupuncture_pages = int(os.environ.get("YHCT_ACUPUNCTURE_EXPECTED_PAGES", "561"))
    checks = (
        (Path(sys.argv[1]), main_pages, ("KỸ THUẬT THỰC HÀNH", "Lời cảm ơn", "Mục lục")),
        (Path(sys.argv[2]), acupuncture_pages, ("HỆ THỐNG HUYỆT", "Kinh Thủ Dương Minh Đại Trường", "Thương Dương")),
    )
    errors = [
        error for path, pages, phrases in checks
        for error in validate_pdf(path, pages, phrases)
    ]
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(
        "PDF regression validation passed: "
        f"main={main_pages} pages; acupuncture={acupuncture_pages} pages; "
        "representative text present."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
