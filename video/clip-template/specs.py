from cc import *
# Caption text with punctuation, per piece (tokens must match the aligned words 1:1)
TEXT={
('c1','A'):"IT'S HUMAN DECISION. THERE'S NO REVELATION HAPPENING HERE.",
('c1','A2'):"REMEMBER, THIS IS AFTER THE FACT. MOHAMMED'S NOT HERE ANYMORE WHEN THIS IS BEING DECIDED ON.",
('c1','B'):"THREE SCHOLARS, THREE VERDICTS. ABU UBAYD FOR FOUGHT. ABU HATIM AND TABARI FOR KILLED. TABARI'S OWN WORD FOR THE OTHER SIDE IS THAT THEY CHOSE IT.",
('c2','A'):"THE UTHMANIC RASM DOES NOT CONTAIN ALL THE READINGS. I AGREE WITH YOU.",
('c2','B'):"HOWEVER, THAT IS NOT AN ARGUMENT AGAINST PRESERVATION.",
('c2','C'):"HOW IS SAYING THAT THE UTHMANIC CODEX DOESN'T CONTAIN ALL THE READINGS, HOW IS THAT NOT AGAINST PRESERVATION? THAT'S WHAT I WANNA KNOW. ANYBODY WANNA EXPLAIN THAT TO ME?",
('c3','A'):"THE FIRST RECORDED INSTANCE OF ANY COMPANIONS REALIZING THAT THERE WERE MORE THAN ONE AHRUF WAS 20 YEARS INTO THE PROPHETHOOD OF MUHAMMAD.",
('c3','B1'):"SO IF UMAR IS AROUND PEOPLE EVERY SINGLE DAY THAT ARE DOING PRAYER",
('c3','B1b'):"FIVE TIMES A DAY,",
('c3','B2'):"HOW COME HE NEVER HEARD ANYBODY SAY A DIFFERENT AHRUF BEFORE 20 YEARS?",
('c3','C'):"BECAUSE UMAR WAS ONE OF THE EARLY COMPANIONS.",
('c3','D'):"MAYBE IT'S BECAUSE THEY MADE ALL OF THIS SH*T UP.",
('c4','A'):"MOHAMMED AND JIBRIL SAID THAT THE DIFFERENCES WERE GRANTED TO HELP THE UMMAH.",
('c4','B'):"WHAT WOULD HELP THE UMMAH WOULD BE A DIFFERENT DIALECT.",
('c4','C'):"NOTHING ELSE WOULD HELP THE UMMAH. GIVING DIFFERENT WORDS OR DIFFERENT MEANINGS DOESN'T HELP THE UMMAH.",
('c4','D'):"THAT WOULD BRING CONFUSION TO THE UMMAH, AS IT DID.",
('c4','E'):"IT BROUGHT SO MUCH CONFUSION TO THE POINT WHERE UTHMAN HAD TO BURN ALL THE VARIANTS.",
('c5','A'):"SO THERE GOES DIVINE PERFECT INSPIRATION.",
('c5','B'):"YOU STILL GOT AT LEAST 10 TO 30 DIFFERENT QIRA'AT, WHICH GIVE YOU DIFFERENT WORDS WITH DIFFERENT MEANINGS.",
('c5','C'):"SO THE MEANING'S NOT EVEN PRESERVED.",
('c5','D'):"SO WHAT ARE WE PRESERVING HERE?",
}
ACC={
'c1':{'HUMAN','DECISION','REVELATION','MOHAMMED\'S','THREE','FOUGHT','KILLED','CHOSE'},
'c2':{'NOT','ALL','READINGS','PRESERVATION','AGREE'},
'c3':{'20','AHRUF','UMAR','UP','SH*T'},
'c4':{'DIFFERENT','CONFUSION','BURN','VARIANTS','UMMAH'},
'c5':{'DIVINE','PERFECT','INSPIRATION','10','30','QIRA\'AT','DIFFERENT','PRESERVED','PRESERVING'},
}
def tl_card_factory(): pass
class Ctx:
    def __init__(s,cid,PIECES,WORDS,ORIGW): s.cid=cid; s.P={p['id']:p for p in PIECES}; s.O=ORIGW; s.PS=PIECES
    def first(s,pid): return [p for p in s.PS if p['orig']==pid][0]
    def T(s,pid): return s.first(pid)['T']
    def SW(s,pid): p=s.first(pid); return p['T']-max(p['PRE'],2/FPS)
    def _w(s,pid,word,nth):
        ws=[w for w in s.O[pid] if w[0].strip('.,?!')==word]
        if not ws: raise KeyError((pid,word))
        return ws[nth]
    def WT(s,pid,word,nth=0):
        w=s._w(pid,word,nth); p=w[3]; return p['T']+(w[1]-p['a'])
    def WE(s,pid,word,nth=0):
        w=s._w(pid,word,nth); p=w[3]; return p['T']+(w[2]-p['a'])
