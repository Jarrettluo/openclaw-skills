#!/usr/bin/env python3
"""
Create PowerPoint presentations from simple content or Markdown files.
"""

import argparse
import sys
from pathlib import Path

try:
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN
except ImportError:
    print("Error: python-pptx library not installed.")
    print("Install with: pip install python-pptx")
    sys.exit(1)


def create_presentation(title="Presentation", output_path="presentation.pptx", markdown_file=None, theme="blue"):
    """Create a PowerPoint presentation."""
    
    # Theme colors
    themes = {
        "blue": RGBColor(31, 78, 120),
        "green": RGBColor(27, 125, 70),
        "red": RGBColor(185, 28, 28),
        "purple": RGBColor(102, 51, 153)
    }
    accent_color = themes.get(theme, themes["blue"])
    
    # Create presentation
    prs = Presentation()
    
    # Title slide
    slide_layout = prs.slide_layouts[0]
    slide = prs.slides.add_slide(slide_layout)
    title_shape = slide.shapes.title
    subtitle_shape = slide.placeholders[1]
    
    title_shape.text = title
    
    # Customize title color
    if hasattr(title_shape.text_frame.paragraphs[0], 'font'):
        title_shape.text_frame.paragraphs[0].font.color.rgb = accent_color
    
    if markdown_file:
        # Parse Markdown file
        with open(markdown_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        slides_content = parse_markdown(content)
        
        for slide_title, slide_body in slides_content:
            add_content_slide(prs, slide_title, slide_body, accent_color)
    else:
        # Add default slides
        subtitle_shape.text = "Created with ppt-creator"
        
        # Add a sample content slide
        add_content_slide(prs, "Welcome", [
            "This is a sample presentation",
            "Use --markdown to load content from a file",
            "Enjoy your presentation!"
        ], accent_color)
    
    # Save
    prs.save(output_path)
    print(f"Presentation saved to: {output_path}")


def parse_markdown(content):
    """Parse Markdown content into slides."""
    lines = content.split('\n')
    slides = []
    current_title = ""
    current_body = []
    
    for line in lines:
        line = line.rstrip()
        
        if line.startswith('# '):
            # Main title - becomes first slide title
            if current_title:
                slides.append((current_title, current_body))
            current_title = line[2:].strip()
            current_body = []
        elif line.startswith('## '):
            # New slide
            if current_title:
                slides.append((current_title, current_body))
            current_title = line[3:].strip()
            current_body = []
        elif line.startswith('### '):
            # Subtitle
            current_body.append(f"**{line[4:].strip()}**")
        elif line.startswith('- ') or line.startswith('* '):
            # Bullet point
            current_body.append(line[2:].strip())
        elif line.strip():
            # Regular text
            current_body.append(line.strip())
    
    # Add the last slide
    if current_title:
        slides.append((current_title, current_body))
    
    return slides


def add_content_slide(prs, title, body_lines, accent_color):
    """Add a content slide to the presentation."""
    slide_layout = prs.slide_layouts[1]  # Title and Content
    slide = prs.slides.add_slide(slide_layout)
    
    # Set title
    title_shape = slide.shapes.title
    title_shape.text = title
    
    # Customize title color
    if hasattr(title_shape.text_frame.paragraphs[0], 'font'):
        title_shape.text_frame.paragraphs[0].font.color.rgb = accent_color
    
    # Set body content
    if body_lines:
        body_shape = slide.placeholders[1]
        tf = body_shape.text_frame
        tf.text = ""  # Clear default text
        
        for i, line in enumerate(body_lines):
            if i == 0:
                p = tf.paragraphs[0]
            else:
                p = tf.add_paragraph()
            
            p.text = line
            
            # Bullet points for lines that look like list items
            if not line.startswith('**'):
                p.level = 1


def main():
    parser = argparse.ArgumentParser(description='Create PowerPoint presentations.')
    parser.add_argument('--title', default='My Presentation', help='Presentation title')
    parser.add_argument('--output', default='presentation.pptx', help='Output file path')
    parser.add_argument('--markdown', help='Path to Markdown file with content')
    parser.add_argument('--theme', choices=['blue', 'green', 'red', 'purple'], default='blue', help='Color theme')
    
    args = parser.parse_args()
    
    create_presentation(
        title=args.title,
        output_path=args.output,
        markdown_file=args.markdown,
        theme=args.theme
    )


if __name__ == '__main__':
    main()
