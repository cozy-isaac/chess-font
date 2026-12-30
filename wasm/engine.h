// A small chess engine with no libraries, so it fits inside a font. White is 0, black is 1; a1 is square 0.
// The same position and history always give the same answer: a font replays the whole game on every key.
#pragma once
#include <stdint.h>
typedef uint64_t u64; typedef uint32_t u32; typedef uint16_t u16; typedef uint8_t u8; typedef int8_t i8; typedef int16_t i16;
enum { P, N, B, R, Q, K, NONE };
enum { MATE = 30000, INF = 32000, MAXPLY = 64 };
#define BIT(s) (1ull << (s))
#define LSB(b) __builtin_ctzll(b)
#define MSB(b) (63 - __builtin_clzll(b))
#define COUNT(b) __builtin_popcountll(b)
#define FILEA 0x0101010101010101ull

typedef struct { u64 pc[6], col[2], key; u8 at[64]; u8 stm, castle, ep, half; i16 mg, eg; u8 phase; } Pos;   // at: type | color << 3, 15 = empty
typedef u16 Move;                                                                                             // from | to << 6 | promotion << 12 (N..Q)
#define FROM(m) ((m) & 63)
#define TO(m) ((m) >> 6 & 63)
#define PROMO(m) ((m) >> 12)

// ------------------------------------------------------------ tables
// Piece values and square tables: PeSTO, by Ronald Friederich. Rank 8 first, from white's side.
static const i16 VMG[6] = {82, 337, 365, 477, 1025, 0}, VEG[6] = {94, 281, 297, 512, 936, 0};
static const i16 TMG[6][64] = {
{0,0,0,0,0,0,0,0, 98,134,61,95,68,126,34,-11, -6,7,26,31,65,56,25,-20, -14,13,6,21,23,12,17,-23, -27,-2,-5,12,17,6,10,-25, -26,-4,-4,-10,3,3,33,-12, -35,-1,-20,-23,-15,24,38,-22, 0,0,0,0,0,0,0,0},
{-167,-89,-34,-49,61,-97,-15,-107, -73,-41,72,36,23,62,7,-17, -47,60,37,65,84,129,73,44, -9,17,19,53,37,69,18,22, -13,4,16,13,28,19,21,-8, -23,-9,12,10,19,17,25,-16, -29,-53,-12,-3,-1,18,-14,-19, -105,-21,-58,-33,-17,-28,-19,-23},
{-29,4,-82,-37,-25,-42,7,-8, -26,16,-18,-13,30,59,18,-47, -16,37,43,40,35,50,37,-2, -4,5,19,50,37,37,7,-2, -6,13,13,26,34,12,10,4, 0,15,15,15,14,27,18,10, 4,15,16,0,7,21,33,1, -33,-3,-14,-21,-13,-12,-39,-21},
{32,42,32,51,63,9,31,43, 27,32,58,62,80,67,26,44, -5,19,26,36,17,45,61,16, -24,-11,7,26,24,35,-8,-20, -36,-26,-12,-1,9,-7,6,-23, -45,-25,-16,-17,3,0,-5,-33, -44,-16,-20,-9,-1,11,-6,-71, -19,-13,1,17,16,7,-37,-26},
{-28,0,29,12,59,44,43,45, -24,-39,-5,1,-16,57,28,54, -13,-17,7,8,29,56,47,57, -27,-27,-16,-16,-1,17,-2,1, -9,-26,-9,-10,-2,-4,3,-3, -14,2,-11,-2,-5,2,14,5, -35,-8,11,2,8,15,-3,1, -1,-18,-9,10,-15,-25,-31,-50},
{-65,23,16,-15,-56,-34,2,13, 29,-1,-20,-7,-8,-4,-38,-29, -9,24,2,-16,-20,6,22,-22, -17,-20,-12,-27,-30,-25,-14,-36, -49,-1,-27,-39,-46,-44,-33,-51, -14,-14,-22,-46,-44,-30,-15,-27, 1,7,-8,-64,-43,-16,9,8, -15,36,12,-54,8,-28,24,14}};
static const i16 TEG[6][64] = {
{0,0,0,0,0,0,0,0, 178,173,158,134,147,132,165,187, 94,100,85,67,56,53,82,84, 32,24,13,5,-2,4,17,17, 13,9,-3,-7,-7,-8,3,-1, 4,7,-6,1,0,-5,-1,-8, 13,8,8,10,13,0,2,-7, 0,0,0,0,0,0,0,0},
{-58,-38,-13,-28,-31,-27,-63,-99, -25,-8,-25,-2,-9,-25,-24,-52, -24,-20,10,9,-1,-9,-19,-41, -17,3,22,22,22,11,8,-18, -18,-6,16,25,16,17,4,-18, -23,-3,-1,15,10,-3,-20,-22, -42,-20,-10,-5,-2,-20,-23,-44, -29,-51,-23,-15,-22,-18,-50,-64},
{-14,-21,-11,-8,-7,-9,-17,-24, -8,-4,7,-12,-3,-13,-4,-14, 2,-8,0,-1,-2,6,0,4, -3,9,12,9,14,10,3,2, -6,3,13,19,7,10,-3,-9, -12,-3,8,10,13,3,-7,-15, -14,-18,-7,-1,4,-9,-15,-27, -23,-9,-23,-5,-9,-16,-5,-17},
{13,10,18,15,12,12,8,5, 11,13,13,11,-3,3,8,3, 7,7,7,5,4,-3,-5,-3, 4,3,13,1,2,1,-1,2, 3,5,8,4,-5,-6,-8,-11, -4,0,-5,-1,-7,-12,-8,-16, -6,-6,0,2,-9,-9,-11,-3, -9,2,3,-1,-5,-13,4,-20},
{-9,22,22,27,27,19,10,20, -17,20,32,41,58,25,30,0, -20,6,9,49,47,35,19,9, 3,22,24,45,57,40,57,36, -18,28,19,47,31,34,39,23, -16,-27,15,6,9,17,10,5, -22,-23,-30,-16,-16,-23,-36,-32, -33,-28,-22,-43,-5,-32,-20,-41},
{-74,-35,-18,-18,-11,15,4,-17, -12,17,14,17,17,38,23,11, 10,17,23,15,20,45,44,13, -8,22,24,27,26,33,26,3, -18,-4,21,24,27,23,9,-11, -19,-3,11,21,23,16,7,-9, -27,-11,4,13,14,4,-5,-17, -53,-34,-21,-11,-28,-14,-24,-43}};
static const u8 PHASE[6] = {0, 1, 1, 2, 4, 0};
static u64 RAY[8][64], KNIGHT[64], KING[64], PAWN[2][64], PASSED[2][64], ADJ[8], ZP[2][6][64], ZC[16], ZE[65], ZS;
static u8 LMR[64][64], CASTLE[64];
static int ready;

