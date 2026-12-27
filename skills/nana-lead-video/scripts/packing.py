"""Prepare an isolated AI Packing shot job from an already synthesized or approved local master."""
import argparse, json, shutil, math, subprocess as sp, os
from pathlib import Path
from fractions import Fraction
from lead import info, read, fingerprint, save
def stage(job,dst):
    src=job/'host.mp4'
    timeline=read(job/'edit'/'timeline.json')
    if fingerprint(src)!=timeline['host_hash']:raise ValueError('底片与分镜不符')
    v=next(t for t in info(src)['streams'] if t['codec_type']=='video')
    fps=Fraction(v['avg_frame_rate'])
    if fps!=Fraction(v['r_frame_rate']) or not v.get('nb_frames'):raise ValueError('先核对恒定帧率、帧数和真实口播时长')
    n=int(v['nb_frames'])
    if abs(n/float(fps)-timeline['duration'])>.05:raise ValueError('时间轴不一致')
    portrait=v['height']>v['width']
    w,h=(1080,1920) if portrait else (1920,1080)
    if abs(v['width']/v['height']-w/h)>.02:raise ValueError('需另行适配构图')
    dst.mkdir(parents=True,exist_ok=False)
    unit=round(42*1.04) if portrait else 42
    cuts=[]
    for s in timeline['scenes']:
        media=s['media']
        cuts.append(dict(start=max(0,round(s['start']*float(fps))),end=min(n,round(s['end']*float(fps))),
            text=s['text'],focus=s['focus'],source=media['id'] if media else None,
            layout=('host' if not media else ('stack-or-full' if portrait else 'split-or-full'))))
    if any(c['start']>=c['end'] for c in cuts):raise ValueError('存在小于一帧的镜头，先重新分句')
    data=dict(width=w,height=h,fps=float(fps),frames=n,orientation='vertical' if portrait else 'landscape',rail=unit,
       content_safe=[72,160,995,1650] if portrait else [75,104,1845,980],
       transition_checks=sorted(set(f for c in cuts for k in (c['start'],c['end']) for f in (k-1,k,k+1) if 0<=f<n)),
       scenes=cuts,gaps=timeline['missing'],audio='host.mp4 only',host_hash=timeline['host_hash'])
    save(dst/'layout.json',data)
    shutil.copyfile(job/'edit/captions.srt',dst/'captions.srt')
    print(data['orientation'],w,h,n,'frames',float(fps),'fps, missing:',len(data['gaps']))
    return data
if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('job',type=Path);cli.add_argument('dst',type=Path)
    opt=cli.parse_args();stage(opt.job,opt.dst)

