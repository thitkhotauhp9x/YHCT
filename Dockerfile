FROM texlive/texlive:latest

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
