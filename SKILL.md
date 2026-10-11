---
name: ppt-creator
description: Create PowerPoint (PPTX) presentation creation and editing using python-pptx library. Use when users need to create, edit, or generate PowerPoint presentations (.pptx files) for slides, presentations, decks, or slide decks.
---

# PPT Creator

使用 python-pptx 库创建和编辑 PowerPoint 演示文稿。

## 快速开始

### 安装依赖

```bash
pip install python-pptx
```

### 基本使用

使用 `scripts/create_ppt.py` 脚本创建演示文稿：

```bash
python scripts/create_ppt.py --title "我的演示" --output "output.pptx
```

## 脚本说明

### create_ppt.py - 创建简单演示文稿生成器

支持从 Markdown 格式内容创建幻灯片。

**使用方法：**

```bash
python scripts/create_ppt.py [选项]
```

**选项：**
- `--title`: 演示文稿标题
- `--output`: 输出文件路径（默认：presentation.pptx）
- `--markdown`: 从 Markdown 文件读取内容
- `--theme`: 主题颜色（blue, green, red, purple）

**示例：**

```bash
# 基本用法
python scripts/create_ppt.py --title "项目报告" --output report.pptx

# 从 Markdown 创建
python scripts/create_ppt.py --markdown content.md --output my-presentation.pptx
```

## Markdown 格式说明

Markdown 文件格式：

```markdown
# 主标题（第1张幻灯片

## 二级标题（新幻灯片）

- 列表项1
- 列表项2
- 列表项3

### 三级标题（子标题）

正文内容...

## 另一张幻灯片

更多内容...
```

## 编程接口

如需更复杂的需求，直接使用 python-pptx：

```python
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN

# 创建演示文稿
prs = Presentation()

# 添加标题幻灯片
slide_layout = prs.slide_layouts[0]
slide = prs.slides.add_slide(slide_layout)
title = slide.shapes.title
subtitle = slide.placeholders[1]
title.text = "Hello, World!"
subtitle.text = "python-pptx 很强大！"

# 添加内容幻灯片
slide_layout = prs.slide_layouts[1]
slide = prs.slides.add_slide(slide_layout)
shapes = slide.shapes
title_shape = shapes.title
body_shape = shapes.placeholders[1]
title_shape.text = "Adding a Bullet Slide"
tf = body_shape.text_frame
tf.text = "Find the bullet slide layout"

p = tf.add_paragraph()
p.text = "Use _TextFrame.text for first bullet"
p.level = 1

p = tf.add_paragraph()
p.text = "Use _TextFrame.add_paragraph() for subsequent bullets"
p.level = 2

# 保存
prs.save('test.pptx')
```
