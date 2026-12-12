import ast
import hashlib
import json
from pathlib import Path

import pytest

from vitrin_ai.missions import MissionManager
from vitrin_ai.store import Store
from vitrin_ai.web_handoff import ChatGPTWebHandoff, ChatGPTWebHandoffError


def structured_post_response(
    source_urls=None,
    heading="# نتیجه",
    *,
    claims=None,
    research_reviews=None,
    unlisted_claims=None,
    assertions=None,
    unmapped_assertions=None,
    draft_title="آشنایی با کاربردهای هوش مصنوعی",
    draft_body=None,
    visual_brief=None,
):
    payload = {
        "selected_topic": "آموزش کاربردی هوش مصنوعی",
        "title": draft_title,
        "body": draft_body or draft_title + "\n\nمتن کامل پست با توضیح، CTA و هشتگ",
        "cta": "نظر خود را بنویسید",
        "hashtags": ["هوش_مصنوعی"],
        "source_urls": list(source_urls or []),
        "visual_brief": visual_brief if visual_brief is not None else (
            "نوع رسانه: تصویر ثابت\n"
            "هدف ارتباطی: معرفی کاربردهای عملی هوش مصنوعی\n"
            "سوژه اصلی: میز کار ساده با یک لپ‌تاپ و نمودارهای انتزاعی\n"
            "ترکیب‌بندی: قاب عمودی با سوژه در مرکز و فضای خلوت در بالا\n"
            "نسبت تصویر: 4:5\n"
            "ابعاد پیشنهادی فایل: 1080×1350 px\n"
            "پرامپت آماده کپی: یک تصویر آموزشی مینیمال با نور نرم و پس‌زمینه روشن بساز؛ بدون نوشته داخل تصویر.\n"
            "پالت رنگ: آبی و خاکستری خنثی با کنتراست مناسب\n"
            "متن دقیق روی رسانه: ندارد\n"
            "فضای امن متن فارسی: نیاز نیست\n"
            "متن جایگزین: میز کار ساده با لپ‌تاپ و نمودارهای انتزاعی در فضای روشن\n"
            "نماها/فریم‌ها: یک قاب ثابت\n"
            "محدودیت‌ها: بدون لوگوی ساختگی، ادعای عددی یا سبک دارای حق نشر."
        ),
    }
    return (
        heading + "\n" + ("گزارش تحلیلی و محدودیت‌های داده عمومی. " * 20)
        + "\n[[VITRIN_SELECTED_TOPIC_DRAFT]]\n"
        + json.dumps(payload, ensure_ascii=False)
        + "\n[[/VITRIN_SELECTED_TOPIC_DRAFT]]"
        + "\n[[VITRIN_CLAIM_EVIDENCE]]\n"
        + json.dumps({
            "claims": list(claims or []),
            "limitations": (
                ["در نمونه آزمایشی ادعای factual بیرونی ثبت نشده است."]
                if not claims else []
            ),
        }, ensure_ascii=False)
        + "\n[[/VITRIN_CLAIM_EVIDENCE]]"
        + "\n[[VITRIN_SEMANTIC_REVIEW]]\n"
        + json.dumps({
            "reviews": list(research_reviews or []),
            "unlisted_claims": list(unlisted_claims or []),
        }, ensure_ascii=False)
        + "\n[[/VITRIN_SEMANTIC_REVIEW]]"
        + "\n[[VITRIN_DRAFT_SEMANTIC_REVIEW]]\n"
        + json.dumps({
            "assertions": list(assertions or []),
            "unmapped_assertions": list(unmapped_assertions or []),
        }, ensure_ascii=False)
        + "\n[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]"
    )


def make_mission(tmp_path, *, attachment=None):
    store = Store(tmp_path / "vitrin.sqlite3")
    manager = MissionManager(store)
    paths = [str(attachment)] if attachment else []
    mission_id = manager.create(
        scope="channel_content",
        title="بسته محتوایی آزمایشی",
        brief="یک خروجی کامل و قابل استفاده تهیه کن.",
        attachment_paths=paths,
    )
    return store, manager, mission_id


