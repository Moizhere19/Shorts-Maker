"""Editorial rules for short, human-readable, one-shot reels; no trend claims."""
import hashlib, math, re

THEMES = {
    'relationships': (('reply','text','message','miss','friend','love','someone','together','talk','conversation','goodbye','relationship','phone','chat','apology','sent'), 'heartbreak', 'person walking alone rainy night street', ('rain','night','person','lonely','walk','warm','piano','melancholy')),
    'ambition': (('work','goal','dream','progress','money','build','future','effort','job','discipline','success','clock','desk','practice'), 'ambition', 'night commute street train city', ('city','road','commute','train','ambient','focus','hopeful')),
    'reflection': (('quiet','silence','peace','morning','night','room','home','window','thought','sleep','remember','old','rain','childhood','weekend','coffee'), 'deep-thoughts', 'rain window evening slow quiet', ('rain','window','quiet','evening','ambient','piano','soft')),
    'resilience': (('start','try','again','change','mistake','rest','tired','today','tomorrow','hard','fear','small','decision','afraid','leave'), 'serenity', 'sunrise ocean walking slow', ('sunrise','ocean','nature','walk','hopeful','soft','acoustic')),
}
GENERIC = ('never give up','trust the process','let your results speak','everything happens for a reason','be the best version of yourself','believe in yourself','move in silence','work hard in silence')

def words(text): return re.findall(r"[a-z]+(?:['’][a-z]+)?",text.casefold())

def plan(quote, duration=None, theme=None):
    # Optional editorial tag, e.g. relationships|A specific lived-in observation.
    if '|' in quote:
        prefix,tail=quote.split('|',1)
        if prefix.strip() in THEMES: theme=prefix.strip(); quote=tail
    q=' '.join(quote.split()); tokens=words(q); n=len(tokens)
    if not 6<=n<=28 or len(q)>180: raise ValueError('Editorial limit: 6–28 words, at most 180 characters')
    if any(phrase in q.casefold() for phrase in GENERIC): raise ValueError('Generic motivational cliché')
    if len(set(tokens))/n<.45: raise ValueError('Too much repeated wording')
    if theme is not None and theme not in THEMES: raise ValueError('Unknown editorial theme')
    if theme is None:
        theme=max(THEMES,key=lambda k:len(set(tokens)&set(THEMES[k][0])))
        if not set(tokens)&set(THEMES[theme][0]): theme='reflection'
    _,style,query,tags=THEMES[theme]
    pieces=re.split(r'(?<=[.!?])\s+',q,maxsplit=1)
    two=len(pieces)==2 and all(4<=len(words(x))<=16 for x in pieces) and n>=14
    natural=max(7,min(15,math.ceil(n/2.7+1.3)))
    length=natural if duration is None else max(natural,duration)
    if length>30: raise ValueError('Duration exceeds supported maximum')
    reveal=round(max(2.0,len(words(pieces[0]))/2.7+.45),2) if two else None
    if two and length-reveal<len(words(pieces[1]))/2.7+.4: two=False; reveal=None
    return {'quote':q,'theme':theme,'style':style,'query':query,'tags':list(tags),'duration':length,'words':n,'format':'two-beat' if two else 'one-shot','parts':pieces if two else [q],'reveal':reveal,'editorial':'needs human review'}

def stable_fraction(key): return int(hashlib.sha256(key.encode()).hexdigest()[:8],16)/0xffffffff

def select_asset(items, brief, previous, kind):
    if not items: raise ValueError(f'No approved {kind} assets')
    wanted=set(brief['tags']); qwords=set(words(brief['quote'])); recent=previous[-6:]
    def score(entry):
        _,meta=entry; source=meta['source']; tags=set(words(' '.join(meta.get('tags',[]))))
        match=len(tags&wanted)*3+len(tags&qwords)*2
        return match-(4 if source in recent[-2:] else 0)-min(4,previous.count(source))+.25*stable_fraction(brief['quote']+source)
    return max(items,key=score)
