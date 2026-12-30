// The font's shaping program: HarfBuzz hands it the text, it plays the game and hands back a board.
// Built to WebAssembly and stored in the font's "Wasm" table. See HarfBuzz's docs/wasm-shaper.md for the interface.
#include "engine.h"
#define IMPORT(n) __attribute__((import_module("env"), import_name(#n))) extern
typedef struct { u32 codepoint, mask, cluster, var1, var2; } Info;
typedef struct { int32_t x_advance, y_advance, x_offset, y_offset; u32 var; } Place;
typedef struct { u32 length; Info *info; Place *pos; } Contents;
typedef struct { u32 length; int32_t *coords; } Coords;
typedef struct { u32 tag, value, start, end; } Feature;
typedef struct { u32 length; Feature *features; } Features;
IMPORT(buffer_copy_contents) int buffer_copy_contents(u32 buffer, Contents *);
IMPORT(buffer_contents_realloc) int buffer_contents_realloc(Contents *, u32 size);
IMPORT(buffer_set_contents) int buffer_set_contents(u32 buffer, Contents *);
IMPORT(buffer_contents_free) void buffer_contents_free(Contents *);
IMPORT(font_copy_coords) int font_copy_coords(u32 font, Coords *);
IMPORT(coords_free) void coords_free(Coords *);
IMPORT(font_get_glyph) u32 font_get_glyph(u32 font, u32 codepoint, u32 selector);
IMPORT(font_get_scale) void font_get_scale(u32 font, int32_t *x, int32_t *y);
IMPORT(feature_copy_contents) int feature_copy_contents(Feature *, u32 n, Features *);
IMPORT(features_free) void features_free(Features *);

void *memset(void *d, int c, unsigned long n) { u8 *p = d; while (n--) *p++ = c; return d; }
void *memcpy(void *d, const void *s, unsigned long n) { u8 *p = d; const u8 *q = s; while (n--) *p++ = *q++; return d; }

// Where build.py put the drawings, in Unicode's private area. A square is 0 for a1 and 63 for h8.
enum { MESSAGE = 0xE000, SMALL = 0xE080, BOARD = 0xE100, PIECES = 0xE200, DOT = 0xF000 };
// The layout of build.py's drawings, in thousandths of the font size
enum { WIDTH = 602, TOP = -450, LISTX = 8300, LISTW = 2660, LISTY = -330, ROWS = 17, ROWH = 470, MAXOUT = 900 };

static Info out[MAXOUT]; static Place at[MAXOUT]; static u32 count; static u32 font; static int sx, sy;
static void put(u32 codepoint, int x, int y) {
  if (count >= MAXOUT) return;
  out[count] = (Info){font_get_glyph(font, codepoint, 0), 0, 0, 0, 0};
  at[count++] = (Place){0, 0, (int)((long long)x * sx / 1000), (int)((long long)y * sy / 1000), 0};
}
static int text(u32 set, const char *s, int x, int y, int size) { for (; *s; s++, x += WIDTH * size / 1000) if (*s != ' ') put(set + *s, x, y); return x; }

// Replies already worked out. HarfBuzz keeps this memory from one call to the next, so only the newest move needs any thought.
// If it ever starts afresh, the same thinking gives the same replies.
enum { KEPT = 4096 };
static u64 kept_key[KEPT]; static Move kept_move[KEPT];
static Move played[1024]; static int nplayed;

static const char *over(const Pos *p) {                              // is the game over, with p->stm to move?
  Move l[256];
  if (!legal_moves(p, l)) return !in_check(p, p->stm) ? "stalemate - draw" : p->stm ? "checkmate - you win" : "checkmate - the font wins";
  if (scant(p)) return "draw - too few pieces";
  if (p->half >= 100) return "draw - 50 quiet moves";
  int same = 0; for (int i = 0; i < nseen; i++) same += seen[i] == p->key;
  return same > 2 ? "draw - same board 3 times" : 0;
}

