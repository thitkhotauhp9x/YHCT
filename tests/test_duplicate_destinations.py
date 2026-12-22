"""Regression tests for duplicate PDF destination log validation."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "check_duplicate_destinations.py"
SPEC = importlib.util.spec_from_file_location("check_duplicate_destinations", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)


class DuplicateDestinationTests(unittest.TestCase):
    def test_detects_pdftex_duplicate_page_destination(self) -> None:
        log = (
            "pdfTeX warning (ext4): destination with the same identifier "
            "(name{page.1}) has\nbeen already used, duplicate ignored\n"
        )
        findings = checker.find_duplicate_destinations(log)
        self.assertEqual(len(findings), 1)
        self.assertIn("name{page.1}", findings[0])

    def test_detects_xdvipdfmx_duplicate_page_destination(self) -> None:
        log = "xdvipdfmx:warning: Object @page.1 already defined.\n"
        findings = checker.find_duplicate_destinations(log)
        self.assertEqual(len(findings), 1)
        self.assertIn("@page.1", findings[0])

    def test_detects_xdvipdfmx_duplicate_figure_destination(self) -> None:
        log = "xdvipdfmx:warning: Object @figure.12 already defined.\n"
        self.assertEqual(len(checker.find_duplicate_destinations(log)), 1)

    def test_clean_log_passes(self) -> None:
        log = "Output written on main.pdf (73 pages, 123456 bytes).\n"
        self.assertEqual(checker.find_duplicate_destinations(log), [])

    def test_unrelated_warning_does_not_fail(self) -> None:
        log = "LaTeX Warning: Label(s) may have changed. Rerun to get cross-references right.\n"
        self.assertEqual(checker.find_duplicate_destinations(log), [])


if __name__ == "__main__":
    unittest.main()
