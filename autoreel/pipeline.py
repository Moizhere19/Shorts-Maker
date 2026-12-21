"""Persistent local generation queue. Never publishes automatically."""
import argparse, datetime, difflib, fcntl, hashlib, json, re, shutil, sqlite3, tempfile, time
from pathlib import Path
from production import STYLES, render, verify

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

def enqueue(db,quotes,count,duration=12,daily=None):
    if not 1<=count<=10 or not 5<=duration<=30: raise ValueError('Invalid count or duration')
    with db:
        db.execute('BEGIN IMMEDIATE')
        if daily and db.execute('SELECT 1 FROM days WHERE day=?',(daily,)).fetchone(): return []
        history=[r[0] for r in db.execute('SELECT normalized FROM jobs')]
        n=len(history); added=[]; styles=list(STYLES)
        for quote in quotes:
            q=quote.strip(); key=norm(q)
            if not 12<=len(q)<=180 or len(key.split())<4: continue
            if any(difflib.SequenceMatcher(None,key,old).ratio()>=.87 for old in history): continue
            ident=hashlib.sha256(key.encode()).hexdigest()[:24]
            db.execute('INSERT INTO jobs(id,quote,normalized,style,duration,created) VALUES(?,?,?,?,?,?)',(ident,q,key,styles[(n+len(added))%len(styles)],duration,time.time()))
            history.append(key); added.append(ident)
            if len(added)==count: break
        if daily and added: db.execute('INSERT INTO days VALUES(?)',(daily,))
        return added

def assets(manifest,kind):
    result=[]
    for item in json.loads(manifest.read_text()).get(kind,[]):
        if item.get('approved') is not True or not all(item.get(k) for k in ('file','source','license')): continue
        path=(manifest.parent/item['file']).resolve()
        if path.is_file(): result.append((path,item))
    return result

def choose(items,job,history,kind):
    if not items: raise ValueError(f'No approved {kind} assets')
    words=set(norm(job['quote']+' '+job['style']).split())
    def rank(entry):
        _,meta=entry
        tags=set(norm(' '.join(meta.get('tags',[]))).split())
        uses=history.count(meta['source'])
        return (uses,-len(words & tags),meta['source'])
    return min(items,key=rank)

def run(root,manifest,limit=3,brand='',remote=False):
    root=root.resolve(); root.mkdir(parents=True,exist_ok=True)
    with (root/'worker.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        db=connect(root)
        with db:
            db.execute("UPDATE jobs SET state=CASE WHEN attempts>=3 THEN 'failed' ELSE 'queued' END,error='Interrupted worker recovered' WHERE state='rendering'")
        music=assets(manifest,'music'); videos=assets(manifest,'videos')
        history=[json.loads(r[0]) for r in db.execute('SELECT metadata FROM jobs WHERE metadata IS NOT NULL')]
        for _ in range(limit):
            if db.execute("SELECT 1 FROM settings WHERE key='paused' AND value='1'").fetchone(): break
            if shutil.disk_usage(root).free<512*1024*1024: raise RuntimeError('Less than 512 MiB free; paused generation')
            with db:
                job=db.execute("SELECT * FROM jobs WHERE state='queued' AND next_run<=? AND attempts<3 ORDER BY created,id LIMIT 1",(time.time(),)).fetchone()
                if not job: break
                db.execute("UPDATE jobs SET state='rendering',attempts=attempts+1 WHERE id=?",(job['id'],))
            output=root/(job['id']+'.mp4')
            try:
                with tempfile.TemporaryDirectory(dir=root,prefix='render-') as d:
                    tmp=Path(d); temp=tmp/'reel.mp4'
                    audio,am=choose(music,job,[m['music']['source'] for m in history],'music')
                    if remote:
                        import os
                        from batch import pexels
                        key=os.environ.get('PEXELS_API_KEY')
                        if not key: raise ValueError('PEXELS_API_KEY missing')
                        video,vm=pexels(key,tmp,{str(m['video'].get('id')) for m in history})
                    else:
                        video,vm=choose(videos,job,[m['video']['source'] for m in history],'video')
                    layout=render(video,audio,job['quote'],job['style'],temp,job['duration'],brand)
                    qa=verify(temp,job['duration'])
                    credit=f"Footage: {vm.get('creator') or vm['source']} — {vm['source']}\nMusic: {am.get('credit') or am['source']}"
                    if remote: credit+='\nProvided by Pexels: https://www.pexels.com/'
                    meta={'video':vm,'music':am,'layout':layout,'qa':qa,'captions':{'instagram':job['quote']+'\n#DeepThoughts #LifeLessons\n'+credit,'facebook':job['quote']+'\n'+credit,'youtube':job['quote']+'\n#Shorts\n'+credit}}
                    temp.replace(output)
                    with db: db.execute("UPDATE jobs SET state='review',metadata=?,error=NULL WHERE id=?",(json.dumps(meta),job['id']))
                    history.append(meta); print('Review:',job['id'],flush=True)
            except Exception as error:
                with db: db.execute("UPDATE jobs SET state=CASE WHEN attempts>=3 THEN 'failed' ELSE 'queued' END,next_run=?,error=? WHERE id=?",(time.time()+300,str(error)[:500],job['id']))
                print('Failed:',job['id'],type(error).__name__,flush=True)
        db.close()

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--root',type=Path,default=Path('state'))
    sub=p.add_subparsers(dest='cmd',required=True)
    q=sub.add_parser('enqueue'); q.add_argument('--quotes',required=True,type=Path); q.add_argument('--count',type=int,default=3); q.add_argument('--duration',type=int,default=12); q.add_argument('--daily',action='store_true')
    r=sub.add_parser('run'); r.add_argument('--media',type=Path,required=True); r.add_argument('--limit',type=int,default=3,choices=range(1,11)); r.add_argument('--brand',default=''); r.add_argument('--pexels',action='store_true')
    sub.add_parser('list'); sub.add_parser('pause'); sub.add_parser('resume')
    for action in ('approve','reject'):
        sub.add_parser(action).add_argument('id')
    a=p.parse_args(); db=connect(a.root)
    if a.cmd=='enqueue': print(json.dumps(enqueue(db,a.quotes.read_text().splitlines(),a.count,a.duration,datetime.date.today().isoformat() if a.daily else None)))
    elif a.cmd=='run': db.close(); run(a.root,a.media,a.limit,a.brand,a.pexels); return
    elif a.cmd=='list': print(json.dumps([dict(r) for r in db.execute('SELECT id,quote,style,state,attempts,error FROM jobs ORDER BY created DESC')],indent=2))
    elif a.cmd in ('pause','resume'):
        with db: db.execute("INSERT OR REPLACE INTO settings VALUES('paused',?)",('1' if a.cmd=='pause' else '0',))
    else:
        with db:
            r=db.execute("UPDATE jobs SET state=? WHERE id=? AND state='review'",('approved' if a.cmd=='approve' else 'rejected',a.id))
            if r.rowcount!=1: p.error('Job not in review state')
    db.close()
if __name__=='__main__': main()
