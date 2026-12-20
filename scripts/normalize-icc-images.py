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


def version(profile: bytes) -> tuple[int, int, int]:
    if len(profile) < 128:
        raise ValueError("ICC profile header is truncated")
    value = int.from_bytes(profile[8:12], "big")
    return (value >> 24, (value >> 20) & 15, (value >> 16) & 15)


def unsupported(value: tuple[int, int, int]) -> bool:
    return value[0] > 4 or (value[0] == 4 and value[1] > 2)


def normalize(source: Image.Image, target: Path, source_icc: bytes, srgb: bytes) -> None:
    image = source.copy()
    alpha = None
    if image.mode in {"RGBA", "LA"}:
        rgba = image.convert("RGBA")
        alpha = rgba.getchannel("A")
        image = rgba.convert("RGB")
    elif image.mode == "P" and "transparency" in image.info:
        rgba = image.convert("RGBA")
        alpha = rgba.getchannel("A")
        image = rgba.convert("RGB")
    elif image.mode != "RGB":
        image = image.convert("RGB")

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
        options.update(quality=100, subsampling=0, optimize=True)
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
        r"\\\\includegraphics(?:\\[[^\\]]*\\])?\\s*\\{([^}]+)\\}", tex_source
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
                if profile[16:20] != b"RGB ":
                    raise ValueError("expected RGB ICC profile; found " + repr(profile[16:20]))
                if source.mode not in {"RGB", "RGBA", "P", "L", "LA"}:
                    raise ValueError("unsupported image mode " + source.mode)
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
