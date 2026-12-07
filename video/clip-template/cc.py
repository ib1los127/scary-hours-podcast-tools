#!/usr/bin/env python3
"""Generic clip-cue renderer: 1080x1920 (vertical 9:16). Host band top, lower-zone plates/cards, top-layer captions, outro end card."""
import json, math, sys, subprocess, os, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
from pieces_def import CLIPS, words_for
_HERE=Path(__file__).resolve().parent
_VIDEO=_HERE.parent
WD=os.environ.get('CLIP_WORK', str(_HERE/'work'))
W,H=1080,1920; FPS=30; BANDH=766
FD=os.environ.get('CLIP_FONTS', str(_VIDEO/'fonts'))
LUCKY=os.path.join(FD,'LuckiestGuy-Regular.ttf'); ANTON=os.path.join(FD,'Anton-Regular.ttf')
BSB=os.path.join(FD,'BarlowCondensed-Bold.ttf'); BB=os.path.join(FD,'BarlowCondensed-Black.ttf')
GOLD=(255,200,48); BG=(13,10,10); PANEL=(26,19,20); WHITE=(245,245,245); RED=(236,84,84); DIM=(110,100,100)
SS=2
FIT=[]   # card text fit log: dict(txt,nominal,final,maxw,width,empty)
def font(p,s): return ImageFont.truetype(p,s)
def tw(txt,f,sp=0): return sum(f.getlength(c) for c in txt)+sp*(len(txt)-1)
def draw_track(d,xy,txt,f,fill,sp=0,stroke=0,sfill=None,anchor='ls'):
    x,y=xy
    for c in txt:
        d.text((x,y),c,font=f,fill=fill,stroke_width=stroke,stroke_fill=sfill,anchor=anchor); x+=f.getlength(c)+sp
