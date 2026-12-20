# YHCT PDF build

The repository contains two independent LaTeX documents:

| Source | Engine | Output |
|---|---|---|
| `main.tex` | pdfLaTeX + BibTeX | `build/YHCT-main.pdf` |
| `dshd/main.tex` | XeLaTeX | `build/YHCT-acupuncture-points.pdf` |

Both documents are compiled inside the same Docker image.

## Requirements

- Docker Engine
- Docker Compose plugin

## Build locally

```bash
docker compose build
docker compose run --rm pdf
```

PDFs and build logs are written to the host repository under `build/`.

## Publish a release

```bash
git tag v1.0.0
git push origin v1.0.0
```

A push to `main` runs the build and uploads a downloadable workflow artifact.
Pushing a `v*` tag additionally creates a GitHub Release containing both PDFs.

## Bibliography

`sample.bib` is the BibTeX database referenced by `main.tex`. Add BibTeX
entries there when citations are added to the primary document.

## Notes

The two documents intentionally use different engines: the primary source uses
the pdfLaTeX toolchain, while `dshd/main.tex` uses `fontspec` and therefore
requires XeLaTeX.
