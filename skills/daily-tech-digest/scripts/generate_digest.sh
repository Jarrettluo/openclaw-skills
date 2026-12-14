#!/bin/bash
# 每日科技日报生成与发送脚本
# Usage: ./generate_digest.sh [--hours 48] [--top-n 15] [--to email@example.com]

set -e

# 锁文件防止重复执行
LOCKFILE="/tmp/daily-tech-digest.lock"
LOGFILE="/tmp/daily-tech-digest.log"

# 记录日志函数
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" >> "$LOGFILE"
}

# 检查锁文件
if [ -f "$LOCKFILE" ]; then
    log "ERROR: 脚本已在运行中，锁文件存在: $LOCKFILE"
    echo "脚本已在运行中，跳过本次执行"
    exit 1
fi

# 创建锁文件
touch "$LOCKFILE"
log "INFO: 脚本开始执行"

# 清理锁文件的函数
cleanup() {
    rm -f "$LOCKFILE"
    log "INFO: 脚本执行完毕，锁文件已清理"
}

# 设置陷阱，在脚本退出时清理锁文件
trap cleanup EXIT INT TERM

# 默认配置
HOURS=48
TOP_N=15
LANG="zh"
RECIPIENT="${RECIPIENT_EMAIL:-you@example.com}"
PROJECT_DIR="${AI_DIGEST_PROJECT_DIR:-$HOME/github/ai-daily-digest}"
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

echo "🚀 开始生成每日科技日报..."
echo "   时间范围: ${HOURS}小时"
echo "   精选数量: ${TOP_N}篇"
echo "   收件邮箱: ${RECIPIENT}"
echo ""

# 检查项目目录
cd "$PROJECT_DIR"

# 设置环境变量 - 使用百炼 token-plan（Anthropic 协议）: deepseek-v4.1-flash
export GEMINI_API_KEY=""
export ANTHROPIC_API_KEY="${ANTHROPIC_API_KEY:-YOUR_ANTHROPIC_API_KEY_HERE}"
export ANTHROPIC_API_BASE="https://token-plan.cn-beijing.maas.aliyuncs.com/apps/anthropic"
export ANTHROPIC_MODEL="deepseek-v4.1-flash"
export PATH="$HOME/.bun/bin:$PATH"

# 生成日期后缀
DATE_STR=$(date +%Y%m%d)
OUTPUT_FILE="digest-${DATE_STR}.md"
PDF_FILE="digest-${DATE_STR}.pdf"

echo "📥 Step 1/4: 生成 Markdown 日报..."
bun scripts/digest.ts \
    --hours "$HOURS" \
    --top-n "$TOP_N" \
    --lang "$LANG" \
    --output "$OUTPUT_FILE"

echo ""
echo "📄 Step 2/4: 转换为 PDF..."

# 使用 Python + WeasyPrint 转换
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
    <title>AI Daily Digest</title>
    <style>
        /* Emoji 字体仅覆盖 emoji 码点（unicode-range），避免抢占数字/字母字形 */
        @font-face {{
            font-family: "EmojiFont";
            src: local("Noto Color Emoji"), local("Apple Color Emoji"), local("Segoe UI Emoji"), local("Noto Emoji");
            unicode-range: U+1F000-1FAFF, U+2190-21FF, U+2300-23FF, U+2600-27BF, U+2B00-2BFF, U+FE0F, U+200D, U+20E3;
        }}
        body {{
            font-family: "Noto Sans CJK SC", "WenQuanYi Micro Hei", "EmojiFont", sans-serif;
            margin: 40px;
            line-height: 1.6;
            color: #333;
        }}
        h1 {{ color: #1a73e8; border-bottom: 2px solid #1a73e8; padding-bottom: 10px; }}
        h2 {{ color: #34a853; margin-top: 30px; }}
        h3 {{ color: #666; }}
        code {{
            background: #f4f4f4;
            padding: 2px 6px;
            border-radius: 3px;
            font-family: "Consolas", monospace;
        }}
        pre {{
            background: #f8f9fa;
            padding: 15px;
            border-radius: 5px;
            overflow-x: auto;
        }}
        table {{
            border-collapse: collapse;
            width: 100%;
            margin: 20px 0;
        }}
        th, td {{
            border: 1px solid #ddd;
            padding: 12px;
            text-align: left;
        }}
        th {{ background: #f4f4f4; font-weight: bold; }}
        tr:nth-child(even) {{ background: #f9f9f9; }}
        blockquote {{
            border-left: 4px solid #1a73e8;
            margin: 20px 0;
            padding: 10px 20px;
            background: #f8f9fa;
        }}
        a {{ color: #1a73e8; text-decoration: none; }}
        a:hover {{ text-decoration: underline; }}
        details {{
            background: #f8f9fa;
            padding: 15px;
            border-radius: 5px;
            margin: 10px 0;
        }}
        summary {{ font-weight: bold; cursor: pointer; }}
        hr {{ border: none; border-top: 1px solid #ddd; margin: 30px 0; }}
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
echo "📧 Step 3/4: 发送邮件..."

# 发送邮件
python3 $HOME/.openclaw/workspace/skills/send-email/scripts/send_email.py \
    --to "$RECIPIENT" \
    --subject "每日科技日报 - $(date +%Y-%m-%d)" \
    --body "今日 AI 技术日报已生成！

📊 日报包含来自 90 个顶级技术博客的精选内容
🤖 AI 智能评分筛选，自动生成摘要和趋势分析
📎 附件为 PDF 格式的完整日报

--
由 OpenClaw 每日科技日报技能自动生成" \
    --attachment "$PDF_FILE"

echo ""
echo "🧹 Step 4/4: 清理临时文件..."
rm -f "$OUTPUT_FILE"

echo ""
echo "✅ 完成！日报已发送至: $RECIPIENT"
echo "📅 时间: $(date)"
