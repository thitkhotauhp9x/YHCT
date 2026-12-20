#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

mkdir -p build

echo "==> Building primary document with pdfLaTeX"
mkdir -p build/main
latexmk \
  -pdf \
  -bibtex- \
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

pdfinfo build/YHCT-main.pdf > build/YHCT-main-metadata.txt
pdfinfo build/YHCT-acupuncture-points.pdf > build/YHCT-acupuncture-points-metadata.txt

echo "==> PDF build completed"
ls -lh build/*.pdf
