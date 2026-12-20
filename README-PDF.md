# Build YHCT PDF

The publication entry point is `main.tex`. The document is compiled with
XeLaTeX inside Docker.

## Requirements

- Docker Engine
- Docker Compose plugin

## Build locally

```bash
docker compose build
docker compose run --rm pdf
```

The output is `build/main.pdf` and remains on the host because the repository
is mounted into the container.

## Publish a version

```bash
git tag v1.0.0
git push origin v1.0.0
```

Pushing a `v*` tag triggers GitHub Actions. The workflow builds and validates
the PDF in Docker, uploads a workflow artifact, and attaches `main.pdf` to a
GitHub Release. A manual workflow run uploads an artifact without publishing
a Release.

## Notes

- The current entry point is `main.tex`, not `dshd/main.tex`.
- Add bibliography entries to `sample.bib` when references are available.
- Update the Docker command and workflow together if the entry point changes.
