"""Turn the rendered Readymag captures into a plain static site.
Usage: python3 -I build.py <scratch dir> <output root>
"""
import sys, os, re, json, html, hashlib, glob, shutil, subprocess, urllib.request, ast
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup

SCR, ROOT = sys.argv[1], sys.argv[2]
SITE = os.path.join(ROOT, 'site')
ASSETS = os.path.join(SITE, 'assets')
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
for d in ['img', 'fonts', 'media', 'css', 'js']:
    os.makedirs(os.path.join(ASSETS, d), exist_ok=True)

pages = json.load(open(os.path.join(SCR, 'pages.json')))
by_uri = {p['uri']: p for p in pages}
by_num = {str(p['num']): p for p in pages}
by_id = {p['id']: p for p in pages}
def page_dir(uri): return '' if uri == 'home' else uri + '/'

# Adobe Fonts (Typekit) ids -> real family names. These files are licensed to
# Readymag's kit, so we don't copy them; we fall back to an installed/own-kit font.
TYPEKIT = {
    'lxjw': '"ocr-a-std","OCR A Std","OCR A Extended","OCR A",monospace',
    'fdlw': '"pf-pixelscript","PF Pixelscript",monospace',
    'mrlg': '"stratos","Stratos",sans-serif',
}

# ---------------------------------------------------------------- downloads
EXT = {'image/webp': '.webp', 'image/png': '.png', 'image/jpeg': '.jpg', 'image/gif': '.gif',
       'image/svg+xml': '.svg', 'font/woff2': '.woff2', 'font/woff': '.woff', 'application/font-woff': '.woff',
       'font/ttf': '.ttf', 'font/otf': '.otf', 'image/x-icon': '.ico', 'image/vnd.microsoft.icon': '.ico'}
cache_file = os.path.join(SCR, 'dl-cache.json')
cache = json.load(open(cache_file)) if os.path.exists(cache_file) else {}
pending = {}

def want(url, kind='img'):
    """Register an absolute URL; returns placeholder token replaced after download."""
    url = html.unescape(url)
    if url not in cache:
        pending[url] = kind
    return '@@ASSET:' + hashlib.sha1(url.encode()).hexdigest() + '@@'

def fetch(url, kind):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read(); ct = r.headers.get('Content-Type', '').split(';')[0].strip()
    except Exception as e:
        print('  ! download failed', url[:120], e); return url, None
    base = os.path.basename(urllib.parse.urlparse(url).path)
    stem = re.sub(r'[^A-Za-z0-9_-]+', '-', os.path.splitext(base)[0])[:60] or 'file'
    ext = EXT.get(ct) or os.path.splitext(base)[1] or ''
    name = f'{stem}-{hashlib.sha1(url.encode()).hexdigest()[:8]}{ext}'
    open(os.path.join(ASSETS, kind, name), 'wb').write(data)
    return url, f'{kind}/{name}'

def flush_downloads():
    if not pending: return
    print(f'downloading {len(pending)} assets…')
    with ThreadPoolExecutor(12) as ex:
        for url, rel in ex.map(lambda kv: fetch(*kv), list(pending.items())):
            if rel: cache[url] = rel
    pending.clear()
    json.dump(cache, open(cache_file, 'w'))

def resolve_tokens(text, prefix):
    tok = {'@@ASSET:' + hashlib.sha1(u.encode()).hexdigest() + '@@': rel for u, rel in cache.items()}
    def rep(m):
        rel = tok.get(m.group(0))
        return prefix + 'assets/' + rel if rel else m.group(0)
    return re.sub(r'@@ASSET:[0-9a-f]{40}@@', rep, text)

RM_URL = re.compile(r'https?://[a-z0-9.-]*rmcdn1?\.net/(?:(?!&quot;|&#39;)[^"\'\s)<>,])+')

