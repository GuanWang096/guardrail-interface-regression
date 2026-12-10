"""Small helpers for drawing editable PowerPoint figures with python-pptx.

Every box, label, chip and connector is a separate native shape.
All lengths are in millimetres.
"""

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Mm, Pt

SLIDE_W, SLIDE_H = 292.1, 135.0

# NEJM classic academic palette with pure neutral ink and soft pastel tints.
INK = "1F2328"
MUTED = "57606A"
FAINT = "8C959F"
GRID = "E2E6EA"
NEUTRAL = "767F88"
BLUE = "0072B5"
RUST = "BC3C29"
TEAL = "20854E"
AMBER = "E18727"
DARK = "32383F"
PALE = "F6F7F9"
WARM = "FDF7EC"
ACCENT = "E8F2FA"
WHITE = "FFFFFF"
FONT = "Arial"


def rgb(hex_):
    return RGBColor.from_string(hex_)


def new_presentation():
    prs = Presentation()
    prs.core_properties.author = ""
    prs.core_properties.last_modified_by = ""
    prs.core_properties.comments = ""
    prs.slide_width = Mm(SLIDE_W)
    prs.slide_height = Mm(SLIDE_H)
    return prs


def blank(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def _strip_style(shape):
    element = shape._element
    style = element.find(qn("p:style"))
    if style is not None:
        element.remove(style)


def _set_line(line, color, width, dash=False):
    if color is None:
        line.fill.background()
        return
    line.color.rgb = rgb(color)
    line.width = Pt(width)
    if dash:
        line.dash_style = MSO_LINE.DASH


def _write(frame, paras, size, color, bold, align, anchor, margin, line_spacing):
    frame.word_wrap = True
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.vertical_anchor = anchor
    frame.margin_left = frame.margin_right = Mm(margin)
    frame.margin_top = frame.margin_bottom = Mm(margin * 0.55)
    if isinstance(paras, str):
        paras = [paras]
    for index, para in enumerate(paras):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        options = {}
        if isinstance(para, dict):
            options = para
            runs = para["runs"]
        else:
            runs = para
        if isinstance(runs, (str, tuple)):
            runs = [runs]
        paragraph.alignment = options.get("align", align)
        paragraph.line_spacing = options.get("line_spacing", line_spacing)
        if "space_before" in options:
            paragraph.space_before = Pt(options["space_before"])
        for run in runs:
            if isinstance(run, str):
                run = (run, {})
            text, fmt = run
            r = paragraph.add_run()
            r.text = text
            r.font.name = fmt.get("font", FONT)
            r.font.size = Pt(fmt.get("size", size))
            r.font.bold = fmt.get("bold", bold)
            r.font.italic = fmt.get("italic", False)
            r.font.color.rgb = rgb(fmt.get("color", color))
            if fmt.get("sub"):
                r._r.get_or_add_rPr().set("baseline", "-25000")


def box(
    slide,
    x,
    y,
    w,
    h,
    paras=None,
    fill=None,
    line=DARK,
    lw=1.0,
    dash=False,
    radius=0.0,
    size=13.5,
    color=INK,
    bold=False,
    align=PP_ALIGN.LEFT,
    anchor=MSO_ANCHOR.TOP,
    margin=1.6,
    shape=None,
    name=None,
    line_spacing=1.05,
):
    kind = shape or (MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE)
    s = slide.shapes.add_shape(kind, Mm(x), Mm(y), Mm(w), Mm(h))
    _strip_style(s)
    if kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = min(0.5, radius / min(w, h))
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
    _set_line(s.line, line, lw, dash)
    if name:
        s.name = name
    if paras is not None:
        _write(s.text_frame, paras, size, color, bold, align, anchor, margin, line_spacing)
    return s


def label(
    slide,
    x,
    y,
    w,
    h,
    paras,
    size=13.5,
    color=INK,
    bold=False,
    align=PP_ALIGN.LEFT,
    anchor=MSO_ANCHOR.TOP,
    margin=0.6,
    name=None,
    rotation=None,
    line_spacing=1.05,
):
    t = slide.shapes.add_textbox(Mm(x), Mm(y), Mm(w), Mm(h))
    _write(t.text_frame, paras, size, color, bold, align, anchor, margin, line_spacing)
    if rotation:
        t.rotation = rotation
    if name:
        t.name = name
    return t


def line(slide, points, color=MUTED, lw=1.1, dash=False, arrow=False, name=None):
    """Polyline from separate straight segments; only the last one has an arrowhead."""
    shapes = []
    for i in range(len(points) - 1):
        (x1, y1), (x2, y2) = points[i], points[i + 1]
        c = slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT, Mm(x1), Mm(y1), Mm(x2), Mm(y2)
        )
        _strip_style(c)
        c.line.color.rgb = rgb(color)
        c.line.width = Pt(lw)
        if dash:
            c.line.dash_style = MSO_LINE.DASH
        if arrow and i == len(points) - 2:
            ln = c.line._get_or_add_ln()
            tail = etree.SubElement(ln, qn("a:tailEnd"))
            tail.set("type", "triangle")
            tail.set("w", "med")
            tail.set("len", "med")
        if name:
            c.name = f"{name} {i + 1}" if len(points) > 2 else name
        shapes.append(c)
    return shapes


def chip(slide, cx, cy, d, text, state="visible", size=12.5, name=None):
    """Role chip: visible, hidden or focus."""
    fill, edge, ink, dash, lw = {
        "visible": (ACCENT, DARK, INK, False, 1.0),
        "hidden": (None, FAINT, FAINT, True, 0.9),
        "focus": (BLUE, BLUE, WHITE, False, 1.1),
    }[state]
    return box(
        slide,
        cx - d / 2,
        cy - d / 2,
        d,
        d,
        [text],
        fill=fill,
        line=edge,
        lw=lw,
        dash=dash,
        size=size,
        color=ink,
        bold=state != "hidden",
        align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE,
        margin=0,
        shape=MSO_SHAPE.OVAL,
        name=name,
    )
