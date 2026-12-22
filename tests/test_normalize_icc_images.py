"""Unit tests for the ICC image normalization helpers."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageCms

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "normalize-icc-images.py"
SPEC = importlib.util.spec_from_file_location("normalize_icc_images", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
normalizer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(normalizer)

GHOSTSCRIPT_ICC = Path("/usr/share/color/icc/ghostscript")


def _profile(name: str) -> bytes | None:
    path = GHOSTSCRIPT_ICC / name
    return path.read_bytes() if path.is_file() else None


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

    def test_profile_color_space_signatures(self) -> None:
        for signature, expected in (
            (b"RGB ", "RGB"),
            (b"GRAY", "GRAY"),
            (b"CMYK", "CMYK"),
        ):
            profile = bytearray(128)
            profile[16:20] = signature
            self.assertEqual(normalizer.profile_color_space(bytes(profile)), expected)

    def test_profile_color_space_rejects_unknown_signature(self) -> None:
        profile = bytearray(128)
        profile[16:20] = b"Lab "
        with self.assertRaisesRegex(ValueError, "unsupported ICC profile color space"):
            normalizer.profile_color_space(bytes(profile))


class NormalizeImageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.srgb = _profile("srgb.icc")
        if self.srgb is None:
            self.srgb = ImageCms.ImageCmsProfile(
                ImageCms.createProfile("sRGB")
            ).tobytes()

    def _normalize(self, source: Image.Image, source_icc: bytes, target: Path) -> None:
        source.format = "PNG"
        normalizer.normalize(source, target, source_icc, self.srgb)

    def test_normalize_preserves_dimensions_and_alpha(self) -> None:
        source = Image.new("RGBA", (3, 2), (20, 40, 60, 128))
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "nested" / "image.png"
            self._normalize(source, self.srgb, target)
            with Image.open(target) as result:
                result.load()
                self.assertEqual(result.size, (3, 2))
                self.assertEqual(result.mode, "RGBA")
                self.assertEqual(result.getchannel("A").getextrema(), (128, 128))
                self.assertTrue(result.info.get("icc_profile"))

    def test_grayscale_profile_uses_l_mode_and_converts_to_rgb(self) -> None:
        profile = _profile("default_gray.icc")
        if profile is None:
            self.skipTest("Ghostscript grayscale ICC fixture is unavailable")
        source = Image.new("L", (4, 3), 128)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "gray.png"
            self._normalize(source, profile, target)
            with Image.open(target) as result:
                result.load()
                self.assertEqual(result.mode, "RGB")
                self.assertEqual(result.size, (4, 3))
                self.assertEqual(result.info.get("icc_profile"), self.srgb)

    def test_cmyk_profile_uses_cmyk_mode_and_converts_to_rgb(self) -> None:
        profile = _profile("default_cmyk.icc")
        if profile is None:
            self.skipTest("Ghostscript CMYK ICC fixture is unavailable")
        source = Image.new("CMYK", (4, 3), (20, 30, 40, 50))
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "cmyk.png"
            self._normalize(source, profile, target)
            with Image.open(target) as result:
                result.load()
                self.assertEqual(result.mode, "RGB")
                self.assertEqual(result.size, (4, 3))
                self.assertEqual(result.info.get("icc_profile"), self.srgb)

    def test_mismatched_profile_and_image_mode_fails_actionably(self) -> None:
        profile = _profile("default_cmyk.icc")
        if profile is None:
            self.skipTest("Ghostscript CMYK ICC fixture is unavailable")
        source = Image.new("RGB", (2, 2), "white")
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "mismatch.png"
            with self.assertRaisesRegex(ValueError, "requires image mode CMYK"):
                self._normalize(source, profile, target)
            self.assertFalse(target.exists())

    def test_grayscale_alpha_is_preserved(self) -> None:
        profile = _profile("default_gray.icc")
        if profile is None:
            self.skipTest("Ghostscript grayscale ICC fixture is unavailable")
        source = Image.new("LA", (3, 2), (128, 77))
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "gray-alpha.png"
            self._normalize(source, profile, target)
            with Image.open(target) as result:
                result.load()
                self.assertEqual(result.mode, "RGBA")
                self.assertEqual(result.getchannel("A").getextrema(), (77, 77))

    def test_rgb_profile_rejects_grayscale_mode(self) -> None:
        source = Image.new("L", (2, 2), 128)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "mismatch.png"
            with self.assertRaisesRegex(ValueError, "requires image mode RGB"):
                self._normalize(source, self.srgb, target)
            self.assertFalse(target.exists())

    def test_malformed_icc_profile_fails_without_creating_output(self) -> None:
        malformed = bytearray(128)
        malformed[16:20] = b"RGB "
        source = Image.new("RGB", (2, 2), "white")
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "malformed.png"
            with self.assertRaises(OSError):
                self._normalize(source, bytes(malformed), target)
            self.assertFalse(target.exists())

    def test_source_pixels_are_not_modified(self) -> None:
        source = Image.new("RGBA", (3, 2), (10, 20, 30, 90))
        original = source.tobytes()
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "source-unchanged.png"
            self._normalize(source, self.srgb, target)
        self.assertEqual(source.tobytes(), original)


if __name__ == "__main__":
    unittest.main()
