#!/usr/bin/env python3
"""Generate distinct quote reels sequentially, using licensed local media or Pexels."""
import argparse, fcntl, hashlib, json, os, random, subprocess, sys, tempfile, textwrap
from pathlib import Path
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

STYLES = {
    "midnight": ("brightness=-0.16:saturation=0.70", "white", 54, 0.47, 25),
    "minimal": ("brightness=-0.06:saturation=0.90", "white", 46, 0.44, 29),
    "golden": ("brightness=-0.13:saturation=0.85", "0xF4D8A2", 53, 0.50, 25),
    "monochrome": ("brightness=-0.10:saturation=0", "white", 55, 0.40, 24),
    "soft": ("brightness=-0.08:saturation=0.65", "0xFFF0E5", 49, 0.55, 27),
}
QUERIES = ["rain window night", "ocean waves", "city lights night", "misty mountains", "empty road sunset"]
MAX_DOWNLOAD = 80 * 1024 * 1024
FONT = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")

def quote_id(q):
    return hashlib.sha256(" ".join(q.casefold().split()).encode()).hexdigest()[:24]

def licensed_local(manifest, kind):
    items = json.loads(manifest.read_text(encoding="utf-8")).get(kind, [])
    result = []
    for item in items:
        if item.get("approved") is not True or not all(item.get(k) for k in ("file","source","license")):
            continue
        file = (manifest.parent / item["file"]).resolve()
        if file.is_file():
            result.append((file, item))
    return result

def pexels(key, directory, used, query=None, min_duration=0):
    query = query or random.choice(QUERIES)
    url = "https://api.pexels.com/v1/videos/search?" + urlencode({"query":query,"orientation":"portrait","size":"medium","per_page":30})
    with urlopen(Request(url, headers={"Authorization":key}), timeout=30) as response:
        data = json.load(response)
    candidates = [v for v in data.get("videos",[]) if str(v["id"]) not in used and v.get("duration",0)>=min_duration]
    # Retain provider relevance order; do not shuffle unrelated results to the top.
    for v in candidates:
        files = [f for f in v.get("video_files",[]) if f.get("file_type")=="video/mp4" and (f.get("width") or 0)>=720 and (f.get("height") or 0)>(f.get("width") or 0)]
        if not files: continue
        f = min(files,key=lambda x:(abs(x["width"]-1080), abs((x.get("fps") or 30)-30)))
        link = f["link"]
        host=urlparse(link).hostname or ""
        if urlparse(link).scheme != "https" or not (host=="pexels.com" or host.endswith(".pexels.com")): continue
        path = directory / "footage.mp4"
        try:
            with urlopen(link, timeout=45) as r, path.open("wb") as out:
                final_host=urlparse(r.geturl()).hostname or ""
                if not (final_host=="pexels.com" or final_host.endswith(".pexels.com")): raise ValueError("Unexpected media host")
                if int(r.headers.get("Content-Length") or 0)>MAX_DOWNLOAD: raise ValueError("Pexels download exceeds 80 MiB")
                remaining = MAX_DOWNLOAD
                while True:
                    chunk = r.read(min(1024*1024,remaining+1))
                    if not chunk: break
                    remaining -= len(chunk)
                    if remaining < 0: raise ValueError("Pexels download exceeds 80 MiB")
                    out.write(chunk)
            from production import source_info
            if source_info(path,"video")+.04<min_duration: raise ValueError("Downloaded clip is too short")
        except (OSError, ValueError, subprocess.SubprocessError):
            path.unlink(missing_ok=True)
            continue
        return path, {"id":str(v["id"]),"source":v["url"],"creator":v.get("user",{}).get("name"),"license":"https://www.pexels.com/license/","provider":"https://www.pexels.com/"}
    raise RuntimeError("No unused suitable Pexels video found; try a local library or rerun.")

