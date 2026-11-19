"""Premium photo-first editorial layouts with machine-checkable typography bounds.

No generated faces, no fake property listings, no unsupported statistics.
No slide counters. This is geometrical QA, not an aesthetic-human certification.
"""
from __future__ import annotations

import hashlib
import io
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageStat

from carousel_renderer import _font, _official_brand_icon
from scripts.auto_premium_narrative import topic_frames

W, H = 2160, 2700
PETROL = "#123B43"
INK = "#101719"
WHITE = "#F5F1E9"
ORANGE = "#E56A35"
TEXT_ORANGE_ON_LIGHT = "#A9401D"  # contrast > 5:1 on off-white
TEXT_ORANGE_ON_DARK = "#FFAE7A"   # contrast > 6:1 on petrol
MIN_MOBILE_BODY_PX = 12
MARGIN = 155
MAX_RIGHT = W - MARGIN
MAX_BOTTOM = H - MARGIN


class DesignQualityError(ValueError):
    pass


def _text_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, width: int) -> list[str]:
    lines = []
    for paragraph in text.split("\n"):
        words = paragraph.split()
        current = ""
        for word in words:
            trial = (current + " " + word).strip()
            if draw.textlength(trial, font=font) > width:
                if current:
                    lines.append(current)
                    current = word
                else:
                    raise DesignQualityError("Palavra ultrapassa área tipográfica.")
            else:
                current = trial
        if current:
            lines.append(current)
    return lines


def _headline(draw: ImageDraw.ImageDraw, text: str, x: int, y: int, max_width: int,
              max_height: int, fill: str, preferred: int = 122, min_size: int = 66) -> dict:
    if not text or len(text) > 105:
        raise DesignQualityError("Headline ausente ou excessivamente longa.")
    for size in range(preferred, min_size - 1, -4):
        font = _font(size, True)
        try:
            lines = _text_lines(draw, text, font, max_width)
        except DesignQualityError:
            continue
        gap = int(size * 0.30)
        end = y + len(lines) * (size + gap)
        if len(lines) <= 4 and end <= y + max_height and end <= 2430:
            if x < MARGIN or x + max_width > MAX_RIGHT or y < 145:
                raise DesignQualityError("Headline fora da área segura.")
            for idx, line in enumerate(lines):
                draw.text((x, y + idx * (size + gap)), line, font=font, fill=fill)
            return {"rect": [x, y, x + max_width, end], "font_size": size, "lines": len(lines)}
    raise DesignQualityError("Texto da headline não cabe em até 4 linhas legíveis.")


def _body(draw: ImageDraw.ImageDraw, text: str, x: int, y: int, max_width: int,
          max_height: int, fill: str, preferred: int = 60) -> dict:
    if not text or len(text) > 230:
        raise DesignQualityError("Texto de apoio ausente ou excessivo.")
    for size in range(max(preferred, MIN_MOBILE_BODY_PX * 6), MIN_MOBILE_BODY_PX * 6 - 1, -3):
        font = _font(size)
        try:
            lines = _text_lines(draw, text, font, max_width)
        except DesignQualityError:
            continue
        gap = int(size * 0.32)
        end = y + len(lines) * (size + gap)
        if len(lines) <= 5 and end <= y + max_height and end <= 2420:
            if x < MARGIN or x + max_width > MAX_RIGHT or y < 145:
                raise DesignQualityError("Texto de apoio fora da área segura.")
            for idx, line in enumerate(lines):
                draw.text((x, y + idx * (size + gap)), line, font=font, fill=fill)
            return {"rect": [x, y, x + max_width, end], "font_size": size, "lines": len(lines)}
    raise DesignQualityError("Texto de apoio não cabe na hierarquia legível.")


def _photo(img: Image.Image, box: tuple[int, int, int, int], *, centering=(0.5, 0.5)) -> Image.Image:
    w, h = box[2] - box[0], box[3] - box[1]
    return ImageOps.fit(img, (w, h), Image.Resampling.LANCZOS, centering=centering)


def _logo(canvas: Image.Image, fill: str, y: int = 2510) -> None:
    draw = ImageDraw.Draw(canvas)
    # Official mark only; restrained; original visual identity is not regenerated.
    # 57px in the 2160px master gives a ~9.5px wordmark at mobile 360px.
    # Previous 33px master = 5.5px at mobile and was visually too small.
    icon = _official_brand_icon().resize((82, 82), Image.Resampling.LANCZOS)
    font = _font(57, True)
    label = "CAPTAPRONTO"
    t_width = round(draw.textlength(label, font=font))
    start = MAX_RIGHT - t_width - 112
    canvas.paste(icon, (start, y - 14), icon)
    # The right-aligned transparent wordmark may sit over the photo rather
    # than the declared panel color. Sample actual underlying JPEG pixels
    # and choose legible ink (without adding a background plate).
    sample_box = (start + 100, y, MAX_RIGHT, min(H, y + 80))
    luminance = ImageStat.Stat(canvas.crop(sample_box).convert("L")).mean[0]
    foreground = PETROL if luminance >= 132 else WHITE
    draw.text((start + 100, y), label, fill=foreground, font=font)


