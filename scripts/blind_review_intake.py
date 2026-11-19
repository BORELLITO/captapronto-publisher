"""Fail-closed intake for CAPTAPRONTO blind visual assessments.

This is an evidence collection/diagnostic tool, NOT an independent reviewer.
It never labels historic ground truth, trusts self-attested independence,
signs a release, modifies production queues, or calls external services.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACCOUNT = "@metodocaptapronto"
ENGINE = "captapronto-blind-final-art-review-v1"
PURPOSE = "UNSIGNED_INDEPENDENT_VISUAL_REVIEW_INPUT"
CHECKS = (
    "hierarchy_and_optical_balance",
    "mobile_360px_legibility",
    "no_clipped_text_or_collisions",
    "official_brand_and_logo",
    "photo_topic_coherence",
    "plausible_truthful_copy",
    "visual_originality_no_repetition",
    "premium_documentary_appearance",
)
LEVELS = {
    "photo_topic_coherence": "P0",
    "plausible_truthful_copy": "P0",
    "no_clipped_text_or_collisions": "P0",
    "mobile_360px_legibility": "P0",
    "official_brand_and_logo": "P1",
    "hierarchy_and_optical_balance": "P1",
    "visual_originality_no_repetition": "P1",
    "premium_documentary_appearance": "P1",
}
RESULTS = {None, "SUITABLE", "NEEDS_REVISION", "UNSUITABLE", "ABSTAIN"}
HEX = re.compile(r"[0-9a-f]{64}\Z")
ID = re.compile(r"CPV-[A-F0-9]{16}\Z")


class IntakeError(ValueError):
    pass


def ordered_digest(media: list[dict]) -> str:
    hashes = [item.get("original_jpeg_sha256") for item in media]
    if not hashes or len(hashes) != len(set(hashes)) or any(
        not isinstance(x, str) or not HEX.fullmatch(x) for x in hashes
    ):
        raise IntakeError("Original SHA256 list is blank, duplicated or invalid.")
    return hashlib.sha256("|".join(hashes).encode("ascii")).hexdigest()


def packet_fingerprint(packet: dict) -> str:
    cases = packet.get("cases")
    if not isinstance(cases, list):
        raise IntakeError("Packet cases missing.")
    stable = [
        {"case_id": case["case_id"], "media_digest_sha256": case["media_digest_sha256"]}
        for case in cases
    ]
    raw = json.dumps(stable, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def assert_packet(packet: dict) -> dict:
    if (not isinstance(packet, dict) or packet.get("schema_version") != 1
            or packet.get("engine") != ENGINE or packet.get("account") != ACCOUNT
            or packet.get("purpose") != "BLIND_QUALITY_REVIEW_NOT_PUBLICATION_APPROVAL"
            or packet.get("can_publish") is not False
            or packet.get("can_sign_visual_release") is not False
            or packet.get("review_checks") != list(CHECKS)):
        raise IntakeError("Unrecognized packet identity, scope or release limits.")
    cases = packet.get("cases")
    if not isinstance(cases, list) or len(cases) != 5:
        raise IntakeError("Five blind publication cases are required.")
    seen = set()
    count = 0
    full = 0
    formats = []
    for case in cases:
        if not isinstance(case, dict):
            raise IntakeError("Blind case must be a JSON object.")
        cid = case.get("case_id")
        fmt = case.get("format")
        n = 1 if fmt == "IMAGE" else 6 if fmt == "CAROUSEL" else 0
        media = case.get("media")
        if (not isinstance(cid, str) or not ID.fullmatch(cid) or cid in seen
                or not isinstance(media, list) or len(media) != n
                or n == 0 or case.get("slide_count") != n
                or case.get("review_state") != "NOT_YET_REVIEWED"
                or case.get("rights_evidence") != "NOT_SUPPLIED_DO_NOT_CLEAR_RIGHTS_FROM_PREVIEWS"):
            raise IntakeError("Blind case identity, format or review state invalid.")
        seen.add(cid)
        formats.append(fmt)
        count += n
        if case.get("media_digest_sha256") != ordered_digest(media):
            raise IntakeError("Media digest does not match original JPEG SHA256s.")
        for i, item in enumerate(media, 1):
            if not isinstance(item, dict):
                raise IntakeError("Blind slide evidence must be an object.")
            path = item.get("mobile_preview")
            digest = item.get("mobile_preview_sha256")
            if item.get("index") != i:
                raise IntakeError("Slide index corrupted.")
            if path is None and digest is None:
                continue
            expected_path = f"{cid}/slide_{i:02d}_360.jpg"
            if (path != expected_path or not isinstance(digest, str)
                    or not HEX.fullmatch(digest)):
                raise IntakeError("Preview binding or SHA256 corrupted.")
            full += 1
    if count != 20 or sorted(formats) != ["CAROUSEL"]*3 + ["IMAGE"]*2:
        raise IntakeError("Five cases require exactly 20 final JPEG references.")
    if (packet.get("original_final_jpegs_referenced") != 20
            or packet.get("mobile_previews_verified") != full
            or packet.get("status") != (
                "READY_FOR_INDEPENDENT_DIAGNOSTIC_REVIEW" if full == 20
                else "PREVIEW_DATA_INCOMPLETE_DO_NOT_SCORE"
            )):
        raise IntakeError("Preview completeness claim is inconsistent.")
    return {"cases": len(cases), "slides": count, "preview_count": full,
            "preview_complete": full == 20}


def build_unsigned_template(packet: dict) -> dict:
    assert_packet(packet)
    return {
        "schema_version": 1, "purpose": PURPOSE, "account": ACCOUNT,
        "packet_fingerprint_sha256": packet_fingerprint(packet),
        "reviewer_reference": None, "reviewed_at": None,
        "reviewer_proof": None,
        "cases": [
            {"case_id": case["case_id"],
             "media_digest_sha256": case["media_digest_sha256"],
             "judgment": None,
             "checks": {name: None for name in CHECKS},
             "observations": None,
             "rights_source_evidence": None}
            for case in packet["cases"]
        ],
        "review_input_is_not_a_release": True,
        "release_signature_sha256": None,
    }


def check_intake(packet: dict, response: dict) -> dict:
    details = assert_packet(packet)
    if (not isinstance(response, dict) or response.get("schema_version") != 1
            or response.get("purpose") != PURPOSE
            or response.get("account") != ACCOUNT
            or response.get("packet_fingerprint_sha256") != packet_fingerprint(packet)
            or response.get("review_input_is_not_a_release") is not True
            or response.get("release_signature_sha256") is not None):
        raise IntakeError("Review input does not match packet, or asserts a release.")
    originals = {p["case_id"]: p for p in packet["cases"]}
    answers = response.get("cases")
    if not isinstance(answers, list) or len(answers) != 5:
        raise IntakeError("Review must return exactly five case records.")
    seen = set()
    pending = 0
    issues = []
    outcomes = Counter()
    for answer in answers:
        if not isinstance(answer, dict):
            raise IntakeError("Review case is not a JSON object.")
        cid = answer.get("case_id")
        if not isinstance(cid, str):
            raise IntakeError("Review case ID must be a string.")
        if cid not in originals or cid in seen:
            raise IntakeError("Unknown/duplicate review case.")
        seen.add(cid)
        if answer.get("media_digest_sha256") != originals[cid]["media_digest_sha256"]:
            raise IntakeError("Review JPEG digest differs from original packet.")
        checks = answer.get("checks")
        if not isinstance(checks, dict) or set(checks) != set(CHECKS):
            raise IntakeError("Review checks do not match the canonical rubric.")
        if any(v is not None and type(v) is not bool for v in checks.values()):
            raise IntakeError("Each check must be true, false, or null.")
        judgment = answer.get("judgment")
        observations = answer.get("observations")
        if judgment not in RESULTS:
            raise IntakeError("Unknown aesthetic judgment.")
        if observations is not None and (
                not isinstance(observations, str) or len(observations) > 1800):
            raise IntakeError("Observations must be a bounded string or null.")
        if judgment is None:
            if (any(v is not None for v in checks.values())
                    or observations not in (None, "")
                    or answer.get("rights_source_evidence") is not None):
                raise IntakeError("Pending case cannot conceal a partially submitted decision.")
            pending += 1
            continue
        if not details["preview_complete"]:
            raise IntakeError("Do not score a review packet with missing JPEG previews.")
        if judgment == "SUITABLE" and not all(v is True for v in checks.values()):
            raise IntakeError("Suitability requires all eight aesthetic checks.")
        if judgment in {"NEEDS_REVISION", "UNSUITABLE"}:
            if not any(v is False for v in checks.values()) or not (observations or "").strip():
                raise IntakeError("Rejection/revision needs failed checks and a reason.")
        if judgment == "ABSTAIN" and not (observations or "").strip():
            raise IntakeError("Abstention needs an explicit uncertainty reason.")
        rights = answer.get("rights_source_evidence")
        if rights is not None and (
                not isinstance(rights, str) or len(rights) > 1000):
            raise IntakeError("Rights evidence reference must be bounded text or null.")
        for name, value in checks.items():
            if value is False:
                issues.append({"case_id": cid, "check": name, "priority": LEVELS[name]})
        outcomes[judgment] += 1
    if seen != set(originals):
        raise IntakeError("Review omitted one or more blind cases.")
    identity = [response.get("reviewer_reference"), response.get("reviewed_at"),
                response.get("reviewer_proof")]
    if any(v is not None for v in identity):
        if not all(isinstance(v, str) and 1 <= len(v.strip()) <= 500 for v in identity):
            raise IntakeError("Reviewer reference, time and independent proof required together.")
        try:
            t = datetime.fromisoformat(response["reviewed_at"])
        except (ValueError, TypeError) as exc:
            raise IntakeError("Invalid reviewer timestamp.") from exc
        if t.tzinfo is None or t.utcoffset() is None:
            raise IntakeError("Review timestamp needs a timezone.")
        if (response["reviewer_reference"].strip().upper() == "SELF_ATTESTED"
                or response["reviewer_proof"].strip().upper() == "SELF_ATTESTED"):
            raise IntakeError("Generated self-attestation is not external evidence.")
    if outcomes and not all(identity):
        raise IntakeError("Submitted judgments need a reviewer reference and proof.")
    ordered_issues = sorted(issues, key=lambda a: (a["priority"], a["check"], a["case_id"]))
    return {
        "schema_version": 1, "status": (
            "NO_REVIEW_SUBMITTED" if not outcomes else
            "REVIEW_SUBMITTED_BUT_NOT_INDEPENDENTLY_VERIFIED"
        ),
        "packet_preview_hashes_declared": details["preview_count"],
        "review_cases": 5,
        "reviewed_cases": sum(outcomes.values()),
        "pending_cases": pending,
        "judgments": {k: outcomes[k] for k in sorted(outcomes)},
        "issue_backlog": ordered_issues,
        "independent_reviewer_verified": False,
        "rights_and_personality_clearance": "NOT_VERIFIED",
        "blind_review_is_production_release": False,
        "false_positive_rate": None,
        "false_negative_rate": None,
        "can_publish": False,
        "can_sign_visual_release": False,
        "release_state": "PUBLISH_HOLD",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--packet", type=Path,
                        default=ROOT / "reports/blind_visual_review_v1/blind_review_packet.json")
    parser.add_argument("--response", type=Path,
                        default=ROOT / "reports/blind_visual_review_v1/unsigned_review_template.json")
    parser.add_argument("--output", type=Path,
                        default=ROOT / "reports/blind_visual_review_v1/intake_report.json")
    args = parser.parse_args()
    try:
        packet = json.loads(args.packet.read_text(encoding="utf-8"))
        response = json.loads(args.response.read_text(encoding="utf-8"))
        result = check_intake(packet, response)
        target = args.output.resolve()
        if not target.is_relative_to((ROOT / "reports").resolve()):
            raise IntakeError("Diagnostic output must stay within reports.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8")
        print("BLIND_REVIEW_INTAKE: " + json.dumps({
            "status": result["status"],
            "reviewed": result["reviewed_cases"],
            "issues": len(result["issue_backlog"]),
            "publish": False,
        }))
        return 0
    except (OSError, ValueError, KeyError) as exc:
        print("BLIND_REVIEW_INTAKE_BLOCKED: " + str(exc)[:250], file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
