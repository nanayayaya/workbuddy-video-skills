"""Local-only MP4 inspection. Requires Python 3.10+, ffprobe, OpenCV and numpy."""
import argparse, csv, json, math, subprocess
from fractions import Fraction
from pathlib import Path
import cv2 as cv
import numpy as np

def probe(p):
    cmd=['ffprobe','-v','error','-show_entries','stream=codec_type,width,height,avg_frame_rate,nb_frames,duration,start_time:format=duration','-of','json',str(p.resolve())]
    data=json.loads(subprocess.check_output(cmd))
    v=next(s for s in data['streams'] if s['codec_type']=='video')
    a=next((s for s in data['streams'] if s['codec_type']=='audio'),None)
    return v,a,float(v.get('duration') or data['format']['duration'])

def spans(indices,gap=1):
    if not indices:return
    start=end=indices[0]
    for i in indices[1:]:
        if i-end>gap:
            yield start,end
            start=i
        end=i
    yield start,end

def inspect(args):
    p=args.video
    v,a,dur=probe(p)
    fps=float(Fraction(v['avg_frame_rate']))
    if fps<=0 or dur<=0:raise ValueError('invalid video metadata')
    path=args.out
    path.mkdir(exist_ok=True,parents=True)
    w,h=int(v['width']),int(v['height'])
    scale=min(1.,400/max(w,h)*1.7)
    tw,th=round(w*scale),round(h*scale)
    boxes={'full':(0,0,tw,th)}
    for lab,y in [('top',.02),('center',.30),('bottom',.60)]:
        boxes[lab]=(int(.05*tw),round(y*th),int(.95*tw),round((y+.38)*th))
    if args.roi:
        x,y,r,b=map(int,args.roi.split(','))
        if not (0<=x<r<=w and 0<=y<b<=h and min(r-x,b-y)>32):raise ValueError('ROI must be left,top,right,bottom pixels')
        boxes['roi']=tuple(round(t*scale) for t in (x,y,r,b))
    win={k:cv.createHanningWindow((r-x,b-y),cv.CV_32F) for k,(x,y,r,b) in boxes.items()}
    flags=[];metrics=[];prev=prev2=None
    def flag(code,start,end,detail):
        flags.append(dict(type=code,frames=[start,end],seconds=[round(start/fps,3),round((end+1)/fps,3)],detail=detail))
    def mismatch(msg):flag('delivery',0,0,msg)
    if args.seconds and abs(dur-args.seconds)>1.05/fps:mismatch('duration')
    if args.fps and abs(fps-args.fps)>.02:mismatch('fps')
    if args.size and args.size!=f'{w}x{h}':mismatch('dimensions')
    if args.audio=='required' and not a:mismatch('missing audio')
    if args.audio=='silent' and a:mismatch('unexpected audio track')
    if a and a.get('duration') and abs(float(a['duration'])+float(a.get('start_time',0))-dur-float(v.get('start_time',0)))>.12:mismatch('stream end offset')
    cap=cv.VideoCapture(str(p)); idx=0
    while True:
        ok,f=cap.read()
        if not ok:break
        g=cv.resize(cv.cvtColor(f,cv.COLOR_BGR2GRAY),(tw,th),interpolation=cv.INTER_AREA)
        diff=cv.absdiff(g,prev).mean() if idx else 0.
        delta2=cv.absdiff(g,prev2).mean() if idx>1 else 0.
        row=dict(frame=idx,time=round(idx/fps,5),pts_ms=round(cap.get(cv.CAP_PROP_POS_MSEC),3),brightness=round(float(g.mean()),3),diff=round(float(diff),4))
        if idx>1 and min(diff,metrics[-1]['diff'])>16 and delta2<.3*min(diff,metrics[-1]['diff']):
            flag('flash',idx-1,idx-1,'large one-frame deviation')
        for k,(x,y,r,b) in boxes.items():
            dx=dy=conf=0.
            if idx and diff>.06 and g[y:b,x:r].std()>6:
                first=prev[y:b,x:r].astype('float32')
                last=g[y:b,x:r].astype('float32')
                (dx,dy),conf=cv.phaseCorrelate(first,last,win[k])
                if not all(map(math.isfinite,(dx,dy,conf))):dx=dy=conf=0.
            for axis,val in [('dx',dx/scale),('dy',dy/scale),('conf',conf)]:
                row[k+'_'+axis]=round(float(val),4)
        metrics.append(row);idx+=1;prev2,prev=prev,g
    cap.release()
    if not idx:raise ValueError('no frames decoded')
    if v.get('nb_frames') and int(v['nb_frames'])!=idx:mismatch('incomplete frame count')
    with (path/'motion.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=metrics[0]);writer.writeheader();writer.writerows(metrics)
    pts=np.array([r['pts_ms'] for r in metrics])
    if pts[-1]>0:
        for lo,hi in spans((np.where((np.diff(pts)<=0)|(np.diff(pts)>1.6*1000/fps))[0]+1).tolist()):
            flag('cadence',lo,hi,'inspect frame timestamps')
    for lo,hi in spans([r['frame'] for r in metrics if r['frame'] and r['diff']<.14]):
        if hi-lo+1>=fps*1.6:flag('hold',lo,hi,'static or intended reading hold')
    for lo,hi in spans([r['frame'] for r in metrics if r['brightness']<2 or r['brightness']>253]):
        flag('blank',lo,hi,'near all-black or all-white')
    stats={}
    for k in boxes:
        vec=np.array([[r[k+'_dx'],r[k+'_dy']] for r in metrics])
        speed=np.linalg.norm(vec,axis=1)
        confidence=np.array([r[k+'_conf'] for r in metrics])
        # Relative to short side. Require multiple confident reversals, not a single cut or ease-out.
        good=(confidence>=.32)&(speed>max(2.,min(w,h)*.0028))&(speed<min(w,h)*.21)
        cosine=(vec[:-1]*vec[1:]).sum(1)/np.maximum(.0001,speed[:-1]*speed[1:])
        flips=np.flatnonzero(good[:-1]&good[1:]&(cosine<-.38))+1
        n=max(8,round(fps*.45));limit=max(4,round(n*.29))
        onsets=[int(x) for x in flips if np.searchsorted(flips,x+n)-np.searchsorted(flips,x)>=limit]
        for lo,hi in spans(onsets,n//2):
            end=int(flips[flips<hi+n][-1])
            found=flips[(flips>=lo)&(flips<=end)]
            flag('shake',lo-2,end,f'{k}: {len(found)} rapid reversals, median {np.median(speed[found]):.1f}px')
        valid=(np.arange(idx)>0)&(np.arange(idx)<=fps*3)&(confidence>=.32)
        stats[k]=dict(reversals_first3=int((flips<=fps*3).sum()),tracked_first3=int(valid.sum()),median_px_first3=round(float(np.median(speed[valid])),2) if valid.any() else None)
    info=dict(video=p.name,size=[w,h],fps=fps,frames=idx,seconds=dur,audio=bool(a),first3=stats,review=flags,
              status='REVIEW' if flags else 'NO_AUTOMATIC_FLAGS',scope='Motion estimates, not approval. Check fast cuts, intentional holds, local details, evidence, typography and sync visually.')
    (path/'review.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),'utf8')
    print(info['status'],idx,'frames',len(flags),'flags',stats.get('roi',stats['top']))
    for warn in flags[:12]:print(warn)
    # Contact sheets from the file being delivered, not from a separate preview render.
    cap=cv.VideoCapture(str(p))
    def sheet(name,ids,cols):
        cells=[];cw=184 if w<h else 320;ch=round(cw*h/w)
        for i in sorted(set(max(0,min(int(q),idx-1))for q in ids)):
            if int(cap.get(cv.CAP_PROP_POS_FRAMES))!=i:cap.set(cv.CAP_PROP_POS_FRAMES,i)
            ok,im=cap.read()
            if not ok:raise ValueError('cannot retrieve frame '+str(i))
            cell=np.zeros((ch+26,cw,3),np.uint8);cell[:ch]=cv.resize(im,(cw,ch),interpolation=cv.INTER_AREA)
            cv.putText(cell,f'#{i}  {i/fps:.2f}s',(5,ch+18),0,.5,(170,249,246),1,cv.LINE_AA);cells.append(cell)
        while len(cells)%cols:cells.append(np.zeros_like(cells[0]))
        a=np.vstack([np.hstack(cells[j:j+cols]) for j in range(0,len(cells),cols)])
        cv.imencode('.jpg',a,[1,93])[1].tofile(str(path/name))
    sheet('first.jpg',[0,1,2,3,4,5,6,7,8,9,10,11]+[fps*t for t in (.5,1,1.5,2,2.5,3)],6)
    sheet('overview.jpg',np.linspace(0,idx-1,20),5)
    for j,t in enumerate(sorted({r['frames'][0] for r in flags if r['type']!='delivery'})[:8]):
        sheet(f'issue-{t}.jpg',range(t-3,t+9),6)
    cap.release()

if __name__=='__main__':
    cv.setNumThreads(2)
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('video',type=Path)
    ap.add_argument('--out',required=True,type=Path)
    ap.add_argument('--roi',help='Optional additional tracked rectangle: left,top,right,bottom pixels')
    ap.add_argument('--size');ap.add_argument('--seconds',type=float);ap.add_argument('--fps',type=float)
    ap.add_argument('--audio',choices=['any','required','silent'],default='any')
    inspect(ap.parse_args())

