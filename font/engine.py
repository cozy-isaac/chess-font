"""Compiles a small chess engine into OpenType GSUB lookups.

The buffer *is* the memory. A board is H, a gap, 8 rows of (8 squares + 2 border), T.
Nearly all logic is GSUB type 8 (reverse chaining single substitution). It is contextual,
runs in place right-to-left (so one pass can ripple a signal leftward), and does not
recurse, so it is not charged against HarfBuzz's max_ops budget.
"""
import struct, contextlib

W, N = 10, 80
GAP = 256              # dead glyphs between a board's H and its cells, see FREE below
STRIDE = N + 2 + GAP
FILES = "abcdefgh"

# ---------------------------------------------------------------- piece codes
E, X, Y = "E", "#", "|"          # empty, first and second border column
KINDS = ["P0", "P", "P2", "N", "B", "R0", "R", "Q", "K0", "K"]  # 0 = unmoved, 2 = just double-pushed
WH = ["w" + k for k in KINDS]
BL = ["b" + k for k in KINDS]
CODES = [E] + WH + BL + [X, Y]
OWN = {"w": WH, "b": BL}
OPP = {"w": "b", "b": "w"}
VAL = dict(P0=1, P=1, P2=1, N=3, B=3, R0=5, R=5, Q=9, K0=0, K=0)
kc = lambda s, *ks: [s + k for k in ks]
PAWN = ("P0", "P", "P2")
KING = ("K0", "K")
ROOK = ("R0", "R")

OPTIONAL = {}       # position in PROGRAM -> feature tag, for lookups that are off by default
_tag = None

@contextlib.contextmanager
def optional(tag):
    """lookups made inside this block only run when the page or app turns the feature on"""
    global _tag
    _tag = tag
    yield
    _tag = None

# ---------------------------------------------------------------- glyph allocation
G = {}
def alloc(*key):
    if key not in G:
        G[key] = len(G)
    return G[key]

class Fam(dict):
    pass


ATT = (1, 3, 5, 9)
LOSSES = (9, 8, 6, 5, 4, 3, 2, 1)
AF = ("n", "from", "tgt", "to", "toep", "gh", "bad")
NETLO, NETHI, POSN = -9, 10, 16
NLEV = (NETHI - NETLO + 1) * POSN         # 320 = 5*4*4*4
DIGITS = ((64, 5), (16, 4), (4, 4), (1, 4))
AHEAD, BACK = (1, 9, 10, 11), (-1, -9, -10, -11)
DIRS = AHEAD + BACK
ORTH, DIAG = (-10, -1, 1, 10), (-11, -9, 9, 11)
KN = (-21, -19, -12, -8, 8, 12, 19, 21)
FWD = {"w": -10, "b": 10}

def fam(tag, *axes):
    """family of glyphs with contiguous ids; tag + cartesian product"""
    out = [()]
    for ax in axes:
        out = [o + (a,) for o in out for a in ax]
    return {o: alloc(tag, *o) for o in out}

ASCII = [chr(c) for c in range(32, 127)]
alloc(".notdef")
CHR = {c: alloc("chr", c) for c in ASCII}
FIRST_STATE = len(G)
# --- cells of a board under evaluation
A = fam("A", CODES, AF)
TG = fam("TG", DIRS)                      # empty, targeted along a ray
RY = fam("RY", "kwb", DIRS, (0, 1), ("n", "from"))   # empty, with somebody's ray passing through
VAC = fam("VAC", BL + ["bKG"])            # empty, just vacated by this piece
VF = fam("VF", BL + ["bKG"], range(8))
VV = fam("VV", range(9), ("from", "gh"))
TF = fam("TF", BL, range(8))
TVF = fam("TVF", BL, range(8))
XS = alloc("XS")
XF = fam("XF", range(8))
AT = fam("AT", BL, ("n", "to"), ATT)
DF = fam("DF", BL, ("n", "to"), ATT)
LS = fam("LS", BL, ("n", "to"), (0,) + LOSSES)
INBEND = len(G)
# --- cells in other phases
I = fam("I", CODES, range(4))             # idle board: hl 0 none, 1 from, 2 to, 3 alarm
FT1 = fam("FT1", range(8))
FT2 = fam("FT2", CODES, range(8))
M = fam("M", CODES, range(4))             # master copy while thinking
PARK = fam("PARK", CODES)
S1 = fam("S1", range(5))
S = fam("S", CODES, ("n0", "n1", "c1", "r1"))
K1 = fam("K1", CODES, ("n", "from", "tgt"), range(6))
K2 = fam("K2", CODES, ("n", "from", "tgt"), range(6))
KK = fam("KK", CODES, ("n", "from", "tgt"))
EF = ("n0", "n1", "c1", "r1", "fr0", "fr1")
E1 = fam("E1", range(6))
EE = fam("EE", CODES, EF)
BK1, BK2, PAD, PAD2, PAD3, PADM, DEL, SPAWN2, START = (alloc(x) for x in ("BK1", "BK2", "PAD", "PAD2", "PAD3", "PADM", "DEL", "SPAWN2", "START"))
# --- board headers: H holds a board's running evaluation
HI, HU, HM, HMD, HMOK, HS, HC, HD = (alloc(x) for x in ("HI", "HU", "HM", "HMD", "HMOK", "HS", "HC", "HD"))
HL = fam("HL", range(6))
HSC = fam("HSC", range(36))
CAPS = sorted({a + b for a in (0, 1, 3, 5, 9) for b in (0, 8)})
Ha = fam("Ha", CAPS)
Hb = fam("Hb", CAPS, range(8))
Hx = fam("Hx", range(NETHI + 1), range(POSN))
Hy = fam("Hy", range(NLEV))
Hl = fam("Hl", range(4), range(5))
Hk = fam("Hk", range(4), range(5))
# --- board trailers: T holds the phase
TN = ("TI", "TW", "TU", "TV", "TM", "TS", "TC", "TL", "TE", "TK", "TMI", "TMK", "TMATE", "TSTALE", "TLOST", "TSTALEW")
TI, TW, TU, TV, TM, TS, TC, TL, TE, TK, TMI, TMK, TMATE, TSTALE, TLOST, TSTALEW = (alloc(x) for x in TN)
QS = fam("Q", range(64))                  # typed square, sq = row*8+file, row 0 = rank 8
QA = fam("QA", range(64))
QB = fam("QB", range(64))
RT_ = fam("RT", range(4))                 # reply text placeholders: from file, from rank, to file, to rank
RR = fam("RR", range(4), range(8))
LAST_STATE = len(G)