# ---------------------------------------------------------------- CSS
def css_localize(css, base_url):
    def rep(m):
        raw = m.group(2).strip()
        if raw.startswith('data:') or raw.startswith('@@'): return m.group(0)
        absu = urllib.parse.urljoin(base_url, raw)
        if 'typekit' in absu: return m.group(0)
        kind = 'fonts' if re.search(r'\.(woff2?|ttf|otf|eot)(\?|$)', absu) or 'fonts.gstatic' in absu else 'img'
        return f'url("{want(absu, kind)}")'
    return re.sub(r'url\((["\']?)([^)"\']+)\1\)', rep, css)

def build_css():
    sheets, seen = [], set()
    for f in sorted(glob.glob(os.path.join(SCR, 'capture', '*.json'))):
        for s in json.load(open(f))['sheets']:
            key = s.get('href') or s['text']
            if key in seen: continue
            seen.add(key); sheets.append(s)
    out = []
    for s in sheets:
        if 'href' in s:
            req = urllib.request.Request(s['href'], headers={'User-Agent': UA})
            text = urllib.request.urlopen(req).read().decode('utf-8', 'replace')
            out.append(f'/* from {s["href"].split("?")[0]} */\n' + css_localize(text, s['href']))
        else:
            t = s['text']
            if 'use.typekit.net' in t:
                continue  # Adobe font faces: not redistributable, see fonts note
            out.append(css_localize(t, 'https://www.sebastian.blue/'))
    css = '\n'.join(out)
    for k, stack in TYPEKIT.items():
        css = re.sub(r'font-family:\s*["\']?%s["\']?' % k, 'font-family:' + stack, css)
    return css

# ---------------------------------------------------------------- HTML
def widgets_for(uri):
    return {w['_id']: w for w in json.load(open(os.path.join(SCR, 'raw', 'widgets', uri + '.json')))}

def as_obj(v):
    if isinstance(v, (dict, list)) or v is None: return v
    try: return json.loads(v)
    except Exception: return ast.literal_eval(v)

video_jobs = {}

def convert_videos():
    for url, out in video_jobs.items():
        dst = os.path.join(ASSETS, 'media', out)
        if os.path.exists(dst) and os.path.getsize(dst) > 0: continue
        print('  ffmpeg', out)
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', url, '-c', 'copy',
                        '-bsf:a', 'aac_adtstoasc', '-movflags', '+faststart', dst], check=False)

def fix_fonts_inline(s):
    for k, stack in TYPEKIT.items():
        s = re.sub(r'font-family:\s*%s\b' % k, 'font-family:' + stack.replace('"', "'"), s)
    return s

