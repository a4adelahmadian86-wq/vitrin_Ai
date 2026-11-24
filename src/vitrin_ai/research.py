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
MAX_SNIPPET_CHARS = 1200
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


def collect_market_research(client, queries: list[str] | None = None) -> list[SearchResult]:
    """Collect bounded visible public snippets; fail closed if no query succeeds."""
    chosen = (queries or default_market_queries())[:MAX_QUERIES]
    all_results: list[SearchResult] = []
    seen: set[str] = set()
    for query in chosen:
        try:
            items = collect_visible_search_results(client, query)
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


def serialize_results(results: list[SearchResult]) -> str:
    return json.dumps([asdict(item) for item in results], ensure_ascii=False, sort_keys=True)


def persist_research_results(missions, mission_id: str, sources: list[SearchResult]) -> tuple[int, str]:
    """Persist collection results without allowing a UI callback exception to escape."""
    try:
        return missions.save_research_sources(mission_id, sources), ""
    except Exception as exc:
        return 0, str(exc)