def _base(color: str) -> Image.Image:
    return Image.new("RGB", (W, H), color)


def _accent(draw: ImageDraw.ImageDraw, x: int, y: int, width: int = 280) -> None:
    draw.rounded_rectangle((x, y, x + width, y + 9), radius=4, fill=ORANGE)


def _eyebrow(draw: ImageDraw.ImageDraw, label: str, x: int, y: int,
             color: str = TEXT_ORANGE_ON_DARK) -> None:
    text = label.upper()[:35]
    if x < MARGIN or y < 140:
        raise DesignQualityError("Etiqueta editorial fora da área segura.")
    for size in (66, 63, 60, 57):
        font = _font(size, True)
        if x + draw.textlength(text, font=font) <= MAX_RIGHT:
            draw.text((x, y), text, font=font, fill=color)
            return
    raise DesignQualityError("Etiqueta editorial grande demais para o espaço.")


def make_frames(brief: dict) -> list[dict]:
    hook = str(brief["hook_draft"]).rstrip(".")
    boundary = str(brief["factual_boundary"]).rstrip(".") + "."
    if len(hook) > 90 or len(boundary) > 210:
        raise DesignQualityError("Briefing excede os limites de um post editorial.")
    if brief["media_type"] == "IMAGE":
        return [{"role": "single", "eyebrow": "UM OLHAR DE CAMPO",
                 "headline": hook, "body": boundary}]
    details = topic_frames(brief["topic_id"])
    if len(details) != 4:
        raise DesignQualityError("Progressão editorial incompleta.")
    return [
        {"role": "cover", "eyebrow": "ANTES DA PRÓXIMA CAPTAÇÃO", "headline": hook,
         "body": boundary},
        {"role": "context", "eyebrow": "O QUE OBSERVAR",
         "headline": details[0][0], "body": details[0][1]},
        {"role": "tension", "eyebrow": "UM CUIDADO ESSENCIAL",
         "headline": details[1][0], "body": details[1][1]},
        {"role": "interpretation", "eyebrow": "O MÉTODO NA PRÁTICA",
         "headline": details[2][0], "body": details[2][1]},
        {"role": "turn", "eyebrow": "POSTURA PROFISSIONAL",
         "headline": details[3][0], "body": details[3][1]},
        {"role": "cta", "eyebrow": "CAPTAPRONTO",
         "headline": "MAIS CRITÉRIO. MENOS IMPROVISO.",
         "body": "Explore o método CAPTAPRONTO. Link na bio."},
    ]


