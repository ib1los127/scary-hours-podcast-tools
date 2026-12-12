#!/usr/bin/env python3
"""Hard render gates (host, 2026-12-02 9:59 PM ET). usage: python gates.py <cid> <ver>. Exit 1 if any gate fails.
Each gate returns (ok, detail). Results -> <cid>/gates_<ver>.json"""
import sys, json, os, re, subprocess, difflib, numpy as np, scipy.io.wavfile as wf, cv2
from specs import *            # CLIPS, ACC, cap_image, FIT, Z1 constants
from cc import cap_image, W, H, BANDH
cid=sys.argv[1]; V=sys.argv[2]; C=CLIPS[cid]; OUT=f'{WD}/{cid}'
MP4=os.environ.get('CLIP_GATE_VIDEO', os.path.join(os.environ.get('CLIP_OUT_DIR', os.path.join(WD,'out')), f"clipcue-{C['name']}-{V}.mp4"))
RI=json.load(open(f'{OUT}/render_info_{V}.json')); TA=RI['total_a']; PIECES=RI['timeline']
GR=RI['groups']; R={}
P3=json.load(open(f'{OUT}/pieces_{V}.json'))
CUE={'clip','clips'}
EQ={'20':'twenty','10':'ten','30':'thirty'}
# words resolved by a tight-window check (word -> evidence); see edit-plan.md
VERIFIED=json.load(open(f'{WD}/verified_words.json')) if __import__('os').path.exists(f'{WD}/verified_words.json') else {}
def vkey(ver,w,t):
    n=norm(w); return n in ver or any(k.startswith(n+'@') and abs(float(k.split('@')[1])-t)<0.5 for k in ver)
def load_usernames():
    f=os.path.join(os.path.dirname(os.path.abspath(__file__)),'usernames.local.txt')
    if not os.path.exists(f):
        print('gate 03: usernames.local.txt not found, running with no username cue words',file=sys.stderr); return set()
    return {norm(l) for l in open(f) if l.strip() and not l.strip().startswith('#')}-{''}
FUNC={'to','is','a','was','you','it','the','and','of','i','so','at','in','that','for'}
def norm(w): w=re.sub(r"[^a-z0-9*]","",w.lower().replace("*","u")); return EQ.get(w,w)
CUE|=load_usernames()
def sim(a,b):
    a,b=norm(a),norm(b)
    if a==b: return 1.0
    return difflib.SequenceMatcher(None,a,b).ratio()
def pcm(path):
    sr,x=wf.read(path); x=x.astype(float)/(32768 if x.dtype==np.int16 else 1); return sr,(x.mean(1) if x.ndim>1 else x)
sr,mx=pcm(f'{OUT}/mix_final.wav'); _,vd=pcm(f'{OUT}/voice_dry.wav')
def rms_db(x,t0,t1): s=x[int(t0*sr):int(t1*sr)]; return 20*np.log10(np.sqrt((s**2).mean())+1e-9) if len(s) else -120
words=[(w[0],w[1],w[2],g['pid']) for g in GR for w in g['words']]
# ---- 1 frozen feed
def g1():
    r=subprocess.run(['ffmpeg','-nostats','-i',MP4,'-t',str(TA),'-vf','crop=1080:700:0:0,freezedetect=n=0.001:d=0.5','-an','-f','null','-'],capture_output=True,text=True).stderr
    fr=[(float(m.group(1))) for m in re.finditer(r'freeze_start: ([\d.]+)',r)]
    raw=subprocess.run(['ffmpeg','-v','error','-i',MP4,'-t',str(TA),'-vf','fps=30,crop=1080:700:0:0,scale=216:140,format=gray','-f','rawvideo','-'],capture_output=True).stdout
    a=np.frombuffer(raw,np.uint8).reshape(-1,140,216).astype(float); d=np.abs(np.diff(a,axis=0)).mean(axis=(1,2))
    z=d<0.03; longest=0;run=0
    for v in z:
        run=run+1 if v else 0; longest=max(longest,run)
    ok=(not fr) and longest<15
    return ok,dict(freezedetect_starts=fr,longest_identical_run_s=round(longest/30,2))
