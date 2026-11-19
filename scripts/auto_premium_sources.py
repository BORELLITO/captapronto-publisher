"""Find original-looking reference photography with independently verifiable reuse rights.

This module never publishes anything. Source rights must be verified BEFORE download.
WordPress Photo Directory CC0 is preferred; Wikimedia CC0/PD or strictly
attributed commercial CC BY is a fallback. Never assert that a
photograph depicts the actual client, property, neighborhood or a Brazilian town.
"""
from __future__ import annotations

import hashlib
import html
import io
import json
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

from PIL import Image, ImageOps

from scripts.openverse_cc0 import search_wordpress_cc0
from scripts.visual_source_memory import load_visual_source_vetoes, veto_source

COMMONS_API = "https://commons.wikimedia.org/w/api.php"
# Wikimedia requires an identifiable User-Agent, not Python's default agent.
USER_AGENT = ("CaptaProntoPublisher/1.0 (+https://github.com/BORELLITO/captapronto-publisher; "
              "licensed-educational-illustrations; automated-request-rate-low)")
MAX_DOWNLOAD_BYTES = 16_000_000
SEARCH_TERMS = {
    "rua": ["door", "house", "residential", "street"],
    "comportamento": ["door", "office desk", "house", "notebook"],
    "erros": ["office desk", "notebook", "door", "house"],
    "preparacao": ["office desk", "notebook", "house", "door"],
    "posicionamento": ["office desk", "notebook", "desk", "paper"],
    "metodo": ["office desk", "notebook", "desk", "paper"],
    "pratica": ["house", "office desk", "door", "notebook"],
}
DEFAULT_TERMS = ["house", "office desk", "door", "notebook"]

# A search engine may return valid CC photographs unrelated to the user's topic.
# Title relevance is a MINIMUM filter, not evidence of visual suitability.
TOPICAL_TITLE_TERMS = (
    "residential", "apartment", "house", "housing", "street", "facade",
    "façade", "front door", "wooden door", "entrance door",
    "building entrance", "residence", "housing estate",
    "notebook", "notepad", "writing desk", "office desk",
    "work desk", "stationery", "paper notes", "office interior",
    "office workspace", "pencil", "pen and paper", "floor plan",
)
EXCLUDED_SCENE_TERMS = (
    "galaxy", "milky way", "spitzer", "nebula", "planet", "astronomy",
    "constellation", "deep sky", "space telescope", "star field",
    "institut de france", "institute of france", "museum", "cathedral",
    "orchid", "flower bouquet", "bouquet", "botanical", "medical",
    "victorian", "monastery", "temple", "ruins", "palace", "tomb",
    "historic sculpture", "church", "military", "police",
)


def title_context_relevant(title: str) -> bool:
    """Conservative lexical prefilter; real visual QA remains a separate veto."""
    normalized = " ".join(str(title or "").casefold().replace("_", " ").split())
    if any(term in normalized for term in EXCLUDED_SCENE_TERMS):
        return False
    return any(term in normalized for term in TOPICAL_TITLE_TERMS)


class AssetSourceError(RuntimeError):
    pass


