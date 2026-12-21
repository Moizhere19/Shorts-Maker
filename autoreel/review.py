"""Human creative review, bound to the exact reviewed MP4 bytes."""
import argparse, hashlib, json, re, time
from pathlib import Path

CRITERIA = {
    'writing':'Specific, relatable text; no generic filler',
    'footage':'Actual footage suits the thought and framing',
    'audio':'Music fits the emotion; pleasant at normal volume',
    'readability':'Readable on a phone with actual platform UI',
    'editing':'Natural timing; no awkward loops or stutter',
    'originality':'Meaningful original creative contribution',
    'rights':'Footage, music and text rights personally verified',
}

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else _digest(f)

def _digest(f):
    h=hashlib.sha256()
    for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()

def ensure(db):
    db.execute('CREATE TABLE IF NOT EXISTS reviews(job_id TEXT PRIMARY KEY, file_sha256 TEXT NOT NULL, scores TEXT NOT NULL, notes TEXT NOT NULL, passed INTEGER NOT NULL, reviewed REAL NOT NULL)')

def submit(db,root,ident,scores,notes=''):
    if not re.fullmatch(r'[a-f0-9]{24}',ident): raise ValueError('Invalid job id')
    if set(scores)!=set(CRITERIA) or any(type(x) is not int or x not in (0,1,2) for x in scores.values()): raise ValueError('All seven scores must be 0, 1 or 2')
    if len(notes)>1000: raise ValueError('Review notes too long')
    file=Path(root)/(ident+'.mp4')
    with db:
        db.execute('BEGIN IMMEDIATE')
        ensure(db)
        row=db.execute("SELECT state,metadata FROM jobs WHERE id=?",(ident,)).fetchone()
        if not row or row[0]!='review' or not file.is_file(): raise ValueError('Reviewable video not found')
        meta=json.loads(row[1] or '{}')
        if meta.get('qa',{}).get('decode')!='passed': raise ValueError('Technical QA incomplete')
        fingerprint=digest(file)
        if meta['qa'].get('sha256') != fingerprint:
            raise ValueError('Missing or stale QA fingerprint. Reverify the export.')
        passed=min(scores.values())>=1 and sum(scores.values())>=12 and scores['rights']==2 and scores['originality']==2
        if not passed and not notes.strip(): raise ValueError('Add a reason for rejection')
        db.execute('INSERT OR REPLACE INTO reviews VALUES(?,?,?,?,?,?)',(ident,fingerprint,json.dumps(scores),notes.strip(),int(passed),time.time()))
        db.execute("UPDATE jobs SET state=? WHERE id=?",('approved' if passed else 'rejected',ident))
    return passed

def valid_approval(db,root,ident):
    ensure(db)
    row=db.execute('SELECT r.file_sha256,r.passed,j.state FROM reviews r JOIN jobs j ON j.id=r.job_id WHERE r.job_id=?',(ident,)).fetchone()
    file=Path(root)/(ident+'.mp4')
    return bool(row and row[1]==1 and row[2]=='approved' and file.is_file() and digest(file)==row[0])

if __name__=='__main__':
    from pipeline import connect
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--root',type=Path,required=True); p.add_argument('id')
    for key,label in CRITERIA.items(): p.add_argument('--'+key,type=int,required=True,choices=(0,1,2),help=label)
    p.add_argument('--notes',default=''); a=p.parse_args(); db=connect(a.root)
    try: print('Approved' if submit(db,a.root,a.id,{k:getattr(a,k) for k in CRITERIA},a.notes) else 'Rejected')
    finally: db.close()
