"""Whole random games through HarfBuzz, compared with an independent python-chess version.
usage: python3 check.py Chess.ttf 33 0 20      (font, max moves, first and last seed; add "quick" to skip the other ways of typing each game)"""
from hbtest import *
import multiprocessing as mp, subprocess
QUICK=len(sys.argv)>5; P,N0,a0,b0=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4])
idx=lambda s:(7-s//8)*8+s%8
def ref(b): return max((m for m in b.legal_moves if m.promotion in(None,5)),key=lambda m:(score(b,m),idx(m.from_square),idx(m.to_square)))
def game(seed):
    R=random.Random(seed); b=chess.Board(); t="chess"; mv=""; st=collections.Counter(); msg=None
    for n in range(N0):
        ms=[m for m in b.legal_moves if m.promotion in(None,5)]
        sp=[m for m in ms if b.is_castling(m) or b.is_en_passant(m) or m.promotion]
        cp=[m for m in ms if b.is_capture(m)]; pw=[m for m in ms if b.piece_type_at(m.from_square)==1]
        m=R.choice(sp if sp and R.random()<.8 else cp if cp and R.random()<.5*(seed%3) else pw if pw and seed%4==0 and R.random()<.6 else ms)
        if b.is_castling(m): st["white castles"]+=1
        if b.is_en_passant(m): st["white e.p."]+=1
        if m.promotion: st["white promotes"]+=1
        t+=" "+m.uci()[:4]; mv+=m.uci()[:4]; b.push(m)
        if b.is_checkmate(): msg="checkmate - you win"
        elif not any(b.legal_moves): msg="stalemate - draw"
        if msg: break
        w=ref(b)
        if b.is_castling(w): st["font castles"]+=1
        if b.is_en_passant(w): st["font e.p."]+=1
        if w.promotion: st["font promotes"]+=1
        mv+=w.uci()[:4]; b.push(w); st["replies"]+=1
        if b.is_checkmate(): msg="checkmate - the font wins"
        elif not any(b.legal_moves): msg="stalemate - draw"
        if msg: break
    if not msg: msg="check" if b.is_check() else "your move"
    st["end: "+msg]+=1;
    f=Font(P); moves=t.split()[1:]
    try: bd,hl,got,gm,junk=f.run(t)
    except MemoryError: return seed,"BUDGET",st,t
    ok=bd==pmap(b) and got==msg and gm==mv and not junk
    # the same game typed without "chess", with and without spaces, has to look the same
    for u in () if QUICK else ("".join(moves)," ".join(moves)+" ","  "+"   ".join(moves).upper(),t):
        if f.run(u,{"ss01":True})!=(bd,hl,got,gm,junk): return seed,"ss01 differs: "+u,st,t
    if ok and n==N0-1 and got in("your move","check"):                    # a full game: one more move has nowhere to go
        o=f.run(t+" a1a2"); st["one move too many"]+=1
        if o[0]!=bd or o[2]!=("no moves left" if got=="your move" else got): return seed,"over the limit: "+str(o[2]),st,t
    return seed,"ok" if ok else "BAD %s|%s|%s|%s"%(got,msg,gm,mv),st,t
tot=collections.Counter(); res=collections.Counter(); mx=0; tm=[]
f=Font(P); on={"ss01":True}; start=f.run("chess")
assert start[2]=="type a move" and start[0]==pmap(chess.Board()), start
for u in (" ","   ","chess","chess "): assert f.run(u,on)==start,u           # the empty box, and spaces in it
for u in ("e","e2","x"," e","che"): assert f.run(u,on)[:4]==start[:4],u       # half a move keeps the board
over=f.run("b1c3c3b1"*(N0//2+1),on); assert over[2] in ("no moves left","illegal move","checkmate - the font wins"),over[2]
with mp.get_context("fork").Pool(min(8,mp.cpu_count())) as p:
    for s,r,st,t in p.imap_unordered(game,range(a0,b0)):
        tot+=st; res[r[:6]]+=1;
        if r!="ok": print(s,r[:300],t,flush=True)
print(dict(res),dict(tot))
sys.exit(set(res)!={"ok"})
