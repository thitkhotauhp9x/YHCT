#!/usr/bin/env bash
set -Eeuo pipefail

FONT_DIR="/usr/share/fonts/opentype/noto"
FONT_FILE="NotoSerifCJK-Regular.ttc"
WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' EXIT

echo "=== Fontconfig face inventory ==="
fc-scan --format '%{index}|%{family}|%{style}\n' "$FONT_DIR/$FONT_FILE"

for index in $(seq 0 9); do
  dir="$WORK_DIR/face-$index"
  mkdir -p "$dir"
  cat > "$dir/probe.tex" <<EOF
\\documentclass{article}
\\usepackage{fontspec}
\\usepackage{xeCJK}
\\setCJKmainfont{$FONT_FILE}[
  Path = $FONT_DIR/,
  UprightFeatures = {FontIndex=$index}
]
\\begin{document}
中文测试：简体中文字体测试。漢字。
\\end{document}
EOF

  echo "=== TTC FontIndex=$index ==="
  if xelatex -no-pdf -interaction=nonstopmode -halt-on-error -output-directory="$dir" "$dir/probe.tex" >"$dir/xelatex.log" 2>&1 &&
     xdvipdfmx -o "$dir/probe.pdf" "$dir/probe.xdv" >>"$dir/xelatex.log" 2>&1; then
    pdffonts "$dir/probe.pdf" | sed -n '1,8p'
  else
    echo "COMPILE_FAILED"
    tail -n 30 "$dir/xelatex.log"
  fi
done
