"""No credentials, no HTTP and no portrait. Use a dedicated RENDER_TEMP_DIR."""
import os, sys, tempfile, subprocess
from pathlib import Path
from unittest.mock import patch
import chan,lead
from chan import save,read
here=Path(__file__).parent
def fails(fn):
    try:fn()
    except (ValueError,FileExistsError):return
    raise AssertionError('missing guard')
def ff(*args):
    subprocess.run(['ffmpeg','-nostdin','-v','error','-n',*map(str,args)],check=True)
def jobtest():
    base=Path(tempfile.mkdtemp(dir=os.environ['RENDER_TEMP_DIR'],prefix='verify-'))
    print(base,flush=True)
    for i,(industry,words,shape) in enumerate([('大健康',['早餐，','先看配料表。'],'360x640'),('家装',['装修时，','这里是玄关。'],'640x360')]):
        j=base/str(i);j.mkdir()
        (j/'script.txt').write_text(''.join(words),encoding='utf8')
        profile=dict(person_id='TEST-only',voice_id='TEST-voice',person_kind='custom',model=0,source=1,audio_source=1,ratio='9:16' if not i else '16:9')
        save(j/'profile.json',profile)
        draft=chan.draft(j);save(j/'draft.json',draft)
        with patch.object(chan,'story',return_value='另一条未批准的文稿'):
            fails(lambda:chan.submit(j,draft['review_id'],100,True,lambda:None))
        req=draft['request']
        assert req['audio']['type']=='tts' and req['audio']['tts']['audio_man']=='TEST-voice'
        assert req['source']==req['audio_source']==1 and not req['subtitle_config']['show'] and not req['hide_subtitle']
        assert chan.payload('测试',{**profile,'source':0,'person_kind':'public','figure_type':'sit_body'})['person']['figure_type']=='sit_body'
        fails(lambda:chan.submit(j,'wrong',100,True))
        fails(lambda:chan.submit(j,draft['review_id'],1,True))
        fails(lambda:chan.submit(j,draft['review_id'],100,False))
        class Fake:
            def call(self,route,body=None,params=None):
                if route=='user_duration':return {'resi_total_bean':100}
                if route=='create_video':return 'FAKE'
                if route=='video':return {'status':30,'video_url':'https://res.chanjing.cc/test.mp4','subtitle_data_url':'https://res.chanjing.cc/test.json'}
                return {'list':[dict(id='ok',status=2),dict(id='fail',status=4)]}
        assert len(chan.catalog(Fake(),'custom-voice',1,1)['available'])==1
        with patch.object(Fake,'call',return_value={'resi_total_bean':0}):
            fails(lambda:chan.submit(j,draft['review_id'],100,True,Fake))
        chan.submit(j,draft['review_id'],100,True,Fake)
        fails(lambda:chan.submit(j,draft['review_id'],100,True,Fake))
        def fakefile(url,out):
            if out.suffix=='.mp4':
                ff('-f','lavfi','-i',f'color=c=0xC4BAA0:s={shape}:r=25:d=2','-f','lavfi','-i','sine=frequency=310:duration=2','-c:a','aac','-c:v','libx264',out)
            else:save(out,[dict(min_time=k*1000,max_time=(k+1)*1000,subtitles=w) for k,w in enumerate(words)])
        with patch.object(chan,'download',fakefile):chan.status(j,True,Fake)
        sample=j/'fixture.mp4'
        ff('-f','lavfi','-i','testsrc2=size=640x360:rate=25:duration=1.2','-c:v','libx264',sample)
        tag='玄关' if i else '配料表'
        item=dict(path=str(sample),id='own',industry=industry,kind='scene' if i else 'product',tags=[tag],reviewed=True,source='synthetic QA',rights='test only',origin='client',sku='fixture')
        c=dict(fixture=True,sku='fixture',library=[{**item,'sku':'other','id':'wrong','industry':'其他'},item],shots={} if i else {'2':{'box':[.1,.3,.85,.6]}})
        assert lead.plan(j,c)['industry']==industry
        if not i:
            assert lead.ranked({'text':'配料表','start':0,'end':1},[{**item,'origin':'stock'}],lead.plan(j,c)['style'],industry,{})[0] is None
        lead.prepare(j,c)
        tl=read(j/'edit/timeline.json')
        assert tl['scenes'][1]['media']['id']=='own' and tl['scenes'][1]['layout']==('cutaway' if i else 'detail')
        stage=j/'tmp'
        stage.mkdir()
        subprocess.run([sys.executable,here/'offline.py',j,j/'out.mp4'],check=True,
                       env={**os.environ,'RENDER_TEMP_DIR':str(stage)})
        v=lead.info(j/'out.mp4')
        assert abs(float(v['format']['duration'])-2)<.1
        ff('-ss','1.7','-i',j/'out.mp4','-frames:v','1','-vf','scale=iw/3:ih/3',j/'check.jpg')
    print('PASS: official payload, offline mock submission/fetch, guards, separate vertical and horizontal edits')
if __name__=='__main__':
    with patch('requests.request',side_effect=AssertionError('no API')),patch('requests.get',side_effect=AssertionError('no HTTP')):
        import requests,json
        hits=[]
        def mock_http(method,url,**kw):
            hits.append(url.split('/')[-1])
            assert url.startswith('https://open-api.chanjing.cc/open/v1/')
            r=requests.Response();r.status_code=200
            if url.endswith('access_token'):
                data={'access_token':'offline-only'}
            else:
                assert kw['headers']['access_token']=='offline-only'
                data={'resi_total_bean':50}
            r._content=json.dumps({'code':0,'data':data}).encode()
            return r
        with patch.object(chan,'credentials',return_value=chan.SessionAuth('offline-id','offline-secret')),patch('requests.request',side_effect=mock_http):
            assert chan.API().call('user_duration')['resi_total_bean']==50
            assert hits==['access_token','user_duration']
        jobtest()
