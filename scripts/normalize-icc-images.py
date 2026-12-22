#!/usr/bin/env python3
"""Create sRGB ICC v2 derivatives for images carrying ICC profiles newer than v4.2."""
from __future__ import annotations

import io
import os
import re
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageCms, ImageStat, UnidentifiedImageError

EXTENSIONS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}
SRGB_PROFILE = Path("/usr/share/color/icc/ghostscript/srgb.icc")

_PROFILE_MODES = {
    b"RGB ": "RGB",
    b"GRAY": "GRAY",
    b"CMYK": "CMYK",
}


def version(profile: bytes) -> tuple[int, int, int]:
    if len(profile) < 128:
        raise ValueError("ICC profile header is truncated")
    value = int.from_bytes(profile[8:12], "big")
    return (value >> 24, (value >> 20) & 15, (value >> 16) & 15)


def unsupported(value: tuple[int, int, int]) -> bool:
    return value[0] > 4 or (value[0] == 4 and value[1] > 2)


def profile_color_space(profile: bytes) -> str:
    """Return the ICC data color-space signature without guessing."""
    if len(profile) < 128:
        raise ValueError("ICC profile header is truncated")
    signature = profile[16:20]
    try:
        return _PROFILE_MODES[signature]
    except KeyError as error:
        raise ValueError(
            "unsupported ICC profile color space: " + repr(signature)
        ) from error


def _prepare_source_image(
    source: Image.Image, color_space: str
) -> tuple[Image.Image, Image.Image | None]:
    """Prepare an image whose mode matches its embedded source ICC profile."""
    mode = source.mode
    alpha = None

    if color_space == "RGB":
        if mode == "RGBA":
            alpha = source.getchannel("A")
            image = source.convert("RGB")
        elif mode == "P":
            if "transparency" in source.info:
                rgba = source.convert("RGBA")
                alpha = rgba.getchannel("A")
                image = rgba.convert("RGB")
            else:
                image = source.convert("RGB")
        elif mode == "RGB":
            image = source.copy()
        else:
            raise ValueError(
                "ICC profile color space RGB requires image mode RGB, RGBA, "
                "or P; got " + mode
            )
    elif color_space == "GRAY":
        if mode == "LA":
            alpha = source.getchannel("A")
            image = source.getchannel("L")
        elif mode == "L":
            image = source.copy()
        else:
            raise ValueError(
                "ICC profile color space GRAY requires image mode L or LA; "
                "got " + mode
            )
    elif color_space == "CMYK":
        if mode != "CMYK":
            raise ValueError(
                "ICC profile color space CMYK requires image mode CMYK; got "
                + mode
            )
        image = source.copy()
    else:
        raise ValueError("unsupported ICC profile color space: " + color_space)

    return image, alpha


def normalize(source: Image.Image, target: Path, source_icc: bytes, srgb: bytes) -> None:
    color_space = profile_color_space(source_icc)
    image, alpha = _prepare_source_image(source, color_space)

    converted = ImageCms.profileToProfile(
        image,
        ImageCms.ImageCmsProfile(io.BytesIO(source_icc)),
        ImageCms.ImageCmsProfile(io.BytesIO(srgb)),
        renderingIntent=ImageCms.Intent.PERCEPTUAL,
        outputMode="RGB",
    )
    if alpha is not None:
        converted.putalpha(alpha)

    target.parent.mkdir(parents=True, exist_ok=True)
    options = {"icc_profile": srgb}
    if source.format == "JPEG":
        options.update(quality=100, subsampling=0)
    elif source.format == "PNG":
        options.update(compress_level=6)
    if source.info.get("dpi"):
        options["dpi"] = source.info["dpi"]
    if source.info.get("exif") and source.format == "JPEG":
        options["exif"] = source.info["exif"]

    fd, temporary = tempfile.mkstemp(
        prefix="." + target.stem + ".", suffix=target.suffix, dir=target.parent
    )
    os.close(fd)
    try:
        converted.save(temporary, format=source.format, **options)
        with Image.open(temporary) as check:
            check.load()
            if check.size != converted.size:
                raise ValueError("image dimensions changed")
            expected_mode = "RGBA" if alpha is not None else "RGB"
            if check.mode != expected_mode:
                raise ValueError(
                    "output image mode changed: expected %s, found %s"
                    % (expected_mode, check.mode)
                )
            if alpha is not None and check.getchannel("A").tobytes() != alpha.tobytes():
                raise ValueError("alpha channel values changed")
            output_icc = check.info.get("icc_profile", b"")
            output_version = version(output_icc)
            if unsupported(output_version):
                raise ValueError("output still contains unsupported ICC version " + str(output_version))
            diff = ImageChops.difference(converted.convert("RGB"), check.convert("RGB"))
            mean_error = max(ImageStat.Stat(diff).mean)
            max_error = max(pair[1] for pair in diff.getextrema())
            if mean_error > 1.0 or max_error > 5:
                raise ValueError("pixel fidelity check failed: mean %.3f, max %d" % (mean_error, max_error))
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: normalize-icc-images.py SOURCE_DIR OUTPUT_DIR", file=sys.stderr)
        return 2
    root, output = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    if not root.is_dir() or not SRGB_PROFILE.is_file():
        print("ERROR: image source directory or Ghostscript sRGB profile is missing", file=sys.stderr)
        return 2
    srgb = SRGB_PROFILE.read_bytes()
    srgb_version = version(srgb)
    if srgb_version > (2, 2, 0):
        print("ERROR: expected sRGB ICC v2, found " + str(srgb_version), file=sys.stderr)
        return 2

    tex_file = root / "main.tex"
    if not tex_file.is_file():
        print("ERROR: TeX source file not found: " + str(tex_file), file=sys.stderr)
        return 2
    tex_source = tex_file.read_text(encoding="utf-8")
    references = re.findall(
        r"\\includegraphics(?:\[[^\]]*\])?\s*\{([^}]+)\}", tex_source
    )
    image_paths = []
    for reference in dict.fromkeys(references):
        candidate = (root / reference).resolve()
        if root not in candidate.parents:
            print("ERROR: image reference escapes source directory: " + reference, file=sys.stderr)
            return 2
        if not candidate.is_file():
            print("ERROR: referenced image is missing: " + reference, file=sys.stderr)
            return 2
        if candidate.suffix.lower() in EXTENSIONS:
            image_paths.append(candidate)

    scanned = normalized_count = 0
    for path in image_paths:
        scanned += 1
        try:
            with Image.open(path) as source:
                profile = source.info.get("icc_profile")
                if not profile or not unsupported(version(profile)):
                    continue
                profile_color_space(profile)
                relative = path.relative_to(root)
                normalize(source, output / relative, profile, srgb)
                normalized_count += 1
                print("NORMALIZED %s: ICC v%s -> sRGB ICC v%s" % (relative, version(profile), srgb_version))
        except (OSError, ValueError, ImageCms.PyCMSError, UnidentifiedImageError) as error:
            print("ERROR: %s: %s" % (path, error), file=sys.stderr)
            return 1

    print("ICC normalization summary: scanned=%d, normalized=%d, unchanged=%d" %
          (scanned, normalized_count, scanned - normalized_count))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
