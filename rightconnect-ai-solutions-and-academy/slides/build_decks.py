"""Generate the RightConnect AI Academy PowerPoint decks.

Usage:
    python build_decks.py            # build both decks
    python build_decks.py --only free
    python build_decks.py --only paid
"""

import argparse
import re
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

import config
import content_free_webinar
import content_paid_program

NAVY = RGBColor(0x0F, 0x17, 0x2A)
BLUE = RGBColor(0x25, 0x63, 0xEB)
LIGHT_BLUE = RGBColor(0xBF, 0xDB, 0xFE)
GREEN = RGBColor(0x05, 0x96, 0x69)
RED = RGBColor(0xDC, 0x26, 0x26)
TEXT = RGBColor(0x1F, 0x29, 0x37)
MUTED = RGBColor(0x6B, 0x72, 0x80)
PANEL = RGBColor(0xF1, 0xF5, 0xF9)
ROW_ALT = RGBColor(0xF8, 0xFA, 0xFC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
CODE_BG = RGBColor(0x1E, 0x29, 0x3B)
CODE_TEXT = RGBColor(0xE2, 0xE8, 0xF0)

FONT = "Calibri"
MONO = "Courier New"

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)
MARGIN = Inches(0.6)
CONTENT_TOP = Inches(1.45)
CONTENT_W = SLIDE_W - 2 * MARGIN
CONTENT_H = Inches(5.35)

OUTPUT_DIR = Path(__file__).resolve().parent / "output"


def add_rect(slide, left, top, width, height, color, shape=MSO_SHAPE.RECTANGLE):
    rect = slide.shapes.add_shape(shape, left, top, width, height)
    rect.fill.solid()
    rect.fill.fore_color.rgb = color
    rect.line.fill.background()
    rect.shadow.inherit = False
    return rect


def add_runs(paragraph, text, size, color, bold=False, font=FONT):
    """Add text to a paragraph; **double asterisks** mark bold segments."""
    for index, part in enumerate(re.split(r"\*\*", text)):
        if not part:
            continue
        run = paragraph.add_run()
        run.text = part
        run.font.size = Pt(size)
        run.font.bold = bold or index % 2 == 1
        run.font.color.rgb = color
        run.font.name = font


def add_text(slide, left, top, width, height, lines, size=20, color=TEXT, bold=False,
             align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, font=FONT, spacing=0):
    box = slide.shapes.add_textbox(left, top, width, height)
    frame = box.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_left = frame.margin_right = Inches(0.05)
    frame.margin_top = frame.margin_bottom = Inches(0.03)
    for index, line in enumerate([lines] if isinstance(lines, str) else lines):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = align
        if spacing and index:
            paragraph.space_before = Pt(spacing)
        add_runs(paragraph, line, size, color, bold, font)
    return box


def set_bullet(paragraph, level, color):
    indent = Inches(0.35 + 0.4 * level)
    p_pr = paragraph._p.get_or_add_pPr()
    p_pr.set("marL", str(Emu(indent)))
    p_pr.set("indent", str(-Emu(Inches(0.3))))
    bullet_color = p_pr.makeelement(qn("a:buClr"), {})
    srgb = bullet_color.makeelement(qn("a:srgbClr"), {"val": str(color)})
    bullet_color.append(srgb)
    p_pr.append(bullet_color)
    p_pr.append(p_pr.makeelement(qn("a:buChar"), {"char": "•" if level == 0 else "–"}))


def add_bullets(slide, left, top, width, height, items, size=22, color=TEXT):
    box = slide.shapes.add_textbox(left, top, width, height)
    frame = box.text_frame
    frame.word_wrap = True
    for index, item in enumerate(items):
        level = 1 if item.startswith("-- ") else 0
        text = item[3:] if level else item
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.space_before = Pt(0 if index == 0 else (6 if level else 14))
        set_bullet(paragraph, level, BLUE)
        add_runs(paragraph, text, size - 3 if level else size, MUTED if level else color)
    return box


def set_background(slide, color):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = color


def set_notes(slide, notes):
    if notes:
        slide.notes_slide.notes_text_frame.text = notes


