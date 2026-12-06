import json

import pytest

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



def _ledger_with_factual_claim():
    return """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[{"claim":"گزارش می‌گوید رشد سالانه ۱۲ درصد بوده است","source_url":"https://example.com/report","evidence_quote":"این گزارش رشد سالانه ۱۲ درصد را ثبت کرده است","kind":"direct_observation"}],"limitations":[]} 
[[/VITRIN_CLAIM_EVIDENCE]]"""


def test_semantic_review_accepts_second_model_support_but_never_calls_it_verified():
    from vitrin_ai.quality import validate_semantic_review

    review = """[[VITRIN_SEMANTIC_REVIEW]]
{"reviews":[{"claim_index":1,"verdict":"supported","reason":"متن صفحه همان شاخص و مقدار را صریحاً بیان می‌کند."}],"unlisted_claims":[]}
[[/VITRIN_SEMANTIC_REVIEW]]"""
    result = validate_semantic_review(review, _ledger_with_factual_claim())
    assert result["status"] == "model_supported_review_required"
    assert result["semantic_entailment_verified"] is False
    assert result["owner_review_required"] is True


@pytest.mark.parametrize("verdict", ["unsupported", "uncertain"])
def test_semantic_review_blocks_unsupported_or_uncertain_claims(verdict):
    from vitrin_ai.quality import validate_semantic_review

    review = f"""[[VITRIN_SEMANTIC_REVIEW]]
{{"reviews":[{{"claim_index":1,"verdict":"{verdict}","reason":"شاهد برای همه اجزای ادعا کافی نیست."}}],"unlisted_claims":[]}}
[[/VITRIN_SEMANTIC_REVIEW]]"""
    result = validate_semantic_review(review, _ledger_with_factual_claim())
    assert result["status"] == "blocked"
    assert result["semantic_entailment_verified"] is False


def test_semantic_review_blocks_missing_claim_verdict_and_free_prose():
    from vitrin_ai.quality import validate_semantic_review

    review = """نتیجه: تأیید شد
[[VITRIN_SEMANTIC_REVIEW]]
{"reviews":[]}
[[/VITRIN_SEMANTIC_REVIEW]]"""
    result = validate_semantic_review(review, _ledger_with_factual_claim())
    assert result["status"] == "blocked"
    assert any(item["code"] == "invalid_semantic_review" for item in result["findings"])


def test_semantic_review_is_not_called_for_unverified_leads_only():
    from vitrin_ai.quality import validate_semantic_review

    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[{"claim":"سرنخ اولیه","source_url":"https://example.com/search","evidence_quote":"این فقط یک snippet کوتاه از نتیجه جست‌وجو است","kind":"unverified_lead"}],"limitations":[]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    result = validate_semantic_review("", ledger)
    assert result["status"] == "not_required"
    assert result["review_count"] == 0


def test_semantic_review_blocks_material_page_claim_omitted_from_ledger():
    from vitrin_ai.quality import validate_semantic_review

    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[{"claim":"سرنخ اولیه","source_url":"https://example.com/report","evidence_quote":"گزارش سالانه نمونه","kind":"unverified_lead"}],"limitations":[]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    page_records = [{
        "url": "https://example.com/report",
        "visible_text": "گزارش سالانه نمونه، رشد درآمد شرکت در سال گذشته ۱۸ درصد بوده است.",
    }]
    review = """[[VITRIN_SEMANTIC_REVIEW]]
{"reviews":[],"unlisted_claims":[{"source_url":"https://example.com/report","claim":"رشد درآمد شرکت در سال گذشته ۱۸ درصد بوده است","evidence_quote":"رشد درآمد شرکت در سال گذشته ۱۸ درصد بوده است","reason":"این گزاره factual و مرتبط در دفتر claims ثبت نشده است."}]}
[[/VITRIN_SEMANTIC_REVIEW]]"""
    result = validate_semantic_review(review, ledger, page_records=page_records)
    assert result["status"] == "blocked"
    assert any(item["code"] == "unlisted_source_claim" for item in result["findings"])
    assert result["semantic_entailment_verified"] is False


