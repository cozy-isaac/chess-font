import os, struct, sys, collections
from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables.DefaultTable import DefaultTable
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.areaPen import AreaPen
from fontTools.colorLib.builder import buildCOLR, buildCPAL
from engine import *
import engine

MOVES = int(sys.argv[1]) if len(sys.argv) > 1 else 33
OUT = sys.argv[2] if len(sys.argv) > 2 else "Chess"
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "third_party", "dejavu", "")
sans, mono = TTFont(D + "DejaVuSans.ttf"), TTFont(D + "DejaVuSansMono.ttf")

CELLW, TOP, UPM = 1000, -450, 1000
COLX, COLW, ROWS, ROWH = 8300, 2660, 17, 470
CH = {(n, k, c): alloc("CH", n, k, c) for n in range(MOVES) for k in range(8) for c in (FILES if k % 2 == 0 else "12345678")}

# final display glyphs, one per (square, piece, highlight)
VIS = [None] + [s + k for s in "wb" for k in "PNBRQK"]
vis = lambda c: None if c in (E, X, Y) else c[0] + c[1]
SQI = [i for i in range(N) if i % W < 8]
Z = {}
for i in range(N):
    for v in VIS:
        for h in range(4): Z[i, v, h] = alloc("Z", i, v, h) if i % W < 8 and (v or h) else alloc("Zblank", i)
BOARD = alloc("BOARD")
DOT = [alloc("DOT", i) for i in range(N) if i % W < 8]            # where a piece can go; only the wasm engine uses these
TSTART, TOUT = alloc("TSTART"), alloc("TOUT")                         # nothing played yet; more moves typed than the font has room for
MSG = {TI: "your move", TSTART: "type a move", TOUT: "no moves left", TK: "check", TL: "illegal move", TMATE: "checkmate - you win", TSTALE: "stalemate - draw", TLOST: "checkmate - the font wins", TSTALEW: "stalemate - draw"}
STAT = {t: alloc("STAT", m) if t != TSTALEW else None for t, m in MSG.items()}
STAT[TSTALEW] = STAT[TSTALE]

program(MOVES, CH)
rev([Rule({TI: TOUT}, ahead=[set(QS.values()), set(QS.values())])], {TI} | set(QS.values()))
first = {CH[0, 0, c] for c in FILES}
rev([Rule({TI: TI}, ahead=[first]), Rule({TI: TSTART})], {TI} | first)
SPACE = alloc("SPACE"); single({CHR[" "]: SPACE})
rev([Rule({I[c, h]: Z[i, vis(c), h] for c in CODES for h in range(4)},
          ahead=[({Z[i + 1, v, h] for v in VIS for h in range(4)} if i < N - 1 else set(MSG))]) for i in range(N)], free=False)