def process_fragment(frag, uri, wmap, prefix):
    soup = BeautifulSoup(frag, 'html.parser')
    for t in soup.find_all(['script', 'noscript']): t.decompose()

    # images: keep the sharpest srcset candidate as a single src
    for img in soup.find_all('img'):
        if img.get('srcset'):
            best, bx = None, -1
            for c in img['srcset'].split(', '):
                parts = c.strip().split()
                if not parts: continue
                x = float(parts[1].rstrip('xw')) if len(parts) > 1 else 1
                if x > bx: best, bx = parts[0], x
            if best: img['src'] = best
            del img['srcset']
        img['loading'] = 'lazy'; img['decoding'] = 'async'

    for div in soup.select('.bgpic[url]'):
        del div['url']

    # File videos -> <video> with an mp4 converted from Readymag's HLS stream
    for w in soup.select('div.rmwidget.video'):
        data = wmap.get(w.get('data-id'))
        if not data: continue
        prov = data.get('provider_name')
        style = as_obj(data.get('video_styles')) or {}
        radius = style.get('radius', 0)
        if prov == 'File':
            fm = as_obj(data.get('file_meta')) or {}
            src_url = 'https://v-p.rmcdn1.net/' + (fm.get('url') or data['url'])
            name = f"{uri}-{data['_id']}.mp4"; video_jobs[src_url] = name
            poster = None
            pic = as_obj(data.get('picture'))
            if str(data.get('custom_thumbnail')) == 'True' and pic and pic.get('url'):
                poster = pic.get('url')
            elif data.get('thumbnail_url'):
                poster = 'https://v-p.rmcdn1.net/' + data['thumbnail_url']
            attrs = ['preload="metadata"', 'playsinline']
            custom = data.get('controls_type') == 'custom'
            cc = as_obj(data.get('custom_controls')) or {}
            if str(data.get('controls')) == 'True' and not custom: attrs.append('data-controls="1"')  # native bar appears once playing
            if str(data.get('autoplay')) == 'True': attrs += ['autoplay', 'muted']
            if str(data.get('loop')) == 'True': attrs.append('loop')
            if str(data.get('mute')) == 'True' and 'muted' not in attrs: attrs.append('muted')
            if poster: attrs.append(f'poster="{want(poster)}"')
            inner = (f'<video {" ".join(attrs)} src="{prefix}assets/media/{name}" '
                     f'style="width:100%;height:100%;object-fit:cover;display:block;border-radius:{radius}px;background:#000"></video>')
            if True:
                size = cc.get('size', 88)
                inner = (f'<div class="sb-video" style="border-radius:{radius}px">{inner}'
                         f'<button class="sb-play" aria-label="Play video" style="width:{size}px;height:{size}px"></button></div>')
            w.clear(); w.append(BeautifulSoup(inner, 'html.parser'))
        elif prov in ('YouTube', 'Vimeo'):
            vid = data.get('video_id')
            if not vid or vid == 'None':
                mm = re.search(r'(?:vimeo\.com/(?:video/)?|youtu\.be/|[?&]v=|embed/)([\w-]+)', data.get('url') or '')
                vid = mm.group(1) if mm else ''
            src = (f'https://www.youtube-nocookie.com/embed/{vid}' if prov == 'YouTube'
                   else f'https://player.vimeo.com/video/{vid}?title=0&byline=0&portrait=0')
            inner = (f'<iframe src="{src}" title="{html.escape(data.get("title") or prov + " video")}" loading="lazy" '
                     'allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" '
                     f'allowfullscreen style="width:100%;height:100%;border:0;display:block;border-radius:{radius}px"></iframe>')
            pic = as_obj(data.get('picture'))
            if str(data.get('custom_thumbnail')) == 'True' and pic and pic.get('url'):
                tm = re.search(r'[?&#]t=(\d+)', data.get('url') or '')
                auto = src + ('&' if '?' in src else '?') + 'autoplay=1' + (f'&start={tm.group(1)}' if tm and prov == 'YouTube' else '')
                cc = as_obj(data.get('custom_controls')) or {}
                size = cc.get('size', 88)
                inner = (f'<div class="sb-video sb-embed" data-src="{html.escape(auto)}" style="border-radius:{radius}px">'
                         f'<img src="{want(pic["url"])}" alt="" loading="lazy" style="width:100%;height:100%;object-fit:cover;display:block;border-radius:{radius}px">'
                         f'<button class="sb-play" aria-label="Play video" style="width:{size}px;height:{size}px"></button>'
                         f'<template>{inner}</template></div>')
            w.clear(); w.append(BeautifulSoup(inner, 'html.parser'))

    # code-injection embeds -> their own html file next to the page
    for w in soup.select('div.rmwidget.widget-iframe'):
        data = wmap.get(w.get('data-id'))
        if not data or not data.get('code'): continue
        fname = f'embed-{data["_id"]}.html'
        open(os.path.join(SITE, page_dir(uri), fname), 'w').write(data['code'])
        w.clear(); w.append(BeautifulSoup(f'<iframe src="{fname}" style="width:100%;height:100%;border:0"></iframe>', 'html.parser'))

    # slideshows -> tiny self-contained slider (assets/js/site.js drives it)
    for w in soup.select('div.rmwidget.widget-slideshow'):
        data = wmap.get(w.get('data-id'))
        if not data: continue
        pics = as_obj(data.get('pictures')) or []
        theme = as_obj(data.get('theme_data')) or {}
        delay = theme.get('autoplay_delay', 4) if data.get('play_method') == 'autoplay' else 0
        h = data.get('images_h') or data.get('h')
        slides = ''.join(
            f'<img src="{want(p["lambdaUrl"] + "?w=1200&e=webp")}" alt="" loading="lazy" class="{"on" if i == 0 else ""}">'
            for i, p in enumerate(pics))
        inner = (f'<div class="sb-slideshow" data-delay="{delay}" style="height:{h}px">{slides}'
                 '<button class="sb-prev" aria-label="Previous">&#8249;</button>'
                 '<button class="sb-next" aria-label="Next">&#8250;</button>'
                 f'<div class="sb-count">1 / {len(pics)}</div></div>')
        w.clear(); w.append(BeautifulSoup(inner, 'html.parser'))

    # links
    for a in soup.find_all('a'):
        href = a.get('href', '')
        if 'anchor-link' in (a.get('class') or []) or a.has_attr('data-anchor-link-pos'):
            tgt = by_id.get(a.get('data-page-id')) or by_uri.get(a.get('data-page-uri')) or by_num.get(a.get('data-page-uri'))
            if tgt and tgt['uri'] == 'home-old': tgt = by_uri['home']   # same layout; never send visitors to the old copy
            pos = a.get('data-anchor-link-pos', '0')
            tu = tgt['uri'] if tgt else uri
            a['href'] = ('#' if tu == uri else prefix + page_dir(tu) + '#') + 'pos-' + pos
            a['data-pos'] = pos
            for k in ['data-page-id', 'data-page-uri', 'data-anchor-link-pos']:
                if a.has_attr(k): del a[k]
            continue
        if 'goback-link' in (a.get('class') or []):
            a['href'] = prefix or './'; a['data-back'] = '1'; continue
        m = re.match(r'^(?:https?://(?:www\.)?sebastian\.blue)?/([^?#]*)', href) if href and not href.startswith('//') else None
        if m and (href.startswith('/') or 'sebastian.blue' in href):
            path = m.group(1).strip('/')
            first = path.split('/')[0] if path else 'home'
            tgt = by_uri.get(first) or by_num.get(first)
            if tgt and tgt['uri'] == 'home-old': tgt = by_uri['home']
            if tgt: a['href'] = prefix + page_dir(tgt['uri']) or './'
        if href.startswith('javascript:'):
            del a['href']

    for t in soup.find_all(True):
        for k in list(t.attrs):
            if k.startswith('data-gtm') or k in ('pagescale',):
                del t[k]

    s = str(soup)
    # Readymag adds an invisible (alpha 0) drop-shadow + will-change to many widgets; they only cost scroll performance
    s = re.sub(r'\s*filter:\s*drop-shadow\(rgba\(\d+,\s*\d+,\s*\d+,\s*0\)[^;"]*\);?', '', s)
    s = re.sub(r'\s*will-change:[^;"]*;?', '', s)
    s = re.sub(r'\s*backface-visibility:\s*visible;?', '', s)
    s = re.sub(r'\s*transition:\s*filter [\d.]+s;?', '', s)
    s = RM_URL.sub(lambda m: want(m.group(0)) if 'rmcdn1.net/bb4fe4b6/dist' not in m.group(0) or True else m.group(0), s)
    return fix_fonts_inline(s)

