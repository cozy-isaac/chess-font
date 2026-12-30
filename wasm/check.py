"""Whole games against the font's own chess program, run by the page's HarfBuzz and compared with python-chess after every move.
usage: python3 wasm/check.py 60      (games)"""
import chess, collections, json, multiprocessing as mp, os, random, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))

def drawn(b): return "".join(str(b.piece_at(s) or ".") for s in range(64))
def ways(b, m, R):
    """one of the ways to type a move, picked at random"""
    san = b.san(m).rstrip("+#"); two = m.uci()[:4]; q = chess.piece_symbol(m.promotion) if m.promotion else ""; t = b.piece_type_at(m.from_square)
    if b.is_castling(m): o = [san, san.replace("-", ""), san.replace("O", "0"), san.lower(), two]
    else:
        o = [san, b.san(m), san.replace("x", ""), two + q, two[:2] + " " + two[2:] + q.upper(), two[:2] + "-" + two[2:] + ("=" + q if q else "")]
        if t == 1: o.append(san.replace("=", "").lower())
        else:
            o += [san[0] + two, san[0] + two[:2] + ("x" if b.is_capture(m) else "-") + two[2:]]
            if t != 3 or not any(b.piece_type_at(x.from_square) == 1 and chess.square_file(x.from_square) == 1 and x.to_square == m.to_square for x in b.legal_moves):
                if t != 3 or san[1] not in "12345678": o.append(san[0].lower() + san[1:])
    return R.choice(o)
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
            legal = list(b.legal_moves); names = {m.uci()[:4] for m in legal}
            wrong = chess.square_name(R.choice(list(chess.SquareSet(b.occupied_co[chess.WHITE])))) + chess.square_name(R.randrange(64))      # most of these aren't allowed
            if wrong not in names:
                r = ask(text + wrong); count["refused"] += 1; assert r["words"] == "illegal move" and r["board"] == drawn(b), (text + wrong, r)
            for t in (2, 3, 4, 5, 6):                                      # the same, by name; and names that fit two pieces
                s = R.randrange(64); fit = [x for x in legal if b.piece_type_at(x.from_square) == t and x.to_square == s]; w = "PNBRQK"[t - 1] + chess.square_name(s)
                if b.piece_at(s) == chess.Piece(t, True) or len(fit) == 1: continue
                r = ask(text + " " + w); count["unclear" if fit else "refused"] += 1
                want = sorted(b.san(x).rstrip("+#") for x in fit); got = sorted(x.rstrip("+#?") for x in r["words"].replace(" or ", " ").replace(",", " ").split()) if fit else r["words"]
                assert r["board"] == drawn(b) and (got == want or (len(fit) == 3 and got == ["one", "which"]) if 0 < len(fit) < 4 else got == (["which", "one"] if fit else "illegal move")), (text + w, r, want)
            special = [m for m in legal if m.promotion or b.is_en_passant(m) or b.is_castling(m)]; takes = [m for m in legal if b.is_capture(m)]
            m = R.choice(special if special and R.random() < .8 else takes if takes and R.random() < .3 * (seed % 4) else legal)
            count["castles"] += b.is_castling(m); count["en passant"] += b.is_en_passant(m); count["promotes"] += bool(m.promotion)
            typed = ways(b, m, R); before = drawn(b)
            for k in range(1, len(typed.rstrip("+#"))):                    # every step of typing it leaves the board alone (+ and # are extra)
                r = ask(text + typed[:k])
                assert r["board"] == before or typed[:k].upper().replace("0", "O") in ("O-O", "OO"), (text + "|" + typed[:k], r)
                if m.promotion and typed[:k].endswith("8"): assert r["words"] == "type q, r, b or n", (text + "|" + typed[:k], r)
            count["typed in notation"] += typed[:2] != m.uci()[:2]; count["underpromotes"] += m.promotion not in (None, 5)
            text += typed + R.choice(["", " "]); b.push(m); r = ask(text); end = ending(b)
            if not end:
                x = next((x for x in b.legal_moves if b.san(x) == r["last"]), None)
                assert x, ("the font made a move that isn't allowed, or named it wrongly", text, r)
                count["font castles"] += b.is_castling(x); count["font en passant"] += b.is_en_passant(x); count["font promotes"] += bool(x.promotion); b.push(x); end = ending(b)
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
