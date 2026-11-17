from __future__ import annotations

import io
import json
import os
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any
from urllib import request
from urllib.error import HTTPError, URLError

from PIL import Image, ImageDraw, ImageFont, ImageOps

WIDTH = 2160
HEIGHT = 2700
PETROL = '#123B43'
INK = '#101214'
OFFWHITE = '#F4F0E8'
WHITE = '#FFFFFF'
ORANGE = '#E56A35'
CLOUDINARY_UPLOAD = 'https://api.cloudinary.com/v1_1/{cloud_name}/image/upload'


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf' if bold else '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed.ttf',
        '/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf' if bold else '/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf',
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ''
    for word in words:
        candidate = f'{current} {word}'.strip()
        if draw.textlength(candidate, font=font) <= max_width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _draw_wrapped(draw: ImageDraw.ImageDraw, text: str, xy: tuple[int, int], font: ImageFont.FreeTypeFont, fill: str, max_width: int, spacing: int = 18) -> int:
    x, y = xy
    lines = _wrap(draw, text, font, max_width)
    for line in lines:
        draw.text((x, y), line, font=font, fill=fill)
        y += font.size + spacing
    return y


def _footer(draw: ImageDraw.ImageDraw, number: int, total: int, fill: str = OFFWHITE) -> None:
    draw.line((150, 2505, 2010, 2505), fill=ORANGE, width=6)
    draw.text((150, 2550), 'CAPTAPRONTO', font=_font(42, True), fill=fill)
    draw.text((150, 2610), 'E-BOOK PARA CAPTADORES IMOBILIÁRIOS', font=_font(26), fill=fill)
    draw.text((1950, 2560), f'{number:02d}/{total:02d}', font=_font(34, True), fill=fill, anchor='ra')


def _cover(asset_url: str) -> Image.Image:
    with request.urlopen(asset_url, timeout=45) as response:
        data = response.read()
    image = Image.open(io.BytesIO(data)).convert('RGB')
    return ImageOps.fit(image, (WIDTH, HEIGHT), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))


def _variant_key(blueprint: dict[str, Any], asset: dict[str, Any]) -> int:
    token = f"{blueprint.get('id', '')}:{asset.get('id', '')}"
    return sum(ord(char) for char in token) % 3


def _slide_base(index: int, variant: int = 0) -> tuple[Image.Image, ImageDraw.ImageDraw, str]:
    palette = [(PETROL, OFFWHITE), (OFFWHITE, INK), (INK, OFFWHITE)]
    background, foreground = palette[(index + variant) % len(palette)]
    canvas = Image.new('RGB', (WIDTH, HEIGHT), background)
    draw = ImageDraw.Draw(canvas)
    if variant == 1:
        draw.rectangle((1830, 0, WIDTH, HEIGHT), fill=ORANGE)
        draw.line((1780, 160, 1780, 2380), fill=foreground, width=6)
    elif variant == 2:
        draw.rounded_rectangle((110, 300, 2050, 2380), radius=54, outline=ORANGE, width=6)
        draw.line((150, 220, 820, 220), fill=ORANGE, width=12)
    return canvas, draw, foreground


