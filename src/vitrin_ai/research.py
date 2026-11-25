"""Visible, public web-search collection through the owner's isolated Firefox profile.

Search snippets are candidate leads, not verified evidence. No HTTP scraping,
cookies, credentials, profile files, private messages, or attachments are read.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import re
import ipaddress
from typing import Any
from urllib.parse import quote_plus, urlparse


SEARCH_ENGINES = {"duckduckgo": "https://html.duckduckgo.com/html/?q="}
MAX_RESULTS_PER_QUERY = 8
MAX_QUERIES = 6
MAX_TITLE_CHARS = 300
MAX_SNIPPET_CHARS = 600
MAX_PAGE_CHARS = 2500
MAX_PAGES_PER_MISSION = 2
VISIBLE_PAGE_SCRIPT = r"""
return (() => {
  const body = document.body;
  const visibleText = body ? (body.innerText || body.textContent || '') : '';
  return { url: window.location.href, title: document.title || '', text: visibleText.slice(0, 12000) };
})();
"""
VISIBLE_RESULTS_SCRIPT = r"""
return (() => {
  const visible = el => {
    if (!el) return false;
    const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.display !== 'none' &&
      s.visibility !== 'hidden';
  };
  const roots = [...document.querySelectorAll('article[data-testid="result"], .result')];
  return roots.filter(visible).slice(0, 12).map(root => {
    const a = root.querySelector('a[data-testid="result-title-a"], a.result__a, h2 a');
    const snippet = root.querySelector('[data-result="snippet"], .result__snippet, [data-testid="result-snippet"]');
    return {
      title: a?.innerText?.trim() || '',
      url: a?.href || '',
      snippet: snippet?.innerText?.trim() || ''
    };
  });
})();
"""


class ResearchError(RuntimeError):
    """Safe failure for public research collection."""


@dataclass(frozen=True)
class SearchResult:
    query: str
    engine: str
    title: str
    url: str
    snippet: str
    collected_at: str
    evidence_level: str = "search_snippet_unverified"


@dataclass(frozen=True)
class PageEvidence:
    query: str
    engine: str
    title: str
    url: str
    visible_text: str
    collected_at: str
    evidence_level: str = "visible_page_capture_unverified"


def build_search_url(query: str, engine: str = "duckduckgo") -> str:
    query = " ".join(str(query).split())
    if not query or len(query) > 240:
        raise ResearchError("عبارت جست‌وجو خالی یا بیش از حد طولانی است.")
    base = SEARCH_ENGINES.get(engine)
    if not base:
        raise ResearchError("موتور جست‌وجوی مجاز شناخته نشد.")
    return base + quote_plus(query)


def _safe_public_url(raw: str) -> str | None:
    if not isinstance(raw, str) or len(raw) > 2048:
        return None
    try:
        parsed = urlparse(raw.strip())
        host = (parsed.hostname or "").lower().rstrip(".")
        if parsed.scheme != "https" or not host or parsed.username or parsed.password:
            return None
        if host in {"localhost", "127.0.0.1", "::1"} or host.endswith((".localhost", ".local")):
            return None
        try:
            address = ipaddress.ip_address(host)
            if not address.is_global:
                return None
        except ValueError:
            pass
        if not re.fullmatch(r"[a-z0-9.-]+", host) or "." not in host:
            return None
        if parsed.port not in (None, 443):
            return None
        if host == "html.duckduckgo.com" or host.endswith(".duckduckgo.com"):
            return None
        return parsed._replace(fragment="").geturl()
    except (ValueError, TypeError):
        return None


def parse_visible_results(payload: Any, query: str, *, engine: str = "duckduckgo",
                          limit: int = MAX_RESULTS_PER_QUERY,
                          collected_at: str | None = None) -> list[SearchResult]:
    if not isinstance(payload, list):
        raise ResearchError("ساختار نتایج قابل‌مشاهده معتبر نیست.")
    timestamp = collected_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    results: list[SearchResult] = []
    seen: set[str] = set()
    for item in payload:
        if not isinstance(item, dict):
            continue
        url = _safe_public_url(item.get("url", ""))
        title = " ".join(str(item.get("title", "")).split())[:MAX_TITLE_CHARS]
        snippet = " ".join(str(item.get("snippet", "")).split())[:MAX_SNIPPET_CHARS]
        if not url or not title or url in seen:
            continue
        seen.add(url)
        results.append(SearchResult(
            query=query, engine=engine, title=title, url=url, snippet=snippet,
            collected_at=timestamp,
        ))
        if len(results) >= max(1, min(int(limit), MAX_RESULTS_PER_QUERY)):
            break
    return results


def collect_visible_search_results(client, query: str, *, engine: str = "duckduckgo",
                                   limit: int = MAX_RESULTS_PER_QUERY) -> list[SearchResult]:
    """Navigate an allowlisted search UI and parse only its visible result DOM."""
    url = build_search_url(query, engine)
    try:
        client.navigate_public_research(url)
        payload = client.execute_script(VISIBLE_RESULTS_SCRIPT)
    except Exception as exc:
        raise ResearchError("مرورگر نتوانست نتایج عمومی جست‌وجو را بخواند؛ تحقیق متوقف شد.") from exc
    return parse_visible_results(payload, query, engine=engine, limit=limit)


def default_market_queries() -> list[str]:
    return [
        "نیاز کسب و کارهای کوچک ایران به اتوماسیون اداری و هوش مصنوعی",
        "مشکلات پاسخگویی مشتری و مدیریت سفارش کسب و کارهای کوچک ایران",
        "خدمات هوش مصنوعی و اتوماسیون برای کسب و کارهای ایرانی قیمت",
        "رقبای ایرانی خدمات چت بات و اتوماسیون کسب و کار",
        "تقاضای تولید محتوا و بازاریابی دیجیتال کسب و کارهای کوچک ایران",
        "تجربه کسب و کارهای ایرانی از ابزارهای هوش مصنوعی",
    ]


def build_channel_research_queries(
    profile: dict[str, str] | None, *, scope: str = "channel_content"
) -> list[str]:
    """Build bounded public-search queries from public-facing channel settings."""
    allowed_scopes = {"channel_management", "channel_content", "marketing", "market_research"}
    if scope not in allowed_scopes:
        raise ResearchError("حوزه تحقیق کانال معتبر نیست.")
    profile = profile if isinstance(profile, dict) else {}

    def clean(value: Any, limit: int = 140) -> str:
        if not isinstance(value, str):
            return ""
        return " ".join(value.split())[:limit].strip()

    channel_name = clean(profile.get("channel_name", ""), 100)
    audience = clean(profile.get("audience", ""), 120)
    raw_pillars = profile.get("content_pillars", "")\n    raw_pillars = raw_pillars[:1200] if isinstance(raw_pillars, str) else ""
    pillars = []
    for part in re.split(r"[\n,،;؛|•]+", raw_pillars):
        value = clean(part, 90)
        if value and value not in pillars:
            pillars.append(value)
    pillars = pillars[:3]

    queries: list[str] = []
    if audience:
        queries.append(f"مسائل و دغدغه‌های {audience} درباره موضوعات کانال‌های فارسی")
    if channel_name:
        queries.append(f"کانال‌های مشابه و رقبای محتوایی {channel_name} فارسی")
    selected_pillars = pillars[:1] if scope in {"marketing", "market_research"} else pillars[:2]
    for pillar in selected_pillars:
        queries.append(f"{pillar} روندهای جدید و موضوعات روز فارسی")
        if audience:
            queries.append(f"{pillar} پرسش‌های پرتکرار و نیازهای {audience}")
    if scope == "marketing":
        queries.extend([
            f"روش‌های رشد ارگانیک کانال فارسی درباره {' و '.join(pillars[:2]) or 'موضوعات تخصصی'}",
            f"فرمت‌های محتوایی مؤثر برای جذب {audience or 'مخاطب فارسی'}",
        ])
    elif scope == "market_research":
        queries.extend([
            f"رقبا و منابع معتبر درباره {' و '.join(pillars[:2]) or 'موضوع کانال'}",
            f"تغییرات و روند بازار محتوایی مرتبط با {audience or 'مخاطبان فارسی'}",
        ])
    else:
        queries.append(
            f"ایده‌های تازه و قابل‌استناد برای محتوای کانال فارسی درباره "
            f"{' و '.join(pillars[:2]) or 'موضوعات روز'}"
        )

    normalized = []
    seen = set()
    for query in queries:
        query = " ".join(query.split())[:240]
        if query and query not in seen:
            seen.add(query)
            normalized.append(query)
        if len(normalized) >= MAX_QUERIES:
            break
    if not normalized:
        normalized = [
            "موضوعات روز و پرسش‌های پرتکرار مخاطبان کانال‌های فارسی",
            "روندهای جدید تولید محتوای فارسی و نیازهای مخاطبان",
            "کانال‌های مشابه و منابع معتبر برای ایده‌پردازی محتوایی",
        ]
    return normalized[:MAX_QUERIES]


def collect_market_research(client, queries: list[str] | None = None) -> list[SearchResult]:
    """Collect bounded visible public snippets; fail closed if no query succeeds."""
    chosen = (queries or default_market_queries())[:MAX_QUERIES]
    all_results: list[SearchResult] = []
    seen: set[str] = set()
    for query in chosen:
        try:
            items = collect_visible_search_results(client, query, limit=1)
        except ResearchError:
            continue
        for item in items:
            if item.url not in seen:
                seen.add(item.url)
                all_results.append(item)
    if not all_results:
        raise ResearchError(
            "هیچ نتیجه عمومی قابل‌استفاده‌ای از Firefox دریافت نشد؛ "
            "S02 نباید ادعای تحقیق زنده یا یافته بازار ثبت کند."
        )
    return all_results


def parse_visible_page(payload: Any, source: SearchResult) -> PageEvidence:
    if not isinstance(payload, dict):
        raise ResearchError("ساختار متن قابل‌مشاهده صفحه معتبر نیست.")
    url = _safe_public_url(payload.get("url", ""))
    title = " ".join(str(payload.get("title", "")).split())[:MAX_TITLE_CHARS]
    visible_text = str(payload.get("text", ""))
    visible_text = "\n".join(" ".join(line.split()) for line in visible_text.splitlines())
    visible_text = "\n".join(line for line in visible_text.splitlines() if line)[:MAX_PAGE_CHARS]
    if not url or not title or len(visible_text) < 160:
        raise ResearchError("صفحه منبع، متن عمومی کافی و قابل‌مشاهده ارائه نکرد.")
    return PageEvidence(
        query=source.query, engine=source.engine, title=title, url=url,
        visible_text=visible_text,
        collected_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )


def collect_visible_page(client, source: SearchResult) -> PageEvidence:
    """Open one public search result and capture bounded rendered body text."""
    try:
        client.navigate_public_page(source.url)
        payload = client.execute_script(VISIBLE_PAGE_SCRIPT)
        return parse_visible_page(payload, source)
    except ResearchError:
        raise
    except Exception as exc:
        raise ResearchError("خواندن متن قابل‌مشاهده صفحه عمومی ناموفق بود.") from exc


def collect_market_pages(client, sources: list[SearchResult], *,
                         limit: int = MAX_PAGES_PER_MISSION) -> list[PageEvidence]:
    """Capture a small number of result pages; never treat them as independently verified."""
    pages: list[PageEvidence] = []
    seen: set[str] = set()
    for source in sources:
        if len(pages) >= max(1, min(int(limit), MAX_PAGES_PER_MISSION)):
            break
        if source.url in seen:
            continue
        seen.add(source.url)
        try:
            pages.append(collect_visible_page(client, source))
        except ResearchError:
            continue
    return pages


def serialize_results(results: list[SearchResult]) -> str:
    return json.dumps([asdict(item) for item in results], ensure_ascii=False, sort_keys=True)


def persist_research_results(missions, mission_id: str, sources: list[SearchResult],
                             pages: list[PageEvidence] | None = None) -> tuple[int, str]:
    """Persist the mission's exact research bundle without letting a UI callback crash."""
    try:
        count = missions.save_research_sources(mission_id, sources)
        missions.save_research_pages(mission_id, pages or [])
        return count, ""
    except Exception as exc:
        return 0, str(exc)
