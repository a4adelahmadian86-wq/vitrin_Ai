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
    result = validate_stage_output(
        "S02",
        "گزارش مستند بر پایه https://approved.example/report",
        {"https://approved.example/report"},
    )
    assert result["status"] == "passed"
    assert result["independent_fact_check"] is False
    assert result["owner_review_required"] is True


def test_s14_always_requires_owner_review_even_when_static_checks_pass():
    result = validate_stage_output("S14", "گزارش کنترل کیفیت آماده بررسی است.")
    assert result["status"] == "review_required"
    assert result["independent_fact_check"] is False