SPK_HOST=lambda: speaker_plate('THE HOST SAYS')
def scenes(cid,c):
    """returns list of dict(t0,plate,chip,card(callable t,h,docim)->RGBA) ordered by t0"""
    L=[]
    if cid=='c1':
        hook=hook_plate(['HUMAN DECISION.','NO REVELATION.'],gold={'HUMAN','DECISION.','REVELATION.'})
        host=SPK_HOST()
        rows1=RowsCard(None,[("THIS IS AFTER THE FACT",'arrow',c.WT('A2','REMEMBER')),("MOHAMMED'S NOT HERE",'cross',c.WT('A2',"MOHAMMED'S")),("BEING DECIDED ON",'check',c.WT('A2','BEING'))],size=70,rowh=160,gap=22)
        rows2=RowsCard('THREE SCHOLARS, THREE VERDICTS',[("ABU UBAYD: FOUGHT",'none',c.WT('B','UBAYD')),("ABU HATIM: KILLED",'none',c.WT('B','HATIM')),("TABARI: KILLED",'none',c.WT('B','TABARI')),("TABARI'S WORD: “CHOSE”",'check',c.WT('B','CHOSE'))],size=66,rowh=130,hl={"TABARI'S WORD: “CHOSE”"})
        t1=3.6
        L=[dict(t0=0,plate=hook,chip=None,card=lambda t,h,doc:doc_card(t,h,doc)),
           dict(t0=t1,plate=host,chip=None,card=lambda t,h,doc:rows1.img(t,h)),
           dict(t0=c.SW('B'),plate=host,chip=None,card=lambda t,h,doc:rows2.img(t,h))]
    if cid=='c2':
        hook=hook_plate(['“THE UTHMANIC RASM DOES NOT','CONTAIN ALL THE READINGS”'],gold={'NOT','ALL','READINGS”'})
        ch=chip('GUEST VOICE · HOST REACTING',44); gp=speaker_plate('GUEST SAYS'); host=SPK_HOST()
        rowsG=RowsCard('THE GUEST’S OWN WORDS',[("“I AGREE WITH YOU”",'check',c.WT('A','AGREE')),("“NOT AN ARGUMENT AGAINST PRESERVATION”",'none',c.WT('B','HOWEVER'),dict(size=56,wrap=True))],size=66,rowh=150,gap=24,hl={"“I AGREE WITH YOU”"})
        rowsH=RowsCard('THE HOST ASKS',[("CODEX: NOT ALL READINGS",'cross',c.WT('C','CONTAIN')),("NOT AGAINST PRESERVATION?",'arrow',c.WT('C','NOT')),("EXPLAIN THAT TO ME?",'none',c.WT('C','ANYBODY'),dict(gold=True))],size=60,rowh=150,gap=20)
        L=[dict(t0=0,plate=hook,chip=ch,card=lambda t,h,doc:rowsG.img(t,h)),
           dict(t0=c.SW('B'),plate=gp,chip=ch,card=lambda t,h,doc:rowsG.img(t,h)),
           dict(t0=c.WT('C','HOW')-0.15,plate=host,chip=None,card=lambda t,h,doc:rowsH.img(t,h))]
    if cid=='c3':
        hook=hook_plate(['FIRST RECORDED AHRUF CASE:','20 YEARS INTO THE PROPHETHOOD'],gold={'20','AHRUF'}); host=SPK_HOST()
        tl=TimelineCard(c.WT('A','WAS'),c.WE('A','20'))
        rows=RowsCard(None,[("AROUND PEOPLE DAILY",'arrow',c.WT('B1','AROUND')),("PRAYER 5 TIMES A DAY",'check',c.WT('B1b','FIVE')),("NEVER HEARD ANOTHER AHRUF",'cross',c.WT('B2','NEVER')),("NOT BEFORE 20 YEARS",'none',c.WT('B2','BEFORE'),dict(gold=True)),("UMAR: AN EARLY COMPANION",'check',c.WT('C','UMAR'))],size=54,gap=14,rowh=118)
        ban=BannerCard([("MAYBE",c.WT('D','MAYBE')),("THEY MADE ALL OF",c.WT('D','MADE')),("THIS SH*T UP.",c.WT('D','THIS'))])
        t_hook_end=c.WT('A','THE')+2.9
        L=[dict(t0=0,plate=hook,chip=None,card=lambda t,h,doc:tl.img(t,h)),
           dict(t0=c.SW('B1'),plate=host,chip=None,card=lambda t,h,doc:rows.img(t,h)),
           dict(t0=c.SW('D'),plate=host,chip=None,card=lambda t,h,doc:ban.img(t,h))]
        # frame-1 hook then host plate once the claim has landed (before B1 the A piece runs 8 s): swap plate at 3.0s keeping the timeline card
        L=[dict(t0=0,plate=hook,chip=None,card=lambda t,h,doc:tl.img(t,h)),
           dict(t0=3.0,plate=host,chip=None,card=lambda t,h,doc:tl.img(t,h))]+L[1:]
    if cid=='c4':
        hook=hook_plate(['THE DIFFERENCES WERE','“GRANTED TO HELP THE UMMAH”'],gold={'“GRANTED','UMMAH”'}); host=SPK_HOST()
        rows=RowsCard(None,[("“GRANTED TO HELP THE UMMAH”",'arrow',c.WT('A','GRANTED')),("A DIALECT WOULD HELP",'check',c.WT('B','DIALECT')),("DIFFERENT MEANINGS: NO HELP",'cross',c.WT('C','GIVING')),("THEY BROUGHT CONFUSION",'cross',c.WT('D','CONFUSION')),("UTHMAN BURNED THE VARIANTS",'check',c.WT('E','UTHMAN'),dict(gold=True))],size=50,gap=14)
        L=[dict(t0=0,plate=hook,chip=None,card=lambda t,h,doc:rows.img(t,h)),
           dict(t0=3.4,plate=host,chip=None,card=lambda t,h,doc:rows.img(t,h))]
    if cid=='c5':
        hook=hook_plate(['“THERE GOES DIVINE','PERFECT INSPIRATION”'],gold={'DIVINE','PERFECT','INSPIRATION”'}); host=SPK_HOST()
        rows=RowsCard(None,[("DIVINE PERFECT INSPIRATION",'cross',c.WT('A','THERE')),("10–30 QIRA'AT",'arrow',c.WT('B','10'),dict(size=96,fp=LUCKY,gold=True)),("WORDS & MEANINGS DIFFER",'arrow',c.WT('B','WORDS')),("MEANING NOT PRESERVED",'cross',c.WT('C','NOT')),("SO WHAT ARE WE PRESERVING HERE?",'none',c.WT('D','PRESERVING'),dict(gold=True))],size=50,gap=12)
        L=[dict(t0=0,plate=hook,chip=None,card=lambda t,h,doc:rows.img(t,h)),
           dict(t0=c.WE('A','THERE')+0.4,plate=host,chip=None,card=lambda t,h,doc:rows.img(t,h))]
    return L
