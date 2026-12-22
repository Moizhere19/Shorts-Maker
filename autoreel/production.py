"""Production primitives: safe-zone typography, ten styles, CPU rendering and technical QA."""
import os, json, math, re, subprocess, tempfile
from functools import lru_cache
from creative import plan, stable_fraction
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

STYLES = {
    'midnight': ('-0.16','0.70','#FFFFFF',0.47,76,'bold'),
    'luxury': ('-0.13','0.82','#F4D8A2',0.48,72,'serif'),
    'minimal': ('-0.06','0.90','#FFFFFF',0.43,68,'regular'),
    'nostalgia': ('-0.10','0.58','#FFE5C7',0.49,70,'serif'),
    'heartbreak': ('-0.12','0.56','#F9E7E7',0.52,72,'serif'),
    'ambition': ('-0.12','0.88','#FFFFFF',0.44,82,'bold'),
    'serenity': ('-0.04','0.77','#F6FFE8',0.45,66,'regular'),
    'monochrome': ('-0.10','0','#FFFFFF',0.43,74,'bold'),
    'neon': ('-0.14','1.14','#DDF8FF',0.46,72,'bold'),
    'deep-thoughts': ('-0.14','0.75','#FFF4E5',0.49,74,'serif'),
}
FONT_DIR = Path('/usr/share/fonts/truetype/dejavu')
FONTS = {'regular':'DejaVuSans.ttf','bold':'DejaVuSans-Bold.ttf','serif':'DejaVuSerif.ttf'}

if os.name == 'nt':
    FONT_DIR = Path(os.environ['WINDIR']) / 'Fonts'
    FONTS = {'regular':'arial.ttf','bold':'arialbd.ttf','serif':'georgia.ttf'}

def overlay(quote, style, output, brand='', contrast=0):
    _,_,color,position,initial,face=STYLES[style]
    initial=min(initial,66)
    img=Image.new('RGBA',(1080,1920)); draw=ImageDraw.Draw(img)
    for size in range(initial,31,-2):
        font=ImageFont.truetype(str(FONT_DIR/FONTS[face]),size)
        lines=[]; line=''
        for word in quote.split():
            trial=(line+' '+word).strip()
            if draw.textlength(trial,font=font)>720 and line:
                lines.append(line); line=word
            else: line=trial
        if line: lines.append(line)
        # Avoid stranding a short last word on a line of its own.
        if len(lines)>1 and len(lines[-1].split())==1 and len(lines[-2].split())>=3:
            head, tail=lines[-2].rsplit(' ',1)
            pair=tail+' '+lines[-1]
            if draw.textlength(pair,font=font)<=720:
                lines[-2:]=[head,pair]
        text='\n'.join(lines)
        box=draw.multiline_textbbox((0,0),text,font=font,spacing=18,stroke_width=2,align='center')
        w,h=box[2]-box[0],box[3]-box[1]
        if w<=720 and h<=550: break
    else: raise ValueError('Quote cannot fit safe zone')
    x=(130 if style in ('minimal','ambition') else 490-w/2)-box[0]; y=min(max(1920*position-h/2,300),(1140 if brand else 1220)-h)-box[1]
    if contrast:
        # A soft local gradient preserves the shot better than a dark full-screen filter.
        shade=Image.new('L',img.size); mask=ImageDraw.Draw(shade)
        mask.rounded_rectangle((int(x+box[0]-35),int(y+box[1]-25),int(x+box[2]+35),int(y+box[3]+25)),radius=36,fill=contrast)
        shade=shade.filter(ImageFilter.GaussianBlur(45)); img.putalpha(shade)
        draw=ImageDraw.Draw(img)
    draw.multiline_text((x+3,y+4),text,font=font,fill=(0,0,0,190),spacing=18,stroke_width=4,align='center')
    draw.multiline_text((x,y),text,font=font,fill=color,spacing=18,stroke_width=2,stroke_fill=(0,0,0,175),align='center')
    if brand:
        small=ImageFont.truetype(str(FONT_DIR/FONTS['regular']),30)
        if draw.textlength(brand,font=small)>720: raise ValueError('Brand too long')
        draw.text((490,1190),brand,anchor='mm',font=small,fill=(255,255,255,210),stroke_width=1,stroke_fill='black')
    img.save(output)
    return {'font_size':size,'text_width':w,'text_height':h,'style':style,'local_contrast':contrast}