def render(video, music, quote, style, output, duration):
    grade, color, size, y, wrap = STYLES[style]
    with tempfile.TemporaryDirectory() as d:
        temp = Path(d)
        (temp/"quote.txt").write_text("\n".join(textwrap.wrap(quote,width=wrap)),encoding="utf-8")
        (temp/"font.ttf").write_bytes(FONT.read_bytes())
        vf = (f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30,eq={grade},"
              f"drawtext=fontfile=font.ttf:textfile=quote.txt:expansion=none:fontsize={size}:fontcolor={color}:"
              f"borderw=2:bordercolor=black@0.65:line_spacing=18:x=(w-tw)/2:y=h*{y}-th/2")
        subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-n","-filter_threads","1",
            "-stream_loop","-1","-i",str(video.resolve()),"-stream_loop","-1","-i",str(music.resolve()),
            "-map","0:v:0","-map","1:a:0","-vf",vf,"-af",f"volume=0.65,afade=t=in:d=0.4,afade=t=out:st={duration-1}:d=1",
            "-t",str(duration),"-c:v","libx264","-preset","veryfast","-crf","22","-threads","2","-pix_fmt","yuv420p",
            "-c:a","aac","-b:a","128k","-movflags","+faststart",str(output.resolve())],cwd=temp,check=True,timeout=600)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--quotes",type=Path,required=True)
    p.add_argument("--media",type=Path,required=True)
    p.add_argument("--out",type=Path,default=Path("reels"))
    p.add_argument("--count",type=int,choices=range(1,11),default=3)
    p.add_argument("--duration",type=int,choices=range(10,21),default=12)
    p.add_argument("--pexels",action="store_true")
    p.add_argument("--style",choices=STYLES)
    a = p.parse_args()
    key = os.environ.get("PEXELS_API_KEY") if a.pexels else None
    if a.pexels and not key: p.error("Set PEXELS_API_KEY in your environment.")
    music = licensed_local(a.media,"music")
    videos = licensed_local(a.media,"videos")
    if not music or (not a.pexels and not videos): p.error("Approved music and local footage (or --pexels) required.")
    quotes = list({quote_id(q.strip()):q.strip() for q in a.quotes.read_text(encoding="utf-8").splitlines() if 1<=len(q.strip())<=180}.values())
    a.out.mkdir(parents=True,exist_ok=True)
    with (a.out/".lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        used = {json.loads(f.read_text(encoding="utf-8")).get("video",{}).get("id") for f in a.out.glob("*.json")}
        available = [q for q in quotes if not (a.out/f"{quote_id(q)}.mp4").exists()]
        if len(available)<a.count: p.error(f"Only {len(available)} unused quotes. Add more.")
        random.shuffle(available)
        styles = list(STYLES)
        random.shuffle(styles)
        for i,q in enumerate(available[:a.count]):
            stem = quote_id(q)
            style = a.style or styles[i%len(styles)]
            audio, audio_meta = random.choice(music)
            with tempfile.TemporaryDirectory(dir=a.out) as d:
                folder = Path(d)
                video, video_meta = pexels(key,folder,used) if a.pexels else random.choice(videos)
                temp = folder/"render.mp4"
                render(video,audio,q,style,temp,a.duration)
                caption = q + "\n#DeepThoughts #LifeLessons #Relatable"
                if a.pexels:
                    used.add(video_meta["id"])
                    caption += "\nFootage: "+(video_meta.get("creator") or "Pexels")+" / "+video_meta["source"]
                caption += "\nMusic credit: "+str(audio_meta.get("credit") or audio_meta["source"])
                meta = {"quote":q,"style":style,"caption":caption,"video":video_meta,"music":audio_meta}
                (folder/"meta.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
                (folder/"meta.json").replace(a.out/f"{stem}.json")
                temp.replace(a.out/f"{stem}.mp4")
                print(a.out/f"{stem}.mp4",flush=True)

if __name__=="__main__":
    try: main()
    except BlockingIOError: sys.exit("Another batch is already running.")
