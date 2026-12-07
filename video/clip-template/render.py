#!/usr/bin/env python3
import sys, json, math, os, subprocess, re
from specs import *
import specs
cid=sys.argv[1]; VERSION=sys.argv[2]; MODE=sys.argv[3] if len(sys.argv)>3 else 'video'
STILLS=[float(x) for x in sys.argv[4:]] if MODE=='stills' else None
C=CLIPS[cid]; SRC=C['src']; LAG=C['lag']; OUT=f'{WD}/{cid}'; os.makedirs(OUT,exist_ok=True)
from rms import env as _env
TIGHT=0.6; TGAP=0.12
def split_piece(p):
    """split a piece at internal quiet stretches >= TIGHT s (rms<250), keeping the cuts inside the silence."""
    r=_env(SRC,p['a'],p['b'],0.01); cuts=[]; run=0
    for i,v in enumerate(r):
        if v<250: run+=1
        else:
            if run*0.01>=TIGHT: cuts.append((p['a']+(i-run)*0.01+0.05,p['a']+i*0.01-0.05))
            run=0
    if not cuts: return [dict(p,orig=p['id'])]
    subs=[]; a=p['a']
    for k,(co,ci) in enumerate(cuts):
        subs.append(dict(p,id=p['id']+('' if k==0 else f'~{k}'),orig=p['id'],a=a,b=round(co,3),gap=TGAP,fout=0.03,PRE=p['PRE'] if k==0 else 0.0)); a=round(ci,3)
        # next
    subs.append(dict(p,id=p['id']+f'~{len(cuts)}',orig=p['id'],a=a,fin=0.015,PRE=0.0))
    for k in range(1,len(subs)): subs[k]['fin']=0.015
    return subs
PIECES=[]
for p in C['pieces']: PIECES+=split_piece(dict(p))
t=0.1
for p in PIECES:
    p['d']=round(p['b']-p['a'],3); p['T']=round(t,3); t=p['T']+p['d']+p['gap']
TOTAL_A=round(PIECES[-1]['T']+PIECES[-1]['d'],3)
NSP=round(TOTAL_A*FPS); ENDDUR=1.0+2.916+1.5; NEND=math.ceil(ENDDUR*FPS)
WORDS={}; ORIGW={}
for op in C['pieces']:
    ws=words_for(cid,op); toks=[w for w,_,_ in ws]   # v4 template: captions come straight from the verified word list (no hand-typed text)
    assert len(ws)==len(toks),(op['id'],len(ws),len(toks),[w[0] for w in ws],toks)
    for (w,s_,e_),tk in zip(ws,toks): assert re.sub(r"[.,?!]","",tk)==w,(w,tk)
    subs=[p for p in PIECES if p['orig']==op['id']]
    for (w,s_,e_),tk in zip(ws,toks):
        for p in subs:
            if p['a']-0.06<=s_<p['b']+0.03 or p is subs[-1]:
                WORDS.setdefault(p['id'],[]).append((tk,s_,e_)); ORIGW.setdefault(op['id'],[]).append((tk,s_,e_,p)); break
for p in PIECES: print('piece',p['id'],'a',p['a'],'b',p['b'],'T',p['T'],'d',p['d'],flush=True)
json.dump([dict(id=p['id'],a=p['a'],b=p['b'],T=p['T'],d=p['d'],fin=p['fin'],fout=p['fout'],who=p['who']) for p in PIECES],open(f'{OUT}/pieces_{VERSION}.json','w'))
ctx=Ctx(cid,PIECES,WORDS,ORIGW)
GROUPS=build_groups(PIECES,WORDS,SRC)
CAPS=[cap_image(g,ACC[cid]) for g in GROUPS]
SCENES=scenes(cid,ctx)
def piece_at(tt):
    cur=PIECES[0]
    for p in PIECES:
        if p['T']-p['PRE']<=tt+1e-6: cur=p
    return cur
