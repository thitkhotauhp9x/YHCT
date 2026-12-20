#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

# Image downsampling is limited to embedded raster images. Text and vector
# graphics remain vector-based. Override these values through environment vars.
PDF_COLOR_DPI="${PDF_COLOR_DPI:-220}"
PDF_GRAY_DPI="${PDF_GRAY_DPI:-220}"
PDF_MONO_DPI="${PDF_MONO_DPI:-300}"
PDF_JPEG_QUALITY="${PDF_JPEG_QUALITY:-88}"

for tool in latexmk gs pdfinfo pdftotext; do
  command -v "$tool" >/dev/null 2>&1 || {
    echo "ERROR: Required command not found: $tool" >&2
    exit 1
  }
done

mkdir -p build
# Remove only generated ICC derivatives to prevent stale files shadowing source images.
rm -rf build/icc-normalized

# Create sRGB ICC v2 derivatives for source images with unsupported ICC v4.3 profiles.
echo "==> Normalizing unsupported ICC profiles in source images"
python3 scripts/normalize-icc-images.py dshd build/icc-normalized | tee build/icc-normalization.log

optimize_pdf() {
  local pdf="$1"
  local optimized="${pdf%.pdf}.optimized.tmp.pdf"
  local original_size optimized_size original_pages optimized_pages
  local text_file="${pdf%.pdf}.text-check.txt"

  original_size="$(stat -c '%s' "$pdf")"
  original_pages="$(pdfinfo "$pdf" | awk '/^Pages:/ {print $2}')"

  echo "==> Optimizing embedded images: $(basename "$pdf")"
  gs \
    -q \
    -dBATCH \
    -dNOPAUSE \
    -dSAFER \
    -sDEVICE=pdfwrite \
    -dCompatibilityLevel=1.7 \
    -dDetectDuplicateImages=true \
    -dCompressFonts=true \
    -dSubsetFonts=true \
    -dEmbedAllFonts=true \
    -dDownsampleColorImages=true \
    -dColorImageDownsampleType=/Bicubic \
    -dColorImageResolution="$PDF_COLOR_DPI" \
    -dColorImageDownsampleThreshold=1.0 \
    -dAutoFilterColorImages=false \
    -dColorImageFilter=/DCTEncode \
    -dDownsampleGrayImages=true \
    -dGrayImageDownsampleType=/Bicubic \
    -dGrayImageResolution="$PDF_GRAY_DPI" \
    -dGrayImageDownsampleThreshold=1.0 \
    -dAutoFilterGrayImages=false \
    -dGrayImageFilter=/DCTEncode \
    -dDownsampleMonoImages=true \
    -dMonoImageDownsampleType=/Subsample \
    -dMonoImageResolution="$PDF_MONO_DPI" \
    -dMonoImageDownsampleThreshold=1.0 \
    -dMonoImageFilter=/CCITTFaxEncode \
    -dJPEGQ="$PDF_JPEG_QUALITY" \
    -dPreserveAnnots=true \
    -sOutputFile="$optimized" \
    "$pdf"

  test -s "$optimized"
  optimized_pages="$(pdfinfo "$optimized" | awk '/^Pages:/ {print $2}')"
  if [[ -z "$original_pages" || "$original_pages" != "$optimized_pages" ]]; then
    rm -f "$optimized"
    echo "ERROR: Page count changed while optimizing $pdf" >&2
    exit 1
  fi

  pdftotext -enc UTF-8 "$optimized" "$text_file"
  if [[ ! -s "$text_file" ]]; then
    rm -f "$optimized" "$text_file"
    echo "ERROR: Text extraction check failed for $pdf" >&2
    exit 1
  fi

  if [[ "$(basename "$pdf")" == "YHCT-acupuncture-points.pdf" ]]; then
    for expected_text in "手陽明大腸經" "商陽" "陽谿"; do
      if ! grep -Fq "$expected_text" "$text_file"; then
        rm -f "$optimized" "$text_file"
        echo "ERROR: CJK text '$expected_text' is missing after PDF optimization." >&2
        exit 1
      fi
    done
  fi
  rm -f "$text_file"

  optimized_size="$(stat -c '%s' "$optimized")"
  if (( optimized_size < original_size )); then
    mv "$optimized" "$pdf"
    local reduction_tenths
    reduction_tenths="$(( (original_size - optimized_size) * 1000 / original_size ))"
    printf '    Reduced: %s -> %s bytes (%d.%d%% smaller)\n' \
      "$original_size" "$optimized_size" \
      "$((reduction_tenths / 10))" "$((reduction_tenths % 10))"
  else
    rm -f "$optimized"
    echo "    Kept original: optimized output was not smaller."
  fi
}

