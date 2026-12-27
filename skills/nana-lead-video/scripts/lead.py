"""Industry planning -> verified Chanjing timeline -> open-source asset search and cutaway scheduling."""
import argparse,json,re,sys,subprocess,math,hashlib
from pathlib import Path
from upstream import use
# Planning a script needs only Python; the editing helpers are used in prepare.
if not (__name__ == '__main__' and sys.argv[1:2] == ['plan']):
    use('src3')
    from auto_broll import schedule_broll
    from media_library import score_media_candidate
    from import_capcut_subtitles import parse_srt
    from subtitle_pack import SourceClip,build_cues,write_srt
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,data):
    with p.open('x',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False,indent=2)
def norm(x):return re.sub(r'[\W_]','',x).lower()
def fingerprint(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def info(p):
    return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(p)]))
def identify(txt,chosen=None):
    styles=read(Path(__file__).resolve().parents[1]/'references/styles.json')
    scores={k:sum(len(t) for t in v['signals'] if t in txt) for k,v in styles.items()}
    top=max(scores,key=scores.get)
    key=chosen or (top if scores[top] and list(scores.values()).count(scores[top])==1 else '通用')
    return key,styles[key]
def visual_text(text):
    # A quoted response keyword is not an object shown on screen.
    return re.sub(r'(?:评论区|评论里|私信)(?:给我|请|里)?(?:回复|打出|打|扣|留(?:下)?|输入|发送|发)?[ ：:]*[「“"『][^」”"』]{1,18}[」”"』]', '', text)
def plan(job,cfg):
    txt=(job/'script.txt').read_text(encoding='utf-8-sig').strip()
    if not txt:raise ValueError('空稿')
    key,style=identify(txt,cfg.get('industry'))
    if cfg.get('style'):style={**style,**cfg['style']}
    shots=[]
    for line in re.split(r'(?<=[。？！；!?])|\n+',txt):
        if not line.strip():continue
        targets=[x for x in style['targets'] if x in visual_text(line)]
        cta=re.search('咨询|预约|评论区|关注|到店|私信|领取|下单',line)
        purpose='转化' if cta else ('证据' if targets else ('开场' if not shots else '讲述'))
        shots.append(dict(text=line,purpose=purpose,needs=[style['targets'][x] for x in targets],emphasis=targets[:1]))
    flags=re.findall('根治|包治|保证治愈|百分百|零风险|替代药物|无副作用|逆转糖尿病|降血糖|治疗|治愈|保证见效',txt) if key in ('大健康','医疗科普') else []
    return dict(industry=key,style=style,storyboard=shots,review_terms=flags,fixture=bool(cfg.get('fixture')))
def ranked(seg,items,style,industry,override):
    # A product claim cannot be satisfied by a stock image, a different SKU or an unreviewed clip.
    explicit=override.get('asset')
    targets=[word for word in style['targets'] if word in visual_text(seg['text'])]
    required=override.get('kind') or ('product' if any(x in visual_text(seg['text']) for x in style['product_words']) else None)
    options=[]
    for item in items:
        if not item.get('rights') or not item.get('source') or item.get('reviewed') is not True:continue
        if item.get('industry')!=industry:continue
        if required and item['kind']!=required:continue
        if item['kind']=='product' and (item.get('origin')!='client' or not item.get('sku')):continue
        if explicit and item['id']!=explicit:continue
        hits=[tag for tag in item['tags'] if tag and tag in visual_text(seg['text'])]
        if not explicit and not hits:continue
        q=' '.join(hits+targets) if hits else ' '.join(item['tags'])
        candidate=dict(item,category='broll',type='video' if item['path'].lower().endswith(('.mov','.mp4')) else 'image')
        score,reasons=score_media_candidate(candidate,q,target_duration=seg['end']-seg['start'])
        options.append((score+sum(len(tag) for tag in hits),item,reasons))
    if not options:
        if explicit:raise ValueError('指定镜头缺失、未核实或与行业/产品不符：'+str(explicit))
        return None,required,targets,[]
    _,pick,reasons=max(options,key=lambda x:x[0])
    return pick,required,targets,reasons

