#!/bin/bash
# 开源项目商业机会分析与发送脚本
# Usage: ./generate_opportunities.sh [--top-n 10] [--to email@example.com]
# Env:   NO_SEND=1 只生成不发送（测试用）
# 更新:  2026-10-05 修复 AI 分析全部失败问题（切到百炼 token-plan，deepseek-v4.1-flash；
#        脚本改为按环境变量解析 LLM 配置；全部分析失败时不发送坏报告）

set -e

# 默认配置
TOP_N=10
LANG="zh"
RECIPIENT="${RECIPIENT_EMAIL:-you@example.com}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_DIR="$(dirname "$SCRIPT_DIR")"
LOG_FILE="/tmp/oss-report.log"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG_FILE"; }
trap 'rc=$?; if [ $rc -ne 0 ]; then log "ERROR: 脚本异常退出 rc=$rc"; fi' ERR

# 解析参数
while [[ $# -gt 0 ]]; do
    case $1 in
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

# 防并发锁
exec 9>/tmp/oss-report.lock
if ! flock -n 9; then
    log "已有实例在运行，跳过本次执行"
    exit 1
fi

echo "🚀 开始生成开源项目商业机会分析报告..."
echo "   分析项目: ${TOP_N}个"
echo "   收件邮箱: ${RECIPIENT}"
echo ""

# 切换到技能目录（输出文件归档位置）
cd "$SKILL_DIR"

# LLM 配置：百炼 token-plan（Anthropic 协议）
# 密钥来源：本技能目录 .env（推荐，本地部署勿外传）或进程环境变量
ENV_FILE="$SKILL_DIR/.env"
if [ -f "$ENV_FILE" ]; then
    set -a
    . "$ENV_FILE"
    set +a
fi
export OSS_LLM_BASE_URL="${OSS_LLM_BASE_URL:-https://token-plan.cn-beijing.maas.aliyuncs.com/apps/anthropic}"
export OSS_LLM_MODEL="${OSS_LLM_MODEL:-deepseek-v4.1-flash}"
if [ -z "${OSS_LLM_API_KEY:-}" ]; then
    echo "❌ 未配置 OSS_LLM_API_KEY（可写入 $ENV_FILE，或导出环境变量）"
    log "ERROR: missing OSS_LLM_API_KEY"
    exit 1
fi

# GitHub API Token（可选，提高速率限制；优先 gh CLI，回退解析 gh 配置文件）
if [ -z "${GITHUB_TOKEN:-}" ]; then
    if command -v gh >/dev/null 2>&1; then
        GITHUB_TOKEN="$(gh auth token 2>/dev/null || true)"
    fi
    # 老版本 gh CLI 无 auth token 子命令 → 回退读取 hosts.yml 中的 oauth_token
    case "$GITHUB_TOKEN" in
        ""|*" "*|*$'\n'*)
            GITHUB_TOKEN="$(sed -n 's/.*oauth_token: //p' "$HOME/.config/gh/hosts.yml" 2>/dev/null | head -1)"
            ;;
    esac
    if [ -n "$GITHUB_TOKEN" ]; then
        export GITHUB_TOKEN
        echo "   GitHub Token: 已启用"
    fi
fi

# 生成日期后缀
DATE_STR=$(date +%Y%m%d)
OUTPUT_FILE="opportunities-${DATE_STR}.md"
PDF_FILE="opportunities-${DATE_STR}.pdf"

log "START top-n=$TOP_N to=$RECIPIENT model=$OSS_LLM_MODEL"

echo "📥 Step 1/4: 生成 Markdown 报告..."
python3 "$SCRIPT_DIR/generate_opportunities.py" \
    --top-n "$TOP_N" \
    --lang "$LANG" \
    --output "$OUTPUT_FILE"

# 校验分析结果：全部失败时 python 退出码为 2（set -e 已中止）；部分失败仅告警
FAIL_COUNT=$(grep -c "本期该项目的 AI 分析生成失败" "$OUTPUT_FILE" || true)
if [ "$FAIL_COUNT" -gt 0 ]; then
    echo "⚠️ 有 ${FAIL_COUNT} 个项目的分析失败（报告仍将发送，含失败标记）"
    log "WARN: $FAIL_COUNT 个项目分析失败"
fi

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
    <title>开源项目商业机会分析报告</title>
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

if [ "${NO_SEND:-0}" = "1" ]; then
    echo ""
    log "NO_SEND=1 跳过发送；输出: $OUTPUT_FILE / $PDF_FILE"
    echo "✅ 已生成（未发送）: $PDF_FILE"
    exit 0
fi

echo ""
echo "📧 Step 3/4: 发送邮件..."

# 发送邮件
python3 $HOME/.openclaw/workspace/skills/send-email/scripts/send_email.py \
    --to "$RECIPIENT" \
    --subject "开源项目商业机会分析报告 - $(date +%Y-%m-%d)" \
    --body "本期开源项目商业机会分析报告已生成！

📊 报告包含 ${TOP_N} 个 GitHub 热门开源项目的深度分析
🤖 AI 智能分析技术点和商业变现可能
📎 附件为 PDF 格式的完整报告

--
由 OpenClaw 开源项目商业机会技能自动生成" \
    --attachment "$PDF_FILE"

log "SENT to $RECIPIENT, pdf=$PDF_FILE"

echo ""
echo "🧹 Step 4/4: 归档 Markdown 文件（保留，便于核对）..."
echo ""
echo "✅ 完成！报告已发送至: $RECIPIENT"
echo "📅 时间: $(date)"