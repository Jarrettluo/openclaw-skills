---
name: "stock-daily-digest"
description: "每日股票学习日报：70 课炒股入门课程 + 好公司深读（江浙沪A股）+ A股盘面复盘与热门板块，AI 生成中文 PDF 发送邮箱。Daily stock learning digest."
version: "v3"
---

# 股票学习日报 (Stock Daily Digest)

每天中午 12:00 为股市新手生成一份「学一点 + 看一点」的 PDF 日报，邮件送达：

- 📖 **每日一课**：70 课炒股入门课程循序渐进（12 周体系：入门基础 / 看懂行情 / 基本面 / 技术分析 / 资金与情绪 / 投资体系 / 风险与进阶），AI 按当日课纲生成通俗讲解 + 例子 + 自测题，学完自动进入下一课、循环复习
- 🏢 **好公司深读**：每天深度学习一家江浙沪优质 A 股公司（科创板优先，共 88 家轮换），展示「怎么研究一家公司」：公司速览、行情快照、主营拆解、近年财务表、分红记录 + AI 学习案例（业务拆解 / 地域与产业生态 / 利润与财务质量 / 前景与长期价值 / 风险提示 / 后续观察点）
- 📊 **市场速览**：上证 / 深证 / 创业板 / 科创50 / 沪深300 + 全球市场（美股、港股、黄金、原油、汇率）
- 🔥 **热门板块**：行业与概念板块领涨/领跌 + 领涨股
- 📈 **活跃个股观察**：成交额居前、涨停家数、连板梯队（观察学习用）
- 📰 **要闻精选**：当日财经快讯中 AI 挑选 6 条 + 新手视角解读
- 🔍 **今日解读**：AI 汇总当日盘面（不做涨跌预测、不含投资建议）
- ⚠️ 全篇含免责声明：仅供学习参考，不构成投资建议

## 使用方法

### 手动运行

```bash
# 生成日报并发送（默认发送到 you@example.com）
./scripts/generate_digest.sh

# 试刊（标题带「试刊」，不写发送标记）
./scripts/generate_digest.sh --test

# 测试模式（不发送邮件，保留 Markdown）
./scripts/generate_digest.sh --no-send

# 指定收件人
./scripts/generate_digest.sh --to someone@example.com
```

### 定时任务（自动）

- 系统 crontab：每天 12:00 生成 + 发送
  ```
  0 12 * * * bash $HOME/.openclaw/workspace/skills/stock-daily-digest/scripts/generate_digest.sh
  ```
- OpenClaw cron：每天 12:10 检查发送标记，未送达则自动补发；补发仍失败时经微信 + 邮件告警
  ```
  bash $HOME/.openclaw/workspace/skills/stock-daily-digest/scripts/check_digest.sh
  ```

## 数据源

- **指数行情**：东方财富 push2（主）→ 腾讯 qt.gtimg.cn（备）→ 新浪 hq.sinajs.cn（兜底）；push2 失败自动熔断切换备源
- **板块（行业/概念）**：东方财富 push2 → 新浪板块接口（GBK）
- **活跃个股**：东方财富 → 新浪排行接口
- **涨停/跌停池**：东方财富 push2ex（含连板数、所属板块）
- **全球市场/黄金原油/汇率**：新浪（GBK）
- **新闻快讯**：东方财富快讯（102 焦点 / 103 全球）
- **公司深读**：腾讯行情快照 + 东方财富数据中心（公司概况 / 财务摘要 / 主营构成 / 分红记录）

> 所有行情源均为公开接口，无需密钥；接口可能不定期调整，脚本已做多源容错。

## 配置

AI 环境变量（Anthropic 协议）：

1. 直接导出：`ANTHROPIC_API_KEY` / `ANTHROPIC_API_BASE` / `ANTHROPIC_MODEL`
2. 或写入本技能目录下的 `.env`（推荐；勿提交/外传）

默认 AI：百炼 token-plan `deepseek-v4.1-flash`（Anthropic 协议，自动禁用 thinking）
默认收件：`you@example.com`（经 skills/send-email 技能，163 SMTP）

## 文件结构

```
stock-daily-digest/
├── SKILL.md
├── .env                      # AI 密钥（本地创建，勿外传）
├── scripts/
│   ├── generate_digest.sh    # 编排：抓取 → PDF → 邮件（锁文件 + 试刊/测试模式）
│   ├── fetch_and_analyze.py  # 抓取 + AI 解读/课程/公司深读生成 + Markdown 渲染
│   ├── fetch_data.py         # 行情/板块/个股/情绪/全球/新闻抓取（多源容错）
│   ├── fetch_company.py      # 好公司深读：公司概况/财务/主营/分红抓取
│   ├── companies.py          # 好公司深读：公司池（江浙沪 88 家，科创板优先）
│   ├── lessons.py            # 70 课课程大纲
│   ├── render_pdf.py         # Markdown → PDF 渲染（日报统一样式）
│   └── check_digest.sh       # 发送状态检查 + 自动补发 + 失败告警（cron 用）
├── state/
│   ├── lesson_state.json     # 课程 + 公司深读进度（自动维护）
│   └── last_sent_date.txt    # 发送标记（供检查脚本）
└── output/                   # PDF 输出目录（自动创建）
```

## 技术栈

- Python 3：requests、markdown、weasyprint
- AI：deepseek-v4.1-flash（阿里云百炼 token-plan，Anthropic 协议）
- 邮件：163 SMTP（经 send-email 技能）
- PDF：WeasyPrint（emoji unicode-range 字体、页脚页码、标题防孤行）

## 失败防护

- 行情源多级容错，push2 失败自动熔断切换，任一部分缺失不影响整体生成
- AI 单环节失败自动降级（课程退化为要点列表版；解读与新闻精选缺失时列原始条目；公司深读缺失时仅展示公开数据摘要）
- 邮件发送失败退出码 2，不写发送标记 → 12:10 检查脚本自动补发；补发失败自动邮件 + 微信告警
- 全流程锁文件防并发；超 60 分钟自动清理陈旧锁
- 日志：`/tmp/stock-daily-digest.log`、`/tmp/stock-daily-digest-check.log`、`/tmp/send_email.log`

## 注意

- 日报面向零基础学习者：AI 提示词已约束「不做涨跌预测、不给投资建议、不承诺收益」
- 课程与公司深读进度由 `state/lesson_state.json` 维护：同一天重复运行不重复推进
- 非交易日（周末/节假日）：自动标注「非交易日」，展示最近交易日回顾 + 每日一课/公司深读照常更新
- 交易日午间运行：成交额等为上午数据，自动标注「截至午间」
- 公司深读为学习研究案例，不构成投资建议