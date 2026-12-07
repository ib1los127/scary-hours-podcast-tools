"""Cut points (source seconds) chosen from 5 ms RMS neighbourhoods (mic is gated: floor 10-50). gap = silence after the piece (s)."""
import json, os
from pathlib import Path
S1=os.environ.get('CLIP_SOURCE_A', './source-a.mp4')
S2=os.environ.get('CLIP_SOURCE_B', './source-b.mp4')
AL=json.load(open(os.path.join(os.environ.get('CLIP_WORK', str(Path(__file__).resolve().parent/'work')), 'align_words.json')))
ALL={}
for k,v in AL.items():
    ALL.setdefault(k[:2],[]).extend(v)   # c1,c2,c3,c4,c5 (c3a+c3b merged)
for k in ALL: ALL[k].sort(key=lambda x:x[1])
FIX={"MOHAMMED'S":"MOHAMMED'S","UBAID":"UBAYD","AHRUF":"AHRUF","QIRA'AT":"QIRA'AT","TWENTY":"20","TEN":"10","THIRTY":"30","SHIT":"SH*T","UMMAH":"UMMAH","UTHMANIC":"UTHMANIC","UMAR":"UMAR","UTHMAN":"UTHMAN","JIBRIL":"JIBRIL","HARFS":"HARFS"}
CLIPS={
 'c1':dict(name='human-decision',src=S1,mode='d1',lag=0.06,pieces=[
   dict(id='A',a=2682.10,b=2684.96,who='THE HOST',gap=0.22,fin=0.02,fout=0.03,PRE=0.1),
   dict(id='A2',a=2685.78,b=2689.60,who='THE HOST',gap=0.32,fin=0.02,fout=0.04,PRE=0.0),
   dict(id='B',a=2696.49,b=2705.50,who='THE HOST',gap=0.0,fin=0.02,fout=0.05,PRE=0.07)]),
 'c2':dict(name='codex-concession',src=S2,mode='d2',OX=632,lag=0.06,pieces=[
   dict(id='A',a=2503.00,b=2507.40,who='GUEST',gap=0.30,fin=0.012,fout=0.05,PRE=0.1),
   dict(id='B',a=2526.47,b=2529.33,who='GUEST',gap=0.22,fin=0.015,fout=0.05,PRE=0.0),
   dict(id='C',a=2550.03,b=2560.76,who='THE HOST',gap=0.0,fin=0.02,fout=0.04,PRE=0.07)]),
 'c3':dict(name='ahruf-twenty-years',src=S2,mode='d2',OX=632,lag=0.06,pieces=[
   dict(id='A',a=2873.30,b=2881.10,who='THE HOST',gap=0.32,fin=0.02,fout=0.05,PRE=0.1),
   dict(id='B1',a=2949.75,b=2954.66,who='THE HOST',gap=0.14,fin=0.02,fout=0.04,PRE=0.0),
   dict(id='B1b',a=2956.77,b=2958.08,who='THE HOST',gap=0.32,fin=0.01,fout=0.05,PRE=0.0),
   dict(id='B2',a=2959.40,b=2964.30,who='THE HOST',gap=0.30,fin=0.015,fout=0.05,PRE=0.0),
   dict(id='C',a=2965.80,b=2967.93,who='THE HOST',gap=0.32,fin=0.015,fout=0.05,PRE=0.0),
   dict(id='D',a=2976.80,b=2980.08,who='THE HOST',gap=0.0,fin=0.02,fout=0.05,PRE=0.0)]),
 'c4':dict(name='uthman-burned-variants',src=S2,mode='d2',OX=632,lag=0.06,pieces=[
   dict(id='A',a=5875.02,b=5879.78,who='THE HOST',gap=0.30,fin=0.012,fout=0.05,PRE=0.1),
   dict(id='B',a=5880.50,b=5882.76,who='THE HOST',gap=0.30,fin=0.015,fout=0.05,PRE=0.0),
   dict(id='C',a=5883.64,b=5888.02,who='THE HOST',gap=0.30,fin=0.015,fout=0.05,PRE=0.0),
   dict(id='D',a=5888.20,b=5890.66,who='THE HOST',gap=0.30,fin=0.015,fout=0.05,PRE=0.0),
   dict(id='E',a=5891.22,b=5896.20,who='THE HOST',gap=0.0,fin=0.015,fout=0.06,PRE=0.0)]),
 'c5':dict(name='qiraat-meaning',src=S2,mode='d2',OX=735,lag=0.06,pieces=[
   dict(id='A',a=1005.508,b=1007.95,who='THE HOST',gap=0.32,fin=0.012,fout=0.05,PRE=0.1),
   dict(id='B',a=1013.33,b=1019.70,who='THE HOST',gap=0.30,fin=0.015,fout=0.05,PRE=0.0),
   dict(id='C',a=1020.855,b=1022.42,who='THE HOST',gap=0.30,fin=0.015,fout=0.05,PRE=0.0),
   dict(id='D',a=1027.60,b=1028.82,who='THE HOST',gap=0.0,fin=0.015,fout=0.05,PRE=0.0)]),
}
ADD={('c2','A'):[('THE',2503.12,2503.27)],('c4','A'):[('MOHAMMED',5875.15,5875.50),('AND',5875.50,5875.62),('JIBRIL',5875.69,5875.99),('SAID',5876.02,5876.25)],('c3','B1'):[('SO',2949.80,2950.20)],('c5','A'):[('SO',1005.51,1005.75)]}
DROP={('c4','A'):{'WITH','MOHAMMED','AND','JIBRIL','SAID'},('c2','B'):{'DO'},('c2','C'):{'BECAUSE'}}
OVR={('c5','A','THERE'):(1005.76,1006.07),('c2','A','UTHMANIC'):(2503.27,2503.62)}
REPL={('c2','A','CODEX'):('RASM',2503.70,2504.10)}   # guest says RASM (tight-window ASR, unprompted + prompted scoring)
def words_for(cid,p):
    ws=[w for w in ALL[cid[:2]] if p['a']-0.02<=w[1]<p['b']-0.01 and w[0] not in DROP.get((cid,p['id']),())]
    ws=[(FIX.get(w,w),OVR.get((cid,p['id'],w),(s,e))[0],OVR.get((cid,p['id'],w),(s,e))[1]) for w,s,e in ws]
    ws=[((REPL[(cid,p['id'],w)][0],REPL[(cid,p['id'],w)][1],REPL[(cid,p['id'],w)][2]) if (cid,p['id'],w) in REPL else (w,s,e)) for w,s,e in ws]
    ws=ADD.get((cid,p['id']),[])+ws
    return sorted(ws,key=lambda x:x[1])
if __name__=='__main__':
    for cid,c in CLIPS.items():
        print('==',cid)
        for p in c['pieces']:
            print(p['id'],p['a'],p['b'],' '.join(f"{w}" for w,s,e in words_for(cid,p)))
