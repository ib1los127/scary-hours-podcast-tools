import os, subprocess, numpy as np, sys
S1=os.environ.get('CLIP_SOURCE_A', './source-a.mp4')
S2=os.environ.get('CLIP_SOURCE_B', './source-b.mp4')
def env(S,s,e,hop=0.01):
    raw=subprocess.run(['ffmpeg','-v','error','-ss',str(s),'-t',str(e-s),'-i',S,'-vn','-ac','1','-ar','16000','-f','s16le','-'],capture_output=True).stdout
    x=np.frombuffer(raw,np.int16).astype(np.float32); h=int(16000*hop); n=len(x)//h
    return np.sqrt((x[:n*h].reshape(n,h)**2).mean(1))
def show(S,s,e,step=0.02):
    r=env(S,s,e)
    k=int(round(step/0.01))
    print(f"-- {s}..{e} (rms per {step}s, int16 units)")
    line=[]
    for i in range(0,len(r)-k+1,k):
        line.append(f"{s+i*0.01:.2f}:{int(r[i:i+k].max())}")
    for j in range(0,len(line),10): print('  '.join(line[j:j+10]))
if __name__=='__main__':
    S={'1':S1,'2':S2}[sys.argv[1]]; show(S,float(sys.argv[2]),float(sys.argv[3]))
