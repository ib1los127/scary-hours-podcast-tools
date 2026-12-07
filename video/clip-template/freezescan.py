import subprocess,numpy as np,sys
def scan(path,thr=0.35,minrun=0.2,band=(0,766)):
    h=band[1]-band[0]
    raw=subprocess.run(['ffmpeg','-v','error','-i',path,'-vf',f'crop=1080:{h}:0:{band[0]},scale=270:192,format=gray','-r','30','-f','rawvideo','-'],capture_output=True).stdout
    H=192; a=np.frombuffer(raw,np.uint8).reshape(-1,H,270).astype(np.float32)
    d=np.abs(np.diff(a,axis=0)).mean(axis=(1,2))
    runs=[];s=None
    for i,v in enumerate(d):
        if v<thr:
            if s is None:s=i
        else:
            if s is not None and (i-s)/30>=minrun: runs.append((round(s/30,2),round(i/30,2),round(float(d[s:i].mean()),3)))
            s=None
    if s is not None and (len(d)-s)/30>=minrun: runs.append((round(s/30,2),round(len(d)/30,2),round(float(d[s:].mean()),3)))
    return runs,d
if __name__=='__main__':
    for p in sys.argv[1:]:
        r,d=scan(p); print(p.split('/')[-1],'median diff',round(float(np.median(d)),2),'runs',r)