single({**STAT, HI: BOARD})
multiple({PAD: [], PADM: [], **{g: [] for g in RT_.values()}})
multiple({QS[s,]: [CHR[FILES[s % 8]], CHR[str(8 - s // 8)]] for s in range(64)})
# The free spans also skip HarfBuzz's "unsafe to break" flags, and browsers use those to decide what
# they may reuse while you type. Touch every adjacent pair once so the whole run gets flagged.
out = {*STAT.values(), *CH.values(), *CHR.values(), *Z.values(), BOARD}
rev([Rule({g: g for g in out}, back=[out])], free=False)

# ------------------------------------------------------------ outlines
glyf, adv, layers = {}, {}, {}
name = lambda g: "g%05d" % g
def comp(parts):
    g = Glyph(); g.numberOfContours = -1; g.components = []
    for ref, x, y in parts:
        c = GlyphComponent(); c.glyphName = name(ref) if isinstance(ref, int) else ref
        c.x, c.y, c.flags = int(x), int(y), 0x4 | 0x2; g.components.append(c)
    return g
def outline(font, cp, scale, dx=0, dy=0, outer=False):
    gs = font.getGlyphSet(); rec = DecomposingRecordingPen(gs); gs[font.getBestCmap()[cp]].draw(rec)
    cs, cur = [], []
    for op in rec.value:
        cur.append(op)
        if op[0] in ("closePath", "endPath"): cs.append(cur); cur = []
    if outer:
        def ar(c):
            p = AreaPen()
            for o, z in c: getattr(p, o)(*z)
            return p.value
        big = max(cs, key=lambda c: abs(ar(c))); cs = [c for c in cs if ar(c) * ar(big) > 0]
    pen = TTGlyphPen(None); t = TransformPen(pen, (scale, 0, 0, scale, dx, dy))
    for c in cs:
        for o, z in c: getattr(t, o)(*z)
    return pen.glyph()
def rects(rs):
    p = TTGlyphPen(None)
    for x0, y0, x1, y1 in rs:
        p.moveTo((x0, y0)); p.lineTo((x0, y1)); p.lineTo((x1, y1)); p.lineTo((x1, y0)); p.closePath()
    return p.glyph()
s = UPM / mono["head"].unitsPerEm
CW = round(mono["hmtx"]["a"][0] * s)
helpers = {}
def helper(nm, g): helpers[nm] = g; return nm
SM, XS_, LIST = .45, .27, .315                                       # sizes of the message, the board's labels and the list of moves
for c in ASCII:
    glyf[CHR[c]] = outline(mono, ord(c), s); adv[CHR[c]] = CW
    helper("s_%d" % ord(c), outline(mono, ord(c), s * SM)); helper("l_%d" % ord(c), outline(mono, ord(c), s * LIST))
    if c in "abcdefgh12345678": helper("x_%s" % c, outline(mono, ord(c), s * XS_))
# Firefox skips the rules for a text of one single space, unless that space is wide. SPACE is the one that shows.
adv[SPACE], adv[CHR[" "]] = CW, 4 * UPM
def text(t, x, y, kind="s", size=SM): return [("%s_%d" % (kind, ord(c)), x + i * CW * size, y) for i, c in enumerate(t) if c != " "]
# Words are color layers of themselves: browsers shift plain glyphs slightly to fit the pixels
def words(g, parts): glyf[g] = comp(parts); layers[name(g)] = [(name(g), 0xFFFF)]
for (n, k, c), g in CH.items():
    x0, y = COLX + n // ROWS * COLW, TOP - 330 - (n % ROWS) * ROWH
    slot = 4 + k + (1 if k >= 4 else 0)
    parts = text(c, x0 + slot * CW * LIST, y, "l", LIST)
    if k == 0: parts = text("%2d." % (n + 1), x0, y, "l", LIST) + parts
    words(g, parts)
ps = .98 * CELLW / 1.0 / sans["head"].unitsPerEm
for k, off in zip("KQRBNP", range(6)):
    a0 = sans["hmtx"][sans.getBestCmap()[0x2654 + off]][0]
    dx, dy = (CELLW - a0 * ps) / 2, 130
    helper("line_" + k, outline(sans, 0x2654 + off, ps, dx, dy)); helper("fill_" + k, outline(sans, 0x2654 + off, ps, dx, dy, True))
    helper("solid_" + k, outline(sans, 0x265A + off, ps, dx, dy))
helper("sq", rects([(0, 0, CELLW, CELLW)]))
PAL = ["#EBE3D2", "#A98B6D", "#F2C94C", "#D9574A", "#FFFFFF", "#1E1B18", "#6E5A48", "#F0E8DA", "#2E7D5BD0"]
LIGHT, DARK, YEL, RED, WHITE, INK, FRAME, EDGE, GREEN = range(9)
place = {}
def placed(kind, i):
    if (kind, i) not in place:
        r, f = divmod(i, W)
        place[kind, i] = helper("p_%s_%d" % (kind, i), comp([(kind, f * CELLW, TOP - (r + 1) * CELLW)]))
    return place[kind, i]
for (i, v, h), g in Z.items():
    if i % W >= 8 or not (v or h): continue
    L = []
    if h: L.append((placed("sq", i), RED if h == 3 else YEL))
    if v:
        k = v[1]
        L += [(placed("fill_" + k, i), WHITE), (placed("line_" + k, i), INK)] if v[0] == "w" else \
             [(placed("fill_" + k, i), EDGE), (placed("solid_" + k, i), INK)]
    layers[name(g)] = L
    glyf[g] = comp([(L[-1][0], 0, 0)])
p = TTGlyphPen(None); c_, r_, k_ = CELLW / 2, 170, 170 * 2 * .41421356
p.moveTo((c_ + r_, c_))
for x, y, x1, y1 in ((1, -1, 0, -1), (-1, -1, -1, 0), (-1, 1, 0, 1), (1, 1, 1, 0)):      # a circle from eight curves
    m = .70710678 * r_
    first = (c_ + r_ * x, c_ + y * k_ / 2) if y1 else (c_ + x * k_ / 2, c_ + r_ * y)
    second = (c_ + x * k_ / 2, c_ + r_ * y) if y1 else (c_ + r_ * x, c_ + y * k_ / 2)
    p.qCurveTo(first, (c_ + x * m, c_ + y * m)); p.qCurveTo(second, (c_ + r_ * x1, c_ + r_ * y1))
p.closePath(); helper("dot", p.glyph())
for n_, g in enumerate(DOT): layers[name(g)] = [(placed("dot", SQI[n_]), GREEN)]; glyf[g] = comp([(placed("dot", SQI[n_]), 0, 0)])
B0 = TOP - 8 * CELLW
helper("b_light", rects([(0, B0, 8 * CELLW, TOP)]))
helper("b_dark", rects([(f * CELLW, TOP - (r + 1) * CELLW, (f + 1) * CELLW, TOP - r * CELLW) for r in range(8) for f in range(8) if (r + f) % 2]))
labs = {0: [], 1: []}
for i in range(8):
    labs[i % 2] += [("x_" + str(8 - i), 45, TOP - i * CELLW - 235)]
    labs[(7 + i) % 2] += [("x_" + FILES[i], (i + 1) * CELLW - 205, B0 + 55)]
helper("b_lab0", comp(labs[0])); helper("b_lab1", comp(labs[1]))
layers[name(BOARD)] = [("b_light", LIGHT), ("b_dark", DARK), ("b_lab0", DARK), ("b_lab1", LIGHT)]
glyf[BOARD] = comp([("b_dark", 0, 0)])
for t, g in STAT.items(): words(g, text(MSG[t], 8 * CELLW - len(MSG[t]) * CW * SM, 0))

order = [name(i) for i in range(len(G))] + sorted(helpers, key=lambda n: ("p_" in n, n))
assert len(order) < 65535
empty = TTGlyphPen(None).glyph()
gl = {n: empty for n in order}
gl.update({name(k): v for k, v in glyf.items() if v is not None}); gl.update(helpers)
fb = FontBuilder(UPM, isTTF=True)
fb.setupGlyphOrder(order)
# The wasm engine finds its drawings in Unicode's private area. There a1 is square 0 and h8 is 63; see wasm/shape.c
a1 = lambda i: (7 - i // W) * 8 + i % W
private = {0xE100: name(BOARD), **{0xE000 + ord(c): "s_%d" % ord(c) for c in ASCII}, **{0xE080 + ord(c): "l_%d" % ord(c) for c in ASCII},
           **{0xE200 + a1(i) * 52 + VIS.index(v) * 4 + h: name(g) for (i, v, h), g in Z.items() if i % W < 8 and (v or h)},
           **{0xF000 + a1(i): name(g) for i, g in zip(SQI, DOT)}}
fb.setupCharacterMap({**{ord(c): name(g) for c, g in CHR.items()}, **private})
fb.setupGlyf(gl)
fb.setupHorizontalMetrics({n: (adv.get(i, 0), getattr(gl[n], "xMin", 0) or 0) for i, n in enumerate(order)})
ASC, DESC = 800, B0 - 100
fb.setupHorizontalHeader(ascent=ASC, descent=DESC)
fb.setupNameTable({"familyName": "Chess", "styleName": "Regular",
  "copyright": "Outlines derived from DejaVu (Bitstream Vera license); engine in GSUB."})
fb.setupOS2(sTypoAscender=ASC, sTypoDescender=DESC, sTypoLineGap=0, usWinAscent=ASC, usWinDescent=-DESC, fsSelection=0xC0, version=4)
fb.setupPost(keepGlyphNames=False)
f = fb.font
f["COLR"] = buildCOLR(layers, version=0, glyphMap=f.getReverseGlyphMap())
f["CPAL"] = buildCPAL([[tuple(int((c + "FF")[i:i+2], 16) / 255 for i in (1, 3, 5, 7)) for c in PAL]])
# The strong engine, and the axis that sets its strength. HarfBuzz's wasm shaper runs it; everything else uses the rules in GSUB.
fb.setupFvar([("STRG", 1, 5, 10, "Strength")], [])

# ------------------------------------------------------------ GDEF + GSUB, written by hand
def raw(tag, data):
    t = DefaultTable(tag); t.data = data; f[tag] = t
marks = sorted(set(range(FIRST_STATE, LAST_STATE)) | set(CH.values()))
rs = []
for g in marks:
    if rs and rs[-1][1] == g - 1: rs[-1][1] = g
    else: rs.append([g, g])
cd = struct.pack(">HH", 2, len(rs)) + b"".join(struct.pack(">HHH", a_, b_, 3) for a_, b_ in rs)
fl = sorted(FILTERS, key=FILTERS.get)
cv = [coverage(x) for x in fl]; o = 4 + 4 * len(cv); of = []
for c in cv: of.append(o); o += len(c)
ms = struct.pack(">HH%dI" % len(cv), 1, len(cv), *of) + b"".join(cv)
raw("GDEF", struct.pack(">IHHHHH", 0x00010002, 14, 0, 0, 0, 14 + len(cd)) + cd + ms)

if os.environ.get('TRUNC'): PROGRAM[:] = PROGRAM[:int(os.environ['TRUNC'])]
uniq = {}
nn = len(NESTED)
for k in NESTED: uniq[k] = len(uniq)
idx = list(range(nn)) + [uniq.setdefault(k, len(uniq)) for k in PROGRAM]
nl = len(idx)
base = 2 + 2 * nl
heads, pos_ = [], base
for typ, subs, flt in uniq:
    heads.append(pos_); pos_ += 6 + 2 * len(subs) + (2 if flt is not None else 0) + 8 * len(subs)
print("lookup headers end at", pos_)
assert heads[-1] < 65536, heads[-1]
data, where, out = [], {}, b""
dpos = pos_
for li, (typ, subs, flt) in enumerate(uniq):
    ns = len(subs); hl = 6 + 2 * ns + (2 if flt is not None else 0)
    b = struct.pack(">HHH", 7, 0x10 if flt is not None else 0, ns) + struct.pack(">%dH" % ns, *[hl + 8 * i for i in range(ns)])
    if flt is not None: b += struct.pack(">H", flt)
    for i, st in enumerate(subs):
        if st not in where:
            where[st] = dpos; data.append(st); dpos += len(st)
            if dpos % 2: raise SystemExit("odd")
        b += struct.pack(">HHI", 1, typ, where[st] - (heads[li] + hl + 8 * i))
    out += b
ll = struct.pack(">H%dH" % nl, nl, *[heads[i] for i in idx]) + out + b"".join(data)
# calt is on by default; the optional features follow it (tags must be sorted)
feats = {"calt": [nn + i for i in range(len(PROGRAM)) if i not in OPTIONAL]}
for i, t in sorted(OPTIONAL.items()): feats.setdefault(t, []).append(nn + i)
tags = sorted(feats); recs = body = b""
for t in tags:
    recs += struct.pack(">4sH", t.encode(), 2 + 6 * len(tags) + len(body))
    body += struct.pack(">HH%dH" % len(feats[t]), 0, len(feats[t]), *feats[t])
fl_ = struct.pack(">H", len(tags)) + recs + body
langsys = struct.pack(">HHH%dH" % len(tags), 0, 0xFFFF, len(tags), *range(len(tags)))
sc = struct.pack(">HH", 4, 0) + langsys
sl = struct.pack(">H4sH4sH", 2, b"DFLT", 14, b"latn", 14) + sc
gsub = struct.pack(">IHHH", 0x00010000, 10, 10 + len(sl), 10 + len(sl) + len(fl_)) + sl + fl_ + ll
PAD = int(sys.argv[3]) if len(sys.argv) > 3 else 200000
raw("GSUB", gsub + b"\0" * PAD)
U = list(uniq)
print("glyphs", len(order), "lookups", nl, "unique", len(uniq), "subtables", sum(len(k[1]) for k in uniq), "visits", sum(len(U[i][1]) for i in idx), "filters", len(fl), "GSUB bytes", len(gsub), "LookupList at", 10 + len(sl) + len(fl_))
assert 10 + len(sl) + len(fl_) < 65536
raw("Wasm", open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "wasm", "chess.wasm"), "rb").read())
f.save(OUT + ".ttf")
f.flavor = "woff2"; f.save(OUT + ".woff2")
import os, json, pickle
print({e: os.path.getsize(OUT + e) for e in (".ttf", ".woff2")})
pickle.dump({"rev": {v: k for k, v in G.items()}}, open("glyphs.pkl", "wb"))