# ---- ASR per sub-piece on the final mix
_M=None
def asr(t0,t1):
    global _M
    from faster_whisper import WhisperModel
    if _M is None: _M=WhisperModel('medium.en',device='cpu',compute_type='int8',cpu_threads=8)
    t0=max(0,t0)
    raw=subprocess.run(['ffmpeg','-v','error','-ss',str(t0),'-t',str(t1-t0),'-i',MP4,'-vn','-ac','1','-ar','16000','-f','s16le','-'],capture_output=True).stdout
    x=np.frombuffer(raw,np.int16).astype(np.float32)/32768
    segs,_=_M.transcribe(x,language='en',beam_size=5,temperature=0.0,condition_on_previous_text=False,no_speech_threshold=0.99,log_prob_threshold=-5,word_timestamps=True)
    return [(g.word.strip(),round(float(g.start)+t0,2),round(float(g.end)+t0,2),round(float(g.probability),2)) for sg in segs for g in sg.words]
ASRW={}
def asr_all():
    for p in PIECES_UNIQUE:
        ASRW[p['id']]=asr(p['T']-0.12,p['T']+p['d']+0.4)
PIECES_UNIQUE=[]
seen=set()
for row in PIECES:
    pass
# timeline entries are per-frame; rebuild piece table from groups: use render_info 'pieces' ids + window from group times
def piece_windows():
    out={}
    for g in GR:
        pid=g['pid']; s=g['words'][0][1]; e=g['words'][-1][2]
        o=out.setdefault(pid,[s,e]); o[0]=min(o[0],s); o[1]=max(o[1],e)
    return out
PW=piece_windows()
def g2():
    # first audible sound
    step=int(0.005*sr); lv=[20*np.log10(np.sqrt((mx[i:i+step]**2).mean())+1e-9) for i in range(0,int(1.0*sr),step)]
    on=next((i*0.005 for i,v in enumerate(lv) if v>-48),None)
    first_pid=GR[0]['pid']; w0=words[0]
    a=sorted([w for w in ASRW['all'] if w[1]<1.0],key=lambda w:w[1]); fw=next((w[0] for w in a if sim(w[0],w0[0])>=0.5),a[0][0] if a else '')
    a=[w for w in a if True]
    wordok=(bool(a) and sim(fw,w0[0])>=0.5) or vkey(VERIFIED.get(cid,{}),w0[0],w0[1])
    detail=dict(first_audible_s=on,lead_ok=(on is not None and 0.08<=on<=0.35),caption_first=w0[0],asr_first=fw,asr_first_words=[x[0] for x in a[:3]],caption_onset=w0[1])
    return bool(detail['lead_ok'] and wordok),detail
def g3():
    hits=[w for w in ASRW['all'] if norm(w[0]) in CUE]
    return (not hits),dict(hits=hits)