__attribute__((export_name("shape"))) int shape(u32 plan, u32 font_, u32 buffer, Feature *features, u32 nfeatures) {
  Contents c = {0}; Coords v = {0}; Features fs = {0};
  (void)plan; font = font_; count = 0; nplayed = 0;
  if (!buffer_copy_contents(buffer, &c)) return 0;
  font_get_scale(font, &sx, &sy);

  int level = 5, wait = 0;                                           // the STRG axis: -1 is level 1, 0 is level 5, 1 is level 10
  if (font_copy_coords(font, &v) && v.length) level = v.coords[0] < 0 ? 5 + (v.coords[0] * 4 - 8192) / 16384 : 5 + (v.coords[0] * 5 + 8192) / 16384;
  coords_free(&v);
  if (level < 1) level = 1;
  if (level > 10) level = 10;
  if (nfeatures && feature_copy_contents(features, nfeatures, &fs)) {
    for (u32 i = 0; i < fs.length; i++) if (fs.features[i].tag == ('W' << 24 | 'A' << 16 | 'I' << 8 | 'T')) wait = fs.features[i].value;
    features_free(&fs);
  }

  static Pos p; start(&p); nseen = 0; seen[nseen++] = p.key;
  u64 line = mix(level); const char *say = 0; int from = -1, bad = -1, stop = 0, first = 64, a = -1, b = -1; u32 i = 0, loose = 0;
  // two squares make a move; anything else is skipped
  while (i < c.length && !stop) {
    u32 f = c.info[i].codepoint | 32, r = i + 1 < c.length ? c.info[i + 1].codepoint : 0;
    if (f < 'a' || f > 'h' || r < '1' || r > '8') { i++; continue; }
    int s = (r - '1') * 8 + f - 'a'; i += 2; loose = i;
    if (from < 0) { from = s; continue; }
    Move l[256], m = 0; int n = legal_moves(&p, l);
    for (int k = 0; k < n; k++) if (FROM(l[k]) == from && TO(l[k]) == s && (!PROMO(l[k]) || PROMO(l[k]) == Q)) m = l[k];
    a = from; b = s; from = -1;
    if (!m) { say = "illegal move"; bad = a; first = b; stop = 1; break; }
    if (nplayed > 900) { say = "no moves left"; break; }
    make(&p, m); seen[nseen++] = p.key; played[nplayed++] = m; line = mix(line ^ m);
    if ((say = over(&p))) { stop = 1; break; }
    u32 h = line % KEPT; Move re = kept_key[h] == line ? kept_move[h] : 0;
    if (!re) {
      if (wait) { say = "thinking..."; stop = 1; break; }
      re = think(&p, level, line); kept_key[h] = line; kept_move[h] = re;
    }
    make(&p, re); seen[nseen++] = p.key; played[nplayed++] = re; line = mix(line ^ re); a = FROM(re); b = TO(re);
    if ((say = over(&p))) stop = 1;
  }
  int check = in_check(&p, p.stm), king = LSB(p.pc[K] & p.col[p.stm]);
  if (!say) say = check ? "check" : nplayed ? "your move" : "type a move";

  // the board: yellow for the last move, red for a check or a move that isn't allowed
  put(BOARD, 0, 0);
  u64 yellow = 0, red = 0, dots = 0;
  if (bad >= 0) red = BIT(bad) | BIT(first);
  else if (from >= 0) {                                              // half a move: show where that piece can go
    Move l[256]; int n = legal_moves(&p, l); yellow = BIT(from);
    for (int k = 0; k < n; k++) if (FROM(l[k]) == from) dots |= BIT(TO(l[k]));
  } else if (a >= 0) yellow = BIT(a) | BIT(b);
  if (check && bad < 0) red = BIT(king) | (attackers(&p, king, p.col[0] | p.col[1]) & p.col[!p.stm]);
  for (int s = 0; s < 64; s++) {
    int k = p.at[s], w = k == 15 ? 0 : 1 + (k & 7) + (k >> 3) * 6, h = red & BIT(s) ? 3 : yellow & BIT(s) ? 1 : 0;
    if (w || h) put(PIECES + s * 52 + w * 4 + h, 0, 0);
  }
  for (; dots; dots &= dots - 1) put(DOT + LSB(dots), 0, 0);

  int len = 0; while (say[len]) len++;
  text(MESSAGE, say, 8000 - len * WIDTH * 45 / 100, 0, 450);
  // letters that aren't part of a move yet
  char half[4] = {0}; int k = 0;
  if (!stop) {
    if (from >= 0) { half[k++] = 'a' + (from & 7); half[k++] = '1' + (from >> 3); }
    if (loose < c.length) { u32 t = c.info[c.length - 1].codepoint | 32; if (t >= 'a' && t <= 'h') half[k++] = t; }
  }
  text(MESSAGE, half, 0, 0, 450);

  // the list of moves: the last 34 pairs, in two columns
  int pairs = (nplayed + 1) / 2, skip = pairs > 2 * ROWS ? pairs - 2 * ROWS : 0;
  for (int n = skip; n < pairs; n++) {
    char s[20]; int j = 0, q = n + 1, slot = n - skip;
    if (q > 99) s[j++] = '0' + q / 100; else if (q > 9) ; else s[j++] = ' ';
    if (q > 9) s[j++] = '0' + q / 10 % 10;
    s[j++] = '0' + q % 10; s[j++] = '.';
    for (int e = 0; e < 2 && n * 2 + e < nplayed; e++) {
      Move m = played[n * 2 + e]; if (j < 4 || e) s[j++] = ' ';
      s[j++] = 'a' + (FROM(m) & 7); s[j++] = '1' + (FROM(m) >> 3); s[j++] = 'a' + (TO(m) & 7); s[j++] = '1' + (TO(m) >> 3);
    }
    s[j] = 0; text(SMALL, s, LISTX + slot / ROWS * LISTW, TOP + LISTY - slot % ROWS * ROWH, 315);
  }

  if (!buffer_contents_realloc(&c, count)) return 0;
  __builtin_memcpy(c.info, out, count * sizeof *out); __builtin_memcpy(c.pos, at, count * sizeof *at); c.length = count;
  int ok = buffer_set_contents(buffer, &c);
  buffer_contents_free(&c);
  return ok;
}