# ---- special cards ----
def doc_card(t,h,doc):
    im=fin(panel(960,h)[0]);
    if doc is not None:
        d=doc.resize((920,int(920*doc.height/doc.width)),Image.LANCZOS); y=(h-d.height)//2; 
        m=Image.new('L',d.size,0); ImageDraw.Draw(m).rounded_rectangle((0,0,d.width-1,d.height-1),radius=14,fill=255); im.paste(d,(20,y),m)
        dr=ImageDraw.Draw(im); dr.rounded_rectangle((16,y-4,16+d.width+8,y+d.height+4),radius=16,outline=GOLD,width=6)
    return im
class TimelineCard:
    def __init__(s,t0,t1): s.t0=t0; s.t1=t1; s.V={}
    def img(s,t,h):
        im=fin(panel(960,h)[0]); big=Image.new('RGBA',(960*SS,h*SS),(0,0,0,0)); d=ImageDraw.Draw(big)
        x0,x1=130,830; y=h//2+20
        p=ease((t-s.t0)/max(0.2,s.t1-s.t0))
        d.rounded_rectangle((x0*SS,(y-14)*SS,x1*SS,(y+14)*SS),radius=14*SS,fill=(60,52,52,255))
        xe=x0+(x1-x0)*p
        if p>0: d.rounded_rectangle((x0*SS,(y-14)*SS,xe*SS,(y+14)*SS),radius=14*SS,fill=GOLD+(255,))
        for xx,lab in ((x0,'YEAR 0'),(x1,'YEAR 20')):
            d.ellipse(((xx-22)*SS,(y-22)*SS,(xx+22)*SS,(y+22)*SS),fill=(26,19,20,255),outline=GOLD+(255,),width=7*SS)
        r=26+8*math.sin(max(0,t-s.t1)*9)*(1 if t>s.t1 else 0)
        d.ellipse(((xe-r)*SS,(y-r)*SS,(xe+r)*SS,(y+r)*SS),fill=GOLD+(255,),outline=(0,0,0,255),width=5*SS)
        f=font(BB,58*SS)
        for xx,lab,col in ((x0,'START OF',WHITE),):
            pass
        def lab(txt,cx,yy,size=58,col=WHITE):
            ff=font(BB,size*SS); w=tw(txt,ff,4*SS); draw_track(d,(cx*SS-w/2,yy*SS),txt,ff,col,4*SS,stroke=3*SS,sfill=(0,0,0,255))
        lab('PROPHETHOOD',x0+30,y-100,50); lab('BEGINS',x0+30,y-48,50)
        lab('20 YEARS IN',x1-30,y-100,56,GOLD); lab('FIRST RECORDED',x1-30,y+92,44); lab('AHRUF CASE',x1-30,y+140,44)
        big=big.resize((960,h),Image.LANCZOS); im.paste(big,(0,0),big); return im
