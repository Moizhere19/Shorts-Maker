import csv
import sqlite3
import tempfile
import unittest
from pathlib import Path
from insights import METRICS, read_snapshot, summary
from production import framing
from pipeline import connect, enqueue
from daily import backup


class OperationsTests(unittest.TestCase):
    def test_crop_bounds(self):
        for args in [(0,.5,.5),(2,.5,.5),(1,-.1,.1),(1,.5,1.1)]:
            with self.assertRaises(ValueError):
                framing(*args)
        self.assertIn('0.48',framing(1.8,.48,0))

    def test_export_window_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            db=connect(root)
            try:
                key,=enqueue(db,['My first evening off in weeks. I kept checking the time.'],1)
                file=root/'metrics.csv'
                def write(hours,shares):
                    with file.open('w',newline='') as stream:
                        writer=csv.writer(stream)
                        writer.writerow('platform account post job published hours currency'.split()+METRICS)
                        writer.writerow(['youtube','fixture','post',key,'2020-01-01T00:00:00Z',hours,'']+
                                        [dict(views=100,shares=shares).get(m,'') for m in METRICS])
                write(24,'')
                with self.assertRaises(ValueError):
                    read_snapshot(db,file)
                with db:
                    db.execute("UPDATE jobs SET state='approved'")
                read_snapshot(db,file)
                self.assertIsNone(summary(db)[0][-1])
                with self.assertRaises(sqlite3.IntegrityError):
                    read_snapshot(db,file)
                write(168,4)
                read_snapshot(db,file)
                self.assertEqual(summary(db)[1][-1],40)
                backup(root,'2026-12-22')
                restored=sqlite3.connect(root/'backups/2026-12-22.sqlite3')
                try:
                    self.assertEqual(len(summary(restored)),2)
                    self.assertEqual(restored.execute('PRAGMA integrity_check').fetchone()[0],'ok')
                finally:
                    restored.close()
            finally:
                db.close()
