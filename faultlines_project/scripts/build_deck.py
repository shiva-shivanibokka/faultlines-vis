#!/usr/bin/env python
"""Render the defence deck from deck_content.py and deck_figures.py.

    python scripts/build_deck.py
    python scripts/build_deck.py --out some/other.pptx

Content lives in deck_content.py; every study figure in it is a {{placeholder}}
resolved here from summary.json or from the thesis. Nothing in this file
decides what the deck says -- only how it looks.

Design: 13.333 x 7.5in widescreen, white ground, one accent. Text is set in
Segoe UI, which ships with Windows PowerPoint, so the deck opens on the
examiner's machine looking the way it looks here.

Figures come from presentation/figures/, which crop_figures.py produces. The
uncropped thesis figures are full-page captures and are illegible at slide
size; see that script for why.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import deck_content as C                      # noqa: E402
from deck_figures import figures, substitute   # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FIGDIR = ROOT / "presentation"
OUT = ROOT / "presentation" / "FaultLines-defence.pptx"
# The deck as it is presented: everything up to the Backup divider and
# nothing after it. Rehearsing against the full file means timing a talk
# that is twice the length of the talk, and the slide numbers in the
# corner are the same in both, so a note that says "slide 23" still finds
# slide 23.
OUT_TEST = ROOT / "presentation" / "FaultLines-defence-test.pptx"

W, H = Inches(13.333), Inches(7.5)
MARGIN = Inches(0.78)
BODY_W = W - 2 * MARGIN
FOOT_Y = H - Inches(0.62)
ACCENT_H = Inches(0.78)
# How far a table may be squeezed before the build complains instead.
# 0.78 takes 13.5pt body type to 10.5pt, which is still readable on a
# projector; below that the honest answer is that the slide is too full.
FIT_FLOOR_TABLE = 0.78

FONT = "Segoe UI"


def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h)


def smart(s: str) -> str:
    """Typographic apostrophe. 'model's' reads as a straight quote otherwise."""
    return s.replace("'", "’")


# --------------------------------------------------------------------------
# primitives
# --------------------------------------------------------------------------
def textbox(slide, left, top, width, height, anchor=None):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    if anchor is not None:
        tf.vertical_anchor = anchor
    return tf


def para(tf, text, *, size, color, bold=False, font=FONT, space_after=0,
         space_before=0, align=PP_ALIGN.LEFT, first=False, line=None):
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    p.alignment = align
    p.space_after = Pt(space_after)
    p.space_before = Pt(space_before)
    if line:
        p.line_spacing = line
    # *emphasis* becomes a bold run rather than literal asterisks, which is
    # what the first build put on the slides.
    for i, piece in enumerate(smart(text).split("*")):
        if not piece:
            continue
        run = p.add_run()
        run.text = piece
        run.font.size = Pt(size)
        run.font.bold = bold or (i % 2 == 1)
        run.font.name = font
        run.font.color.rgb = rgb(color)
    return p


def rect(slide, left, top, width, height, fill, line=None):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
    sh.fill.solid()
    sh.fill.fore_color.rgb = rgb(fill)
    if line:
        sh.line.color.rgb = rgb(line)
        sh.line.width = Pt(0.75)
    else:
        sh.line.fill.background()
    sh.shadow.inherit = False
    return sh