def clean_pcc(frag):
    # drop Readymag's runtime scale; our CSS applies zoom on the wrapper
    return re.sub(r'(class="page-content-container"[^>]*style=")[^"]*"',
                  lambda m: m.group(1) + 'position:relative;"', frag, count=1)

def unscale(frag):
    frag = re.sub(r'\s*zoom:\s*[\d.]+;?', '', frag)
    return re.sub(r'\s*transform:\s*scaleX\([\d.]+\) scaleY\([\d.]+\);?', '', frag)

PAGE_TMPL = '''<!doctype html>
<html lang="en" class="{htmlclass}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
{meta}
<link rel="icon" href="{prefix}assets/img/favicon.png">
<link rel="preconnect" href="https://use.typekit.net" crossorigin>
<link rel="stylesheet" href="https://use.typekit.net/gay0edb.css">
<link rel="stylesheet" href="{prefix}assets/css/readymag.css">
<link rel="stylesheet" href="{prefix}assets/css/emotion.css">
<link rel="stylesheet" href="{prefix}assets/css/fonts.css">
<link rel="stylesheet" href="{prefix}assets/css/site.css">
<!-- Google tag (gtag.js), from the Readymag project's custom head code -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-P06BVXP7BB"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('js', new Date());
  gtag('config', 'G-P06BVXP7BB');
</script>
</head>
<body data-page="{uri}" style="background:{bgc}">
{views}
<script type="application/json" id="sb-anim">{anim}</script>
<script src="{prefix}assets/js/site.js"></script>
</body>
</html>
'''

