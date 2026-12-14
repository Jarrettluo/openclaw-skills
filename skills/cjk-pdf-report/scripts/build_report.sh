#!/usr/bin/env bash
# 通用中文 PDF 报告构建脚本（pandoc + WeasyPrint）
# 用法: bash build_report.sh <content.md> <out.pdf> [cover.html] [style.css]
# 约定: content.md 中的图片路径使用相对目录（如 diagrams/fig1.svg），脚本会自动改写为 file:// 绝对路径
set -euo pipefail
cd "$(dirname "$0")/.."   # 按需修改：工作根目录

MD="${1:?need input md}"
OUT="${2:?need output pdf}"
COVER="${3:-cover.html}"
CSS="${4:-templates/style.css}"
BASE="$(pwd)"
mkdir -p build exports

# [1] 图片路径 → 绝对 file://
python3 - "$MD" <<'PY'
import sys
doc = open(sys.argv[1], encoding='utf-8').read()
import os
base = os.path.abspath('.')
doc = doc.replace('src="diagrams/', 'src="file://' + base + '/diagrams/')
open('build_content.md', 'w', encoding='utf-8').write(doc)
PY

# [2] pandoc
ARGS=( -f markdown+raw_html+header_attributes+fenced_code_blocks+pipe_tables -t html5 -s --toc --toc-depth=2 --number-sections --section-divs -o build/doc.html )
[[ -f "$COVER" ]] && ARGS+=( --include-before-body="$COVER" )
pandoc build_content.md "${ARGS[@]}"

# [3] WeasyPrint
LC_ALL=C.UTF-8 weasyprint build/doc.html "$OUT" -s "$CSS" 2> >(grep -v 'user-select' >&2 || true)

# [4] 校验
pdfinfo "$OUT" | grep -E 'Pages|Page size'
pdffonts "$OUT" | grep -i -E 'cjk|noto' | head -5
echo "OK: $OUT"
