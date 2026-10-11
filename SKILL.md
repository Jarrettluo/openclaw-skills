---
name: "cjk-pdf-report"
description: "从 Markdown 生成精美中文 PDF 报告：目录点线页码、封面、页眉页脚、程序化 SVG 架构图、渲染质量校验。"
version: "v1"
---

# 中文 PDF 报告生成流水线（pandoc + WeasyPrint）

把 Markdown（方案/报告/白皮书）转换为排版精良、可直接分发（微信/邮件）的 **中文 PDF**，支持：
封面、自动目录（点线 + 页码）、章节编号、表格/代码块样式、页眉页脚、程序化生成的 SVG 架构图。

## 何时使用

- 用户要求「做成一个完整的方案/报告/文档」并希望有目录、章节、架构图；
- 需要把已有的 Markdown 内容转成正式 PDF（而非纯文本/HTML）；
- 本机无 macOS/Word 环境，需要纯命令行可复现的构建流水线。

## 前置检查（先跑一遍）

```bash
# 1) 工具链
command -v pandoc weasyprint pdftoppm pdftotext pdfinfo
# 2) 中文字体（必须有）
fc-list :lang=zh | head -5            # 期望 Noto Sans CJK SC 等
fc-list | grep -i emoji | head -3     # 期望 NotoColorEmoji.ttf（用于正文彩色 emoji）
```

已知本机情况（2026-10 实测）：
- 可用：pandoc、weasyprint 68、pdftoppm/pdfinfo、Noto Sans/Serif CJK、NotoColorEmoji；
- **不可用**：`md-to-pdf`（puppeteer Chrome 缓存损坏，不要用）、rsvg-convert / inkscape / cairosvg（未安装，不需要）。
- WeasyPrint 原生支持内联/外链 SVG 渲染，无需外部转换器。

## 流水线总览

```
[1] 生成 SVG 架构图（纯 Python 拼字符串，零依赖）      → diagrams/figN-*.svg
[2] 组装 Markdown（封面/参考/图片改为绝对 file:// 路径）→ build_content.md
[3] pandoc: md → html5（--toc --number-sections …）     → build/doc.html
[4] weasyprint: html → pdf（style.css 控制排版）        → exports/xxx.pdf
[5] 质量校验（渲染 PNG + 视觉检查 + 文本抽查）           → 通过/修复循环
```

## 步骤 1：生成 SVG 架构图

用纯 Python 拼接 SVG 字符串（无依赖、完全可控）。要点：

- 统一用 `font-family="Noto Sans CJK SC"`；
- **SVG 文本中绝对不要放 emoji** ⚠️：WeasyPrint 的 SVG 渲染器遇 emoji 会报
  `ERROR: Failed to render SVG image ...` 并**整张图丢弃**（实测复现，v2/v3 变体均崩，纯中文 OK）。
  图表里的图标语义改用纯文字表达（如「数据采集与回传」而不加 📡）。
- 提供小工具函数：`box()`（圆角矩形+文字）、`arrow()`（带箭头的线）、
  `hpath()`（折线路径+箭头）、`layer()`（虚线泳道框）；
- 覆盖全图后做边界自检：所有 rect/text/circle 坐标应在 viewBox 内。

（本次实测示例：5 张图——分层总体架构、端到端闭环、标注流程、版本分支、训练集流水线。）

## 步骤 2：组装与路径处理

- 图片引用写成 **绝对路径**：`<img src="diagrams/fig1.svg"/>` → `src="file:///ABS/PATH/diagrams/fig1.svg"`。
  原因：HTML 产物放在 `build/` 子目录时相对路径会失效（实测报 `URLError`）。
- 封面用独立 HTML 片段，经 pandoc `--include-before-body=cover.html` 注入；
- 移除正文大标题重复（pandoc 会自动编号，手写编号要去掉防重复）。

## 步骤 3：pandoc 转换（关键参数）

```bash
pandoc build_content.md \
  -f markdown+raw_html+header_attributes+fenced_code_blocks+pipe_tables \
  -t html5 -s \
  --toc --toc-depth=2 --number-sections --section-divs \
  --include-before-body=cover.html \
  --metadata title="文档标题" --metadata lang=zh-CN \
  -o build/doc.html
```

- `raw_html`：允许内嵌 `<figure><svg>` 与 callout div；
- `--section-divs`：生成 section 结构，便于 CSS 分页控制；
- 顶部会生成隐藏的 `#title-block-header`（CSS 里 `display:none`）。

## 步骤 4：WeasyPrint 渲染（style.css 要点）

```bash
LC_ALL=C.UTF-8 weasyprint build/doc.html out.pdf -s style.css
```

样式模板见 `templates/style.css`，核心技巧：

- **点线目录 + 真实页码**（WeasyPrint 支持）：
  ```css
  nav#TOC a::after { content: leader(".") target-counter(attr(href), page); }
  ```
- **页眉页脚**：`@page { @top-right { content: "..." } @bottom-center { content: "第 " counter(page) " 页 / 共 " counter(pages) " 页" } }`；`@page :first` 清空；
- **彩色 emoji（正文）**：`@font-face` 引 `NotoColorEmoji.ttf` + `unicode-range` 限定 emoji 区段（防数字被拉宽），字族顺序 `"Noto Sans CJK SC", "EmojiFix", sans-serif`；
- **章节分页**：`h1 { page-break-before: always; }`（首个除外）；图/表 `page-break-inside: avoid`；
- **中文行内代码**：`Noto Sans Mono CJK SC`。

## 步骤 5：质量校验（必须做，不通过就修）

```bash
pdfinfo out.pdf | grep -E "Pages|Page size"          # 页数/纸张
pdffonts out.pdf | head                              # 确认 CJK 字体已嵌入
pdftotext out.pdf - | grep -c "占位\|TODO\|失败"      # 抽查（应为 0）
pdftoppm -png -r 70 out.pdf /tmp/qa                  # 渲染为图逐页抽查
```

- **视觉检查**：逐页看（人工或用视觉模型）：文字重叠/出框、图题、表格边框、点线目录、页眉页脚；
- 视觉模型不可用时用像素分析兜底：检查图表特征色（如蓝/绿/琥珀）像素数确认图未被丢弃；页面左右边缘"墨迹"像素确认无溢出；
- stderr 中不得有 `Failed to render` / `Failed to load image`（有则按上文坑位修复）。

## 常见坑位速查

| 症状 | 根因 | 修复 |
|------|------|------|
| `Failed to render SVG image`，图消失 | SVG 文本含 emoji | 去掉 emoji（换纯文字）；正文 emoji 走 HTML 文本 |
| `Failed to load image ... URLError` | 图片相对路径 + HTML 在子目录 | 改绝对 `file://` 路径 |
| 目录无页码/点线 | 缺 `target-counter`/`leader()` | 按模板 CSS 补 |
| 数字变宽/怪异 | emoji 字体未限定 unicode-range | 加 `unicode-range` |
| md-to-pdf 报 Could not find Chrome | puppeteer 缓存损坏 | 不要用；改用本流水线 |

## 交付习惯（与工作流配合）

- 产物放 `exports/` 并保留全部源文件（`doc.md`、`diagrams/`、`style.css`、`build.sh`），支持改动后一键重建；
- 交付时优先用消息工具直接发 PDF 文件 + 简短要点说明；
- 完成后把构建命令与坑位经验写回工作区笔记。
