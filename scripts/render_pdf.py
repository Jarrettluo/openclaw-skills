#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""股票学习日报 · Markdown → PDF 渲染（与日报同款样式）

用法：python3 render_pdf.py <input.md> <output.pdf>
"""
import sys

import markdown
from weasyprint import HTML

MD_FILE = sys.argv[1]
PDF_FILE = sys.argv[2]

with open(MD_FILE, 'r', encoding='utf-8') as f:
    md_content = f.read()

html = markdown.markdown(md_content, extensions=['tables', 'fenced_code'])

html_full = f'''<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>股票学习日报</title>
    <style>
        @font-face {{
            font-family: "EmojiFont";
            src: local("Noto Color Emoji"), local("Apple Color Emoji"), local("Segoe UI Emoji");
            unicode-range: U+1F000-1FAFF, U+2190-21FF, U+2300-23FF, U+2600-27BF, U+2B00-2BFF, U+FE0F, U+200D, U+20E3;
        }}
        @page {{
            size: A4;
            margin: 2cm 1.8cm;
            @bottom-center {{
                content: "股票学习日报 · 仅用于学习参考，不构成投资建议 · 第 " counter(page) " / " counter(pages) " 页";
                font-size: 8.5px;
                color: #94a3b8;
                font-family: "Noto Sans CJK SC", sans-serif;
            }}
        }}
        body {{ font-family: "Noto Sans CJK SC", "WenQuanYi Micro Hei", "EmojiFont", sans-serif;
               margin: 0; line-height: 1.75; color: #1e293b; font-size: 14px; }}
        h1 {{ color: #0f4c81; border-bottom: 3px solid #2563eb; padding-bottom: 12px; font-size: 24px; }}
        h2 {{ color: #1e40af; margin-top: 30px; border-left: 4px solid #2563eb; padding-left: 10px; font-size: 18px;
              break-after: avoid; page-break-after: avoid; }}
        h3 {{ color: #334155; font-size: 15px; margin-top: 20px; }}
        code {{ background: #f1f5f9; padding: 2px 6px; border-radius: 3px; font-family: "Consolas", monospace; font-size: 12px; }}
        table {{ border-collapse: collapse; width: 100%; margin: 18px 0; font-size: 12.5px; }}
        th, td {{ border: 1px solid #cbd5e1; padding: 7px 10px; text-align: left; }}
        th {{ background: #eff6ff; font-weight: bold; color: #1e40af; }}
        tr:nth-child(even) {{ background: #f8fafc; }}
        blockquote {{ border-left: 4px solid #2563eb; margin: 16px 0; padding: 10px 16px; background: #f0f7ff; color: #475569; }}
        a {{ color: #1d4ed8; text-decoration: none; }}
        hr {{ border: none; border-top: 1px solid #e2e8f0; margin: 28px 0; }}
        ul {{ padding-left: 22px; }}
        li {{ margin: 5px 0; }}
        strong {{ color: #0f172a; }}
    </style>
</head>
<body>
{html}
</body>
</html>'''

HTML(string=html_full).write_pdf(PDF_FILE)
print(f"PDF 已生成: {PDF_FILE}")