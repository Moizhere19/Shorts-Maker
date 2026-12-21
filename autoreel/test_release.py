"""Regression checks for creative review and adaptive grade. Synthetic fixtures only."""
import base64, json, re, subprocess, tempfile, threading, unittest
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from pipeline import connect, enqueue
from dashboard import create_server
from production import adaptive_grade
from review import digest, CRITERIA, submit, valid_approval

class ReleaseTests(unittest.TestCase):
    def test_grade(self):
        with tempfile.TemporaryDirectory() as d:
            for color in ('0x202020','0xf0f0f0'):
                video=Path(d)/(color+'.mp4')
                subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',f'color=c={color}:s=720x1280:r=30','-t','7','-c:v','libx264','-threads','2',str(video)],check=True)
                grade,_,contrast,meta=adaptive_grade(video,0,7,'midnight')
                self.assertEqual(meta['sampled_frames'],3)
                if color=='0x202020':
                    self.assertGreater(float(grade),-.1); self.assertEqual(contrast,0)
                else: self.assertGreaterEqual(contrast,90)

    def test_review(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); db=connect(root)
            ids=enqueue(db,['I like walking home after the rain has stopped.','I used to check my phone every time it lit up. Now I leave it in the other room.','Some memories are ordinary afternoons that only became important much later.'],3)
            self.assertEqual(len(ids),3)
            # These fake byte fixtures test the review state machine, not media QA.
            for ident in ids:
                (root/(ident+'.mp4')).write_bytes(b'synthetic fixture only')
                with db: db.execute("UPDATE jobs SET state='review',metadata=? WHERE id=?",(json.dumps({'qa':{'decode':'passed','sha256':digest(root/(ident+'.mp4'))}}),ident))
            scores=dict.fromkeys(CRITERIA,2); bad=dict(scores,rights=1)
            with self.assertRaises(ValueError): submit(db,root,ids[0],bad)
            self.assertFalse(submit(db,root,ids[0],bad,'Music license unclear'))
            self.assertFalse(valid_approval(db,root,ids[0]))
            self.assertTrue(submit(db,root,ids[1],scores))
            self.assertTrue(valid_approval(db,root,ids[1]))
            (root/(ids[1]+'.mp4')).write_bytes(b'changed')
            self.assertFalse(valid_approval(db,root,ids[1]))
            candidate=root/(ids[2]+'.mp4')
            original=candidate.read_bytes()
            candidate.write_bytes(b'replaced')
            with self.assertRaisesRegex(ValueError,'fingerprint'):
                submit(db,root,ids[2],scores)
            candidate.write_bytes(original)
            server=create_server(root,0,'very-long-test-password')
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            try:
                url='http://127.0.0.1:'+str(server.server_port)
                headers={'Authorization':'Basic '+base64.b64encode(b'admin:very-long-test-password').decode()}
                def request(path='/',data=None,headers=headers):
                    try:
                        with urlopen(Request(url+path,data=data,headers=headers),timeout=3) as r: return r.status,r.read()
                    except HTTPError as e:
                        with e: return e.code,e.read()
                self.assertEqual(request(headers={})[0],401)
                status,page=request(); self.assertEqual(status,200); self.assertIn(b'Submit creative review',page)
                token=re.search(b'name="csrf" value="([^"]+)"',page)[1].decode()
                def post(data): return request('/action',urlencode(data).encode())[0]
                self.assertEqual(post({'csrf':'bad','action':'review','id':ids[2]}),403)
                self.assertEqual(post({'csrf':token,'action':'approve','id':ids[2]}),400)
                self.assertEqual(post({'csrf':token,'action':'review','id':ids[2],**scores}),200)
                self.assertTrue(valid_approval(db,root,ids[2]))
            finally:
                server.shutdown(); server.server_close(); db.close()
if __name__=='__main__': unittest.main(verbosity=2)
