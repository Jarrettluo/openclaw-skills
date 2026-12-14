# OpenClaw Skills

OpenClaw 技能集合（monorepo）。原先 27 个独立仓库合并至此，每个技能保留完整提交历史（`git log -- skills/<name>`）。

合并日期：2026-12-14

共 **27** 个技能。

## 技能列表

| 目录 | 说明 |
|---|---|
| [`ai-daily-digest`](skills/ai-daily-digest/) | Fetches RSS feeds from 90 top Hacker News blogs (curated by Karpathy), uses AI to score and filter articles, and gene… |
| [`ai-hot-digest`](skills/ai-hot-digest/) | 每晚聚合 AI 热点（新闻/模型/MCP/Skills/套餐）并推送微信的 OpenClaw skill。Daily AI hot news aggregation with LLM summary and WeChat push. |
| [`chinese-tech-digest`](skills/chinese-tech-digest/) | 基于 RSSHub 的中文技术博客日报生成器。聚合掘金、InfoQ、开源中国等中文技术源，AI 筛选生成 PDF 日报并邮件发送。 |
| [`cjk-pdf-report`](skills/cjk-pdf-report/) | 从 Markdown 生成精美中文 PDF 报告：目录点线页码、封面、页眉页脚、程序化 SVG 架构图、渲染质量校验。 |
| [`daily-tech-digest`](skills/daily-tech-digest/) | 每日自动生成科技日报并通过邮件发送。从90个顶级技术博客抓取文章，AI评分筛选后生成PDF日报，发送到指定邮箱。每天早上8点自动运行，支持手动触发。Use when user needs daily tech digest autom… |
| [`doc-parse`](skills/doc-parse/) | Parse and extract structured content from Word documents (.doc, .docx) into well-organized Markdown using MinerU. Pre… |
| [`dochub`](skills/dochub/) | 将 Markdown 文档发布到 DocHub 文档中心：转 PDF、更新前端文件列表并返回在线链接。Publish Markdown docs to DocHub. |
| [`edgeone-pages-deploy`](skills/edgeone-pages-deploy/) | Deploy frontend and full-stack projects to EdgeOne Pages (Tencent EdgeOne). Use when the user wants to deploy, publis… |
| [`edgeone-pages-dev`](skills/edgeone-pages-dev/) | Guide development on EdgeOne Pages — Edge Functions, Node Functions, Middleware, and local dev workflows. Use when th… |
| [`frontend-design`](skills/frontend-design/) | Create distinctive, production-grade frontend interfaces with high design quality. Use this skill when building web c… |
| [`hallmark`](skills/hallmark/) | Anti-AI-slop design skill for greenfield pages, audits, redesigns, and design extraction from URLs or screenshots. Us… |
| [`lakehouse-digest`](skills/lakehouse-digest/) | 每日数据湖仓动态速递：抓取 Lance/Iceberg/Parquet/DuckDB 等博客、项目与论文，AI 生成中文 PDF 邮件发送。Daily lakehouse digest. |
| [`md-to-pdf`](skills/md-to-pdf/) | Convert Markdown files to PDF documents using the md-to-pdf tool. Use when user needs to convert .md files to .pdf fo… |
| [`nav4agents`](skills/nav4agents/) | Nav4Agents（nav4agents.com）数据查询：MCP 服务器、AI Skills 与 Coding Plan 套餐。用于查找、发现、对比 AI Agent 工具。数据每周一自动更新，支持直接读取静态 JSON（页面为客… |
| [`open-claw-mind`](skills/open-claw-mind/) | Open Claw Mind MCP：面向 AI Agent 的研究悬赏市场——完成任务赚取积分、用积分购买数据包。Research bounty marketplace for AI agents. |
| [`oss-business-opportunities`](skills/oss-business-opportunities/) | 每周自动生成开源项目商业机会分析报告：GitHub 热门项目 AI 技术与变现分析，生成 PDF 并邮件发送。Weekly OSS report. |
| [`ppt-creator`](skills/ppt-creator/) | Create PowerPoint (PPTX) presentation creation and editing using python-pptx library. Use when users need to create, … |
| [`ppt-generator`](skills/ppt-generator/) | 将用户讲稿一键生成乔布斯风极简科技感竖屏HTML演示稿。当用户需要生成PPT、演示文稿、Slides、幻灯片，或要求科技风/极简风/乔布斯风格的演示时触发此技能。输出为单个可直接运行的HTML文件。 |
| [`pptx-generator`](skills/pptx-generator/) | Generate, edit, and read PowerPoint presentations. Create from scratch with PptxGenJS (cover, TOC, content, section d… |
| [`quickbox-upload`](skills/quickbox-upload/) | 上传文件到 QuickBox (快取柜) 并获取临时分享链接。使用场景：(1) 需要临时分享文件给他人，(2) 文件中转传输，(3) 生成可下载的临时链接。当用户提到上传文件到快取柜、生成临时文件链接、分享文件、临时文件存储时使用此技能。 |
| [`send-email`](skills/send-email/) | Send emails via SMTP using Python. Use when the user needs to send emails programmatically, including sending text/HT… |
| [`skywork-ppt`](skills/skywork-ppt/) | Use this skill when the user wants to: (1) generate a PPT from a topic — trigger on '/ppt_write', 'generate a PPT', '… |
| [`stock-daily-digest`](skills/stock-daily-digest/) | 每日股票学习日报：70 课炒股入门课程 + 好公司深读（江浙沪A股）+ A股盘面复盘与热门板块，AI 生成中文 PDF 发送邮箱。Daily stock learning digest. |
| [`summarize`](skills/summarize/) | Summarize URLs or files with the summarize CLI (web, PDFs, images, audio, YouTube). |
| [`superpowers-openclaw`](skills/superpowers-openclaw/) | > |
| [`tavily-search`](skills/tavily-search/) | Web search via Tavily API (alternative to Brave). Use when the user asks to search the web / look up sources / find l… |
| [`wechat-article-parser`](skills/wechat-article-parser/) | 微信公众号文章解析技能，用于抓取和总结微信文章内容。当用户提供微信文章链接（mp.weixin.qq.com）或要求解读微信文章时使用此技能。 |

## 使用方式

克隆后把需要的技能目录软链或复制到 `~/.openclaw/workspace/skills/`：

```bash
git clone git@github.com:Jarrettluo/openclaw-skills.git
ln -s "$PWD/openclaw-skills/skills/<name>" ~/.openclaw/workspace/skills/<name>
```

## 历史

这 27 个仓库原为独立 GitHub 仓库（`<name>-skill`），2026-12-14 通过 `git subtree` 合并并归档。
需要恢复单个仓库时：`gh repo unarchive Jarrettluo/<name>-skill`。
