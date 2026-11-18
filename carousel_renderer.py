from __future__ import annotations

import io
import base64
from functools import lru_cache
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


@lru_cache(maxsize=1)
def _official_brand_icon() -> Image.Image:
    """Derive the official CP icon from the approved CAPTAPRONTO avatar, without a background."""
    encoded = (Path(__file__).resolve().parent / 'content' / 'brand_avatar.png.b64').read_text(encoding='ascii').strip()
    original = Image.open(io.BytesIO(base64.b64decode(encoded))).convert('RGBA')
    if original.size != (1080, 1080):
        raise RuntimeError('Logo oficial CAPTAPRONTO não tem as dimensões aprovadas.')
    icon = original.crop((310, 265, 771, 726))
    alpha = Image.new('L', icon.size, 0)
    ImageDraw.Draw(alpha).rounded_rectangle((1, 1, icon.width - 2, icon.height - 2), radius=122, fill=255)
    icon.putalpha(alpha)
    return icon.resize((64, 64), Image.Resampling.LANCZOS)


def _draw_discreet_logo(canvas: Image.Image, draw: ImageDraw.ImageDraw, right_x: int, y: int, fill: str) -> None:
    """Marca oficial derivada do avatar aprovado: ícone CP + wordmark, sem placa ou contador."""
    icon = _official_brand_icon()
    wordmark = 'CAPTAPRONTO'
    font = _font(32, True)
    word_width = int(draw.textlength(wordmark, font=font))
    left = right_x - icon.width - 16 - word_width
    canvas.paste(icon, (left, y - 12), icon)
    draw.text((left + icon.width + 16, y + 2), wordmark, font=font, fill=fill)


def _footer(canvas: Image.Image, draw: ImageDraw.ImageDraw, fill: str = OFFWHITE) -> None:
    """Rodapé canônico: apenas marca e posicionamento, sem paginação."""
    draw.line((150, 2470, 1680, 2470), fill=ORANGE, width=4)
    draw.text((150, 2550), 'E-BOOK PARA CAPTADORES IMOBILIÁRIOS', font=_font(30), fill=fill)
    _draw_discreet_logo(canvas, draw, 1680, 2547, fill)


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
    """Single-topic editorial slide. Every claim comes from the selected blueprint."""
    canvas, draw, foreground = _slide_base(index, variant)
    frames = blueprint.get('carousel_slides')
    if isinstance(frames, list) and len(frames) == total - 1:
        frame = frames[index - 1]
    else:
        headline = str(blueprint.get('headline', '')).strip()
        body = str(blueprint.get('body', '')).strip()
        turn = str(blueprint.get('turn', '')).strip()
        fallback = [
            {'eyebrow': 'CONTEXTO', 'headline': body, 'body': headline},
            {'eyebrow': 'O PONTO CENTRAL', 'headline': headline, 'body': body},
            {'eyebrow': 'A LEITURA', 'headline': turn, 'body': body},
            {'eyebrow': 'A VIRADA', 'headline': headline, 'body': turn},
            {'eyebrow': 'PRÓXIMO PASSO', 'headline': 'CONTINUE COM MAIS CLAREZA.', 'body': cta.replace(' ✅', '')},
        ]
        frame = fallback[index - 1]

    eyebrow = str(frame.get('eyebrow') or 'CAPTAPRONTO').upper().strip()
    headline = str(frame.get('headline') or '').strip()
    body = str(frame.get('body') or '').strip()
    if not headline:
        raise RuntimeError('Slide sem headline individualizada.')
    # A faixa laranja do layout 1 começa em x=1830, com guia em x=1780.
    # Reservar 110px antes da guia para nenhum texto entrar na decoração.
    left, max_width = 160, (1450 if variant == 1 else 1680)
    draw.text((left, 220), eyebrow[:40], font=_font(38, True), fill=ORANGE)
    draw.line((left, 340, 900, 340), fill=ORANGE, width=8)
    headline_font = _font(110, True)
    lines = _wrap(draw, headline, headline_font, max_width)
    safe_right = 1700 if variant == 1 else 1980
    if not lines or any(left + draw.textlength(line, font=headline_font) > safe_right for line in lines):
        raise RuntimeError('Headline invade a área de respiro do slide.')
    main_end = _draw_wrapped(draw, headline, (left, 565), headline_font, foreground, max_width, 28)
    if main_end > 1410:
        raise RuntimeError('Headline de slide ultrapassou a área segura.')
    if body:
        body_start = max(1520, main_end + 130)
        body_end = _draw_wrapped(draw, body, (left, body_start), _font(57), foreground, max_width - 140, 22)
        if body_end > 2320:
            raise RuntimeError('Texto de apoio ultrapassou a área segura.')
    draw.line((left, 2250, 760, 2250), fill=ORANGE, width=7)
    _footer(canvas, draw, foreground)
    return canvas