def flatten_anims(wmap):
    out = {}
    for wid, w in wmap.items():
        an = w.get('animation')
        if not isinstance(an, list): continue
        for a in an:
            steps = a.get('steps') or []
            if not steps: continue
            F = {'o': 100, 's': 100, 'r': 0, 'x': 0, 'y': 0}
            for st in steps:
                if 'from_opacity' in st: F['o'] = st['from_opacity']; break
            for st in steps:
                if 'from_scale' in st: F['s'] = st['from_scale']; break
            for st in steps:
                if 'from_rotate' in st: F['r'] = st['from_rotate']; break
            T = dict(F); dur = 0; delay = None
            for st in steps:
                if st.get('use_opacity') and 'opacity' in st: T['o'] = st['opacity']
                if st.get('use_scale') and 'scale' in st: T['s'] = st['scale']
                if st.get('use_rotate') and 'rotate' in st: T['r'] = st['rotate']
                if st.get('use_move'): T['x'] += st.get('dx', 0); T['y'] += st.get('dy', 0)
                if delay is None: delay = st.get('delay', 0) or 0
                else: dur += st.get('delay', 0) or 0
                dur += st.get('duration', 0) or 0
            if F == T: continue
            s0 = steps[0]
            out.setdefault(wid, []).append({
                't': a['type'], 'from': F, 'to': T, 'dur': round(dur, 3), 'delay': delay or 0,
                'trig': a.get('trigger') or [], 'speed': s0.get('speed', 1),
                'off': s0.get('start_offset', 0), 'start': s0.get('start_point', 'bottom'),
                'acc': s0.get('acceleration', 'linear')})
    return out

def unzoom_fixed(frag, wmap):
    # Readymag writes pinned widgets' animation-container geometry in on-screen px (already
    # multiplied by the capture zoom); bring it back to design px so .sb-fixed can scale it once.
    soup = BeautifulSoup(frag, 'html.parser')
    for c in soup.select('div.animation-container'):
        kid = c.find('div', class_='rmwidget', recursive=False)
        data = wmap.get(kid.get('data-id')) if kid else None
        m = re.search(r'(?:^|;)\s*width:\s*([\d.]+)px', c.get('style') or '')
        if not data or not m or not data.get('w'): continue
        k = float(m.group(1)) / float(data['w'])
        if abs(k - 1) < 0.01: continue
        num = lambda mm: f'{float(mm.group(1)) / k:.3f}'
        st = re.sub(r'(-?[\d.]+)px', lambda mm: num(mm) + 'px', c['style'])
        st = re.sub(r'path\("([^"]*)"\)', lambda pm: 'path("' + re.sub(r'(-?[\d.]+)', num, pm.group(1)) + '")', st)
        c['style'] = st
    return str(soup)

def view_html(cls, d, uri, wmap, prefix):
    w, h = d['w'], d['h']
    bg = process_fragment(d['bg'], uri, wmap, prefix)
    fixed = process_fragment(unzoom_fixed(unscale(d['fixedTop'] + d['fixed']), wmap), uri, wmap, prefix)
    pcc = process_fragment(clean_pcc(d['pcc']), uri, wmap, prefix)
    return (f'<div class="sb-view {cls}" data-w="{w}" data-h="{h}">\n'
            f'<div class="sb-bg">{bg}</div>\n'
            f'<div class="sb-content" style="width:{w}px;height:{h}px">{pcc}</div>\n'
            f'<div class="sb-fixed" style="width:{w}px">{fixed}</div>\n'
            '</div>')