def fetch_json(url: str, params: dict) -> dict:
    query = urlencode(params)
    req = Request(f"{url}?{query}", headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urlopen(req, timeout=22) as response:
        payload = response.read(2_000_001)
    if len(payload) > 2_000_000:
        raise AssetSourceError("Wikimedia API returned excessive metadata.")
    return json.loads(payload.decode("utf-8"))


def clean_text(raw: str, max_chars: int = 120) -> str:
    no_html = re.sub(r"<[^>]*>", " ", str(raw or ""))
    no_entities = html.unescape(no_html)
    normalized = re.sub(r"\s+", " ", no_entities).strip()
    normalized = re.sub(r"[\x00-\x1f\x7f]", "", normalized)
    return normalized[:max_chars] or "Autor não indicado"


def license_allowed(ext: dict) -> bool:
    short = clean_text((ext.get("LicenseShortName") or {}).get("value", "")).upper()
    uri = str((ext.get("LicenseUrl") or {}).get("value", "")).replace(
        "http://creativecommons.org/", "https://creativecommons.org/", 1
    )
    copyright_flag = str((ext.get("Copyrighted") or {}).get("value", "")).lower()
    if short in {"CC0", "CC0 1.0"} and uri.startswith("https://creativecommons.org/publicdomain/zero/1.0"):
        return True
    if short in {"PUBLIC DOMAIN", "PD", "PD-SELF"} and copyright_flag in {"false", "0"}:
        return True
    # CC BY permits commercial adaptation with clear author, license, source
    # and modification notice. Exclude -SA, -ND, -NC and ambiguous labels.
    if short in {"CC BY 2.0", "CC BY 3.0", "CC BY 4.0"}:
        version = short.rsplit(" ", 1)[-1]
        if uri.startswith(f"https://creativecommons.org/licenses/by/{version}"):
            return bool(str((ext.get("Artist") or {}).get("value") or "").strip())
    return False


def candidate_from_api(page: dict, disallowed: set[str]) -> dict | None:
    info = (page.get("imageinfo") or [None])[0] or {}
    meta = info.get("extmetadata") or {}
    title = str(page.get("title") or "")
    if not title.startswith("File:") or not title.lower().endswith((".jpg", ".jpeg")):
        return None
    if not title_context_relevant(title[5:]):
        return None
    if not license_allowed(meta):
        return None
    if int(info.get("width") or 0) < 1500 or int(info.get("height") or 0) < 1000:
        return None
    if info.get("mime") != "image/jpeg":
        return None
    # Exclude deliberate photographs of people, ads, brand marks and unfit media.
    if any(x in title.lower() for x in (
        "portrait", "selfie", "people", "person", "wedding", "woman", "man ",
        "police", "soldier", "child", "face", "crowd", "poster", "logo", "banner",
        "advertisement", "screenshot", "watermark", "album", "newspaper",
        "mosque", "islamic", "siwa", "fez", "egypt", "morocco", "marrakech",
        "cathedral", "temple", "church", "medieval", "ancient", "ruin",
        "allegedly", "human skin", "violence", "hospital", "cemetery",
    )):
        return None
    sha1 = str(info.get("sha1") or "").lower()
    if not re.fullmatch("[0-9a-f]{40}", sha1) or sha1 in disallowed:
        return None
    url = str(info.get("thumburl") or info.get("url") or "")
    if urlparse(url).scheme != "https" or urlparse(url).netloc != "upload.wikimedia.org":
        return None
    attribution = clean_text((meta.get("Artist") or {}).get("value") or "", 100)
    source = "https://commons.wikimedia.org/wiki/" + title.replace(" ", "_")
    license_name = clean_text((meta.get("LicenseShortName") or {}).get("value") or "", 40)
    return {
        "id": sha1,
        "title": clean_text(title[5:], 100),
        "source_page": source,
        "download_url": url,
        "width": int(info["width"]),
        "height": int(info["height"]),
        "license_name": license_name,
        "license_url": str((meta.get("LicenseUrl") or {}).get("value") or "").replace(
            "http://creativecommons.org/", "https://creativecommons.org/", 1
        ),
        "artist": attribution,
        "provider": "Wikimedia Commons",
    }


def search_wikimedia_sources(terms: list[str], blocked: set[str], required: int, date_key: str,
                             fetcher=fetch_json) -> list[dict]:
    """Retain Wikimedia legacy as a fail-closed secondary licensed source."""
    found: dict[str, dict] = {}
    for term in terms:
        try:
            result = fetcher(COMMONS_API, {
                "action": "query", "format": "json", "formatversion": "2",
                "generator": "search", "gsrsearch": term,
                "gsrnamespace": 6, "gsrlimit": 40,
                "prop": "imageinfo",
                "iiprop": "url|size|mime|sha1|extmetadata",
                "iiurlwidth": 2400, "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist|Copyrighted",
            })
        except (HTTPError, URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError):
            continue
        for page in (result.get("query") or {}).get("pages") or []:
            candidate = candidate_from_api(page, blocked)
            if candidate:
                found[candidate["id"]] = candidate
        if len(found) >= required * 6:
            break
    if len(found) < required:
        raise AssetSourceError("Sem fotografias relevantes com licença permitida em quantidade suficiente; não publicar.")
    # Stable daily rotation without relying on API result ordering.
    choices = sorted(found.values(), key=lambda item: hashlib.sha256(
        f"{date_key}:{item['id']}".encode("utf-8")
    ).hexdigest())
    # Keep extra candidates so a broken external image does not fail a whole day.
    return choices[:min(len(choices), required + 5)]


def search_sources(terms: list[str], blocked: set[str], required: int, date_key: str) -> list[dict]:
    """Search WordPress Photo Directory CC0 first; fallback to Commons if short.

    Both providers are rights-filtered discovery mechanisms. No image is
    published based on source metadata alone; independent review remains required.
    """
    if required < 1 or required > 6:
        raise AssetSourceError("Número de fotos fora dos limites de busca.")
    memory = load_visual_source_vetoes()
    items = [item for item in search_wordpress_cc0(terms, blocked, required, date_key)
             if not veto_source(item, memory)]
    if len(items) >= required:
        return items
    try:
        commons = search_wikimedia_sources(terms, blocked, required, date_key)
    except AssetSourceError:
        commons = []
    commons = [item for item in commons if not veto_source(item, memory)]
    by_id = {photo["id"]: photo for photo in [*items, *commons]}
    output = sorted(
        by_id.values(),
        key=lambda item: hashlib.sha256((date_key + ":" + item["id"]).encode()).hexdigest(),
    )
    if len(output) < required:
        raise AssetSourceError("Fontes CC0/Commons insuficientes com contexto e direitos válidos; não publicar.")
    return output[:required + 5]


def download_photograph(source: dict, opener=urlopen) -> Image.Image:
    url = source["download_url"]
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in {"upload.wikimedia.org", "pd.w.org"}:
        raise AssetSourceError("Origem fotográfica não autorizada.")
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with opener(req, timeout=42) as response:
        final_url = response.geturl() if hasattr(response, "geturl") else url
        if urlparse(final_url).scheme != "https" or urlparse(final_url).hostname not in {
            "upload.wikimedia.org", "pd.w.org",
        }:
            raise AssetSourceError("Redirecionamento para host de imagem não autorizado.")
        data = response.read(MAX_DOWNLOAD_BYTES + 1)
    if not data or len(data) > MAX_DOWNLOAD_BYTES:
        raise AssetSourceError("Arquivo remoto ausente ou demasiado grande.")
    image = Image.open(io.BytesIO(data))
    if image.width * image.height > 24_000_000:
        image.close()
        raise AssetSourceError("Imagem remota excede limite de pixels seguro.")
    if image.format != "JPEG":
        raise AssetSourceError("Fonte remota não é JPEG real.")
    image = ImageOps.exif_transpose(image).convert("RGB")
    if min(image.size) < 950:
        raise AssetSourceError("Imagem de origem com detalhe insuficiente.")
    return image


def load_usable_photographs(candidates: list[dict], count: int,
                            downloader=download_photograph) -> tuple[list[dict], list[Image.Image]]:
    """Try alternate licensed sources if a provider image fails to download."""
    # Defense in depth: callers cannot bypass search-time quarantine.
    memory = load_visual_source_vetoes()
    selected, images = [], []
    for source in candidates:
        if len(images) >= count:
            break
        if veto_source(source, memory):
            continue
        try:
            image = downloader(source)
        except (AssetSourceError, HTTPError, URLError, TimeoutError, OSError, ValueError):
            continue
        if min(image.size) < 950:
            image.close()
            continue
        selected.append(source)
        images.append(image)
    if len(images) != count:
        for image in images:
            image.close()
        raise AssetSourceError("Fotografias licenciadas baixadas insuficientes após tentativas alternativas.")
    return selected, images
