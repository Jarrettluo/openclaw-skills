---
name: chinese-tech-digest
description: 基于 RSSHub 的中文技术博客日报生成器。聚合掘金、InfoQ、开源中国等中文技术源，AI 筛选生成 PDF 日报并邮件发送。
---

# 中文技术日报 (Chinese Tech Digest)

自动从 RSSHub 抓取中文技术博客内容，通过 AI 评分筛选，生成精美 PDF 日报并邮件发送。

## 使用方法

### 手动运行

```bash
# 生成日报并发送
./run.sh

# 或带参数运行
./run.sh --hours 24 --top-n 15 --to your@email.com
```

### 数据源

| 来源 | 分类 | 优先级 |
|------|------|--------|
| 掘金热门 | 综合技术 | ⭐⭐⭐ |
| InfoQ 推荐 | 架构/工程 | ⭐⭐⭐ |
| 开源中国资讯 | 开源动态 | ⭐⭐⭐ |
| 阮一峰科技周刊 | 科技周刊 | ⭐⭐⭐ |
| 机器之心 | AI/ML | ⭐⭐⭐ |
| GitHub Trending 中文 | 开源项目 | ⭐⭐⭐ |
| CSDN 博客精选 | 综合技术 | ⭐⭐ |
| SegmentFault 热门 | 问答/技术 | ⭐⭐ |
| 知乎日报 | 综合资讯 | ⭐⭐ |
| V2EX 技术 | 社区讨论 | ⭐⭐ |

### 技术栈

- **Bun**: TypeScript 运行时
- **RSSHub**: RSS 生成服务
- **AI 模型**: DeepSeek V3.2 (via ARK/火山引擎)
- **PDF 生成**: Python + WeasyPrint
- **邮件发送**: Python SMTP (163邮箱)

## 配置说明

配置文件: `config/feeds.json`

```json
{
  "rsshub_base": "https://rsshub.app",
  "fallback_rsshub": [
    "https://rsshub.rssforever.com",
    "https://rsshub.pseudoyu.com"
  ]
}
```

### 环境变量

```bash
export ARK_API_KEY="your-api-key"
```

## 项目结构

```
chinese-tech-digest/
├── config/
│   └── feeds.json          # RSS 源配置
├── scripts/
│   └── digest.ts           # 日报生成脚本
├── outputs/                # 生成的日报
├── run.sh                  # 入口脚本
├── package.json
└── SKILL.md               # 本文件
```

## 定时任务

可配置 cron 每日自动运行：
```
0 9 * * * $HOME/github/chinese-tech-digest/run.sh
```

## 日报内容

- 📰 **今日看点**: AI 生成的技术趋势摘要
- 🏆 **今日必读**: Top 10 精选文章，含 AI 评分和摘要
- 📊 **数据概览**: 来源统计、分类分布
