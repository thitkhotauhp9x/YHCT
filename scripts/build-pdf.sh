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

  pdftotext "$optimized" "$text_file"
  if [[ ! -s "$text_file" ]]; then
    rm -f "$optimized" "$text_file"
    echo "ERROR: Text extraction check failed for $pdf" >&2
    exit 1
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

echo "==> Building primary document with pdfLaTeX"
mkdir -p build/main
latexmk \
  -pdf \
  -interaction=nonstopmode \
  -file-line-error \
  -halt-on-error \
  -outdir=build/main \
  main.tex

echo "==> Building acupuncture-point reference with XeLaTeX"
mkdir -p build/dshd
(
  cd dshd
  latexmk \
    -xelatex \
    -interaction=nonstopmode \
    -file-line-error \
    -halt-on-error \
    -outdir=../build/dshd \
    main.tex
)

cp build/main/main.pdf build/YHCT-main.pdf
cp build/dshd/main.pdf build/YHCT-acupuncture-points.pdf

test -s build/YHCT-main.pdf
test -s build/YHCT-acupuncture-points.pdf

optimize_pdf build/YHCT-main.pdf
optimize_pdf build/YHCT-acupuncture-points.pdf

pdfinfo build/YHCT-main.pdf > build/YHCT-main-metadata.txt
pdfinfo build/YHCT-acupuncture-points.pdf > build/YHCT-acupuncture-points-metadata.txt

echo "==> PDF build and optimization completed"
ls -lh build/*.pdf
