#!/bin/bash
# 股票学习日报 - 生成与发送脚本（Skill 版）
# Usage: ./generate_digest.sh [--to email@example.com] [--no-send] [--test]

set -e

# cron 环境兼容（最小 PATH / 编码）
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export LANG=C.UTF-8
export PYTHONIOENCODING=utf-8

LOCKFILE="/tmp/stock-daily-digest.lock"
LOGFILE="/tmp/stock-daily-digest.log"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" >> "$LOGFILE"
}

# 陈旧锁清理（超过 60 分钟视为残留）
if [ -f "$LOCKFILE" ]; then
    LOCK_AGE=$(( $(date +%s) - $(stat -c %Y "$LOCKFILE" 2>/dev/null || echo 0) ))
    if [ "$LOCK_AGE" -gt 3600 ]; then
        log "WARN: 清理陈旧锁文件（age=${LOCK_AGE}s）"
        rm -f "$LOCKFILE"
    else
        log "ERROR: 脚本已在运行中，跳过本次执行"
        echo "脚本已在运行中，跳过本次执行"
        exit 1
    fi
fi

touch "$LOCKFILE"
log "INFO: 脚本开始执行"

cleanup() {
    rm -f "$LOCKFILE"
    log "INFO: 脚本执行完毕，锁文件已清理"
}
trap cleanup EXIT INT TERM

# 默认配置
RECIPIENT="${RECIPIENT_EMAIL:-you@example.com}"
SEND=1
TEST=0
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_DIR="$(dirname "$SCRIPT_DIR")"

while [[ $# -gt 0 ]]; do
    case $1 in
        --to) RECIPIENT="$2"; shift 2 ;;
        --no-send) SEND=0; shift ;;
        --test) TEST=1; shift ;;
        *) echo "未知参数: $1"; exit 1 ;;
    esac
done

echo "📈 开始生成股票学习日报..."
if [ "$SEND" = "1" ]; then
    echo "   收件邮箱: ${RECIPIENT}"
    if [ "$TEST" = "1" ]; then echo "   模式: 试刊（邮件标题带「试刊」，不写发送标记）"; fi
else
    echo "   测试模式: 不发送邮件"
fi
echo ""

cd "$SKILL_DIR"
mkdir -p state output

# AI 配置（Anthropic 协议）：
# 1) 优先使用已导出的环境变量
# 2) 其次读取本技能目录下的 .env
ENV_FILE="$SKILL_DIR/.env"
if [ -f "$ENV_FILE" ]; then
    set -a
    . "$ENV_FILE"
    set +a
fi

DATE_STR=$(date +%Y%m%d)
OUTPUT_FILE="$SKILL_DIR/stock-${DATE_STR}.md"
PDF_FILE="$SKILL_DIR/output/stock-digest-${DATE_STR}.pdf"

echo "📥 Step 1/4: 抓取数据 + AI 分析 + 渲染..."
python3 "$SCRIPT_DIR/fetch_and_analyze.py" \
    --output "$OUTPUT_FILE" \
    --state "$SKILL_DIR/state/lesson_state.json"

LESSON_IDX=$(python3 -c "import json; print(json.load(open('$SKILL_DIR/state/lesson_state.json')).get('lesson_idx',1))" 2>/dev/null || echo "1")

echo ""
echo "📄 Step 2/4: 转换为 PDF..."

python3 "$SCRIPT_DIR/render_pdf.py" "$OUTPUT_FILE" "$PDF_FILE"

echo ""
if [ "$SEND" = "1" ]; then
    echo "📧 Step 3/4: 发送邮件..."
    SUBJECT="股票学习日报 - $(date +%Y-%m-%d)"
    if [ "$TEST" = "1" ]; then SUBJECT="${SUBJECT}（试刊）"; fi
    BODY="你好：

今天的「股票学习日报」来了，午间学习开始 📖

📖 每日一课：第 ${LESSON_IDX} 课，循序渐进学炒股（详见 PDF）
🏢 好公司深读：每天深度学习一家江浙沪优质公司（业务 / 财务 / 前景 / 风险）
📊 市场速览：主要指数、热门板块、活跃个股、市场情绪
📰 要闻精选：当日对市场最重要的事件 + 新手解读
🔗 内容含原文链接，可在 PDF 中直接点击

⚠️ 本日报仅用于学习参考，不构成投资建议。

--
由 OpenClaw「股票学习日报」技能自动生成"
    if [ "$TEST" = "1" ]; then
        BODY="（这是一封试刊预览邮件，用于验证系统；正式日报每天中午 12:00 自动送达。）

${BODY}"
    fi
    SEND_OUT=$(python3 $HOME/.openclaw/workspace/skills/send-email/scripts/send_email.py \
        --to "$RECIPIENT" \
        --subject "$SUBJECT" \
        --body "$BODY" \
        --attachment "$PDF_FILE" 2>&1) || true
    echo "$SEND_OUT"
    log "发送输出：$SEND_OUT"
    if echo "$SEND_OUT" | grep -q "邮件发送成功"; then
        if [ "$TEST" = "0" ]; then
            date +%F > "$SKILL_DIR/state/last_sent_date.txt"
        fi
        log "INFO: 邮件发送成功（recipient=$RECIPIENT test=$TEST）"
    else
        log "ERROR: 邮件发送失败"
        echo "❌ 邮件发送失败，详见 $LOGFILE 与 /tmp/send_email.log"
        exit 2
    fi
else
    echo "📧 Step 3/4: 测试模式（--no-send），跳过邮件发送"
fi

echo ""
echo "🧹 Step 4/4: 清理临时文件..."
if [ "$SEND" = "1" ] && [ "$TEST" = "0" ]; then
    rm -f "$OUTPUT_FILE"
else
    echo "   （保留 Markdown: $OUTPUT_FILE）"
fi

echo ""
echo "✅ 完成！"
if [ "$SEND" = "1" ]; then
    echo "📬 目标邮箱: $RECIPIENT"
fi
echo "📅 时间: $(date)"
log "INFO: 完成，PDF=$PDF_FILE，SEND=$SEND，TEST=$TEST"