def render_frame(frame: dict, photos: list[Image.Image], index: int, seed: str) -> tuple[Image.Image, dict]:
    if not photos:
        raise DesignQualityError("Nenhuma fotografia licenciada disponível.")
    layout_key = int(hashlib.sha256(seed.encode("utf-8")).hexdigest()[:4], 16)
    p0, p1, p2 = photos[0], photos[min(1, len(photos)-1)], photos[min(2, len(photos)-1)]
    role = frame["role"]
    fields = []
    source_index = {"single": 0, "cover": 0, "context": 1, "tension": 2}.get(role)
    if role in {"single", "cover"}:
        flip = layout_key % 2 == 1
        canvas = _base(PETROL)
        px1, px2 = (0, 870) if flip else (1310, W)
        canvas.paste(_photo(p0, (px1, 0, px2, H), centering=(0.57, 0.5)), (px1, 0))
        draw = ImageDraw.Draw(canvas)
        textx, textw = (1030, 960) if flip else (155, 990)
        _eyebrow(draw, frame["eyebrow"], textx, 420)
        fields.append(_headline(draw, frame["headline"], textx, 690, textw, 750, WHITE, preferred=115))
        fields.append(_body(draw, frame["body"], textx, 1660, textw, 520, WHITE, preferred=84))
        _accent(draw, textx, 2260)
        _logo(canvas, WHITE)
    elif role == "context":
        canvas = _base(WHITE)
        canvas.paste(_photo(p1, (1150, 290, 2010, 1480)), (1150, 290))
        draw = ImageDraw.Draw(canvas)
        _eyebrow(draw, frame["eyebrow"], 155, 310, color=TEXT_ORANGE_ON_LIGHT)
        fields.append(_headline(draw, frame["headline"], 155, 640, 885, 690, INK, preferred=122))
        _accent(draw, 155, 1440)
        fields.append(_body(draw, frame["body"], 155, 1670, 1720, 560, INK, preferred=84))
        _logo(canvas, PETROL)
    elif role == "tension":
        canvas = _base(INK)
        canvas.paste(_photo(p2, (0, 0, W, 1450), centering=(0.5, 0.52)), (0, 0))
        draw = ImageDraw.Draw(canvas)
        draw.rectangle((0, 1400, W, H), fill=INK)
        _eyebrow(draw, frame["eyebrow"], 170, 1550)
        fields.append(_headline(draw, frame["headline"], 170, 1790, 1800, 330, WHITE, preferred=115))
        fields.append(_body(draw, frame["body"], 170, 2090, 1750, 320, WHITE, preferred=84))
        _logo(canvas, WHITE)
    elif role == "interpretation":
        # Intentional typographic pause: photo p1 was already used on context.
        # The former repeated photo made six slides look templated.
        canvas = _base(WHITE)
        draw = ImageDraw.Draw(canvas)
        draw.rectangle((0, 0, 640, H), fill=PETROL)
        draw.rectangle((520, 850, 526, 1850), fill=ORANGE)
        _eyebrow(draw, frame["eyebrow"], 780, 450, color=TEXT_ORANGE_ON_LIGHT)
        fields.append(_headline(draw, frame["headline"], 780, 770, 1220, 520, INK, preferred=115))
        _accent(draw, 780, 1490)
        fields.append(_body(draw, frame["body"], 780, 1700, 1190, 570, INK, preferred=84))
        _logo(canvas, PETROL)
    elif role == "turn":
        # A strong editorial interlude, not a second copy of photograph p2.
        canvas = _base(PETROL)
        draw = ImageDraw.Draw(canvas)
        draw.rectangle((160, 460, 1970, 470), fill=ORANGE)
        _eyebrow(draw, frame["eyebrow"], 160, 910)
        fields.append(_headline(draw, frame["headline"], 160, 1240, 1830, 540, WHITE, preferred=110))
        fields.append(_body(draw, frame["body"], 160, 1970, 1810, 350, WHITE, preferred=84))
        _logo(canvas, WHITE)
    elif role == "cta":
        # Final is an uncluttered brand finish; no photo repetition or 06/06.
        canvas = _base(WHITE)
        draw = ImageDraw.Draw(canvas)
        draw.rectangle((155, 650, 2005, 660), fill=PETROL)
        _eyebrow(draw, frame["eyebrow"], 170, 950, color=TEXT_ORANGE_ON_LIGHT)
        fields.append(_headline(draw, frame["headline"], 170, 1310, 1800, 520, INK, preferred=112))
        fields.append(_body(draw, frame["body"], 170, 2070, 1710, 310, PETROL, preferred=84))
        _accent(draw, 170, 2450, 360)
        _logo(canvas, PETROL)
    else:
        raise DesignQualityError("Papel visual desconhecido.")
    if any(box["rect"][0] < MARGIN or box["rect"][2] > MAX_RIGHT
           or box["rect"][3] > 2430 for box in fields):
        raise DesignQualityError("Composição excede a área segura.")
    return canvas, {
        "role": role, "typography": fields, "geometry_passed": True,
        "source_photo_index": source_index,
    }


def render_approved_media(brief: dict, photos: list[Image.Image], output_dir: Path) -> tuple[list[dict], list[dict]]:
    frames = make_frames(brief)
    if len(frames) != (1 if brief["media_type"] == "IMAGE" else 6):
        raise DesignQualityError("Quantidade de slides não corresponde ao formato.")
    output_dir.mkdir(parents=True, exist_ok=True)
    slides, geometry = [], []
    for index, frame in enumerate(frames, 1):
        canvas, metrics = render_frame(frame, photos, index,
                                       brief["post_id"] + ":" + brief["visual"]["layout_id"])
        path = output_dir / f"slide_{index:02d}.jpg"
        canvas.save(path, format="JPEG", quality=91, subsampling=0, optimize=True)
        with Image.open(path) as opened:
            if opened.size != (W, H) or opened.format != "JPEG":
                raise DesignQualityError("Falha de exportação do slide JPEG.")
        data = path.read_bytes()
        git_digest = hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()
        slides.append({"index": index, "path": path.as_posix(), "git_blob_sha": git_digest})
        geometry.append(metrics)
        canvas.close()
    return slides, geometry
