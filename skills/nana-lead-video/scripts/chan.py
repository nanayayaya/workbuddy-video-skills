"""Chanjing only: one approved script -> one video job with native TTS. No implicit upload or retry."""
from pathlib import Path
import argparse, hashlib, json, os, re, sys, math, shutil, subprocess
from urllib.parse import urlsplit
import requests
from upstream import use
use("src0","src1","src3")
from create_task import build_body
from list_figures import build_rows
from chanjing.auth import AuthManager
from chanjing.api import ApiClient, BASE_URL
from subtitle_pack import SourceClip, build_cues, write_srt

def read(p):return json.loads(p.read_text(encoding="utf-8-sig"))
def save(p,data):
    with p.open('x',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False,indent=2)
def digest(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def story(job):return (job/'script.txt').read_text(encoding="utf-8-sig").strip()

class SessionAuth(AuthManager):
    def _load_token_cache(self):pass
    def _save_token_cache(self):pass

def read_local_vault(path):
    try:
        import win32crypt
        data=win32crypt.CryptUnprotectData(path.read_bytes(),None,None,None,1)[1]
        app,secret=data.decode("utf-8").split("\n")
        if not app or not secret:raise ValueError
        return SessionAuth(app,secret)
    except Exception:
        raise ValueError("无法读取本机加密凭据，检查当前 Windows 用户、pywin32 或重新保存") from None

def credentials():
    if os.name=="nt" and os.getenv("LOCALAPPDATA") and not os.getenv("CHANJING_APP_ID"):
        vault=Path(os.environ["LOCALAPPDATA"])/"Nana"/"Chanjing"/"access.bin"
        if vault.is_file():return read_local_vault(vault)
    # Never call the browser launcher in _auth.py and never print or persist tokens.
    if not os.getenv('CHANJING_APP_ID') and not (Path.home()/'.chanjing/config.json').exists():
        config=Path.home()/'.chanjing/credentials.json'
        if config.is_file():
            c=read(config)
            return SessionAuth(c.get('app_id'),c.get('secret_key'))
    return SessionAuth()
class API:
    def __init__(self):
        auth=credentials()
        self.client=ApiClient(auth)
        self.token=auth.get_token(self.client)
    def call(self,route,body=None,params=None):
        # Exactly one application-level attempt, including on token errors.
        r=self.client.request('POST' if body is not None else 'GET',BASE_URL+'/open/v1/'+route,
            max_retries=1,timeout=35,allow_redirects=False,headers={'access_token':self.token},json=body,params=params)
        if r.status_code!=200:raise RuntimeError('蝉镜 HTTP '+str(r.status_code))
        j=r.json()
        if j.get('code')!=0:raise RuntimeError('蝉镜业务错误 '+str(j.get('code'))+'，请到控制台核对；不自动重试。')
        return j['data']
def catalog(api,kind,source,page):
    public=kind.startswith('public')
    person=kind.endswith('person')
    if public:
        if source:raise ValueError('公共资源使用来源 0')
        data=api.call('list_common_dp' if person else 'list_common_audio',params={'page':page,'size':20})
    else:
        data=api.call('list_customised_person' if person else 'list_customised_audio',
                      {'page':page,'page_size':20,'source':source})
    items=data['list']
    if not public:items=[i for i in items if i.get('status')==2 or (i.get('status') is None and i.get('progress')==100)]
    if person:
        rows=build_rows('common' if public else 'customised',items)
        for r in rows:r.pop('preview_url',None)
    else:rows=[{k:i.get(k) for k in ('id','name','status','language')} for i in items]
    return dict(source=source,kind=kind,page=page,available=rows)
def payload(txt,p):
    if not 0<len(txt)<4000:raise ValueError('请按语义拆成非空、少于 4000 字的独立任务')
    for key in ('person_id','voice_id'):
        if not re.fullmatch(r'[A-Za-z0-9_-]+',p[key]):raise ValueError(key)
    for key in ('source','audio_source','model'):
        if type(p[key]) is not int or p[key] not in (0,1):raise ValueError(key)
    w,h={'9:16':(1080,1920),'16:9':(1920,1080)}[p['ratio']]
    speed=float(p.get('speed',1))
    if not 0.5<=speed<=2:raise ValueError('speed')
    if p['person_kind']=='public':
        if p['source'] or not p.get('figure_type'):raise ValueError('请从公共形象清单确认 figure_type')
    elif p['person_kind']!='custom' or p.get('figure_type'):raise ValueError('请核对定制形象')
    opts=argparse.Namespace(person_id=p['person_id'],figure_type=p.get('figure_type'),person_x=0,person_y=0,
        person_width=w,person_height=h,screen_width=w,screen_height=h,volume=100,language='cn',speed=speed,pitch=1,
        text=txt,audio_man=p['voice_id'],audio_file_id=None,wav_url=None,bg_color=p.get('background','#F7F5EF'),
        model=p['model'],backway=1,resolution_rate=0,add_compliance_watermark=True,compliance_watermark_position=0,
        drive_mode=None,callback=None,rgba_mode=False,bg_file_id=None,bg_src_url=None,hide_subtitle=False,subtitle='hide')
    for k in 'x y width height font_size color stroke_color stroke_width font_id asr_type'.split():
        setattr(opts,'subtitle_'+k,None)
    body=build_body(opts)
    body.update(source=p['source'],audio_source=p['audio_source'],hide_subtitle=False)
    return body
def draft(job):
    p=read(job/'profile.json');txt=story(job); body=payload(txt,p)
    seconds=math.ceil(len(re.sub(r'\s','',txt))/4.3/body['audio']['tts']['speed'])
    return {'request':body,'review_id':digest(body)[:20],'estimated_sec':seconds,
            'estimated_beans':seconds*(p['model']+1),'estimate_only':True,'calls':1}
def submit(job,review,limit,authorized,client=API):
    d=draft(job)
    if not authorized or review!=d['review_id'] or read(job/'draft.json')!=d:raise ValueError('未授权或稿件/配置有变，需要重新审阅')
    if not limit or limit<d['estimated_beans']:raise ValueError('预计用量超过批准额度')
    if (job/'attempt.json').exists() or (job/'task.json').exists():raise ValueError('已有提交记录，禁止重复提交，请查询原任务')
    api=client()
    if int(api.call('user_duration')['resi_total_bean'])<d['estimated_beans']:
        raise ValueError('蝉豆余额不足，未创建任务')
    save(job/'attempt.json',{'review_id':review,'approved_estimate_limit':limit})
    data=api.call('create_video',d['request'])
    task=data.get('id') or data.get('video_id') if isinstance(data,dict) else data
    if not isinstance(task,str) or not task:raise RuntimeError('未取得任务号，请仅核对控制台')
    save(job/'task.json',{'id':task,'review_id':review})
    print('已提交一次。用 status 查询；不得重新创建。')

def download(url,dest):
    u=urlsplit(url)
    if u.scheme!='https' or not (u.hostname or '').endswith('.chanjing.cc') or u.username:
        raise ValueError('返回的资源域名需要人工核验，停止下载')
    if dest.exists():raise FileExistsError(dest)
    with requests.get(url,timeout=(10,60),stream=True,allow_redirects=False) as r:
        if r.status_code!=200:raise RuntimeError('下载失败，请重新查详情，勿重新生成')
        from tempfile import NamedTemporaryFile
        with NamedTemporaryFile(dir=os.environ['RENDER_TEMP_DIR'],delete=False) as f:
            for block in r.iter_content(262144):f.write(block)
        Path(f.name).rename(dest)
def convert(raw,out):
    if out.exists():raise FileExistsError(out)
    clips=[SourceClip(str(i),row['min_time']/1000,row['max_time']/1000,row['subtitles']) for i,row in enumerate(raw)]
    if not clips or any(not 0<=c.start<c.end for c in clips):raise ValueError('异常时间轴')
    write_srt(build_cues(clips,mode='source',max_chars=17),str(out))
def status(job,fetch,client=API):
    task=read(job/'task.json')
    if draft(job)['review_id']!=task['review_id']:raise ValueError('项目与提交内容不同')
    data=client().call('video',params={'id':task['id']})
    print('任务状态',data['status'],'时长',data.get('duration'))
    if data['status']!=30 or not fetch:return
    for field,name in [('video_url','host.mp4'),('subtitle_data_url','timing.json')]:
        if not data.get(field):raise ValueError('缺少 '+field+'，请核实真实时间轴，勿用估时补字幕')
        if not (job/name).exists():download(data[field],job/name)
    if not (job/'host.srt').exists():convert(read(job/'timing.json'),job/'host.srt')
    if not (job/'voice.m4a').exists():
        subprocess.run(['ffmpeg','-v','error','-nostdin','-n','-i',str(job/'host.mp4'),'-vn','-c:a','aac',str(job/'voice.m4a')],check=True)
def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('action',choices=['check','balance','catalog','draft','submit','status','fetch'])
    cli.add_argument('job',type=Path,nargs='?')
    cli.add_argument('--kind',choices=['public-person','custom-person','public-voice','custom-voice'])
    cli.add_argument('--page',type=int,default=1)
    cli.add_argument('--source',type=int,choices=[0,1],default=0)
    cli.add_argument('--review');cli.add_argument('--max-estimate',type=int)
    cli.add_argument('--authorized-once',action='store_true')
    a=cli.parse_args()
    if a.action=='check':
        try:credentials()
        except ValueError:print('未找到可用的蝉镜凭据，请检查本机设置和 pywin32；仍可离线策划和测试。')
        else:print('检测到本地凭据，未联网核验。')
    elif a.action=='balance':
        print('剩余蝉豆',API().call('user_duration')['resi_total_bean'])
    elif a.action=='catalog':
        if not a.kind:cli.error('--kind required')
        print(json.dumps(catalog(API(),a.kind,a.source,a.page),ensure_ascii=False))
    elif not a.job:cli.error('missing job')
    elif a.action=='draft':
        d=draft(a.job);save(a.job/'draft.json',d)
        print('仅估算：',d['estimated_sec'],'秒，',d['estimated_beans'],'蝉豆；不含定制、重做和套餐差异。审阅号',d['review_id'])
    elif a.action=='submit':submit(a.job,a.review,a.max_estimate,a.authorized_once)
    else:status(a.job,a.action=='fetch')
if __name__=='__main__':
    try:main()
    except (requests.RequestException,ConnectionError,PermissionError,TimeoutError):
        sys.exit('认证或网络异常。若已有 attempt.json，先查平台，禁止自动重发。')
