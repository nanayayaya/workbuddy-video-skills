"""Turn an SRT into a cue/asset ledger and verify a filled storyboard. Standard library + ffprobe."""
import argparse, json, re, subprocess
from pathlib import Path

def read_srt(src,limit=None):
    raw=src.read_text('utf-8-sig').strip()
    pattern=r'(\d+):(\d\d):(\d\d)[,.](\d{1,3})'
    def seconds(q):
        h,m,s,ms=q
        return int(h)*3600+int(m)*60+int(s)+int(ms)/10**len(ms)
    rows=[]
    for part in re.split(r'\n\s*\n',raw):
        lines=part.strip().splitlines()
        if lines and lines[0].strip().isdigit():lines=lines[1:]
        if len(lines)<2:raise ValueError('空字幕或错误格式 '+str(lines[:1]))
        t=re.findall(pattern,lines[0])
        if len(t)!=2 or '-->' not in lines[0]:raise ValueError(lines[0])
        a,b=map(seconds,t)
        if b<=a or (rows and a<rows[-1]['start']):raise ValueError('时间错序或倒置 '+lines[0])
        if limit is not None:
            if a>=limit:continue
            b=min(b,limit)
        text=' '.join(lines[1:]).strip()
        hints=[]
        for regex,tip in [
          (r'发布|官网|仓库|软件|工具|平台|模型|GitHub|Skill|app|产品','官方原页、发布记录或仓库'),
          (r'原帖|写信|投诉|手写|评论|微博|评价|转发|推文|公开信|报告|媒体|研究','核对原文和语境，观点注明归属'),
          (r'动画|动效|视频|短片|实测|实操|演示|点击|运行|游戏|3D|交互','需要实际动作时取得动态原件并看完整动作'),
          (r'案例|成品|作品|结果|做到|效果|生成|做出','逐类列出真实作品及使用时段'),
          (r'\d|百分|美元|人民币|成本|上涨|降低|提速|倍|更快|更省','核对主体、单位、基准、日期、币种和条件')]:
            if re.search(regex,text,re.I):hints.append(tip)
        rows.append(dict(id=len(rows)+1,start=a,end=b,text=text,check=hints or ['判断镜头要回答的问题']))
    if not rows:raise ValueError('无可用字幕')
    return rows

def check(plan):
    doc=json.loads(plan.read_text('utf-8-sig'))
    base=plan.parent
    rows=read_srt(base/doc['srt'],doc.get('limit'))
    errors=[];seen=set();ids=set();assets=doc['assets']
    if doc.get('cues')!=rows:errors.append('SRT 已改变，请重新核对字幕索引')
    def need(cond,msg):
        if not cond:errors.append(msg)
    for key,v in assets.items():
        p=base/v['file']
        need(p.is_file() and p.stat().st_size>0,key+' 文件缺失')
        need(v.get('kind') in ('page','work','clip','data','input','original'),key+' 类型不明')
        need(all(str(v.get(k,'')).strip() for k in ('source','use','rights')),key+' 缺来源、使用位置或权利说明')
        if v.get('kind')=='page':need(bool(re.match('https?://',v.get('source',''))),key+' 缺真实页面链接')
        if v.get('kind') in ('page','work') and p.is_file():
            need(p.suffix.lower() in ('.png','.jpg','.jpeg','.webp','.avif','.gif','.bmp','.tiff'),key+' 需要图片原件')
        if v.get('kind')=='clip' and p.is_file():
            cmd=['ffprobe','-v','error','-select_streams','v:0','-read_intervals','%+#10','-count_frames','-show_entries','stream=nb_read_frames','-of','json',str(p.resolve())]
            try:
                streams=json.loads(subprocess.check_output(cmd))['streams']
                need(int(streams[0]['nb_read_frames'])>1,key+' 只有静帧')
            except (KeyError,IndexError,ValueError,subprocess.CalledProcessError):errors.append(key+' 不能确认动态文件')
    last=0
    for j,s in enumerate(doc['shots'],1):
        tag=f'镜头 {j} '
        for k in ('focus','action','result','cut','layout'):
            need(str(s.get(k,'')).strip(),tag+'缺 '+k)
        a,b=s['start'],s['end']
        need(a>=0 and a<b and a>=last-.002 and b<=rows[-1]['end']+.05,tag+'时间范围异常')
        if j>1:need(a-last<.05,tag+'镜头间缺画面')
        elif a>.05:errors.append(tag+'缺少首帧')
        last=b
        for row in rows:
            if a<row['end'] and row['start']<b:ids.add(row['id'])
        refs=s['refs']
        need(set(refs)<=set(assets),tag+'未知素材编号')
        kinds={assets[k].get('kind') for k in refs if k in assets}
        need(s.get('needs'),tag+'需说明证据类型')
        for k in s['needs']:
            need(k in kinds,tag+'缺少 '+k+' 素材')
        seen.update(refs)
        if j>=3 and all(doc['shots'][q]['layout']==s['layout'] for q in (j-2,j-3)) and not s.get('continuity'):
            errors.append(tag+'连续三段同构图，改镜或注明连续动作的理由')
    need(abs(last-rows[-1]['end'])<.05,'尾句或尾帧未覆盖')
    need(len(ids)==len(rows),'有字幕未覆盖')
    need(not doc.get('gaps'),'有待核实或缺失素材，只能标记审阅版')
    print(json.dumps(dict(issues=errors,shots=len(doc['shots']),cues=len(rows),unused=sorted(set(assets)-seen)),ensure_ascii=False))
    return bool(errors)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode',choices=['seed','check'])
    ap.add_argument('file',type=Path);ap.add_argument('--end',type=float,help='hard end in seconds')
    ap.add_argument('--out',type=Path)
    a=ap.parse_args()
    if a.mode=='check':raise SystemExit(int(check(a.file)))
    if not a.out:ap.error('seed requires --out')
    data=read_srt(a.file,a.end)
    with a.out.open('x',encoding='utf8') as f:
        json.dump(dict(srt=str(a.file.resolve()),limit=a.end,cues=data,assets={},shots=[],gaps=[]),f,ensure_ascii=False,indent=2)
    print('cues',len(data),'end',data[-1]['end'])