Z1=985; CX=60
def lower_zone(can,tt,doc):
    sc=SCENES[0]
    for s in SCENES:
        if s['t0']<=tt+1e-6: sc=s
    y=Z1; pl=sc['plate']; a=min(1,(tt-sc['t0'])/0.12) if sc['t0']>0 else 1
    paste(can,pl,CX,y,max(a,0.0)); y+=pl.height+10
    if sc['chip'] is not None: paste(can,sc['chip'],CX,y,max(a,0.0)); y+=sc['chip'].height+10
    h=1856-y; card=sc['card'](tt,h,doc); paste(can,card,CX,y)
def band_info(fr):
    if C['mode']=='d1': return 550,390,1280,420
    return 620,440,1280,500
def main():
    CWb,CHb,XMAX,maxy=band_info(None)
    ec=endcard(); enc=None; capinfo=[]; info=[]
    out=f'{OUT}/video_silent_{VERSION}.mp4'
    if not STILLS:
        cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-c:v','libx264','-crf','14','-preset','medium','-pix_fmt','yuv420p','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709',out]
        enc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    os.makedirs(f'{OUT}/stills_{VERSION}',exist_ok=True)
    for k,p in enumerate(PIECES):
        f0=round((p['T']-p['PRE'])*FPS); f1=round((PIECES[k+1]['T']-PIECES[k+1]['PRE'])*FPS) if k+1<len(PIECES) else NSP
        n=f1-f0
        if STILLS and not any(f0/FPS-0.01<=s<f1/FPS+0.01 for s in STILLS): continue
        vs=p['a']+LAG-p['PRE']; fr=decode(SRC,vs,n); assert len(fr)>=n,(p['id'],len(fr),n)
        fr=np.stack([mask_overlay(f,C['OX'] if C['mode']=='d2' else 1090) for f in fr[:n]]) if True else fr
        x0,hs=cam_path(fr[:n],CWb,XMAX,maxy,first_guess=790.0 if C['mode']=='d1' else 460.0)
        if C['mode']=='d1': x0=np.clip(x0-10.0,0,XMAX-CWb); hs=hs-10.0   # v4: head sat ~34 px left of centre in the output; shift crop 10 src px (nose-weighted centre already right)
        print(p['id'],'frames',n,'x0',round(float(x0.min()),1),round(float(x0.max()),1),'face cx',round(float(hs.min()),1),round(float(hs.max()),1),flush=True)
        info.append(dict(id=p['id'],f0=f0,f1=f1,x0min=float(x0.min()),x0max=float(x0.max()),cx=[float(hs.min()),float(hs.max())]))
        for i in range(n):
            tt=(f0+i)/FPS
            if STILLS and not any(abs(tt-s)<0.5/FPS for s in STILLS): continue
            can=Image.new('RGB',(W,H),BG)
            im=Image.fromarray(fr[i]).resize((W,BANDH),Image.LANCZOS,box=(float(x0[i]),0.0,float(x0[i]+CWb),float(CHb))); can.paste(im,(0,0))
            can.paste(LOGO_S,(46,776),LOGO_S)
            doc=Image.fromarray(fr[i][400:720,330:930]) if C['mode']=='d1' else None
            lower_zone(can,tt,doc)
            for gi,g in enumerate(GROUPS):
                if g['start']<=tt<g['end']:
                    ci=CAPS[gi]; x=W//2-ci.width//2; y=905-ci.height//2; can.paste(ci,(x,y),ci); capinfo.append((f0+i,gi,x,y,ci.width,ci.height)); break
            if STILLS: can.save(f'{OUT}/stills_{VERSION}/f_{tt:06.2f}.png')
            else: enc.stdin.write(np.asarray(can).tobytes())
    if STILLS: return
    for j in range(NEND):
        fr_=ec.copy(); u=j/FPS
        lw=int(820*(1+0.035*math.sin(u*2.4))); lg=LOGO.resize((lw,int(178*lw/715)),Image.LANCZOS)
        fr_.paste(lg,((W-lw)//2,720+(int(178*820/715)-lg.height)//2),lg)
        dd=ImageDraw.Draw(fr_); uw=int(900*ease(min(1,u/0.6)))
        if uw>0: dd.rounded_rectangle(((W-uw)/2,1280,(W+uw)/2,1290),radius=5,fill=GOLD)
        enc.stdin.write(np.asarray(fr_).tobytes())
    enc.stdin.close(); enc.wait()
    json.dump(dict(capinfo=capinfo,groups=[dict(pid=g['pid'],start=g['start'],end=g['end'],text=' '.join(w[0] for w in g['words']),words=[(w[0],round(w[1],3),round(w[2],3)) for w in g['words']]) for g in GROUPS],scenes=[s['t0'] for s in SCENES],fit=FIT,nsp=NSP,nend=NEND,pieces=info,timeline=PIECES,total_a=TOTAL_A),open(f'{OUT}/render_info_{VERSION}.json','w'))
    print('done',NSP+NEND,(NSP+NEND)/FPS)
# ------------------------- audio -------------------------
def run(cmd):
    r=subprocess.run(cmd,capture_output=True,text=True)
    if r.returncode: print(' '.join(cmd)[:300],r.stderr[-1200:]); sys.exit(1)
    return r
def measure(inp,filt):
    r=run(['ffmpeg','-hide_banner','-y']+inp+['-filter_complex',filt+'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json[o]','-map','[o]','-f','null','-'])
    return json.loads(r.stderr[r.stderr.rindex('{'):r.stderr.rindex('}')+1])
def ln(mm,I): return f"loudnorm=I={I}:TP=-1.5:LRA=11:measured_I={mm['input_i']}:measured_TP={mm['input_tp']}:measured_LRA={mm['input_lra']}:measured_thresh={mm['input_thresh']}:offset={mm['target_offset']}:linear=true"
def audio():
    total=(NSP+NEND)/FPS
    for p in PIECES:
        run(['ffmpeg','-v','error','-y','-ss',str(p['a']),'-t',str(p['d']),'-i',SRC,'-vn','-ac','1','-ar','48000','-af',f"afade=t=in:d={p['fin']},afade=t=out:st={p['d']-p['fout']:.3f}:d={p['fout']}",f"{OUT}/raw_{p['id']}.wav"])
        r=run(['ffmpeg','-hide_banner','-y','-i',f"{OUT}/raw_{p['id']}.wav",'-af','loudnorm=I=-20:TP=-3:print_format=json','-f','null','-'])
        m=json.loads(r.stderr[r.stderr.rindex('{'):r.stderr.rindex('}')+1]); p['lufs']=float(m['input_i']); p['gain']=max(-9,min(9,-20-p['lufs']))
    filt='';mix='';inp=[]
    for i,p in enumerate(PIECES):
        inp+=['-i',f"{OUT}/raw_{p['id']}.wav"]; ms=int(round(p['T']*1000))
        filt+=f"[{i}:a]volume={p['gain']:.2f}dB,adelay={ms}|{ms}[v{i}];"; mix+=f"[v{i}]"
    filt+=f"{mix}amix=inputs={len(PIECES)}:normalize=0:duration=longest[o]"
    run(['ffmpeg','-v','error','-y']+inp+['-filter_complex',filt,'-map','[o]','-ar','48000','-ac','1',f"{OUT}/voice_dry.wav"])
    voice_I=-14.5; music_I=voice_I-27
    # v4: loudnorm silently falls back to DYNAMIC mode (gain riding + internal limiter) when linear gain would exceed the true-peak limit.
    # The voice has ~16 dB crest, so tame the peaks first and require LINEAR normalisation on every stage.
    NT={}
    for lim in (0.20,0.17,0.15,0.13,0.11):
        run(['ffmpeg','-v','error','-y','-i',f'{OUT}/voice_dry.wav','-af',f'acompressor=threshold=-30dB:ratio=2.2:attack=6:release=120:makeup=3dB,alimiter=limit={lim}:attack=4:release=60:level=0,apad=whole_dur={total}','-ac','2',f'{OUT}/voice_st.wav'])
        mv=measure(['-i',f'{OUT}/voice_st.wav'],'[0:a]')
        rr=run(['ffmpeg','-hide_banner','-y','-i',f'{OUT}/voice_st.wav','-af',ln(mv,voice_I)+':print_format=json','-f','null','-'])
        nt=json.loads(rr.stderr[rr.stderr.rindex('{'):rr.stderr.rindex('}')+1])['normalization_type']
        print('voice limiter',lim,'norm type',nt,flush=True)
        if nt=='linear': NT['voice']=nt; NT['voice_limit']=lim; break
    else: NT['voice']='dynamic'
    MU=os.environ.get('CLIP_MUSIC', './assets/music.mp3'); ms_=0.5
    mm=measure(['-ss',str(ms_),'-t',str(total),'-i',MU],'[0:a]')
    scr=TOTAL_A+0.50
    env=[(0,0),(scr-0.01,0),(scr+0.12,-40),(total+5,-40)]; e=f"{env[-1][1]}"
    for (t0,g0),(t1,g1) in reversed(list(zip(env,env[1:]))):
        e=f"if(lt(t,{t1:.3f}),{g0}+({g1}-({g0}))*(t-{t0:.3f})/{max(t1-t0,0.001):.3f},{e})"
    vol='0'; ovstart=TOTAL_A+1.0
    inputs=['-i',f'{OUT}/voice_st.wav','-i',MU,'-i',os.environ.get('CLIP_OUTRO_VO','./assets/outro-vo.wav'),'-i',os.environ.get('CLIP_SCRATCH_SFX','./assets/scratch.wav')]
    f=f"[0:a]{ln(mv,voice_I)},aresample=48000,apad=whole_dur={total}[voice];"
    f+=f"[1:a]atrim=start={ms_}:duration={total+0.5},asetpts=PTS-STARTPTS,{ln(mm,music_I)},highshelf=f=2500:width_type=q:w=0.7:g=-3,aresample=48000,volume='{vol}':eval=frame,afade=t=in:d=0.25,atrim=0:{total}[mus];"
    f+=f"[2:a]aformat=channel_layouts=stereo,volume=3.6dB,adelay={int(ovstart*1000)}|{int(ovstart*1000)},apad=whole_dur={total}[ov];"
    f+=f"[3:a]aformat=channel_layouts=stereo,volume=-4dB,adelay={int(scr*1000)}|{int(scr*1000)},apad=whole_dur={total}[sc];"
    f+=f"[voice][mus][ov][sc]amix=inputs=4:normalize=0:duration=first,atrim=0:{total}[mx]"
    run(['ffmpeg','-v','error','-y']+inputs+['-filter_complex',f,'-map','[mx]','-ar','48000',f'{OUT}/mix_pre.wav'])
    mx=measure(['-i',f'{OUT}/mix_pre.wav'],'[0:a]'); print('mix pre',mx['input_i'],mx['input_tp'])
    NT['final']='pure gain'
    G=min(-14.0-float(mx['input_i']),-1.6-float(mx['input_tp']))
    json.dump(NT,open(f'{OUT}/audio_info_{VERSION}.json','w')); print('norm types',NT,flush=True)
    run(['ffmpeg','-v','error','-y','-i',f'{OUT}/mix_pre.wav','-af',f"volume={G:.3f}dB,alimiter=limit=0.89:attack=3:release=50:level=0,aresample=48000",'-ar','48000',f'{OUT}/mix_final.wav'])
    print('scratch',round(scr,2),'outro',ovstart,'total',total)
def mux():
    _out_dir=os.environ.get('CLIP_OUT_DIR', os.path.join(WD,'out')); os.makedirs(_out_dir, exist_ok=True)
    final=os.path.join(_out_dir, f'clipcue-{C["name"]}-{VERSION}.mp4')
    run(['ffmpeg','-v','error','-y','-i',f'{OUT}/video_silent_{VERSION}.mp4','-i',f'{OUT}/mix_final.wav','-c:v','copy','-c:a','aac','-b:a','192k','-shortest','-movflags','+faststart',final])
    r=run(['ffmpeg','-hide_banner','-i',final,'-af','loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json','-f','null','-'])
    m=json.loads(r.stderr[r.stderr.rindex('{'):r.stderr.rindex('}')+1]); print(final,'LUFS',m['input_i'],'TP',m['input_tp'])
if __name__=='__main__':
    if MODE in('video','stills'): main()
    elif MODE=='audio': audio()
    elif MODE=='mux': mux()