static u64 rnd_state = 0x9E3779B97F4A7C15ull;
static u64 mix(u64 x) { x ^= x >> 30; x *= 0xBF58476D1CE4E5B9ull; x ^= x >> 27; x *= 0x94D049BB133111EBull; return x ^ x >> 31; }
static u64 rnd(void) { return mix(rnd_state += 0x9E3779B97F4A7C15ull); }
static int log2x16(int n) { int l = 31 - __builtin_clz(n); return l * 16 + (((n << 4) >> l) & 15); }
static void setup(void) {
  if (ready) return;
  ready = 1;
  static const i8 DX[8] = {0, 1, 1, -1, 0, -1, -1, 1}, DY[8] = {1, 0, 1, 1, -1, 0, -1, -1};      // first four go up the board
  static const i8 NX[8] = {1, 2, 2, 1, -1, -2, -2, -1}, NY[8] = {2, 1, -1, -2, -2, -1, 1, 2};
  for (int s = 0; s < 64; s++) {
    int x = s & 7, y = s >> 3;
    for (int d = 0; d < 8; d++) {
      for (int a = x + DX[d], b = y + DY[d]; a >= 0 && a < 8 && b >= 0 && b < 8; a += DX[d], b += DY[d]) RAY[d][s] |= BIT(b * 8 + a);
      int a = x + DX[d], b = y + DY[d]; if (a >= 0 && a < 8 && b >= 0 && b < 8) KING[s] |= BIT(b * 8 + a);
      a = x + NX[d], b = y + NY[d]; if (a >= 0 && a < 8 && b >= 0 && b < 8) KNIGHT[s] |= BIT(b * 8 + a);
    }
    for (int d = -1; d < 2; d += 2) if (x + d >= 0 && x + d < 8) { if (y < 7) PAWN[0][s] |= BIT(s + 8 + d); if (y > 0) PAWN[1][s] |= BIT(s - 8 + d); }
    for (int d = -1; d < 2; d++) if (x + d >= 0 && x + d < 8) { PASSED[0][s] |= RAY[0][s + d]; PASSED[1][s] |= RAY[4][s + d]; }
    CASTLE[s] = 15;
    for (int c = 0; c < 2; c++) for (int p = 0; p < 6; p++) ZP[c][p][s] = rnd();
  }
  CASTLE[0] = 13; CASTLE[7] = 14; CASTLE[4] = 12; CASTLE[56] = 7; CASTLE[63] = 11; CASTLE[60] = 3;
  for (int i = 0; i < 16; i++) ZC[i] = rnd();
  for (int i = 0; i < 64; i++) ZE[i] = rnd();
  ZS = rnd();
  for (int f = 0; f < 8; f++) ADJ[f] = (f ? FILEA << (f - 1) : 0) | (f < 7 ? FILEA << (f + 1) : 0);
  for (int d = 1; d < 64; d++) for (int n = 1; n < 64; n++) LMR[d][n] = (192 + log2x16(d) * log2x16(n) * 10 / 45) / 256;
}

