# Pin the Linux/amd64 TeX Live base image by digest for repeatable CI builds.
# Update this digest deliberately after validating a new upstream TeX Live snapshot.
FROM --platform=linux/amd64 texlive/texlive@sha256:eb82a407cb4a8bb92ac4fcb3b60fd965f2f35f81bb26f6a2a0d0b866fe5685dc

ENV DEBIAN_FRONTEND=noninteractive \
    TZ=Etc/UTC

RUN apt-get update && apt-get install -y --no-install-recommends \
    latexmk \
    ghostscript \
    fonts-noto-core \
    poppler-utils \
    python3 \
    python3-pil \
    python3-pypdf \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

CMD ["bash", "scripts/build-pdf.sh"]
