"""Whole games against the font's own chess program, run by the page's HarfBuzz and compared with python-chess after every move.
usage: python3 wasm/check.py 60      (games)"""
import chess, collections, json, multiprocessing as mp, os, random, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))

def drawn(b): return "".join(str(b.piece_at(s) or ".") for s in range(64))
def ending(b):
    if b.is_checkmate(): return "checkmate - you win" if b.turn == chess.BLACK else "checkmate - the font wins"
    if b.is_stalemate(): return "stalemate - draw"
    if len(b.piece_map()) == 2 or (len(b.piece_map()) == 3 and any(p.piece_type in (2, 3) for p in b.piece_map().values())): return "draw - too few pieces"
    if b.halfmove_clock >= 100: return "draw - 50 quiet moves"
    if b.is_repetition(3): return "draw - same board 3 times"

def game(seed):
    R = random.Random(seed); level = 1 + seed % 7; count = collections.Counter()
    p = subprocess.Popen(["node", here + "/play.js"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    def ask(t): p.stdin.write(json.dumps([level, t]) + "\n"); p.stdin.flush(); return json.loads(p.stdout.readline())
    b = chess.Board(); text = ""; r = ask(text)
    try:
        assert r["words"] == "type a move" and r["board"] == drawn(b), r
        for n in range(150):
            legal = [m for m in b.legal_moves if m.promotion in (None, 5)]
            names = {m.uci()[:4] for m in legal}
            wrong = chess.square_name(R.randrange(64)) + chess.square_name(R.randrange(64))      # most of these aren't allowed
            if wrong not in names:
                r = ask(text + wrong); count["refused"] += 1; assert r["words"] == "illegal move" and r["board"] == drawn(b), (text + wrong, r)
            special = [m for m in legal if m.promotion or b.is_en_passant(m) or b.is_castling(m)]; takes = [m for m in legal if b.is_capture(m)]
            m = R.choice(special if special and R.random() < .8 else takes if takes and R.random() < .3 * (seed % 4) else legal)
            count["castles"] += b.is_castling(m); count["en passant"] += b.is_en_passant(m); count["promotes"] += bool(m.promotion)
            text += m.uci()[:4] + R.choice(["", " "]); b.push(m); r = ask(text); end = ending(b)
            if not end:
                was = b.copy(); fits = []
                for x in b.legal_moves:
                    if x.uci()[:4] == r["last"]:
                        b.push(x)
                        if drawn(b) == r["board"]: fits.append(x)
                        b.pop()
                assert len(fits) == 1, ("the font made a move that isn't allowed", text, r)
                x = fits[0]; count["font castles"] += was.is_castling(x); count["font en passant"] += was.is_en_passant(x); count["font promotes"] += bool(x.promotion); b.push(x); end = ending(b)
            assert r["board"] == drawn(b), ("wrong board", text, r)
            assert r["words"] == (end or ("check" if b.is_check() else "your move")), ("wrong message", text, r, end)
            if end: break
        count["end: " + (end or "none")] += 1; count["moves"] += n + 1
        ask(None); again = ask(text); assert again == r, ("a fresh start plays the game differently", text, again, r)
        return None, count
    except AssertionError as e: return "game %d, strength %d: %s" % (seed, level, e), count
    finally: p.stdin.close(); p.wait()

if __name__ == "__main__":
    total = collections.Counter(); bad = 0
    with mp.get_context("fork").Pool(min(6, mp.cpu_count())) as pool:
        for e, c in pool.imap_unordered(game, range(int(sys.argv[1]))):
            total += c; bad += bool(e)
            if e: print(e)
    print("games", sys.argv[1], "wrong", bad, dict(total)); sys.exit(bool(bad))
