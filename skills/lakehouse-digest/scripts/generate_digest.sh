#!/bin/bash
# 数据湖仓每日速递 - 生成与发送脚本（Skill 版）
# Usage: ./generate_digest.sh [--hours 48] [--top-n 10] [--to email@example.com] [--no-send]

set -e

# 锁文件防止重复执行
LOCKFILE="/tmp/lakehouse-digest.lock"
LOGFILE="/tmp/lakehouse-digest.log"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" >> "$LOGFILE"
}

if [ -f "$LOCKFILE" ]; then
    log "ERROR: 脚本已在运行中，锁文件存在: $LOCKFILE"
    echo "脚本已在运行中，跳过本次执行"
    exit 1
fi

touch "$LOCKFILE"
log "INFO: 脚本开始执行"

cleanup() {
    rm -f "$LOCKFILE"
    log "INFO: 脚本执行完毕，锁文件已清理"
}
trap cleanup EXIT INT TERM

# 默认配置
HOURS=48
TOP_N=10
RECIPIENT="${RECIPIENT_EMAIL:-you@example.com}"
SEND=1
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_DIR="$(dirname "$SCRIPT_DIR")"

while [[ $# -gt 0 ]]; do
    case $1 in
        --hours) HOURS="$2"; shift 2 ;;
        --top-n) TOP_N="$2"; shift 2 ;;
        --to) RECIPIENT="$2"; shift 2 ;;
        --no-send) SEND=0; shift ;;
        *) echo "未知参数: $1"; exit 1 ;;
    esac
done

echo "🚀 开始生成数据湖仓每日速递..."
echo "   时间范围: ${HOURS}小时"
echo "   精选数量: ${TOP_N}条"
if [ "$SEND" = "1" ]; then
    echo "   收件邮箱: ${RECIPIENT}"
else
    echo "   测试模式: 不发送邮件"
fi
echo ""

cd "$SKILL_DIR"
mkdir -p state output

# AI 配置（Anthropic 协议）：
# 1) 优先使用已导出的环境变量
# 2) 其次读取本技能目录下的 .env（本地部署时写入密钥，不进入提案存档）
ENV_FILE="$SKILL_DIR/.env"
if [ -f "$ENV_FILE" ]; then
    set -a
    . "$ENV_FILE"
    set +a
fi

if [ -z "$ANTHROPIC_API_KEY" ]; then
    echo "⚠️  未配置 ANTHROPIC_API_KEY（可在 $ENV_FILE 中设置）"
    echo "    将跳过 AI 分析，生成基础列表版速递。"
fi

DATE_STR=$(date +%Y%m%d)
OUTPUT_FILE="$SKILL_DIR/digest-${DATE_STR}.md"
PDF_FILE="$SKILL_DIR/output/lakehouse-digest-${DATE_STR}.pdf"

echo "📥 Step 1/4: 抓取并分析..."
python3 "$SCRIPT_DIR/fetch_and_analyze.py" \
    --hours "$HOURS" \
    --top-n "$TOP_N" \
    --output "$OUTPUT_FILE" \
    --state "$SKILL_DIR/state/seen.json"

echo ""
echo "📄 Step 2/4: 转换为 PDF..."

python3 - "$OUTPUT_FILE" "$PDF_FILE" << 'PYTHON_SCRIPT'
import sys
import markdown
from weasyprint import HTML

md_file = sys.argv[1]
pdf_file = sys.argv[2]

with open(md_file, 'r', encoding='utf-8') as f:
    md_content = f.read()

html = markdown.markdown(md_content, extensions=['tables', 'fenced_code'])

html_full = f'''<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>数据湖仓每日速递</title>
    <style>
        @font-face {{
            font-family: "EmojiFont";
            src: local("Noto Color Emoji"), local("Apple Color Emoji"), local("Segoe UI Emoji");
            unicode-range: U+1F000-1FAFF, U+2190-21FF, U+2300-23FF, U+2600-27BF, U+2B00-2BFF, U+FE0F, U+200D, U+20E3;
        }}
        body {{ font-family: "Noto Sans CJK SC", "WenQuanYi Micro Hei", "EmojiFont", sans-serif;
               margin: 40px; line-height: 1.7; color: #2d3748; font-size: 14px; }}
        h1 {{ color: #1a365d; border-bottom: 3px solid #3182ce; padding-bottom: 12px; font-size: 24px; }}
        h2 {{ color: #2b6cb0; margin-top: 30px; border-left: 4px solid #3182ce; padding-left: 10px; }}
        h3 {{ color: #4a5568; font-size: 15px; margin-top: 20px; }}
        code {{ background: #edf2f7; padding: 2px 6px; border-radius: 3px; font-family: "Consolas", monospace; font-size: 12px; }}
        table {{ border-collapse: collapse; width: 100%; margin: 18px 0; font-size: 12.5px; }}
        th, td {{ border: 1px solid #cbd5e0; padding: 8px 10px; text-align: left; }}
        th {{ background: #ebf8ff; font-weight: bold; color: #2c5282; }}
        tr:nth-child(even) {{ background: #f7fafc; }}
        blockquote {{ border-left: 4px solid #3182ce; margin: 16px 0; padding: 10px 16px; background: #f0f7ff; color: #4a5568; }}
        a {{ color: #2b6cb0; text-decoration: none; }}
        hr {{ border: none; border-top: 1px solid #e2e8f0; margin: 28px 0; }}
        ul {{ padding-left: 22px; }}
        li {{ margin: 4px 0; }}
    </style>
</head>
<body>
{html}
</body>
</html>'''

HTML(string=html_full).write_pdf(pdf_file)
print(f"PDF 已生成: {pdf_file}")
PYTHON_SCRIPT

echo ""
if [ "$SEND" = "1" ]; then
    echo "📧 Step 3/4: 发送邮件..."
    python3 $HOME/.openclaw/workspace/skills/send-email/scripts/send_email.py \
        --to "$RECIPIENT" \
        --subject "数据湖仓每日速递 - $(date +%Y-%m-%d)" \
        --body "你好：

今日「数据湖仓速递」已生成！

📡 覆盖：Lance/LanceDB · Parquet · Iceberg · Delta/Hudi/Paimon · DuckDB/DuckLake · 多模态 AI 数据存储
🤖 AI 从当日新内容中筛选重要动态，附中文摘要
🔗 所有条目均含原文链接（PDF 内可点击）
📎 附件为 PDF 版

--
由 OpenClaw「数据湖仓每日速递」技能自动生成" \
        --attachment "$PDF_FILE"
else
    echo "📧 Step 3/4: 测试模式（--no-send），跳过邮件发送"
fi

echo ""
echo "🧹 Step 4/4: 清理临时文件..."
if [ "$SEND" = "1" ]; then
    rm -f "$OUTPUT_FILE"
else
    echo "   （测试模式保留 Markdown: $OUTPUT_FILE）"
fi

echo ""
echo "✅ 完成！"
if [ "$SEND" = "1" ]; then
    echo "📬 速递已发送至: $RECIPIENT"
fi
echo "📅 时间: $(date)"
log "INFO: 完成，PDF=$PDF_FILE，SEND=$SEND"
