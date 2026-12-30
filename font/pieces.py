"""Turns the SVG chess pieces into outlines a font can hold. Fonts have no pen strokes, so each stroke becomes a filled shape."""
import re, xml.etree.ElementTree as ET
import pathops
from fontTools.misc.transform import Transform
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path

CAPS = {"butt": pathops.LineCap.BUTT_CAP, "round": pathops.LineCap.ROUND_CAP, "square": pathops.LineCap.SQUARE_CAP}
JOINS = {"miter": pathops.LineJoin.MITER_JOIN, "round": pathops.LineJoin.ROUND_JOIN, "bevel": pathops.LineJoin.BEVEL_JOIN}
START = {"fill": "#000", "stroke": "none", "stroke-width": "1", "stroke-linecap": "butt", "stroke-linejoin": "miter", "stroke-miterlimit": "4", "fill-rule": "nonzero"}

def shapes(node, style, at):
    """every path and circle, in drawing order, with the style and position it inherits"""
    style = {**style, **{k: v for k, v in node.attrib.items() if k in START}}
    for part in node.get("style", "").split(";"):
        k, _, v = part.partition(":")
        if k.strip() in START: style[k.strip()] = v.strip()
    if node.get("transform"):
        kind, nums = re.fullmatch(r"\s*(translate|matrix)\((.*)\)\s*", node.get("transform")).groups(); nums = [float(x) for x in re.split(r"[\s,]+", nums.strip())]
        at = at.translate(*nums) if kind == "translate" else at.transform(nums)
    tag = node.tag.split("}")[-1]; d = node.get("d")
    if tag == "circle":
        x, y, r = (float(node.get(k)) for k in ("cx", "cy", "r")); d = f"M{x + r},{y}A{r},{r} 0 1 1 {x - r},{y}A{r},{r} 0 1 1 {x + r},{y}z"
    if d: yield d, style, at
    for child in node: yield from shapes(child, style, at)

def op(a, b, how):
    out = pathops.op(a, b, how, fix_winding=True); out.convertConicsToQuads(); return out
def glyph(path):
    pen = TTGlyphPen(None); path.draw(Cu2QuPen(pen, .4)); return pen.glyph()

def piece(file, size, black):
    """two glyphs to stack in a square of this size: the body, then the lines on top in the other color"""
    root = ET.parse(file).getroot(); k = size / 45
    ink = {"dark": pathops.Path(), "light": pathops.Path()}; body = pathops.Path(); mine = "dark" if black else "light"
    for d, style, at in shapes(root, START, Transform(k, 0, 0, -k, 0, size)):
        for part in ("fill", "stroke"):
            color = style[part]
            if color == "none": continue
            p = pathops.Path(fillType=pathops.FillType.EVEN_ODD if style["fill-rule"] == "evenodd" and part == "fill" else pathops.FillType.WINDING)
            parse_path(d, TransformPen(p.getPen(glyphSet=None), at))
            if part == "stroke": p.stroke(float(style["stroke-width"]) * k, CAPS[style["stroke-linecap"]], JOINS[style["stroke-linejoin"]], float(style["stroke-miterlimit"])); p.convertConicsToQuads()
            c = {"#000": "dark", "#000000": "dark", "#fff": "light", "#ffffff": "light"}[color]; other = "light" if c == "dark" else "dark"
            ink[c] = op(ink[c], p, pathops.PathOp.UNION); ink[other] = op(ink[other], p, pathops.PathOp.DIFFERENCE)
            if c == mine: body = op(body, p, pathops.PathOp.UNION)      # whole, so that no gap shows where the two colors meet
    return glyph(body), glyph(ink["light" if black else "dark"])
