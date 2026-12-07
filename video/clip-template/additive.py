import numpy as np, scipy.io.wavfile as wf, json, sys
def rd(p):
    sr,x=wf.read(p); x=x.astype(float)/(32768 if x.dtype==np.int16 else 1); return sr,(x.mean(1) if x.ndim>1 else x)
def run(cid,ver,wms=100,K=16):
    sr,m=rd(f'{cid}/mix_final.wav'); _,v=rd(f'{cid}/voice_st.wav'); ta=json.load(open(f'{cid}/render_info_{ver}.json'))['total_a']
    import scipy.signal as ss
    n=int(ta*sr); c=ss.correlate(m[:n],v[:n],mode='full',method='fft'); lag=max(0,int(c.argmax()-(n-1)))
    mm=m[lag:n+lag]; vv=v[:len(mm)]; w=int(wms/1000*sr); out=[]
    for j in range(K,len(mm)-w,w):
        A=np.stack([vv[j-k:j-k+w] for k in range(K)],1); y=mm[j:j+w]
        if np.sqrt((y**2).mean())<2e-3: continue
        h,*_=np.linalg.lstsq(A,y,rcond=None); r=y-A@h
        out.append((round((j+lag)/sr,2),round(20*np.log10(np.sqrt((r**2).mean())/np.sqrt((y**2).mean())),1)))
    return out
if __name__=='__main__':
    ver=sys.argv[1]
    for cid in ['c1','c2','c3','c4','c5']:
        o=run(cid,ver); print(cid,'median',np.median([x[1] for x in o]),'worst',sorted(o,key=lambda x:-x[1])[:8])
