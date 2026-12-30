// The engine as an ordinary program, for testing: "perft <depth> <moves...>" or UCI (option Strength).
#include "engine.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static long perft(const Pos *p, int d) { if (!d) return 1; Move l[256]; Pos q; int n = gen(p, l, 0); long t = 0; for (int i = 0; i < n; i++) if (legal(p, l[i], &q)) t += perft(&q, d - 1); return t; }
static void fen(Pos *p, char *s) {
  setup(); memset(p, 0, sizeof *p); memset(p->at, 15, 64); int sq = 56;
  for (; *s != ' '; s++) if (*s == '/') sq -= 16; else if (*s < '9') sq += *s - '0'; else { int c = *s >= 'a'; flip(p, c, strchr("PNBRQK", *s & ~32) - "PNBRQK", sq++, 1); }
  p->stm = s[1] == 'b'; s += 3; if (p->stm) p->key ^= ZS;
  for (; *s != ' '; s++) if (*s != '-') p->castle |= 1 << (strchr("KQkq", *s) - "KQkq");
  s++; p->ep = 64; if (*s != '-') { int e = (s[1] - '1') * 8 + s[0] - 'a'; if (PAWN[!p->stm][e] & p->pc[P] & p->col[p->stm]) p->ep = e; s++; }
  s++; p->half = atoi(s); p->key ^= ZC[p->castle] ^ ZE[p->ep];
}
static void name(Move m, char *o) { sprintf(o, "%c%d%c%d%s", 'a' + (FROM(m) & 7), (FROM(m) >> 3) + 1, 'a' + (TO(m) & 7), (TO(m) >> 3) + 1, PROMO(m) ? (char *[]){"", "n", "b", "r", "q"}[PROMO(m)] : ""); }
int main(int argc, char **argv) {
  Pos p; int level = 10; char b[20000], w[8]; start(&p); static Pos kp;
  if (argc > 3 && !strcmp(argv[1], "perft")) { fen(&p, argv[3]); printf("%ld\n", perft(&p, atoi(argv[2]))); return 0; }
  setvbuf(stdout, 0, _IOLBF, 0); (void)kp;
  while (fgets(b, sizeof b, stdin)) {
    if (!strncmp(b, "ucinewgame", 10)) continue;
    if (!strncmp(b, "uci", 3)) printf("id name ChessFont\nid author Isaac\noption name Strength type spin default 10 min 1 max 10\nuciok\n");
    else if (!strncmp(b, "isready", 7)) printf("readyok\n");
    else if (!strncmp(b, "setoption name Strength value", 29)) level = atoi(b + 30);
    else if (!strncmp(b, "position", 8)) {
      char *f = strstr(b, "fen "), *m = strstr(b, "moves "); if (f) fen(&p, f + 4); else start(&p);
      nseen = 0; seen[nseen++] = p.key;
      if (m) for (char *t = strtok(m + 6, " \n"); t; t = strtok(0, " \n")) { Move l[256]; int n = legal_moves(&p, l); for (int i = 0; i < n; i++) { name(l[i], w); if (!strcmp(w, t)) { make(&p, l[i]); seen[nseen++] = p.key; break; } } }
    } else if (!strncmp(b, "go", 2)) { u64 salt = 0; for (int i = 0; i < nseen; i++) salt = mix(salt ^ seen[i]); Move m = think(&p, level, salt); name(m, w); printf("info depth %d score cp %d nodes %u\nbestmove %s\n", last_depth, last_score, nodes, w); }
    else if (!strncmp(b, "quit", 4)) break;
  }
}