# LaTeX writes one auxiliary file per \\include target. With -outdir, those
# files live under matching subdirectories of the output directory. Create the
# directory before the first TeX pass so it does not fail before latexmk retries.
echo "==> Building primary document with pdfLaTeX"
mkdir -p build/main/sections
latexmk \
  -pdf \
  -interaction=nonstopmode \
  -file-line-error \
  -halt-on-error \
  -outdir=build/main \
  main.tex

echo "==> Building acupuncture-point reference with XeLaTeX"
mkdir -p build/dshd/sections
(
  cd dshd
  latexmk \
    -xelatex \
    -interaction=nonstopmode \
    -file-line-error \
    -halt-on-error \
    -outdir=../build/dshd \
    main.tex 2>&1 | tee ../build/dshd/latexmk-output.log
)

# Fail if xdvipdfmx still encounters unsupported ICC profiles.
if grep -q "ICC profile format spec. version" build/dshd/latexmk-output.log; then
  echo "ERROR: Unsupported ICC profile remains in the acupuncture-point PDF build." >&2
  grep -B 1 -A 2 "ICC profile format spec. version" build/dshd/latexmk-output.log | head -n 20 >&2
  exit 1
fi

# Treat missing glyphs as a build failure: XeLaTeX can otherwise exit successfully
# while silently omitting Chinese characters from the generated document.
if grep -q "Missing character:" build/dshd/main.log; then
  echo "ERROR: XeLaTeX reported missing glyphs in dshd/main.tex:" >&2
  grep "Missing character:" build/dshd/main.log | head -n 20 >&2
  exit 1
fi

# xdvipdfmx reports link annotations that extend beyond the physical page.
# Keep this warning visible and fail early rather than publishing a damaged PDF.
if grep -q "Annotation out of page boundary" build/dshd/main.log build/dshd/latexmk-output.log; then
  echo "ERROR: PDF contains link annotations outside the page boundary:" >&2
  grep "Annotation out of page boundary" build/dshd/main.log build/dshd/latexmk-output.log | head -n 20 >&2
  exit 1
fi

# Duplicate page/figure destinations make PDF navigation ambiguous. These
# warnings are emitted by xdvipdfmx, so inspect the captured driver output.
if grep -Eq 'xdvipdfmx:warning: Object @(page|figure)\.[^ ]+ already defined\.' build/dshd/latexmk-output.log; then
  echo "ERROR: Duplicate PDF page/figure destinations were generated:" >&2
  grep -E 'xdvipdfmx:warning: Object @(page|figure)\.[^ ]+ already defined\.' \
    build/dshd/latexmk-output.log | head -n 20 >&2
  exit 1
fi

cp build/main/main.pdf build/YHCT-main.pdf
cp build/dshd/main.pdf build/YHCT-acupuncture-points.pdf

test -s build/YHCT-main.pdf
test -s build/YHCT-acupuncture-points.pdf

# Verify representative Chinese strings before Ghostscript optimization as well.
cjk_check_file="build/YHCT-acupuncture-points-cjk-check.txt"
pdftotext -enc UTF-8 build/YHCT-acupuncture-points.pdf "$cjk_check_file"
for expected_text in "手陽明大腸經" "商陽" "陽谿"; do
  if ! grep -Fq "$expected_text" "$cjk_check_file"; then
    echo "ERROR: Expected CJK text '$expected_text' was not extracted from the PDF." >&2
    exit 1
  fi
done
rm -f "$cjk_check_file"

optimize_pdf build/YHCT-main.pdf
optimize_pdf build/YHCT-acupuncture-points.pdf

pdfinfo build/YHCT-main.pdf > build/YHCT-main-metadata.txt
pdfinfo build/YHCT-acupuncture-points.pdf > build/YHCT-acupuncture-points-metadata.txt

echo "==> PDF build and optimization completed"
ls -lh build/*.pdf