def ease(u): u=max(0,min(1,u)); return 1-(1-u)**3
def canvas(w,h): return Image.new('RGBA',(w*SS,h*SS),(0,0,0,0))
def fin(im): return im.resize((im.width//SS,im.height//SS),Image.LANCZOS)
def panel(w,h,edge=GOLD,fill=PANEL,rw=5):
    im=canvas(w,h); d=ImageDraw.Draw(im); d.rounded_rectangle((0,0,w*SS-1,h*SS-1),radius=26*SS,fill=fill+(255,),outline=edge+(255,),width=rw*SS); return im,d
def paste(can,im,x,y,alpha=1.0):
    if alpha<1: im=im.copy(); im.putalpha(im.getchannel('A').point(lambda v:int(v*alpha)))
    can.paste(im,(int(x),int(y)),im)
LOGO=Image.open(os.environ.get('LOGO_PATH', str(_VIDEO/'brand'/'scary-hours-logo.png'))).convert('RGBA').crop((282,268,282+715,268+178))
LOGO_S=LOGO.resize((230,int(178*230/715)),Image.LANCZOS)
# ---------- plates / chips / rows ----------
def fit_font(fp,lines,maxw,size,sp=2,minsize=36):
    while True:
        f=font(fp,size); 
        if max(tw(l,f,sp) for l in lines)<=maxw or size<=minsize: return f,size
        size-=1
def hook_plate(lines,gold=()):
    """lines: list of str; words in gold set are drawn gold. Anton, white, gold rule."""
    maxw=W-120-70; f,size=fit_font(ANTON,lines,maxw,74)
    lh=int(size*1.28); ph=lh*len(lines)+44
    im=canvas(W-120,ph); d=ImageDraw.Draw(im); ff=font(ANTON,size*SS)
    d.rounded_rectangle((0,0,(W-120)*SS-1,ph*SS-1),radius=14*SS,fill=(12,12,14,255),outline=GOLD+(255,),width=6*SS)
    for k,l in enumerate(lines):
        w=tw(l,ff,2*SS); x=((W-120)*SS-w)/2
        for wd in l.split(' '):
            col=GOLD if wd.strip('.,?!:"“”') in {g.strip('.,?!:"“”') for g in gold} else WHITE
            draw_track(d,(x,(22+size+k*lh)*SS),wd,ff,col,2*SS,stroke=2*SS,sfill=(0,0,0,255)); x+=tw(wd+' ',ff,2*SS)+2*SS
    return fin(im)
def speaker_plate(txt,h=150,size=84):
    im=canvas(W-120,h); d=ImageDraw.Draw(im)
    d.rounded_rectangle((0,0,(W-120)*SS-1,h*SS-1),radius=14*SS,fill=(12,12,14,255),outline=GOLD+(255,),width=5*SS)
    f=font(BB,size*SS); w=tw(txt,f,5*SS); draw_track(d,(((W-120)*SS-w)/2,(h*0.72)*SS),txt,f,WHITE,5*SS,stroke=2*SS,sfill=(0,0,0,255))
    return fin(im)
def chip(txt,size=46):
    f=font(BB,size*SS); w=tw(txt,f,4*SS)/SS; pw=int(w+60)
    im=canvas(pw,66); d=ImageDraw.Draw(im); d.rounded_rectangle((0,0,pw*SS-1,66*SS-1),radius=12*SS,fill=(28,28,32,255),outline=GOLD+(255,),width=4*SS)
    draw_track(d,(30*SS,50*SS),txt,f,WHITE,4*SS); return fin(im)
def icon(d,kind,cx,cy,r,on=True):
    s=SS
    if kind=='check':
        col=GOLD if on else (80,70,70)
        d.rounded_rectangle(((cx-r)*s,(cy-r)*s,(cx+r)*s,(cy+r)*s),radius=int(r*0.22*s),outline=col+(255,),width=5*s)
        if on: d.line([((cx-r*0.5)*s,(cy+r*0.02)*s),((cx-r*0.12)*s,(cy+r*0.46)*s),((cx+r*0.58)*s,(cy-r*0.46)*s)],fill=GOLD+(255,),width=int(r*0.26*s),joint='curve')
    elif kind=='cross':
        col=RED if on else (80,70,70)
        d.rounded_rectangle(((cx-r)*s,(cy-r)*s,(cx+r)*s,(cy+r)*s),radius=int(r*0.22*s),outline=col+(255,),width=5*s)
        if on:
            d.line([((cx-r*0.5)*s,(cy-r*0.5)*s),((cx+r*0.5)*s,(cy+r*0.5)*s)],fill=RED+(255,),width=int(r*0.26*s))
            d.line([((cx-r*0.5)*s,(cy+r*0.5)*s),((cx+r*0.5)*s,(cy-r*0.5)*s)],fill=RED+(255,),width=int(r*0.26*s))
    elif kind=='arrow':
        col=GOLD if on else (80,70,70)
        d.line([((cx-r*0.7)*s,cy*s),((cx+r*0.5)*s,cy*s)],fill=col+(255,),width=int(r*0.3*s))
        d.polygon([((cx+r*0.2)*s,(cy-r*0.55)*s),((cx+r*0.85)*s,cy*s),((cx+r*0.2)*s,(cy+r*0.55)*s)],fill=col+(255,))
def row_img(txt,on,kind='check',w=860,h=118,fp=BB,size=66,tcol=None,wrap=False):
    im=canvas(w,h); d=ImageDraw.Draw(im); edge=(GOLD if kind!='cross' else RED) if on else (80,70,70)
    d.rounded_rectangle((0,0,w*SS-1,h*SS-1),radius=18*SS,fill=(34,26,26,255) if on else (22,17,18,255),outline=edge+(255,),width=5*SS)
    x0=26
    if kind!='none': icon(d,kind,26+38,h/2,38,on); x0=122
    maxw=w-x0-24; f=font(fp,size*SS); nominal=size
    while tw(txt,f,3*SS)/SS>maxw and size>28: size-=2; f=font(fp,size*SS)
    FIT.append(dict(kind='row',txt=txt,nominal=nominal,final=size,maxw=maxw,width=tw(txt,f,3*SS)/SS,empty=(not txt.strip())))
    col=tcol or (WHITE if on else DIM)
    if wrap and ' ' in txt:
        ws=txt.split(' '); best=min(range(1,len(ws)),key=lambda i:abs(len(' '.join(ws[:i]))-len(' '.join(ws[i:])))); L=[' '.join(ws[:best]),' '.join(ws[best:])]
        size=nominal; f=font(fp,size*SS)
        while max(tw(l,f,3*SS) for l in L)/SS>maxw and size>28: size-=2; f=font(fp,size*SS)
        while 2*size*1.02>h-14 and size>28: size-=2; f=font(fp,size*SS)
        FIT[-1].update(final=size,width=max(tw(l,f,3*SS) for l in L)/SS)
        for i,l in enumerate(L): draw_track(d,(x0*SS,(h/2+(i-0.5)*size*1.02+size*0.34)*SS),l,f,col,3*SS,stroke=3*SS,sfill=(0,0,0,255))
        return fin(im)
    draw_track(d,(x0*SS,(h/2+size*0.34)*SS),txt,f,col,3*SS,stroke=3*SS,sfill=(0,0,0,255)); return fin(im)
def title_img(txt,size=60,col=GOLD,sub=None):
    f=font(BB,size*SS); w=tw(txt,f,5*SS)/SS; im=canvas(int(w)+20,size+30); d=ImageDraw.Draw(im)
    draw_track(d,(10*SS,(size+4)*SS),txt,f,col,5*SS,stroke=3*SS,sfill=(0,0,0,255)); return fin(im)
class RowsCard:
    """Panel + title + rows. rows=[(text,kind,t_on[,opts])]; each row dim until t_on then slides in lit. Height-flexible (variants cached)."""
    def __init__(s,title,rows,sub=None,rowh=118,gap=16,size=66,hl=()):
        s.rows=rows; s.titletxt=title; s.hl=set(hl); s.size=size; s.rowh=rowh; s.gap=gap; s.V={}
        s.title=title_img(title,56) if title else None
    def variant(s,h):
        if h in s.V: return s.V[h]
        top=26+(s.title.height if s.title else 0)+6; n=len(s.rows); avail=h-top-26
        rh=min(s.rowh,(avail-(n-1)*s.gap)//n); y0=top+(avail-(n*rh+(n-1)*s.gap))//2
        base=fin(panel(960,h)[0]); on=[];off=[]
        for r in s.rows:
            t,k=r[0],r[1]; o=r[3] if len(r)>3 else {}
            rhh=int(rh*o.get('hscale',1)); sz=o.get('size',s.size)
            on.append(row_img(t,True,k,h=rh,size=sz,tcol=(GOLD if (t in s.hl or o.get('gold')) else None),fp=o.get('fp',BB),wrap=o.get('wrap',False))); off.append(row_img(t,False,k,h=rh,size=sz,fp=o.get('fp',BB),wrap=o.get('wrap',False)))
        s.V[h]=(base,on,off,rh,y0); return s.V[h]
    def img(s,t,h):
        base,on,off,rh,y0=s.variant(h); im=base.copy()
        if s.title: im.paste(s.title,((960-s.title.width)//2,24),s.title)
        for k,r in enumerate(s.rows):
            ton=r[2]; y=y0+k*(rh+s.gap); x=50
            if t<ton+0.12: im.paste(off[k],(x,y),off[k])
            if t>=ton:
                a=min(1,(t-ton)/0.12); lit=on[k]
                if a<1: lit=lit.copy(); lit.putalpha(lit.getchannel('A').point(lambda q:int(q*a)))
                im.paste(lit,(x,y),lit)   # v4: same position as the dim row (no slide) so no double-exposed text mid-reveal
        return im
def mkpanel_base(h): im,d=panel(960,h); return fin(im)
# ---------- face tracking ----------
_DET=None
def head_cx(fr,maxy):
    global _DET
    if _DET is None: _DET=cv2.FaceDetectorYN.create(os.environ.get('YUNET_MODEL', str(_HERE/'models'/'yunet.onnx')),'',(1280,maxy),0.4,0.3,5000)
    _,f=_DET.detect(cv2.cvtColor(np.ascontiguousarray(fr[:maxy]),cv2.COLOR_RGB2BGR))
    if f is None: return None
    f=max(f,key=lambda r:r[2]*r[3])
    if f[2]<150: return None
    lm=f[4:14].reshape(5,2); return 0.75*float(f[0]+f[2]/2)+0.25*float(lm[:,0].mean())
def cam_path(fr,CW,XMAX,maxy,DZ=8,MAXV=4.0,EASE=0.22,first_guess=700.0):
    n=len(fr); hx=[]; last=None
    for i in range(n):
        h=head_cx(fr[i],maxy) if i%2==0 else None
        if h is None: h=last
        if h is not None: last=h
        hx.append(h)
    first=next((h for h in hx if h is not None),first_guess)
    hx=[first if h is None else h for h in hx]
    k=9; hs=np.convolve(np.pad(np.array(hx),(k//2,k//2),mode='edge'),np.ones(k)/k,mode='valid')
    x0=[hs[0]-CW/2]
    for i in range(1,n):
        want=hs[i]-CW/2; err=want-x0[-1]
        if abs(err)>DZ:
            tgt=want-math.copysign(DZ*0.5,err); x0.append(x0[-1]+max(-MAXV,min(MAXV,(tgt-x0[-1])*EASE)))
        else: x0.append(x0[-1])
    return np.clip(np.array(x0),0,XMAX-CW), np.array(hs)
def decode(src,vs,n):
    cmd=['ffmpeg','-v','error','-ss',f'{vs:.4f}','-i',src,'-vf','fps=30','-frames:v',str(n),'-f','rawvideo','-pix_fmt','rgb24','-']
    a=np.frombuffer(subprocess.run(cmd,capture_output=True).stdout,np.uint8); k=len(a)//(1280*720*3)
    return a[:k*1280*720*3].reshape(k,720,1280,3)
def mask_overlay(fr,OX):
    ref=fr[:,OX-16:OX-4].astype(np.float32).mean(1,keepdims=True); ref=cv2.blur(ref,(1,81))
    out=fr.copy(); out[:,OX:]=np.clip(ref,0,255).astype(np.uint8); return out
# ---------- end card ----------
def endcard():
    im=Image.new('RGB',(W,H),BG); d=ImageDraw.Draw(im,'RGBA')
    def plate(txt,y,fs,fp,fill,sp=3):
        f=font(fp,fs); w=tw(txt,f,sp); d.rounded_rectangle(((W-w)/2-34,y-fs*0.80,(W+w)/2+34,y+fs*0.30),radius=8,fill=(26,18,18,235)); draw_track(d,((W-w)/2,y),txt,f,fill,sp)
    plate('ALL THE ARGUMENTS AND SOURCES AT',1110,58,BSB,WHITE)
    f=font(LUCKY,86); t='SCARYHOURSPODCAST.COM'; w=tw(t,f,2)
    if w>W-128: f=font(LUCKY,int(86*(W-128)/w)); w=tw(t,f,2)
    draw_track(d,((W-w)/2,1262),t,f,GOLD,2,stroke=6,sfill=(0,0,0))
    plate('FULL EPISODE  @SCARYHOURSPODCAST',1420,44,BSB,WHITE)
    return im
# ---------- captions ----------
CAPF=font(LUCKY,98); OUTL=10; SPC=2; MAXW=930; MINDUR=0.45
def cw(ws): return tw(' '.join(x[0] for x in ws),CAPF,SPC)+2*OUTL
def build_groups(PIECES,WORDS,SRC=None):
    G=[]
    for p in PIECES:
        ws=[(w,p['T']+(s-p['a']),p['T']+(e-p['a'])) for w,s,e in WORDS[p['id']]]
        cur=[]; pg=[]
        for x in ws:
            if cur and cw(cur+[x])>MAXW: pg.append(cur); cur=[]
            cur.append(x)
        if cur: pg.append(cur)
        G+=[dict(pid=p['id'],words=g) for g in pg]
    for i,g in enumerate(G):
        g['start']=max(0,g['words'][0][1]-0.02)
        nxt=G[i+1]['words'][0][1]-0.02 if i+1<len(G) else None
        end=g['words'][-1][2]+0.12
        if nxt is not None:
            if g['pid']==G[i+1]['pid']: end=nxt
            elif nxt-end<0.25: end=max(end,nxt)
        g['end']=max(end,g['start']+MINDUR)
        if nxt is not None and g['end']>nxt and g['pid']==G[i+1]['pid']: g['end']=nxt
    # v4 audio snap: CTC word times can lag the real onset by 0.1-0.25 s after a pause. Open each group at the first voiced sample
    # (source rms>=250, 10 ms) between the previous word's end and this group's first word; keep it up through the last voiced sample before the next word.
    if SRC:
        from rms import env as _e
        PT0={p['id']:p for p in PIECES}
        for i,g in enumerate(G):
            p=PT0[g['pid']]; a=p['a']
            prev_end=G[i-1]['words'][-1][2] if i>0 and G[i-1]['pid']==g['pid'] else p['T']
            w0=g['words'][0][1]
            if w0-prev_end>0.06:
                r=_e(SRC,a+(prev_end-p['T']),a+(w0-p['T'])+0.02,0.01)
                on=next((k for k,v in enumerate(r) if v>=250),None)
                if on is not None:
                    t_on=prev_end+on*0.01-0.03
                    if t_on<w0-0.05: g['start']=max(p['T'] if i==0 or G[i-1]['pid']!=g['pid'] else G[i-1]['words'][-1][1],t_on)
            if i>0 and G[i-1]['pid']==g['pid'] and g['start']<G[i-1]['end']: G[i-1]['end']=g['start']
    # v4 coverage: first group of a piece opens at most 0.08 s before its first word (clamped to the piece start);
    # last group of a piece stays up until the piece audio ends (no uncaptioned speech tail)
    PT={p['id']:p for p in PIECES}
    for i,g in enumerate(G):
        p=PT[g['pid']]
        if i==0 or G[i-1]['pid']!=g['pid']: g['start']=min(g['start'],max(p['T'],g['words'][0][1]-0.08))
        if i+1==len(G) or G[i+1]['pid']!=g['pid']: g['end']=max(g['end'],min(p['T']+p['d']-0.02,g['end']+0.2))
    changed=True
    while changed:
        changed=False
        for i,g in enumerate(G):
            if g['end']-g['start']>=MINDUR-1e-6: continue
            for j in (i+1,i-1):
                if 0<=j<len(G) and G[j]['pid']==g['pid'] and cw(g['words']+G[j]['words'])<=1010:
                    a,b=(g,G[j]) if j>i else (G[j],g)
                    a['words']=a['words']+b['words']; a['end']=max(a['end'],b['end']); a['start']=min(a['start'],b['start'])
                    G.pop(i if j>i else i); changed=True; break
            if changed: break
    for i,g in enumerate(G):
        if g['end']-g['start']<MINDUR-1e-6:
            g['end']=g['start']+MINDUR
            if i+1<len(G) and G[i+1]['start']<g['end']: G[i+1]['start']=g['end']
    return G
def cap_image(g,ACC):
    w=int(cw(g['words'])+20); h=150
    im=Image.new('RGBA',(w,h),(0,0,0,0)); d=ImageDraw.Draw(im); x=10+OUTL
    for wd,_,_ in g['words']:
        col=GOLD if wd.strip('.,?!') in ACC else WHITE
        draw_track(d,(x,112),wd,CAPF,col,SPC,stroke=OUTL,sfill=(0,0,0,255)); x+=tw(wd+' ',CAPF,SPC)+SPC
    return im