def _render_slide(index: int, total: int, blueprint: dict[str, Any], cta: str, variant: int = 0) -> Image.Image:
    canvas, draw, foreground = _slide_base(index, variant)
    headline = str(blueprint.get('headline', '')).strip()
    body = str(blueprint.get('body', '')).strip()
    turn = str(blueprint.get('turn', '')).strip()
    if index == 1:
        draw.text((150, 160), 'CONTEXTO', font=_font(34, True), fill=ORANGE)
        _draw_wrapped(draw, 'ANTES DO CONTATO, EXISTE UMA LEITURA.', (150, 420), _font(108, True), foreground, 1650, 24)
        _draw_wrapped(draw, body, (150, 1250), _font(60), foreground, 1420, 20)
        draw.line((150, 1730, 980, 1730), fill=ORANGE, width=10)
        _draw_wrapped(draw, 'A cena muda quando você percebe o que veio antes dela.', (150, 1810), _font(46), foreground, 1350, 16)
    elif index == 2:
        draw.text((150, 160), 'O DETALHE QUE PASSA', font=_font(34, True), fill=ORANGE)
        draw.ellipse((1470, 260, 1900, 690), outline=ORANGE, width=8)
        draw.line((1600, 475, 1950, 475), fill=ORANGE, width=8)
        _draw_wrapped(draw, headline, (150, 640), _font(126, True), foreground, 1560, 26)
        _draw_wrapped(draw, 'A pressa transforma sinal em ruído.', (150, 1750), _font(54), foreground, 1380, 18)
    elif index == 3:
        draw.text((150, 160), 'INTERPRETAÇÃO', font=_font(34, True), fill=ORANGE)
        draw.rectangle((150, 420, 2010, 930), outline=ORANGE, width=6)
        draw.text((210, 510), 'OLHAR APRESSADO', font=_font(36, True), fill=ORANGE)
        _draw_wrapped(draw, 'vê apenas o imóvel', (210, 620), _font(86, True), foreground, 1350, 18)
        draw.text((210, 1100), 'OLHAR PROFISSIONAL', font=_font(36, True), fill=ORANGE)
        _draw_wrapped(draw, 'lê o momento que o imóvel revela', (210, 1210), _font(86, True), foreground, 1650, 18)
        _draw_wrapped(draw, turn, (210, 1860), _font(48), foreground, 1500, 16)
    elif index == 4:
        draw.text((150, 160), 'A VIRADA', font=_font(34, True), fill=ORANGE)
        draw.text((150, 470), 'MUDAR O OLHAR', font=_font(138, True), fill=foreground)
        draw.text((150, 720), 'MUDA A CONVERSA.', font=_font(138, True), fill=ORANGE)
        _draw_wrapped(draw, 'Captação não começa na oferta. Começa na presença, na escuta e no preparo.', (150, 1250), _font(60), foreground, 1500, 20)
        draw.line((150, 2050, 1780, 2050), fill=ORANGE, width=10)
    else:
        draw.text((150, 160), 'PRÓXIMO PASSO', font=_font(34, True), fill=ORANGE)
        _draw_wrapped(draw, 'CHEGUE MELHOR AO PRÓXIMO CONTATO.', (150, 530), _font(105, True), foreground, 1700, 22)
        _draw_wrapped(draw, cta.replace(' ✅', ''), (150, 1510), _font(62, True), foreground, 1450, 20)
        draw.text((150, 2070), 'CAPTAPRONTO', font=_font(48, True), fill=ORANGE)
    _footer(draw, index + 1, total, foreground)
    return canvas



def _cover_variant(post_id: str, blueprint: dict[str, Any], asset: dict[str, Any]) -> int:
    token = f"{post_id}:{blueprint.get('id', '')}:{asset.get('id', '')}"
    return sum(ord(char) for char in token) % 6


def _render_cover_canvas(post_id: str, blueprint: dict[str, Any], asset: dict[str, Any]) -> tuple[Image.Image, int]:
    variant = _cover_variant(post_id, blueprint, asset)
    palettes = [
        (PETROL, OFFWHITE, ORANGE),
        (OFFWHITE, INK, PETROL),
        (INK, OFFWHITE, ORANGE),
        (PETROL, WHITE, ORANGE),
        (INK, OFFWHITE, PETROL),
        (OFFWHITE, INK, ORANGE),
    ]
    background, foreground, accent = palettes[variant]
    canvas = Image.new('RGB', (WIDTH, HEIGHT), background)
    draw = ImageDraw.Draw(canvas)
    margin = 150
    if variant in {0, 3}:
        draw.rectangle((1500, 0, WIDTH, HEIGHT), fill=accent)
        draw.line((1440, 150, 1440, 2450), fill=foreground, width=6)
    elif variant in {1, 5}:
        draw.rectangle((120, 300, 2040, 2380), outline=accent, width=7)
        draw.line((150, 220, 850, 220), fill=accent, width=14)
    else:
        draw.ellipse((1430, 260, 2020, 850), outline=accent, width=10)
        draw.line((150, 2140, 1900, 2140), fill=accent, width=12)
    label = f"{str(blueprint.get('pillar', 'CAPTAPRONTO')).upper()}  /  {str(blueprint.get('format', 'EDITORIAL')).upper()}"
    draw.text((margin, 170), label[:48], font=_font(34, True), fill=accent)
    headline = str(blueprint.get('headline', '')).strip()
    headline_font = _font(126 if variant not in {2, 4} else 112, True)
    _draw_wrapped(draw, headline, (margin, 520), headline_font, foreground, 1260, 28)
    body = str(blueprint.get('body', '')).strip()
    _draw_wrapped(draw, body, (margin, 1430), _font(52), foreground, 1120, 18)
    draw.line((margin, 2020, margin + 640, 2020), fill=accent, width=10)
    draw.text((margin, 2100), 'CAPTAPRONTO', font=_font(48, True), fill=foreground)
    draw.text((margin, 2170), 'MÉTODO PARA CAPTADORES IMOBILIÁRIOS', font=_font(26), fill=foreground)
    draw.text((2010, 2550), f"{variant + 1:02d}/06", font=_font(32, True), fill=foreground, anchor='ra')
    return canvas, variant


