"""Offline regression suite. Uses synthetic inputs only, never publishes."""
import json, subprocess, tempfile, unittest
from pathlib import Path
from PIL import Image
from creative import plan, select_asset
from production import STYLES, overlay, render, verify, source_info
from pipeline import connect, enqueue, run

QUOTE='I used to check my phone every time it lit up. Now I leave it in the other room.'
class QualityTests(unittest.TestCase):
    def test_editorial(self):
        b=plan('relationships|'+QUOTE)
        self.assertEqual(b['quote'],QUOTE)
        self.assertEqual(b['theme'],'relationships')
        self.assertEqual(b['format'],'two-beat')
        self.assertEqual(b['duration'],9)
        self.assertTrue(0<b['reveal']<b['duration'])
        with self.assertRaises(ValueError): plan('Never give up and believe in yourself forever.')
        with self.assertRaises(ValueError): plan('Short quote.')
        for q in Path(__file__).with_name('editorial-quotes.txt').read_text(encoding='utf-8').splitlines():
            plan(q)

    def test_thirty_days(self):
        lines=Path(__file__).with_name('editorial-quotes.txt').read_text(encoding='utf-8').splitlines()
        with tempfile.TemporaryDirectory() as folder:
            db=connect(Path(folder))
            try:
                for day in range(30):
                    self.assertEqual(len(enqueue(db,lines,3,daily=str(day))),3)
                    self.assertFalse(enqueue(db,lines,3,daily=str(day)))
                self.assertFalse(enqueue(db,lines,3,daily='30'))
                self.assertEqual(db.execute('SELECT count(DISTINCT normalized) FROM jobs').fetchone()[0],90)
            finally:
                db.close()

    def test_mood_selection(self):
        b=plan('relationships|'+QUOTE)
        assets=[(Path('a'),{'source':'wrong','tags':['gym','workout']}),(Path('b'),{'source':'match','tags':['rain','night','person','piano']})]
        self.assertEqual(select_asset(assets,b,['match'],'video')[1]['source'],'match')

    def test_typography(self):
        with tempfile.TemporaryDirectory() as d:
            for style in STYLES:
                p=Path(d)/'text.png'; overlay(QUOTE,style,p,'@testbrand')
                with Image.open(p) as img:
                    x1,y1,x2,y2=img.getbbox()
                    self.assertGreaterEqual(x1,65); self.assertGreaterEqual(y1,269)
                    self.assertLessEqual(x2,960); self.assertLessEqual(y2,1248)

    def test_pipeline(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); footage=root/'footage.mp4'; music=root/'music.wav'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=720x1280:rate=30','-t','10','-c:v','libx264','-threads','2','-preset','ultrafast',str(footage)],check=True)
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=frequency=220:sample_rate=48000','-t','11',str(music)],check=True)
            manifest=root/'media.json'; manifest.write_text(json.dumps({'videos':[{'file':str(footage),'source':'synthetic-test-video','license':'synthetic test','approved':True,'tags':['rain','night']}],'music':[{'file':str(music),'source':'synthetic-test-audio','license':'synthetic test','approved':True,'tags':['piano']}]}))
            db=connect(root); ids=enqueue(db,['relationships|'+QUOTE,QUOTE],2,daily='2026-12-21'); self.assertEqual(len(ids),1)
            self.assertFalse(enqueue(db,[QUOTE],1)); self.assertFalse(enqueue(db,['I like walking home after the rain has stopped.'],1,daily='2026-12-21')); db.close()
            run(root,manifest,1); db=connect(root); row=db.execute('SELECT * FROM jobs').fetchone(); db.close()
            self.assertEqual(row['state'],'review'); self.assertEqual(row['style'],'heartbreak')
            output=root/(ids[0]+'.mp4'); qa=verify(output,row['duration']); self.assertEqual(qa['fps'],30)
            self.assertEqual(qa['decode'],'passed'); self.assertEqual(qa['audio'],'aac stereo 48kHz')
            with self.assertRaises(ValueError): render(footage,music,QUOTE,'heartbreak',root/'too-long.mp4',12)
            with self.assertRaises(ValueError): render(footage,music,QUOTE,'heartbreak',root/'bad-offset.mp4',9,music_start=9)

if __name__=='__main__': unittest.main(verbosity=2)
