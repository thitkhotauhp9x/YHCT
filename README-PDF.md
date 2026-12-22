# YHCT PDF build

The repository contains two independent LaTeX documents:

| Source | Engine | Output |
|---|---|---|
| `main.tex` | pdfLaTeX | `build/YHCT-main.pdf` |
| `dshd/main.tex` | XeLaTeX | `build/YHCT-acupuncture-points.pdf` |

Both documents are compiled inside the same Docker image. After compilation,
Ghostscript optimizes embedded raster images while retaining selectable text
and vector graphics. Source images are never modified.

## Requirements

- Docker Engine
- Docker Compose plugin

## Build locally

```bash
docker compose build
docker compose run --rm pdf
```

PDFs and build logs are written to the host repository under `build/`.

## Image optimization settings

The defaults prioritize readable illustrations and moderate file sizes:

| Setting | Default |
|---|---:|
| Color images | 220 DPI |
| Grayscale images | 220 DPI |
| Monochrome images | 300 DPI |
| JPEG quality | 88 |

You can override these values when building:

```bash
PDF_COLOR_DPI=180 PDF_GRAY_DPI=180 PDF_JPEG_QUALITY=85 \
  docker compose run --rm pdf
```

The optimizer checks that the PDF page count is unchanged and that text remains
extractable. It keeps the original PDF if the optimized version is not smaller.

## Publish a release

```bash
git tag v1.0.0
git push origin v1.0.0
```

A push to `main` runs the build and uploads a downloadable workflow artifact.
Pushing a `v*` tag additionally creates a GitHub Release containing both PDFs.

## Notes

The two documents intentionally use different engines: the primary source uses
the pdfLaTeX toolchain, while `dshd/main.tex` uses XeLaTeX. Han characters are
intentionally excluded from the LaTeX source; names are represented with Vietnamese
text and Latin transliterations. The build fails if XeLaTeX reports missing glyphs,
or if the PDF driver reports duplicate page/figure destinations or out-of-page
link annotation warnings.
The title page uses unnumbered page numbering so its hidden page anchor cannot collide
with page 1 of the table of contents. Hyperref is loaded after the other packages so
its link and caption hooks are applied to the final package configuration.

The workflow uses Node.js 24-compatible GitHub Actions (checkout@v7,
upload-artifact@v7, download-artifact@v8, and action-gh-release@v3) to avoid
the deprecated Node.js 20 runtime warnings on GitHub-hosted runners.

## Regression validation

The build runs the ICC normalizer unit tests before compiling and validates the
resulting PDFs after optimization. The current page-count baselines are 79 pages
for `YHCT-main.pdf` and 561 pages for `YHCT-acupuncture-points.pdf`. The
validator also checks representative searchable text in each document.

If a deliberate content change alters the page count, update the corresponding
baseline in `scripts/validate-pdfs.py` in the same reviewed change. For local
diagnostics, the expected counts can be overridden with
`YHCT_MAIN_EXPECTED_PAGES` and `YHCT_ACUPUNCTURE_EXPECTED_PAGES`; CI uses the
committed defaults.

## Container reproducibility

The Dockerfile pins the TeX Live Linux/amd64 base image by immutable digest.
The digest should only be updated as a deliberate maintenance change after a
successful PDF build and regression validation. On ARM hosts, Docker may use
emulation to build/run this pinned amd64 image.