def render_cover(post_id: str, blueprint: dict[str, Any], asset: dict[str, Any], dry_run: bool = False) -> tuple[str, dict[str, Any] | None]:
    if dry_run:
        return str(asset['image_url']), None
    canvas, variant = _render_cover_canvas(post_id, blueprint, asset)
    with tempfile.TemporaryDirectory(prefix='captapronto-cover-') as workdir:
        path = Path(workdir) / f'{post_id}-cover.png'
        canvas.save(path, format='PNG', optimize=True)
        url = _upload(path, f'captapronto/covers/{post_id}')
    entry = {
        'id': f'{post_id}-cover',
        'image_url': url,
        'width': WIDTH,
        'height': HEIGHT,
        'approved': True,
        'quality_score': 9,
        'media_type': 'generated_cover',
        'post_id': post_id,
        'visual_variant': variant,
    }
    return url, entry

def _multipart(fields: dict[str, str], file_field: str, filename: str, payload: bytes, mime: str = 'image/png') -> tuple[bytes, str]:
    boundary = f'----captapronto{uuid.uuid4().hex}'
    chunks: list[bytes] = []
    for key, value in fields.items():
        chunks.extend([f'--{boundary}\r\n'.encode(), f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode(), str(value).encode(), b'\r\n'])
    chunks.extend([f'--{boundary}\r\n'.encode(), f'Content-Disposition: form-data; name="{file_field}"; filename="{filename}"\r\n'.encode(), f'Content-Type: {mime}\r\n\r\n'.encode(), payload, b'\r\n', f'--{boundary}--\r\n'.encode()])
    return b''.join(chunks), f'multipart/form-data; boundary={boundary}'


def _upload(path: Path, folder: str) -> str:
    cloud_name = os.getenv('CLOUDINARY_CLOUD_NAME', '').strip()
    preset = os.getenv('CLOUDINARY_UPLOAD_PRESET', '').strip()
    if not cloud_name or not preset:
        raise RuntimeError('Cloudinary não configurado para renderização de carrossel.')
    payload, content_type = _multipart({'upload_preset': preset, 'folder': folder}, 'file', path.name, path.read_bytes())
    endpoint = CLOUDINARY_UPLOAD.format(cloud_name=cloud_name)
    for attempt in range(3):
        req = request.Request(endpoint, data=payload, headers={'Content-Type': content_type}, method='POST')
        try:
            with request.urlopen(req, timeout=90) as response:
                result = json.loads(response.read().decode('utf-8'))
            url = str(result.get('secure_url', '')).strip()
            if not url:
                raise RuntimeError(f'Cloudinary não retornou secure_url para {path.name}.')
            return url
        except HTTPError as exc:
            if exc.code not in {408, 425, 429, 500, 502, 503, 504} or attempt == 2:
                raise RuntimeError(f'Cloudinary rejeitou o upload de {path.name}: HTTP {exc.code}.') from exc
        except (URLError, TimeoutError, OSError) as exc:
            if attempt == 2:
                raise RuntimeError(f'Falha de rede no upload Cloudinary de {path.name}.') from exc
        time.sleep(2 ** attempt)
    raise RuntimeError(f'Cloudinary não concluiu o upload de {path.name}.')


def render_carousel(post_id: str, blueprint: dict[str, Any], asset: dict[str, Any], cta: str, dry_run: bool = False) -> tuple[list[str], list[dict[str, Any]]]:
    total = 6
    if dry_run:
        placeholder = [str(asset['image_url'])] + [f'dry-run://{post_id}/slide-{index}.png' for index in range(2, total + 1)]
        return placeholder, [{'id': f'{post_id}-slide-{index}', 'image_url': url, 'width': WIDTH, 'height': HEIGHT, 'approved': True, 'media_type': 'carousel_slide'} for index, url in enumerate(placeholder[1:], 2)]
    urls = [str(asset['image_url'])]
    variant = _variant_key(blueprint, asset)
    registry: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix='captapronto-carousel-') as workdir:
        for index in range(1, total):
            slide = _render_slide(index, total, blueprint, cta, _variant_key(blueprint, asset))
            path = Path(workdir) / f'{post_id}-slide-{index + 1}.png'
            slide.save(path, format='PNG', optimize=True)
            url = _upload(path, f'captapronto/carousels/{post_id}')
            urls.append(url)
            registry.append({'id': f'{post_id}-slide-{index + 1}', 'image_url': url, 'width': WIDTH, 'height': HEIGHT, 'approved': True, 'quality_score': 9, 'media_type': 'carousel_slide', 'post_id': post_id, 'visual_variant': variant})
    return urls, registry