static inline u64 up(int d, int s, u64 occ) { u64 r = RAY[d][s], b = r & occ; return b ? r ^ RAY[d][LSB(b)] : r; }
static inline u64 dn(int d, int s, u64 occ) { u64 r = RAY[d][s], b = r & occ; return b ? r ^ RAY[d][MSB(b)] : r; }
static inline u64 rook(int s, u64 o) { return up(0, s, o) | up(1, s, o) | dn(4, s, o) | dn(5, s, o); }
static inline u64 bishop(int s, u64 o) { return up(2, s, o) | up(3, s, o) | dn(6, s, o) | dn(7, s, o); }
static inline u64 attacks(int t, int s, u64 o) { return t == N ? KNIGHT[s] : t == B ? bishop(s, o) : t == R ? rook(s, o) : t == Q ? rook(s, o) | bishop(s, o) : KING[s]; }
static u64 attackers(const Pos *p, int s, u64 o) {
  return (PAWN[1][s] & p->pc[P] & p->col[0]) | (PAWN[0][s] & p->pc[P] & p->col[1]) | (KNIGHT[s] & p->pc[N]) | (KING[s] & p->pc[K]) |
         (bishop(s, o) & (p->pc[B] | p->pc[Q])) | (rook(s, o) & (p->pc[R] | p->pc[Q]));
}
static inline int attacked(const Pos *p, int s, int by) { return (attackers(p, s, p->col[0] | p->col[1]) & p->col[by]) != 0; }
static inline int in_check(const Pos *p, int c) { return attacked(p, LSB(p->pc[K] & p->col[c]), !c); }

