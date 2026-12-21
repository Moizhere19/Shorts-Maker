import tempfile
import unittest
from pathlib import Path
from pipeline import connect, enqueue
from recheck import recheck


class LegacyTest(unittest.TestCase):
    def test_recheck(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            db = connect(root)
            try:
                ident, = enqueue(db, ["I still take the long way home on Fridays."], 1)
                with db:
                    db.execute("UPDATE jobs SET state='review',metadata='{}'")
                path = root / (ident + ".mp4")
                path.write_bytes(b"fixture")

                def mutate(file, duration):
                    file.write_bytes(b"changed")
                    return {"decode": "passed"}

                with self.assertRaises(ValueError):
                    recheck(db, root, ident, mutate)
                recheck(db, root, ident, lambda *_: {"decode": "passed"})
                self.assertEqual(db.execute("SELECT state FROM jobs").fetchone()[0], "review")
                with self.assertRaises(ValueError):
                    recheck(db, root, ident, mutate)
            finally:
                db.close()
