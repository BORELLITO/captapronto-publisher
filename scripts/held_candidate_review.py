"""Prepare an UNSIGNED review package from one private CAPTAPRONTO candidate ZIP.

This is a separate review tool. It never sets release flags, writes back to
GitHub, opens Meta, signs HMAC, stages media or interprets machine QA as approval.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import re
import sys
import zipfile
from pathlib import Path

from PIL import Image
from io import BytesIO

ACCOUNT = "@metodocaptapronto"
STATUS = "REVIEW_PENDING_NOT_APPROVED"
HEX = re.compile(r"[0-9a-f]{64}\Z")
DAY = re.compile(r"20\d{2}-\d{2}-\d{2}\Z")


class ReviewPacketError(ValueError):
    pass


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _json(raw: bytes) -> dict:
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ReviewPacketError("INVALID_CANDIDATE_JSON") from exc
    if not isinstance(value, dict):
        raise ReviewPacketError("INVALID_CANDIDATE_OBJECT")
    return value


def build_packet(artifact: Path, output: Path) -> dict:
    """Validate original bytes BEFORE writing independent-review copies."""
    with zipfile.ZipFile(artifact) as archive:
        if archive.testzip() is not None:
            raise ReviewPacketError("CORRUPT_ZIP_CRC")
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ReviewPacketError("DUPLICATE_ZIP_PATH")
        if any(x.startswith("/") or "\\" in x or
               any(part in ("", ".", "..") for part in x.split("/"))
               for x in names):
            raise ReviewPacketError("UNSAFE_ZIP_PATH")
        manifests = [x for x in names if re.fullmatch(
            r"20\d{2}-\d{2}-\d{2}/candidate\.json", x)]
        if len(manifests) != 1:
            raise ReviewPacketError("EXACTLY_ONE_DATED_CANDIDATE_REQUIRED")
        candidate_path = manifests[0]
        day = candidate_path.split("/")[0]
        report = _json(archive.read(candidate_path))
        media = report.get("media")
        if (
            report.get("account") != ACCOUNT
            or report.get("status") != STATUS
            or report.get("post_id") != f"captapronto-{day}-001"
            or report.get("format") != "IMAGE"
            or report.get("can_publish") is not False
            or report.get("can_stage") is not False
            or report.get("can_sign_visual_release") is not False
            or not isinstance(media, list) or len(media) != 1
        ):
            raise ReviewPacketError("CANDIDATE_RELEASE_OR_IDENTITY_UNSAFE")
        row = media[0]
        if not isinstance(row, dict) or row.get("index") != 1:
            raise ReviewPacketError("CANDIDATE_MEDIA_INDEX_INVALID")
        original_name, mobile_name = row.get("original"), row.get("mobile")
        if original_name != "slide_01.jpg" or mobile_name != "mobile_01.jpg":
            raise ReviewPacketError("CANDIDATE_IMAGE_NAME_INVALID")
        for key in ("original_sha256", "mobile_sha256"):
            if not isinstance(row.get(key), str) or not HEX.fullmatch(row[key]):
                raise ReviewPacketError("CANDIDATE_SHA_INVALID")
        srcs = report.get("sources_unverified_for_release")
        if not isinstance(srcs, list) or len(srcs) != 1:
            raise ReviewPacketError("SOURCE_PROVENANCE_NOT_BOUNDED")
        source = srcs[0]
        if not isinstance(source, dict) or (
            source.get("license_name") != "CC0"
            or source.get("provider") != "WordPress Photo Directory"
            or not re.fullmatch(
                r"https://wordpress\.org/photos/photo/[a-f0-9]{10}/",
                str(source.get("source_page") or "")
            )
        ):
            raise ReviewPacketError("SOURCE_LICENSE_DECLARATION_INVALID")
        caption = report.get("caption_draft")
        if not isinstance(caption, str) or not caption.strip():
            raise ReviewPacketError("EMPTY_CAPTION")
        requirements = report.get("review_requirements")
        if not isinstance(requirements, dict) or any(
            requirements.get(key) != "PENDING" for key in (
                "independent_final_art_qa", "mobile_and_canonical_logo",
                "source_scene_fit", "rights_and_personality",
                "factual_claim_review", "no_repetition"
            )
        ):
            raise ReviewPacketError("REVIEW_GATE_PREAPPROVED_OR_INVALID")
        if _sha(caption.encode("utf-8")) != requirements.get("caption_exact_sha256"):
            raise ReviewPacketError("CAPTION_DIGEST_MISMATCH")
        originals = []
        for name, key, dimensions in (
            (original_name, "original_sha256", (2160, 2700)),
            (mobile_name, "mobile_sha256", (360, 450)),
        ):
            item = f"{day}/{name}"
            if item not in names:
                raise ReviewPacketError("CANDIDATE_IMAGE_MISSING")
            info = archive.getinfo(item)
            if info.file_size > 18_000_000:
                raise ReviewPacketError("IMAGE_TOO_LARGE")
            raw = archive.read(item)
            if _sha(raw) != row[key]:
                raise ReviewPacketError("IMAGE_DIGEST_MISMATCH")
            with Image.open(BytesIO(raw)) as image:
                if image.format != "JPEG" or image.size != dimensions:
                    raise ReviewPacketError("IMAGE_ENCODING_OR_GEOMETRY_INVALID")
                image.verify()
            originals.append(raw)
    request = {
        "account": ACCOUNT, "post_id": report["post_id"],
        "format": "IMAGE", "status": "PENDING_INDEPENDENT_REVIEW",
        "original_sha256": row["original_sha256"],
        "mobile_sha256": row["mobile_sha256"],
        "caption_sha256": _sha(caption.encode("utf-8")),
        "source_page": source["source_page"],
        "photographer_claim": source.get("artist"),
        "license_claim": "CC0_DECLARED_NOT_INDEPENDENTLY_CLEARED",
        "reviewer": None, "reviewed_at": None,
        "checks": {x: None for x in (
            "photo_topic_coherence", "mobile_360px_legibility",
            "hierarchy_optical_balance", "brand_logo_correct",
            "no_clipped_text", "caption_factual_safety",
            "photo_and_personality_rights", "originality_nonrepetition"
        )},
        "can_publish": False, "can_stage": False,
        "can_sign_visual_release": False,
        "not_approval": True,
    }
    payload = base64.b64encode(originals[1]).decode("ascii")
    source_ref = html.escape(source["source_page"], quote=True)
    page = f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>CAPTAPRONTO — revisão pendente</title>
<style>body{{font:16px system-ui;background:#f7f4ea;color:#13292d;margin:0;padding:24px}}
main{{max-width:680px;margin:auto}}img{{width:min(100%,360px);height:auto;display:block;margin:18px auto}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:white;padding:16px;line-height:1.5}}
small{{color:#6b4940}}h1{{font-size:1.35rem}}</style></head>
<body><main><h1>CAPTAPRONTO • Revisão pendente</h1>
<p><strong>Sem aprovação e sem publicação.</strong> Compare também o JPEG original 2160×2700.</p>
<img alt="Prévia exata de 360 por 450 pixels" src="data:image/jpeg;base64,{payload}">
<h2>Legenda exata</h2><pre>{html.escape(caption)}</pre>
<p><strong>Fonte declarada:</strong> <a href="{source_ref}">{source_ref}</a></p>
<small>Origem e licença requerem revisão independente. Este HTML não aprova, assina ou publica.</small>
</main></body></html>"""
    output.mkdir(parents=True, exist_ok=True)
    (output / "original_2160x2700.jpg").write_bytes(originals[0])
    (output / "mobile_360x450.jpg").write_bytes(originals[1])
    (output / "caption.txt").write_text(caption, encoding="utf-8")
    (output / "review_request_unsigned.json").write_text(
        json.dumps(request, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "review_offline.html").write_text(page, encoding="utf-8")
    return {"status": request["status"], "post_id": request["post_id"],
            "original_sha256": row["original_sha256"],
            "mobile_sha256": row["mobile_sha256"],
            "caption_sha256": request["caption_sha256"],
            "can_publish": False}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(build_packet(args.artifact, args.out)))
        return 0
    except (ReviewPacketError, OSError, ValueError, zipfile.BadZipFile) as exc:
        print("REVIEW_PACKET_BLOCKED: " + str(exc)[:160], file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
