from pathlib import Path

import pytest

from vitrin_ai.research import (
    ResearchError,
    SearchResult,
    PageEvidence,
    build_channel_research_queries,
    build_search_url,
    collect_market_research,
    parse_visible_results,
    parse_visible_page,
    collect_market_pages,
    persist_research_results,
)
from vitrin_ai.missions import MissionManager
from vitrin_ai.mission_executor import GroqMissionExecutor
from vitrin_ai.store import Store
from vitrin_ai.workflow import STAGES


def test_build_search_url_encodes_query_and_rejects_unknown_engine():
    url = build_search_url("بازار هوش مصنوعی ایران")
    assert url.startswith("https://html.duckduckgo.com/html/?q=")
    assert "%20" in url or "+" in url
    with pytest.raises(ResearchError):
        build_search_url("test", "unknown")


def test_parse_visible_results_filters_unsafe_urls_and_deduplicates():
    payload = [
        {"title": "منبع اول", "url": "https://example.com/a#fragment", "snippet": " متن اول "},
        {"title": "تکراری", "url": "https://example.com/a", "snippet": "تکرار"},
        {"title": "HTTP", "url": "http://example.org", "snippet": "رد شود"},
        {"title": "لوکال", "url": "https://127.0.0.1/private", "snippet": "رد شود"},
        {"title": "آی‌پی خصوصی", "url": "https://192.168.1.2/x", "snippet": "رد شود"},
        {"title": "", "url": "https://example.net", "snippet": "رد شود"},
    ]
    result = parse_visible_results(payload, "آزمون", collected_at="2026-11-24T10:00:00+00:00")
    assert len(result) == 1
    assert result[0].url == "https://example.com/a"
    assert result[0].evidence_level == "search_snippet_unverified"
    assert result[0].collected_at == "2026-11-24T10:00:00+00:00"


def test_parse_visible_results_enforces_limit_and_snippet_bound():
    payload = [
        {"title": f"منبع {i}", "url": f"https://example{i}.com", "snippet": "x" * 2000}
        for i in range(12)
    ]
    results = parse_visible_results(payload, "query", limit=100)
    assert len(results) == 8
    assert len(results[0].snippet) == 600


def test_pinned_search_uses_public_ip_and_parses_static_result_html(monkeypatch):
    from vitrin_ai import research

    html = (
        '<div class="result results_links">'
        '<a class="result__a" href="https://example.com/report">گزارش بازار</a>'
        '<a class="result__snippet">نشانه عمومی تأییدنشده</a>'
        '</div>'
    ).encode()

    class Response:
        status = 200

        def getheader(self, name, default=""):
            return "text/html; charset=UTF-8" if name == "Content-Type" else default

        def read(self, limit):
            return html

    calls = []

    class Connection:
        def __init__(self, host, address, *, timeout):
            calls.append(("connect", host, address, timeout))

        def request(self, method, target, headers):
            calls.append(("request", method, target, headers.get("Host")))

        def getresponse(self):
            return Response()

        def close(self):
            pass

    monkeypatch.setattr(
        research.socket, "getaddrinfo",
        lambda host, port, type: [(research.socket.AF_INET, research.socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))],
    )
    monkeypatch.setattr(research, "_PinnedHTTPSConnection", Connection)

    results = research.collect_pinned_search_results("موضوع بازار")

    assert len(results) == 1
    assert results[0].title == "گزارش بازار"
    assert results[0].url == "https://example.com/report"
    assert "تأییدنشده" in results[0].snippet
    assert calls[0][1:3] == ("html.duckduckgo.com", "93.184.216.34")
    assert calls[1][1:4] == ("GET", "/html/?q=%D9%85%D9%88%D8%B6%D9%88%D8%B9+%D8%A8%D8%A7%D8%B2%D8%A7%D8%B1", "html.duckduckgo.com")


def test_pinned_search_rejects_private_dns_and_never_opens_connection(monkeypatch):
    from vitrin_ai import research

    monkeypatch.setattr(
        research.socket, "getaddrinfo",
        lambda host, port, type: [(research.socket.AF_INET, research.socket.SOCK_STREAM, 6, "", ("192.168.1.10", 443))],
    )
    monkeypatch.setattr(
        research, "_PinnedHTTPSConnection",
        lambda *args, **kwargs: pytest.fail("private DNS must be rejected before connect"),
    )
    with pytest.raises(ResearchError, match="IP خصوصی"):
        research._fetch_allowlisted_search_html(research.build_search_url("test"))


