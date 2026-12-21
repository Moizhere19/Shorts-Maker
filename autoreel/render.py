#!/usr/bin/env python3
"""CPU-only quote reel renderer. Supply footage and music you have rights to use."""
import argparse, subprocess, tempfile, textwrap
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--video', required=True, type=Path)
p.add_argument('--music', required=True, type=Path)
p.add_argument('--quote', required=True)
p.add_argument('--output', type=Path, default=Path('reel.mp4'))
p.add_argument('--duration', type=int, default=12, choices=range(5,61), metavar='5-60')
p.add_argument('--font', type=Path, default=Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'))
a = p.parse_args()
for f in (a.video, a.music, a.font):
    if not f.is_file(): p.error(f'File not found: {f}')
if not 1 <= len(a.quote.strip()) <= 180: p.error('Quote must contain 1-180 characters')
a.output.parent.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    (tmp/'quote.txt').write_text('\n'.join(textwrap.wrap(a.quote, width=25)), encoding='utf-8')
    (tmp/'font.ttf').write_bytes(a.font.read_bytes())
    vf = ('scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30,'
          'eq=brightness=-0.12:saturation=0.83,drawtext=fontfile=font.ttf:textfile=quote.txt:'
          'expansion=none:fontsize=54:fontcolor=white:borderw=2:bordercolor=black@0.7:'
          'shadowcolor=black@0.6:shadowx=2:shadowy=3:line_spacing=18:x=(w-tw)/2:y=(h-th)/2')
    subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-n','-filter_threads','2',
        '-stream_loop','-1','-i',str(a.video.resolve()),'-stream_loop','-1','-i',str(a.music.resolve()),
        '-map','0:v:0','-map','1:a:0','-vf',vf,'-af',f'volume=0.65,afade=t=in:d=0.4,afade=t=out:st={a.duration-1}:d=1',
        '-t',str(a.duration),'-c:v','libx264','-preset','veryfast','-crf','22','-threads','2',
        '-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-movflags','+faststart',str(a.output.resolve())],cwd=tmp,check=True)
print(f'Created {a.output}')
