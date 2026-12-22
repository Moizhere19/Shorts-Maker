"""Persistent local generation queue. Never publishes automatically."""
import argparse, datetime, difflib, os, hashlib, json, re, shutil, sqlite3, subprocess, tempfile, time
from pathlib import Path
from review import digest
from production import STYLES, render, verify, source_info
from creative import THEMES, plan, select_asset

SCHEMA='''CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, quote TEXT NOT NULL, normalized TEXT UNIQUE NOT NULL, style TEXT NOT NULL, duration INTEGER NOT NULL, state TEXT NOT NULL DEFAULT 'queued', attempts INTEGER NOT NULL DEFAULT 0, next_run REAL NOT NULL DEFAULT 0, error TEXT, metadata TEXT, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS days(day TEXT PRIMARY KEY);'''

def norm(text): return ' '.join(re.findall(r'\w+',text.casefold()))
def connect(root):
    root.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(root/'queue.sqlite3',timeout=20)
    db.row_factory=sqlite3.Row
    db.execute('PRAGMA journal_mode=WAL'); db.executescript(SCHEMA)
    return db

def enqueue(db,quotes,count,duration=None,daily=None):
    if not 1<=count<=10 or (duration is not None and not 5<=duration<=30): raise ValueError('Invalid count or duration')
    with db:
        db.execute('BEGIN IMMEDIATE')
        if daily and db.execute('SELECT 1 FROM days WHERE day=?',(daily,)).fetchone(): return []
        history=[r[0] for r in db.execute('SELECT normalized FROM jobs')]
        added=[]
        for quote in quotes:
            try: brief=plan(quote.strip(),duration)
            except ValueError: continue
            q=brief['quote']; key=norm(q)
            if any(difflib.SequenceMatcher(None,key,old).ratio()>=.87 for old in history): continue
            ident=hashlib.sha256(key.encode()).hexdigest()[:24]
            db.execute('INSERT INTO jobs(id,quote,normalized,style,duration,created) VALUES(?,?,?,?,?,?)',(ident,q,key,brief['style'],brief['duration'],time.time()))
            history.append(key); added.append(ident)
            if len(added)==count: break
        if daily and added: db.execute('INSERT INTO days VALUES(?)',(daily,))
        return added

def assets(manifest,kind):
    result=[]
    for item in json.loads(manifest.read_text(encoding='utf-8')).get(kind,[]):
        if item.get('approved') is not True or not all(item.get(k) for k in ('file','source','license')): continue
        path=(manifest.parent/item['file']).resolve()
        if path.is_file(): result.append((path,item))
    return result

def eligible(items,duration,kind):
    approved=[]
    for path,meta in items:
        try:
            length=source_info(path,kind)
            start=float(meta.get('start_seconds',0))
            if 0<=start<=max(0,length-duration)+.04 and length+.04>=duration: approved.append((path,meta))
        except (ValueError,TypeError,OSError,KeyError,RuntimeError,subprocess.SubprocessError): pass # invalid media is excluded
    return approved

