"""Import account-owner exports. Keep missing measurements NULL."""
import argparse
import csv
import datetime as dt
import math
from pathlib import Path

METRICS = "views watch_seconds average_seconds completion_rate likes comments shares saves followers_gained revenue".split()
PLATFORMS = ("instagram", "facebook", "youtube", "tiktok")


def read_snapshot(db, path):
    with path.open(encoding="utf-8-sig", newline="") as source, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS insights(
            platform TEXT, account TEXT, post TEXT, job TEXT, published TEXT,
            hours INTEGER, currency TEXT, """ + ", ".join(k+" REAL" for k in METRICS) +
            ", PRIMARY KEY(platform,account,post,hours))")
        rows = csv.DictReader(source)
        expected = "platform account post job published hours currency".split()+METRICS
        if rows.fieldnames != expected:
            raise ValueError(",".join(expected))
        for r in rows:
            published = dt.datetime.fromisoformat(r["published"].replace("Z","+00:00"))
            hours = int(r["hours"])
            if (published.tzinfo is None or not 1 <= hours <= 8760 or
                    published + dt.timedelta(hours=hours) > dt.datetime.now(dt.timezone.utc)):
                raise ValueError("Invalid or unfinished observation window")
            if r["platform"] not in PLATFORMS or not all(r[k].strip() for k in ("post","account")):
                raise ValueError("Missing post identity")
            if not db.execute("SELECT 1 FROM jobs WHERE id=? AND state='approved'", (r["job"],)).fetchone():
                raise ValueError("Unknown or unapproved job")
            metrics = []
            for key in METRICS:
                value = float(r[key]) if r[key] else None
                if value is not None and (not math.isfinite(value) or value < 0 or
                        (key=="completion_rate" and value>1) or
                        (key=="revenue" and len(r["currency"])!=3) or
                        (key in ("views","likes","comments","shares","saves","followers_gained") and not value.is_integer())):
                    raise ValueError("Invalid "+key)
                metrics.append(value)
            values = [r[k] for k in expected[:7]]+metrics
            db.execute("INSERT INTO insights VALUES("+",".join("?" for _ in values)+")",values)


def summary(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='insights'").fetchone():
        return []
    return db.execute("""SELECT platform,account,hours,style,count(*),sum(views),
        round(1000.0*sum(CASE WHEN views>0 THEN shares END) /
        sum(CASE WHEN shares IS NOT NULL AND views>0 THEN views END),2)
        FROM insights JOIN jobs ON jobs.id=insights.job
        GROUP BY platform,account,hours,style ORDER BY platform,account,hours,style""").fetchall()


if __name__ == "__main__":
    from pipeline import connect
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("csv",type=Path)
    args = parser.parse_args()
    db = connect(args.root)
    try:
        read_snapshot(db,args.csv)
    finally:
        db.close()
