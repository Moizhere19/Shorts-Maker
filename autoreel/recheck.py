"""Recheck legacy pending exports without granting creative approval."""
import argparse
import json
from pathlib import Path

from pipeline import connect
from production import verify
from review import digest


def recheck(db, root, ident, inspect=verify):
    row = db.execute("SELECT duration,metadata FROM jobs WHERE id=? AND state='review'", (ident,)).fetchone()
    if not row:
        raise ValueError("Expected a pending review")
    meta = json.loads(row["metadata"])
    if meta.get("qa", {}).get("sha256"):
        raise ValueError("Already fingerprinted. Regenerate changed files.")
    path = root / (ident + ".mp4")
    before = digest(path)
    qa = inspect(path, row["duration"])
    if digest(path) != before or qa.get("decode") != "passed":
        raise ValueError("File changed or decode incomplete")
    meta["qa"] = dict(qa, sha256=before)
    with db:
        updated = db.execute(
            "UPDATE jobs SET metadata=? WHERE id=? AND state='review' AND metadata=?",
            (json.dumps(meta), ident, row["metadata"]))
        if updated.rowcount != 1:
            raise ValueError("Review state changed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("id")
    args = parser.parse_args()
    db = connect(args.root)
    try:
        recheck(db, args.root, args.id)
    finally:
        db.close()
