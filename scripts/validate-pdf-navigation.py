#!/usr/bin/env python3
"""Validate PDF outlines and internal GoTo link annotations."""
from __future__ import annotations

import sys
from pathlib import Path

from pypdf import PdfReader
from pypdf.generic import ArrayObject, NameObject, TextStringObject
from pypdf.generic import Destination


def flatten_outline(items: list[object]) -> list[object]:
    flattened: list[object] = []
    for item in items:
        if isinstance(item, list):
            flattened.extend(flatten_outline(item))
        else:
            flattened.append(item)
    return flattened


def resolve_destination(reader: PdfReader, destination: object) -> int:
    if isinstance(destination, (NameObject, TextStringObject, str)):
        key = str(destination).lstrip("/")
        named = reader.named_destinations.get(key)
        if named is None:
            raise ValueError(f"unresolved named destination: {key}")
        destination = named
    elif isinstance(destination, ArrayObject):
        if len(destination) < 2:
            raise ValueError("malformed internal destination array")
        destination = Destination("", destination[0], destination[1], *destination[2:])

    page_number = reader.get_destination_page_number(destination)
    if page_number is None or not 0 <= page_number < len(reader.pages):
        raise ValueError(f"destination resolves to invalid page: {page_number}")
    return page_number


def validate(path: Path) -> list[str]:
    errors: list[str] = []
    try:
        reader = PdfReader(str(path), strict=True)
        if reader.is_encrypted:
            raise ValueError("PDF is encrypted")

        outlines = flatten_outline(reader.outline)
        if not outlines:
            errors.append(f"{path}: no PDF bookmarks/outlines found")

        internal_links = 0
        invalid_links: list[str] = []
        for page_index, page in enumerate(reader.pages):
            for annotation in page.get("/Annots", []):
                annot = annotation.get_object()
                if annot.get("/Subtype") != "/Link":
                    continue

                destination = annot.get("/Dest")
                action = annot.get("/A")
                if destination is None and action is not None:
                    action = action.get_object()
                    if action.get("/S") == "/GoTo":
                        destination = action.get("/D")

                if destination is None:
                    continue
                internal_links += 1
                try:
                    resolve_destination(reader, destination)
                except (TypeError, ValueError, KeyError, IndexError) as exc:
                    invalid_links.append(f"page {page_index + 1}: {exc}")

        if internal_links == 0:
            errors.append(f"{path}: no internal GoTo link annotations found")
        if invalid_links:
            errors.extend(f"{path}: invalid internal link: {item}" for item in invalid_links)

        if not errors:
            print(
                f"PASS: {path}: {len(outlines)} bookmarks; "
                f"{internal_links} valid internal links; {len(reader.pages)} pages"
            )
    except Exception as exc:  # PDF parser errors should fail validation.
        errors.append(f"{path}: PDF navigation validation failed: {exc}")
    return errors


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: validate-pdf-navigation.py MAIN.pdf ACUPUNCTURE.pdf", file=sys.stderr)
        return 2

    errors = [error for argument in sys.argv[1:] for error in validate(Path(argument))]
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