V = lambda f: set(f.values())
HTOK = {HI, HU, HM, HMD, HMOK, HS, HC, HD} | V(HL) | V(HSC) | V(Ha) | V(Hb) | V(Hx) | V(Hy) | V(Hl) | V(Hk)
TTOK = {G[t,] for t in TN}
INB = frozenset(range(G["A", E, "n"], INBEND))
CELL = set(range(G["A", E, "n"], BK2 + 1))
ANY = frozenset(CELL | HTOK | TTOK | {PAD, PAD2, PAD3, PADM})

def a(codes, flags=AF):
    if isinstance(codes, str): codes = [codes]
    if isinstance(flags, str): flags = [flags]
    return {A[c, f] for c in codes for f in flags}

EMP = frozenset(a(E) | V(TG) | V(RY) | V(VAC) | V(VF) | V(VV))
XX = frozenset(a(X) | {XS} | V(XF))
NOTX = frozenset(INB - XX)

def occ(side, *kinds):
    """all glyphs for these pieces in the evaluation families"""
    cs = kc(side, *kinds); s = a(cs)
    if side == "b": s |= {g for F in (AT, DF, LS, TF, TVF) for k, g in F.items() if k[0] in cs}
    return frozenset(s)

# ---------------------------------------------------------------- lookups
class Rule:
    __slots__ = "sub", "back", "ahead"
    def __init__(s, sub, back=(), ahead=()):
        s.sub, s.back, s.ahead = sub, *([x if x is ALL else frozenset(x) for x in c] for c in (back, ahead))

PROGRAM = []        # lookups in execution order
NESTED = {}         # single substitutions only reachable through a chaining lookup
FILTERS = {}
filt = lambda s: FILTERS.setdefault(frozenset(s), len(FILTERS))

_cov = {}
def coverage(gs):
    gs = frozenset(gs)
    if gs in _cov: return _cov[gs]
    l = sorted(gs); rs = []
    for g in l:
        if rs and rs[-1][1] == g - 1: rs[-1][1] = g
        else: rs.append([g, g])
    if len(rs) * 6 < len(l) * 2:
        b = struct.pack(">HH", 2, len(rs)); i = 0
        for s, e in rs:
            b += struct.pack(">HHH", s, e, i); i += e - s + 1
    else:
        b = struct.pack(">HH%dH" % len(l), 1, len(l), *l)
    _cov[gs] = b
    return b
ALLCOV = struct.pack(">HHHHH", 2, 1, 0, 0xFFFF, 0)

def classdef(m):
    rs = []
    for g in sorted(m):
        if rs and rs[-1][1] == g - 1 and rs[-1][2] == m[g]: rs[-1][1] = g
        else: rs.append([g, g, m[g]])
    return struct.pack(">HH", 2, len(rs)) + b"".join(struct.pack(">HHH", *r) for r in rs)

def emit(typ, subtables, flt=None):
    if _tag: OPTIONAL[len(PROGRAM)] = _tag
    PROGRAM.append((typ, tuple(subtables), flt))

# HarfBuzz charges every contextual match its span in glyphs, except that spans over 255 return
# early and are free. So pad the lookahead with match-anything coverage past that point; the
# PAD glyphs parked after the board guarantee there is always something there to match.
FREE = 256
ALL = object()

class Blob:
    """offset-addressed pool of coverage tables behind a subtable header"""
    def __init__(s, size): s.off, s.at, s.b = size, {}, b""
    def ref(s, x):
        b = ALLCOV if x is ALL else x if isinstance(x, bytes) else coverage(x)
        if b not in s.at:
            s.at[b] = s.off; s.off += len(b); s.b += b
            assert s.off < 65536
        return s.at[b]
