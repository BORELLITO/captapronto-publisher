"""CAPTAPRONTO V1: approved-art-bound, PHOTO-FIRST preview renderer and vetoes.

One historically HUMAN_APPROVED published carousel is an aesthetic *reference*,
not six independent approvals. All outputs are unapproved review candidates.
The old public/automated publisher is not modified by this module.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

from scripts.auto_premium_design import W, H, DesignQualityError
from scripts.auto_premium_design import make_frames
from scripts.visual_source_memory import canonical_source_page

ROOT = Path(__file__).resolve().parents[1]
LOCK_PATH = "content/creative_style_lock_v1.json"
BASELINE_PATH = "content/approved_batches/2026-11-18.json"
VERSION = "approved-photo-editorial-v1"
ACC = "@metodocaptapronto"
FULL_BLEED = "FULL_BLEED_PHOTOGRAPH_SERIF_WHITE_ORANGE"
ORANGE = "#FF8B25"
OFFWHITE = "#F7F4EA"
MARGIN = 165
SCENE_TERMS = (
    "house", "home", "residential", "property", "building", "apartment",
    "facade", "architecture", "street", "office", "meeting", "business",
    "real estate", "entrance", "door", "interior", "agent", "professional",
    "office desk", "work desk", "workplace",
)
GENERIC_WRITING = (
    "random text", "writing text", "random writing", "handwritten text",
    "generic paper", "text paper", "office supplies", "blank notebook",
)
# User-approved editorial reference shows specific, grounded professional
# scenes. Panoramas/skyline fills are too generic for instructional posts.
UNSUITABLE_WIDE_SCENES = (
    "panoramic view", "panorama", "urban landscape", "city skyline",
    "cityscape", "rooftops", "rooftop view", "aerial view",
)
# A loose title keyword ('house', 'home', 'residential') previously let a
# photographed rural Gurung house through for a professional urban real-estate
# lesson. Specific visual scene is now mandatory for EVERY topic, not price only.
# Metadata is a conservative veto, never proof of visual suitability.
PROFESSIONAL_SCENE_PHRASES = (
    "residential facade", "residential street", "building entrance",
    "house exterior", "front facade", "property exterior",
    "office interior", "office meeting", "business meeting",
    "real estate office", "real estate agent", "modern residential",
    "contemporary residential", "modern architecture",
    "contemporary architecture", "modern office", "modern workplace",
    "professional meeting", "client meeting", "workplace meeting",
    "modern apartment building", "closed residential gate",
    "real estate camera", "camera near property",
    "residential neighborhood", "street intersection",
    "vacant property exterior", "closed storefront",
    "for sale sign", "property sale notice",
    # Photographic evidence for NOTETAKING topics; never permit an empty
    # office or meeting room to stand in for an actual note-taking object.
    "pen lying on a notebook", "pen on a notebook", "notebook with pen",
    "notebook and pen", "open notebook", "notes on paper",
)
# Verification checkpoint: 2026-11-19 run scene-veto against real external sources.
RURAL_TOURISM_CONTEXT = (
    "traditional house", "traditional home", "rural", "countryside",
    "country house", "farmhouse", "village", "mountain", "high hill",
    "himalaya", "forest", "tourist", "travel destination", "heritage",
    "ancient", "temple", "gurung", "sikkim",
)
# Editorial relevance must be judged against the actual TOPIC, not merely
# whether a photograph looks vaguely related to real estate. A generic
# residential street is not a suitable visual for "Anotar não basta".
TOPIC_SCENE_REQUIREMENTS = {
    # Absence of scene evidence must veto these sensitive editorial topics.
    # This is a conservative text-metadata filter, not visual/rights approval.
    "primeira-observacao": (
        "residential street", "residential facade", "building entrance",
        "house exterior", "property exterior", "modern apartment building",
    ),
    "portao-fechado": (
        "closed residential gate", "building entrance", "house exterior",
    ),
    "rota-ineficiente": (
        "residential street", "residential neighborhood", "street intersection",
    ),
    "foto-sem-consentimento": (
        "real estate camera", "camera near property",
    ),
    "sinal-sem-prova": (
        "vacant property exterior", "closed storefront",
    ),
    "placa-desatualizada": (
        "for sale sign", "property sale notice",
    ),
    "caderno-desorganizado": (
        "pen lying on a notebook", "pen on a notebook", "notebook with pen",
        "notebook and pen", "open notebook", "notes on paper",
    ),
    "processo-sem-notas": (
        "pen lying on a notebook", "pen on a notebook", "notebook with pen",
        "notebook and pen", "open notebook", "notes on paper",
    ),
    "preparo-documental": (
        "office desk", "work desk", "office interior", "real estate office",
        "office meeting", "meeting table", "modern office space",
    ),
    "silencio-proprietario": (
        "client meeting", "professional meeting", "business meeting",
        "office meeting", "real estate office", "building entrance",
    ),
    "parceria-corretor": (
        "client meeting", "professional meeting", "business meeting",
        "office meeting", "real estate office",
    ),
    "promessa-preco": (
        "modern residential", "contemporary residential", "residential facade",
        "front facade", "property exterior", "real estate office",
        "modern architecture", "contemporary architecture",
        "modern apartment building",
    ),
}


# The editorial sequence is topic-specific, not a repeating 06/06 CTA.
CTA_BY_TOPIC = {
    "primeira-observacao": "O OLHAR VEM ANTES DA PLACA",
    "portao-fechado": "RESPEITE A PORTA FECHADA",
    "pergunta-invasiva": "PRIMEIRO, GANHE CONFIANÇA",
    "rota-ineficiente": "PLANEJE O PRÓXIMO TRAJETO",
    "promessa-preco": "VALOR EXIGE RESPONSABILIDADE",
    "silencio-proprietario": "RESPEITE O TEMPO DE CADA UM",
    "caderno-desorganizado": "ORGANIZAÇÃO FAZ DIFERENÇA",
    "dados-sem-verificar": "CONFIRME ANTES DE AFIRMAR",
    "retorno-sem-contexto": "CADA CONVERSA TEM CONTEXTO",
    "risco-exposicao": "PROTEJA O QUE É PRIVADO",
    "recusa-clara": "UMA NEGATIVA TAMBÉM ORIENTA",
    "parceria-corretor": "PAPÉIS CLAROS, MELHOR REPASSE",
    "foto-sem-consentimento": "CONSENTIMENTO VEM PRIMEIRO",
    "sinal-sem-prova": "UM SINAL NÃO É PROVA",
    "placa-desatualizada": "A DISPONIBILIDADE MUDA",
    "checklist-extenso": "PERGUNTE APENAS O ESSENCIAL",
    "horario-abordagem": "RESPEITE O MOMENTO",
    "lead-nao-qualificado": "INTERESSE PRECISA DE CONTEXTO",
    "preparo-documental": "PREPARE A CONVERSA",
    "observacao-e-fato": "SEPARE O QUE SABE",
    "descricao-generalista": "DETALHES REAIS IMPORTAM",
    "processo-sem-notas": "BOAS NOTAS MANTÊM CONTEXTO",
    "expectativa-irreal": "NÃO PROMETA O QUE NÃO SABE",
    "reabordagem": "RETOME COM MOTIVO",
}


class StyleLockError(ValueError):
    pass


def _normalize(raw: str) -> str:
    s = unicodedata.normalize("NFKD", str(raw)).casefold()
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", s).split())


def load_style_lock(root: Path = ROOT) -> dict:
    try:
        config = json.loads((root / LOCK_PATH).read_text(encoding="utf-8"))
        baseline = json.loads((root / BASELINE_PATH).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise StyleLockError("Missing/invalid approved baseline or style lock.") from exc
    anchor = config.get("approved_reference") or {}
    if (config.get("schema_version") != 1
            or config.get("project_id") != "CAPTAPRONTO_ONE_ENGINE_EXCLUSIVO"
            or config.get("account") != ACC
            or config.get("style_lock_version") != VERSION
            or anchor.get("post_id") != baseline.get("post_id")
            or anchor.get("batch_id") != baseline.get("batch_id")
            or baseline.get("account") != ACC
            or baseline.get("status") != "HUMAN_APPROVED"
            or baseline.get("published") is not True
            or baseline.get("media_type") != "CAROUSEL"
            or anchor.get("approved_unit_count") != 1
            or anchor.get("evidence_not_six_independent_votes") is not True):
        raise StyleLockError("Approved brand reference provenance modified.")
    blobs = [item.get("git_blob_sha") for item in baseline.get("slide_files", [])]
    if (len(blobs) != 6
            or blobs != anchor.get("expected_slide_blob_sha")
            or len(set(blobs)) != 6
            or any(not re.fullmatch(r"[0-9a-f]{40}", str(v)) for v in blobs)):
        raise StyleLockError("Approved media evidence changed or incomplete.")
    bad = config.get("rejected_examples")
    if not isinstance(bad, list) or len(bad) < 1:
        raise StyleLockError("User-rejected photo/scene references absent.")
    pages, ids = set(), set()
    for row in bad:
        if (row.get("decision") != "USER_REJECTED_VISUAL"
                or row.get("publication") != "NOT_PUBLISHED"
                or row.get("reference_use") != "NEGATIVE_VETO_ONLY"
                or not re.fullmatch(r"[0-9a-f]{64}", str(row.get("original_sha256", "")))):
            raise StyleLockError("Rejected reference has been promoted or corrupted.")
        pages.add(canonical_source_page(row["source_page"]))
        ids.add(str(row["source_id"]))
    # Assistant diagnostic vetoes are NOT labeled as user judgments.
    diagnostic = config.get("diagnostic_source_quarantine", [])
    if not isinstance(diagnostic, list):
        raise StyleLockError("Diagnostic quarantine has invalid schema.")
    for row in diagnostic:
        if (row.get("status") != "ASSISTANT_VISUAL_DIAGNOSTIC_ONLY"
                or row.get("publication") != "NOT_PUBLISHED"
                or not re.fullmatch(r"[0-9a-f]{64}", str(row.get("original_sha256", "")))):
            raise StyleLockError("Diagnostic negative misclassified as user approval.")
        pages.add(canonical_source_page(row["source_page"]))
        ids.add(str(row["source_id"]))
    config["_blocked_pages"] = pages
    config["_blocked_ids"] = ids
    config["_anchor_digest_sha256"] = hashlib.sha256(
        "|".join(blobs).encode("ascii")
    ).hexdigest()
    return config



def has_topic_scene_evidence(title: str, topic_id: str | None) -> bool:
    """Conservative text-only veto, NEVER final aesthetic or rights approval.

    Used identically by the source selector and a held same-date correction
    so a source replacement cannot bypass the current editorial scene rules.
    """
    required = TOPIC_SCENE_REQUIREMENTS.get(topic_id)
    return (not required or
            any(phrase in _normalize(title) for phrase in required))


def eligible_sources(candidates: list[dict], state: dict, lock: dict,
                     brief: dict | None = None) -> list[dict]:
    """Reject obvious scene mismatches; no model declares visual or rights approval."""
    used = {
        str(source_id)
        for row in state.get("history", [])
        for source_id in row.get("source_photo_ids", [])
        if source_id
    }
    used_pages = set()
    for row in state.get("history", []):
        for page in row.get("source_pages", []):
            try:
                used_pages.add(canonical_source_page(page))
            except ValueError:
                continue
    found_ids, found_pages = set(), set()
    kept = []
    for item in candidates:
        if not isinstance(item, dict):
            continue
        sid = str(item.get("id") or "")
        title = _normalize(item.get("title") or "")
        try:
            url = canonical_source_page(str(item.get("source_page") or ""))
        except ValueError:
            continue
        if (not sid or sid in used or sid in lock["_blocked_ids"]
                or url in used_pages or url in lock["_blocked_pages"]
                or sid in found_ids or url in found_pages):
            continue
        if any(term in title for term in GENERIC_WRITING + UNSUITABLE_WIDE_SCENES + RURAL_TOURISM_CONTEXT):
            continue
        # Require a contextual professional scene rather than a generic noun.
        # In the future this veto can be supplemented with trusted picture
        # understanding, but never self-authorize a final aesthetic release.
        if not any(phrase in title for phrase in PROFESSIONAL_SCENE_PHRASES):
            continue
        # Conservative evidence-only semantic gate for known failure topics.
        # Unlisted topics still need manual visual review; metadata can be wrong.
        topic = brief.get("topic_id") if isinstance(brief, dict) else None
        if not has_topic_scene_evidence(item.get("title") or "", topic):
            continue
        found_ids.add(sid)
        found_pages.add(url)
        kept.append(item)
    return kept


def _dhash(photo: Image.Image) -> int:
    im = ImageOps.grayscale(photo).resize((9, 8), Image.Resampling.BILINEAR)
    pixels = list(im.getdata())
    digest = 0
    for y in range(8):
        for x in range(8):
            digest = (digest << 1) | int(pixels[y * 9 + x] > pixels[y * 9 + x + 1])
    return digest


def assert_distinct_photos(photos: list[Image.Image]) -> None:
    hashes = [_dhash(photo) for photo in photos]
    for i, a in enumerate(hashes):
        for j in range(i + 1, len(hashes)):
            if (a ^ hashes[j]).bit_count() <= 5:
                raise StyleLockError("Visually repeated source photography, including renamed copies.")


def audit_nonflat_photo_field(final_jpeg: Image.Image) -> dict:
    """Independent pixels: catch the actual 20-Nov flat right-panel failure.

    Checked against all six real approved historical JPEGs, whose same-region
    luminance SD is >= 30; the rejected split-panel JPEG scored 0.0.
    This is only a conservative panel veto, NOT an aesthetic approval model.
    """
    if final_jpeg.size != (W, H):
        raise StyleLockError("Final JPEG dimensions do not match approved reference.")
    region = final_jpeg.crop((
        round(.68*W), round(.42*H), round(.83*W), round(.58*H)
    )).convert("L")
    from PIL import ImageStat
    sd = ImageStat.Stat(region).stddev[0]
    if sd <= 2.0:
        raise StyleLockError("STYLE_LOCK_VETO: flat image panel repeats rejected aesthetic.")
    return {"right_middle_luma_stddev": round(sd, 2),
            "flat_panel_veto_passed": True, "aesthetic_approved": False}


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    face = "LiberationSerif-Bold.ttf" if bold else "LiberationSerif-Regular.ttf"
    choice = [
        f"/usr/share/fonts/truetype/liberation2/{face}",
        f"/usr/share/fonts/truetype/liberation/{face}",
        "/usr/share/fonts/truetype/dejavu/" + ("DejaVuSerif-Bold.ttf" if bold else "DejaVuSerif.ttf"),
    ]
    for path in choice:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    raise StyleLockError("Serif font unavailable; do not silently revert to sans-serif.")


def _sans(size: int) -> ImageFont.FreeTypeFont:
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"):
        if Path(f).is_file():
            return ImageFont.truetype(f, size)
    raise StyleLockError("Footer font missing.")


def _wrap(draw: ImageDraw.ImageDraw, words: str, font: ImageFont.FreeTypeFont,
          max_width: int) -> list[str]:
    lines, line = [], ""
    for word in words.strip().split():
        proposed = (line + " " + word).strip()
        if draw.textlength(proposed, font=font) > max_width:
            if not line:
                raise StyleLockError("One word exceeds image safe width.")
            lines.append(line)
            line = word
        else:
            line = proposed
    if line:
        lines.append(line)
    return lines


def _draw_big_title(draw: ImageDraw.ImageDraw, text: str, x: int, y: int,
                    width: int) -> tuple[int, dict]:
    # The approved reference has a dominant SERIF title with an orange close.
    words = text.strip().replace("\n", " ").split()
    if not words or len(words) > 15:
        raise StyleLockError("Unbounded headline.")
    # Orange is an emphasis, not a full orange plate.
    accent = words[-1]
    white = " ".join(words[:-1])
    for size in range(200, 133, -5):
        font = _font(size)
        try:
            lines = _wrap(draw, white, font, width) if white else []
            tail = _wrap(draw, accent, font, width)
        except StyleLockError:
            continue
        all_lines = lines + tail
        pitch = size + 25
        bottom = y + pitch * len(all_lines)
        if len(all_lines) <= 4 and bottom <= 1550:
            for n, line in enumerate(all_lines):
                draw.text((x, y + n*pitch), line, font=font,
                          fill=ORANGE if n >= len(lines) else OFFWHITE,
                          stroke_width=0)
            return bottom, {"font_family": "serif", "font_px": size,
                            "lines": len(all_lines), "rect": [x, y, x + width, bottom]}
    raise StyleLockError("Approved-style headline does not fit 4 readable lines.")


def _draw_support(draw: ImageDraw.ImageDraw, text: str, x: int, y: int,
                  width: int) -> dict:
    for size in range(114, 64, -4):
        font = _font(size, bold=False)
        try:
            lines = _wrap(draw, text.strip(), font, width)
        except StyleLockError:
            continue
        pitch = size + 19
        bottom = y + pitch * len(lines)
        if len(lines) <= 4 and bottom <= 2300:
            for n, line in enumerate(lines):
                draw.text((x, y + n*pitch), line, font=font, fill=OFFWHITE,
                          stroke_width=4, stroke_fill=(8, 14, 15))
            return {"font_family": "serif", "font_px": size,
                    "lines": len(lines), "rect": [x, y, x+width, bottom],
                    "contrast_stroke_px": 4}
    raise StyleLockError("Support text cannot fit editorial safe area.")


def _photographic_base(photo: Image.Image, index: int) -> Image.Image:
    """Preserve a real full-bleed photo under a smooth, localized petrol vignette.

    The newest user-approved visual *direction* needs a dark text corner,
    visible architecture and an understated footer. This is not permission
    to substitute synthesized scenery for a licensed source photograph.
    """
    base = ImageOps.fit(photo.convert("RGB"), (W, H), method=Image.Resampling.LANCZOS)
    base = ImageEnhance.Color(base).enhance(0.93)
    base = ImageEnhance.Contrast(base).enhance(1.08)
    # Render the mask small and upscale smoothly: no 12px horizontal bands,
    # no flat fill, and much less darkening of the photograph on the right.
    gw, gh = 144, 180
    low_mask = Image.new("L", (gw, gh))
    pixels = low_mask.load()
    for iy in range(gh):
        yn = iy / (gh - 1)
        top = max(0.0, 1.0 - yn / 0.62) ** 1.15
        footer = max(0.0, (yn - 0.79) / 0.21) ** 1.45
        for ix in range(gw):
            xn = ix / (gw - 1)
            left = max(0.0, 1.0 - xn) ** 1.1
            pixels[ix, iy] = min(222, round(
                92 * top + 143 * top * left + 153 * footer
            ))
    mask = low_mask.resize((W, H), Image.Resampling.BICUBIC)
    petrol = Image.new("RGB", (W, H), (7, 31, 39))
    out = Image.composite(petrol, base, mask)
    petrol.close()
    mask.close()
    low_mask.close()
    base.close()
    return out


def render_style_locked_preview(
    brief: dict, photos: list[Image.Image], out: Path, *, lock: dict
) -> tuple[list[dict], list[dict]]:
    """Create review-only 4:5 JPEGs; no "approval" or publication semantics."""
    if brief.get("account") != ACC or lock.get("style_lock_version") != VERSION:
        raise StyleLockError("Wrong project or style lock.")
    typ = brief.get("media_type")
    count = 1 if typ == "IMAGE" else 6 if typ == "CAROUSEL" else 0
    if count == 0 or len(photos) != count:
        raise StyleLockError("Each slide needs one *distinct* source photo.")
    assert_distinct_photos(photos)
    frames = make_frames(brief)
    if len(frames) != count:
        raise StyleLockError("Canonical editorial narrative count inconsistent.")
    if typ == "CAROUSEL":
        topic = brief.get("topic_id")
        if topic not in CTA_BY_TOPIC:
            raise StyleLockError("No topic-specific CTA; refuse generic repeated wording.")
        frames[-1] = dict(frames[-1], headline=CTA_BY_TOPIC[topic])
    out.mkdir(parents=True, exist_ok=True)
    slides, diagnostics = [], []
    for i, (frame, photo) in enumerate(zip(frames, photos), 1):
        canvas = _photographic_base(photo, i)
        draw = ImageDraw.Draw(canvas)
        # Variants retain common identity while varying optical geometry.
        x = 160 if i % 3 != 2 else 240
        top = 215 if i % 3 == 1 else 310 if i % 3 == 2 else 255
        width = W - x - 155
        title_end, title_meta = _draw_big_title(
            draw, frame["headline"], x, top, width
        )
        # Keep support above the busy photo region while respecting title bounds.
        # The approved refined hierarchy puts the rule directly under the
        # title, not hundreds of pixels lower. Dynamic height still accommodates
        # longer headlines without overlapping the supporting paragraph.
        accent_y = max(title_end + 65, 730)
        if accent_y + 180 >= 2300:
            raise StyleLockError("Editorial hierarchy collided with footer.")
        draw.rounded_rectangle((x, accent_y, x + 160, accent_y + 12),
                               radius=5, fill=ORANGE)
        body_y = accent_y + 75
        support_meta = _draw_support(draw, frame["body"], x, body_y, width)
        # The CP icon always comes from the approved canonical avatar asset.
        # Improve ONLY the held IMAGE footer; preserve CAROUSEL visual geometry.
        from carousel_renderer import _official_brand_icon
        footer = "CAPTAPRONTO"
        note = "E-book para captadores imobiliários"
        icon_x = 160
        if typ == "IMAGE":
            # At 360px mobile: 100px icon -> 16.7px; brand 76px -> 12.7px;
            # note 64px -> 10.7px. Two optical lines, no heavy black outline.
            icon_px, brand_px, note_px, stroke_px = 100, 76, 64, 1
            footer_y, note_y = 2418, 2502
            word_x = icon_x + icon_px + 24
            brand_font, note_font = _sans(brand_px), _sans(note_px)
            if (draw.textbbox((word_x, footer_y), footer, font=brand_font)[2] >= W-155
                    or draw.textbbox((word_x, note_y), note, font=note_font)[2] >= W-155
                    or draw.textbbox((word_x, note_y), note, font=note_font)[3] >= H-120):
                raise StyleLockError("Mobile-first brand footer exceeds approved safe area.")
            icon = _official_brand_icon().resize(
                (icon_px, icon_px), Image.Resampling.LANCZOS
            )
            canvas.paste(icon, (icon_x, footer_y + 22), icon)
            icon.close()
            draw.text((word_x, footer_y), footer, font=brand_font, fill=OFFWHITE,
                      stroke_width=stroke_px, stroke_fill=(8, 14, 15))
            dot_x = word_x + draw.textlength(footer, font=brand_font) + 24
            draw.ellipse((dot_x, footer_y + 31, dot_x + 16, footer_y + 47),
                         fill=ORANGE)
            draw.text((word_x, note_y), note, font=note_font, fill=OFFWHITE,
                      stroke_width=stroke_px, stroke_fill=(8, 14, 15))
            footer_meta = {
                "layout": "TWO_LINE_MOBILE_FIRST_IMAGE_ONLY",
                "font_px": brand_px, "note_font_px": note_px,
                "contrast_stroke_px": stroke_px, "official_avatar_icon_px": icon_px,
                "brand_y": footer_y, "note_y": note_y, "logo_source": "OFFICIAL_AVATAR",
                "reference_only": True,
            }
        else:
            # Avoid changing the carousel's approved-reference composition.
            icon = _official_brand_icon().resize((76, 76), Image.Resampling.LANCZOS)
            brand_font, note_font = _sans(58), _sans(52)
            footer_y = 2498
            canvas.paste(icon, (icon_x, footer_y - 4), icon)
            icon.close()
            word_x = icon_x + 95
            draw.text((word_x, footer_y), footer, font=brand_font, fill=OFFWHITE,
                      stroke_width=3, stroke_fill=(8, 14, 15))
            dot_x = word_x + draw.textlength(footer, font=brand_font) + 25
            draw.ellipse((dot_x, footer_y + 24, dot_x + 16, footer_y + 40),
                         fill=ORANGE)
            note_x = dot_x + 39
            if note_x + draw.textlength(note, font=note_font) >= W - 155:
                raise StyleLockError("Brand footer too wide for approved safe area.")
            draw.text((note_x, footer_y + 3), note, font=note_font, fill=OFFWHITE,
                      stroke_width=3, stroke_fill=(8, 14, 15))
            footer_meta = {
                "layout": "LEGACY_SINGLE_ROW_CAROUSEL",
                "font_px": 58, "note_font_px": 52,
                "contrast_stroke_px": 3, "official_avatar_icon_px": 76,
                "logo_source": "OFFICIAL_AVATAR", "reference_only": True,
            }
        path = out / f"slide_{i:02d}.jpg"
        canvas.save(path, format="JPEG", quality=92, subsampling=0, optimize=True)
        canvas.close()
        with Image.open(path) as finished:
            if finished.format != "JPEG" or finished.size != (W, H):
                raise StyleLockError("Output JPEG is not true 2160x2700.")
            finished.verify()
        # Image.verify() may close fp; reopen the exact same encoded JPEG
        # to audit *pixels*, not the producer's in-memory canvas.
        with Image.open(path) as verified_pixels:
            pixel_audit = audit_nonflat_photo_field(verified_pixels)
        raw = path.read_bytes()
        digest = hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()
        slides.append({"index": i, "path": path.as_posix(), "git_blob_sha": digest})
        diagnostics.append({
            "role": frame["role"], "geometry_passed": True, "source_photo_index": i-1,
            "style_lock_version": VERSION, "approved_reference_sha256": lock["_anchor_digest_sha256"],
            "full_bleed_photo": True, "dominant_flat_panel": False,
            "serif_headline": True, "photo_unique_in_unit": True,
            "release_approved": False,
            "pixel_audit": pixel_audit,
            "text_metrics": [title_meta, support_meta],
            "footer_metrics": footer_meta,
            "art_direction": {
                "reference": "USER_APPROVED_2026_11_19_REFINED_DIRECTION_ONLY",
                "overlay": "SMOOTH_LOCAL_PETROL_VIGNETTE",
                "text_rule_y": accent_y,
                "publication_approved": False,
            },
        })
    return slides, diagnostics
