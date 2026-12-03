"""Shared local image production, licensing and derivative verification."""
from __future__ import annotations

import hashlib
import io
import json
import os
import random
import re
import subprocess
import time
from html import unescape
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

import psutil
from PIL import Image, ImageColor, ImageDraw, ImageOps, ImageStat


SDXL = 'sd_xl_base_1.0.safetensors'
SDXL_SHA256 = '31e35c80fc4829d14f90153f4c74cd59c90b779f6afe05a74cd6120b893f7e5b'
SDXL_URL = 'https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0'
LICENSES = {
    'CC BY 2.0': 'https://creativecommons.org/licenses/by/2.0/',
    'CC BY 4.0': 'https://creativecommons.org/licenses/by/4.0/',
    'CC BY-SA 3.0': 'https://creativecommons.org/licenses/by-sa/3.0/',
    'CC BY-SA 4.0': 'https://creativecommons.org/licenses/by-sa/4.0/',
    'CC0': 'https://creativecommons.org/publicdomain/zero/1.0/',
    'CC0 1.0': 'https://creativecommons.org/publicdomain/zero/1.0/',
}
CONSUMERS = ('website', 'video', 'reel', 'anime', 'music')


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _read(url, *, maximum, timeout=12, payload=None):
    headers = {'User-Agent': 'JARVIS-Local-Image-Factory/1.0'}
    data = None
    if payload is not None:
        headers['Content-Type'] = 'application/json'
        data = json.dumps(payload).encode()
    opener = build_opener(ProxyHandler({}), NoRedirect())
    with opener.open(Request(url, data=data, headers=headers), timeout=timeout) as stream:
        body = stream.read(maximum+1)
        if len(body) > maximum:
            raise ValueError('Image service response exceeded its size limit.')
        return body


def hardware():
    memory = psutil.virtual_memory()
    gpu = []
    try:
        result = subprocess.run(['nvidia-smi', '--query-gpu=name,memory.total,memory.free',
                                 '--format=csv,noheader,nounits'],
                                capture_output=True, text=True, timeout=4, check=True)
        for line in result.stdout.splitlines():
            name, total, free = line.rsplit(',', 2)
            gpu.append({'name': name.strip(), 'vram_total_mib': int(total), 'vram_free_mib': int(free)})
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return {'ram_total_mib': memory.total // 1048576, 'ram_free_mib': memory.available // 1048576,
            'nvidia': gpu}


def _prompt(facts, consumer, design):
    identity = ', '.join(str(facts[key])[:110] for key in ('name', 'category') if facts.get(key))
    topics = ', '.join(s[:70] for s in facts.get('services', [])[:4])
    return (f'Original editorial illustration for {consumer}: {identity}. '
            f'Visual direction: {design[:100]}. Subjects: {topics or identity}. '
            'Warm directional light, tactile forms, balanced negative space, no written text, faces or logos.')