// ------------------------------------------------------------ board
static inline void flip(Pos *p, int c, int t, int s, int on) {
  p->pc[t] ^= BIT(s); p->col[c] ^= BIT(s); p->key ^= ZP[c][t][s];
  int q = c ? s : s ^ 56, sg = (c ? -1 : 1) * (on ? 1 : -1);
  p->mg += sg * (VMG[t] + TMG[t][q]); p->eg += sg * (VEG[t] + TEG[t][q]); p->phase += on ? PHASE[t] : -PHASE[t];
  p->at[s] = on ? t | c << 3 : 15;
}
static void start(Pos *p) {
  setup();
  __builtin_memset(p, 0, sizeof *p); __builtin_memset(p->at, 15, 64);
  static const u8 back[8] = {R, N, B, Q, K, B, N, R};
  for (int f = 0; f < 8; f++) { flip(p, 0, back[f], f, 1); flip(p, 0, P, 8 + f, 1); flip(p, 1, P, 48 + f, 1); flip(p, 1, back[f], 56 + f, 1); }
  p->castle = 15; p->ep = 64; p->key ^= ZC[15];
}
static void make(Pos *p, Move m) {                                  // pseudo-legal; the caller looks for a king left in check
  int c = p->stm, f = FROM(m), t = TO(m), k = p->at[f] & 7, v = p->at[t];
  p->key ^= ZC[p->castle] ^ ZE[p->ep]; p->half++;
  if (v != 15) { flip(p, !c, v & 7, t, 0); p->half = 0; }
  flip(p, c, k, f, 0);
  int ep = p->ep; p->ep = 64;
  if (k == P) {
    p->half = 0;
    if (t == ep) flip(p, !c, P, t ^ 8, 0);
    if ((f ^ t) == 16 && (PAWN[c][(f + t) >> 1] & 0) == 0 && (PAWN[c][(f + t) / 2] & p->pc[P] & p->col[!c])) p->ep = (f + t) / 2;
    flip(p, c, PROMO(m) ? PROMO(m) : P, t, 1);
  } else {
    flip(p, c, k, t, 1);
    if (k == K && (f - t == 2 || t - f == 2)) { int a = t > f ? t + 1 : t - 2, b = (f + t) / 2; flip(p, c, R, a, 0); flip(p, c, R, b, 1); }
  }
  p->castle &= CASTLE[f] & CASTLE[t]; p->key ^= ZC[p->castle] ^ ZE[p->ep] ^ ZS; p->stm = !c;
}
static int gen(const Pos *p, Move *l, int loud) {                   // loud: captures and queens only
  int c = p->stm, n = 0; u64 me = p->col[c], you = p->col[!c], occ = me | you;
  for (u64 b = p->pc[P] & me; b; b &= b - 1) {
    int s = LSB(b), d = c ? -8 : 8, r = s >> 3, last = c ? 1 : 6;
    u64 to = PAWN[c][s] & (you | (p->ep < 64 ? BIT(p->ep) : 0));
    if (!(occ & BIT(s + d)) && (!loud || r == last)) { to |= BIT(s + d); if (r == (c ? 6 : 1) && !(occ & BIT(s + 2 * d))) to |= BIT(s + 2 * d); }
    for (; to; to &= to - 1) {
      Move m = s | LSB(to) << 6;
      if (r == last) { l[n++] = m | Q << 12; if (!loud) { l[n++] = m | N << 12; l[n++] = m | R << 12; l[n++] = m | B << 12; } } else l[n++] = m;
    }
  }
  for (int t = N; t <= K; t++) for (u64 b = p->pc[t] & me; b; b &= b - 1) {
    int s = LSB(b);
    for (u64 to = attacks(t, s, occ) & (loud ? you : ~me); to; to &= to - 1) l[n++] = s | LSB(to) << 6;
  }
  if (!loud) {
    int k = c ? 60 : 4, r = p->castle >> (c * 2);
    if ((r & 1) && !(occ & (BIT(k + 1) | BIT(k + 2))) && !attacked(p, k, !c) && !attacked(p, k + 1, !c)) l[n++] = k | (k + 2) << 6;
    if ((r & 2) && !(occ & (BIT(k - 1) | BIT(k - 2) | BIT(k - 3))) && !attacked(p, k, !c) && !attacked(p, k - 1, !c)) l[n++] = k | (k - 2) << 6;
  }
  return n;
}
static int legal(const Pos *p, Move m, Pos *q) { *q = *p; make(q, m); return !in_check(q, p->stm); }
static int legal_moves(const Pos *p, Move *l) {
  Pos q; int n = gen(p, l, 0), k = 0;
  for (int i = 0; i < n; i++) if (legal(p, l[i], &q)) l[k++] = l[i];
  return k;
}