def test_semantic_review_runs_page_coverage_when_ledger_has_no_factual_claims():
    from vitrin_ai.quality import validate_semantic_review

    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[{"claim":"سرنخ اولیه","source_url":"https://example.com/report","evidence_quote":"گزارش سالانه نمونه","kind":"unverified_lead"}],"limitations":[]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    review = """[[VITRIN_SEMANTIC_REVIEW]]
{"reviews":[],"unlisted_claims":[]}
[[/VITRIN_SEMANTIC_REVIEW]]"""
    result = validate_semantic_review(
        review,
        ledger,
        page_records=[{
            "url": "https://example.com/report",
            "visible_text": "گزارش سالانه نمونه، بدون گزاره factual مرتبط دیگر.",
        }],
    )
    assert result["status"] == "coverage_review_required"
    assert result["review_count"] == 0
    assert result["unlisted_claim_count"] == 0
    assert result["page_count"] == 1


def test_semantic_review_rejects_unlisted_claim_quote_not_in_captured_page():
    from vitrin_ai.quality import validate_semantic_review

    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[],"limitations":["در این آزمون ادعای مستند ثبت نشده است."]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    review = """[[VITRIN_SEMANTIC_REVIEW]]
{"reviews":[],"unlisted_claims":[{"source_url":"https://example.com/report","claim":"ادعای ساختگی","evidence_quote":"این نقل‌قول در صفحه نیست","reason":"دلیل"}]}
[[/VITRIN_SEMANTIC_REVIEW]]"""
    result = validate_semantic_review(
        review,
        ledger,
        page_records=[{
            "url": "https://example.com/report",
            "visible_text": "متن واقعی صفحه.",
        }],
    )
    assert result["status"] == "blocked"
    assert any(item["code"] == "unlisted_claim_quote_not_found" for item in result["findings"])



def test_final_draft_review_accepts_factual_assertion_mapped_to_supported_claim():
    from vitrin_ai.quality import validate_final_draft_review

    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[{"claim":"گزارش رشد سالانه ۱۲ درصد را ثبت کرده است","source_url":"https://example.com/report","evidence_quote":"این گزارش رشد سالانه ۱۲ درصد را ثبت کرده است","kind":"direct_observation"}],"limitations":[]} 
[[/VITRIN_CLAIM_EVIDENCE]]"""
    body = "عنوان پست\n\nاین گزارش رشد سالانه ۱۲ درصد را ثبت کرده است."
    review = """[[VITRIN_DRAFT_SEMANTIC_REVIEW]]
{"assertions":[{"assertion_index":1,"assertion":"این گزارش رشد سالانه ۱۲ درصد را ثبت کرده است","claim_index":1,"verdict":"supported","reason":"ادعا و مقدار با نقل‌قول صفحه یکسان است."}],"unmapped_assertions":[]}
[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]"""
    result = validate_final_draft_review(
        review,
        body,
        ledger,
        page_records=[{
            "url": "https://example.com/report#section",
            "visible_text": "این گزارش رشد سالانه ۱۲ درصد را ثبت کرده است.",
        }],
        source_urls=["https://example.com/report"],
    )
    assert result["status"] == "draft_claims_supported_review_required"
    assert result["assertion_count"] == 1
    assert result["supported_count"] == 1
    assert result["unmapped_assertion_count"] == 0


def test_final_draft_review_blocks_unmapped_factual_assertion():
    from vitrin_ai.quality import validate_final_draft_review

    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[],"limitations":["هیچ ادعای factual پشتیبانی‌شده‌ای در این مأموریت ثبت نشده است."]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    body = "عنوان پست\n\nفروش شرکت در سال گذشته ۱۸ درصد رشد کرد."
    review = """[[VITRIN_DRAFT_SEMANTIC_REVIEW]]
{"assertions":[],"unmapped_assertions":[{"assertion":"فروش شرکت در سال گذشته ۱۸ درصد رشد کرد.","verdict":"unsupported","reason":"هیچ claim پشتیبانی‌شده‌ای این گزاره را پوشش نمی‌دهد."}]}
[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]"""
    result = validate_final_draft_review(review, body, ledger)
    assert result["status"] == "blocked"
    assert any(item["code"] == "unmapped_draft_assertion" for item in result["findings"])


def test_final_draft_review_requires_the_source_url_for_each_supported_assertion():
    from vitrin_ai.quality import validate_final_draft_review

    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[{"claim":"گزارش رشد سالانه ۱۲ درصد را ثبت کرده است","source_url":"https://example.com/report","evidence_quote":"این گزارش رشد سالانه ۱۲ درصد را ثبت کرده است","kind":"direct_observation"}],"limitations":[]} 
[[/VITRIN_CLAIM_EVIDENCE]]"""
    body = "عنوان پست\n\nاین گزارش رشد سالانه ۱۲ درصد را ثبت کرده است."
    review = """[[VITRIN_DRAFT_SEMANTIC_REVIEW]]
{"assertions":[{"assertion_index":1,"assertion":"این گزارش رشد سالانه ۱۲ درصد را ثبت کرده است","claim_index":1,"verdict":"supported","reason":"با صفحه مطابقت دارد."}],"unmapped_assertions":[]}
[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]"""
    result = validate_final_draft_review(
        review,
        body,
        ledger,
        page_records=[{
            "url": "https://example.com/report",
            "visible_text": "این گزارش رشد سالانه ۱۲ درصد را ثبت کرده است.",
        }],
        source_urls=[],
    )
    assert result["status"] == "blocked"
    assert any(item["code"] == "draft_assertion_missing_source_url" for item in result["findings"])