def _procedural(facts, consumer, design, seed):
    subject = ' '.join((str(facts.get('category','')), str(facts.get('name','')),
                        ' '.join(facts.get('services', [])))).casefold()
    if consumer == 'anime':
        from .illustration_scenes import landscape
        return landscape(subject, seed)
    if consumer == 'website':
        if re.search(r'interior design|עיצוב פנים', subject):
            from .illustration_scenes import interior_study
            return interior_study(seed)
        if re.search(r'bicycle|bike repair|אופניים', subject):
            from .illustration_scenes import bicycle_study
            return bicycle_study(seed)
    if consumer == 'reel' and re.search(r'\b(?:basil|mint|seedling|plant|tomato|garden)\b', subject):
        from .illustration_scenes import botanical
        return botanical(subject, seed)
    rng = random.Random(seed)
    palettes = (
        ((22,40,44), (52,78,73), ('#e5ac74','#a75e51','#ead3a2')),
        ((39,21,31), (86,48,58), ('#d8916b','#fed49b','#a46262')),
        ((21,33,57), (54,67,102), ('#f3a974','#aab5d2','#e9cfaa')),
    )
    dark, light, inks = rng.choice(palettes)
    image = Image.new('RGB', (1000, 680))
    pen = ImageDraw.Draw(image)
    for y in range(680):
        k = min(1., y/550)
        pen.line((0,y,1000,y), tuple(int(a+(b-a)*k) for a,b in zip(dark,light)))
    pen.rounded_rectangle((88,73,910,595), radius=170, outline='#b28f74', width=3)
    pen.arc((140,94,861,650), 183, 356, fill='#d6ab84', width=2)
    pen.ellipse((180,449,824,555), fill=dark)
    ceramic = bool(re.search(r'ceramic|potter|clay|קרמי|קדר|חימר', subject))
    for i, color in enumerate(inks):
        x = 345+i*155+rng.randint(-16,15)
        y = 195+rng.randint(-38,35)+i*28
        end = 477-i*10
        width = rng.randint(48,86)
        if ceramic:
            from .youtube_autopilot.backdrops import _spline
            points = [(x+int(width*f), y+int((end-y)*h))
                      for f,h in [(-.45,0),(-.37,.20),(-.98,.55),(-1,.77),(-.61,1),
                                  (.61,1),(1,.77),(.98,.55),(.37,.20),(.45,0)]]
            mask = Image.new('L', image.size)
            ImageDraw.Draw(mask).polygon(_spline(points), fill=255)
            glaze = Image.new('RGB', image.size)
            glaze_pen = ImageDraw.Draw(glaze)
            base = ImageColor.getrgb(color)
            for column in range(x-width-22,x+width+23):
                angle = (column-x)/width
                shade = .79 + .24*max(0, 1-(angle+.452)**2)
                rgb = tuple(min(255, round(value*shade)) for value in base)
                glaze_pen.line((column,y-15,column,end+14), fill=rgb)
            image.paste(glaze, (0,0), mask)
            pen.ellipse((x-width*.45,y-9,x+width*.45,y+11), fill=dark, outline='#f2c8a0', width=3)
            for height in range(y+58, end-16, 16):
                pen.arc((x-width*.45,height,x+width*.45,height+13), 10, 166, fill=light, width=1)
        else:
            pen.rounded_rectangle((x-width,y,x+width,end), radius=width//2, fill=color)
            for j in range(3):
                pen.arc((x-width+13+j*10,y+22+j*13,x+width-13-j*10,end-24-j*15),
                        180,350,fill=light,width=2)
    # A restrained grain pass keeps the illustration from looking like flat UI shapes.
    for _ in range(5100):
        x,y = rng.randrange(1000),rng.randrange(680)
        shade = image.getpixel((x,y))
        shift = rng.choice((-9,-4,4,9))
        pen.point((x,y), tuple(min(255,max(0,v+shift)) for v in shade))
    return image


def _licensed(query):
    params = dict(action='query', generator='search', gsrnamespace=6, gsrlimit=14,
                  gsrsearch=query+' filetype:bitmap', prop='imageinfo',
                  iiprop='url|size|mime|extmetadata', iiurlwidth=1200, format='json', formatversion=2)
    data = json.loads(_read('https://commons.wikimedia.org/w/api.php?'+urlencode(params), maximum=2_500_000))
    for page in data.get('query', {}).get('pages', []):
        rows = page.get('imageinfo') or []
        if not rows:
            continue
        info = rows[0]
        if info.get('mime') not in {'image/jpeg','image/png','image/webp'} or info.get('width',0)<960:
            continue
        def field(key):
            value = info.get('extmetadata', {}).get(key, {}).get('value', '')
            return unescape(re.sub(r'<[^>]+>', '', str(value))).strip()[:300]
        license_name = field('LicenseShortName')
        artist = field('Artist')
        src = info.get('thumburl','')
        original = info.get('descriptionurl','')
        if (license_name not in LICENSES or not artist or urlsplit(src).netloc != 'upload.wikimedia.org'
                or urlsplit(src).scheme != 'https' or urlsplit(original).netloc != 'commons.wikimedia.org'
                or urlsplit(original).scheme != 'https'):
            continue
        try:
            content = _read(src, maximum=8_000_000)
            return _decode(content), {'mode':'licensed', 'source':original, 'artist':artist,
                                      'license':license_name, 'license_url':LICENSES[license_name],
                                      'source_sha256':hashlib.sha256(content).hexdigest(), 'query':query}
        except (OSError, ValueError):
            continue
    raise ValueError('No matching photo with supported commercial reuse terms and attribution was found.')


def _decode(content):
    with Image.open(io.BytesIO(content)) as image:
        if image.format not in {'PNG','JPEG','WEBP'} or image.width*image.height > 12_000_000:
            raise ValueError('Image format or size is outside the safe input bounds.')
        return ImageOps.exif_transpose(image).convert('RGB')


def _comfy(prompt, seed, resources, *, portrait=False):
    endpoint = os.environ.get('JARVIS_COMFYUI_URL','').rstrip('/')
    path = Path(os.environ.get('JARVIS_COMFYUI_SDXL_CHECKPOINT',''))
    u = urlsplit(endpoint)
    if (u.scheme,u.hostname,u.path,u.username,u.password,u.query,u.fragment) != ('http','127.0.0.1','',None,None,'',''):
        raise ValueError('Configure an owner-operated loopback ComfyUI server first.')
    compact = os.environ.get('JARVIS_COMFYUI_PROFILE') == 'compact'
    offload = os.environ.get('JARVIS_COMFYUI_SERIAL_OFFLOAD') == '1'
    ram_needed, vram_needed = (4096, 3072) if compact else (8192, 6144)
    if offload and compact and portrait:
        vram_needed = 2816
    if offload:
        # Opt-in for a dedicated local server sharing memory with the text model.
        _read(endpoint + '/free', maximum=4096, payload={'unload_models': True, 'free_memory': True})
        for _ in range(12):
            time.sleep(1)
            resources = hardware()
            if (resources['ram_free_mib'] >= ram_needed and
                    any(gpu['vram_free_mib'] >= vram_needed for gpu in resources['nvidia'])):
                break
    ram_free = resources['ram_free_mib']
    vram_free = max((g['vram_free_mib'] for g in resources['nvidia']), default=0)
    if ram_free < ram_needed or vram_free < vram_needed:
        raise ValueError(f'SDXL needs {ram_needed} MiB free RAM and {vram_needed} MiB free NVIDIA VRAM '
                         f'for this profile. Available: {ram_free} MiB RAM, {vram_free} MiB VRAM. '
                         'Free GPU and system memory and retry.')
    if path.name != SDXL or not path.is_file():
        raise ValueError('Configure the official SDXL base checkpoint in the local server checkpoint directory.')
    with path.open('rb') as checkpoint:
        if hashlib.file_digest(checkpoint,'sha256').hexdigest() != SDXL_SHA256:
            raise ValueError('SDXL checkpoint does not match the published SHA-256.')
    def node(type_, **inputs):
        return {'class_type':type_, 'inputs':inputs}
    wide, short = (768, 512) if compact else (960, 640)
    width, height = (short, wide) if portrait else (wide, short)
    negative = 'text, lettering, logos, watermarks'
    if portrait:
        negative += ', collage, storyboard, multi-panel, split screen, diptych, comic panels, speech bubbles, frames, borders'
    graph = {
        '1': node('CheckpointLoaderSimple', ckpt_name=SDXL),
        '2': node('CLIPTextEncode', clip=['1',1], text=prompt),
        '3': node('CLIPTextEncode', clip=['1',1], text=negative),
        '4': node('EmptyLatentImage', width=width, height=height, batch_size=1),
        '5': node('KSampler', model=['1',0], positive=['2',0], negative=['3',0], latent_image=['4',0],
                  seed=seed, steps=18 if compact else 22, cfg=6, sampler_name='euler', scheduler='normal', denoise=1),
        '6': node('VAEDecode', samples=['5',0], vae=['1',2]),
        '7': node('SaveImage', images=['6',0], filename_prefix='jarvis-image'),
    }
    try:
        result = json.loads(_read(endpoint+'/prompt', maximum=200_000, payload={'prompt':graph}))
    except HTTPError as exc:
        raise ValueError(f'ComfyUI rejected the fixed SDXL graph (HTTP {exc.code}). '
                         'Check that the pinned checkpoint is installed in its models directory.') from None
    except URLError:
        raise ValueError('Start the local ComfyUI server at the configured loopback address and retry.') from None
    ident = result.get('prompt_id','')
    if not re.fullmatch(r'[0-9a-f-]{36}', ident):
        raise ValueError('ComfyUI did not accept the generation graph.')
    timeout = 300 if compact else 180
    deadline = time.monotonic() + timeout
    while time.monotonic()<deadline:
        history = json.loads(_read(endpoint+'/history/'+ident,maximum=1_000_000)).get(ident)
        if history:
            if history.get('status', {}).get('status_str') == 'error':
                raise ValueError('ComfyUI failed to render SDXL. Check its local server log for memory or model errors.')
            images = history.get('outputs', {}).get('7', {}).get('images', [])
            if len(images)!=1 or not re.fullmatch(r'jarvis-image_[0-9]+_?\.png',images[0].get('filename','')):
                raise ValueError('ComfyUI did not produce the expected single local image.')
            query = urlencode({'filename':images[0]['filename'], 'type':'output'})
            data = _read(endpoint+'/view?'+query, maximum=8_000_000)
            return _decode(data), {'mode':'diffusion','model':'SDXL 1.0 base','source':SDXL_URL,
                                   'license':'CreativeML Open RAIL++-M','checkpoint_sha256':SDXL_SHA256,
                                   'prompt_id':ident, 'profile':'compact' if compact else 'standard',
                                   'native_dimensions':[width, height]}
        time.sleep(2)
    raise ValueError(f'Local ComfyUI did not finish within {timeout} seconds. Check its local queue before retrying.')


def produce(folder: Path, facts: dict, *, consumer='website', mode='illustration', design='editorial',
            query='', portrait=False):
    if consumer not in CONSUMERS or mode not in {'illustration','licensed','diffusion'}:
        raise ValueError('Unsupported image consumer or source mode.')
    started = time.monotonic()
    resources = hardware()
    prompt = _prompt(facts, consumer, design)
    if portrait:
        subject = str(facts.get('category') or facts.get('name') or '')[:110]
        prompt = (f'Single full-bleed vertical film still of {subject}. {design[:100]}. '
                  'One continuous composition, one camera angle, centered main subject and deliberate negative space. '
                  'Photographic lighting, clean edges, image only.')
    seed = int.from_bytes(hashlib.sha256(prompt.encode()).digest()[:6], 'big')
    if mode == 'licensed':
        if not 3 <= len(query) <= 100:
            raise ValueError('Provide a short public image search subject.')
        image, origin = _licensed(query)
    elif mode == 'diffusion':
        image, origin = _comfy(prompt, seed, resources, portrait=portrait)
    else:
        image = _procedural(facts, consumer, design, seed)
        origin = {'mode':'illustration', 'model':'JARVIS procedural editorial illustration v1',
                  'source':'local runtime', 'license':'Original procedural artwork'}
    folder.mkdir(parents=True, exist_ok=False)
    derivatives = []
    for width in (480,960):
        height = width * 16 // 9 if portrait else width * 2 // 3
        derivative = ImageOps.fit(image, (width, height), Image.Resampling.LANCZOS)
        variance = sum(ImageStat.Stat(derivative).stddev)/3
        if variance < 8:
            raise ValueError('Image QA rejected a flat or empty render.')
        file = folder / f'image-{width}.webp'
        derivative.save(file,'WEBP',quality=84,method=5)
        with Image.open(file) as saved:
            saved.verify()
        data = file.read_bytes()
        derivatives.append({'file':file.name,'width':width,'height':height,'bytes':len(data),
                            'sha256':hashlib.sha256(data).hexdigest(),'pixel_variance':round(variance,2)})
    origin.update(consumer=consumer, prompt=prompt, seed=seed, hardware=resources,
                  duration_ms=round((time.monotonic()-started)*1000), derivatives=derivatives,
                  illustration_only=True, artistic_review_required=True)
    path = folder / 'provenance.json'
    path.write_text(json.dumps(origin,ensure_ascii=False,indent=2), encoding='utf-8')
    return path