def test_pinned_search_rejects_redirect_without_following_it(monkeypatch):
    from vitrin_ai import research

    class Response:
        status = 302

        def getheader(self, name, default=""):
            return "https://127.0.0.1/admin" if name == "Location" else default

    class Connection:
        def __init__(self, *args, **kwargs):
            pass

        def request(self, *args, **kwargs):
            pass

        def getresponse(self):
            return Response()

        def close(self):
            pass

    monkeypatch.setattr(
        research.socket, "getaddrinfo",
        lambda host, port, type: [(research.socket.AF_INET, research.socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))],
    )
    monkeypatch.setattr(research, "_PinnedHTTPSConnection", Connection)
    with pytest.raises(ResearchError, match="تغییرمسیر"):
        research._fetch_allowlisted_search_html(research.build_search_url("test"))


def test_collector_fails_closed_when_no_visible_search_results():
    class BrokenClient:
        def navigate_public_research(self, url):
            raise OSError("offline")

        def execute_script(self, script):
            return []

    with pytest.raises(ResearchError, match="هیچ نتیجه"):
        collect_market_research(BrokenClient(), ["یک جست‌وجو"])


def test_mission_sources_are_isolated_and_bound_into_approval_and_s02(tmp_path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    missions = MissionManager(store)
    mission_id = missions.create(scope="market_research", title="مدیریت کسب‌وکار")
    other_id = missions.create(scope="market_research", title="مأموریت دیگر")
    source = SearchResult(
        query="تقاضای اتوماسیون کسب‌وکار ایران",
        engine="duckduckgo",
        title="نمونه منبع بازار",
        url="https://example.com/market",
        snippet="نشانه‌ای از نیاز احتمالی؛ تأییدنشده",
        collected_at="2026-11-24T10:00:00+00:00",
    )
    assert missions.save_research_sources(mission_id, [source]) == 1
    assert missions.list_research_sources(other_id) == []

    executor = GroqMissionExecutor(missions, object(), tmp_path / "deliveries")
    manifest = executor.build_approval_manifest(mission_id)
    assert "https://example.com/market" in manifest
    assert "سرنخ جست‌وجو؛ تأییدنشده" in manifest

    mission = missions.get(mission_id)
    prompt = executor._stage_prompt(mission, 2, mission["plan"][2], [])
    assert "نمونه منبع بازار" in prompt
    assert "https://example.com/market" in prompt
    assert "تأییدنشده" in prompt

    # Changing the stored snippet changes the exact payload that requires consent.
    old_manifest = manifest
    changed = SearchResult(
        query=source.query, engine=source.engine, title=source.title, url=source.url,
        snippet="متن تغییر یافته", collected_at=source.collected_at,
    )
    missions.save_research_sources(mission_id, [changed])
    assert executor.build_approval_manifest(mission_id) != old_manifest
    store.close()


def test_s02_explicitly_reports_absent_live_sources(tmp_path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    missions = MissionManager(store)
    mission_id = missions.create(scope="market_research", title="مدیریت کسب‌وکار")
    executor = GroqMissionExecutor(missions, object(), tmp_path / "deliveries")
    text = executor._research_context(mission_id, "S02")
    assert "هیچ نتیجه عمومی قابل‌مشاهده‌ای" in text
    assert "ادعا نکن" in text
    store.close()



def test_persist_research_results_returns_success_without_callback_error():
    class Missions:
        def save_research_sources(self, mission_id, sources):
            assert mission_id == "mission-1"
            return len(sources)

        def save_research_pages(self, mission_id, pages):
            assert mission_id == "mission-1"
            return len(pages)

    count, error = persist_research_results(Missions(), "mission-1", [])
    assert count == 0
    assert error == ""


def test_persist_research_results_converts_storage_failure_to_visible_error():
    class Missions:
        def save_research_sources(self, mission_id, sources):
            raise RuntimeError("storage unavailable")

    count, error = persist_research_results(Missions(), "mission-1", [])
    assert count == 0
    assert error == "storage unavailable"


def test_parse_visible_page_requires_public_https_and_enough_visible_text():
    source = SearchResult(
        query="بازار", engine="duckduckgo", title="نتیجه",
        url="https://example.com/search", snippet="سرنخ",
        collected_at="2026-11-24T10:00:00+00:00",
    )
    payload = {
        "url": "https://example.com/article#top",
        "title": "  گزارش   بازار ",
        "text": "عنوان\n" + ("متن عمومی قابل‌مشاهده " * 30),
    }
    page = parse_visible_page(payload, source)
    assert page.url == "https://example.com/article"
    assert page.title == "گزارش بازار"
    assert page.evidence_level == "visible_page_capture_unverified"
    assert len(page.visible_text) <= 6000

    with pytest.raises(ResearchError):
        parse_visible_page({**payload, "url": "http://example.com/article"}, source)
    with pytest.raises(ResearchError):
        parse_visible_page({**payload, "text": "کوتاه"}, source)


def test_collect_market_pages_is_bounded_and_skips_unavailable_pages():
    sources = [
        SearchResult("q", "duckduckgo", f"عنوان {i}", f"https://example{i}.com",
                     "snippet", "2026-11-24T10:00:00+00:00")
        for i in range(5)
    ]

    class Client:
        def __init__(self):
            self.opened = []

        def navigate_public_page(self, url):
            self.opened.append(url)
            if url.endswith("example0.com"):
                raise OSError("blocked")

        def execute_script(self, script):
            return {
                "url": self.opened[-1],
                "title": "صفحه عمومی",
                "text": "متن قابل‌مشاهده " * 25,
            }

    client = Client()
    pages = collect_market_pages(client, sources, limit=2)
    assert len(pages) == 2
    assert len(client.opened) == 3
    assert all(page.evidence_level == "visible_page_capture_unverified" for page in pages)


def test_visible_pages_are_mission_scoped_and_bound_to_approval_and_s02(tmp_path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    missions = MissionManager(store)
    mission_id = missions.create(scope="market_research", title="مدیریت کسب‌وکار")
    other_id = missions.create(scope="market_research", title="مأموریت دیگر")
    page = {
        "query": "بازار ایران", "engine": "duckduckgo", "title": "گزارش عمومی",
        "url": "https://example.com/report", "visible_text": "متن قابل‌مشاهده عمومی",
        "collected_at": "2026-11-24T10:00:00+00:00",
        "evidence_level": "visible_page_capture_unverified",
    }
    assert missions.save_research_pages(mission_id, [page]) == 1
    assert missions.list_research_pages(other_id) == []
    executor = GroqMissionExecutor(missions, object(), tmp_path / "deliveries")
    manifest = executor.build_approval_manifest(mission_id)
    assert "متن قابل‌مشاهده عمومی" in manifest
    assert "متن قابل‌مشاهده؛ تأییدنشده" in manifest
    prompt = executor._research_context(mission_id, "S02")
    assert "https://example.com/report" in prompt
    assert "متن قابل‌مشاهده عمومی" in prompt
    changed = {**page, "visible_text": "متن تغییر یافته"}
    missions.save_research_pages(mission_id, [changed])
    assert executor.build_approval_manifest(mission_id) != manifest
    store.close()


def test_persist_research_results_saves_empty_page_set_to_clear_stale_pages():
    class Missions:
        def __init__(self):
            self.saved = None

        def save_research_sources(self, mission_id, sources):
            return len(sources)

        def save_research_pages(self, mission_id, pages):
            self.saved = pages
            return len(pages)

    missions = Missions()
    assert persist_research_results(missions, "mission-1", [], []) == (0, "")
    assert missions.saved == []



def test_channel_research_queries_follow_saved_audience_and_content_pillars():
    queries = build_channel_research_queries({
        "channel_name": "آموزش هوش مصنوعی",
        "audience": "مدیران فروشگاه‌های آنلاین",
        "content_pillars": "هوش مصنوعی\\nبازاریابی دیجیتال، اتوماسیون فروش",
        "forbidden_topics": "اطلاعات محرمانه نباید وارد جست‌وجو شود",
    }, scope="channel_content")
    joined = " | ".join(queries)
    assert 1 <= len(queries) <= 6
    assert "هوش مصنوعی" in joined
    assert "مدیران فروشگاه‌های آنلاین" in joined
    assert "آموزش هوش مصنوعی" in joined
    assert "اطلاعات محرمانه" not in joined
    assert all(len(query) <= 240 for query in queries)


def test_channel_research_query_builder_rejects_non_channel_scope():
    with pytest.raises(ResearchError):
        build_channel_research_queries({}, scope="private_messages")


def test_channel_content_research_is_bound_to_approval_and_topic_stage(tmp_path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    missions = MissionManager(store)
    mission_id = missions.create(
        scope="channel_content", title="انتخاب موضوع", brief="محتوای عمومی کانال"
    )
    source = SearchResult(
        query="آموزش هوش مصنوعی روندهای جدید",
        engine="duckduckgo",
        title="گزارش روندهای هوش مصنوعی",
        url="https://example.com/trends",
        snippet="نشانه اولیه از علاقه مخاطبان؛ تأییدنشده",
        collected_at="2026-11-25T06:00:00+00:00",
    )
    page = PageEvidence(
        query=source.query, engine=source.engine, title="صفحه کامل روندها",
        url="https://example.com/trends",
        visible_text="متن صفحه عمومی برای تحلیل موضوع " * 20,
        collected_at=source.collected_at,
    )
    missions.save_research_sources(mission_id, [source])
    missions.save_research_pages(mission_id, [page])
    executor = GroqMissionExecutor(missions, object(), tmp_path / "deliveries")
    manifest = executor.build_approval_manifest(mission_id)
    prompt = executor._stage_prompt(
        missions.get(mission_id), 1, missions.get(mission_id)["plan"][1], []
    )
    assert "https://example.com/trends" in manifest
    assert "گزارش روندهای هوش مصنوعی" in prompt
    assert "متن صفحه عمومی برای تحلیل موضوع" in prompt
    assert "تأییدنشده" in prompt
    store.close()