// ------------------------------------------------------------ evaluation, for the side to move
static int evaluate(const Pos *p) {
  int mg = p->mg, eg = p->eg; u64 occ = p->col[0] | p->col[1];
  static const i8 MOB0[6] = {0, 4, 6, 6, 13, 0}, MOBM[6] = {0, 4, 5, 3, 1, 0}, MOBE[6] = {0, 4, 5, 5, 3, 0}, HIT[6] = {0, 9, 9, 13, 20, 0};
  static const i16 PM[8] = {0, 0, 2, 5, 15, 30, 55, 0}, PE[8] = {0, 5, 12, 25, 45, 80, 130, 0};
  for (int c = 0; c < 2; c++) {
    int sg = c ? -1 : 1, m = 0, e = 0, danger = 0, hitters = 0;
    u64 me = p->col[c], mp = p->pc[P] & me, op = p->pc[P] & p->col[!c]; int ok = LSB(p->pc[K] & p->col[!c]), k = LSB(p->pc[K] & me);
    u64 ring = KING[ok] | BIT(ok);
    u64 cover = c ? (op & ~FILEA) << 7 | (op & ~(FILEA << 7)) << 9 : (op & ~FILEA) >> 9 | (op & ~(FILEA << 7)) >> 7;
    for (u64 b = mp; b; b &= b - 1) {
      int s = LSB(b), f = s & 7, r = c ? 7 - (s >> 3) : s >> 3;
      if (!(mp & ADJ[f])) { m -= 10; e -= 14; }
      if (mp & RAY[c ? 4 : 0][s]) { m -= 6; e -= 18; }
      else if (!(op & PASSED[c][s])) {
        m += PM[r]; e += PE[r];
        if (mp & (PAWN[!c][s] | KING[s])) e += PE[r] / 4;
        int t = s + (c ? -8 : 8), a = (t & 7) - (ok & 7), a2 = (t >> 3) - (ok >> 3), z = (t & 7) - (k & 7), z2 = (t >> 3) - (k >> 3);
        a = a < 0 ? -a : a; a2 = a2 < 0 ? -a2 : a2; z = z < 0 ? -z : z; z2 = z2 < 0 ? -z2 : z2;
        if (r > 2) e += ((a > a2 ? a : a2) * 5 - (z > z2 ? z : z2) * 2) * (r - 2);
        if (r > 2 && (occ & BIT(t))) { m -= PM[r] / 3; e -= PE[r] / 3; }
      }
      if (PAWN[!c][s] & mp) { m += 6; e += 4; }
    }
    if (COUNT(p->pc[B] & me) > 1) { m += 25; e += 45; }
    for (int t = N; t <= Q; t++) for (u64 b = p->pc[t] & me; b; b &= b - 1) {
      int s = LSB(b); u64 a = attacks(t, s, t == B ? occ ^ (p->pc[Q] & me) : t == R ? occ ^ ((p->pc[R] | p->pc[Q]) & me) : occ);
      int n = COUNT(a & ~me & ~cover) - MOB0[t]; m += n * MOBM[t]; e += n * MOBE[t];
      if (a & ring) { hitters++; danger += HIT[t] * COUNT(a & ring); }
      if (t == R && !(mp & (FILEA << (s & 7)))) { m += op & (FILEA << (s & 7)) ? 12 : 28; e += 8; }
      if ((t == N || t == B) && (PAWN[!c][s] & mp)) { m += 8; e += 5; }
    }
    if (hitters > 1) m += danger * (hitters > 3 ? 4 : hitters) / 4;
    int kr = c ? 7 - (k >> 3) : k >> 3;
    if (kr < 2) m += 11 * COUNT(mp & (c ? (KING[k] | KING[k] >> 8) : (KING[k] | KING[k] << 8)));
    for (int f = (k & 7) ? (k & 7) - 1 : 0; f <= (k & 7) + 1 && f < 8; f++) if (!(mp & (FILEA << f))) m -= op & (FILEA << f) ? 12 : 22;
    mg += sg * m; eg += sg * e;
  }
  int ph = p->phase > 24 ? 24 : p->phase, v = (mg * ph + eg * (24 - ph)) / 24;
  if (!p->pc[P] && p->phase < 6 && v < 420 && v > -420) v /= 4;      // too little left to win
  return (p->stm ? -v : v) + 10;
}

// ------------------------------------------------------------ search
typedef struct { u32 check; Move move; i16 score; u8 depth, flag, gen, pad; } Entry;
enum { TTBITS = 18 };
static Entry TT[1 << TTBITS]; static u8 gen_no;
static u64 seen[1200]; static int nseen;                             // keys of the game so far, then of the line being searched
static u32 nodes, limit; static int stopped;
static i16 HIST[2][64][64]; static Move KILL[MAXPLY + 2][2], COUNTER[16][64];
static const i16 SEEV[8] = {100, 320, 330, 500, 950, 20000, 0, 0};

