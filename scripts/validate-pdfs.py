#!/usr/bin/env python3
"""Validate PDF integrity and representative searchable text."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def command_output(*command: str) -> str:
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    return result.stdout


def validate_pdf(path: Path, phrases: tuple[str, ...]) -> list[str]:
    errors: list[str] = []
    if not path.is_file() or path.stat().st_size == 0:
        return [f"{path}: PDF is missing or empty"]

    try:
        command_output("pdfinfo", str(path))
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or "").strip()
        errors.append(f"{path}: invalid or unreadable PDF" + (f": {detail}" if detail else ""))
        return errors

    try:
        extracted = command_output("pdftotext", "-enc", "UTF-8", str(path), "-")
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or "").strip()
        errors.append(f"{path}: text extraction failed" + (f": {detail}" if detail else ""))
        return errors

    for phrase in phrases:
        if phrase not in extracted:
            errors.append(f"{path}: required text not found: {phrase!r}")
    return errors


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: validate-pdfs.py MAIN.pdf ACUPUNCTURE.pdf", file=sys.stderr)
        return 2

    checks = (
        (Path(sys.argv[1]), ("KỸ THUẬT THỰC HÀNH", "Lời cảm ơn", "Mục lục")),
        (Path(sys.argv[2]), ("HỆ THỐNG HUYỆT", "Kinh Thủ Dương Minh Đại Trường", "Thương Dương")),
    )
    errors = [
        error for path, phrases in checks
        for error in validate_pdf(path, phrases)
    ]
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    print("PDF validation passed: both files are valid and representative text is present.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
