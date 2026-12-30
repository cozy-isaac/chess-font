// Reading and writing moves. Both styles work and can be mixed: chess notation (e4, Nf3, exd5, O-O, e8=Q) and two squares (e2e4).
// They can't be confused: a square with your own piece on it is where a move starts, and any other square is where one ends.
#pragma once
#include "engine.h"

static int name_square(char *o, int s) { o[0] = 'a' + (s & 7); o[1] = '1' + (s >> 3); return 2; }
static int name_move(const Pos *p, Move m, char *o) {                // in chess notation; returns the length, at most 7
  int f = FROM(m), t = TO(m), k = p->at[f] & 7, n = 0, d = t - f; char *start = o; Move l[256]; Pos q;
  if (k == K && (d == 2 || d == -2)) { const char *s = d > 0 ? "O-O" : "O-O-O"; while (*s) *o++ = *s++; }
  else {
    if (k != P) {
      int others = 0, file = 0, rank = 0; n = legal_moves(p, l); *o++ = "PNBRQK"[k];
      for (int i = 0; i < n; i++) { int g = FROM(l[i]); if (g != f && TO(l[i]) == t && (p->at[g] & 7) == k) { others = 1; file |= (g & 7) == (f & 7); rank |= g >> 3 == f >> 3; } }
      if (others && (!file || rank)) *o++ = 'a' + (f & 7);
      if (others && file) *o++ = '1' + (f >> 3);
    }
    if (p->at[t] != 15 || (k == P && (d & 7))) { if (k == P) *o++ = 'a' + (f & 7); *o++ = 'x'; }
    o += name_square(o, t);
    if (PROMO(m)) { *o++ = '='; *o++ = "PNBRQK"[PROMO(m)]; }
  }
  q = *p; make(&q, m);
  if (in_check(&q, q.stm)) *o++ = legal_moves(&q, l) ? '+' : '#';
  *o = 0; return o - start;
}

// What the text from one point on says. UNSURE: it fits several moves. HALF: it stops partway; fit[] is where it could still go.
enum { NOTHING, MOVE, HALF, WRONG, UNSURE, PROMOTE };
typedef struct { int kind, used, nfit, square; Move move, fit[256]; } Reading;
typedef struct { const u32 *text; u32 stride, n; } Text;             // characters are stride bytes apart
static u32 letter(const Text *t, u32 i) { return i < t->n ? *(const u32 *)((const u8 *)t->text + i * t->stride) : 0; }
static int file_of(u32 c) { c |= 32; return c >= 'a' && c <= 'h' ? (int)c - 'a' : -1; }
static int rank_of(u32 c) { return c >= '1' && c <= '8' ? (int)c - '1' : -1; }
static int piece_of(u32 c) { switch (c | 32) { case 'n': return N; case 'b': return B; case 'r': return R; case 'q': return Q; case 'k': return K; } return -1; }
static int is_o(u32 c) { return c == 'O' || c == 'o' || c == '0'; }

