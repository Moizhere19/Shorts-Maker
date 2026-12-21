"""Daily Karachi-time generation and SQLite backup; scheduling is external."""
import argparse, datetime, os, sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo
from pipeline import connect, enqueue, run

def backup(root, day):
    folder=root/'backups'; folder.mkdir(parents=True,exist_ok=True)
    dest=folder/(day+'.sqlite3'); temp=folder/(day+'.tmp')
    src=connect(root); target=sqlite3.connect(temp)
    try: src.backup(target)
    finally: target.close(); src.close()
    temp.replace(dest)
    cutoff=datetime.date.fromisoformat(day)-datetime.timedelta(days=14)
    for f in folder.glob('*.sqlite3'):
        try: date=datetime.date.fromisoformat(f.stem)
        except ValueError: continue
        if date<cutoff: f.unlink()

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',required=True,type=Path)
    p.add_argument('--quotes',required=True,type=Path)
    p.add_argument('--media',required=True,type=Path)
    p.add_argument('--count',default=3,type=int,choices=range(1,11))
    p.add_argument('--duration',default=None,type=int,choices=range(5,31))
    p.add_argument('--pexels',action='store_true')
    p.add_argument('--brand',default='')
    a=p.parse_args(); day=datetime.datetime.now(ZoneInfo('Asia/Karachi')).date().isoformat()
    db=connect(a.root)
    paused=db.execute("SELECT value FROM settings WHERE key='paused'").fetchone()
    if not paused or paused[0]!='1':
        print('Enqueued:',enqueue(db,a.quotes.read_text(encoding='utf-8').splitlines(),a.count,a.duration,day))
        db.close()
        run(a.root,a.media,a.count,a.brand,a.pexels)
    else: db.close()
    backup(a.root,day)
if __name__=='__main__': main()
