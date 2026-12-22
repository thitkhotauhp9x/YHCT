from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.validate_pdfs import validate_pdf


class ValidatePdfTests(unittest.TestCase):
    def test_page_count_is_not_a_validation_condition(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            pdf = Path(directory) / "document.pdf"
            pdf.write_bytes(b"%PDF-test")
            with patch(
                "scripts.validate_pdfs.command_output",
                side_effect=["Pages: 79", "required heading"],
            ):
                self.assertEqual(validate_pdf(pdf, ("required heading",)), [])

    def test_invalid_pdf_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            pdf = Path(directory) / "document.pdf"
            pdf.write_bytes(b"not a PDF")
            error = subprocess.CalledProcessError(1, ["pdfinfo"], stderr="Syntax Error")
            with patch("scripts.validate_pdfs.command_output", side_effect=error):
                errors = validate_pdf(pdf, ("required heading",))
            self.assertTrue(any("invalid or unreadable PDF" in item for item in errors))


if __name__ == "__main__":
    unittest.main()
