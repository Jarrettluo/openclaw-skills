#!/bin/bash
# 股票学习日报 - 发送状态检查 + 自动补发
# 输出约定（stdout）：
#   NO_REPLY  → 一切正常（cron announce 静默）
#   其他文本  → 告警（经 OpenClaw cron announce 投递到微信；同时 best-effort 发一封邮件告警）
# 日志：/tmp/stock-daily-digest-check.log
#
# 环境变量（测试用；生产不必设置）：
#   CHECK_WAIT_LOOPS / CHECK_SLEEP：等待主流程完成的轮数与间隔秒数（默认 30 × 30s）
#   CHECK_LOCK_PATH：锁文件路径覆盖（默认 /tmp/stock-daily-digest.lock）
#   CHECK_ALERT_MAIL：置 0 时跳过邮件告警（默认 1）
#   CHECK_EMAIL_SCRIPT：告警邮件发送脚本路径覆盖（测试时可指向桩脚本）

export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export LANG=C.UTF-8
export PYTHONIOENCODING=utf-8

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_DIR="$(dirname "$SCRIPT_DIR")"
TODAY=$(date +%F)
MARKER="$SKILL_DIR/state/last_sent_date.txt"
LOCK="${CHECK_LOCK_PATH:-/tmp/stock-daily-digest.lock}"
LOG="/tmp/stock-daily-digest-check.log"

WAIT_LOOPS="${CHECK_WAIT_LOOPS:-30}"
WAIT_SLEEP="${CHECK_SLEEP:-30}"
ALERT_MAIL="${CHECK_ALERT_MAIL:-1}"
EMAIL_SCRIPT="${CHECK_EMAIL_SCRIPT:-$HOME/.openclaw/workspace/skills/send-email/scripts/send_email.py}"

exec 3>>"$LOG"
echo "== check run $(date '+%F %T') ==" >&3

sent() { [ "$(cat "$MARKER" 2>/dev/null)" = "$TODAY" ]; }

alert_out() {
    # $1 = 告警文本。stdout 供 cron announce（微信）；另 best-effort 邮件一份
    if [ "$ALERT_MAIL" = "1" ]; then
        python3 "$EMAIL_SCRIPT" \
            --to you@example.com \
            --subject "⚠️ 股票学习日报异常 - ${TODAY}" \
            --body "$1" >>"$LOG" 2>&1 || true
    fi
    echo "$1"
}

if sent; then
    echo "marker ok: $TODAY" >&3
    echo "NO_REPLY"
    exit 0
fi

# 若主流程仍在运行（锁存在），先等待其完成（默认最多 15 分钟）
i=0
while [ "$i" -lt "$WAIT_LOOPS" ]; do
    i=$((i + 1))
    if [ ! -f "$LOCK" ]; then
        break
    fi
    lock_age=$(( $(date +%s) - $(stat -c %Y "$LOCK" 2>/dev/null || date +%s) ))
    if [ "$lock_age" -gt 3600 ]; then
        echo "stale lock removed (age=${lock_age}s)" >&3
        rm -f "$LOCK"
        break
    fi
    sleep "$WAIT_SLEEP"
    if sent; then
        echo "marker ok after wait ${i}" >&3
        echo "NO_REPLY"
        exit 0
    fi
done

if sent; then
    echo "marker ok (post-wait)" >&3
    echo "NO_REPLY"
    exit 0
fi

if [ -f "$LOCK" ]; then
    echo "lock still held after wait (path=$LOCK)" >&3
    alert_out "⚠️ 股票学习日报异常：${TODAY} 的生成流程运行超过预期仍未完成，请检查 /tmp/stock-daily-digest.log 与 /tmp/stock-daily-digest-check.log。"
    exit 0
fi

echo "no marker & no lock, resending..." >&3
bash "$SKILL_DIR/scripts/generate_digest.sh" --to you@example.com >&3 2>&3
rc=$?
echo "resend rc=$rc; marker after: $(cat "$MARKER" 2>/dev/null)" >&3

if [ $rc -eq 0 ] && sent; then
    echo "resend ok" >&3
    echo "NO_REPLY"
    exit 0
fi

echo "resend failed" >&3
alert_out "⚠️ 股票学习日报异常：今天（${TODAY}）的日报未能发送成功，自动重试也未成功。请检查 /tmp/stock-daily-digest.log 与 /tmp/send_email.log。"
exit 0