def test_prepare_handoff_contains_brief_and_verified_attachment(tmp_path):
    source = tmp_path / "requirements.md"
    source.write_text("# نیازمندی‌ها\nمتن مستندات", encoding="utf-8")
    store, manager, mission_id = make_mission(tmp_path, attachment=source)
    try:
        handoff = ChatGPTWebHandoff(store, tmp_path / "deliveries")
        prompt = handoff.prepare(mission_id)
        assert "بسته محتوایی آزمایشی" in prompt
        assert "متن مستندات" in prompt
        assert "هیچ پیام" in prompt
        assert "هیچ اعتبار پولی" in prompt
        assert manager.get(mission_id)["status"] == "waiting_for_web_response"
    finally:
        store.close()



def test_validate_attachment_path_accepts_supported_formats_with_content_inspection(tmp_path):
    import zipfile

    text_file = tmp_path / "brand-guide.md"
    text_file.write_text("# راهنمای برند", encoding="utf-8")
    docx_file = tmp_path / "brand-guide.docx"
    xml = (
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body><w:p><w:r><w:t>راهنمای برند</w:t></w:r></w:p></w:body></w:document>"
    )
    with zipfile.ZipFile(docx_file, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", xml)

    assert ChatGPTWebHandoff.validate_attachment_path(text_file, inspect_content=True) == text_file
    assert ChatGPTWebHandoff.validate_attachment_path(docx_file, inspect_content=True) == docx_file


def test_validate_attachment_path_rejects_unsupported_and_oversized_files(tmp_path):
    pdf_file = tmp_path / "guide.pdf"
    pdf_file.write_bytes(b"%PDF-1.7")
    large_text = tmp_path / "large.txt"
    large_text.write_bytes(b"x" * (ChatGPTWebHandoff.MAX_TEXT_FILE_BYTES + 1))

    with pytest.raises(ChatGPTWebHandoffError, match="پشتیبانی نمی‌شود"):
        ChatGPTWebHandoff.validate_attachment_path(pdf_file)
    with pytest.raises(ChatGPTWebHandoffError, match="سقف ۲ مگابایت"):
        ChatGPTWebHandoff.validate_attachment_path(large_text)




def test_validate_attachment_path_rejects_invalid_docx_and_non_utf8_text_before_mission_creation(tmp_path):
    invalid_docx = tmp_path / "broken.docx"
    invalid_docx.write_bytes(b"not a zip archive")
    invalid_text = tmp_path / "broken.txt"
    invalid_text.write_bytes(b"\xff\xfe\x00")

    with pytest.raises(ChatGPTWebHandoffError, match="ساختار DOCX معتبر نیست"):
        ChatGPTWebHandoff.validate_attachment_path(invalid_docx, inspect_content=True)
    with pytest.raises(ChatGPTWebHandoffError, match="UTF-8 معتبر"):
        ChatGPTWebHandoff.validate_attachment_path(invalid_text, inspect_content=True)


def test_content_reference_ui_starts_channel_content_and_validates_files():
    source = Path("src/vitrin_ai/desktop.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    home = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == "_home_tab")
    intake = next(
        node for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "open_content_reference_intake"
    )

    assert any(
        isinstance(node, ast.Attribute) and node.attr == "open_content_reference_intake"
        for node in ast.walk(home)
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "measure_attachment_context"
        for node in ast.walk(intake)
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "create"
        and isinstance(node.func.value, ast.Attribute)
        and node.func.value.attr == "missions"
        and any(
            keyword.arg == "scope"
            and isinstance(keyword.value, ast.Constant)
            and keyword.value.value == "channel_content"
            for keyword in node.keywords
        )
        for node in ast.walk(intake)
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "_collect_public_research_before_approval"
        and any(
            keyword.arg == "for_groq"
            and isinstance(keyword.value, ast.Constant)
            and keyword.value.value is False
            for keyword in node.keywords
        )
        for node in ast.walk(intake)
    )


def test_prepare_rejects_pdf_reference_instead_of_silently_ignoring_it(tmp_path):
    source = tmp_path / "reference.pdf"
    source.write_bytes(b"%PDF-1.7")
    store, manager, mission_id = make_mission(tmp_path, attachment=source)
    try:
        with pytest.raises(ChatGPTWebHandoffError, match="پشتیبانی نمی‌شود"):
            ChatGPTWebHandoff(store, tmp_path / "deliveries").prepare(mission_id)
        assert manager.get(mission_id)["status"] == "waiting_for_executor"
    finally:
        store.close()


def test_prepare_fails_closed_when_attachment_hash_changed(tmp_path):
    source = tmp_path / "requirements.md"
    source.write_text("original", encoding="utf-8")
    store, manager, mission_id = make_mission(tmp_path, attachment=source)
    try:
        mission = manager.get(mission_id)
        Path(mission["attachments"][0]["stored_path"]).write_text("tampered", encoding="utf-8")
        with pytest.raises(ChatGPTWebHandoffError, match="تغییر کرده"):
            ChatGPTWebHandoff(store, tmp_path / "deliveries").prepare(mission_id)
        assert manager.get(mission_id)["status"] == "waiting_for_executor"
    finally:
        store.close()



def test_prepare_hashes_text_attachments_without_loading_whole_file(tmp_path, monkeypatch):
    source = tmp_path / "brand-guide.md"
    source.write_text("# راهنمای برند\n" + ("لحن روشن و دقیق. " * 2000), encoding="utf-8")
    store, manager, mission_id = make_mission(tmp_path, attachment=source)
    try:
        def forbidden_read_bytes(_path):
            raise AssertionError("Web handoff must hash attachments incrementally.")

        monkeypatch.setattr(Path, "read_bytes", forbidden_read_bytes)
        prompt = ChatGPTWebHandoff(store, tmp_path / "deliveries").prepare(mission_id)
        assert "راهنمای برند" in prompt
        assert "لحن روشن و دقیق" in prompt
    finally:
        store.close()


def test_prepare_rejects_oversized_text_attachment_before_reading_it(tmp_path):
    source = tmp_path / "large-guide.txt"
    source.write_bytes(b"x" * (ChatGPTWebHandoff.MAX_TEXT_FILE_BYTES + 1))
    store, manager, mission_id = make_mission(tmp_path, attachment=source)
    try:
        with pytest.raises(ChatGPTWebHandoffError, match="سقف ۲ مگابایت"):
            ChatGPTWebHandoff(store, tmp_path / "deliveries").prepare(mission_id)
        assert manager.get(mission_id)["status"] == "waiting_for_executor"
    finally:
        store.close()



def test_prepare_rejects_per_file_text_overflow_without_truncating(tmp_path):
    source = tmp_path / "long-reference.txt"
    source.write_text("م" * (ChatGPTWebHandoff.MAX_FILE_CHARS + 1), encoding="utf-8")
    store, manager, mission_id = make_mission(tmp_path, attachment=source)
    try:
        with pytest.raises(ChatGPTWebHandoffError, match="بیش از 40,000 نویسه"):
            ChatGPTWebHandoff(store, tmp_path / "deliveries").prepare(mission_id)
        assert manager.get(mission_id)["status"] == "waiting_for_executor"
    finally:
        store.close()


def test_prepare_rejects_total_reference_context_overflow(tmp_path):
    sources = []
    for index in range(3):
        source = tmp_path / f"reference-{index}.txt"
        source.write_text("م" * ChatGPTWebHandoff.MAX_FILE_CHARS, encoding="utf-8")
        sources.append(source)
    store, manager, mission_id = make_mission(tmp_path, attachment=sources[0])
    try:
        mission = manager.get(mission_id)
        mission["attachments"] = [
            {**mission["attachments"][0], "name": path.name, "stored_path": str(path),
             "size_bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            for path in sources
        ]
        handoff = ChatGPTWebHandoff(store, tmp_path / "deliveries")
        with pytest.raises(ChatGPTWebHandoffError, match="مجموع متن مستندات"):
            handoff._read_attachments(mission)
    finally:
        store.close()


def test_measure_attachment_context_enforces_per_file_and_total_limits(tmp_path):
    sources = []
    for index in range(3):
        source = tmp_path / f"context-{index}.txt"
        source.write_text("م" * ChatGPTWebHandoff.MAX_FILE_CHARS, encoding="utf-8")
        sources.append(source)
    with pytest.raises(ChatGPTWebHandoffError, match="مجموع متن مستندات"):
        ChatGPTWebHandoff.measure_attachment_context(sources)


def test_prepare_extracts_docx_with_bounded_xml(tmp_path):
    import zipfile

    source = tmp_path / "brand-guide.docx"
    xml = (
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body><w:p><w:r><w:t>راهنمای برند DOCX</w:t></w:r></w:p></w:body></w:document>"
    )
    with zipfile.ZipFile(source, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", xml)
    store, manager, mission_id = make_mission(tmp_path, attachment=source)
    try:
        prompt = ChatGPTWebHandoff(store, tmp_path / "deliveries").prepare(mission_id)
        assert "راهنمای برند DOCX" in prompt
    finally:
        store.close()


def test_prepare_rejects_docx_expansion_beyond_xml_limit(tmp_path):
    import zipfile

    source = tmp_path / "oversized.docx"
    xml = (
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body><w:p><w:r><w:t>"
        + ("x" * (ChatGPTWebHandoff.MAX_DOCX_XML_BYTES + 1))
        + "</w:t></w:r></w:p></w:body></w:document>"
    )
    with zipfile.ZipFile(source, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", xml)
    store, manager, mission_id = make_mission(tmp_path, attachment=source)
    try:
        with pytest.raises(ChatGPTWebHandoffError, match="XML اصلی DOCX"):
            ChatGPTWebHandoff(store, tmp_path / "deliveries").prepare(mission_id)
        assert manager.get(mission_id)["status"] == "waiting_for_executor"
    finally:
        store.close()


def test_prepare_rejects_docx_with_excessive_archive_entries(tmp_path):
    import zipfile

    source = tmp_path / "many-parts.docx"
    with zipfile.ZipFile(source, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", "<document/>")
        for index in range(ChatGPTWebHandoff.MAX_DOCX_ENTRIES):
            archive.writestr(f"extra/{index}.xml", "<x/>")
    store, manager, mission_id = make_mission(tmp_path, attachment=source)
    try:
        with pytest.raises(ChatGPTWebHandoffError, match="اجزای داخلی DOCX"):
            ChatGPTWebHandoff(store, tmp_path / "deliveries").prepare(mission_id)
    finally:
        store.close()


def test_deliver_imports_owner_returned_response_and_records_hash(tmp_path):
    store, manager, mission_id = make_mission(tmp_path)
    try:
        handoff = ChatGPTWebHandoff(store, tmp_path / "deliveries")
        handoff.prepare(mission_id)
        response = structured_post_response()
        result = handoff.deliver(mission_id, response)
        path = Path(result["artifact_path"])
        assert path.is_file()
        assert hashlib.sha256(path.read_bytes()).hexdigest() == result["artifact_sha256"]
        assert "ChatGPT Web" in path.read_text(encoding="utf-8")
        assert manager.get(mission_id)["status"] == "completed"
        events = store.db.execute("SELECT event_type FROM mission_events WHERE mission_id=?", (mission_id,)).fetchall()
        assert any(e["event_type"] == "mission.delivered_from_web_ai" for e in events)
    finally:
        store.close()


def test_deliver_rejects_short_response_and_wrong_state(tmp_path):
    store, manager, mission_id = make_mission(tmp_path)
    try:
        handoff = ChatGPTWebHandoff(store, tmp_path / "deliveries")
        with pytest.raises(ChatGPTWebHandoffError, match="در انتظار پاسخ"):
            handoff.deliver(mission_id, "short")
        handoff.prepare(mission_id)
        with pytest.raises(ChatGPTWebHandoffError, match="حداقل"):
            handoff.deliver(mission_id, "short")
        assert manager.get(mission_id)["status"] == "waiting_for_web_response"
    finally:
        store.close()


def test_handoff_remembers_selected_provider_across_response_import(tmp_path):
    store, manager, mission_id = make_mission(tmp_path)
    try:
        handoff = ChatGPTWebHandoff(store, tmp_path / "deliveries")
        handoff.prepare(mission_id, provider_id="chatgpt")
        response = structured_post_response(heading="# نتیجه جایگزین")
        result = handoff.deliver(mission_id, response)
        saved = Path(result["artifact_path"]).read_text(encoding="utf-8")
        assert "ChatGPT Web" in saved
        assert result["model"].startswith("ChatGPT Web")
    finally:
        store.close()



def test_chatgpt_research_context_describes_pinned_search_snippets_without_pages(tmp_path):
    from vitrin_ai.research import SearchResult

    store, manager, mission_id = make_mission(tmp_path)
    try:
        source = SearchResult(
            query="موضوع کانال",
            engine="duckduckgo",
            title="سرنخ عمومی",
            url="https://example.com/lead",
            snippet="این فقط یک سرنخ جست‌وجوی تأییدنشده است.",
            collected_at="2026-12-12T10:00:00+00:00",
        )
        manager.save_research_sources(mission_id, [source])
        prompt = ChatGPTWebHandoff(store, tmp_path / "deliveries").prepare(mission_id)

        assert "endpoint ثابت DuckDuckGo HTML" in prompt
        assert "DNS-pinned" in prompt
        assert "در اجرای فعلی هیچ صفحه نتیجه‌ای در Firefox باز نشده است" in prompt
        assert "متن صفحه منبع در دسترس نیست" in prompt
        assert "هیچ ادعای factual، عدد، روند بازار یا نقل‌قول را فقط بر پایه snippet مطرح نکن" in prompt
        assert "نتایج قابل‌مشاهده جست‌وجوی عمومی Firefox ثبت شده‌اند" not in prompt
    finally:
        store.close()


def test_manual_chatgpt_handoff_includes_channel_research_as_untrusted_evidence(tmp_path):
    from vitrin_ai.research import PageEvidence, SearchResult

    store, manager, mission_id = make_mission(tmp_path)
    try:
        source = SearchResult(
            query="پرسش‌های پرتکرار مخاطب",
            engine="duckduckgo",
            title="پرسش‌های مخاطبان",
            url="https://example.com/questions",
            snippet="سرنخ جست‌وجوی عمومی؛ تأییدنشده",
            collected_at="2026-11-25T06:00:00+00:00",
        )
        page = PageEvidence(
            query=source.query, engine=source.engine, title="متن صفحه پرسش‌ها",
            url=source.url, visible_text="محتوای صفحه عمومی " * 30,
            collected_at=source.collected_at,
        )
        manager.save_research_sources(mission_id, [source])
        manager.save_research_pages(mission_id, [page])
        prompt = ChatGPTWebHandoff(store, tmp_path / "deliveries").prepare(mission_id)
        assert "تحقیق عمومی مرتبط با موضوع کانال" in prompt
        assert "https://example.com/questions" in prompt
        assert "متن صفحه پرسش‌ها" in prompt
        assert "متن صفحه‌های ثبت‌شده قبلی" in prompt
        assert "در اجرای فعلی هیچ صفحه نتیجه‌ای در Firefox باز نشده است" in prompt
        assert "غیرقابل‌اعتمادند" in prompt
    finally:
        store.close()



def test_channel_content_handoff_includes_structured_draft_contract(tmp_path):
    store, manager, mission_id = make_mission(tmp_path)
    try:
        prompt = ChatGPTWebHandoff(store, tmp_path / "deliveries").prepare(
            mission_id, provider_id="chatgpt"
        )
        assert "[[VITRIN_SELECTED_TOPIC_DRAFT]]" in prompt
        assert "[[/VITRIN_SELECTED_TOPIC_DRAFT]]" in prompt
        assert '"source_urls": []' in prompt
        assert '"visual_brief": "..."' in prompt
        assert "نوع رسانه" in prompt
        assert "ابعاد پیشنهادی فایل" in prompt
        assert "پرامپت آماده کپی" in prompt
        assert "[[VITRIN_CLAIM_EVIDENCE]]" in prompt
        assert "[[VITRIN_SEMANTIC_REVIEW]]" in prompt
        assert "[[VITRIN_DRAFT_SEMANTIC_REVIEW]]" in prompt
        assert "خودبازبینی همان مدل وب" in prompt
        assert "تولید دستی تصویر/ویدئو" in prompt
        assert "این فعلاً توسط کارفرما نبوده و خودمون فرضی ساختیم" in prompt
        assert "عنوان را دوباره تکرار نکن" in prompt
        assert "هیچ پستی را منتشر نکن" in prompt
        assert "\n\n## قرارداد الزامی پیش‌نویس نهایی کانال\n" in prompt
        assert "\n[[VITRIN_SELECTED_TOPIC_DRAFT]]\n" in prompt
        assert "\\n\\n## قرارداد الزامی پیش‌نویس نهایی کانال" not in prompt
        assert manager.get(mission_id)["status"] == "waiting_for_web_response"
    finally:
        store.close()


def test_deliver_keeps_channel_mission_waiting_when_structured_draft_is_invalid(tmp_path):
    store, manager, mission_id = make_mission(tmp_path)
    try:
        handoff = ChatGPTWebHandoff(store, tmp_path / "deliveries")
        handoff.prepare(mission_id)
        response = "# گزارش\n" + ("پاسخ کامل اما بدون بلوک نهایی. " * 20)
        with pytest.raises(ChatGPTWebHandoffError, match="پیش‌نویس ساختاریافته"):
            handoff.deliver(mission_id, response)
        assert manager.get(mission_id)["status"] == "waiting_for_web_response"
    finally:
        store.close()


def test_deliver_rejects_source_urls_not_recorded_for_the_mission(tmp_path):
    store, manager, mission_id = make_mission(tmp_path)
    try:
        handoff = ChatGPTWebHandoff(store, tmp_path / "deliveries")
        handoff.prepare(mission_id)
        response = structured_post_response(["https://example.com/not-recorded"])
        with pytest.raises(ChatGPTWebHandoffError, match="منبعی ارجاع داده"):
            handoff.deliver(mission_id, response)
        assert manager.get(mission_id)["status"] == "waiting_for_web_response"
    finally:
        store.close()


def test_deliver_accepts_source_url_recorded_for_the_mission(tmp_path):
    from vitrin_ai.research import SearchResult

    store, manager, mission_id = make_mission(tmp_path)
    try:
        source = SearchResult(
            query="آموزش هوش مصنوعی",
            engine="duckduckgo",
            title="راهنمای عمومی",
            url="https://example.com/guide",
            snippet="محتوای عمومی ثبت‌شده",
            collected_at="2026-12-04T10:00:00+00:00",
        )
        manager.save_research_sources(mission_id, [source])
        handoff = ChatGPTWebHandoff(store, tmp_path / "deliveries")
        handoff.prepare(mission_id)
        result = handoff.deliver(mission_id, structured_post_response([source.url]))
        assert Path(result["artifact_path"]).is_file()
        assert manager.get(mission_id)["status"] == "completed"
    finally:
        store.close()


def test_deliver_rejects_post_that_exceeds_limit_after_cta_and_hashtags(tmp_path):
    store, manager, mission_id = make_mission(tmp_path)
    try:
        handoff = ChatGPTWebHandoff(store, tmp_path / "deliveries")
        handoff.prepare(mission_id)
        title = "عنوان"
        payload = {
            "selected_topic": "موضوع",
            "title": title,
            "body": title + "\n\n" + ("x" * 3983),
            "cta": "فراخوان اقدام که هنوز در متن قرار نگرفته است",
            "hashtags": ["#هوش_مصنوعی"],
            "source_urls": [],
        }
        response = (
            "# گزارش\n" + ("گزارش کامل و محدودیت‌ها. " * 20)
            + "\n[[VITRIN_SELECTED_TOPIC_DRAFT]]\n"
            + json.dumps(payload, ensure_ascii=False)
            + "\n[[/VITRIN_SELECTED_TOPIC_DRAFT]]"
        )
        with pytest.raises(ChatGPTWebHandoffError, match="سقف ۴۰۰۰ نویسه"):
            handoff.deliver(mission_id, response)
        assert manager.get(mission_id)["status"] == "waiting_for_web_response"
    finally:
        store.close()



def test_channel_profile_editor_has_a_scrollable_body():
    source = Path("src/vitrin_ai/desktop.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    editor = next(
        node for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "open_channel_profile"
    )
    assert any(
        isinstance(node, ast.Attribute)
        and node.attr == "Canvas"
        and isinstance(node.value, ast.Name)
        and node.value.id == "tk"
        for node in ast.walk(editor)
    )
    assert any(
        isinstance(node, ast.Attribute)
        and node.attr == "Scrollbar"
        and isinstance(node.value, ast.Name)
        and node.value.id == "ttk"
        for node in ast.walk(editor)
    )



def test_manual_channel_handoff_requires_all_evidence_and_review_blocks(tmp_path):
    store, manager, mission_id = make_mission(tmp_path)
    try:
        handoff = ChatGPTWebHandoff(store, tmp_path / "deliveries")
        handoff.prepare(mission_id)
        response = structured_post_response().replace(
            "[[VITRIN_DRAFT_SEMANTIC_REVIEW]]", ""
        ).replace("[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]", "")
        with pytest.raises(ChatGPTWebHandoffError, match="بلوک‌های بازبینی معنایی"):
            handoff.deliver(mission_id, response)
        assert manager.get(mission_id)["status"] == "waiting_for_web_response"
    finally:
        store.close()


def test_search_snippet_only_handoff_can_deliver_nonfactual_draft_with_limitations(tmp_path):
    from vitrin_ai.research import SearchResult

    store, manager, mission_id = make_mission(tmp_path)
    try:
        source = SearchResult(
            query="موضوع کانال",
            engine="duckduckgo",
            title="سرنخ عمومی",
            url="https://example.com/lead",
            snippet="یک سرنخ عمومی تأییدنشده",
            collected_at="2026-12-12T10:00:00+00:00",
        )
        manager.save_research_sources(mission_id, [source])
        handoff = ChatGPTWebHandoff(store, tmp_path / "deliveries")
        handoff.prepare(mission_id)
        response = structured_post_response(
            source_urls=[],
            claims=[],
            research_reviews=[],
            assertions=[],
            unmapped_assertions=[],
            draft_title="یک راهنمای کاربردی برای شروع",
            draft_body="یک راهنمای کاربردی برای شروع\n\nچند گام ساده برای برنامه‌ریزی محتوای بهتر.",
            visual_brief="",
        )
        result = handoff.deliver(mission_id, response)

        assert result["claim_evidence_status"] == "traceable_review_required"
        assert result["research_review_status"] == "not_required"
        assert result["final_draft_review_status"] == "no_factual_assertions_review_required"
        assert manager.get(mission_id)["status"] == "completed"
    finally:
        store.close()


def test_manual_channel_handoff_validates_claims_against_pages_and_records_self_review(tmp_path):
    from vitrin_ai.research import PageEvidence, SearchResult

    store, manager, mission_id = make_mission(tmp_path)
    try:
        url = "https://example.com/annual-report"
        claim_text = "گزارش فروش در سال گذشته رشد ۱۲ درصدی را ثبت کرده است."
        quote = "گزارش فروش در سال گذشته رشد ۱۲ درصدی را ثبت کرده است."
        source = SearchResult(
            query="گزارش فروش",
            engine="duckduckgo",
            title="گزارش سالانه",
            url=url,
            snippet="سرنخ جست‌وجوی ثبت‌شده",
            collected_at="2026-12-06T04:00:00+00:00",
        )
        page = PageEvidence(
            query=source.query,
            engine=source.engine,
            title=source.title,
            url=url,
            visible_text="خلاصه صفحه. " + quote + " جزئیات تکمیلی.",
            collected_at=source.collected_at,
        )
        manager.save_research_sources(mission_id, [source])
        manager.save_research_pages(mission_id, [page])
        response = structured_post_response(
            source_urls=[url],
            claims=[{
                "claim": claim_text,
                "source_url": url,
                "evidence_quote": quote,
                "kind": "direct_observation",
            }],
            research_reviews=[{
                "claim_index": 1,
                "verdict": "supported",
                "reason": "ادعا با نقل‌قول صفحه ثبت‌شده سازگار است.",
            }],
            assertions=[{
                "assertion_index": 1,
                "assertion": claim_text,
                "claim_index": 1,
                "verdict": "supported",
                "reason": "عدد و بازه زمانی در شاهد صفحه آمده است.",
            }],
            draft_title="گزارش فروش سالانه",
            draft_body="گزارش فروش سالانه\n\n" + claim_text,
        )
        handoff = ChatGPTWebHandoff(store, tmp_path / "deliveries")
        handoff.prepare(mission_id)
        result = handoff.deliver(mission_id, response)

        assert result["claim_evidence_status"] == "traceable_review_required"
        assert result["research_review_status"] == "model_supported_review_required"
        assert result["final_draft_review_status"] == "draft_claims_supported_review_required"
        assert result["review_method"] == "same-model-self-review"
        assert manager.get(mission_id)["status"] == "completed"
    finally:
        store.close()


def test_manual_channel_handoff_blocks_unsupported_research_claim(tmp_path):
    from vitrin_ai.research import PageEvidence, SearchResult

    store, manager, mission_id = make_mission(tmp_path)
    try:
        url = "https://example.com/report"
        claim_text = "گزارش یک شاخص را ثبت کرده است."
        quote = "این گزارش شاخص نمونه را ثبت می‌کند."
        source = SearchResult(
            query="گزارش شاخص",
            engine="duckduckgo",
            title="گزارش",
            url=url,
            snippet="سرنخ ثبت‌شده",
            collected_at="2026-12-06T04:00:00+00:00",
        )
        page = PageEvidence(
            query=source.query,
            engine=source.engine,
            title=source.title,
            url=url,
            visible_text=quote,
            collected_at=source.collected_at,
        )
        manager.save_research_sources(mission_id, [source])
        manager.save_research_pages(mission_id, [page])
        response = structured_post_response(
            source_urls=[url],
            claims=[{
                "claim": claim_text,
                "source_url": url,
                "evidence_quote": quote,
                "kind": "direct_observation",
            }],
            research_reviews=[{
                "claim_index": 1,
                "verdict": "unsupported",
                "reason": "منبع برای این برداشت پشتیبانی کافی ندارد.",
            }],
            draft_title="گزارش شاخص",
            draft_body="گزارش شاخص\n\n" + claim_text,
        )
        handoff = ChatGPTWebHandoff(store, tmp_path / "deliveries")
        handoff.prepare(mission_id)
        with pytest.raises(ChatGPTWebHandoffError, match="خودبازبینی ادعاهای تحقیق"):
            handoff.deliver(mission_id, response)
        assert manager.get(mission_id)["status"] == "waiting_for_web_response"
    finally:
        store.close()



def test_manual_handoff_rejects_claims_from_pages_not_in_bounded_prompt_context(tmp_path):
    from vitrin_ai.research import PageEvidence, SearchResult

    store, manager, mission_id = make_mission(tmp_path)
    try:
        records = []
        for label, day in (("قدیمی", "01"), ("میانی", "02"), ("جدید", "03")):
            url = f"https://example.com/page-{day}"
            quote = f"متن دقیق صفحه {label} درباره یک شاخص"
            source = SearchResult(
                query="شاخص",
                engine="duckduckgo",
                title=f"سرنخ {label}",
                url=url,
                snippet=f"snippet {label}",
                collected_at=f"2026-12-{day}T04:00:00+00:00",
            )
            page = PageEvidence(
                query="شاخص",
                engine="duckduckgo",
                title=f"صفحه {label}",
                url=url,
                visible_text=quote,
                collected_at=source.collected_at,
            )
            records.append((source, page, quote))
        manager.save_research_sources(mission_id, [item[0] for item in records])
        manager.save_research_pages(mission_id, [item[1] for item in records])

        handoff = ChatGPTWebHandoff(store, tmp_path / "deliveries")
        prompt = handoff.prepare(mission_id)
        assert "متن دقیق صفحه قدیمی" not in prompt
        assert "متن دقیق صفحه میانی" in prompt
        assert "متن دقیق صفحه جدید" in prompt

        old_source, _old_page, old_quote = records[0]
        claim_text = "صفحه قدیمی یک شاخص را گزارش کرده است."
        response = structured_post_response(
            source_urls=[old_source.url],
            claims=[{
                "claim": claim_text,
                "source_url": old_source.url,
                "evidence_quote": old_quote,
                "kind": "direct_observation",
            }],
            research_reviews=[{
                "claim_index": 1,
                "verdict": "supported",
                "reason": "این متن در صفحه‌ای که مدل دیده ثبت شده است.",
            }],
            assertions=[{
                "assertion_index": 1,
                "assertion": claim_text,
                "claim_index": 1,
                "verdict": "supported",
                "reason": "شاهد ادعا در صفحه آمده است.",
            }],
            draft_title="گزارش شاخص",
            draft_body="گزارش شاخص\n\n" + claim_text,
        )
        with pytest.raises(ChatGPTWebHandoffError, match="دفتر شواهد"):
            handoff.deliver(mission_id, response)
        assert manager.get(mission_id)["status"] == "waiting_for_web_response"
    finally:
        store.close()



def test_manual_handoff_refuses_to_truncate_research_evidence_before_review(tmp_path):
    from vitrin_ai.research import SearchResult

    store, manager, mission_id = make_mission(tmp_path)
    try:
        sources = [
            SearchResult(
                query="موضوع",
                engine="duckduckgo",
                title=f"منبع {index}",
                url=f"https://example.com/source-{index}",
                snippet=(f"متن منبع {index} " * 500),
                collected_at=f"2026-12-06T04:0{index}:00+00:00",
            )
            for index in range(6)
        ]
        manager.save_research_sources(mission_id, sources)
        handoff = ChatGPTWebHandoff(store, tmp_path / "deliveries")
        with pytest.raises(ChatGPTWebHandoffError, match="سقف ۱۸٬۰۰۰ نویسه"):
            handoff.prepare(mission_id)
        assert manager.get(mission_id)["status"] == "waiting_for_executor"
    finally:
        store.close()