static void settle(const Text *t, u32 i, Reading *r) {               // fit[] holds the moves the text could mean; i is just past it
  r->used = i;
  if (!r->nfit) { r->kind = WRONG; return; }
  for (int k = 1; k < r->nfit; k++) if (FROM(r->fit[k]) != FROM(r->fit[0])) { r->kind = UNSURE; return; }
  r->move = r->fit[0]; r->kind = MOVE;
  if (!PROMO(r->move)) return;
  while (letter(t, i) == '=' || letter(t, i) == ' ') i++;
  int k = piece_of(letter(t, i));
  if (k < N || k > Q) { r->kind = PROMOTE; r->used = i; return; }
  r->move = (r->move & 4095) | k << 12; r->used = i + 1;
}
// Keeps the legal moves of one kind of piece (-1: any) from a file, from a rank and to a square, where -1 means any.
static void only(Reading *r, const Pos *p, const Move *l, int n, int type, int file, int rank, int to) {
  r->nfit = 0;
  for (int i = 0; i < n; i++) {
    int f = FROM(l[i]);
    if ((type < 0 || (p->at[f] & 7) == type) && (file < 0 || (f & 7) == file) && (rank < 0 || f >> 3 == rank) && (to < 0 || TO(l[i]) == to)) r->fit[r->nfit++] = l[i];
  }
}
static int target(const Text *t, u32 *i) {                           // a square after an optional x or dash; -1: not a square, -2: the text ends
  u32 c = letter(t, *i); if (c == 'x' || c == 'X' || c == '-') c = letter(t, ++*i);
  if (!c) return -2;
  int f = file_of(c); if (f < 0) return -1;
  c = letter(t, *i + 1); if (!c) return -2;
  int r = rank_of(c); if (r < 0) return -1;
  *i += 2; return r * 8 + f;
}
static void read_piece(const Pos *p, const Text *t, u32 i, int type, const Move *l, int n, Reading *r) {     // i is just past the piece's letter
  int file = -1, rank = -1, s; u32 c = letter(t, i);
  if (file_of(c) >= 0 && rank_of(letter(t, i + 1)) >= 0) {
    s = rank_of(letter(t, i + 1)) * 8 + file_of(c); r->square = s;
    if (p->at[s] == (type | p->stm << 3)) { file = s & 7; rank = s >> 3; i += 2; }      // Nb1d2: where it starts
    else { only(r, p, l, n, type, -1, -1, s); settle(t, i + 2, r); return; }
  } else if (file_of(c) >= 0 && letter(t, i + 1)) { file = file_of(c); i++; }
  else if (rank_of(c) >= 0) { rank = rank_of(c); i++; }
  else if (file_of(c) >= 0) {                                        // Nb: on its way to the b file, or from it
    r->kind = HALF; only(r, p, l, n, type, -1, -1, -1); int k = 0;
    for (int j = 0; j < r->nfit; j++) if ((FROM(r->fit[j]) & 7) == file_of(c) || (TO(r->fit[j]) & 7) == file_of(c)) r->fit[k++] = r->fit[j];
    r->nfit = k; return;
  }
  s = target(t, &i);
  if (s == -1) return;
  only(r, p, l, n, type, file, rank, s < 0 ? -1 : s); r->square = s;
  if (s == -2) r->kind = HALF; else settle(t, i, r);
}
static void read_move(const Pos *p, const Text *t, u32 i, int from, Reading *r) {    // from: a square typed before this, or -1
  Move l[256]; int n = legal_moves(p, l), me = p->stm << 3; u32 c = letter(t, i), d = letter(t, i + 1); int f = file_of(c), k = rank_of(d);
  r->kind = NOTHING; r->used = i + 1; r->nfit = 0; r->square = -1; r->move = 0;
  if (from >= 0) {
    if (f >= 0 && !d) { r->kind = HALF; only(r, p, l, n, -1, from & 7, from >> 3, -1); return; }
    if (f < 0 || k < 0) return;
    r->square = k * 8 + f; only(r, p, l, n, -1, from & 7, from >> 3, r->square); settle(t, i + 2, r); return;
  }
  if (is_o(c)) {                                                     // castling, with or without dashes
    u32 j = i + 1; int os = 1;
    for (; os < 3; os++) { u32 z = j + (letter(t, j) == '-'); if (!is_o(letter(t, z))) { if (os == 1 && !letter(t, z)) r->kind = HALF; break; } j = z + 1; }
    if (os == 1) return;
    int side = os == 3 ? -2 : 2, other = 0;
    for (int m = 0; m < n; m++) if ((p->at[FROM(l[m])] & 7) == K) { int go = TO(l[m]) - FROM(l[m]); if (go == side) r->fit[r->nfit++] = l[m]; else if (go == -2) other = 1; }
    if (!r->nfit && other && os == 2 && (!letter(t, j) || (letter(t, j) == '-' && !letter(t, j + 1)))) { r->kind = HALF; return; }
    settle(t, j, r); return;
  }
  int type = piece_of(c);
  if (c == 'B' && k >= 0) {                                          // B1c3 is a bishop only if two of them share a file; otherwise it's the square b1
    u64 b = p->pc[B] & p->col[p->stm]; int twin = 0; for (int x = 0; x < 8; x++) twin |= COUNT(b & (FILEA << x)) > 1;
    if (!twin) type = -1;
  }
  if (type >= 0 && c != 'b') { read_piece(p, t, i + 1, type, l, n, r); return; }
  if (f < 0) return;
  if (!d) { r->kind = HALF; return; }
  if (k >= 0) {
    int s = r->square = k * 8 + f; r->used = i + 2;
    if (p->at[s] != 15 && (p->at[s] & 8) == me) { only(r, p, l, n, -1, f, k, -1); r->kind = HALF; return; }     // e2: where a move starts
    only(r, p, l, n, P, f, -1, s);
    if (r->nfit) { settle(t, i + 2, r); return; }
    only(r, p, l, n, P, -1, -1, s); r->kind = r->nfit ? UNSURE : WRONG; return;                                 // d5 when only exd5 is possible
  }
  if (d != 'x' && d != 'X' && file_of(d) < 0) return;                // a pawn that takes: exd5 or ed5
  u32 j = i + 1; int s = target(t, &j);
  if (s == -1) return;
  only(r, p, l, n, P, f, -1, s < 0 ? -1 : s); r->square = s;
  if (s == -2) { r->kind = HALF; int m = 0; for (int x = 0; x < r->nfit; x++) if ((TO(r->fit[x]) & 7) != f) r->fit[m++] = r->fit[x]; r->nfit = m; return; }
  if (!r->nfit && c == 'b') { read_piece(p, t, i + 1, B, l, n, r); return; }                                   // bc4, if no pawn can: a bishop in lower case
  settle(t, j, r);
}