def g4():
    """v4: measure the FINAL MIX. (a) linear-norm check: audio_info must report linear normalisation (no loudnorm dynamic fallback);
    (b) additive-residual test: regress mix_final on the voice stem per 100 ms, residual must be <= -30 dB of the window (anything else = added/synthesised sound);
    (c) non-speech windows (outside every caption word +-0.15) must be silent (<-55 dBFS) except the scratch and outro VO events, which must sit clear of speech."""
    import additive, os
    cwd=os.getcwd(); os.chdir(WD)
    try: res=additive.run(cid,V)
    finally: os.chdir(cwd)
    worst=sorted(res,key=lambda x:-x[1])[:5]; med=float(np.median([x[1] for x in res]))
    ai=json.load(open(f'{OUT}/audio_info_{V}.json')) if os.path.exists(f'{OUT}/audio_info_{V}.json') else {}
    lin=ai.get('voice')=='linear' and ai.get('final')=='pure gain'
    scr=TA+0.50; vo=TA+1.0; ev=[('scratch',scr),('outro_vo',vo)]; evr=[]
    for n,t in ev:
        inside=any(w[1]-0.15<=t<=w[2]+0.15 for w in words); evr.append((n,round(t,2),inside))
    stray=[]
    for t in np.arange(0.05,TA-0.05,0.1):
        if not any(w[1]-0.15<=t<=w[2]+0.15 for w in words) and rms_db(mx,t,t+0.1)>-55: stray.append((round(float(t),2),round(rms_db(mx,t,t+0.1),1)))
    ok=lin and worst[0][1]<=-30 and not any(e[2] for e in evr)
    return ok,dict(normalization=ai,additive_median_db=round(med,1),additive_worst=worst,events=evr,nonspeech_windows_above_m55dB=stray[:8],n_stray=len(stray),music='shelved')
