"""Prepare tomorrow's CAPTAPRONTO art as a private review-only CI artifact.

Reuses the canonical topic, licensed-source discovery, renderer and caption
without touching approved_batches, approved_media, queue, ledger or Meta.
A preview never turns into AUTO_QA_APPROVED / HUMAN_APPROVED.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.auto_premium import blocked_source_ids, create_caption, read_json
from scripts.candidate_memory import (
    CandidateMemoryError, retrieve_history, repeat_findings,
    enrich_state, enforce_source_photo_reuse,
)
from scripts.creative_style_lock import _dhash
from scripts.auto_premium_design import DesignQualityError
from scripts.creative_style_lock import (
    StyleLockError, VERSION as STYLE_VERSION, eligible_sources, load_style_lock,
    has_topic_scene_evidence, TOPIC_SCENE_REQUIREMENTS, render_style_locked_preview,
)
from scripts.auto_premium_sources import (
    AssetSourceError, SEARCH_TERMS, DEFAULT_TERMS, download_photograph,
    load_usable_photographs, search_sources,
)
from scripts.editorial_brief import ANGLES, LAYOUTS, effective_editorial_state, make_brief
from scripts.curated_photo_library import (
    CuratedPhotoError, load_inventory, select_pinned, download_pinned,
)

TZ = ZoneInfo("America/Sao_Paulo")
REPORT_DIR = "reports/daily_creative_preview"
STATUS = "REVIEW_PENDING_NOT_APPROVED"


class CandidateError(RuntimeError):
    pass


def _config_ok(config: dict) -> None:
    policy = config.get("auto_publication") or {}
    if config.get("account") != "@metodocaptapronto":
        raise CandidateError("ACCOUNT_ISOLATION: project does not target @metodocaptapronto.")
    if (policy.get("enabled") is not False
            or policy.get("release_state") != "PUBLISH_HOLD"
            or (config.get("visual_engine") or {}).get("production_approval_gate")
            != "human_approved_only"):
        raise CandidateError("NOT_IN_REVIEW_ONLY_HOLD: refuse candidate generation outside hold.")


def _diagnostic(day: date, status: str, detail: str = "") -> dict:
    return {
        "schema_version": 1, "mode": "PRIVATE_REVIEW_CANDIDATE_ONLY",
        "status": status, "account": "@metodocaptapronto",
        "date": day.isoformat(), "post_id": f"captapronto-{day.isoformat()}-001",
        "detail": detail[:280], "can_publish": False,
        "can_stage": False, "can_sign_visual_release": False,
    }


def prepare_candidate(
    *, root: Path = ROOT, current: datetime | None = None,
    date_override: date | None = None, search=search_sources,
    download=download_photograph, candidate_history=None,
    curated_downloader=download_pinned, same_day_revision: bool = False,
) -> dict:
    now = (current or datetime.now(TZ)).astimezone(TZ)
    day = date_override or now.date() + timedelta(days=1)
    if not isinstance(day, date) or not now.date() <= day <= now.date() + timedelta(days=7):
        raise CandidateError("REVIEW_DATE_OUT_OF_WINDOW: only next seven days.")
    config = read_json(root / "content/editorial_config.json", {})
    _config_ok(config)
    base = root / REPORT_DIR
    base.mkdir(parents=True, exist_ok=True)
    path = base / day.isoformat()
    status_path = base / "latest_status.json"
    ledger = read_json(root / "state/published.json", {"published": {}})
    queue = read_json(root / "content/queue.json", {"posts": []})
    post_id = f"captapronto-{day.isoformat()}-001"
    if post_id in ledger.get("published", {}):
        result = _diagnostic(day, "ALREADY_PUBLISHED_NO_PREVIEW")
        status_path.write_text(json.dumps(result, indent=2) + "\n")
        return result
    if any(item.get("id") == post_id for item in queue.get("posts", [])):
        result = _diagnostic(day, "QUEUE_ALREADY_HAS_POST_NO_PREVIEW")
        status_path.write_text(json.dumps(result, indent=2) + "\n")
        return result
    if (root / "content/approved_batches" / f"{day.isoformat()}.json").exists():
        result = _diagnostic(day, "APPROVED_BATCH_ALREADY_EXISTS_NO_PREVIEW")
        status_path.write_text(json.dumps(result, indent=2) + "\n")
        return result
    if path.exists():
        manifest = path / "candidate.json"
        try:
            existing = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise CandidateError("Conflicting preview directory without valid manifest.") from exc
        if existing.get("post_id") != post_id or existing.get("status") != STATUS:
            raise CandidateError("Existing preview is not the expected held candidate.")
        return _diagnostic(day, "EXISTING_CANDIDATE_NOT_APPROVED")

    state = effective_editorial_state(
        read_json(root / "content/editorial_state.json", {"sequence": 0, "history": []}),
        queue, ledger,
    )
    # Candidate history is read-only and can never promote a previous draft.
    # The real Actions workflow enforces retrieval. Offline mock tests inject
    # bounded fake history; no repo data or credentials are required there.
    try:
        prior = (candidate_history if candidate_history is not None
                 else retrieve_history() if os.getenv("CAPTAPRONTO_REQUIRE_CANDIDATE_MEMORY") == "1"
                 else [])
    except CandidateMemoryError as exc:
        result = _diagnostic(day, "CANDIDATE_MEMORY_UNAVAILABLE_NO_PREVIEW", str(exc))
        status_path.write_text(json.dumps(result, indent=2) + "\n")
        return result
    # Re-render only the last UNAPPROVED candidate of this same calendar date.
    # Never silence vetoes from older publication days.
    same_date = [row for row in prior if row.get("post_id") == post_id]
    if same_day_revision and any(row.get("date") != day.isoformat() for row in same_date):
        result = _diagnostic(day, "REVISION_HISTORY_DATE_MISMATCH_NO_PREVIEW")
        status_path.write_text(json.dumps(result, indent=2) + "\n")
        return result
    anchor = same_date[0] if same_day_revision and same_date else None
    if anchor and (
        anchor.get("topic_id") not in {row[0] for row in ANGLES}
        or anchor.get("layout_id") not in {row[0] for row in LAYOUTS}
        or not isinstance(anchor.get("source_photo_ids"), list)
        or not 1 <= len(anchor["source_photo_ids"]) <= 6
        or len(set(anchor["source_photo_ids"])) != len(anchor["source_photo_ids"])
    ):
        result = _diagnostic(day, "REVISION_ANCHOR_INVALID_NO_PREVIEW")
        status_path.write_text(json.dumps(result, indent=2) + "\n")
        return result
    # Earlier same-date previews may be revised, never deemed published.
    veto_history = ([row for row in prior if row.get("post_id") != post_id]
                    if anchor else prior)
    # A same-date visual revision may keep its original source, but may NEVER
    # override evidence that the identical photo was used in an older date.
    # Report the cause before a topic-availability fallback hides it.
    if anchor:
        anchor_ids = set(anchor["source_photo_ids"])
        anchor_pages = set(anchor.get("source_pages") or [])
        for previous in veto_history:
            used_ids = set(previous.get("source_photo_ids") or [])
            used_pages = set(previous.get("source_pages") or [])
            if anchor_ids.intersection(used_ids) or anchor_pages.intersection(used_pages):
                result = _diagnostic(
                    day, "REVISION_SOURCE_UNAVAILABLE_NO_PREVIEW",
                    "SAME_DATE_ANCHOR_SOURCE_ALREADY_USED_ON_ANOTHER_DAY",
                )
                status_path.write_text(json.dumps(result, indent=2) + "\n")
                return result
    memory_state = enrich_state(state, veto_history)
    # Bind the positive style reference and exact photo catalog before choosing
    # a topic. A random topic must not force use of an irrelevant stock image.
    lock = load_style_lock(ROOT)
    try:
        catalog = (load_inventory(root)
                   if (root / "content/curated_photo_shortlist_v1.json").is_file()
                   else None)
    except CuratedPhotoError as exc:
        result = _diagnostic(day, "CURATED_LIBRARY_INVALID_NO_PREVIEW", str(exc))
        status_path.write_text(json.dumps(result, indent=2) + "\n")
        return result
    curated_image_planning = bool(
        catalog and memory_state.get("sequence", 0) % 2 == 0
        and any(e["status"] == "PINNED_SOURCE_FOR_REVIEW_ONLY"
                for e in catalog["entries"])
    )
    # Previously rejected/draft topics should influence creative selection,
    # never the official published sequence or ledger.
    excluded = ({row[0] for row in ANGLES if row[0] != anchor["topic_id"]}
                if anchor else set())
    for _ in range(25):
        try:
            brief = make_brief(
                day, memory_state, queue, ledger, config,
                excluded_topic_ids=excluded,
            )
        except ValueError:
            status = ("CURATED_LIBRARY_NO_FRESH_MATCHING_TOPIC_NO_PREVIEW"
                      if curated_image_planning else "REPEATED_EDITORIAL_NO_PREVIEW")
            result = _diagnostic(day, status, "NO_DISTINCT_TOPIC_REMAINING")
            status_path.write_text(json.dumps(result, indent=2) + "\n")
            return result
        repeats = repeat_findings(brief, veto_history)
        if repeats:
            excluded.add(brief["topic_id"])
            continue
        if curated_image_planning:
            # Pick an original, nonrepeated topic for which a pinned relevant
            # real photograph is available. No change to published sequence.
            if not select_pinned(catalog, brief, memory_state, lock, day.isoformat()):
                excluded.add(brief["topic_id"])
                continue
        break
    else:
        status = ("CURATED_LIBRARY_NO_FRESH_MATCHING_TOPIC_NO_PREVIEW"
                  if curated_image_planning else "REPEATED_EDITORIAL_NO_PREVIEW")
        result = _diagnostic(day, status, "EDITORIAL_ALTERNATIVES_EXHAUSTED")
        status_path.write_text(json.dumps(result, indent=2) + "\n")
        return result
    if anchor:
        # A same-date revision must preserve the chosen topic and layout.
        found = next(row for row in LAYOUTS if row[0] == anchor["layout_id"])
        brief["visual"]["layout_id"] = found[0]
        brief["visual"]["layout_direction"] = found[1]
        expected_count = 1 if brief["media_type"] == "IMAGE" else 6
        if len(anchor["source_photo_ids"]) != expected_count:
            result = _diagnostic(day, "REVISION_ANCHOR_MEDIA_COUNT_NO_PREVIEW")
            status_path.write_text(json.dumps(result, indent=2) + "\n")
            return result
    if (brief.get("status") != "BRIEF_ONLY_NOT_APPROVED"
            or brief.get("post_id") != post_id
            or brief.get("account") != "@metodocaptapronto"
            or brief.get("gates", {}).get("ready_to_publish") is not False):
        raise CandidateError("Editorial brief is not a safe unpublished draft.")
    # All new previews use the approved, SHA-bound photo-first baseline above.
    count = 1 if brief["media_type"] == "IMAGE" else 6
    terms = SEARCH_TERMS.get(brief["topic_pillar"], DEFAULT_TERMS)
    photos: list[Image.Image] = []
    try:
        # A pinned, source-specific, SHA-bound library is preferred over
        # searching random stock images. Unverified catalog entries do not
        # qualify. All pinned candidates remain REVIEW ONLY, NOT approved.
        try:
            curated = (select_pinned(
                catalog, brief, memory_state, lock, day.isoformat()
            ) if catalog is not None else [])
        except CuratedPhotoError as exc:
            result = _diagnostic(day, "CURATED_LIBRARY_INVALID_NO_PREVIEW", str(exc))
            status_path.write_text(json.dumps(result, indent=2) + "\n")
            return result
        source_selection = "DYNAMIC_UNCURATED_REVIEW_ONLY"
        replaced_scene_source_ids = None
        if anchor:
            pinned_by_id = {item["id"]: item for item in curated}
            source_ids = anchor["source_photo_ids"]
            if all(source_id in pinned_by_id for source_id in source_ids):
                curated = [pinned_by_id[source_id] for source_id in source_ids]
            else:
                # Exception limited to held, unpublished single-image revisions:
                # if a PREVIOUSLY CHOSEN source now fails an explicit topic-scene
                # rule, replace the SOURCE ONLY with a newly SHA-pinned and
                # topic-valid source. Preserve date, topic, copy and layout.
                # All other absent sources (revoked pin, quarantine, wrong
                # account or cross-day reuse) must remain blocked.
                existing_by_id = {
                    e["source_id"]: e for e in (catalog["entries"] if catalog else [])
                }
                original = existing_by_id.get(source_ids[0]) if len(source_ids) == 1 else None
                can_replace = (
                    count == 1
                    and original is not None
                    and original["status"] == "PINNED_SOURCE_FOR_REVIEW_ONLY"
                    and brief["topic_id"] in TOPIC_SCENE_REQUIREMENTS
                    and brief.get("hook_draft") == anchor.get("headline")
                    and anchor.get("source_pages") == [original["source_page"]]
                    and not has_topic_scene_evidence(
                        original["title"], brief["topic_id"]
                    )
                    and bool(curated)
                    and all(row["id"] != source_ids[0] for row in curated)
                )
                if not can_replace:
                    result = _diagnostic(day, "REVISION_SOURCE_UNAVAILABLE_NO_PREVIEW",
                                         "Same-date source cannot be substituted safely")
                    status_path.write_text(json.dumps(result, indent=2) + "\n")
                    return result
                replaced_scene_source_ids = list(source_ids)
                curated = curated[:1]
        if curated:
            if len(curated) < count:
                result = _diagnostic(day, "CURATED_LIBRARY_NEEDS_MORE_DISTINCT_SCENES_NO_PREVIEW",
                                     f"Have {len(curated)} pinned source(s); required {count}")
                status_path.write_text(json.dumps(result, indent=2) + "\n")
                return result
            sources = curated[:count]
            try:
                photos = [curated_downloader(row) for row in sources]
            except (CuratedPhotoError, AssetSourceError, OSError, ValueError) as exc:
                result = _diagnostic(day, "CURATED_SOURCE_INVALID_NO_PREVIEW", str(exc))
                status_path.write_text(json.dumps(result, indent=2) + "\n")
                return result
            source_selection = "PINNED_CURATED_SOURCE_SHA256_REVIEW_ONLY"
        else:
            # Provider's legacy keyword order sometimes returns only notebooks.
        # Retry two strictly professional/real-estate query families; do not
        # loosen CC0/rights, privacy, source or scene-fit vetoes to make a quota.
            keyword_groups = [
                terms,
                ["residential house", "house", "residential building", "facade"],
                ["architecture", "real estate", "office", "residential street"],
            ]
            combined = {}
            diagnostics = []
            for group in keyword_groups:
                try:
                    fresh = search(group, blocked_source_ids(state), count, day.isoformat())
                except AssetSourceError:
                    diagnostics.append("DISCOVERY_UNAVAILABLE")
                    continue
                for item in fresh:
                    combined[(str(item.get("id")), str(item.get("source_page")))] = item
                candidates = eligible_sources(list(combined.values()), memory_state, lock, brief=brief)
                if len(candidates) >= count:
                    break
                diagnostics.append(f"SCENE_VETO_REMAINING_{count-len(candidates)}")
            else:
                if not combined:
                    raise AssetSourceError(
                        "Source providers returned no licensed candidates after "
                        + str(len(keyword_groups)) + " search families."
                    )
                raise AssetSourceError(
                    "STYLE_LOCK_VETO: no sufficient distinct contextual photo sources after "
                    + str(len(keyword_groups)) + " source families; " + ",".join(diagnostics)
                )
            sources, photos = load_usable_photographs(candidates, count, download)
        try:
            current_photo_hashes = enforce_source_photo_reuse(photos, veto_history, _dhash)
        except CandidateMemoryError as exc:
            result = _diagnostic(day, "REPEATED_PHOTO_NO_PREVIEW", str(exc))
            status_path.write_text(json.dumps(result, indent=2) + "\n")
            return result
        caption = create_caption(brief, sources)
        # PREVIEW only: rights/scene/facts are still unverified.
        with tempfile.TemporaryDirectory(prefix=".private-preview-", dir=base) as tmp:
            scratch = Path(tmp) / "staging"
            slides, metrics = render_style_locked_preview(brief, photos, scratch, lock=lock)
            wanted = 1 if brief["media_type"] == "IMAGE" else 6
            if (len(slides) != wanted or not all(
                    m.get("geometry_passed") and m.get("full_bleed_photo")
                    and m.get("serif_headline") and not m.get("dominant_flat_panel")
                    and m.get("photo_unique_in_unit")
                    and m.get("style_lock_version") == STYLE_VERSION
                    and m.get("release_approved") is False for m in metrics)):
                raise CandidateError("STYLE_LOCK_VETO: rendered candidate diverges from approved reference.")
            media = []
            for index, row in enumerate(slides, 1):
                name = f"slide_{index:02d}.jpg"
                original = scratch / name
                content = original.read_bytes()
                with Image.open(original) as img:
                    if img.format != "JPEG" or img.size != (2160, 2700):
                        raise CandidateError("Rendered final JPEG geometry/encoding invalid.")
                    mobile = img.convert("RGB").resize((360, 450), Image.Resampling.LANCZOS)
                    thumb = scratch / f"mobile_{index:02d}.jpg"
                    mobile.save(thumb, format="JPEG", quality=92, optimize=True)
                    mobile.close()
                media.append({
                    "index": index, "original": name,
                    "original_sha256": hashlib.sha256(content).hexdigest(),
                    "mobile": thumb.name,
                    "mobile_sha256": hashlib.sha256(thumb.read_bytes()).hexdigest(),
                    "geometry_status": "DIAGNOSTIC_ONLY",
                })
            manifest = {
                **_diagnostic(day, STATUS),
                "format": brief["media_type"], "sequence_snapshot": brief["expected_sequence"],
                "topic_id": brief["topic_id"], "layout_id": brief["visual"]["layout_id"],
                "caption_draft": caption, "brief": brief, "media": media,
                "style_lock": {
                    "version": STYLE_VERSION,
                    "baseline_approved_unit_count": 1,
                    "approved_reference_sha256": lock["_anchor_digest_sha256"],
                    "render_diagnostics": metrics,
                    "status": "MATCHES_MACHINE_RULES_NOT_INDEPENDENTLY_APPROVED",
                },
                "topic_selection": ("CURATED_PINNED_SCENE_FIRST"
                                    if curated_image_planning
                                    else "EDITORIAL_DISCOVERY_REVIEW_ONLY"),
                "source_selection": source_selection,
                "source_photo_ids": [source["id"] for source in sources],
                "source_photo_dhash64": current_photo_hashes,
                "prior_candidate_artifacts_seen": len(prior),
                "review_revision": ({
                    "mode": ("SAME_DATE_INVALID_SCENE_SOURCE_REPLACED_REVIEW_ONLY"
                             if replaced_scene_source_ids is not None
                             else "SAME_DATE_SOURCE_AND_TOPIC_LOCKED_REVIEW_ONLY"),
                    "previous_post_id": anchor["post_id"],
                    "previous_topic_id": anchor["topic_id"],
                    "previous_source_photo_ids": anchor["source_photo_ids"],
                    "replacement_reason": (
                        "OLD_SOURCE_FAILS_EXPLICIT_TOPIC_SCENE_GATE"
                        if replaced_scene_source_ids is not None else None
                    ),
                    "previous_art_remains_unapproved": True,
                    "cannot_publish": True,
                } if anchor else None),
                "sources_unverified_for_release": [
                    {
                        "title": source.get("title"), "provider": source.get("provider"),
                        "source_page": source.get("source_page"),
                        "artist": source.get("artist"), "license_name": source.get("license_name"),
                        "license_url": source.get("license_url"),
                    }
                    for source in sources
                ],
                "review_requirements": {
                    "independent_final_art_qa": "PENDING",
                    "mobile_and_canonical_logo": "PENDING",
                    "source_scene_fit": "PENDING",
                    "rights_and_personality": "PENDING",
                    "factual_claim_review": "PENDING",
                    "no_repetition": "PENDING",
                    "caption_exact_sha256": hashlib.sha256(caption.encode()).hexdigest(),
                },
                "provenance": "UNAPPROVED_PROPOSAL_NO_INSTAGRAM_WRITE",
            }
            (scratch / "candidate.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            # The whole candidate appears only after all preview files pass.
            os.rename(scratch, path)
        status_path.write_text(json.dumps(_diagnostic(day, STATUS), indent=2) + "\n")
        return manifest
    except AssetSourceError as exc:
        reason = str(exc)
        status = ("STYLE_SOURCE_VETO_NO_PREVIEW" if reason.startswith("STYLE_LOCK_VETO:")
                  else "SOURCE_UNAVAILABLE_NO_PREVIEW")
        result = _diagnostic(day, status, reason)
        status_path.write_text(json.dumps(result, indent=2) + "\n")
        return result
    finally:
        for photo in photos:
            photo.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days-ahead", type=int, default=1)
    parser.add_argument("--check", action="store_true", help="No network, writes, or JPEG creation.")
    args = parser.parse_args()
    try:
        config = read_json(ROOT / "content/editorial_config.json", {})
        _config_ok(config)
        if args.check:
            print("DAILY_CANDIDATE_CHECK: " + json.dumps({
                "account": "@metodocaptapronto", "hold": True,
                "approval": False, "publication": False,
            }))
            return 0
        if not 1 <= args.days_ahead <= 7:
            raise CandidateError("days_ahead must be 1-7.")
        target = datetime.now(TZ).date() + timedelta(days=args.days_ahead)
        requested_replay = os.getenv("CAPTAPRONTO_REPLAY_HELD_SAME_DAY") == "1"
        if requested_replay and not (
            os.getenv("CAPTAPRONTO_REQUIRE_CANDIDATE_MEMORY") == "1"
            and os.getenv("GITHUB_ACTIONS") == "true"
            and os.getenv("GITHUB_REPOSITORY") == "BORELLITO/captapronto-publisher"
            and os.getenv("GITHUB_REF") == "refs/heads/main"
            and os.getenv("GITHUB_EVENT_NAME") == "push"
        ):
            raise CandidateError("UNTRUSTED_SAME_DAY_REVIEW_REPLAY_CONTEXT")
        report = prepare_candidate(
            date_override=target, same_day_revision=requested_replay,
        )
        print("DAILY_CANDIDATE_RESULT: " + json.dumps({
            "post_id": report["post_id"], "status": report["status"],
            "files": len(report.get("media") or []), "publish": False,
        }))
        if report["status"] in {"SOURCE_UNAVAILABLE_NO_PREVIEW", "STYLE_SOURCE_VETO_NO_PREVIEW", "CANDIDATE_MEMORY_UNAVAILABLE_NO_PREVIEW", "REPEATED_EDITORIAL_NO_PREVIEW", "REPEATED_PHOTO_NO_PREVIEW", "CURATED_LIBRARY_INVALID_NO_PREVIEW", "CURATED_SOURCE_INVALID_NO_PREVIEW", "CURATED_LIBRARY_NEEDS_MORE_DISTINCT_SCENES_NO_PREVIEW", "CURATED_LIBRARY_NO_FRESH_MATCHING_TOPIC_NO_PREVIEW"}:
            print("::warning::Licensed on-topic source unavailable; no candidate and no publication.")
        return 0
    except (CandidateError, StyleLockError, DesignQualityError, ValueError, OSError, KeyError, TypeError) as exc:
        print("DAILY_CANDIDATE_BLOCKED: " + str(exc)[:280], file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