def source_info(path,kind):
    path=Path(path).resolve(); stat=path.stat()
    return _probe(str(path),kind,stat.st_mtime_ns,stat.st_size)

@lru_cache(maxsize=256)
def _probe(path,kind,mtime_ns,bytes_size):
    data=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(path)],timeout=30))
    stream=next((s for s in data['streams'] if s['codec_type']==kind),None)
    if not stream: raise ValueError(f'Missing {kind} stream')
    raw=stream.get('duration')
    if not raw or raw=='N/A': raw=data['format'].get('duration')
    length=float(raw)
    if not math.isfinite(length) or length<=0: raise ValueError('Invalid media duration')
    if kind=='video':
        w,h=stream['width'],stream['height']
        rotation=next((x.get('rotation',0) for x in stream.get('side_data_list',[]) if 'rotation' in x),0)
        if abs(rotation)%180==90: w,h=h,w
        if min(w,h*9/16)<540: raise ValueError('Footage too low resolution after vertical crop')
    return length

def framing(zoom=1, focus_x=.5, focus_y=.5):
    if not 1 <= zoom <= 1.8 or not 0 <= focus_x <= 1 or not 0 <= focus_y <= 1:
        raise ValueError('Invalid framing')
    return (f"crop=w='trunc(min(iw,ih*9/16)/{2*zoom})*2':"
            f"h='trunc(min(ih,iw*16/9)/{2*zoom})*2':"
            f"x='(iw-ow)*{focus_x}':y='(ih-oh)*{focus_y}'")


def adaptive_grade(video,start,duration,style,crop_filter=None):
    """Sample actual cropped footage; avoid crushing already-dark footage."""
    base,sat,*_=STYLES[style]
    crop=(crop_filter or framing())+",scale=90:160,format=gray"
    means=[]; highlights=[]
    for fraction in (.15,.5,.85):
        raw=subprocess.check_output(['ffmpeg','-v','error','-threads','1','-ss',str(start+duration*fraction),'-i',str(video),'-frames:v','1','-vf',crop,'-f','rawvideo','-pix_fmt','gray','-'],timeout=20)
        if len(raw)!=90*160: continue
        # Conservative central text region; coarse luminance, not saliency tracking.
        region=sorted(raw[y*90+x] for y in range(25,102) for x in range(8,78))
        means.append(sum(region)/len(region)); highlights.append(region[int(.9*(len(region)-1))])
    if not means: return base,sat,0,{'sampled_frames':0}
    median=sorted(means)[len(means)//2]; bright=max(highlights)
    grade=max(float(base),-.035) if median<65 else max(float(base),-.07) if median<100 else float(base)
    contrast=0 if bright<155 else 90 if bright<210 else 145
    return str(grade),sat,contrast,{'sampled_frames':len(means),'median_luma':round(median,1),'peak_region_luma':bright,'local_contrast':contrast}

def render(video,music,quote,style,output,duration=12,brand='',brief=None,clip_start=None,music_start=0):
    output=Path(output).resolve()
    if output.exists(): raise FileExistsError(output)
    brief=brief or plan(quote,duration)
    if duration!=brief['duration']: raise ValueError('Duration does not match editorial plan')
    vl=source_info(video,'video'); al=source_info(music,'audio')
    if vl+0.04<duration or al+0.04<duration: raise ValueError('Source too short: no abrupt repeated footage or music')
    if clip_start is None: clip_start=round(max(0,vl-duration)*stable_fraction(quote)*.85,3)
    if not 0<=clip_start<=max(0,vl-duration)+.04 or not 0<=music_start<=max(0,al-duration)+.04: raise ValueError('Source offset out of range')
    with tempfile.TemporaryDirectory() as d:
        args=[]; layouts=[]
        placement=brief.get("framing", {})
        crop_filter=framing(**placement)
        brightness,sat,contrast,visual=adaptive_grade(video,clip_start,duration,style,crop_filter)
        for i,part in enumerate(brief['parts']):
            png=Path(d)/f'text{i}.png'; layouts.append(overlay(part,style,png,brand,contrast)); args+=['-i',str(png)]
        graph=("[0:v]"+crop_filter+",scale=1080:1920,setsar=1,setpts=PTS-STARTPTS,fps=30:start_time=0,"+f'eq=brightness={brightness}:saturation={sat}[bg];')
        if len(layouts)==2:
            t=brief['reveal']; graph+=f"[bg][2:v]overlay=0:0:eof_action=repeat:enable='lt(t,{t})'[first];[first][3:v]overlay=0:0:eof_action=repeat:enable='gte(t,{t})'[v]"
        else: graph+='[bg][2:v]overlay=0:0:eof_action=repeat[v]'
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-n','-filter_complex_threads','1',
            '-ss',str(clip_start),'-i',str(Path(video).resolve()),'-ss',str(music_start),'-i',str(Path(music).resolve()),*args,
            '-filter_complex',graph,'-map','[v]','-map','1:a:0',
            '-af',f'asetpts=PTS-STARTPTS,loudnorm=I=-18:TP=-2:LRA=7,afade=t=in:d=0.15,afade=t=out:st={duration-.35}:d=0.35',
            '-t',str(duration),'-c:v','libx264','-threads','2','-preset','veryfast','-crf','22','-pix_fmt','yuv420p',
            '-c:a','aac','-ac','2','-ar','48000','-b:a','128k','-movflags','+faststart',str(output)],check=True,timeout=600)
    return {'layouts':layouts,'style':style,'format':brief['format'],'reveal':brief['reveal'],'clip_start':clip_start,'music_start':music_start,'visual_analysis':visual,'framing':placement}

