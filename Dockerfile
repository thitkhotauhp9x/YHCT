FROM texlive/texlive:latest

ENV DEBIAN_FRONTEND=noninteractive \
    TZ=Etc/UTC

RUN apt-get update && apt-get install -y --no-install-recommends \
    latexmk \
    ghostscript \
    fonts-noto-cjk \
    fontconfig \
    poppler-utils \
    python3 \
    python3-pil \
    ca-certificates \
    && fc-cache -f \
    && fc-match -f '%{family}|%{style}|%{file}|%{index}\n' 'Noto Serif CJK SC:lang=zh-cn' | tee /tmp/yhct-cjk-font.txt \
    && grep -q 'Noto Serif CJK SC' /tmp/yhct-cjk-font.txt \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

CMD ["bash", "scripts/build-pdf.sh"]
