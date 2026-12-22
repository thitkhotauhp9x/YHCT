# Pin the TeX Live multi-platform image index by digest for reproducible builds.
# Docker selects the matching linux/amd64 or linux/arm64 image for the host.
# The index retains the existing amd64 manifest and its matching arm64 variant.
FROM texlive/texlive@sha256:4817e449593b3a0ae547200910a337721633926d5dbcd3116ec718e3be1f988d

ENV DEBIAN_FRONTEND=noninteractive \
    TZ=Etc/UTC

RUN apt-get update && apt-get install -y --no-install-recommends \
    latexmk \
    ghostscript \
    fonts-noto-core \
    poppler-utils \
    python3 \
    python3-pil \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

CMD ["bash", "scripts/build-pdf.sh"]