H_ = lambda *v: struct.pack(">%dH" % len(v), *v)

def rev(rules, flt=None, free=True):
    """type 8: contextual, in place, right to left"""
    subs = []
    for r in rules:
        assert r.sub
        ahead = r.ahead + [ALL] * (FREE - len(r.ahead) if flt is None and free else 0)
        items = sorted(r.sub.items())
        p = Blob(10 + 2 * (len(r.back) + len(ahead) + len(items)))
        ic = p.ref(coverage(r.sub))
        bo, ao = [p.ref(x) for x in r.back], [p.ref(x) for x in ahead]
        subs.append(H_(1, ic, len(bo), *bo, len(ao), *ao, len(items), *[v for _, v in items]) + p.b)
    emit(8, subs, None if flt is None else filt(flt))

def single_sub(m):
    items = sorted(m.items())
    return H_(2, 6 + 2 * len(items), len(items), *[v for _, v in items]) + coverage(m)

def nested(m):
    return NESTED.setdefault((1, (single_sub(m),), None), len(NESTED))

def fwd(rules):
    """type 6 format 3: left to right, so signals can ripple rightward. Costs a few ops per hit."""
    subs = []
    for r in rules:
        ahead = r.ahead                   # no free-span padding: lookahead is tested before backtrack here
        p = Blob(2 + 2 + 2 * len(r.back) + 4 + 2 + 2 * len(ahead) + 6)
        bo = [p.ref(x) for x in r.back]; ic = p.ref(coverage(r.sub)); ao = [p.ref(x) for x in ahead]
        subs.append(H_(3, len(bo), *bo, 1, ic, len(ao), *ao, 1, 0, nested(r.sub)) + p.b)
    emit(6, subs)

def single(m): emit(1, [single_sub(m)])

def multiple(m):
    items = sorted(m.items())
    p = Blob(6 + 2 * len(items))
    offs = [p.ref(H_(len(q), *q)) for _, q in items]
    co = p.ref(coverage(m))
    emit(2, [H_(1, co, len(items), *offs) + p.b])

def ligature(m):
    """{(g0,g1,...): lig}"""
    first = {}
    for seq, lig in m.items(): first.setdefault(seq[0], []).append((seq[1:], lig))
    p = Blob(6 + 2 * len(first)); offs = []
    for g in sorted(first):
        ligs = [H_(l, len(t) + 1, *t) for t, l in first[g]]
        o, h = 2 + 2 * len(ligs), []
        for b in ligs: h.append(o); o += len(b)
        offs.append(p.ref(H_(len(h), *h) + b"".join(ligs)))
    co = p.ref(coverage(first))
    emit(4, [H_(1, co, len(offs), *offs) + p.b])

def at(sub, ctx, fill=INB):
    """rule whose context is given as {offset: glyphset}"""
    lo, hi = min(list(ctx) + [0]), max(list(ctx) + [0])
    return Rule(sub, [ctx.get(-i, fill) for i in range(1, -lo + 1)], [ctx.get(i, fill) for i in range(1, hi + 1)])

def ray(d, *rules):
    """a pass that may feed on its own output from direction d"""
    (rev if d > 0 else fwd)([at(sub, {d: src}) for sub, src in rules])

# ---------------------------------------------------------------- chess rules
SLIDE = lambda d: ("B", "Q") if d in DIAG else (*ROOK, "Q")

def targets(side):
    opp = OPP[side]
    src = lambda *ks: frozenset(a(kc(side, *ks), "from"))
    m = {A[c, "n"]: A[c, "tgt"] for c in [E] + OWN[opp]}
    me = {A[E, "n"]: A[E, "tgt"]}
    mo = {A[c, "n"]: A[c, "tgt"] for c in OWN[opp]}
    b = -FWD[side]
    rev([at(mo, {b + d: src(*PAWN)}) for d in (-1, 1)] +
        [at(me, {b: src(*PAWN)}), at(me, {b: EMP, 2 * b: src("P0")})] +
        [at(me, {b + d: src(*PAWN), b: a(opp + "P2")}) for d in (-1, 1)] +
        [at(m, {o: src("N")}) for o in KN] + [at(m, {d: src(*KING)}) for d in DIRS] +
        [at(me, {-2: src("K0"), -1: EMP, 1: a(side + "R0")}),
         at(me, {2: src("K0"), 1: EMP, -1: EMP, -2: a(side + "R0")})])
    r = lambda d: at({**mo, A[E, "n"]: TG[d,]}, {d: src(*SLIDE(d)) | {TG[d,]}})
    rev([r(d) for d in AHEAD]); fwd([r(d) for d in BACK])

def mark_en_passant(side):
    f = a(kc(side, *PAWN), "from")
    rev([at({A[E, "to"]: A[E, "toep"]}, {-FWD[side] + d: f}) for d in (-1, 1)])

