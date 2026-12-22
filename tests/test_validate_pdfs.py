from __future__ import annotations

import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

VALIDATOR_PATH = Path(__file__).parents[1] / "scripts" / "validate-pdfs.py"
SPEC = importlib.util.spec_from_file_location("validate_pdfs", VALIDATOR_PATH)
assert SPEC is not None and SPEC.loader is not None
VALIDATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VALIDATOR)


class ValidatePdfTests(unittest.TestCase):
    def test_page_count_is_not_a_validation_condition(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            pdf = Path(directory) / "document.pdf"
            pdf.write_bytes(b"%PDF-test")
            with patch.object(
                VALIDATOR,
                "command_output",
                side_effect=["Pages: 79", "required heading"],
            ):
                self.assertEqual(VALIDATOR.validate_pdf(pdf, ("required heading",)), [])

    def test_invalid_pdf_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            pdf = Path(directory) / "document.pdf"
            pdf.write_bytes(b"not a PDF")
            error = subprocess.CalledProcessError(1, ["pdfinfo"], stderr="Syntax Error")
            with patch.object(VALIDATOR, "command_output", side_effect=error):
                errors = VALIDATOR.validate_pdf(pdf, ("required heading",))
            self.assertTrue(any("invalid or unreadable PDF" in item for item in errors))


if __name__ == "__main__":
    unittest.main()