def shrink_images(max_px=2560):
    from PIL import Image
    for f in glob.glob(os.path.join(ASSETS, 'img', '*')):
        try:
            im = Image.open(f)
            if max(im.size) <= max_px or getattr(im, 'is_animated', False): continue
            fmt = im.format
            im.thumbnail((max_px, max_px), Image.LANCZOS)
            im.save(f, format=fmt, quality=86) if fmt in ('WEBP', 'JPEG') else im.save(f, format=fmt, optimize=True)
            print('  shrunk', os.path.basename(f), im.size)
        except Exception as e:
            print('  ! shrink failed', f, e)

def main():
    if os.path.exists(SITE):
        for f in glob.glob(os.path.join(SITE, '*')):
            if os.path.basename(f) != 'assets': shutil.rmtree(f) if os.path.isdir(f) else os.remove(f)
    built = []
    for p in pages:
        uri = p['uri']
        dfile = os.path.join(SCR, 'capture', f'{uri}.desktop.json')
        if not os.path.exists(dfile): print('skip', uri); continue
        os.makedirs(os.path.join(SITE, page_dir(uri)), exist_ok=True)
        prefix = '' if uri == 'home' else '../'
        wmap = widgets_for(uri)
        d = json.load(open(dfile))
        views = [view_html('sb-desktop', d, uri, wmap, prefix)]
        pf = os.path.join(SCR, 'capture', f'{uri}.phone.json')
        if os.path.exists(pf):
            ph = json.load(open(pf))
            if ph['w'] == 320:
                views.append(view_html('sb-phone', ph, uri, wmap, prefix))
        meta = []
        for m in d['meta']:
            if 'og:url' in m: continue
            meta.append(RM_URL.sub(lambda x: want(x.group(0)), m))
        bgm = re.search(r'background-color:\s*([^;"]+)', d['bg'])
        anim = json.dumps(flatten_anims(wmap)).replace('</', '<\\/')
        built.append((uri, prefix, PAGE_TMPL.format(anim=anim, 
            htmlclass='wf-active', title=html.escape(d['title'] or 'Sebastian Blue'),
            meta='\n'.join(meta), prefix=prefix, uri=uri,
            bgc=bgm.group(1).strip() if bgm else '#fff', views='\n'.join(views))))
        print('page', uri, 'phone' if len(views) > 1 else '')

    css = build_css()
    flush_downloads()
    convert_videos()
    shrink_images()
    open(os.path.join(ASSETS, 'css', 'readymag.css'), 'w').write(resolve_tokens(css, '../../'))
    emo = open(os.path.join(SCR, 'tools', 'emotion-clean.css')).read()
    emo += '.css-q2pcac,.css-4rc6pl,.css-lwvev3{width:100%;height:100%}\n'
    open(os.path.join(ASSETS, 'css', 'emotion.css'), 'w').write(emo)
    for uri, prefix, page in built:
        open(os.path.join(SITE, page_dir(uri), 'index.html'), 'w').write(resolve_tokens(page, prefix))
    # favicon
    try:
        req = urllib.request.Request('https://c-p.rmcdn.net/657a049f1253020059bcf212/Favicon-878e9e00-a9fc-475f-95e6-7450c78f5048_144.png', headers={'User-Agent': UA})
        open(os.path.join(ASSETS, 'img', 'favicon.png'), 'wb').write(urllib.request.urlopen(req).read())
    except Exception as e: print('favicon failed', e)
    left = sum(len(re.findall(r'@@ASSET', open(f).read())) for f in glob.glob(os.path.join(SITE, '**', '*.html'), recursive=True))
    print('unresolved asset tokens:', left)
    # hand-made pages (tools/overrides/<page>/index.html) replace the Readymag export
    import shutil
    ov = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'overrides')
    if os.path.isdir(ov):
        shutil.copytree(ov, SITE, dirs_exist_ok=True)
    # titles, descriptions, share cards, alt text, sitemap
    import subprocess, sys
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'seo.py')], check=True)

main()