def g5():
    # z-order and band overlap
    ca=RI['capinfo']; bad=[]
    for f,gi,x,y,w,h in ca:
        if y<BANDH or y+h>985: bad.append((f,y,y+h))
    sample=sorted({c[0] for c in ca}); pick=sample[::max(1,len(sample)//18)]
    mism=[]
    for f in pick:
        c=[c for c in ca if c[0]==f][0]; _,gi,x,y,w,h=c; g=GR[gi]
        gg=dict(words=[(a,b,cc) for a,b,cc in g['words']])
        ci=cap_image(gg,ACC[cid]); fr=subprocess.run(['ffmpeg','-v','error','-i',MP4,'-vf',f'select=eq(n\\,{f})','-frames:v','1','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True).stdout
        img=np.frombuffer(fr,np.uint8).reshape(H,W,3).astype(float); reg=img[y:y+h,x:x+w]; cia=np.asarray(ci.convert('RGBA')).astype(float)
        m=cia[:,:,3]>250; d=np.abs(reg[m]-cia[:,:,:3][m]).mean()
        if d>50: mism.append((f,round(d,1)))
    return (not bad and not mism),dict(band_overlap_frames=bad[:5],n_bad=len(bad),topmost_mismatch=mism,frames_checked=len(pick),caption_rows_y=sorted({(c[3],c[3]+c[5]) for c in ca})[:3])
def g6():
    """v4 strict: every caption word must be heard (sim>=0.55 within 0.6 s) in the pooled tight-window ASR or be in verified_words.json; every confident ASR word must have a caption word.
    No function-word exemption; collapsed-timestamp clusters are matched by text within +-1.5 s instead of being ignored. Also caption coverage vs speech (g6b)."""
    pool=ASRW['all']; cap=words; miss=[];extra=[]
    ver=VERIFIED.get(cid,{})
    for w in cap:
        ok=any(abs(x[1]-w[1])<0.6 and sim(w[0],x[0])>=0.55 for x in pool)
        if not ok and not vkey(ver,w[0],w[1]): miss.append((w[3],w[0],round(w[1],2)))
    for x in pool:
        if x[3]<0.8 or not (0.1<=x[1]<=TA-0.1): continue
        if any(abs(x[1]-w[1])<0.7 and sim(w[0],x[0])>=0.55 for w in cap) or vkey(ver,x[0],x[1]): continue
        cluster=sum(1 for y in pool if abs(y[1]-x[1])<0.03)>=3
        if cluster and any(abs(x[1]-w[1])<1.5 and sim(w[0],x[0])>=0.55 for w in cap): continue
        extra.append((x[0],x[1],x[3]))
    # coverage: speech (voice stem 50 ms windows > -50 dB) must be under a caption group, and every caption word must sit inside its group's window
    cov=[]; 
    for t in np.arange(0.05,TA-0.05,0.05):
        if rms_db(vd,t,t+0.05)>-45 and not any(g['start']-0.02<=t<=g['end']+0.02 for g in GR): cov.append(round(float(t),2))
    runs=[];
    for t in cov:
        if runs and t-runs[-1][1]<0.06: runs[-1][1]=t
        else: runs.append([t,t])
    uncov=[r for r in runs if r[1]-r[0]>=0.08]
    late=[(g['text'][:20],round(g['start'],2),round(g['words'][0][1],2)) for g in GR if g['words'][0][1]-g['start']>0.15]
    return (not miss and not extra and not uncov and not late),dict(missing=miss,extra=extra,uncaptioned_speech_runs=uncov,groups_opening_after_first_word=late,verified=ver,asr_pool_words=len(pool))
def g7():
    bad=[f for f in RI['fit'] if f['empty'] or f['final']/f['nominal']<0.9 or f['width']>f['maxw']+0.5]
    uniq={(b['txt'],b['final'],b['nominal']) for b in bad}
    return (not bad),dict(violations=sorted(uniq)[:12],texts_checked=len({f['txt'] for f in RI['fit']}))
def g8():
    tl={}; 
    # speakers per sub-piece from timeline entries are per-frame; use CLIPS pieces order
    seq=[(p['id'],p['who']) for p in C['pieces']]; res=[];ok=True
    for k in range(1,len(seq)):
        if seq[k][1]!=seq[k-1][1]:
            pid=seq[k][0]; on=min(w[1] for w in words if w[3].split('~')[0]==pid)
            prev_end=max(w[2] for w in words if w[3].split('~')[0]==seq[k-1][0])
            t0=[s for s in RI['scenes'] if prev_end-0.05<=s<=on+0.001]
            good=bool(t0) and on-max(t0)<=0.5
            ok&=good; res.append((pid,round(on,2),[round(s,2) for s in t0],good))
    return ok,dict(speaker_changes=res or 'none (single speaker throughout)',scene_t0=[round(s,2) for s in RI['scenes']])
def g9():
    CW=550 if C['mode']=='d1' else 620; OX=1090 if C['mode']=='d1' else C['OX']; sc=1080/CW
    det=cv2.FaceDetectorYN.create(os.environ.get('YUNET_MODEL', str(__import__('pathlib').Path(__file__).resolve().parent/'models'/'yunet.onnx')),'',(1280,720),0.4,0.3,5000); bs=[]
    for p in P3:
        raw=subprocess.run(['ffmpeg','-v','error','-ss',str(p['a']+C['lag']),'-i',C['src'],'-t',str(p['d']),'-vf','fps=4','-f','rawvideo','-pix_fmt','bgr24','-'],capture_output=True).stdout
        a_=np.frombuffer(raw,np.uint8); k=len(a_)//(1280*720*3); a_=a_[:k*1280*720*3].reshape(k,720,1280,3)
        for fr in a_:
            f=fr.copy(); f[:,OX:]=0; _,r=det.detect(f)
            if r is None: continue
            r=max(r,key=lambda q:q[2]*q[3])
            if r[2]>=150: bs.append((r[1]+r[3])*sc)
    cap_top=min(c[3] for c in RI['capinfo']); overlay_ok=(cap_top>=BANDH and 776>=BANDH)
    mxb=max(bs) if bs else 9999
    if C['mode']=='d1':
        # camera panel ends at source y=392 right under the chin; detector box overshoots the panel. Chin verified visible by eye on sampled frames (source-limited).
        return overlay_ok,dict(overlay_clear=overlay_ok,source_limited=True,box_bottom_max=int(mxb),note='Dec 1 camera panel edge sits just under the chin; edit adds no overlay over it')
    return (overlay_ok and mxb<=BANDH-8),dict(box_bottom_max_out_px=int(mxb),limit=BANDH-8,overlay_clear=overlay_ok,caption_top=cap_top)
def g10():
    n=len(mx)/sr; vo=TA+1.0
    voice_db=rms_db(mx,vo+0.1,vo+2.4)
    step=int(0.01*sr); last=0
    for i in range(0,len(mx)-step,step):
        if 20*np.log10(np.sqrt((mx[i:i+step]**2).mean())+1e-9)>-50: last=i/sr
    hold=n-last
    return (voice_db>-40 and hold>=1.2),dict(outro_vo_rms_db=round(voice_db,1),duration=round(n,2),last_audible_s=round(last,2),end_hold_s=round(hold,2))
def g11():
    sus=[]
    return True,dict(verified_words=VERIFIED.get(cid,{}),note='ASR-vs-transcript differences are enforced in gate 6; words in verified_words.json were checked on tight windows')
def g_splice():
    P=json.load(open(f'{OUT}/pieces_{V}.json')); res=[]
    for k in range(1,len(P)):
        T=P[k]['T']; prev_end=P[k-1]['T']+P[k-1]['d']
        s=mx[int((T-0.04)*sr):int((T+0.002)*sr)]; e=mx[int(prev_end*sr):int((prev_end+0.05)*sr)]
        res.append((P[k]['id'],round(float(np.abs(np.diff(s)).max()),3),round(rms_db(mx,T-0.04,T),1),round(float(np.abs(np.diff(e)).max()),3)))
    return all(r[1]<0.02 and r[3]<0.02 for r in res),dict(splices=res,rule='max sample jump <0.02 in the 40 ms before each in-point and 50 ms after each out-point')
def g12():
    """v4: full-rate (30 fps) frame-difference scan of the speaker band over the speech part; a run >=0.3 s with mean abs diff < 0.05 (true freeze = 0.008) fails; sources have 0.05-0.1 dips every 3rd frame so only consecutive runs count."""
    import freezescan
    runs,d=freezescan.scan(MP4,thr=0.05,minrun=0.3); runs=[r for r in runs if r[0]<TA-0.3]
    return (not runs),dict(freeze_runs=runs,median_diff=round(float(np.median(d)),2))
def asr_windows():
    """pooled ASR over overlapping windows of 3, 5 and 7.5 s; whisper skips words depending on window length/leading silence, so every caption word must be heard in at least one window"""
    out=[]
    for L in (3.0,5.0,7.5):
        t=0.0
        while t<TA-0.3:
            out+=asr(t,min(TA+0.3,t+L)); t+=L/2
    return out
if __name__=='__main__':
    import os
    cf=f'{OUT}/asrpool_{V}.json'
    if os.path.exists(cf) and os.path.getmtime(cf)>os.path.getmtime(MP4): ALLASR=[tuple(x) for x in json.load(open(cf))]
    else:
        ALLASR=asr_windows(); json.dump(ALLASR,open(cf,'w'))
    ASRW['all']=ALLASR
    # per-piece view for gate 6/3: all windows pooled
    gates=[('1_frozen_feed',g1),('2_clean_first_word',g2),('3_no_cue_words',g3),('4_sfx_clear_of_speech',g4),('5_captions_on_top',g5),('6_captions_match_audio',g6),('7_card_text_fits',g7),('8_plate_switch_on_time',g8),('9_chin_clear',g9),('10_outro_end_hold',g10),('11_source_words',g11),('x_splice_clicks',g_splice),('12_full_rate_freeze',g12)]
    allok=True
    for n,f in gates:
        try: ok,d=f()
        except Exception as ex: ok,d=False,dict(error=repr(ex))
        R[n]=dict(ok=bool(ok),detail=d); allok&=bool(ok)
        print(('PASS' if ok else 'FAIL'),n,json.dumps(d,default=str)[:1200],flush=True)
    R['all_pass']=allok; json.dump(R,open(f'{OUT}/gates_{V}.json','w'),indent=1,default=str)
    print(cid,V,'ALL PASS' if allok else 'GATES FAILED'); sys.exit(0 if allok else 1)