def run(root,manifest,limit=3,brand='',remote=False):
    root=root.resolve(); root.mkdir(parents=True,exist_ok=True)
    with (root/'worker.lock').open('a') as lock:
        if os.name == 'nt':
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        db=connect(root)
        with db:
            db.execute("UPDATE jobs SET state=CASE WHEN attempts>=3 THEN 'failed' ELSE 'queued' END,error='Interrupted worker recovered' WHERE state='rendering'")
        music=assets(manifest,'music'); videos=assets(manifest,'videos')
        if not music or (not remote and not videos): raise ValueError('Configure approved media before running the worker')
        if remote:

            if not os.environ.get('PEXELS_API_KEY'): raise ValueError('PEXELS_API_KEY missing')
        history=[json.loads(r[0]) for r in db.execute('SELECT metadata FROM jobs WHERE metadata IS NOT NULL ORDER BY created,id')]
        for _ in range(limit):
            if db.execute("SELECT 1 FROM settings WHERE key='paused' AND value='1'").fetchone(): break
            if sum(f.stat().st_size for f in root.glob("*.mp4")) >= int(os.environ.get("AUTOREEL_MAX_OUTPUT_MIB","2048"))*1024*1024: raise RuntimeError("Output storage cap reached")
            if shutil.disk_usage(root).free<512*1024*1024: raise RuntimeError('Less than 512 MiB free; paused generation')
            with db:
                job=db.execute("SELECT * FROM jobs WHERE state='queued' AND next_run<=? AND attempts<3 ORDER BY created,id LIMIT 1",(time.time(),)).fetchone()
                if not job: break
                db.execute("UPDATE jobs SET state='rendering',attempts=attempts+1 WHERE id=?",(job['id'],))
            output=root/(job['id']+'.mp4')
            try:
                with tempfile.TemporaryDirectory(dir=root,prefix='render-') as d:
                    tmp=Path(d); temp=tmp/'reel.mp4'
                    brief=plan(job['quote'],job['duration'],next((theme for theme,item in THEMES.items() if item[1]==job['style']),None))
                    audio,am=select_asset(eligible(music,brief['duration'],'audio'),brief,[m['music']['source'] for m in history],'music')
                    if remote:
                        from batch import pexels
                        key=os.environ.get('PEXELS_API_KEY')
                        if not key: raise ValueError('PEXELS_API_KEY missing')
                        video,vm=pexels(key,tmp,{str(m['video'].get('id')) for m in history},query=brief['query'],min_duration=brief['duration'])
                    else:
                        video,vm=select_asset(eligible(videos,brief['duration'],'video'),brief,[m['video']['source'] for m in history],'video')
                    brief['framing']=vm.get('framing',{})
                    layout=render(video,audio,job['quote'],brief['style'],temp,brief['duration'],brand,brief,
                                  float(vm['start_seconds']) if 'start_seconds' in vm else None,float(am.get('start_seconds',0)))
                    qa=verify(temp,brief['duration'])
                    qa['sha256']=digest(temp)
                    credit=f"Footage: {vm.get('creator') or vm['source']} — {vm['source']}\nMusic: {am.get('credit') or am['source']}"
                    credit+=f"\nVideo license: {vm.get('license','see original')}. Trimmed, cropped, graded and captioned.\nAudio license: {am['license']}. Excerpt normalized and faded."
                    if remote: credit+='\nProvided by Pexels: https://www.pexels.com/'
                    meta={'video':vm,'music':am,'layout':layout,'qa':qa,'creative':brief,'captions':{'instagram':job['quote']+'\n#DeepThoughts #LifeLessons\n'+credit,'facebook':job['quote']+'\n'+credit,'youtube':job['quote']+'\n#Shorts\n'+credit}}
                    temp.replace(output)
                    with db: db.execute("UPDATE jobs SET state='review',metadata=?,style=?,duration=?,error=NULL WHERE id=?",(json.dumps(meta),brief['style'],brief['duration'],job['id']))
                    history.append(meta); print('Review:',job['id'],flush=True)
            except Exception as error:
                with db: db.execute("UPDATE jobs SET state=CASE WHEN attempts>=3 THEN 'failed' ELSE 'queued' END,next_run=?,error=? WHERE id=?",(time.time()+300,str(error)[:500],job['id']))
                print('Failed:',job['id'],type(error).__name__,flush=True)
        db.close()

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--root',type=Path,default=Path('state'))
    sub=p.add_subparsers(dest='cmd',required=True)
    q=sub.add_parser('enqueue'); q.add_argument('--quotes',required=True,type=Path); q.add_argument('--count',type=int,default=3); q.add_argument('--duration',type=int,default=None); q.add_argument('--daily',action='store_true')
    r=sub.add_parser('run'); r.add_argument('--media',type=Path,required=True); r.add_argument('--limit',type=int,default=3,choices=range(1,11)); r.add_argument('--brand',default=''); r.add_argument('--pexels',action='store_true')
    sub.add_parser('list'); sub.add_parser('pause'); sub.add_parser('resume')
    sub.add_parser('reject').add_argument('id')
    a=p.parse_args(); db=connect(a.root)
    if a.cmd=='enqueue': print(json.dumps(enqueue(db,a.quotes.read_text(encoding='utf-8').splitlines(),a.count,a.duration,datetime.date.today().isoformat() if a.daily else None)))
    elif a.cmd=='run': db.close(); run(a.root,a.media,a.limit,a.brand,a.pexels); return
    elif a.cmd=='list': print(json.dumps([dict(r) for r in db.execute('SELECT id,quote,style,state,attempts,error FROM jobs ORDER BY created DESC')],indent=2))
    elif a.cmd in ('pause','resume'):
        with db: db.execute("INSERT OR REPLACE INTO settings VALUES('paused',?)",('1' if a.cmd=='pause' else '0',))
    else:
        with db:
            r=db.execute("UPDATE jobs SET state=? WHERE id=? AND state='review'",('rejected',a.id))
            if r.rowcount!=1: p.error('Job not in review state')
    db.close()
if __name__=='__main__': main()