def test_final_draft_review_allows_a_general_post_without_factual_assertions():
    from vitrin_ai.quality import validate_final_draft_review

    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[],"limitations":["در این مأموریت ادعای factual ثبت نشده است."]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    review = """[[VITRIN_DRAFT_SEMANTIC_REVIEW]]
{"assertions":[],"unmapped_assertions":[]}
[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]"""
    result = validate_final_draft_review(
        review,
        "عنوان پست\n\nیک نکته کاربردی برای شروع کار با ابزارهای هوش مصنوعی.",
        ledger,
    )
    assert result["status"] == "no_factual_assertions_review_required"
    assert result["assertion_count"] == 0



def test_research_page_snapshot_hash_is_order_independent_and_content_sensitive():
    from vitrin_ai.quality import research_page_snapshot_sha256

    first = [
        {"url": "https://example.com/a#part", "visible_text": "متن صفحه اول"},
        {"url": "https://example.com/b", "visible_text": "متن صفحه دوم"},
    ]
    reordered = list(reversed(first))
    changed = [
        {"url": "https://example.com/a#part", "visible_text": "متن صفحه اول تغییر کرد"},
        {"url": "https://example.com/b", "visible_text": "متن صفحه دوم"},
    ]
    assert research_page_snapshot_sha256(first) == research_page_snapshot_sha256(reordered)
    assert research_page_snapshot_sha256(first) != research_page_snapshot_sha256(changed)


def test_research_page_snapshot_hash_rejects_invalid_page_records():
    import pytest

    from vitrin_ai.quality import research_page_snapshot_sha256

    with pytest.raises(ValueError):
        research_page_snapshot_sha256([{"url": "https://example.com/empty", "visible_text": ""}])



def test_final_draft_review_blocks_unregistered_url_in_post_body():
    from vitrin_ai.quality import validate_final_draft_review

    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[],"limitations":["در این مأموریت ادعای factual ثبت نشده است."]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    review = """[[VITRIN_DRAFT_SEMANTIC_REVIEW]]
{"assertions":[],"unmapped_assertions":[]}
[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]"""
    result = validate_final_draft_review(
        review,
        "عنوان پست\\n\\nبرای اطلاعات بیشتر https://unreviewed.example/offer را ببینید.",
        ledger,
        source_urls=[],
    )

    assert result["status"] == "blocked"
    assert any(
        item["code"] == "draft_body_url_missing_source_registration"
        for item in result["findings"]
    )



def test_semantic_review_blocks_non_string_verdict_values():
    from vitrin_ai.quality import validate_semantic_review

    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[{"claim":"گزارش شاخص را ثبت کرده است","source_url":"https://example.com/report","evidence_quote":"این گزارش شاخص نمونه را ثبت کرده است","kind":"direct_observation"}],"limitations":[]} 
