"""Deterministic output checks; these checks are not independent fact verification."""
from __future__ import annotations

import hashlib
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


def normalize_source_url(value: Any) -> str:
    """Public normalized URL comparison used by the second-model reviewer."""
    return _normalize_url(str(value or ""))


def research_page_snapshot_sha256(
    page_records: list[dict[str, Any]] | tuple[dict[str, Any], ...],
) -> str:
    """Hash the normalized URL/text snapshot used by research and draft reviewers."""
    snapshot: list[dict[str, str]] = []
    for page in page_records:
        if not isinstance(page, dict):
            raise ValueError("رکورد صفحه برای ساخت هش معتبر نیست.")
        url = normalize_source_url(page.get("url", ""))
        visible_text = _compact(page.get("visible_text", ""))
        if not url or not visible_text:
            raise ValueError("URL یا متن صفحه برای ساخت هش معتبر نیست.")
        snapshot.append({"url": url, "visible_text": visible_text})
    snapshot.sort(key=lambda item: (item["url"], item["visible_text"]))
    payload = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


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
    if len(claims) > 20:
        findings.append({
            "severity": "blocker", "code": "too_many_claims",
            "message": "دفتر شواهد بیش از ۲۰ ادعا دارد؛ برای بازبینی معنایی ایمن آن را به بخش‌های کوچک‌تر تقسیم کن.",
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



_SEMANTIC_REVIEW_OPEN = "[[VITRIN_SEMANTIC_REVIEW]]"
_SEMANTIC_REVIEW_CLOSE = "[[/VITRIN_SEMANTIC_REVIEW]]"


def parse_claim_ledger(content: str) -> tuple[dict[str, Any] | None, str]:
    """Public parser used to prepare a bounded second-model evidence review."""
    return _parse_claim_ledger(content)


def validate_semantic_review(
    review_content: str,
    ledger_content: str,
    page_records: list[dict[str, Any]] | tuple[dict[str, Any], ...] = (),
    *,
    review_method: str = "alternate-production-model",
) -> dict[str, Any]:
    """Validate claim verdicts and a model review scan for material unlisted page claims."""
    if review_method not in {"alternate-production-model", "same-model-self-review"}:
        raise ValueError("روش بازبینی معنایی معتبر نیست.")
    ledger, ledger_error = _parse_claim_ledger(ledger_content)
    if ledger_error or ledger is None:
        return {
            "status": "blocked",
            "findings": [{
                "severity": "blocker",
                "code": "invalid_claim_evidence_ledger",
                "message": ledger_error or "دفتر شواهد ادعا قابل‌خواندن نیست.",
            }],
            "semantic_entailment_verified": False,
            "owner_review_required": True,
            "review_method": review_method,
        }

    expected_indices = {
        index
        for index, claim in enumerate(ledger["claims"], start=1)
        if isinstance(claim, dict)
        and claim.get("kind") in {"direct_observation", "inference"}
    }
    page_texts: dict[str, str] = {}
    for page in page_records:
        if not isinstance(page, dict):
            continue
        url = normalize_source_url(page.get("url", ""))
        visible_text = _compact(page.get("visible_text", ""))
        if url and visible_text:
            page_texts[url] = visible_text

    if not expected_indices and not page_texts:
        return {
            "status": "not_required",
            "findings": [],
            "review_count": 0,
            "supported_count": 0,
            "unlisted_claim_count": 0,
            "page_count": 0,
            "semantic_entailment_verified": False,
            "owner_review_required": True,
            "review_method": review_method,
        }

    findings: list[dict[str, str]] = []
    if not isinstance(review_content, str) or (
        review_content.count(_SEMANTIC_REVIEW_OPEN) != 1
        or review_content.count(_SEMANTIC_REVIEW_CLOSE) != 1
    ):
        return {
            "status": "blocked",
            "findings": [{
                "severity": "blocker",
                "code": "invalid_semantic_review",
                "message": "بازبینی مدل دوم نشانگرهای دقیق و یکتا ندارد.",
            }],
            "semantic_entailment_verified": False,
            "owner_review_required": True,
            "review_method": review_method,
        }
    open_at = review_content.index(_SEMANTIC_REVIEW_OPEN)
    start = open_at + len(_SEMANTIC_REVIEW_OPEN)
    end = review_content.index(_SEMANTIC_REVIEW_CLOSE)
    close_end = end + len(_SEMANTIC_REVIEW_CLOSE)
    if end <= start or review_content[:open_at].strip() or review_content[close_end:].strip():
        return {
            "status": "blocked",
            "findings": [{
                "severity": "blocker",
                "code": "invalid_semantic_review",
                "message": "بازبینی مدل دوم نباید متن آزاد بیرون از JSON داشته باشد.",
            }],
            "semantic_entailment_verified": False,
            "owner_review_required": True,
            "review_method": review_method,
        }
    try:
        payload = json.loads(review_content[start:end].strip())
    except (TypeError, ValueError):
        payload = None
    if (
        not isinstance(payload, dict)
        or set(payload) != {"reviews", "unlisted_claims"}
        or not isinstance(payload.get("reviews"), list)
        or not isinstance(payload.get("unlisted_claims"), list)
    ):
        findings.append({
            "severity": "blocker",
            "code": "invalid_semantic_review",
            "message": "ساختار JSON بازبینی معنایی باید دقیقاً شامل reviews و unlisted_claims باشد.",
        })
        reviews: list[Any] = []
        unlisted_claims: list[Any] = []
    else:
        reviews = payload["reviews"]
        unlisted_claims = payload["unlisted_claims"]

    received: dict[int, dict[str, Any]] = {}
    for entry in reviews:
        if not isinstance(entry, dict) or set(entry) != {"claim_index", "verdict", "reason"}:
            findings.append({
                "severity": "blocker",
                "code": "invalid_semantic_review_entry",
                "message": "هر نتیجه بازبینی باید دقیقاً claim_index، verdict و reason داشته باشد.",
            })
            continue
        index = entry.get("claim_index")
        verdict = entry.get("verdict")
        reason = entry.get("reason")
        if (
            not isinstance(index, int)
            or isinstance(index, bool)
            or index not in expected_indices
            or index in received
            or not isinstance(verdict, str)
            or verdict not in {"supported", "unsupported", "uncertain"}
            or not isinstance(reason, str)
            or not reason.strip()
            or len(reason) > 500
        ):
            findings.append({
                "severity": "blocker",
                "code": "invalid_semantic_review_entry",
                "message": "شماره ادعا، verdict یا توضیح بازبینی معنایی معتبر نیست.",
            })
            continue
        received[index] = entry

    missing = expected_indices - set(received)
    if missing:
        findings.append({
            "severity": "blocker",
            "code": "missing_semantic_review",
            "message": "بازبینی مدل دوم برای همه ادعاهای factual انجام نشده است.",
        })
    for index, entry in received.items():
        verdict = entry["verdict"]
        if verdict == "unsupported":
            findings.append({
                "severity": "blocker",
                "code": "semantic_review_unsupported",
                "message": f"بازبین دوم ادعای شماره {index} را فاقد پشتیبانی کافی دانست: {entry['reason']}",
            })
        elif verdict == "uncertain":
            findings.append({
                "severity": "blocker",
                "code": "semantic_review_uncertain",
                "message": f"بازبین دوم درباره پشتیبانی ادعای شماره {index} مطمئن نیست: {entry['reason']}",
            })

    if len(unlisted_claims) > 10:
        findings.append({
            "severity": "blocker",
            "code": "too_many_unlisted_claims",
            "message": "بازبین دوم بیش از ۱۰ ادعای factual ثبت‌نشده پیدا کرده است؛ مرحله تحقیق باید بازبینی شود.",
        })
    valid_unlisted_count = 0
    seen_unlisted: set[tuple[str, str, str]] = set()
    for entry in unlisted_claims[:10]:
        if not isinstance(entry, dict) or set(entry) != {
            "source_url", "claim", "evidence_quote", "reason"
        }:
            findings.append({
                "severity": "blocker",
                "code": "invalid_unlisted_claim",
                "message": "هر ادعای ثبت‌نشده باید دقیقاً source_url، claim، evidence_quote و reason داشته باشد.",
            })
            continue
        source_url = normalize_source_url(entry.get("source_url", ""))
        claim_text = _compact(entry.get("claim", ""))
        quote = _compact(entry.get("evidence_quote", ""))
        reason = _compact(entry.get("reason", ""))
        page_text = page_texts.get(source_url, "")
        identity = (source_url, claim_text, quote)
        if (
            not source_url
            or source_url not in page_texts
            or not claim_text
            or len(claim_text) > 600
            or not quote
            or len(quote) > 1200
            or not reason
            or len(reason) > 500
            or identity in seen_unlisted
        ):
            findings.append({
                "severity": "blocker",
                "code": "invalid_unlisted_claim",
                "message": "URL، متن ادعا، نقل‌قول یا توضیح ادعای ثبت‌نشده معتبر نیست.",
            })
            continue
        seen_unlisted.add(identity)
        if quote not in page_text:
            findings.append({
                "severity": "blocker",
                "code": "unlisted_claim_quote_not_found",
                "message": "نقل‌قول ادعای ثبت‌نشده در متن صفحه ذخیره‌شده پیدا نشد.",
            })
            continue
        valid_unlisted_count += 1
        findings.append({
            "severity": "blocker",
            "code": "unlisted_source_claim",
            "message": (
                "بازبین دوم یک ادعای factual مرتبط را در صفحه پیدا کرد که در دفتر S02 ثبت نشده است: "
                f"{claim_text[:300]}؛ {reason[:300]}"
            ),
        })

    blockers = [item for item in findings if item["severity"] == "blocker"]
    if blockers:
        status = "blocked"
    elif not expected_indices and page_texts:
        status = "coverage_review_required"
    else:
        status = "model_supported_review_required"
    return {
        "status": status,
        "findings": findings,
        "review_count": len(received),
        "supported_count": sum(item["verdict"] == "supported" for item in received.values()),
        "unlisted_claim_count": valid_unlisted_count,
        "page_count": len(page_texts),
        "semantic_entailment_verified": False,
        "owner_review_required": True,
        "review_method": review_method,
    }



_DRAFT_REVIEW_OPEN = "[[VITRIN_DRAFT_SEMANTIC_REVIEW]]"
_DRAFT_REVIEW_CLOSE = "[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]"


def validate_final_draft_review(
    review_content: str,
    draft_body: str,
    ledger_content: str,
    page_records: list[dict[str, Any]] | tuple[dict[str, Any], ...] = (),
    source_urls: list[str] | tuple[str, ...] = (),
    media_brief: str = "",
    *,
    review_method: str = "alternate-production-model",
) -> dict[str, Any]:
    """Check factual assertions in the final post and media brief against reviewed claims."""
    if review_method not in {"alternate-production-model", "same-model-self-review"}:
        raise ValueError("روش بازبینی متن نهایی معتبر نیست.")
    ledger, ledger_error = _parse_claim_ledger(ledger_content)
    if ledger_error or ledger is None:
        return {
            "status": "blocked",
            "findings": [{
                "severity": "blocker",
                "code": "invalid_claim_evidence_ledger",
                "message": ledger_error or "دفتر شواهد ادعا قابل‌خواندن نیست.",
            }],
            "semantic_entailment_verified": False,
            "owner_review_required": True,
            "review_method": review_method,
        }

    page_texts: dict[str, str] = {}
    for page in page_records:
        if not isinstance(page, dict):
            continue
        url = normalize_source_url(page.get("url", ""))
        visible_text = _compact(page.get("visible_text", ""))
        if url and visible_text:
            page_texts[url] = visible_text

    supported_claims: dict[int, dict[str, Any]] = {}
    findings: list[dict[str, str]] = []
    for index, claim in enumerate(ledger["claims"], start=1):
        if not isinstance(claim, dict) or claim.get("kind") not in {
            "direct_observation", "inference"
        }:
            continue
        source_url = normalize_source_url(claim.get("source_url", ""))
        quote = _compact(claim.get("evidence_quote", ""))
        page_text = page_texts.get(source_url, "")
        if not source_url or not page_text or not quote or quote not in page_text:
            findings.append({
                "severity": "blocker",
                "code": "draft_review_missing_claim_evidence",
                "message": f"شاهد صفحه‌ای ادعای شماره {index} هنگام بازبینی متن نهایی در دسترس نیست.",
            })
            continue
        supported_claims[index] = claim

    normalized_sources = {
        normalize_source_url(url) for url in source_urls if normalize_source_url(url)
    }
    review_text = draft_body
    if not isinstance(media_brief, str):
        findings.append({
            "severity": "blocker",
            "code": "invalid_media_brief",
            "message": "بریف رسانه برای بازبینی متنی معتبر نیست.",
        })
        media_brief = ""
    review_text = f"{draft_body}\\n{media_brief}"
    unregistered_body_urls = [
        url for url in extract_urls(review_text) if url not in normalized_sources
    ]
    for url in unregistered_body_urls:
        findings.append({
            "severity": "blocker",
            "code": "draft_body_url_missing_source_registration",
            "message": (
                "نشانی موجود در متن پست یا بریف رسانه در فهرست source_urls ثبت نشده است: "
                f"{url[:300]}"
            ),
        })
    normalized_body = _compact(draft_body)
    normalized_review_text = _compact(review_text)
    if not isinstance(review_content, str) or (
        review_content.count(_DRAFT_REVIEW_OPEN) != 1
        or review_content.count(_DRAFT_REVIEW_CLOSE) != 1
    ):
        findings.append({
            "severity": "blocker",
            "code": "invalid_draft_semantic_review",
            "message": "بازبینی متن نهایی نشانگرهای دقیق و یکتا ندارد.",
        })
        assertions: list[Any] = []
        unmapped: list[Any] = []
    else:
        open_at = review_content.index(_DRAFT_REVIEW_OPEN)
        start = open_at + len(_DRAFT_REVIEW_OPEN)
        end = review_content.index(_DRAFT_REVIEW_CLOSE)
        close_end = end + len(_DRAFT_REVIEW_CLOSE)
        if end <= start or review_content[:open_at].strip() or review_content[close_end:].strip():
            findings.append({
                "severity": "blocker",
                "code": "invalid_draft_semantic_review",
                "message": "بازبینی متن نهایی نباید متن آزاد بیرون از JSON داشته باشد.",
            })
            assertions = []
            unmapped = []
        else:
            try:
                payload = json.loads(review_content[start:end].strip())
            except (TypeError, ValueError):
                payload = None
            if (
                not isinstance(payload, dict)
                or set(payload) != {"assertions", "unmapped_assertions"}
                or not isinstance(payload.get("assertions"), list)
                or not isinstance(payload.get("unmapped_assertions"), list)
            ):
                findings.append({
                    "severity": "blocker",
                    "code": "invalid_draft_semantic_review",
                    "message": "ساختار JSON بازبینی متن نهایی معتبر نیست.",
                })
                assertions = []
                unmapped = []
            else:
                assertions = payload["assertions"]
                unmapped = payload["unmapped_assertions"]

    numeric_scan_text = re.sub(r"https?://[^\\s<>]+", " ", draft_body)
    numeric_scan_text = re.sub(
        r"(?m)^\\s*[0-9۰-۹٠-٩]+[.)،-]\\s*",
        "",
        numeric_scan_text,
    )
    numeric_tokens = set(re.findall(
        r"(?<![\\w/])[0-9۰-۹٠-٩]+(?:[.,٫٬/:-][0-9۰-۹٠-٩]+)*(?:\\s*[%٪])?",
        numeric_scan_text,
    ))
    assertion_texts = [
        _compact(entry.get("assertion", ""))
        for entry in assertions
        if isinstance(entry, dict) and isinstance(entry.get("assertion"), str)
    ]
    for token in sorted(numeric_tokens):
        if not any(token in assertion_text for assertion_text in assertion_texts):
            findings.append({
                "severity": "blocker",
                "code": "final_numeric_token_unmapped",
                "message": (
                    "عدد یا تاریخ موجود در متن نهایی در فهرست ادعاهای بازبینی‌شده نگاشت نشده است: "
                    f"{token[:80]}"
                ),
            })

    if len(assertions) > 20 or len(unmapped) > 20:
        findings.append({
            "severity": "blocker",
            "code": "too_many_draft_assertions",
            "message": "تعداد ادعاهای استخراج‌شده از متن نهایی از سقف ۲۰ بیشتر است.",
        })

    received_indices: set[int] = set()
    supported_count = 0
    for entry in assertions[:20]:
        if not isinstance(entry, dict) or set(entry) != {
            "assertion_index", "assertion", "claim_index", "verdict", "reason"
        }:
            findings.append({
                "severity": "blocker",
                "code": "invalid_draft_assertion",
                "message": "هر ادعای متن نهایی باید assertion_index، assertion، claim_index، verdict و reason داشته باشد.",
            })
            continue
        assertion_index = entry.get("assertion_index")
        assertion = _compact(entry.get("assertion", ""))
        claim_index = entry.get("claim_index")
        verdict = entry.get("verdict")
        reason = _compact(entry.get("reason", ""))
        if (
            not isinstance(assertion_index, int)
            or isinstance(assertion_index, bool)
            or assertion_index <= 0
            or assertion_index in received_indices
            or not isinstance(claim_index, int)
            or isinstance(claim_index, bool)
            or claim_index not in supported_claims
            or not isinstance(verdict, str)
            or verdict not in {"supported", "unsupported", "uncertain"}
            or not assertion
            or len(assertion) > 600
            or assertion not in normalized_review_text
            or not reason
            or len(reason) > 500
        ):
            findings.append({
                "severity": "blocker",
                "code": "invalid_draft_assertion",
                "message": "شماره، متن یا ارجاع ادعای متن نهایی معتبر نیست.",
            })
            continue
        received_indices.add(assertion_index)
        claim_url = normalize_source_url(supported_claims[claim_index].get("source_url", ""))
        if claim_url not in normalized_sources:
            findings.append({
                "severity": "blocker",
                "code": "draft_assertion_missing_source_url",
                "message": f"ادعای شماره {assertion_index} در متن نهایی به URL منبع پشتیبانی‌شده ارجاع نداده است.",
            })
        if verdict != "supported":
            findings.append({
                "severity": "blocker",
                "code": "draft_assertion_not_supported",
                "message": f"بازبین دوم ادعای متن نهایی شماره {assertion_index} را {verdict} دانست: {reason[:300]}",
            })
        else:
            supported_count += 1

    if received_indices and received_indices != set(range(1, len(received_indices) + 1)):
        findings.append({
            "severity": "blocker",
            "code": "nonsequential_draft_assertion_indices",
            "message": "شماره‌گذاری ادعاهای متن نهایی پیوسته نیست.",
        })

    unmapped_count = 0
    for entry in unmapped[:20]:
        if not isinstance(entry, dict) or set(entry) != {"assertion", "verdict", "reason"}:
            findings.append({
                "severity": "blocker",
                "code": "invalid_unmapped_draft_assertion",
                "message": "ساختار ادعای بدون پشتوانه در متن نهایی معتبر نیست.",
            })
            continue
        assertion = _compact(entry.get("assertion", ""))
        verdict = entry.get("verdict")
        reason = _compact(entry.get("reason", ""))
        if (
            not assertion
            or len(assertion) > 600
            or assertion not in normalized_review_text
            or not isinstance(verdict, str)
            or verdict not in {"unsupported", "uncertain"}
            or not reason
            or len(reason) > 500
        ):
            findings.append({
                "severity": "blocker",
                "code": "invalid_unmapped_draft_assertion",
                "message": "متن یا وضعیت ادعای بدون پشتوانه در متن نهایی معتبر نیست.",
            })
            continue
        unmapped_count += 1
        findings.append({
            "severity": "blocker",
            "code": "unmapped_draft_assertion",
            "message": f"ادعای factual متن نهایی به ادعای پشتیبانی‌شده‌ای نگاشت نشد: {assertion[:300]}؛ {reason[:300]}",
        })

    blockers = [item for item in findings if item["severity"] == "blocker"]
    if blockers:
        status = "blocked"
    elif not assertions and not unmapped:
        status = "no_factual_assertions_review_required"
    else:
        status = "draft_claims_supported_review_required"
    return {
        "status": status,
        "findings": findings,
        "assertion_count": len(received_indices),
        "supported_count": supported_count,
        "unmapped_assertion_count": unmapped_count,
        "supported_claim_count": len(supported_claims),
        "page_count": len(page_texts),
        "semantic_entailment_verified": False,
        "owner_review_required": True,
        "review_method": review_method,
    }



def extract_tagged_block(content: str, block_type: str) -> str:
    """Extract exactly one supported evidence/review block from a larger AI response."""
    markers = {
        "claim_evidence": (_LEDGER_OPEN, _LEDGER_CLOSE),
        "research_review": (_SEMANTIC_REVIEW_OPEN, _SEMANTIC_REVIEW_CLOSE),
        "final_draft_review": (_DRAFT_REVIEW_OPEN, _DRAFT_REVIEW_CLOSE),
    }
    if block_type not in markers:
        raise ValueError("نوع بلوک ساختاریافته پشتیبانی نمی‌شود.")
    if not isinstance(content, str):
        raise ValueError("پاسخ هوش مصنوعی متنی نیست.")
    open_marker, close_marker = markers[block_type]
    if content.count(open_marker) != 1 or content.count(close_marker) != 1:
        raise ValueError(f"پاسخ باید دقیقاً یک بلوک {block_type} داشته باشد.")
    open_at = content.index(open_marker)
    start = open_at + len(open_marker)
    end = content.index(close_marker)
    close_end = end + len(close_marker)
    if end <= start:
        raise ValueError(f"ترتیب نشانگرهای بلوک {block_type} معتبر نیست.")
    return content[open_at:close_end]
