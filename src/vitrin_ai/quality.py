"""Deterministic output checks; these checks are not independent fact verification."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit
from typing import Any


_URL_PATTERN = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
_TRAILING_URL_PUNCTUATION = ".,،؛:!?؟)]}>»"


def _normalize_url(value: str) -> str:
    candidate = value.strip().rstrip(_TRAILING_URL_PUNCTUATION)
    try:
        parsed = urlsplit(candidate)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            return ""
        if parsed.username or parsed.password:
            return ""
        return urlunsplit((
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            parsed.path,
            parsed.query,
            "",
        ))
    except ValueError:
        return ""


def extract_urls(content: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for raw in _URL_PATTERN.findall(content or ""):
        normalized = _normalize_url(raw)
        if normalized and normalized not in seen:
            seen.add(normalized)
            found.append(normalized)
    return found


def validate_stage_output(
    stage_id: str,
    content: str,
    approved_urls: set[str] | list[str] | tuple[str, ...] = (),
) -> dict[str, Any]:
    """Check basic structure and enforce S02's approved-source citation boundary."""
    text = (content or "").strip()
    findings: list[dict[str, str]] = []
    urls = extract_urls(text)
    normalized_approved = {_normalize_url(url) for url in approved_urls}
    normalized_approved.discard("")

    if not text:
        findings.append({"severity": "blocker", "code": "empty_output",
                         "message": "خروجی مرحله خالی است."})

    if stage_id == "S02":
        unapproved = [url for url in urls if url not in normalized_approved]
        if unapproved:
            findings.append({
                "severity": "blocker",
                "code": "unapproved_source_url",
                "message": "خروجی S02 شامل نشانی منبعی خارج از فهرست منابع تأییدشده است.",
            })
        if normalized_approved and not urls:
            findings.append({
                "severity": "blocker",
                "code": "missing_explicit_citations",
                "message": (
                    "منابع تحقیق در اختیار مدل بوده‌اند اما URL صریحی در خروجی نیست؛ "
                    "یافته‌های این مرحله بدون ارجاع قابل پذیرش نیستند."
                ),
            })
        if not normalized_approved and urls:
            findings.append({
                "severity": "blocker",
                "code": "source_without_evidence",
                "message": "در نبود منبع ثبت‌شده، خروجی S02 نباید URL یا منبع ادعا کند.",
            })

    blockers = [item for item in findings if item["severity"] == "blocker"]
    warnings = [item for item in findings if item["severity"] == "warning"]
    return {
        "status": "blocked" if blockers else ("review_required" if stage_id == "S14" else "passed"),
        "method": "deterministic-static-checks-v1",
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "findings": findings,
        "cited_urls": urls,
        "approved_urls": sorted(normalized_approved),
        "owner_review_required": True,
        "independent_fact_check": False,
    }