[[/VITRIN_CLAIM_EVIDENCE]]"""
    review = """[[VITRIN_SEMANTIC_REVIEW]]
{"reviews":[{"claim_index":1,"verdict":[],"reason":"دلیل"}],"unlisted_claims":[]}
[[/VITRIN_SEMANTIC_REVIEW]]"""
    result = validate_semantic_review(
        review,
        ledger,
        page_records=[{
            "url": "https://example.com/report",
            "visible_text": "این گزارش شاخص نمونه را ثبت کرده است.",
        }],
    )

    assert result["status"] == "blocked"
    assert any(item["code"] == "invalid_semantic_review_entry" for item in result["findings"])


def test_final_draft_review_blocks_non_string_mapped_verdict():
    from vitrin_ai.quality import validate_final_draft_review

    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[{"claim":"گزارش رشد سالانه ۱۲ درصد را ثبت کرده است","source_url":"https://example.com/report","evidence_quote":"این گزارش رشد سالانه ۱۲ درصد را ثبت کرده است","kind":"direct_observation"}],"limitations":[]} 
[[/VITRIN_CLAIM_EVIDENCE]]"""
    body = "عنوان پست\\n\\nاین گزارش رشد سالانه ۱۲ درصد را ثبت کرده است."
    review = """[[VITRIN_DRAFT_SEMANTIC_REVIEW]]
{"assertions":[{"assertion_index":1,"assertion":"این گزارش رشد سالانه ۱۲ درصد را ثبت کرده است","claim_index":1,"verdict":[],"reason":"دلیل"}],"unmapped_assertions":[]}
[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]"""
    result = validate_final_draft_review(
        review,
        body,
        ledger,
        page_records=[{
            "url": "https://example.com/report",
            "visible_text": "این گزارش رشد سالانه ۱۲ درصد را ثبت کرده است.",
        }],
        source_urls=["https://example.com/report"],
    )

    assert result["status"] == "blocked"
    assert any(item["code"] == "invalid_draft_assertion" for item in result["findings"])


def test_final_draft_review_blocks_non_string_unmapped_verdict():
    from vitrin_ai.quality import validate_final_draft_review

    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[],"limitations":["هیچ ادعای factual پشتیبانی‌شده‌ای ثبت نشده است."]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    body = "عنوان پست\\n\\nفروش شرکت در سال گذشته ۱۸ درصد رشد کرد."
    review = """[[VITRIN_DRAFT_SEMANTIC_REVIEW]]
{"assertions":[],"unmapped_assertions":[{"assertion":"فروش شرکت در سال گذشته ۱۸ درصد رشد کرد.","verdict":{},"reason":"دلیل"}]}
[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]"""
    result = validate_final_draft_review(review, body, ledger)

    assert result["status"] == "blocked"
    assert any(
        item["code"] == "invalid_unmapped_draft_assertion"
        for item in result["findings"]
    )



def test_final_draft_review_checks_factual_statements_in_media_brief():
    from vitrin_ai.quality import validate_final_draft_review

    claim = "گزارش فروش شرکت در سال گذشته رشد ۱۲ درصدی را ثبت کرده است"
    quote = "این گزارش فروش شرکت در سال گذشته رشد ۱۲ درصدی را ثبت کرده است."
    ledger = (
        "[[VITRIN_CLAIM_EVIDENCE]]\n"
        + json.dumps({
            "claims": [{
                "claim": claim,
                "source_url": "https://example.com/report",
                "evidence_quote": quote,
                "kind": "direct_observation",
            }],
            "limitations": [],
        }, ensure_ascii=False)
        + "\n[[/VITRIN_CLAIM_EVIDENCE]]"
    )
    media_brief = "سوژه اصلی: نمودار فروش شرکت در سال گذشته رشد ۱۲ درصدی را نشان می‌دهد."
    review = (
        "[[VITRIN_DRAFT_SEMANTIC_REVIEW]]\n"
        + json.dumps({
            "assertions": [{
                "assertion_index": 1,
                "assertion": "نمودار فروش شرکت در سال گذشته رشد ۱۲ درصدی را نشان می‌دهد.",
                "claim_index": 1,
                "verdict": "supported",
                "reason": "مقدار و بازه زمانی با شاهد صفحه سازگار است.",
            }],
            "unmapped_assertions": [],
        }, ensure_ascii=False)
        + "\n[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]"
    )
    result = validate_final_draft_review(
        review,
        "عنوان پست\n\nمتن عمومی بدون ادعای عددی.",
        ledger,
        page_records=[{"url": "https://example.com/report", "visible_text": quote}],
        source_urls=["https://example.com/report"],
        media_brief=media_brief,
    )

    assert result["status"] == "draft_claims_supported_review_required"
    assert result["supported_count"] == 1


