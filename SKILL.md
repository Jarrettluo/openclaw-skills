---
name: daily-tech-digest
description: 每日自动生成科技日报并通过邮件发送。从90个顶级技术博客抓取文章，AI评分筛选后生成PDF日报，发送到指定邮箱。每天早上8点自动运行，支持手动触发。Use when user needs daily tech digest automation, AI-powered RSS digest, or scheduled email reports.
---

# 每日科技日报 (Daily Tech Digest)

自动从 Andrej Karpathy 推荐的 90 个顶级技术博客抓取文章，通过 AI 评分筛选，生成精美 PDF 日报并邮件发送。

## 使用方法

### 手动运行

```bash
# 生成日报并发送
./scripts/generate_digest.sh

# 或带参数运行
./scripts/generate_digest.sh --hours 48 --top-n 15 --to you@example.com
```

### 定时任务（自动）

已配置 cron 任务，每天早上 8:00 自动运行：
```
0 8 * * * $HOME/.openclaw/workspace/skills/daily-tech-digest/scripts/generate_digest.sh
```

## 配置说明

环境变量（已预设）：
- `ANTHROPIC_API_KEY` / `ANTHROPIC_API_BASE` / `ANTHROPIC_MODEL`: AI API（阿里云百炼 token-plan / deepseek-v4.1-flash，Anthropic 协议）
- `EMAIL_PASSWORD`: 163 邮箱 SMTP 授权码
- `RECIPIENT_EMAIL`: 默认收件邮箱

## 日报内容

- 📰 **今日看点**: 2-3 句宏观趋势总结
- 🏆 **今日必读**: Top 3 精选文章深度展示
- 📊 **数据概览**: 分类分布图、关键词云、统计图表
- 📑 **分类列表**: AI/ML、安全、工程、工具、观点等

## 数据源

90 个 RSS 源来自 Hacker News Popularity Contest 2025，包括：
- Simon Willison, Paul Graham, Dan Abramov
- Krebs on Security, Troy Hunt, Mitchell Hashimoto
- ...等顶级技术博客

## 技术栈

- **Bun**: TypeScript 运行时
- **AI 模型**: DeepSeek V4.1 Flash（via 阿里云百炼 token-plan，Anthropic 协议）
- **PDF 生成**: md-to-pdf / WeasyPrint
- **邮件发送**: Python SMTP (163邮箱)