def apply_move(side):
    opp = OPP[side]
    f = lambda *ks: a(kc(side, *ks), "from")
    b = -FWD[side]
    Eto = a(E, "to")
    rev([Rule({A[side + "P2", "n"]: A[side + "P", "n"]}),
         at({A[opp + "P2", "n"]: A[E, "n"]}, {FWD[side]: a(E, "toep")}),
         at({A[E, "to"]: A[side + "P2", "to"]}, {b: EMP, 2 * b: f("P0")}),
         at({A[E, "n"]: A[side + "R", "gh"]}, {-1: f("K0"), 1: Eto}),
         at({A[E, "n"]: A[side + "R", "gh"]}, {1: f("K0"), -1: Eto}),
         at({A[side + "R0", "n"]: A[E, "n"]}, {-1: Eto, -3: f("K0")}),
         at({A[side + "R0", "n"]: A[E, "n"]}, {2: Eto, 4: f("K0")})])
    # carry the moved piece to its target: only from/to squares are visible to this lookup
    frm, to = a(OWN[side], "from"), a([E] + OWN[opp], ("to", "toep"))
    r = []
    for new, ks in (("P", PAWN), ("N", "N"), ("B", "B"), ("R", ROOK), ("Q", "Q"), ("K", KING)):
        sub = {g: A[side + new, "to"] for g in to}
        r += [Rule(sub, back=[f(*ks)]), Rule(sub, ahead=[f(*ks)])]
    rev(r, frm | to | HTOK | TTOK)
    vac = {A[c, "from"]: VAC[c,] if side == "b" else A[E, "from"] for c in OWN[side]}
    gone = {A[side + "K0", "from"]: VAC["bKG",] if side == "b" else A[E, "gh"]}
    rev([at(gone, {2: a(side + "K", "to")}), at(gone, {-2: a(side + "K", "to")}), Rule(vac)])
    q = {A[side + "P", "to"]: A[side + "Q", "to"]}
    # last rank: no border column between the square and the edge of the board
    rev([Rule(q, back=[HTOK]) if side == "w" else Rule(q, ahead=[XX, TTOK])], XX | set(q) | HTOK | TTOK)

E_IN = [(A[E, "n"], "n"), (A[E, "from"], "from")] + [(g, k[3]) for k, g in RY.items()]
def emptied(kind, d, t=0):
    """empty squares that a ray passes through. Kings' rays start from a castled king's old square, all others cross it"""
    return {g: RY[kind, d, t, fl] for g, fl in E_IN + ([] if kind == "k" else [(A[E, "gh"], "from")])}

BAD = a(CODES, "bad")
def safety(side):
    """rays go out from the king (and castling squares); any enemy that they hit turns 'bad'"""
    opp = OPP[side]
    ks = a(kc(side, *KING)) | a(CODES, "gh")
    hit = lambda kinds: {A[c, f]: A[c, "bad"] for c in kc(opp, *kinds) for f in AF if f != "bad"}
    for d in DIRS:
        near = hit(SLIDE(d) + KING + (PAWN if d - FWD[opp] in (-1, 1) else ()))
        ray(d, (emptied("k", d) | near, ks), (emptied("k", d) | hit(SLIDE(d)), {RY["k", d, 0, f] for f in ("n", "from")}))
    rev([at(hit("N"), {o: ks}) for o in KN])