static int see(const Pos *p, Move m) {                               // what a series of captures on one square wins
  int s = TO(m), gain[32], d = 0, c = p->stm, t = p->at[FROM(m)] & 7; u64 occ = p->col[0] | p->col[1], from = BIT(FROM(m));
  gain[0] = p->at[s] == 15 ? (t == P && s == p->ep ? 100 : 0) : SEEV[p->at[s] & 7];
  u64 diag = p->pc[B] | p->pc[Q], orth = p->pc[R] | p->pc[Q], att = attackers(p, s, occ);
  while (from && d < 31) {
    d++; gain[d] = SEEV[t] - gain[d - 1];
    occ ^= from; att = (att | (bishop(s, occ) & diag) | (rook(s, occ) & orth)) & occ; c = !c; from = 0;
    for (t = P; t <= K; t++) { u64 b = att & p->pc[t] & p->col[c]; if (b) { from = b & -b; break; } }
  }
  while (--d) { int a = -gain[d - 1], b = gain[d]; gain[d - 1] = -(a > b ? a : b); }
  return gain[0];
}
static int repeated(const Pos *p) {
  for (int i = nseen - 3, n = p->half; i >= 0 && n >= 4; i -= 2, n -= 2) if (seen[i] == p->key) return 1;
  return 0;
}
static int scant(const Pos *p) {                                     // neither side can ever win
  return !(p->pc[P] | p->pc[R] | p->pc[Q]) && COUNT(p->pc[N] | p->pc[B]) < 2;
}
static Move pick(Move *l, int *v, int i, int n) {
  int b = i; for (int j = i + 1; j < n; j++) if (v[j] > v[b]) b = j;
  Move m = l[b]; int s = v[b]; l[b] = l[i]; v[b] = v[i]; l[i] = m; v[i] = s; return m;
}
static int quiet(const Pos *p, int alpha, int beta, int ply) {
  if (++nodes >= limit) { stopped = 1; return 0; }
  int check = in_check(p, p->stm), best = check ? -MATE + ply : evaluate(p);
  if (ply >= MAXPLY - 1) return evaluate(p);
  if (!check) { if (best >= beta) return best; if (best > alpha) alpha = best; }
  Move l[256]; int v[256], n = gen(p, l, !check), base = best;
  for (int i = 0; i < n; i++) { int t = p->at[TO(l[i])]; v[i] = (t == 15 ? 0 : SEEV[t & 7] * 16 + 1000) - (p->at[FROM(l[i])] & 7) + (PROMO(l[i]) == Q ? 9000 : 0); }
  for (int i = 0; i < n; i++) {
    Move m = pick(l, v, i, n); Pos q;
    if (!check) {
      int t = p->at[TO(m)];
      if (!PROMO(m) && base + (t == 15 ? 100 : SEEV[t & 7]) + 180 < alpha) continue;
      if (see(p, m) < 0) continue;
    }
    if (!legal(p, m, &q)) continue;
    int s = -quiet(&q, -beta, -alpha, ply + 1);
    if (stopped) return 0;
    if (s > best) { best = s; if (s > alpha) { alpha = s; if (s >= beta) break; } }
  }
  return best;
}
static int search(const Pos *p, int depth, int alpha, int beta, int ply, int null, Move prev) {
  int check = in_check(p, p->stm), pv = beta - alpha > 1;
  if (check) depth++;
  if (depth <= 0) return quiet(p, alpha, beta, ply);
  if (++nodes >= limit) { stopped = 1; return 0; }
  if (p->half >= 100 || scant(p) || repeated(p)) return 0;
  if (ply >= MAXPLY - 1) return evaluate(p);
  if (alpha < -MATE + ply) alpha = -MATE + ply;
  if (beta > MATE - ply - 1) beta = MATE - ply - 1;
  if (alpha >= beta) return alpha;
  Entry *e = &TT[p->key & ((1 << TTBITS) - 1)]; Move hash = 0;
  if (e->gen == gen_no && e->check == (u32)(p->key >> 32)) {
    hash = e->move; int s = e->score; if (s > MATE - 200) s -= ply; else if (s < -MATE + 200) s += ply;
    if (!pv && e->depth >= depth && (e->flag == 0 || (e->flag == 1 && s >= beta) || (e->flag == 2 && s <= alpha))) return s;
  }
  int ev = check ? -INF : evaluate(p); u64 me = p->col[p->stm];
  if (!pv && !check && beta > -MATE + 200 && beta < MATE - 200) {
    if (depth < 7 && ev - 80 * depth >= beta) return ev;
    if (depth < 3 && ev + 250 * depth < alpha) { int s = quiet(p, alpha, beta, ply); if (stopped || s <= alpha) return s; }
    if (null && depth > 2 && ev >= beta && (me & ~p->pc[P] & ~p->pc[K])) {
      Pos q = *p; q.key ^= ZS ^ ZE[q.ep] ^ ZE[64]; q.ep = 64; q.stm = !q.stm; q.half = 0;
      seen[nseen++] = q.key;
      int s = -search(&q, depth - 3 - depth / 4 - ((ev - beta) / 200 > 2 ? 2 : (ev - beta) / 200), -beta, -beta + 1, ply + 1, 0, 0);
      nseen--;
      if (stopped) return 0;
      if (s >= beta) return s > MATE - 200 ? beta : s;
    }
  }
  if (!hash && depth > 4) depth--;
  Move l[256], tried[256], best = 0, *cm = prev ? &COUNTER[p->at[TO(prev)] & 15][TO(prev)] : 0; int v[256], n = gen(p, l, 0), top = -INF, a0 = alpha, done = 0, nq = 0;
  for (int i = 0; i < n; i++) {
    Move m = l[i]; int t = p->at[TO(m)], f = p->at[FROM(m)] & 7;
    if (m == hash) v[i] = 1 << 30;
    else if (t != 15 || PROMO(m) == Q) v[i] = (t != 15 ? SEEV[t & 7] * 16 - f : 0) + (PROMO(m) ? 9000 : 0) + (t != 15 && SEEV[t & 7] < SEEV[f] && see(p, m) < 0 ? -200000 : 200000);
    else v[i] = m == KILL[ply][0] ? 100001 : m == KILL[ply][1] ? 100000 : cm && m == *cm ? 99999 : HIST[p->stm][FROM(m)][TO(m)];
  }
  for (int i = 0; i < n; i++) {
    Move m = pick(l, v, i, n); Pos q; int loud = p->at[TO(m)] != 15 || PROMO(m), s;
    if (!pv && !check && !loud && done && top > -MATE + 200 && depth < 5) {
      if (done > 4 + 3 * depth * depth) continue;
      if (ev + 120 + 90 * depth < alpha) continue;
    }
    if (!pv && !check && done && depth < 5 && v[i] < -100000 && top > -MATE + 200 && see(p, m) < -90 * depth) continue;
    if (!legal(p, m, &q)) continue;
    seen[nseen++] = q.key; done++;
    if (done == 1) s = -search(&q, depth - 1, -beta, -alpha, ply + 1, 1, m);
    else {
      int r = 0;
      if (depth > 2 && done > 2 + pv && !loud) { r = LMR[depth < 63 ? depth : 63][done < 63 ? done : 63] - pv - (v[i] > 99000); r -= HIST[p->stm][FROM(m)][TO(m)] / 8000; if (r < 0) r = 0; if (r > depth - 2) r = depth - 2; }
      s = -search(&q, depth - 1 - r, -alpha - 1, -alpha, ply + 1, 1, m);
      if (s > alpha && r) s = -search(&q, depth - 1, -alpha - 1, -alpha, ply + 1, 1, m);
      if (s > alpha && s < beta) s = -search(&q, depth - 1, -beta, -alpha, ply + 1, 1, m);
    }
    nseen--;
    if (stopped) return 0;
    if (s > top) { top = s; best = m; if (s > alpha) { alpha = s; if (s >= beta) {
      if (!loud) {
        if (KILL[ply][0] != m) { KILL[ply][1] = KILL[ply][0]; KILL[ply][0] = m; }
        if (cm) *cm = m;
        int b = depth * depth * 8; if (b > 1600) b = 1600;
        i16 *h = &HIST[p->stm][FROM(m)][TO(m)]; *h += b - *h * b / 16384;
        for (int j = 0; j < nq; j++) { h = &HIST[p->stm][FROM(tried[j])][TO(tried[j])]; *h -= b + *h * b / 16384; }
      }
      break; } } }
    if (!loud) tried[nq++] = m;
  }
  if (!done) return check ? -MATE + ply : 0;
  int s = top > MATE - 200 ? top + ply : top < -MATE + 200 ? top - ply : top;
  *e = (Entry){(u32)(p->key >> 32), best ? best : hash, s, depth, top >= beta ? 1 : top > a0 ? 0 : 2, gen_no, 0};
  return top;
}