def test_final_draft_review_blocks_unregistered_url_in_media_brief():
    from vitrin_ai.quality import validate_final_draft_review

    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[],"limitations":["هیچ ادعای factual پشتیبانی‌شده‌ای ثبت نشده است."]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    review = """[[VITRIN_DRAFT_SEMANTIC_REVIEW]]
{"assertions":[],"unmapped_assertions":[]}
[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]"""
    result = validate_final_draft_review(
        review,
        "عنوان پست\\n\\nمتن عمومی.",
        ledger,
        media_brief="پرامپت رسانه: از https://unregistered.example/image استفاده کن.",
    )

    assert result["status"] == "blocked"
    assert any(
        item["code"] == "draft_body_url_missing_source_registration"
        for item in result["findings"]
    )



def test_final_draft_review_blocks_numeric_claims_missing_from_assertion_review():
    from vitrin_ai.quality import validate_final_draft_review

    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[],"limitations":["ادعای عددی پشتیبانی‌شده‌ای ثبت نشده است."]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    review = """[[VITRIN_DRAFT_SEMANTIC_REVIEW]]
{"assertions":[],"unmapped_assertions":[]}
[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]"""
    result = validate_final_draft_review(
        review,
        "عنوان پست\\n\\nفروش در سال ۲۰۲۶ رشد ۱۸ درصدی داشت.",
        ledger,
    )

    assert result["status"] == "blocked"
    tokens = [
        item["message"]
        for item in result["findings"]
        if item["code"] == "final_numeric_token_unmapped"
    ]
    assert any("۲۰۲۶" in message for message in tokens)
    assert any("۱۸ درصد" in message for message in tokens)


def test_final_draft_review_does_not_treat_list_numbers_as_factual_claims():
    from vitrin_ai.quality import validate_final_draft_review

    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[],"limitations":["این پست فقط فهرستی عمومی و بدون ادعای factual است."]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    review = """[[VITRIN_DRAFT_SEMANTIC_REVIEW]]
{"assertions":[],"unmapped_assertions":[]}
[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]"""
    result = validate_final_draft_review(
        review,
        "عنوان پست\\n\\n۱. نکته اول\\n۲. نکته دوم\\n۳. نکته سوم",
        ledger,
    )

    assert result["status"] == "no_factual_assertions_review_required"


def test_final_draft_review_ignores_digits_inside_registered_urls():
    from vitrin_ai.quality import validate_final_draft_review

    url = "https://example.com/report-2026"
    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[],"limitations":["در متن ادعای factual ثبت نشده است."]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    review = """[[VITRIN_DRAFT_SEMANTIC_REVIEW]]
{"assertions":[],"unmapped_assertions":[]}
[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]"""
    result = validate_final_draft_review(
        review,
        f"عنوان پست\\n\\nبرای مشاهده صفحه: {url}",
        ledger,
        source_urls=[url],
    )

    assert result["status"] == "no_factual_assertions_review_required"


def test_final_draft_review_requires_each_number_in_copy_to_be_reviewed():
    from vitrin_ai.quality import validate_final_draft_review

    url = "https://example.com/report"
    claim = "گزارش رشد سالانه ۱۲ درصد را ثبت کرده است"
    quote = "این گزارش رشد سالانه ۱۲ درصد را ثبت کرده است."
    ledger = (
        "[[VITRIN_CLAIM_EVIDENCE]]\\n"
        + json.dumps({
            "claims": [{
                "claim": claim,
                "source_url": url,
                "evidence_quote": quote,
                "kind": "direct_observation",
            }],
            "limitations": [],
        }, ensure_ascii=False)
        + "\\n[[/VITRIN_CLAIM_EVIDENCE]]"
    )
    body = "عنوان پست\\n\\nاین گزارش رشد سالانه ۱۲ درصد را ثبت کرده است و در سال ۲۰۲۵ منتشر شد."
    review = (
        "[[VITRIN_DRAFT_SEMANTIC_REVIEW]]\\n"
        + json.dumps({
            "assertions": [{
                "assertion_index": 1,
                "assertion": claim,
                "claim_index": 1,
                "verdict": "supported",
                "reason": "نقل‌قول صفحه رشد ۱۲ درصدی را پشتیبانی می‌کند.",
            }],
            "unmapped_assertions": [],
        }, ensure_ascii=False)
        + "\\n[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]"
    )
    result = validate_final_draft_review(
        review,
        body,
        ledger,
        page_records=[{"url": url, "visible_text": quote}],
        source_urls=[url],
    )

    assert result["status"] == "blocked"
    assert any(
        item["code"] == "final_numeric_token_unmapped"
        and "۲۰۲۵" in item["message"]
        for item in result["findings"]
    )
