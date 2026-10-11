---
name: "lakehouse-digest"
description: "每日数据湖仓动态速递：抓取 Lance/Iceberg/Parquet/DuckDB 等博客、项目与论文，AI 生成中文 PDF 邮件发送。Daily lakehouse digest."
---

# 数据湖仓每日速递 (Lakehouse Daily Digest)

每天抓取数据湖仓生态的最新动态——博客、开源项目发布、arXiv 论文——通过 AI 筛选排序、生成中文摘要，产出精美 PDF 速递并邮件发送。

**追踪领域**：Lance / LanceDB · Parquet · Iceberg · Delta / Hudi / Paimon · DuckDB / DuckLake · 多模态 AI 数据存储

## 使用方法

### 手动运行

```bash
# 生成速递并发送（默认 48 小时窗口、10 条精选、发送到 you@example.com）
./scripts/generate_digest.sh

# 或带参数运行
./scripts/generate_digest.sh --hours 72 --top-n 15 --to your-email@example.com

# 测试模式（不发送邮件，保留 Markdown）
./scripts/generate_digest.sh --no-send
```

### 定时任务（自动）

建议配置 crontab，每天 9:30 自动运行（错开 8:00 每日科技日报与周一 9:00 开源商业机会报告，避免邮件发送锁冲突）：

```
30 9 * * * $HOME/.openclaw/workspace/skills/lakehouse-digest/scripts/generate_digest.sh
```

## 数据源

- **博客 RSS（11 个）**：LanceDB Blog、Jack Vanlightly、Delta Lake、DuckDB、DuckLake、Apache Arrow、Apache Hudi、MotherDuck、Databricks、The Data Quarry、Polars
- **Apache Iceberg 官方博客**：其 feed 日期不可靠，改用 HTML 专页解析（`fetch_iceberg_html`）
- **GitHub Releases（15 个仓库）**：lancedb/lance、lancedb/lancedb、apache/iceberg、delta-io/delta、apache/hudi、apache/paimon、duckdb/duckdb、duckdb/ducklake、apache/arrow、apache/datafusion、Eventual-Inc/Daft、spiraldb/vortex、facebookincubator/nimble、apache/polaris、apache/incubator-xtable（优先稳定版，预发布仅在没有稳定版时取）
- **arXiv（8 组查询）**：lakehouse / columnar storage / columnar format / data lake / parquet / Apache Iceberg / vector database / multimodal data+storage，并做关键词过滤

## 功能特性

- 🤖 **AI 筛选与摘要**：剔除低价值内容、按重要性排序、生成中文标题/摘要/今日看点
- 🔁 **防重复**：`state/seen.json` 记录已报道条目，默认 6 天内不重复（可调 `--dedupe-days`）
- 🛡️ **失败降级**：AI 不可用时输出原始条目列表版（不中断邮件发送）；无新内容时跳过 AI 直接输出「暂无新内容」；单个数据源失败自动跳过
- 📄 **PDF 生成**：WeasyPrint + emoji 字体（`unicode-range` 限定，防止数字被拉宽）
- 📧 **邮件发送**：复用 `skills/send-email` 技能（163 SMTP），与其它邮件任务共用发送锁

## 配置

AI 环境变量（二选一）：

1. 直接导出：`ANTHROPIC_API_KEY` / `ANTHROPIC_API_BASE` / `ANTHROPIC_MODEL`
2. 写入本技能目录下的 `.env`（推荐，格式同 shell `export`，脚本自动加载；勿提交到仓库）

默认 AI：百炼 token-plan `deepseek-v4.1-flash`（Anthropic 协议）
默认收件：`you@example.com`

GitHub Token（可选，提升 API 限额）：优先 `GITHUB_TOKEN` 环境变量，其次自动读取 `~/.config/gh/hosts.yml`

## 文件结构

```
lakehouse-digest/
├── SKILL.md
├── .env                      # AI 密钥（本地创建，勿外传）
├── scripts/
│   ├── generate_digest.sh    # 编排：抓取 → PDF → 邮件（含锁文件）
│   └── fetch_and_analyze.py  # 抓取 + AI 分析 + Markdown 渲染
├── state/seen.json           # 防重复状态（自动生成）
└── output/                   # PDF 输出目录（自动生成）
```

## 技术栈

- Python 3：requests、feedparser、markdown、weasyprint
- AI：deepseek-v4.1-flash（阿里云百炼 token-plan，Anthropic 协议）
- 邮件：163 SMTP（经 send-email 技能）

## 故障处理

- **抓取失败**：单源失败仅警告不中断；运行日志见 `/tmp/lakehouse-digest.log`
- **AI 超时/解析失败**：自动重试一次（减少精选数量）；仍失败则输出降级版
- **邮件未发送**：检查 `/tmp/send_email.log`；确认没有其它邮件任务占用锁
- **重复执行**：锁文件 `/tmp/lakehouse-digest.lock` 防止并发（若上次异常中断，手动删除锁文件即可）
