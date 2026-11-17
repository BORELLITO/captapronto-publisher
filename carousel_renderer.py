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


def _draw_discreet_logo(draw: ImageDraw.ImageDraw, right_x: int, y: int, fill: str) -> None:
    """Marca CAPTAPRONTO discreta, sem placa, fundo ou contador de página."""
    wordmark = 'CAPTAPRONTO'
    mark = 'CP'
    word_font = _font(23, True)
    mark_font = _font(30, True)
    gap = 10
    word_width = int(draw.textlength(wordmark, font=word_font))
    mark_width = int(draw.textlength(mark, font=mark_font))
    start_x = right_x - word_width - gap - mark_width
    draw.text((start_x, y), wordmark, font=word_font, fill=fill)
    draw.text((start_x + word_width + gap, y - 2), mark, font=mark_font, fill=ORANGE)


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



def _cover_seed(post_id: str, blueprint: dict[str, Any], asset: dict[str, Any]) -> int:
    token = f"{post_id}:{blueprint.get('id', '')}:{asset.get('id', '')}"
    return sum((index + 1) * ord(char) for index, char in enumerate(token))


def _cover_variant(post_id: str, blueprint: dict[str, Any], asset: dict[str, Any]) -> int:
    return _cover_seed(post_id, blueprint, asset) % 6


