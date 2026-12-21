"""Unit tests for the ICC image normalization helpers."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageCms

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "normalize-icc-images.py"
SPEC = importlib.util.spec_from_file_location("normalize_icc_images", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
normalizer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(normalizer)


class IccVersionTests(unittest.TestCase):
    def test_version_reads_major_minor_and_patch(self) -> None:
        profile = bytearray(128)
        profile[8:12] = bytes.fromhex("04321000")
        self.assertEqual(normalizer.version(bytes(profile)), (4, 3, 2))

    def test_version_rejects_truncated_header(self) -> None:
        with self.assertRaisesRegex(ValueError, "truncated"):
            normalizer.version(b"short")

    def test_unsupported_boundary(self) -> None:
        self.assertFalse(normalizer.unsupported((4, 2, 9)))
        self.assertTrue(normalizer.unsupported((4, 3, 0)))
        self.assertTrue(normalizer.unsupported((5, 0, 0)))


class NormalizeImageTests(unittest.TestCase):
    def test_normalize_preserves_dimensions_and_alpha(self) -> None:
        profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        source = Image.new("RGBA", (3, 2), (20, 40, 60, 128))
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "nested" / "image.png"
            with patch.object(normalizer, "version", return_value=(2, 1, 0)):
                normalizer.normalize(source, target, profile, profile)
            with Image.open(target) as result:
                result.load()
                self.assertEqual(result.size, (3, 2))
                self.assertEqual(result.mode, "RGBA")
                self.assertEqual(result.getchannel("A").getextrema(), (128, 128))
                self.assertTrue(result.info.get("icc_profile"))


if __name__ == "__main__":
    unittest.main()
