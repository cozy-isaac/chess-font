// The font's shaping program: HarfBuzz hands it the text, it plays the game and hands back a board.
// Built to WebAssembly and stored in the font's "Wasm" table. See HarfBuzz's docs/wasm-shaper.md for the interface.
#include "notation.h"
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
enum { WIDTH = 602, TOP = -450, LISTX = 8300, LISTY = -330, ROWS = 17, ROWH = 470, MAXOUT = 900 };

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
static char played[1024][8]; static int nplayed;                      // in chess notation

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
  u64 line = mix(level), yellow = 0, red = 0, dots = 0; static char ask[40]; const char *say = 0;
  int from = -1, stop = 0, half = 0, a = -1, b = -1; u32 i = 0, since = 0;                    // since: where the unfinished move starts
  static Reading r; Text t = {&c.info[0].codepoint, sizeof(Info), c.length};
  while (i < c.length && !stop) {
    read_move(&p, &t, i, from, &r);
    if (from < 0 && r.kind != NOTHING) since = i;
    i = r.used;
    if (r.kind == NOTHING) { if (from < 0) since = i; continue; }
    if (r.kind == HALF) {
      half = 1; if (from < 0 && r.square >= 0 && p.at[r.square] != 15 && r.used == since + 2) { from = r.square; continue; }
      break;
    }
    if (r.kind == WRONG) { say = "illegal move"; half = stop = 1; red = (r.square >= 0 ? BIT(r.square) : 0) | (from >= 0 ? BIT(from) : 0); break; }
    if (r.kind == PROMOTE) { say = "type q, r, b or n"; half = stop = 1; break; }
    if (r.kind == UNSURE) {                                          // "Nbd2 or Nfd2?"
      int n = 0, k = 0; half = stop = 1;
      for (int m = 0; m < r.nfit; m++) if (!PROMO(r.fit[m]) || PROMO(r.fit[m]) == Q) r.fit[k++] = r.fit[m];
      r.nfit = k;
      if (k > 3) say = "which one?";
      else { for (int m = 0; m < k; m++) { if (m) { const char *s = m < k - 1 ? ", " : " or "; while (*s) ask[n++] = *s++; } n += name_move(&p, r.fit[m], ask + n); if (PROMO(r.fit[m])) { while (ask[n - 1] != '=') n--; n--; } if (ask[n - 1] == '+' || ask[n - 1] == '#') n--; }
             ask[n++] = '?'; ask[n] = 0; say = n > 22 ? "which one?" : ask; }      // longer would run into the letters being typed
      break;
    }
    if (nplayed > 900) { say = "no moves left"; stop = 1; break; }
    Move m = r.move; a = FROM(m); b = TO(m); from = -1; half = 0; since = i;
    name_move(&p, m, played[nplayed++]); make(&p, m); seen[nseen++] = p.key; line = mix(line ^ m);
    if ((say = over(&p))) { stop = 1; break; }
    u32 h = line % KEPT; Move re = kept_key[h] == line ? kept_move[h] : 0;
    if (!re) {
      if (wait) { say = "thinking..."; stop = 1; break; }
      re = think(&p, level, line); kept_key[h] = line; kept_move[h] = re;
    }
    name_move(&p, re, played[nplayed++]); make(&p, re); seen[nseen++] = p.key; line = mix(line ^ re); a = FROM(re); b = TO(re);
    if ((say = over(&p))) stop = 1;
  }
  int check = in_check(&p, p.stm), king = LSB(p.pc[K] & p.col[p.stm]);
  if (!say) say = check ? "check" : nplayed ? "your move" : "type a move";

  // the board: yellow for the last move, red for a check or a move that isn't allowed
  put(BOARD, 0, 0);
  if (half && !red) {                                                // half a move: the pieces it could be, and where they can go
    for (int k = 0; k < r.nfit; k++) { yellow |= BIT(FROM(r.fit[k])); dots |= BIT(TO(r.fit[k])); }
    if (from >= 0) yellow |= BIT(from);
  }
  if (!half && a >= 0) yellow = BIT(a) | BIT(b);
  if (check && !(half && red)) red = BIT(king) | (attackers(&p, king, p.col[0] | p.col[1]) & p.col[!p.stm]);
  for (int s = 0; s < 64; s++) {
    int k = p.at[s], w = k == 15 ? 0 : 1 + (k & 7) + (k >> 3) * 6, h = red & BIT(s) ? 3 : yellow & BIT(s) ? 1 : 0;
    if (w || h) put(PIECES + s * 52 + w * 4 + h, 0, 0);
  }
  for (; dots; dots &= dots - 1) put(DOT + LSB(dots), 0, 0);

  int len = 0; while (say[len]) len++;
  text(MESSAGE, say, 8000 - len * WIDTH * 45 / 100, 0, 450);
  if (half) {                                                        // the letters of a move that isn't finished
    char s[8]; int k = 0; for (u32 x = since; x < c.length && k < 7; x++) { u32 z = letter(&t, x); if (z > 32 && z < 127) s[k++] = z; }
    s[k] = 0; text(MESSAGE, s, 0, 0, 450);
  }

  // the list of moves: the last 17 pairs
  int pairs = (nplayed + 1) / 2, skip = pairs > ROWS ? pairs - ROWS : 0;
  for (int n = skip; n < pairs; n++) {
    char s[8]; int j = 0, q = n + 1, y = TOP + LISTY - (n - skip) * ROWH, w = WIDTH * 315 / 1000;
    s[j++] = q > 99 ? '0' + q / 100 : ' '; s[j++] = q > 9 ? '0' + q / 10 % 10 : ' '; s[j++] = '0' + q % 10; s[j++] = '.'; s[j] = 0;
    text(SMALL, s, LISTX - w, y, 315); text(SMALL, played[n * 2], LISTX + 4 * w, y, 315);
    if (n * 2 + 1 < nplayed) text(SMALL, played[n * 2 + 1], LISTX + 12 * w, y, 315);
  }

  if (!buffer_contents_realloc(&c, count)) return 0;
  __builtin_memcpy(c.info, out, count * sizeof *out); __builtin_memcpy(c.pos, at, count * sizeof *at); c.length = count;
  int ok = buffer_set_contents(buffer, &c);
  buffer_contents_free(&c);
  return ok;
}