def prepare(job,cfg):
    p=plan(job,cfg)
    host=job/'host.mp4';srt=job/'host.srt';text=(job/'script.txt').read_text(encoding='utf-8-sig')
    tracks=info(host)['streams']
    v=next(t for t in tracks if t['codec_type']=='video')
    if not any(t['codec_type']=='audio' for t in tracks):raise ValueError('缺少口播音轨')
    duration=float(v['duration']);w,h=v['width'],v['height']
    if min(abs(w/h-z) for z in (16/9,9/16))>.02:raise ValueError('底片须为横版或竖版')
    chunks=parse_srt(str(srt))
    if not chunks or norm(''.join(x.text for x in chunks))!=norm(text):raise ValueError('字幕与原稿不符，请按真实发音核对，不自动改写')
    if any(x.start<0 or x.end<=x.start or x.end>duration+.12 or (i and chunks[i-1].end>x.start+.002) for i,x in enumerate(chunks)):raise ValueError('请核对时间轴')
    segs=[]
    splits=cfg.get('splits',{})
    if set(splits)-{str(c.id) for c in chunks}:raise ValueError('拆分编号不存在')
    for c in chunks:
        parts=splits.get(str(c.id))
        if not parts:
            segs.append(dict(id=c.id,start=c.start,end=c.end,text=c.text))
            continue
        if ''.join(r['text'] for r in parts)!=c.text:raise ValueError('拆分必须保留原句全文')
        start=c.start
        for i,r in enumerate(parts,1):
            end=float(r['end']) if i<len(parts) else c.end
            if not r['text'].strip() or not start<end<=c.end:raise ValueError('请核实真实发音切点')
            segs.append(dict(id=f'{c.id}.{i}',start=start,end=end,text=r['text']))
            start=end
    lib=cfg.get('library',[])
    items=[i for i in lib if i.get('kind')!='product' or (cfg.get('sku') and cfg['sku']==i.get('sku'))]
    if len(set(i['id'] for i in items))!=len(items):raise ValueError('重复素材ID')
    style=p['style'];scenes=[];missing=[];last=-100
    pace=style['pace']
    auto={c.start:c for c in schedule_broll({'segments':segs},max_single_shot_seconds=pace,available_assets=items)}
    overrides=cfg.get('shots',{})
    if set(overrides)-{str(c['id']) for c in segs}:raise ValueError('镜头编号不存在')
    for s in segs:
        o=overrides.get(str(s['id']),{})
        asset,req,words,why=ranked(s,items,style,p['industry'],o)
        beat=auto.get(s['start'])
        focus=o.get('focus',next(iter(words),''))
        if focus and focus not in s['text']:raise ValueError('强调词应来自对应原句：'+focus)
        layout='host';media=None
        if asset and (beat or req or any(w in asset['tags'] for w in words) or o.get('asset') or s['start']-last>=pace):
            path=Path(asset['path'])
            if not path.is_absolute() or not path.is_file():raise ValueError('缺素材 '+str(path))
            layout=o.get('layout',style['layout'])
            if layout not in ['host','detail','cutaway','split','inset']:raise ValueError(layout)
            if layout!='host':
                media={**asset,'reason':why,'offset':float(o.get('offset',asset.get('offset',0)))}
                if media['offset']<0:raise ValueError('负偏移')
                if path.suffix.lower() in ('.mp4','.mov','.mkv','.webm'):
                    if float(info(path)['format']['duration'])+.04<media['offset']+s['end']-s['start']:raise ValueError('实拍长度不足 '+str(path))
                last=s['end']
        uncovered=[x for x in words if not media or x not in media['tags']]
        if uncovered or (req and not media):
            missing.append(dict(cue=s['id'],text=s['text'],need=[style['targets'][x] for x in uncovered] or [req]))
        box=o.get('box')
        if box is not None and (not media or layout!='detail' or len(box)!=4 or not all(0<=x<=1 for x in box) or box[0]>=box[2] or box[1]>=box[3]):raise ValueError('标注框须在已核实特写内')
        scenes.append(dict(**s,focus=focus,media=media,layout=layout,box=box,beat=beat.reason if beat else None))
    out=job/'edit';out.mkdir(exist_ok=False)
    cues=build_cues([SourceClip(str(x['id']),x['start'],x['end'],x['text']) for x in segs],mode='source',max_chars=16 if h>w else 23)
    write_srt(cues,str(out/'captions.srt'))
    save(out/'timeline.json',dict(**p,host_hash=fingerprint(host),duration=duration,width=w,height=h,scenes=scenes,missing=missing))
    print(p['industry'],len(scenes),'句，已选',sum(bool(x['media']) for x in scenes),'个插镜，缺素材',len(missing),'项')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['plan','prepare'])
    parser.add_argument('job',type=Path)
    a=parser.parse_args();job=a.job.resolve()
    cfg=read(job/'brief.json') if (job/'brief.json').exists() else {}
    if a.mode=='plan':
        d=plan(job,cfg);save(job/'direction.json',d);print(d['industry'],len(d['storyboard']),'句，需复核：',d['review_terms'])
    else:prepare(job,cfg)
