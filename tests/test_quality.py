from vitrin_ai.quality import extract_urls, validate_stage_output


def test_extract_urls_deduplicates_and_removes_markdown_punctuation():
    text = "منبع [اینجا](https://example.com/report). دوباره https://example.com/report"
    assert extract_urls(text) == ["https://example.com/report"]


def test_s02_blocks_urls_not_in_the_exact_approved_source_set():
    result = validate_stage_output(
        "S02",
        "گزارش تحقیق بازار. منبع: https://approved.example/report و https://invented.example/data",
        {"https://approved.example/report"},
    )
    assert result["status"] == "blocked"
    assert any(item["code"] == "unapproved_source_url" for item in result["findings"])


def test_s02_without_sources_cannot_claim_a_cited_url():
    result = validate_stage_output("S02", "یافته فرضی https://made-up.example")
    assert result["status"] == "blocked"
    assert any(item["code"] == "source_without_evidence" for item in result["findings"])





def test_s02_blocks_uncited_findings_when_approved_sources_are_available():
    result = validate_stage_output(
        "S02",
        "تحلیل بازار نشان می‌دهد تقاضا رو به افزایش است، اما هیچ URL صریحی درج نشده.",
        {"https://approved.example/report"},
    )
    assert result["status"] == "blocked"
    assert any(
        item["severity"] == "blocker" and item["code"] == "missing_explicit_citations"
        for item in result["findings"]
    )
    assert result["independent_fact_check"] is False


def test_s02_approved_sources_are_not_marked_as_independently_verified():
    content = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[{"claim":"گزارش یک شاخص را ثبت کرده است","source_url":"https://approved.example/report","evidence_quote":"این گزارش شاخص نمونه را ثبت می‌کند","kind":"direct_observation"}],"limitations":[]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    result = validate_stage_output(
        "S02",
        content,
        {"https://approved.example/report"},
        page_records=[{
            "url": "https://approved.example/report",
            "visible_text": "این گزارش شاخص نمونه را ثبت می‌کند.",
        }],
    )
    assert result["status"] == "traceable_review_required"
    assert result["independent_fact_check"] is False
    assert result["owner_review_required"] is True


def test_s14_always_requires_owner_review_even_when_static_checks_pass():
    result = validate_stage_output("S14", "گزارش کنترل کیفیت آماده بررسی است.")
    assert result["status"] == "review_required"
    assert result["independent_fact_check"] is False



def test_claim_ledger_accepts_exact_quote_from_captured_page_but_keeps_owner_review():
    from vitrin_ai.quality import validate_claim_evidence

    content = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[{"claim":"گزارش می‌گوید رشد ثبت‌شده بوده است","source_url":"https://example.com/report","evidence_quote":"در این گزارش رشد سالانه ۱۲ درصد ثبت شده است","kind":"direct_observation"}],"limitations":[]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    result = validate_claim_evidence(
        content, [],
        [{"url": "https://example.com/report", "visible_text": "مقدمه. در این گزارش رشد سالانه ۱۲ درصد ثبت شده است. پایان."}],
    )
    assert result["status"] == "traceable_review_required"
    assert result["traceable_claim_count"] == 1
    assert result["semantic_entailment_verified"] is False
    assert result["owner_review_required"] is True


def test_claim_ledger_rejects_invented_quote():
    from vitrin_ai.quality import validate_claim_evidence

    content = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[{"claim":"ادعای ساخته‌شده","source_url":"https://example.com/report","evidence_quote":"این نقل‌قول در صفحه وجود ندارد","kind":"direct_observation"}],"limitations":[]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    result = validate_claim_evidence(
        content, [],
        [{"url": "https://example.com/report", "visible_text": "متن واقعی صفحه که چیز دیگری می‌گوید."}],
    )
    assert result["status"] == "blocked"
    assert any(item["code"] == "evidence_quote_not_found" for item in result["findings"])


def test_claim_ledger_does_not_promote_search_snippet_to_direct_fact():
    from vitrin_ai.quality import validate_claim_evidence

    content = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[{"claim":"یک ادعای factual","source_url":"https://example.com/search","evidence_quote":"این فقط یک snippet کوتاه از نتیجه جست‌وجو است","kind":"direct_observation"}],"limitations":[]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    result = validate_claim_evidence(
        content,
        [{"url": "https://example.com/search", "snippet": "این فقط یک snippet کوتاه از نتیجه جست‌وجو است"}],
        [],
    )
    assert result["status"] == "blocked"
    assert any(item["code"] == "snippet_misrepresented_as_fact" for item in result["findings"])


def test_s02_with_registered_sources_requires_claim_ledger():
    from vitrin_ai.quality import validate_stage_output

    result = validate_stage_output(
        "S02", "یافته‌ای با URL https://example.com/report",
        {"https://example.com/report"},
        source_records=[{"url": "https://example.com/report", "snippet": "سرنخ ثبت‌شده"}],
    )
    assert result["status"] == "blocked"
    assert any(item["code"] == "invalid_claim_evidence_ledger" for item in result["findings"])



def test_claim_ledger_rejects_untracked_prose_outside_markers():
    from vitrin_ai.quality import validate_claim_evidence

    content = """یک خلاصه factual خارج از دفتر
[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[],"limitations":["منبع فقط snippet دارد و برای گزارش واقعیت کافی نیست"]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    result = validate_claim_evidence(
        content,
        [{"url": "https://example.com/search", "snippet": "سرنخ کوتاه"}],
        [],
    )
    assert result["status"] == "blocked"
    assert any(item["code"] == "invalid_claim_evidence_ledger" for item in result["findings"])


def test_claim_ledger_allows_empty_claims_only_with_explicit_limitations():
    from vitrin_ai.quality import validate_claim_evidence

    content = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[],"limitations":["منابع موجود فقط snippet هستند و هیچ ادعای factual از آن‌ها پذیرفته نشد."]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    result = validate_claim_evidence(
        content,
        [{"url": "https://example.com/search", "snippet": "سرنخ کوتاه"}],
        [],
    )
    assert result["status"] == "traceable_review_required"
    assert result["claim_count"] == 0
    assert result["owner_review_required"] is True


def test_claim_ledger_rejects_empty_findings_without_a_reason():
    from vitrin_ai.quality import validate_claim_evidence

    content = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[],"limitations":[]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    result = validate_claim_evidence(content, [], [])
    assert result["status"] == "blocked"


def test_claim_ledger_rejects_inference_based_only_on_search_snippet():
    from vitrin_ai.quality import validate_claim_evidence

    content = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[{"claim":"یک استنباط درباره روند","source_url":"https://example.com/search","evidence_quote":"این فقط یک snippet کوتاه از نتیجه جست‌وجو است","kind":"inference"}],"limitations":[]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    result = validate_claim_evidence(
        content,
        [{"url": "https://example.com/search", "snippet": "این فقط یک snippet کوتاه از نتیجه جست‌وجو است"}],
        [],
    )
    assert result["status"] == "blocked"
    assert any(item["code"] == "inference_requires_captured_page" for item in result["findings"])
