"""Deterministic output checks; these checks are not independent fact verification."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit
from typing import Any


_URL_PATTERN = re.compile(r"""https?://[^\s<>"']+""", re.IGNORECASE)
_TRAILING_URL_PUNCTUATION = ".,،؛:!?؟)]}>»"
_LEDGER_OPEN = "[[VITRIN_CLAIM_EVIDENCE]]"
_LEDGER_CLOSE = "[[/VITRIN_CLAIM_EVIDENCE]]"
_CLAIM_KINDS = {"direct_observation", "unverified_lead", "inference"}


def _normalize_url(value: str) -> str:
    candidate = value.strip().rstrip(_TRAILING_URL_PUNCTUATION)
    try:
        parsed = urlsplit(candidate)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            return ""
        if parsed.username or parsed.password:
            return ""
        return urlunsplit((
            parsed.scheme.lower(), parsed.netloc.lower(), parsed.path, parsed.query, ""
        ))
    except ValueError:
        return ""


def _compact(value: Any) -> str:
    return " ".join(str(value or "").split())


def extract_urls(content: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for raw in _URL_PATTERN.findall(content or ""):
        normalized = _normalize_url(raw)
        if normalized and normalized not in seen:
            seen.add(normalized)
            found.append(normalized)
    return found


def _parse_claim_ledger(content: str) -> tuple[dict[str, Any] | None, str]:
    if content.count(_LEDGER_OPEN) != 1 or content.count(_LEDGER_CLOSE) != 1:
        return None, "خروجی S02 باید دقیقاً یک دفتر شواهد ادعا با نشانگرهای مشخص داشته باشد."
    open_at = content.index(_LEDGER_OPEN)
    start = open_at + len(_LEDGER_OPEN)
    end = content.index(_LEDGER_CLOSE)
    close_end = end + len(_LEDGER_CLOSE)
    if end <= start:
        return None, "ترتیب نشانگرهای دفتر شواهد ادعا معتبر نیست."
    if content[:open_at].strip() or content[close_end:].strip():
        return None, (
            "خروجی S02 نباید متن آزاد بیرون از دفتر شواهد داشته باشد؛ "
            "همه یافته‌ها و محدودیت‌ها باید داخل JSON ثبت شوند."
        )
    try:
        payload = json.loads(content[start:end].strip())
    except (TypeError, ValueError):
        return None, "JSON دفتر شواهد ادعا معتبر نیست."
    if not isinstance(payload, dict) or set(payload) != {"claims", "limitations"}:
        return None, "دفتر شواهد باید فقط دو فیلد claims و limitations داشته باشد."
    if not isinstance(payload.get("claims"), list):
        return None, "دفتر شواهد باید آرایه claims داشته باشد."
    limitations = payload.get("limitations")
    if (
        not isinstance(limitations, list)
        or len(limitations) > 20
        or any(not isinstance(item, str) or not item.strip() or len(item) > 500
               for item in limitations)
    ):
        return None, "limitations باید آرایه‌ای حداکثر ۲۰تایی از متن‌های روشن و حداکثر ۵۰۰ نویسه‌ای باشد."
    if not payload["claims"] and not limitations:
        return None, "دفتر بدون ادعا باید دست‌کم یک محدودیت یا دلیل نبود شواهد ثبت کند."
    return payload, ""


def validate_claim_evidence(
    content: str,
    source_records: list[dict[str, Any]] | tuple[dict[str, Any], ...],
    page_records: list[dict[str, Any]] | tuple[dict[str, Any], ...],
) -> dict[str, Any]:
    """Check claim-to-source traceability and exact excerpts, not semantic entailment."""
    payload, parse_error = _parse_claim_ledger(content)
    findings: list[dict[str, str]] = []
    if parse_error:
        findings.append({
            "severity": "blocker", "code": "invalid_claim_evidence_ledger",
            "message": parse_error,
        })
        return {"status": "blocked", "findings": findings, "claim_count": 0}

    source_texts: dict[str, list[tuple[str, str]]] = {}
    for item in source_records:
        url = _normalize_url(str(item.get("url", "")))
        quote = _compact(item.get("snippet", ""))
        if url and quote:
            source_texts.setdefault(url, []).append(("unverified_lead", quote))
    for item in page_records:
        url = _normalize_url(str(item.get("url", "")))
        quote = _compact(item.get("visible_text", ""))
        if url and quote:
            source_texts.setdefault(url, []).append(("direct_observation", quote))

    claims = payload["claims"]
    if len(claims) > 40:
        findings.append({
            "severity": "blocker", "code": "too_many_claims",
            "message": "دفتر شواهد بیش از ۴۰ ادعا دارد و باید به چند بخش محدود و قابل‌بازبینی تقسیم شود.",
        })
    checked = 0
    for index, claim in enumerate(claims, start=1):
        if not isinstance(claim, dict):
            findings.append({
                "severity": "blocker", "code": "invalid_claim_entry",
                "message": f"مدخل ادعای شماره {index} باید شیء JSON باشد.",
            })
            continue
        if set(claim) != {"claim", "source_url", "evidence_quote", "kind"}:
            findings.append({
                "severity": "blocker", "code": "invalid_claim_fields",
                "message": f"فیلدهای ادعای شماره {index} باید دقیقاً claim، source_url، evidence_quote و kind باشند.",
            })
            continue
        statement = _compact(claim.get("claim", ""))
        url = _normalize_url(str(claim.get("source_url", "")))
        excerpt = _compact(claim.get("evidence_quote", ""))
        kind = claim.get("kind")
        if not statement or len(statement) > 600 or not excerpt or len(excerpt) > 1200:
            findings.append({
                "severity": "blocker", "code": "incomplete_claim_evidence",
                "message": f"ادعای شماره {index} فاقد متن یا نقل‌قول معتبر و محدود است.",
            })
            continue
        if kind not in _CLAIM_KINDS:
            findings.append({
                "severity": "blocker", "code": "invalid_claim_kind",
                "message": f"نوع ادعای شماره {index} معتبر نیست.",
            })
            continue
        candidates = source_texts.get(url, [])
        if not candidates:
            findings.append({
                "severity": "blocker", "code": "claim_source_not_registered",
                "message": f"منبع ادعای شماره {index} در شواهد همین مأموریت ثبت نشده است.",
            })
            continue
        matching_kinds = {evidence_kind for evidence_kind, text in candidates if excerpt in text}
        if not matching_kinds:
            findings.append({
                "severity": "blocker", "code": "evidence_quote_not_found",
                "message": f"نقل‌قول ادعای شماره {index} عیناً در متن ثبت‌شده منبع پیدا نشد.",
            })
            continue
        if kind in {"direct_observation", "inference"} and "direct_observation" not in matching_kinds:
            code = (
                "snippet_misrepresented_as_fact"
                if kind == "direct_observation"
                else "inference_requires_captured_page"
            )
            message = (
                f"ادعای شماره {index} فقط به snippet جست‌وجو متکی است؛ snippet مدرک مستقیم نیست."
                if kind == "direct_observation"
                else f"استنباط شماره {index} باید بر متن صفحه ثبت‌شده متکی باشد، نه snippet جست‌وجو."
            )
            findings.append({
                "severity": "blocker", "code": code, "message": message,
            })
            continue
        checked += 1

    blockers = [item for item in findings if item["severity"] == "blocker"]
    return {
        "status": "blocked" if blockers else "traceable_review_required",
        "findings": findings,
        "claim_count": len(claims),
        "traceable_claim_count": checked,
        "owner_review_required": True,
        "semantic_entailment_verified": False,
    }


def validate_stage_output(
    stage_id: str,
    content: str,
    approved_urls: set[str] | list[str] | tuple[str, ...] = (),
    *,
    source_records: list[dict[str, Any]] | tuple[dict[str, Any], ...] = (),
    page_records: list[dict[str, Any]] | tuple[dict[str, Any], ...] = (),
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

    claim_evidence: dict[str, Any] | None = None
    if stage_id == "S02":
        unapproved = [url for url in urls if url not in normalized_approved]
        if unapproved:
            findings.append({
                "severity": "blocker", "code": "unapproved_source_url",
                "message": "خروجی S02 شامل نشانی منبعی خارج از فهرست منابع تأییدشده است.",
            })
        if normalized_approved and not urls:
            findings.append({
                "severity": "blocker", "code": "missing_explicit_citations",
                "message": "منابع تحقیق در اختیار مدل بوده‌اند اما URL صریحی در خروجی نیست؛ یافته‌های این مرحله بدون ارجاع قابل پذیرش نیستند.",
            })
        if not normalized_approved and urls:
            findings.append({
                "severity": "blocker", "code": "source_without_evidence",
                "message": "در نبود منبع ثبت‌شده، خروجی S02 نباید URL یا منبع ادعا کند.",
            })
        if source_records or page_records:
            claim_evidence = validate_claim_evidence(text, source_records, page_records)
            findings.extend(claim_evidence["findings"])

    blockers = [item for item in findings if item["severity"] == "blocker"]
    status = "blocked" if blockers else ("review_required" if stage_id == "S14" else "passed")
    if claim_evidence and not blockers:
        status = "traceable_review_required"
    return {
        "status": status,
        "method": "deterministic-static-checks-v2",
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "findings": findings,
        "cited_urls": urls,
        "approved_urls": sorted(normalized_approved),
        "claim_evidence": claim_evidence,
        "owner_review_required": True,
        "independent_fact_check": False,
    }
