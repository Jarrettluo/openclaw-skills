#!/bin/bash
# 中文技术日报生成与发送脚本
# Usage: ./run.sh [--hours 48] [--top-n 10] [--to email@example.com]

set -e

# 默认配置
HOURS=48
TOP_N=10
RECIPIENT="${RECIPIENT_EMAIL:-you@example.com}"
PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 解析参数
while [[ $# -gt 0 ]]; do
    case $1 in
        --hours)
            HOURS="$2"
            shift 2
            ;;
        --top-n)
            TOP_N="$2"
            shift 2
            ;;
        --to)
            RECIPIENT="$2"
            shift 2
            ;;
        *)
            echo "未知参数: $1"
            exit 1
            ;;
    esac
done

echo "🚀 开始生成中文技术日报..."
echo "   时间范围: ${HOURS}小时"
echo "   精选数量: ${TOP_N}篇"
echo "   收件邮箱: ${RECIPIENT}"
echo ""

# 切换到项目目录
cd "$PROJECT_DIR"

# 设置环境变量
export ARK_API_KEY="${ARK_API_KEY:-YOUR_ARK_API_KEY_HERE}"
export OPENAI_API_KEY="$ARK_API_KEY"
export PATH="$HOME/.bun/bin:$PATH"

# 生成日期后缀
DATE_STR=$(date +%Y%m%d)
OUTPUT_FILE="outputs/digest-${DATE_STR}.md"
PDF_FILE="outputs/digest-${DATE_STR}.pdf"

echo "📥 Step 1/3: 生成 Markdown 日报..."
bun scripts/digest.ts "$HOURS" "$OUTPUT_FILE"

if [ ! -f "$OUTPUT_FILE" ]; then
    echo "❌ 日报生成失败"
    exit 1
fi

echo ""
echo "📄 Step 2/3: 转换为 PDF..."

# 使用 Python + WeasyPrint 转换
python3 - "$OUTPUT_FILE" "$PDF_FILE" << 'PYTHON_SCRIPT'
import sys
import markdown
from weasyprint import HTML

md_file = sys.argv[1]
pdf_file = sys.argv[2]

try:
    with open(md_file, 'r', encoding='utf-8') as f:
        md_content = f.read()

    html = markdown.markdown(md_content, extensions=['tables', 'fenced_code'])

    html_full = f'''<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
body {{ font-family: "Noto Sans CJK SC", "Source Han Sans SC", "WenQuanYi Micro Hei", sans-serif; margin: 40px; line-height: 1.6; }}
h1 {{ color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px; }}
h2 {{ color: #34495e; margin-top: 30px; }}
h3 {{ color: #7f8c8d; }}
code {{ background: #f4f4f4; padding: 2px 6px; border-radius: 3px; font-family: "Fira Code", monospace; }}
pre {{ background: #f4f4f4; padding: 15px; border-radius: 5px; overflow-x: auto; }}
blockquote {{ border-left: 4px solid #3498db; margin: 0; padding-left: 20px; color: #555; }}
table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
th {{ background: #3498db; color: white; }}
tr:nth-child(even) {{ background: #f9f9f9; }}
a {{ color: #3498db; text-decoration: none; }}
a:hover {{ text-decoration: underline; }}
hr {{ border: none; border-top: 1px solid #eee; margin: 30px 0; }}
</style></head><body>{html}</body></html>'''

    HTML(string=html_full).write_pdf(pdf_file)
    print(f"✅ PDF 已生成: {pdf_file}")
except Exception as e:
    print(f"❌ PDF 生成失败: {e}")
    sys.exit(1)
PYTHON_SCRIPT

echo ""
echo "📧 Step 3/3: 发送邮件..."

# 发送邮件
python3 $HOME/.openclaw/workspace/skills/send-email/scripts/send_email.py \
    --to "$RECIPIENT" \
    --subject "中文技术日报 - $(date +%Y-%m-%d)" \
    --body "今日中文技术日报已生成！

📊 日报包含来自 ${TOP_N} 个中文技术源的精选内容
🤖 AI 智能评分筛选，自动生成摘要
📎 附件为 PDF 格式的完整日报

包含源：掘金、InfoQ、开源中国、CSDN、机器之心等

--
由 OpenClaw 中文技术日报技能自动生成" \
    --attachment "$PDF_FILE"

echo ""
echo "✅ 中文技术日报任务完成！"
echo "📧 已发送至: $RECIPIENT"