def _cover_seed(post_id: str, blueprint: dict[str, Any], asset: dict[str, Any]) -> int:
    token = f"{post_id}:{blueprint.get('id', '')}:{asset.get('id', '')}"
    return sum((index + 1) * ord(char) for index, char in enumerate(token))


def _cover_variant(post_id: str, blueprint: dict[str, Any], asset: dict[str, Any]) -> int:
    return _cover_seed(post_id, blueprint, asset) % 6


def _serif(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        '/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf',
        '/usr/share/fonts/truetype/liberation2/LiberationSerif-Regular.ttf',
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    raise RuntimeError('Fonte editorial serifada não disponível; não usar fallback com cara de template.')


def _premium_photo_cover_canvas(post_id: str, blueprint: dict[str, Any], asset: dict[str, Any]) -> tuple[Image.Image, int]:
    """Clean, human-approved documentary direction. No left sidebar, HUD or synthetic geometry."""
    if not asset.get('premium_source') or not asset.get('source_sha256') or not asset.get('scene_dhash'):
        raise RuntimeError('A nova capa exige fotografia premium inédita com hashes de origem.')
    photo = _cover(asset['image_url']).convert('RGBA')
    seed = _cover_seed(post_id, blueprint, asset)
    variant = seed % 4
    wash = Image.new('RGBA', photo.size, (0, 0, 0, 0))
    pixels = ImageDraw.Draw(wash)
    # Optical darkroom-style exposure correction, rather than a corporate side panel.
    for y in range(0, 1190, 5):
        alpha = int(175 * max(0, 1 - y / 1350))
        pixels.rectangle((0, y, WIDTH, y + 5), fill=(8, 16, 18, alpha))
    pixels.rectangle((0, 2470, WIDTH, HEIGHT), fill=(8, 16, 18, 120))
    canvas = Image.alpha_composite(photo, wash).convert('RGB')
    draw = ImageDraw.Draw(canvas)
    x = (155, 175, 160, 185)[variant]
    y = (260, 275, 285, 255)[variant]
    width = WIDTH - x - 175
    headline = str(blueprint['headline']).strip().rstrip('.').upper()
    font_size = 138 if len(headline) <= 32 else (122 if len(headline) <= 48 else 100)
    title_font = _serif(font_size)
    lines = _wrap(draw, headline, title_font, width)
    if not 1 <= len(lines) <= 3:
        raise RuntimeError('Headline longa demais para a composição premium 4:5.')
    for line_no, line in enumerate(lines):
        if draw.textlength(line, font=title_font) > width:
            raise RuntimeError('Título ultrapassa margem de segurança.')
        draw.text((x, y), line, font=title_font, fill=ORANGE if line_no == len(lines)-1 else OFFWHITE, stroke_width=0)
        y += font_size + 27
    y += 45
    draw.line((x, y, x + 150, y), fill=ORANGE, width=8)
    y += 78
    support = str(blueprint['body']).strip()
    support_font = _serif(60)
    body_lines = _wrap(draw, support, support_font, width - 140)
    if len(body_lines) > 3:
        raise RuntimeError('Apoio longo demais para a arte premium; reduzir copy.')
    for line in body_lines:
        draw.text((x, y), line, font=support_font, fill=OFFWHITE)
        y += 78
    if y > 1300:
        raise RuntimeError('Texto da arte invade a área fotográfica.')
    draw.text((155, 2575), 'E-book para captadores imobiliários', font=_font(35), fill=OFFWHITE)
    _draw_discreet_logo(canvas, draw, 2000, 2568, OFFWHITE)
    return canvas, variant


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
    _draw_discreet_logo(canvas, draw, panel_right - 120, 2550, OFFWHITE)
    return canvas, variant


def _render_cover_canvas(post_id: str, blueprint: dict[str, Any], asset: dict[str, Any]) -> tuple[Image.Image, int]:
    if asset.get('premium_source') is True:
        return _premium_photo_cover_canvas(post_id, blueprint, asset)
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
    _draw_discreet_logo(canvas, draw, 2010, 2550, foreground)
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