class BannerCard:
    NOM=100
    def __init__(s,lines): s.lines=lines; s.V={}
    def img(s,t,h):
        im=fin(panel(960,h)[0]); d=ImageDraw.Draw(im); n=len(s.lines)
        lh=int(h*0.8/n); y0=int(h*0.1)+lh*0.85
        for k,(txt,ton) in enumerate(s.lines):
            sz=s.NOM; ff=font(LUCKY,sz)
            while tw(txt,ff,2)>840 and sz>40: sz-=4; ff=font(LUCKY,sz)
            w=tw(txt,ff,2); y=y0+k*lh
            FIT.append(dict(kind='banner',txt=txt,nominal=s.NOM,final=sz,maxw=840,width=w,empty=(not txt.strip())))
            if t>=ton:
                v=t-ton
                draw_track(d,((960-w)/2,y+int(18*(1-ease(v/0.25)))),txt,ff,GOLD,2,stroke=6,sfill=(0,0,0,255))
            else: draw_track(d,((960-w)/2,y),txt,ff,(70,62,62),2,stroke=4,sfill=(0,0,0,255))
        return im

# ================= LOCKED SIMPLE TEMPLATE (host, 11:41 PM ET Dec 2): speaker band on top; bottom half = real source footage when the
# recording shows it (c1: the doc on the stream screen), otherwise ONE static text card (no ticks, X marks, slide-ins or sounds). =========
_scenes_old=scenes
def static_card(title,rows,size=60,rowh=150,gap=18,gold=()):
    return RowsCard(title,[(t,'none',-1.0,dict(gold=(t in gold))) for t in rows],size=size,rowh=rowh,gap=gap)
STATIC={
 'c2':lambda: static_card('THE GUEST’S OWN WORDS',["“I AGREE WITH YOU”","“NOT AN ARGUMENT AGAINST PRESERVATION”"],size=62,gold=("“I AGREE WITH YOU”",)),
 'c3':lambda: static_card(None,["FIRST RECORDED AHRUF CASE","20 YEARS INTO THE PROPHETHOOD","AROUND PEOPLE, PRAYING 5 TIMES A DAY","NEVER HEARD ANOTHER AHRUF BEFORE"],size=52,rowh=140,gold=("20 YEARS INTO THE PROPHETHOOD",)),
 'c4':lambda: static_card(None,["“GRANTED TO HELP THE UMMAH”","A DIALECT WOULD HELP","DIFFERENT MEANINGS: NO HELP","UTHMAN BURNED THE VARIANTS"],size=52,rowh=140,gold=("UTHMAN BURNED THE VARIANTS",)),
 'c5':lambda: static_card(None,["DIVINE PERFECT INSPIRATION","10–30 QIRA'AT","WORDS & MEANINGS DIFFER","SO WHAT ARE WE PRESERVING HERE?"],size=52,rowh=140,gold=("SO WHAT ARE WE PRESERVING HERE?","10–30 QIRA'AT")),
}
def scenes(cid,c):
    L=_scenes_old(cid,c)
    if cid=='c1':
        card=lambda t,h,doc:doc_card(t,h,doc)          # real source footage (the doc on his screen), live every frame
    else:
        sc=STATIC[cid](); card=lambda t,h,doc,sc=sc:sc.img(t,h)
    keep=[]
    for s in L:
        s=dict(s); s['card']=card
        if keep and keep[-1]['plate'] is s['plate']: continue
        keep.append(s)
    return keep