def _render_photo_cover_canvas(post_id: str, blueprint: dict[str, Any], asset: dict[str, Any]) -> tuple[Image.Image, int]:
    seed = _cover_seed(post_id, blueprint, asset)
    variant = seed % 6
    photo = _cover(asset['image_url'])
    overlay = Image.new('RGBA', (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    margin = 145 + (seed % 45)
    panel_width = 1160 + (seed % 260)
    right_panel = variant in {1, 4}
    panel_left = WIDTH - panel_width if right_panel else 0
    panel_right = WIDTH if right_panel else panel_width
    panel_color = (16, 18, 20, 224) if variant in {1, 4, 5} else (18, 59, 67, 226)
    draw.rectangle((panel_left, 0, panel_right, HEIGHT), fill=panel_color)
    accent_x = panel_left + 72 if right_panel else panel_right - 72
    draw.line((accent_x, 120, accent_x, 2480), fill=(229, 106, 53, 255), width=7)
    for index in range(2 + (seed % 3)):
        y = 260 + index * 165 + (seed % 70)
        draw.line((panel_left + 100, y, panel_right - 110, y), fill=(229, 106, 53, 115), width=3)
    canvas = Image.alpha_composite(photo.convert('RGBA'), overlay).convert('RGB')
    draw = ImageDraw.Draw(canvas)
    text_x = panel_left + margin if right_panel else margin
    text_width = panel_width - 220
    label = f"{str(blueprint.get('pillar', 'CAPTAPRONTO')).upper()}  /  {str(blueprint.get('format', 'EDITORIAL')).upper()}"
    draw.text((text_x, 165 + (seed % 35)), label[:48], font=_font(34, True), fill=ORANGE)
    headline = str(blueprint.get('headline', '')).strip()
    headline_size = 106 + (seed % 24)
    headline_font = _font(headline_size, True)
    headline_y = 490 + (seed % 90)
    _draw_wrapped(draw, headline, (text_x, headline_y), headline_font, OFFWHITE, text_width, 24 + (seed % 9))
    body = str(blueprint.get('body', '')).strip()
    body_y = 1450 + (seed % 90)
    _draw_wrapped(draw, body, (text_x, body_y), _font(48 + (seed % 8)), OFFWHITE, text_width - 80, 16 + (seed % 8))
    rule_y = 2020 + (seed % 75)
    draw.line((text_x, rule_y, min(text_x + 610 + (seed % 180), panel_right - 120), rule_y), fill=ORANGE, width=9)
    draw.text((text_x, rule_y + 78), 'CAPTAPRONTO', font=_font(48, True), fill=OFFWHITE)
    draw.text((text_x, rule_y + 148), 'MÉTODO PARA CAPTADORES IMOBILIÁRIOS', font=_font(25), fill=OFFWHITE)
    _draw_discreet_logo(draw, panel_right - 120, 2550, OFFWHITE)
    return canvas, variant


def _render_cover_canvas(post_id: str, blueprint: dict[str, Any], asset: dict[str, Any]) -> tuple[Image.Image, int]:
    if asset.get('visual_family') in {'documental', 'editorial', 'objeto'} and asset.get('image_url'):
        return _render_photo_cover_canvas(post_id, blueprint, asset)
    seed = _cover_seed(post_id, blueprint, asset)
    variant = seed % 6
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
    margin = 140 + (seed % 51)
    shift = (seed // 7) % 151
    line_width = 5 + (seed % 7)
    stripe_count = 2 + (seed % 4)
    if variant in {0, 3}:
        panel_x = 1450 + (seed % 221)
        draw.rectangle((panel_x, 0, WIDTH, HEIGHT), fill=accent)
        draw.line((panel_x - 60, 120 + shift // 2, panel_x - 60, 2450 - shift // 3), fill=foreground, width=line_width)
        for index in range(stripe_count):
            y = 260 + index * 170 + (shift % 80)
            draw.line((panel_x + 80, y, WIDTH - 80, y), fill=foreground, width=max(3, line_width - 2))
    elif variant in {1, 5}:
        left = 110 + (shift % 90)
        top = 270 + (seed % 120)
        right = 2050 - (seed % 90)
        bottom = 2380 - (shift % 100)
        draw.rounded_rectangle((left, top, right, bottom), radius=42 + (seed % 35), outline=accent, width=line_width)
        draw.line((margin, 190 + (seed % 80), margin + 560 + (seed % 260), 190 + (seed % 80)), fill=accent, width=line_width + 6)
        for index in range(stripe_count):
            x = left + 100 + index * 180
            draw.line((x, bottom - 130, x + 70, bottom - 130), fill=accent, width=max(3, line_width - 1))
    else:
        diameter = 500 + (seed % 190)
        left = 1370 + (shift % 140)
        top = 230 + (seed % 180)
        draw.ellipse((left, top, left + diameter, top + diameter), outline=accent, width=line_width + 3)
        draw.line((margin, 2070 + (seed % 120), 1800 + (seed % 160), 2070 + (seed % 120)), fill=accent, width=line_width + 4)
        for index in range(stripe_count):
            y = top + 90 + index * 120
            draw.line((left + 90, y, left + diameter - 90, y), fill=accent, width=max(3, line_width - 2))
    label = f"{str(blueprint.get('pillar', 'CAPTAPRONTO')).upper()}  /  {str(blueprint.get('format', 'EDITORIAL')).upper()}"
    draw.text((margin, 150 + (seed % 35)), label[:48], font=_font(34, True), fill=accent)
    headline = str(blueprint.get('headline', '')).strip()
    headline_size = 112 + (seed % 25)
    headline_font = _font(headline_size if variant not in {2, 4} else headline_size - 8, True)
    headline_width = 1160 + (seed % 190)
    _draw_wrapped(draw, headline, (margin, 500 + (seed % 70)), headline_font, foreground, headline_width, 24 + (seed % 10))
    body = str(blueprint.get('body', '')).strip()
    _draw_wrapped(draw, body, (margin, 1400 + (seed % 80)), _font(48 + (seed % 9)), foreground, 1030 + (seed % 150), 16 + (seed % 8))
    rule_y = 1980 + (seed % 80)
    draw.line((margin, rule_y, margin + 520 + (seed % 220), rule_y), fill=accent, width=line_width + 3)
    draw.text((margin, rule_y + 80), 'CAPTAPRONTO', font=_font(48, True), fill=foreground)
    draw.text((margin, rule_y + 150), 'MÉTODO PARA CAPTADORES IMOBILIÁRIOS', font=_font(26), fill=foreground)
    _draw_discreet_logo(draw, 2010, 2550, foreground)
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
