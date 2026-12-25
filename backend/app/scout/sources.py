"""Places Scout can search. All but the last two are open and need no paid key.

Each source is one small function: a query goes in, a list of hits comes out.
"""

import html
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import httpx

from app.config import settings

USER_AGENT = "AxonBot/1.0 (open-source research tool)"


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
    reply.raise_for_status()
    return reply.json()


async def marginalia(http: httpx.AsyncClient, query: str) -> list[Hit]:
    """An independent index of small and text-heavy sites."""
    data = await _json(http, "https://api2.marginalia-search.com/search", {"query": query, "count": 10},
                       {"API-Key": settings.marginalia_api_key})
    return [Hit(r["url"], plain(r.get("title")), plain(r.get("description")), "Marginalia") for r in data["results"]]


async def wikipedia(http: httpx.AsyncClient, query: str) -> list[Hit]:
    data = await _json(http, "https://en.wikipedia.org/w/api.php",
                       {"action": "query", "list": "search", "srsearch": query, "srlimit": 5, "format": "json"})
    return [
        Hit(f"https://en.wikipedia.org/?curid={r['pageid']}", r["title"], plain(r.get("snippet")), "Wikipedia")
        for r in data["query"]["search"]
    ]


async def hacker_news(http: httpx.AsyncClient, query: str) -> list[Hit]:
    """Links that programmers shared."""
    data = await _json(http, "https://hn.algolia.com/api/v1/search", {"query": query, "tags": "story", "hitsPerPage": 8})
    return [Hit(r["url"], plain(r.get("title")), "", "Hacker News") for r in data["hits"] if r.get("url")]


async def crossref(http: httpx.AsyncClient, query: str) -> list[Hit]:
    """Research papers."""
    data = await _json(http, "https://api.crossref.org/works",
                       {"query": query, "rows": 5, "select": "URL,title,abstract"})
    return [
        Hit(r["URL"], plain(r["title"][0]), plain(r.get("abstract"))[:500], "Crossref")
        for r in data["message"]["items"] if r.get("title")
    ]


async def gdelt(http: httpx.AsyncClient, query: str) -> list[Hit]:
    """News from around the world, in many languages."""
    data = await _json(http, "https://api.gdeltproject.org/api/v2/doc/doc",
                       {"query": query, "mode": "artlist", "format": "json", "maxrecords": 10, "sort": "hybridrel"})
    return [Hit(r["url"], plain(r.get("title")), "", "GDELT news") for r in data.get("articles", [])]


async def brave(http: httpx.AsyncClient, query: str) -> list[Hit]:
    """A full web index. Needs BRAVE_API_KEY."""
    data = await _json(http, "https://api.search.brave.com/res/v1/web/search", {"q": query, "count": 10},
                       {"X-Subscription-Token": settings.brave_api_key})
    results = data.get("web", {}).get("results", [])
    return [Hit(r["url"], plain(r.get("title")), plain(r.get("description")), "Brave") for r in results]


async def searxng(http: httpx.AsyncClient, query: str) -> list[Hit]:
    """Your own SearXNG server, which asks many search engines at once. Needs SEARXNG_URL."""
    data = await _json(http, f"{settings.searxng_url.rstrip('/')}/search", {"q": query, "format": "json"})
    return [Hit(r["url"], plain(r.get("title")), plain(r.get("content")), "SearXNG") for r in data["results"][:10]]


Source = Callable[[httpx.AsyncClient, str], Awaitable[list[Hit]]]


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
