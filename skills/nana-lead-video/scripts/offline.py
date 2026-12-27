"""Adapted from the Nana offline compositor. Real Chanjing timeline; preserve audio, never synthesize B-roll."""
import cv2, numpy as np, os, sys, subprocess, functools, math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps
from lead import read,parse_srt,fingerprint,info
from burn_subtitles import wrap_subtitle_text
cv2.setNumThreads(2)
job=Path(sys.argv[1]).resolve();dst=Path(sys.argv[2]).resolve()
stage=Path(os.environ['RENDER_TEMP_DIR']).resolve()
if (not stage.is_dir() or stage == Path(stage.anchor) or stage == job or
    dst.exists() or Path(sys.argv[2]).is_symlink() or dst.suffix.lower()!='.mp4' or
    dst.parent == stage or stage in dst.parents or dst.drive != stage.drive):
    raise ValueError('Set RENDER_TEMP_DIR to a dedicated directory. Use a new MP4 outside it on the same drive.')
p=read(job/'edit/timeline.json');host=job/'host.mp4'
if fingerprint(host)!=p['host_hash']:raise ValueError('原片变更，需重新核对时间轴')
subs=parse_srt(str(job/'edit/captions.srt'))
shots=p['scenes'];style=p['style'];ink,paper,accent=style['colors']
portrait=p['height']>p['width']
W,H=(1080,1920) if portrait else (1920,1080)
unit=min(W,H)/1080
cap=cv2.VideoCapture(str(host))
fps=cap.get(cv2.CAP_PROP_FPS);frames=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
if not 1<=fps<=100 or abs(frames/fps-p['duration'])>.05:raise ValueError('需恒定帧率底片')
if len(sys.argv)>3:frames=min(frames,round(fps*float(sys.argv[3])))
if frames<1:raise ValueError('片长无效')
@functools.lru_cache(maxsize=140)
def font(sz):return ImageFont.truetype(str(Path(os.environ.get("WINDIR", "C:/Windows"))/"Fonts"/"msyhbd.ttc"),sz)
@functools.lru_cache(maxsize=180)
def sprite(txt,sz,color,limit):
    while sz>15 and font(sz).getlength(txt)>limit:sz-=1
    f=font(sz)
    im=Image.new('RGBA',(int(f.getlength(txt))+14,int(sz*1.6)+12))
    ImageDraw.Draw(im).text((5,4),txt,font=f,fill=color,stroke_width=sz//85,stroke_fill=color,anchor='lt')
    return im.crop(im.getbbox())
def drawtxt(x,y,txt,size,color=ink,limit=800,center=False):
    if not txt:return
    art=sprite(txt,size,color,limit)
    im.paste(art,(int(x-art.width/2 if center else x),int(y)),art)
def rect(x,y,w,h,col,rad=24):
    d.rounded_rectangle((x,y,x+w,y+h),radius=rad,fill=col)

@functools.lru_cache(8)
def picture(path):
    with Image.open(path) as pic:return ImageOps.exif_transpose(pic).convert('RGB')
vid=None;current=None
def media(s,t):
    global vid,current
    a=s['media'];path=a['path']
    if Path(path).suffix.lower() not in ('.mp4','.mov','.mkv','.webm'):return picture(path)
    if current!=s['id']:
        if vid:vid.release()
        vid=cv2.VideoCapture(path);current=s['id']
    n=int((a['offset']+t)*vid.get(5)+.0001)
    if int(vid.get(1))!=n:vid.set(1,n)
    ok,pic=vid.read()
    if not ok:raise ValueError('实拍解码失败：'+a['id'])
    return Image.fromarray(cv2.cvtColor(pic,cv2.COLOR_BGR2RGB))
def fit(pic,x,y,w,h):
    thumb=ImageOps.contain(pic,(w,h),Image.Resampling.BILINEAR)
    X=x+(w-thumb.width)//2;Y=y+(h-thumb.height)//2
    im.paste(thumb,(X,Y));return X,Y,thumb.width,thumb.height
def scene(s,person,t):
    mode=s['layout'];focus=s['focus'];motion=style['animation']
    progress=min(1,max(0,t/.48));rise=1-(1-progress)**3
    if mode!='host':
        pic=media(s,t)
        if mode=='cutaway':
            # Preserve the entire asset, including any on-pack disclosures.
            rect(0,0,W,H,paper,0);fit(pic,0,0,W,H)
        elif mode=='inset':
            w,h=int(.36*W),int(.32*H);x=W-w-54;y=int(.48*H-24*rise)
            rect(x-12,y-12,w+24,h+24,paper,16);fit(pic,x,y,w,h)
        else:
            rect(0,0,W,H,paper,0)
            if portrait:
                fit(person,0,50,W,round(.41*H))
                zone=(40,round(.46*H),W-80,round(.33*H))
            else:
                fit(person,30,68,740,826);zone=(810,108,W-880,726)
            x,y,w,h=fit(pic,*zone)
            if mode=='detail' and s.get('box'):
                l,u,r,b=s['box'];X=x+l*w;Y=y+u*h
                d.rounded_rectangle((X,Y,X+(r-l)*w*rise+1,y+b*h),radius=9,outline=accent,width=8)
            elif mode=='split':rect(x,y+h+9,int(w*rise),5,accent,0)
    if focus:
        a=sprite(focus,54,ink,min(720,W-170));x=54;y=round(.704*H if mode=='host' else .788*H)
        if motion=='fade':y+=round(32*(1-rise))
        w=a.width+75;h=a.height+38
        if motion=='wipe':w=round(w*rise)
        if w>1:
            rect(x,y,w,h,paper,8 if motion=='bracket' else 20)
            if motion=='bracket':
                for z in [x,x+w-6]:rect(z,y,6,round(h*rise),accent,0)
            if motion=='underline':rect(x+32,y+h-11,round((w-60)*rise),7,accent,2)
            if motion!='wipe' or progress==1:im.paste(a,(x+35,y+16),a)
def captions(sub):
    if not sub:return
    lines=wrap_subtitle_text(sub.text,16 if portrait else 23,'zh').split('\\N')
    for j,line in enumerate(lines):
        if not line.strip():continue
        a=sprite(line,54 if portrait else 53,'white',int(W*.86))
        y=int(H*(.865 if portrait else .90))-77*(len(lines)-1-j)
        rect((W-a.width)//2-20,y-12,a.width+40,a.height+25,ink,13)
        im.paste(a,((W-a.width)//2,y),a)

dst.parent.mkdir(parents=True,exist_ok=True)
tmp=stage/('video-'+os.urandom(6).hex()+'.mp4')
audio='copy' if any(x['codec_name']=='aac' for x in info(host)['streams']) else 'aac'
cmd=['ffmpeg','-nostdin','-n','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','pipe:0','-i',str(host),'-map','0:v:0','-map','1:a:0','-t',str(frames/fps),'-c:v','libx264','-threads','6','-preset','veryfast','-crf','16','-pix_fmt','yuv420p','-c:a',audio,'-movflags','+faststart',str(tmp)]
proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
try:
    for f in range(frames):
        ok,raw=cap.read()
        if not ok:raise ValueError(f)
        T=f/fps
        person=Image.fromarray(cv2.cvtColor(cv2.resize(raw,(W,H)),cv2.COLOR_BGR2RGB))
        im=person.copy();d=ImageDraw.Draw(im)
        s=next((s for s in shots if s['start']<=T<s['end']),None)
        if s:scene(s,person,T-s['start'])
        captions(next((c for c in subs if c.start<=T<c.end),None))
        label='AI 数字人演绎' if not p.get('fixture') else '本地测试 · 非蝉镜生成'
        a=sprite(label,25,'white',500)
        rect(W-a.width-70,35,a.width+32,51,ink,12)
        im.paste(a,(W-a.width-54,46),a)
        proc.stdin.write(im.tobytes())
finally:
    proc.stdin.close();cap.release();proc.wait()
    if vid:vid.release()
if proc.returncode:raise RuntimeError('合成失败')
subprocess.run(['ffmpeg','-v','error','-nostdin','-xerror','-i',str(tmp),'-map','0:v:0','-map','0:a:0','-f','null','-'],check=True)
# Exclusive creation: even if another export finishes first, do not replace it.
import shutil
with tmp.open("rb") as src, dst.open("xb") as out:
    shutil.copyfileobj(src, out)
tmp.unlink()
print(dst,frames,'frames, full decode OK')