def blank(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


# --------------------------------------------------------------------------
# slide furniture
# --------------------------------------------------------------------------
def header(slide, kicker, title):
    y = Inches(0.52)
    if kicker:
        tf = textbox(slide, MARGIN, y, BODY_W, Inches(0.26))
        para(tf, kicker.upper(), size=11.5, color=C.CRIMSON, bold=True,
             first=True)
        y += Inches(0.34)
    # How many lines the title will take, which decides where the rule under
    # it goes. 56 characters was too generous at 29pt bold: a 55-character
    # title fitted one line in the PDF export but wrapped in PowerPoint, and
    # the second line landed on the rule, striking the last word through.
    # Over-estimating costs half an inch of headroom; under-estimating draws
    # a line through the title, so this errs toward the cheaper mistake.
    lines = 1 + len(title) // 50
    tf = textbox(slide, MARGIN, y, BODY_W, Inches(0.56) * lines)
    para(tf, title, size=29, color=C.INK, bold=True, first=True, line=0.95)
    y += Inches(0.5) * lines
    rect(slide, MARGIN, y + Inches(0.16), Inches(1.05), Pt(2.5), C.CRIMSON)
    return y + Inches(0.44)


def est_bullets_height(bullets, width) -> Emu:
    """Rough height of a bullet block, for vertical placement.

    The characters-per-inch figures are measured off rendered slides: about
    9.3 at the 16.5pt level-0 size and 10.4 at the 14.5pt sub-point size, the
    sub-points losing roughly five characters to their indent. A generous
    number here is not harmless -- it under-counts the lines, the shrink
    never fires, and the block runs off the bottom of the slide, which is
    what the Finding 5 slide did before these were calibrated.
    """
    inches = width / Inches(1)
    total = 0.0
    for text, level in bullets:
        per_line = inches * 9.3 if level == 0 else inches * 10.4 - 5
        n = max(1, int(-(-len(text) // max(12, per_line))))
        total += n * (0.265 if level == 0 else 0.245) + (0.155 if level == 0
                                                         else 0.10)
    return Inches(total)


def body_bullets(slide, bullets, top, width, bottom, f, accent_last=False,
                 where=""):
    """Bullets, vertically centred in the space between top and bottom.

    The bullets carry sub-points now, so a block can want more room than the
    slide has. Rather than letting it run off the bottom edge -- which is what
    the first build did, silently -- the type scales down to fit, and anything
    that would need to shrink past SHRINK_FLOOR is reported so the text can be
    cut instead of squinted at.
    """
    SHRINK_FLOOR = 0.86
    bullets = [(substitute(t, f), lv) for t, lv in bullets]
    avail = bottom - top
    need = est_bullets_height(bullets, width)
    scale = 1.0
    if need > avail and avail > 0:
        scale = max(SHRINK_FLOOR, avail / need)
        if avail / need < SHRINK_FLOOR:
            print(f"  TIGHT  {where or 'slide'}: bullets need "
                  f"{need / Inches(1):.2f}in in {avail / Inches(1):.2f}in "
                  f"-- cut a line rather than shrink further")
        need = int(need * scale)
    # Centred, but biased upward: a block centred exactly between the rule and
    # the slide foot reads as floating, because the header above it is already
    # top-weighted.
    y = top + max(0, int((avail - need) * 0.38))
    tf = textbox(slide, MARGIN, y, width, max(need, Inches(0.4)))
    n = len(bullets)
    for i, (text, level) in enumerate(bullets):
        last = accent_last and i == n - 1
        if level == 0:
            para(tf, text, size=16.5 * scale,
                 color=C.CRIMSON if last else C.INK,
                 bold=last, first=(i == 0), space_after=10 * scale, line=1.11)
        else:
            para(tf, "—  " + text, size=14.5 * scale, color=C.MUTED,
                 first=(i == 0), space_after=6 * scale, line=1.09)
            tf.paragraphs[-1].level = 1
    return y + need


def slide_reflist(prs, sl, f):
    """The bibliography, two columns, titles read from Bibi.bib.

    Nothing here is typed: deck_content.py says only which key belongs to
    which group, and the label and title come from the file the thesis
    actually cites.
    """
    from deck_figures import bib_entries, cite_label, clip
    bib = bib_entries()
    s = blank(prs)
    top = header(s, sl.get("kicker"), substitute(sl["title"], f))
    bottom = H - Inches(0.5)
    rows = sl["entries"]
    half = -(-len(rows) // 2)
    colw = int((BODY_W - Inches(0.4)) / 2)
    for col in (0, 1):
        chunk = rows[col * half:(col + 1) * half]
        if not chunk:
            continue
        x = MARGIN + col * (colw + Inches(0.4))
        tf = textbox(s, x, top, colw, bottom - top)
        for i, key in enumerate(chunk):
            if key not in bib:
                raise AssertionError(
                    f"the appendix cites {key!r}, which is not in Bibi.bib")
            p = para(tf, cite_label(key), size=11.5, color=C.INK, bold=True,
                     first=(i == 0), space_before=0 if i == 0 else 7)
            run = p.add_run()
            run.text = "  " + clip(smart(bib[key]), 70)
            run.font.size = Pt(10.5)
            run.font.name = FONT
            run.font.color.rgb = rgb(C.MUTED)
    return s


def slide_steps(prs, sl, f):
    """A numbered procedure: what happens first, then next.

    Used where a slide describes a pipeline rather than makes a claim. A
    bulleted list of the same content reads as four independent assertions;
    numbering says that the order matters, which for a method it does.
    """
    s = blank(prs)
    top = header(s, sl.get("kicker"), substitute(sl["title"], f))
    bottom = H - Inches(0.5)
    if sl.get("accent_note"):
        bottom -= ACCENT_H + Inches(0.3)
    if sl.get("footnote"):
        bottom -= Inches(0.35)
    steps = sl["steps"]
    rowh = int((bottom - top) / len(steps))
    box, gut = Inches(0.46), Inches(0.78)
    # Five steps have to share the room four steps had.
    big, small = (18, 14) if len(steps) <= 4 else (16.5, 13)
    for i, (name, says) in enumerate(steps, 1):
        y = top + (i - 1) * rowh + int((rowh - Inches(0.84)) / 2)
        rect(s, MARGIN, y + Inches(0.04), box, box, C.CRIMSON)
        tf = textbox(s, MARGIN, y + Inches(0.04), box, box,
                     anchor=MSO_ANCHOR.MIDDLE)
        para(tf, str(i), size=15, color="FFFFFF", bold=True, first=True,
             align=PP_ALIGN.CENTER)
        tf = textbox(s, MARGIN + gut, y, BODY_W - gut, Inches(0.82))
        para(tf, substitute(name, f), size=big, color=C.INK, bold=True,
             first=True, line=1.0)
        para(tf, substitute(says, f), size=small, color=C.MUTED,
             space_before=4, line=1.12)
    if sl.get("accent_note"):
        y = H - Inches(0.5) - ACCENT_H
        if sl.get("footnote"):
            y -= Inches(0.35)
        accent_bar(s, sl["accent_note"], f, y)
    if sl.get("footnote"):
        footnote(s, sl["footnote"], f)
    return s


def slide_index(prs, sl, f):
    """The agenda, as an index: a number, a section, what is in it.

    A list of six fragments does not tell a committee what is coming. Each
    row here names the section and then says in one line what that section
    will establish, so the agenda doubles as the roadmap.
    """
    s = blank(prs)
    top = header(s, sl.get("kicker"), substitute(sl["title"], f))
    bottom = H - Inches(0.5)
    items = sl["items"]
    rowh = int((bottom - top) / len(items))
    gut = Inches(0.92)
    # A descriptor that wraps to a second line runs into the next row's rule,
    # so the row is sized for one line and anything longer is reported rather
    # than quietly overlapped.
    chars = int((BODY_W - gut) / Inches(1) * 12.2)
    body = Inches(0.74)
    pad = int((rowh - body) / 2)
    for i, (num, name, says) in enumerate(items):
        y = top + i * rowh
        if i:
            rect(s, MARGIN, y, BODY_W, Pt(0.75), C.RULE)
        says = substitute(says, f)
        if len(says) > chars:
            print(f"  TIGHT  agenda row {num}: {len(says)} characters, "
                  f"{chars} fit on one line -- it will wrap into the rule")
        tf = textbox(s, MARGIN, y + pad, gut, Inches(0.5))
        para(tf, num, size=25, color=C.CRIMSON, bold=True, first=True,
             line=0.95)
        tf = textbox(s, MARGIN + gut, y + pad, BODY_W - gut, body)
        para(tf, substitute(name, f), size=19, color=C.INK, bold=True,
             first=True, line=1.0)
        para(tf, says, size=13.5, color=C.MUTED, space_before=5, line=1.1)
    return s


def stat_cards(slide, stats, top, f, width):
    gap = Inches(0.22)
    n = len(stats)
    cw = int((width - gap * (n - 1)) / n)
    ch = Inches(1.5)
    # Value type size from how much room each card actually has: three cards
    # beside a figure are half the width of three cards across the slide, and
    # a fixed size overflowed them.
    inches_w = cw / Inches(1)
    for i, (value, label) in enumerate(stats):
        x = MARGIN + i * (cw + gap)
        rect(slide, x, top, cw, ch, C.WASH)
        rect(slide, x, top, Pt(3), ch, C.CRIMSON)
        value = substitute(value, f)
        # The 1.85 here used to leave about a tenth of an inch of slack on a
        # five-character value in a third-width card -- enough in the PDF
        # export and not enough in PowerPoint, where "6.79%" spilled out of
        # its box. 1.62 keeps roughly a twelfth of the card as margin.
        fit = (inches_w - 0.5) / max(1, len(value)) * 72 * 1.62
        size = max(14, min(34, fit))
        tf = textbox(slide, x + Inches(0.22), top + Inches(0.2),
                     cw - Inches(0.36), Inches(1.1))
        para(tf, value, size=size, color=C.INK, bold=True, first=True,
             line=0.95)
        # A long label wraps to a second line inside a fixed-height card and
        # pushes itself out of the bottom, so it loses a point first.
        label = substitute(label, f)
        para(tf, label, size=9 if len(label) <= 24 else 8, color=C.MUTED,
             bold=True, space_before=5, line=1.05)
    return top + ch + Inches(0.28)


def add_table(slide, headers, rows, col_widths, top, bottom, f, width,
              where="a table"):
    nrows, ncols = len(rows) + 1, len(headers)

    def row_lines(cells, head=False):
        """Rendered lines in the tallest cell of a row.

        A table whose height is nrows * 0.44in is right only while every cell
        fits one line. Once a cell wraps, the table is taller than the number
        this returns to the caller, and whatever is placed below it lands on
        top of the last row -- which is what the Finding 6 table did to the
        bullet underneath it.
        """
        n = 1
        for j, text in enumerate(cells):
            per = max(8, int(width * col_widths[j] / Inches(1)
                             * (9.6 if head else 8.6)))
            got = sum(max(1, -(-len(seg) // per))
                      for seg in substitute(text, f).split("\n"))
            n = max(n, got)
        return n

    heights = [Inches(0.30 + 0.22 * row_lines(headers, head=True))]
    heights += [Inches(0.30 + 0.22 * row_lines(r)) for r in rows]
    height = sum(heights)

    # Shrink to fit. Measuring the rows stopped the table from overlapping
    # whatever sits BELOW it, but nothing stopped the table itself from
    # running off the bottom of the slide: a seven-row table under an accent
    # bar drew its last row underneath the bar, where it is simply gone. The
    # padding goes first and the type follows, with a floor -- past which the
    # table is not too tall, the slide has too much on it, and saying so is
    # more use than rendering something unreadable.
    avail = bottom - top
    scale = 1.0
    if height > avail:
        scale = max(FIT_FLOOR_TABLE, avail / height)
        heights = [int(h * scale) for h in heights]
        height = sum(heights)
        if height > avail:
            print(f"  TABLE TOO TALL on {where!r}: needs "
                  f"{height / Inches(1):.2f}in, has {avail / Inches(1):.2f}in "
                  f"-- drop a row or shorten the accent note")
    y = top + max(0, int((bottom - top - height) / 3))
    shape = slide.shapes.add_table(nrows, ncols, MARGIN, y, width, height)
    table = shape.table
    for i, h in enumerate(heights):
        table.rows[i].height = int(h)
    table.first_row = False
    table.horz_banding = False
    for j, frac in enumerate(col_widths):
        table.columns[j].width = Emu(int(width * frac))

    def fill_cell(cell, text, *, head=False, firstcol=False):
        cell.fill.solid()
        cell.fill.fore_color.rgb = rgb(C.INK if head else "FFFFFF")
        cell.margin_left = cell.margin_right = Inches(0.11)
        cell.margin_top = cell.margin_bottom = int(Inches(0.05) * scale)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf = cell.text_frame
        tf.word_wrap = True
        for k, ln in enumerate(substitute(text, f).split("\n")):
            para(tf, ln, size=round((12 if head else 13.5) * scale, 1),
                 color="FFFFFF" if head else C.INK,
                 bold=head or firstcol, first=(k == 0), line=1.05)

    for j, h in enumerate(headers):
        fill_cell(table.cell(0, j), h, head=True)
    for i, row in enumerate(rows, start=1):
        for j, val in enumerate(row):
            fill_cell(table.cell(i, j), val, firstcol=(j == 0))
    return y + height + Inches(0.2)


def image_right(slide, relpath, top, bottom, width=5.5):
    """Tall figure on the right. Returns the width left for text.

    `width` is narrower on slides whose text needs the room: every inch
    given to the figure costs the text column about nine characters a line,
    and a line too many is what pushes the last bullet off the slide.
    """
    path = FIGDIR / relpath
    if not path.exists():
        print(f"  MISSING FIGURE {relpath}")
        return BODY_W
    img_w = Inches(width)
    pic = slide.shapes.add_picture(str(path), W - MARGIN - img_w, top,
                                   width=img_w)
    maxh = bottom - top
    if pic.height > maxh:
        pic.width = int(pic.width * maxh / pic.height)
        pic.height = int(maxh)
        pic.left = int(W - MARGIN - pic.width)
    pic.top = int(top + (maxh - pic.height) / 2)
    return BODY_W - img_w - Inches(0.45)


def image_below(slide, relpath, top, bottom):
    """Wide figure filling the remaining width, centred in what is left."""
    path = FIGDIR / relpath
    if not path.exists():
        print(f"  MISSING FIGURE {relpath}")
        return
    pic = slide.shapes.add_picture(str(path), MARGIN, top, width=BODY_W)
    maxh = bottom - top
    if pic.height > maxh:
        pic.width = int(pic.width * maxh / pic.height)
        pic.height = int(maxh)
        pic.left = int(MARGIN + (BODY_W - pic.width) / 2)
    pic.top = int(top + (maxh - pic.height) / 2)


def accent_bar(slide, text, f, top):
    """The one bold line under a slide, in a bar of fixed height.

    Fixed height is the point -- every accent bar sits on the same baseline
    across the deck -- but it means a long line has nowhere to go and spills
    out of the bar. So the type shrinks to fit instead, down to a floor, and
    a line that still will not fit is reported rather than left overflowing.
    """
    text = substitute(text, f)
    rect(slide, MARGIN, top, BODY_W, ACCENT_H, "FDF2F4")
    rect(slide, MARGIN, top, Pt(3), ACCENT_H, C.CRIMSON)
    inner = BODY_W - Inches(0.55)
    size = 14.5
    # ~9.3 characters per inch at 14.5pt bold, the same figure the bullet
    # estimate is calibrated to; two lines is what the bar holds.
    for _ in range(6):
        lines = max(1, -(-len(text) // max(20, int(inner / Inches(1) * 9.3
                                                   * 14.5 / size))))
        if lines * size * 1.12 <= 46 or size <= 11.5:
            break
        size -= 0.5
    if lines * size * 1.12 > 46:
        print(f"  TIGHT  accent bar does not fit: {text[:48]}...")
    tf = textbox(slide, MARGIN + Inches(0.26), top + Inches(0.1),
                 inner, ACCENT_H - Inches(0.14), anchor=MSO_ANCHOR.MIDDLE)
    para(tf, text, size=size, color=C.INK, bold=True, first=True, line=1.1)


def page_number(slide, n, dark=False):
    """Slide number, top right, level with the kicker. On navy it goes light.

    Numbered from the title slide, so the number on screen, the page in the
    exported PDF and the slide in PowerPoint are always the same integer --
    which is the only property that makes it useful to refer to one.
    """
    tf = textbox(slide, W - MARGIN - Inches(1.0), Inches(0.5),
                 Inches(1.0), Inches(0.26))
    para(tf, str(n), size=10.5, color="5B6478" if dark else C.MUTED,
         first=True, align=PP_ALIGN.RIGHT)


def footnote(slide, text, f):
    tf = textbox(slide, MARGIN, FOOT_Y, BODY_W, Inches(0.42))
    para(tf, substitute(text, f), size=11.5, color=C.MUTED, first=True,
         line=1.1)


# --------------------------------------------------------------------------
# slide kinds
# --------------------------------------------------------------------------
def slide_title(prs, f):
    s = blank(prs)
    rect(s, 0, 0, W, H, C.INK)
    rect(s, MARGIN, Inches(2.42), Inches(1.5), Pt(3), C.CRIMSON)
    tf = textbox(s, MARGIN, Inches(2.72), Inches(10.6), Inches(1.9))
    para(tf, C.TITLE, size=42, color="FFFFFF", bold=True, first=True,
         line=1.02)
    para(tf, C.SUBTITLE, size=23, color="C6CCDA", space_before=10, line=1.05)
    tf = textbox(s, MARGIN, Inches(5.26), Inches(10.6), Inches(1.5))
    para(tf, C.AUTHOR, size=18, color="FFFFFF", bold=True, first=True)
    para(tf, C.DEGREE, size=12.5, color="9AA4BA", space_before=6)
    para(tf, C.UNIV, size=12.5, color="9AA4BA", space_before=2)
    para(tf, C.ADVISOR + "    ·    " + C.COMMITTEE, size=12.5,
         color="9AA4BA", space_before=10)
    return s


def slide_divider(prs, sl, f):
    s = blank(prs)
    rect(s, 0, 0, W, H, C.INK)
    rect(s, MARGIN, Inches(3.06), Inches(1.5), Pt(3), C.CRIMSON)
    tf = textbox(s, MARGIN, Inches(3.36), Inches(10.8), Inches(1.6))
    para(tf, sl["title"], size=38, color="FFFFFF", bold=True, first=True,
         line=1.02)
    if sl.get("sub"):
        para(tf, substitute(sl["sub"], f), size=16, color="9AA4BA",
             space_before=12, line=1.15)
    return s


def slide_closing(prs, sl, f):
    s = blank(prs)
    rect(s, 0, 0, W, H, C.INK)
    tf = textbox(s, MARGIN, Inches(2.5), Inches(11.4), Inches(2.6))
    para(tf, sl["title"], size=52, color="FFFFFF", bold=True, first=True)
    para(tf, sl["sub"], size=21, color=C.CRIMSON, bold=True, space_before=8)
    tf = textbox(s, MARGIN, Inches(5.0), Inches(11.4), Inches(1.8))
    for i, ln in enumerate(sl["lines"]):
        para(tf, substitute(ln, f), size=14, color="9AA4BA", first=(i == 0),
             space_after=7)
    return s


def slide_demo(prs, sl, f):
    s = blank(prs)
    top = header(s, sl["kicker"], substitute(sl["title"], f))
    rect(s, MARGIN, top, BODY_W, Inches(0.58), C.INK)
    tf = textbox(s, MARGIN + Inches(0.26), top, BODY_W - Inches(0.5),
                 Inches(0.58), anchor=MSO_ANCHOR.MIDDLE)
    para(tf, sl["url"], size=15, color="FFFFFF", bold=True, first=True)
    y = top + Inches(1.0)
    for i, step in enumerate(sl["steps"], 1):
        rect(s, MARGIN, y, Inches(0.44), Inches(0.44), C.CRIMSON)
        tf = textbox(s, MARGIN, y, Inches(0.44), Inches(0.44),
                     anchor=MSO_ANCHOR.MIDDLE)
        para(tf, str(i), size=14, color="FFFFFF", bold=True, first=True,
             align=PP_ALIGN.CENTER)
        tf = textbox(s, MARGIN + Inches(0.68), y, BODY_W - Inches(0.72),
                     Inches(0.44), anchor=MSO_ANCHOR.MIDDLE)
        para(tf, substitute(step, f), size=16, color=C.INK, first=True,
             line=1.1)
        y += Inches(0.66)
    footnote(s, "Three to four minutes. If the network fails, narrate from "
                "the Finding 7 figure — it carries the same counts.", f)
    return s


def slide_generic(prs, sl, f):
    s = blank(prs)
    top = header(s, sl.get("kicker"), substitute(sl["title"], f))
    width = BODY_W

    has_accent = bool(sl.get("accent_note"))
    has_foot = bool(sl.get("footnote"))
    bottom = FOOT_Y - Inches(0.1) if has_foot else H - Inches(0.45)
    accent_y = bottom - ACCENT_H
    if has_accent:
        bottom = accent_y - Inches(0.22)

    side = sl.get("image_side", "right")
    if sl.get("image") and side == "right":
        width = image_right(s, sl["image"], top, bottom,
                            width=sl.get("image_w", 5.5))

    y = top
    if sl["kind"] == "stats":
        y = stat_cards(s, sl["stats"], y, f, width)
    elif sl["kind"] == "table":
        y = add_table(s, sl["headers"], sl["rows"], sl["col_widths"], y,
                      bottom, f, width,
                      where=sl.get("title", sl["kind"]))

    if sl.get("bullets"):
        bl_bottom = bottom if not (sl.get("image") and side == "below") \
            else y + est_bullets_height(sl["bullets"], width)
        y = body_bullets(s, sl["bullets"], y, width, bl_bottom, f,
                         accent_last=sl.get("accent_last", False),
                         where=sl.get("title", sl["kind"]))

    if sl.get("image") and side == "below":
        image_below(s, sl["image"], y + Inches(0.18), bottom)

    if has_accent:
        accent_bar(s, sl["accent_note"], f, accent_y)
    if has_foot:
        footnote(s, sl["footnote"], f)
    return s


# --------------------------------------------------------------------------
def build(out: Path, presented_only: bool = False,
          notes: bool = True) -> int:
    f = figures()
    prs = Presentation()
    prs.slide_width, prs.slide_height = W, H

    slides = C.SLIDES
    if presented_only:
        cut = next((i for i, sl in enumerate(slides)
                    if sl.get("title") == "Backup"), len(slides))
        slides = slides[:cut]

    for n, sl in enumerate(slides, 1):
        kind = sl["kind"]
        if kind == "title":
            s = slide_title(prs, f)
            note = ("Good afternoon. I am Shivani Bokka, and this is my "
                    "thesis on where disagreement between language models "
                    "stops being able to see errors.")
        elif kind == "steps":
            s = slide_steps(prs, sl, f)
            note = sl.get("notes", "")
        elif kind == "reflist":
            s = slide_reflist(prs, sl, f)
            note = sl.get("notes", "")
        elif kind == "index":
            s = slide_index(prs, sl, f)
            note = sl.get("notes", "")
        elif kind == "divider":
            s = slide_divider(prs, sl, f)
            note = sl.get("notes", "")
        elif kind == "closing":
            s = slide_closing(prs, sl, f)
            note = sl.get("notes", "")
        elif kind == "demo":
            s = slide_demo(prs, sl, f)
            note = sl.get("notes", "")
        else:
            s = slide_generic(prs, sl, f)
            note = sl.get("notes", "")
        page_number(s, n, dark=kind in ("title", "divider", "closing"))
        # The copy that leaves this machine carries no speaker notes. They
        # are written to be read by one person standing up, and several of
        # them rehearse answers to objections a reader has not raised yet --
        # which reads very differently on a page than it does out loud.
        if note and notes:
            s.notes_slide.notes_text_frame.text = smart(substitute(note, f))

    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out))
    # Everything from the Backup divider onwards is backup, whatever its
    # kicker says. Counting by kicker alone let a slide moved behind the
    # divider keep counting as presented.
    cut = next((i for i, sl in enumerate(slides)
                if sl.get("title") == "Backup"), None)
    backup = (len(slides) - cut if cut is not None else
              sum(1 for sl in slides
                  if str(sl.get("kicker", "")).startswith(("Backup",
                                                           "Appendix"))
                  or sl.get("title") in ("Backup", "Appendix")))
    print(f"wrote {out}")
    print(f"  {len(slides)} slides "
          f"({len(slides) - backup} presented, {backup} backup)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--no-test", action="store_true",
                    help="skip the presented-only rehearsal deck")
    a = ap.parse_args()
    rc = build(Path(a.out))
    if rc == 0 and not a.no_test and Path(a.out) == OUT:
        # Presented slides only, and none of the authored notes from
        # deck_content.py. The full deck above keeps those, along with its
        # backup slides.
        rc = build(OUT_TEST, presented_only=True, notes=False)
        # The presented deck is the one being presented from, so it gets the
        # REHEARSED script instead -- presentation/speaker-notes.md, written
        # by hand and injected here. Without this step a rebuild would wipe
        # the notes and nothing would say so.
        if rc == 0:
            rc = _notes_pass()
    return rc


def _notes_pass() -> int:
    """Put the rehearsed script into the notes pages of BOTH decks.

    Slide numbers in speaker-notes.md are presented-deck numbers, and the
    presented slides are 1..29 of the full deck too, so the same mapping
    applies to both files. The full deck's backup slides, 30 onward, keep
    the authored notes from deck_content.py -- there is no rehearsed script
    for a slide that is only shown if someone asks.

    Both decks get it because the full deck is the one that gets opened.
    Leaving the authored notes there meant the notes pane disagreed with the
    document the talk was rehearsed from, with nothing on screen to say
    which was current.
    """
    import deck_notes
    md = deck_notes.NOTES_MD
    if not md.exists():
        print(f"  no {md.name}; decks left without the rehearsed notes")
        return 0
    sections = deck_notes.parse(md.read_text(encoding="utf-8"))
    for deck in (OUT, OUT_TEST):
        if not deck.exists():
            continue
        prs = Presentation(str(deck))
        wrote, kept = [], []
        for i, s in enumerate(prs.slides, 1):
            body = sections.get(i)
            if body:
                s.notes_slide.notes_text_frame.text = body
                wrote.append(i)
            elif s.has_notes_slide and s.notes_slide.notes_text_frame.text.strip():
                kept.append(i)
        prs.save(str(deck))
        tail = f", authored notes kept on {len(kept)}" if kept else ""
        print(f"  {deck.name}: speaker notes from {md.name} on "
              f"{len(wrote)} of {len(prs.slides._sldIdLst)} slides{tail}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