def verify(path,duration):
    data=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(path)],timeout=30))
    video=next((s for s in data['streams'] if s['codec_type']=='video'),{})
    audio=next((s for s in data['streams'] if s['codec_type']=='audio'),{})
    actual=float(data['format']['duration'])
    if (video.get('width'),video.get('height'),video.get('codec_name'),video.get('pix_fmt'))!=(1080,1920,'h264','yuv420p'): raise ValueError('Invalid video format')
    if audio.get('codec_name')!='aac' or audio.get('channels')!=2 or audio.get('sample_rate')!='48000' or abs(actual-duration)>0.3: raise ValueError('Invalid audio or duration')
    if video.get('r_frame_rate')!='30/1': raise ValueError('Unexpected frame rate')
    for stream in (video,audio):
        if abs(float(stream.get('duration',actual))-duration)>.3: raise ValueError('Incomplete video or audio stream')
    if int(video.get('nb_frames',0)) != round(duration*30):
        raise ValueError('Incorrect frame count')
    if abs(float(video.get('start_time',0))-float(audio.get('start_time',0))) > .02:
        raise ValueError('Audio and video start times differ')
    check=subprocess.run(['ffmpeg','-hide_banner','-nostats','-v','info','-xerror','-threads','2','-filter_threads','1','-i',str(path),'-vf','blackdetect=d=0.5:pix_th=0.08:pic_th=0.98','-af','volumedetect','-f','null','-'],check=True,timeout=120,capture_output=True,text=True)
    peak=re.search(r'max_volume:\s*(-?[\d.]+|[-+]?inf) dB',check.stderr)
    mean=re.search(r'mean_volume:\s*(-?[\d.]+|[-+]?inf) dB',check.stderr)
    if not peak or not mean or float(peak.group(1)) < -45 or float(mean.group(1)) < -50: raise ValueError('Missing or nearly silent audio')
    black=sum(float(t) for t in re.findall(r'black_duration:([\d.]+)',check.stderr))
    if black>=0.8*actual: raise ValueError('Predominantly black export')
    if float(peak.group(1))>=0: raise ValueError('Audio reached digital full scale')
    warnings=['Black segment detected'] if black>=0.5 else []
    if float(peak.group(1))>-.3: warnings.append('Audio near clipping; inspect track')
    return {'duration':actual,'width':1080,'height':1920,'fps':30,'audio':'aac stereo 48kHz','decode':'passed','peak_db':float(peak.group(1)),'mean_db':float(mean.group(1)),'black_seconds':black,'warnings':warnings,'bytes':Path(path).stat().st_size}
