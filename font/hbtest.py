import uharfbuzz as hb, sys, time, random, chess, collections
sys.argv=[sys.argv[0]]+sys.argv[1:]
from engine import *
import pickle
class Font:
    def __init__(s,path):
        s.rev=pickle.load(open("glyphs.pkl","rb"))["rev"]
        s.f=hb.Font(hb.Face(hb.Blob.from_file_path(path)))
    def shape(s,t,feats=None):
        b=hb.Buffer(); b.add_str(t); b.guess_segment_properties(); hb.shape(s.f,b,feats)
        return [s.rev.get(i.codepoint,("?",i.codepoint)) for i in b.glyph_infos]
    def run(s,t,feats=None):
        gs=s.shape(t,feats); board={}; hl={}; msg=None; mv=""; junk=[]
        for g in gs:
            if g[0]=="Z":
                _,i,v,h=g; sq=chess.square(i%10,7-i//10)
                if v: board[sq]=v[1] if v[0]=="w" else v[1].lower()
                if h: hl[chess.square_name(sq)]=h
            elif g[0]=="STAT": msg=g[1]
            elif g[0]=="CH": mv+=g[3]
            elif g[0] not in("Zblank","BOARD"): junk.append(g)
        return board,hl,msg,mv,junk
def pmap(b): return {s:p.symbol() for s,p in b.piece_map().items()}
def show(b):
    return "\n".join("".join(b.get(chess.square(f,r),".") for f in range(8)) for r in range(7,-1,-1))
# independent reference of the evaluation, straight from python-chess
V={1:1,2:3,3:3,4:5,5:9,6:0}
def score(b,m):
    cap=1 if b.is_en_passant(m) else V[b.piece_type_at(m.to_square)] if b.piece_at(m.to_square) else 0
    promo=8 if m.promotion else 0
    k=" PNBRQK"[b.piece_type_at(m.from_square)]
    q=lambda s:(7-s//8)*8+s%8
    pf=pst(k,q(m.from_square)); b.push(m)
    pt=pst("Q" if promo else k,q(m.to_square))
    pos=pos_score(pf,pt)
    worst=0
    for s,p in b.piece_map().items():
        if p.color==chess.BLACK and p.piece_type!=6:
            at=[99 if b.piece_type_at(a)==6 else V[b.piece_type_at(a)] for a in b.attackers(chess.WHITE,s)]
            if at:
                a=min(at); v=V[p.piece_type]
                l=v if not b.attackers(chess.BLACK,s) else (0 if a==99 else max(0,v-a))
                worst=max(worst,l)
    b.pop()
    return (max(-9,min(10,min(cap+promo,10)-worst)),pos)