def copy_board(blank, final, digit, base, source):
    """blank boards copy the board to their right, one digit of the cell code per pass"""
    gap = [ALL] * (STRIDE - 1); n = len(final)
    rev([Rule({blank: digit[h,]}, ahead=gap + [{digit[h,]} | set().union(*(source(i) for i in range(n) if i // base == h))])
         for h in range((n + base - 1) // base)])
    rev([Rule({digit[h,]: final[h * base + l] for h in range(base) if h * base + l < n},
              ahead=gap + [set().union(*(source(i) for i in range(n) if i % base == l))]) for l in range(base)])

# most common codes first, so most cells are settled by the first rule tried
COPY = [E, 'wP0', 'bP0', 'wP', 'bP'] + [c for c in WH + BL if c[1:] not in ('P0', 'P')]

def movegen(side):
    """from master board M: one candidate board per pseudo-legal move, left of the master"""
    own = OWN[side]
    gap = [ALL] * (STRIDE - 1)
    # 16 boards, one per piece
    multiple({HM: ([HS] + [PAD3] * GAP + ([BK1] * 8 + [S[X, "n0"], S[Y, "n0"]]) * 8 + [TS]) * 16 + [HM]})
    copy_board(BK1, [S[c, "n0"] for c in COPY], S1, 5,
               lambda i: {M[COPY[i], h] for h in range(4)} | {S[COPY[i], f] for f in ("n0", "n1", "c1", "r1")})
    seen = {g for (_, f), g in S.items() if f != "n0"}
    rem = {M[c, h] for c in own for h in range(4)} | {S[c, "r1"] for c in own}
    n0 = lambda f, cs=CODES: {S[c, "n0"]: S[c, f] for c in cs}
    rev([Rule(n0("r1", own), ahead=[seen] + gap[1:] + [rem]), Rule(n0("c1", own), ahead=[ANY - seen] + gap[1:] + [rem]),
         Rule(n0("n1"), ahead=[seen])])
    single({g: A[c, "from" if f == "c1" else "n"] for (c, f), g in S.items()})
    targets(side)
    # count targets right to left, base 6; the header learns the total
    cells = {(c, f): {A[c, f]} for c in CODES for f in ("n", "from", "tgt")}
    cells[E, "tgt"] |= V(TG)
    r = []
    for x in range(6):
        nxt = {g for k, g in K1.items() if k[2] == x} | ({TS} if x == 0 else set())
        r += [Rule({g: K1[c, f, (x + 1) % 6] for (c, f), gs in cells.items() if f == "tgt" for g in gs}, ahead=[nxt]),
              Rule({g: K1[c, f, x] for (c, f), gs in cells.items() if f != "tgt" for g in gs}, ahead=[nxt])]
    rev(r)
    rev([Rule({HS: HL[x,]}, ahead=[{g for k, g in K1.items() if k[2] == x}]) for x in range(6)], {HS} | V(K1))
    r = []
    wrap = lambda k: k[1] == "tgt" and k[2] == 0
    for x in range(6):
        nxt = {g for k, g in K2.items() if k[2] == x} | ({TS} if x == 0 else set())
        if x < 5: r.append(Rule({g: K2[k[0], k[1], x + 1] for k, g in K1.items() if wrap(k)}, ahead=[nxt]))
        r.append(Rule({g: K2[k[0], k[1], x] for k, g in K1.items() if not wrap(k)}, ahead=[nxt]))
    rev(r)
    rev([Rule({HL[l,]: HSC[6 * x + l,] for l in range(6)}, ahead=[{g for k, g in K2.items() if k[2] == x}]) for x in range(5)], V(HL) | V(K2))
    # one board per target
    multiple({HSC[c,]: [SPAWN2] * c + [HS] for c in range(29)})
    multiple({SPAWN2: [HC] + [PAD2] * GAP + ([BK2] * 8 + [EE[X, "n0"], EE[Y, "n0"]]) * 8 + [TC]})
    single({g: KK[k[:2]] for k, g in K2.items()})
    keys = [(c, False) for c in COPY] + [(c, True) for c in own]
    def src(i):
        c, fr = keys[i]
        if fr: return {KK[c, "from"], EE[c, "fr0"], EE[c, "fr1"]}
        return {KK[c, "n"], KK[c, "tgt"], *(EE[c, f] for f in EF[:4])}
    copy_board(BK2, [EE[c, "fr0" if fr else "n0"] for c, fr in keys], E1, 6, src)
    seen = {g for (_, f), g in EE.items() if f not in ("n0", "fr0")}
    rem = {KK[c, "tgt"] for c in CODES} | {EE[c, "r1"] for c in CODES}
    n0 = lambda f: {EE[c, "n0"]: EE[c, f] for c in CODES}
    rev([Rule(n0("r1"), ahead=[seen] + gap[1:] + [rem]), Rule(n0("c1"), ahead=[ANY - seen] + gap[1:] + [rem]),
         Rule(n0("n1") | {EE[c, "fr0"]: EE[c, "fr1"] for c in CODES}, ahead=[seen])])
    multiple({g: [] for g in [*KK.values(), HS, TS, PAD3]})
    single({g: A[c, {"c1": "to", "fr0": "from", "fr1": "from"}.get(f, "n")] for (c, f), g in EE.items()})

# ---------------------------------------------------------------- evaluation
def pst(kind, sq):
    """0..7, from black's point of view; sq = row*8+file, row 0 is black's back rank"""
    r, f = divmod(sq, 8)
    cen = min(f, 7 - f)                       # 0 edge .. 3 center
    ring = min(cen, r, 7 - r)
    if kind in PAWN:
        if r >= 5: return r                   # 5, 6 (7 promotes)
        return {1: 1 if cen != 0 else 2, 2: [1, 1, 1, 2][cen], 3: [1, 1, 3, 5][cen], 4: [2, 2, 3, 5][cen]}.get(r, 0)
    if kind == "N": return [0, 2, 4, 5][ring]
    if kind == "B": return [1, 3, 4, 4][ring]
    if kind in ROOK: return 5 if r == 6 else [2, 2, 2, 3][cen]
    if kind == "Q": return [2, 3, 3, 3][ring]
    if kind in KING: return (6 if f in (6, 2) else 5 if f in (7, 1, 0) else 3) if r == 0 else 1 if r == 1 else 0

clip = lambda v, lo, hi: max(lo, min(hi, v))
def pos_score(pf, pt): return clip(5 + pt - pf, 0, POSN - 1)
level = lambda net, pos: (clip(net, NETLO, NETHI) - NETLO) * POSN + pos

def black_move():
    movegen("b")
    mark_en_passant("b")
    # what did we capture? (only the target square is visible)
    to = a(CODES, ("to", "toep"))
    rev([Rule({HC: Ha[v,]}, ahead=[a([w for w in WH if VAL[w[1:]] == v], "to") | (a(E, "toep") if v == 1 else set())]) for v in (1, 3, 5, 9)] +
        [Rule({HC: Ha[0,]}, ahead=[to])], to | {HC, TC})
    apply_move("b")
    # square values: the vacated and the reached square work out file, then rank, then value
    fsub = lambda f: {**{g: VF[c, f] for (c,), g in VAC.items()}, **{A[c, "to"]: TF[c, f] for c in BL}}
    rev([Rule(fsub(f), ahead=[NOTX] * (7 - f) + [XX]) for f in range(8)])
    rank = lambda r: dict(back=[XX] * r + [HTOK])
    k = lambda c: "K" if c == "bKG" else c[1:]
    val = lambda c, r, f: 8 if r == 6 and k(c) in PAWN else pst(k(c), r * 8 + f)
    rev([Rule({g: VV[val(c, r, f), "gh" if c == "bKG" else "from"] for (c, f), g in VF.items()}, **rank(r))
         for r in range(8)], XX | V(VF) | HTOK | TTOK)
    rev([Rule({g: TVF[c, pst(k(c), r * 8 + f)] for (c, f), g in TF.items()}, **rank(r))
         for r in range(8)], XX | V(TF) | HTOK | TTOK)
    p7 = pst("P", 6 * 8)
    rev([Rule({Ha[c,]: Hb[c, v] for c in CAPS}, ahead=[{VV[v, "from"], VV[v, "gh"]}]) for v in range(8)] +
        [Rule({Ha[c,]: Hb[c + 8, p7] for c in CAPS if c + 8 in CAPS}, ahead=[{VV[8, "from"]}])], V(VV) | HTOK | TTOK)
    rev([Rule({g: Hx[clip(c, 0, NETHI), pos_score(pf, v)] for (c, pf), g in Hb.items()},
              ahead=[{g for (_, x), g in TVF.items() if x == v}]) for v in range(8)], V(TVF) | HTOK | TTOK)
    single({**{g: A[E, f] for (_, f), g in VV.items()}, **{g: A[c, "to"] for (c, _), g in TVF.items()}})
    safety("b")
    rev([Rule({g: HD for g in Hx.values()}, ahead=[BAD])], BAD | HTOK | TTOK)
    # cheapest white attacker of every black piece
    def hurt(v):
        m = {A[c, f]: AT[c, "to" if f == "to" else "n", v] for c in BL if c[1] != "K" for f in ("n", "to", "gh")}
        return m | {g: AT[c, f, min(x, v)] for (c, f, x), g in AT.items() if c[1] != "K"}
    rev([at(hurt(1), {-FWD["w"] + d: occ("w", *PAWN)}) for d in (-1, 1)] + [at(hurt(3), {o: occ("w", "N")}) for o in KN])
    for d in DIRS:
        ks, v = (("B",), 3) if d in DIAG else (ROOK, 5)
        ray(d, *((hurt(x) | emptied("w", d, t), occ("w", *kk) | {RY["w", d, t, f] for f in ("n", "from")})
                 for t, kk, x in ((0, ks, v), (1, ("Q",), 9))))
    rev([at(hurt(9), {d: occ("w", *KING)}) for d in DIRS])      # like a queen, a king only wins loose pieces
    # defended? then white only wins the difference
    held = {g: DF[k] for k, g in AT.items()}
    rev([at(held, {o: occ("b", "N")}) for o in KN])
    for d in DIRS:
        ray(d, (held | emptied("b", d), occ("b", *SLIDE(d)) | {RY["b", d, 0, f] for f in ("n", "from")}))
    rev([at(held, {d: occ("b", *(KING + (PAWN if d + FWD["b"] in (-1, 1) else ())))}) for d in DIRS])
    single({**{g: LS[c, f, VAL[c[1:]]] for (c, f, v), g in AT.items()},
            **{g: LS[c, f, max(0, VAL[c[1:]] - v)] for (c, f, v), g in DF.items()}})
    # subtract white's best capture
    for L in LOSSES:
        ls = {g for (_, _, l), g in LS.items() if l == L}
        rev([Rule({g: Hy[level(n - L, p),] for (n, p), g in Hx.items()}, ahead=[ls])], ls | HTOK | TTOK)
    single({g: Hy[level(n, p),] for (n, p), g in Hx.items()})
    # argmax, one digit at a time; each filter sees only the headers still in the running
    alive = V(Hy)
    for i, (w, b) in enumerate(DIGITS):
        dig = [{g for (s,), g in Hy.items() if s // w % b == q} for q in range(b)]
        rev([Rule({g: Hl[i, m] for q in range(m) for g in dig[q]}, ahead=[dig[m] | {Hl[i, m]}]) for m in range(1, b)],
            alive | {Hl[i, m] for m in range(b)})
        kill_right(i, dig)
    rev([Rule({g: Hl[0, 0] for g in alive}, ahead=[alive]), Rule({HM: HMD}, back=[alive])], alive | {HM})
    rev([Rule({TC: TW}, back=[alive]), Rule({TM: TE}, back=[{HM}])], HTOK | TTOK)
    # lift out the winning board; if nothing was legal, lift out the master instead
    done, park = V(I), V(PARK)
    win = settle() | {g: I[c, 2 if f == "to" else 0] for (c, f, _), g in LS.items()}
    rev([Rule(win, ahead=[done | {TW}]), Rule({g: PARK[c,] for (c, h), g in M.items()}, ahead=[park | {TE}])])
    # drop every other board, and rebuild the gap of whichever one is left
    multiple({**{g: [] for g in (CELL - done - park) | (HTOK - {HI, HM} - alive) | {TC, TM, PAD2, PADM}},
              **{g: [HI] + [PADM] * GAP for g in alive | {HI, HM}}})
    single({**{g: I[c, 0] for (c,), g in PARK.items()}, HM: HI, TW: TI, **{g: HI for g in alive}})

def kill_right(i, dig):
    """type 6 format 2: a header dies if one to its left has a bigger digit (left to right, so it ripples)"""
    b = len(dig)
    cin = {g: q + 1 for q in range(b) for g in dig[q]}
    cbk = {**cin, **{Hk[i, q]: q + 1 for q in range(b)}}
    look = [nested({g: Hk[i, m] for q in range(m) for g in dig[q]} or {Hk[i, 0]: Hk[i, 0]}) for m in range(b)]
    p = Blob(12 + 2 * (b + 1))
    co, cb, ci, ca = p.ref(coverage(cin)), p.ref(classdef(cbk)), p.ref(classdef(cin)), p.ref(classdef({}))
    sets = [0]
    for q in range(b):
        rs = [H_(1, m + 1, 1, 0, 1, 0, look[m]) for m in range(q + 1, b)]
        if not rs: sets.append(0); continue
        o, h = 2 + 2 * len(rs), []
        for x in rs: h.append(o); o += len(x)
        sets.append(p.ref(H_(len(h), *h) + b"".join(rs)))
    emit(6, [H_(2, co, cb, ci, ca, len(sets), *sets) + p.b], filt(set(cbk)))

def settle():
    hl = {"from": 1, "to": 2, "toep": 2, "bad": 3}
    return {**{g: I[c, 1 if (c, f) == (E, "gh") else hl.get(f, 0)] for (c, f), g in A.items()},
            **{g: I[E, 1 if k[3] == "from" else 0] for k, g in RY.items()}}

# ---------------------------------------------------------------- one full move
def pick(nth, sub, vis):
    """mark the square named by the nth pending token: border of its row, then file, then the cell"""
    Q = V(QS)
    pre = [{TU}] + [Q] * nth
    rev([Rule({A[X, "n"]: XS}, ahead=[a(X) | {XS}] * (7 - r) + pre + [{QS[r * 8 + f,] for f in range(8)}]) for r in range(8)], a(X) | Q | {TU, XS})
    rev([Rule({XS: XF[f,]}, ahead=pre + [{QS[r * 8 + f,] for r in range(8)}]) for f in range(8)], {XS, TU} | Q)
    rev([Rule(sub, ahead=[NOTX] * (7 - f) + [{XF[f,]}]) for f in range(8)])

def step():
    """the same ~127 lookups for every move; only the two marked slots differ per move number"""
    Q, cellsA = V(QS), V(A) | V(XF) | V(TG) | V(RY)
    vis = HTOK | TTOK | Q
    rev([Rule({TI: TU}, ahead=[Q, Q])], vis)
    rev([Rule({g: A[c, "n"] for (c, h), g in I.items()}, ahead=[V(A) | {TU}])])
    pick(0, {A[c, "n"]: A[c, "from"] for c in WH}, vis)
    single({g: A[X, "n"] for g in XF.values()})
    targets("w")
    single({g: A[E, "tgt"] for g in TG.values()})
    pick(1, {A[c, "tgt"]: A[c, "to"] for c in CODES}, vis)
    single({**{A[c, "tgt"]: A[c, "n"] for c in CODES}, **{g: A[X, "n"] for g in XF.values()}})
    to, fr = a(CODES, "to"), a(CODES, "from")
    rev([Rule({TU: TV}, back=[to])], to | HTOK | TTOK)
    rev([Rule({A[c, "from"]: A[c, "n"] for c in CODES}, back=[HTOK], ahead=[TTOK])], to | fr | HTOK | TTOK)
    mark_en_passant("w")
    apply_move("w")
    safety("w")
    rev([Rule({TV: TU}, back=[BAD])], BAD | HTOK | TTOK)
    rev([Rule({**{g: M[c, 0] for (c, f), g in A.items()}, **{g: M[E, 0] for g in RY.values()}}, ahead=[V(M) | {TV}])])
    rev([Rule({HI: HM}, ahead=[{TV}])], HTOK | TTOK)
    single({**settle(), TV: TM, TU: TL})
    # consume the two typed squares, leave room for the reply
    rev([Rule({g: QA[k] for k, g in QS.items()}, back=[{TM, TL}]), Rule({g: QB[k] for k, g in QS.items()}, back=[Q, {TM, TL}])], vis)
    PROGRAM.append("typed")
    black_move()
    # write the reply down: tag files on the board, then each placeholder reads one digit
    rev([Rule({I[E, 1]: FT1[f,], **{I[c, 2]: FT2[c, f] for c in CODES}}, ahead=[V(I) - {I[X, h] for h in range(4)} | V(FT1) | V(FT2)] * (7 - f) + [{I[X, 0]}])
         for f in range(8)])
    for i, F in ((0, FT1), (2, FT2)):
        rev([Rule({RT_[i,]: RR[i, f]}, back=[{TI}, {g for k, g in F.items() if k[-1] == f}]) for f in range(8)], V(F) | TTOK | {RT_[i,]})
        rev([Rule({RT_[i + 1,]: RR[i + 1, r]}, back=[{TI}] + [{I[X, 0]}] * (8 - r) + [V(F)]) for r in range(8)], V(F) | TTOK | {RT_[i + 1,], I[X, 0]})
    PROGRAM.append("reply")

def write_typed(n, CH):
    sq = lambda s, k: [CH[n, k, FILES[s % 8]], CH[n, k + 1, str(8 - s // 8)]]
    multiple({**{QA[s,]: sq(s, 0) for s in range(64)}, **{QB[s,]: sq(s, 2) + [RT_[i,] for i in range(4)] for s in range(64)}})

def write_reply(n, CH):
    single({**{g: CH[n, 4 + i, FILES[x] if i % 2 == 0 else str(8 - x)] for (i, x), g in RR.items()},
            **{g: I[E, 1] for g in FT1.values()}, **{g: I[c, 2] for (c, f), g in FT2.items()}})

def epilogue():
    """once, on the final position: whose king is attacked, and does white still have a legal move?"""
    keep = {0: "n", 1: "from", 2: "to", 3: "n"}
    rev([Rule({g: A[c, keep[h]] for (c, h), g in I.items()}, ahead=[V(A) | {TI, TE}])])
    for side, t, yes in (("w", TI, TK), ("b", TE, TMATE)):
        safety(side)
        rev([Rule({t: yes}, back=[BAD])], BAD | HTOK | TTOK)
        single({g: A[E, k[3]] for k, g in RY.items()})
    single({**settle(), TE: TSTALE})
    for k, t in (("w", TK), ("b", TMATE)):
        ks = {I[k + x, h]: I[k + x, 3] for x in KING for h in range(4)}
        rev([Rule(ks, ahead=[{t}])], set(ks) | HTOK | TTOK)
    rev([Rule({TI: TMI, TK: TMK})])
    rev([Rule({g: M[k] for k, g in I.items()}, ahead=[V(M) | {TMI, TMK}])])
    rev([Rule({HI: HM}, ahead=[{TMI, TMK}])], HTOK | TTOK)
    movegen("w")
    mark_en_passant("w")
    apply_move("w")
    safety("w")
    rev([Rule({HC: HD}, ahead=[BAD])], BAD | HTOK | TTOK)
    rev([Rule({HM: HMOK}, back=[{HC}])], {HC, HM})
    rev([Rule({TMI: TI, TMK: TK}, back=[{HMOK}]), Rule({TMI: TSTALEW, TMK: TLOST}, back=[{HM}])], HTOK | TTOK)
    multiple({g: [] for g in [*A.values(), *RY.values(), HC, HD, TC, PAD2]})
    single({**{g: I[k] for k, g in M.items()}, HM: HI, HMOK: HI})

def program(moves, CH):
    c = CHR
    lig = {tuple(c[x] for x in w): START for w in ("chess", "Chess", "CHESS")}
    for s in range(64):
        for f in (FILES[s % 8], FILES[s % 8].upper()): lig[c[f], c[str(8 - s // 8)]] = QS[s,]
    ligature(lig)
    Q = V(QS); sp = c[" "]
    # optional (feature ss01): whatever comes first starts a game, no "chess" needed, and spaces never matter
    with optional("ss01"):
        ALONE = {g: alloc("ALONE", g) for g in [*c.values(), *Q]}
        rev([Rule({g: g for g in [*c.values(), START, *Q]}, back=[ALL]), Rule(ALONE)], free=False)
        multiple({x: [START, g] for g, x in ALONE.items()})
        multiple({c[x]: [] for x in " qQrRnN="})                     # also the letter after a pawn that becomes a queen; here it always does
    rev([Rule({c["-"]: DEL}, back=[Q], ahead=[Q]), Rule({sp: DEL}, back=[Q | {START}]), Rule({sp: DEL}, back=[{sp}, Q | {START}])], free=False)
    multiple({START: start_board(), DEL: []})
    mark = len(PROGRAM)
    step()
    body = PROGRAM[mark:]
    del PROGRAM[mark:]
    for n in range(moves):
        for k in body:
            if k == "typed": write_typed(n, CH)
            elif k == "reply": write_reply(n, CH)
            else: PROGRAM.append(k)
    epilogue()

def start_board():
    back = ["R0", "N", "B", "Q", "K0", "B", "N", "R0"]
    rows = [["b" + k for k in back], ["bP0"] * 8] + [[E] * 8] * 4 + [["wP0"] * 8, ["w" + k for k in back]]
    return [HI] + [PADM] * GAP + [I[c, 0] for r in rows for c in r + [X, Y]] + [TI] + [PAD] * FREE