class DeckBuilder:
    def __init__(self, footer):
        self.prs = Presentation()
        self.prs.slide_width = SLIDE_W
        self.prs.slide_height = SLIDE_H
        self.footer = footer

    def _blank(self):
        return self.prs.slides.add_slide(self.prs.slide_layouts[6])

    def _content_slide(self, title, subtitle=None):
        slide = self._blank()
        set_background(slide, WHITE)
        add_rect(slide, 0, 0, Inches(0.18), SLIDE_H, BLUE)
        add_text(slide, MARGIN, Inches(0.4), CONTENT_W, Inches(0.8), title, size=32, color=NAVY, bold=True)
        if subtitle:
            add_text(slide, MARGIN, Inches(1.0), CONTENT_W, Inches(0.4), subtitle, size=16, color=MUTED)
        add_rect(slide, MARGIN, Inches(1.32) if not subtitle else Inches(1.42), Inches(1.2), Inches(0.05), BLUE)
        add_text(slide, MARGIN, SLIDE_H - Inches(0.5), Inches(8), Inches(0.35), self.footer, size=11, color=MUTED)
        number = len(self.prs.slides)
        add_text(slide, SLIDE_W - MARGIN - Inches(1), SLIDE_H - Inches(0.5), Inches(1), Inches(0.35),
                 str(number), size=11, color=MUTED, align=PP_ALIGN.RIGHT)
        return slide

    def title(self, title, subtitle="", meta="", kicker="", notes=""):
        slide = self._blank()
        set_background(slide, NAVY)
        add_rect(slide, 0, SLIDE_H - Inches(0.25), SLIDE_W, Inches(0.25), BLUE)
        if kicker:
            add_text(slide, Inches(0.9), Inches(1.5), Inches(11), Inches(0.5), kicker.upper(),
                     size=16, color=LIGHT_BLUE, bold=True)
        add_text(slide, Inches(0.9), Inches(2.1), Inches(11.5), Inches(1.4), title, size=54, color=WHITE, bold=True)
        if subtitle:
            add_text(slide, Inches(0.9), Inches(3.45), Inches(11.5), Inches(1), subtitle, size=28, color=LIGHT_BLUE)
        if meta:
            add_text(slide, Inches(0.9), Inches(5.0), Inches(11.5), Inches(1.2), meta, size=20, color=WHITE, spacing=6)
        set_notes(slide, notes)

    def section(self, kicker, title, subtitle="", color="blue", notes=""):
        slide = self._blank()
        set_background(slide, {"blue": BLUE, "green": GREEN, "navy": NAVY}[color])
        add_text(slide, Inches(0.9), Inches(2.2), Inches(11.5), Inches(0.5), kicker.upper(), size=18, color=WHITE, bold=True)
        add_text(slide, Inches(0.9), Inches(2.8), Inches(11.5), Inches(1.6), title, size=48, color=WHITE, bold=True)
        if subtitle:
            add_text(slide, Inches(0.9), Inches(4.5), Inches(11.5), Inches(1.2), subtitle, size=24, color=WHITE)
        set_notes(slide, notes)

    def bullets(self, title, items, subtitle=None, size=24, notes=""):
        slide = self._content_slide(title, subtitle)
        add_bullets(slide, MARGIN, CONTENT_TOP + Inches(0.15), CONTENT_W, CONTENT_H, items, size=size)
        set_notes(slide, notes)

    def cards(self, title, cards, subtitle=None, columns=2, notes=""):
        slide = self._content_slide(title, subtitle)
        rows = (len(cards) + columns - 1) // columns
        gap = Inches(0.3)
        top = CONTENT_TOP + Inches(0.2)
        width = int((CONTENT_W - gap * (columns - 1)) / columns)
        height = int((CONTENT_H - Inches(0.3) - gap * (rows - 1)) / rows)
        for index, (heading, body) in enumerate(cards):
            left = MARGIN + (index % columns) * (width + gap)
            card_top = top + (index // columns) * (height + gap)
            add_rect(slide, left, card_top, width, height, PANEL, MSO_SHAPE.ROUNDED_RECTANGLE).adjustments[0] = 0.08
            add_rect(slide, left, card_top, Inches(0.1), height, BLUE)
            box = add_text(slide, left + Inches(0.3), card_top + Inches(0.2), width - Inches(0.5),
                           height - Inches(0.3), heading, size=20 if columns > 2 else 22, color=NAVY, bold=True)
            body_paragraph = box.text_frame.add_paragraph()
            body_paragraph.space_before = Pt(8)
            add_runs(body_paragraph, body, 17, TEXT)
        set_notes(slide, notes)

    def table(self, title, headers, rows, subtitle=None, col_widths=None, size=17, notes=""):
        slide = self._content_slide(title, subtitle)
        row_h = Inches(0.55)
        shape = slide.shapes.add_table(len(rows) + 1, len(headers), MARGIN, CONTENT_TOP + Inches(0.2),
                                       CONTENT_W, row_h * (len(rows) + 1))
        table = shape.table
        weights = col_widths or [1] * len(headers)
        for index, weight in enumerate(weights):
            table.columns[index].width = int(CONTENT_W * weight / sum(weights))
        for r, values in enumerate([headers] + rows):
            for c, value in enumerate(values):
                cell = table.cell(r, c)
                cell.fill.solid()
                cell.fill.fore_color.rgb = BLUE if r == 0 else (ROW_ALT if r % 2 == 0 else WHITE)
                cell.margin_left = cell.margin_right = Inches(0.12)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                frame = cell.text_frame
                frame.word_wrap = True
                frame.paragraphs[0].text = ""
                add_runs(frame.paragraphs[0], value, size, WHITE if r == 0 else TEXT, bold=r == 0)
        set_notes(slide, notes)

    def code(self, title, code, caption="", subtitle=None, size=16, notes=""):
        slide = self._content_slide(title, subtitle)
        height = CONTENT_H - (Inches(0.7) if caption else Inches(0.2))
        panel = add_rect(slide, MARGIN, CONTENT_TOP + Inches(0.15), CONTENT_W, height, CODE_BG, MSO_SHAPE.ROUNDED_RECTANGLE)
        panel.adjustments[0] = 0.03
        add_text(slide, MARGIN + Inches(0.35), CONTENT_TOP + Inches(0.35), CONTENT_W - Inches(0.7), height - Inches(0.4),
                 code.strip("\n").split("\n"), size=size, color=CODE_TEXT, font=MONO)
        if caption:
            add_text(slide, MARGIN, CONTENT_TOP + Inches(0.25) + height, CONTENT_W, Inches(0.5),
                     caption, size=16, color=MUTED)
        set_notes(slide, notes)

    def compare(self, title, left_title, left_items, right_title, right_items, subtitle=None,
                left_color=RED, right_color=GREEN, notes=""):
        slide = self._content_slide(title, subtitle)
        gap = Inches(0.4)
        width = int((CONTENT_W - gap) / 2)
        top = CONTENT_TOP + Inches(0.2)
        height = CONTENT_H - Inches(0.3)
        for index, (heading, items, color) in enumerate(
                [(left_title, left_items, left_color), (right_title, right_items, right_color)]):
            left = MARGIN + index * (width + gap)
            add_rect(slide, left, top, width, height, PANEL, MSO_SHAPE.ROUNDED_RECTANGLE).adjustments[0] = 0.05
            add_rect(slide, left, top, width, Inches(0.7), color)
            add_text(slide, left + Inches(0.3), top + Inches(0.1), width - Inches(0.6), Inches(0.5),
                     heading, size=22, color=WHITE, bold=True, anchor=MSO_ANCHOR.MIDDLE)
            add_bullets(slide, left + Inches(0.2), top + Inches(0.9), width - Inches(0.4), height - Inches(1.1),
                        items, size=18)
        set_notes(slide, notes)

    def steps(self, title, steps, subtitle=None, caption="", notes=""):
        slide = self._content_slide(title, subtitle)
        gap = Inches(0.05)
        width = int((CONTENT_W - gap * (len(steps) - 1)) / len(steps))
        top = CONTENT_TOP + Inches(1.2)
        for index, (label, detail) in enumerate(steps):
            left = MARGIN + index * (width + gap)
            shape = MSO_SHAPE.PENTAGON if index == 0 else MSO_SHAPE.CHEVRON
            arrow = add_rect(slide, left, top, width, Inches(1.2), BLUE if index % 2 == 0 else NAVY, shape)
            frame = arrow.text_frame
            frame.word_wrap = True
            frame.margin_left = frame.margin_right = Inches(0.18 if index else 0.08)
            frame.vertical_anchor = MSO_ANCHOR.MIDDLE
            paragraph = frame.paragraphs[0]
            paragraph.alignment = PP_ALIGN.CENTER
            add_runs(paragraph, label, 16 if len(steps) <= 5 else 14 if len(steps) == 6 else 13, WHITE, bold=True)
            add_text(slide, left + Inches(0.1), top + Inches(1.45), width - Inches(0.2), Inches(1.8),
                     detail, size=14, color=TEXT, align=PP_ALIGN.CENTER)
        if caption:
            add_text(slide, MARGIN, CONTENT_TOP + Inches(4.4), CONTENT_W, Inches(0.8), caption,
                     size=20, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
        set_notes(slide, notes)

    def build(self, slides):
        for spec in slides:
            spec = dict(spec)
            getattr(self, spec.pop("type"))(**spec)
        return self.prs


def build(name, footer, slides, filename):
    OUTPUT_DIR.mkdir(exist_ok=True)
    path = OUTPUT_DIR / filename
    DeckBuilder(footer).build(slides).save(path)
    print(f"Created {name}: {path} ({len(slides)} slides)")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", choices=["free", "paid"], help="Build only one deck")
    args = parser.parse_args()

    if args.only in (None, "free"):
        build("free webinar deck", f"{config.BRAND} · Free webinar",
              content_free_webinar.slides(), "01-free-webinar-idea-to-app.pptx")
    if args.only in (None, "paid"):
        build("paid program deck", f"{config.BRAND} · {config.PROGRAM_NAME}",
              content_paid_program.slides(), "02-paid-program-idea-to-app.pptx")


if __name__ == "__main__":
    main()
