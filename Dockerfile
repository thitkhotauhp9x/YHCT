FROM texlive/texlive:latest

ENV DEBIAN_FRONTEND=noninteractive \
    TZ=Etc/UTC \
    LANG=en_US.UTF-8 \
    LC_ALL=en_US.UTF-8

RUN apt-get update && apt-get install -y --no-install-recommends \
    latexmk \
    fonts-noto-core \
    fonts-noto-extra \
    fonts-noto-cjk \
    ca-certificates \
    poppler-utils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

RUN mkdir -p /workspace/build

CMD ["latexmk", "-xelatex", "-interaction=nonstopmode", "-file-line-error", "-halt-on-error", "-outdir=build", "main.tex"]