// ------------------------------------------------------------ levels
// The first few levels misjudge every move by a random amount (in hundredths of a pawn) and see little.
typedef struct { u8 depth; i16 noise; u32 nodes; } Level;
static const Level LEVELS[11] = {{0}, {1, 260, 1 << 30}, {1, 130, 1 << 30}, {2, 90, 1 << 30}, {2, 40, 1 << 30}, {3, 25, 1 << 30}, {63, 0, 3000}, {63, 0, 12000}, {63, 0, 50000}, {63, 0, 200000}, {63, 0, 800000}};
static int last_score, last_depth;
// Before the call, seen[] holds every position of the game, this one last. salt makes the noise differ from game to game.
static Move think(const Pos *p, int level, u64 salt) {
  Move l[256]; int n = legal_moves(p, l), v[256]; const Level *L = &LEVELS[level];
  if (!n) return 0;
  if (!++gen_no) { __builtin_memset(TT, 0, sizeof TT); gen_no = 1; }
  __builtin_memset(HIST, 0, sizeof HIST); __builtin_memset(KILL, 0, sizeof KILL); __builtin_memset(COUNTER, 0, sizeof COUNTER);
  nodes = 0; limit = L->nodes; stopped = 0; last_depth = 0;
  Move best = l[0]; last_score = 0;
  for (int i = 0; i < n; i++) v[i] = p->at[TO(l[i])] == 15 ? 0 : SEEV[p->at[TO(l[i])] & 7] * 16 - (p->at[FROM(l[i])] & 7);
  for (int i = 0; i < n; i++) pick(l, v, i, n);
  if (L->noise || (p->stm && p->half + nseen < 12)) {                // the weak levels, and a little variety in everyone's first moves
    int noise = L->noise ? L->noise : 14, d = L->noise ? L->depth : 3, top = -INF;
    limit = 1 << 30;
    for (int i = 0; i < n; i++) {
      Pos q; q = *p; make(&q, l[i]); seen[nseen++] = q.key;
      int s = -search(&q, d - 1, -INF, INF, 1, 1, l[i]); nseen--;
      u64 r = mix(salt ^ p->key ^ mix(l[i] + 1)); int g = 0;
      for (int k = 0; k < 4; k++, r >>= 16) g += (int)(r & 0xffff) - 32768;
      s += (int)((long long)g * noise / 37837);                      // the sum of four has a spread of 37837
      if (s > top) { top = s; best = l[i]; }
    }
    last_score = top; last_depth = d;
    return best;
  }
  if (n == 1) return best;
  for (int d = 1; d <= L->depth && d < MAXPLY - 1; d++) {
    int lo = -INF, hi = INF, w = 25, s;
    if (d > 4) { lo = last_score - w; hi = last_score + w; }
    for (;;) {
      int alpha = lo; s = -INF; Move b = 0;
      for (int i = 0; i < n; i++) {
        Pos q = *p; make(&q, l[i]); seen[nseen++] = q.key; int x;
        if (!i) x = -search(&q, d - 1, -hi, -alpha, 1, 1, l[i]);
        else {
          int r = d > 3 && i > 5 && p->at[TO(l[i])] == 15 ? 1 : 0;
          x = -search(&q, d - 1 - r, -alpha - 1, -alpha, 1, 1, l[i]);
          if (!stopped && x > alpha) x = -search(&q, d - 1, -hi, -alpha, 1, 1, l[i]);
        }
        nseen--;
        if (stopped) break;
        if (x > s) { s = x; if (x > alpha) { alpha = x; b = l[i]; for (int j = i; j; j--) l[j] = l[j - 1]; l[0] = b; } if (x >= hi) break; }
      }
      if (stopped) { if (b) best = b; break; }
      if (s <= lo && lo > -INF) { w *= 4; lo = w > 600 ? -INF : s - w; }
      else if (s >= hi && hi < INF) { best = l[0]; w *= 4; hi = w > 600 ? INF : s + w; }
      else break;
    }
    if (stopped) break;
    best = l[0]; last_score = s; last_depth = d;
    if (s > MATE - 200 && MATE - s <= d) break;
  }
  return best;
}
