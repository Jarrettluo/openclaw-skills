---
name: "oss-business-opportunities"
description: "每周自动生成开源项目商业机会分析报告：GitHub 热门项目 AI 技术与变现分析，生成 PDF 并邮件发送。Weekly OSS report."
---

# 开源项目商业机会分析 (OSS Business Opportunities)

每周自动从 GitHub 抓取热门新项目，通过 AI 深度分析技术亮点和商业变现可能，生成 PDF 报告并邮件发送。

## 使用方法

### 手动运行

```bash
# 生成报告并发送（默认 10 个项目，发送到 you@example.com）
./scripts/generate_opportunities.sh

# 或带参数运行
./scripts/generate_opportunities.sh --top-n 15 --to your-email@example.com

# 测试模式：生成但不发送（输出保留在技能目录）
NO_SEND=1 ./scripts/generate_opportunities.sh
```

### 定时任务（每周自动运行）

系统 crontab：每周一 9:00 自动运行：

```
0 9 * * 1 $HOME/.openclaw/workspace/skills/oss-business-opportunities/scripts/generate_opportunities.sh
```

## 配置说明（LLM）

LLM 密钥与接口按优先级解析：CLI 参数 > `OSS_LLM_*` 环境变量 > `ANTHROPIC_*` > `OPENAI_*`。

推荐在本技能目录写 `.env`（本地部署文件，勿外传）：

```bash
OSS_LLM_API_KEY=<你的 key>
OSS_LLM_BASE_URL=https://token-plan.cn-beijing.maas.aliyuncs.com/apps/anthropic
OSS_LLM_MODEL=deepseek-v4.1-flash
```

- 默认：阿里云百炼 token-plan `deepseek-v4.1-flash`（Anthropic 协议）
- `base_url` 含 "anthropic" → Anthropic Messages 协议；否则 → OpenAI 兼容协议
- deepseek 系模型自动禁用 thinking（防超长思维链吃满 max_tokens 导致输出截断）
- 未配置密钥时快速失败退出，不会发送空报告
- GitHub API Token 可选：自动读取 gh CLI 配置（老版本 gh 无 auth token 子命令时回退解析 `~/.config/gh/hosts.yml`），提高 API 速率限制

## 失败防护（v2 新增）

- 单项目分析失败自动重试 3 次；全部失败 → 退出码 2，不生成、不发送
- 部分失败 → 报告内标注「⚠️ 分析失败」+ 日志告警（仍发送）
- 日志：`/tmp/oss-report.log`；锁：`/tmp/oss-report.lock`（flock 防并发）
- 排障判据：报告出现「分析失败」或 404/402/401 字样 → 检查 LLM 密钥与 base_url 是否匹配

## 报告内容

每个项目包含：
- 📊 基本信息：Stars、Forks、语言、链接、描述
- 🔧 技术分析：核心技术栈、技术亮点、技术难点
- 💰 商业机会分析：直接服务部署(SaaS) / 二次开发 / 直接售卖 / 其他变现方式

## 技术栈

- Python 3（requests）
- AI：deepseek-v4.1-flash（阿里云百炼 token-plan，Anthropic 协议）
- PDF：WeasyPrint（含 emoji unicode-range 字体处理）
- 邮件：163 SMTP（经 send-email 技能）
- 数据源：GitHub Search API（近 7 天创建，按 stars 排序取前 N）
- 产物：`opportunities-YYYYMMDD.pdf`、`opportunities-YYYYMMDD.md`（技能目录）

## 故障史（重要）

- 2026-07-13 至 2026-10-05：多期报告因密钥/接口错配（旧 Ark/MiniMax 配置）导致「全部项目分析失败」仍照常发送；2026-10-05 修复并补发修正版报告
