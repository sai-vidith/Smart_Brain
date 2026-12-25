"""Places Scout can search. All but the last two are open and need no paid key.

Each source is one small function: a query goes in, a list of hits comes out.
"""

import asyncio
import html
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from urllib.parse import quote

import httpx

from app.config import settings

USER_AGENT = f"AxonBot/1.0 ({settings.bot_contact or 'open-source research tool'})"


@dataclass
class Hit:
    url: str
    title: str
    snippet: str
    source: str


def plain(text: str | None) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text or "")).split())


async def _json(http: httpx.AsyncClient, url: str, params: dict, headers: dict | None = None) -> dict:
    reply = await http.get(url, params=params, headers=headers)
    if reply.status_code in (429, 503):  # busy: wait a moment and ask once more
        wait = reply.headers.get("retry-after", "")
        await asyncio.sleep(min(int(wait), 5) if wait.isdigit() else 2)
        reply = await http.get(url, params=params, headers=headers)
    reply.raise_for_status()
    return reply.json()


async def marginalia(http: httpx.AsyncClient, query: str, page: int = 0) -> list[Hit]:
    """An independent index of small and text-heavy sites."""
    data = await _json(http, "https://api2.marginalia-search.com/search", {"query": query, "count": 10, "page": page + 1},
                       {"API-Key": settings.marginalia_api_key})
    return [Hit(r["url"], plain(r.get("title")), plain(r.get("description")), "Marginalia") for r in data["results"]]


async def wikipedia(http: httpx.AsyncClient, query: str, page: int = 0) -> list[Hit]:
    data = await _json(http, "https://en.wikipedia.org/w/api.php",
                       {"action": "query", "list": "search", "srsearch": query, "srlimit": 5, "sroffset": page * 5, "format": "json"})
    return [
        Hit(f"https://en.wikipedia.org/wiki/{quote(r['title'].replace(' ', '_'))}", r["title"], plain(r.get("snippet")), "Wikipedia")
        for r in data["query"]["search"]
    ]


async def hacker_news(http: httpx.AsyncClient, query: str, page: int = 0) -> list[Hit]:
    """Links that programmers shared."""
    # Without optionalWords, one unusual word is enough to find nothing.
    data = await _json(http, "https://hn.algolia.com/api/v1/search",
                       {"query": query, "optionalWords": query, "tags": "story", "hitsPerPage": 8, "page": page})
    return [Hit(r["url"], plain(r.get("title")), "", "Hacker News") for r in data["hits"] if r.get("url")]


async def crossref(http: httpx.AsyncClient, query: str, page: int = 0) -> list[Hit]:
    """Research papers."""
    data = await _json(http, "https://api.crossref.org/works",
                       {"query": query, "rows": 5, "offset": page * 5, "select": "URL,title,abstract"})
    return [
        Hit(r["URL"], plain(r["title"][0]), plain(r.get("abstract"))[:500], "Crossref")
        for r in data["message"]["items"] if r.get("title")
    ]


async def gdelt(http: httpx.AsyncClient, query: str, page: int = 0) -> list[Hit]:
    """News from around the world, in many languages. It has one result page, and allows one request every 5 seconds."""
    if page:
        return []
    data = await _json(http, "https://api.gdeltproject.org/api/v2/doc/doc",
                       {"query": query, "mode": "artlist", "format": "json", "maxrecords": 10, "sort": "hybridrel"})
    return [Hit(r["url"], plain(r.get("title")), "", "GDELT news") for r in data.get("articles", [])]


async def brave(http: httpx.AsyncClient, query: str, page: int = 0) -> list[Hit]:
    """A full web index. Needs BRAVE_API_KEY."""
    data = await _json(http, "https://api.search.brave.com/res/v1/web/search", {"q": query, "count": 10, "offset": min(page, 9)},
                       {"X-Subscription-Token": settings.brave_api_key})
    results = data.get("web", {}).get("results", [])
    return [Hit(r["url"], plain(r.get("title")), plain(r.get("description")), "Brave") for r in results]


async def searxng(http: httpx.AsyncClient, query: str, page: int = 0) -> list[Hit]:
    """Your own SearXNG server, which asks many search engines at once. Needs SEARXNG_URL."""
    data = await _json(http, f"{settings.searxng_url.rstrip('/')}/search", {"q": query, "format": "json", "pageno": page + 1})
    return [Hit(r["url"], plain(r.get("title")), plain(r.get("content")), "SearXNG") for r in data["results"][:10]]


Source = Callable[[httpx.AsyncClient, str, int], Awaitable[list[Hit]]]


def active_sources() -> dict[str, Source]:
    sources: dict[str, Source] = {
        "Marginalia": marginalia, "Wikipedia": wikipedia, "Hacker News": hacker_news,
        "Crossref": crossref, "GDELT news": gdelt,
    }
    if settings.brave_api_key:
        sources["Brave"] = brave
    if settings.searxng_url:
        sources["SearXNG"] = searxng
    return sources
