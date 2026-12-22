"""Private loopback dashboard. Use an authenticated HTTPS reverse proxy for remote access."""
import argparse, base64, hmac, html, json, os, re, secrets, shutil
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from pipeline import connect
from insights import summary
from datetime import datetime
from zoneinfo import ZoneInfo
from review import CRITERIA, submit

CSS='''body{background:#101215;color:#ecedf0;font:15px system-ui;margin:0;padding:24px;max-width:1050px;margin:auto}h1{font-size:28px}h2{font-size:18px}small{color:#a6a8b1}article,section{background:#191c21;padding:18px;margin:14px 0;border:1px solid #30343a;border-radius:12px}button,a{color:#ecedf0}button{background:#2d323b;padding:10px 15px;border:1px solid #505663;border-radius:7px;cursor:pointer}video{width:100%;max-width:260px;max-height:380px;background:#000}form{display:inline-block;margin:4px}pre{white-space:pre-wrap;overflow-wrap:anywhere}a{margin:8px}strong{color:#c4d5fa}details{margin:12px 0}'''

CSS += '''body{background:#101716;color:#f2f4ee;max-width:1140px}h1{letter-spacing:-1.5px;font-size:34px}section,article{background:#182220;border-color:#30433e}article{display:flow-root}strong,a,summary{color:#99e1c5}button,select,textarea{background:#22352f;color:#e0f6ed;padding:10px;border:1px solid #4e7166;border-radius:6px}button:hover{background:#376554}summary{cursor:pointer}video{max-height:510px;max-width:286px;border-radius:9px}select{float:right;margin-left:8px}label{display:block;min-height:38px}textarea{width:94%;display:block;margin-top:8px}article form{max-width:560px}nav{display:flex;flex-wrap:wrap;gap:8px}nav a{margin:0;background:#213632;padding:9px 14px;border-radius:20px;text-decoration:none}small{color:#b6c9c0}article h2{font-weight:500;line-height:1.45}details{clear:both}@media(min-width:820px){video{float:left;margin:0 32px 18px 0}}@media(max-width:819px){body{padding:12px}article{padding:14px}video{display:block;margin:auto}form{max-width:100%}}'''
def esc(x): return html.escape(str(x),quote=True)
def create_server(root,port,password):
    if len(password)<16: raise ValueError('Dashboard password must have at least 16 characters')
    root=root.resolve(); csrf=secrets.token_urlsafe(32)
    expected='Basic '+base64.b64encode(('admin:'+password).encode()).decode()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def auth(self):
            if hmac.compare_digest(self.headers.get('Authorization',''),expected): return True
            self.send_response(401); self.send_header('WWW-Authenticate','Basic realm="AutoReel"'); self.send_header('Content-Length','0'); self.end_headers(); return False
        def respond(self,status,body=b'',content='text/plain; charset=utf-8'):
            self.send_response(status); self.send_header('Content-Type',content); self.send_header('Content-Length',str(len(body))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY'); self.send_header('Referrer-Policy','no-referrer'); self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; media-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"); self.end_headers(); self.wfile.write(body)
        def button(self,action,label,ident=''):
            return f'<form method="post" action="/action"><input type="hidden" name="csrf" value="{csrf}"><input type="hidden" name="action" value="{action}"><input type="hidden" name="id" value="{ident}"><button>{label}</button></form>'
        def do_GET(self):
            if not self.auth(): return
            path=urlsplit(self.path).path
            match=re.fullmatch(r'/video/([a-f0-9]{24})',path)
            if match:
                db=connect(root); row=db.execute('SELECT state FROM jobs WHERE id=?',(match[1],)).fetchone(); db.close()
                file=root/(match[1]+'.mp4')
                if not row or row[0] not in ('review','approved','rejected') or not file.is_file(): return self.respond(404)
                size=file.stat().st_size; start,end=0,size-1; status=200
                if self.headers.get('Range'):
                    m=re.fullmatch(r'bytes=(\d+)-(\d*)',self.headers['Range'])
                    if not m: return self.respond(416)
                    start=int(m[1]); end=min(int(m[2]),size-1) if m[2] else size-1
                    if start>end or start>=size: return self.respond(416)
                    status=206
                self.send_response(status); self.send_header('Content-Type','video/mp4'); self.send_header('Accept-Ranges','bytes'); self.send_header('Content-Length',str(end-start+1)); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff')
                if status==206: self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
                self.end_headers()
                try:
                    with file.open('rb') as f:
                        f.seek(start); remaining=end-start+1
                        while remaining:
                            chunk=f.read(min(65536,remaining))
                            if not chunk: break
                            self.wfile.write(chunk); remaining-=len(chunk)
                except (BrokenPipeError,ConnectionResetError): pass
                return
            if path!='/': return self.respond(404)
            db=connect(root); counts=dict(db.execute('SELECT state,count(*) FROM jobs GROUP BY state').fetchall()); paused=db.execute("SELECT value FROM settings WHERE key='paused'").fetchone(); insights=summary(db)
            view=parse_qs(urlsplit(self.path).query).get('state',[''])[0]
            jobs=db.execute("SELECT * FROM jobs WHERE ?='' OR state=? ORDER BY created DESC LIMIT 100",(view,view)).fetchall()
            db.close()
            free=shutil.disk_usage(root).free/1024**3
            page=f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>AutoReel AI</title><style>{CSS}</style><h1>AutoReel AI</h1><small>Private production dashboard • Latest 100 jobs</small><section><strong>{"Paused" if paused and paused[0]=="1" else "Enabled"}</strong> • {free:.1f} GiB free<br>{esc(" | ".join(f"{k}: {v}" for k,v in counts.items()))}<br>{self.button("pause","Pause generation")}{self.button("resume","Resume generation")}<p><small>Pause stops new jobs, not an active render. Publishing is not connected.</small></p></section>'
            page+='<nav><a href="/">All drafts</a>'+''.join(f'<a href="/?state={esc(k)}">{esc(k.title())} · {v}</a>' for k,v in counts.items())+'</nav>'
            page+='<details><summary>Performance by observation window</summary>'
            if not insights: page+='<p>No account exports imported.</p>'
            for platform,account,hours,style,total,views,rate in insights:
                page+=f'<p>{esc(platform)} / {esc(account)} · {hours}h · {esc(style)} · {total} posts · {views if views is not None else "—"} views · {rate if rate is not None else "—"} shares per 1,000 views</p>'
            page+='</details>'
            if not jobs: page+='<section>No drafts in this view.</section>'
            for j in jobs:
                stamp=datetime.fromtimestamp(j['created'],ZoneInfo('Asia/Karachi')).strftime('%d %b %Y · %H:%M PKT')
                ident=j['id']; state=j['state']; page+=f'<article><h2>{esc(j["quote"])}</h2><small>{esc(state)} • {esc(j["style"])} • {stamp} • {j["duration"]}s • attempts {j["attempts"]}</small>'
                if j['error']: page+=f'<p>{esc(j["error"])}</p>'
                if state in ('review','approved','rejected') and (root/(ident+'.mp4')).is_file():
                    page+=f'<p><video controls preload="none" src="/video/{ident}"></video></p><a href="/video/{ident}" download="{ident}.mp4">Download MP4</a>'
                    if state=='review':
                        fields=''.join(f'<p><label>{esc(label)} <select name="{key}" required><option value="">Rate…</option><option value="0">0 — Fail</option><option value="1">1 — Improve</option><option value="2">2 — Pass</option></select></label></p>' for key,label in CRITERIA.items())
                        page+=f'<form method="post" action="/action"><input type="hidden" name="csrf" value="{csrf}"><input type="hidden" name="action" value="review"><input type="hidden" name="id" value="{ident}">{fields}<p><label>Review notes <textarea name="notes" maxlength="1000"></textarea></label></p><button>Submit creative review</button></form>'
                    if j['metadata']:
                        meta=json.loads(j['metadata']); page+='<details><summary>Captions, credits and QA</summary><pre>'+esc(json.dumps(meta,ensure_ascii=False,indent=2))+'</pre></details>'
                page+='</article>'
            self.respond(200,(page+'</html>').encode(),'text/html; charset=utf-8')
        def do_POST(self):
            if not self.auth(): return
            if urlsplit(self.path).path!='/action': return self.respond(404)
            try: size=int(self.headers.get('Content-Length','0'))
            except ValueError: return self.respond(400)
            if not 0<size<=4096: return self.respond(400)
            data=parse_qs(self.rfile.read(size).decode('utf-8',errors='replace')); action=data.get('action',[''])[0]; ident=data.get('id',[''])[0]
            if not hmac.compare_digest(data.get('csrf',[''])[0],csrf): return self.respond(403)
            db=connect(root)
            try:
                if action=='review':
                    try: submit(db,root,ident,{k:int(data.get(k,[''])[0]) for k in CRITERIA},data.get('notes',[''])[0])
                    except ValueError as error: return self.respond(400,str(error).encode())
                else:
                    with db:
                        if action in ('pause','resume'): db.execute("INSERT OR REPLACE INTO settings VALUES('paused',?)",('1' if action=='pause' else '0',))
                        else: return self.respond(400)
            finally: db.close()
            self.send_response(303); self.send_header('Location','/'); self.send_header('Content-Length','0'); self.end_headers()
    return ThreadingHTTPServer(('127.0.0.1',port),Handler)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--root',type=Path,default=Path('state')); p.add_argument('--port',type=int,default=9088); a=p.parse_args()
    create_server(a.root,a.port,os.environ.get('AUTOREEL_DASHBOARD_PASSWORD','')).serve_forever()
