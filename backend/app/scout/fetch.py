"""Opens a live web page and gets the readable text out of it.

Order: ask robots.txt, fetch directly, use a real browser if the page is built
by JavaScript, and look in the Wayback Machine if the page is gone.
"""

import asyncio
import re
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx
import lxml.etree
import lxml.html
import trafilatura
from playwright.async_api import Error as BrowserError

from app.scout.sources import USER_AGENT
from app.web.browser import BrowserPool
from app.web.egress import EgressProxy

MAX_BYTES = 3_000_000
THIN = 250  # characters; less than this usually means the page needs JavaScript

NOT_A_PAGE = re.compile(r"\.(jpg|jpeg|png|gif|webp|svg|pdf|zip|css|js|mp4)([?#]|$)", re.IGNORECASE)


@dataclass
class Page:
    url: str
    status: str  # read, browser, archived, robots, failed
    title: str = ""
    text: str = ""
    date: str = ""
    html: bytes = field(default=b"", repr=False)

    @property
    def ok(self) -> bool:
        return self.status in ("read", "browser", "archived") and bool(self.text)


class Fetcher:
    def __init__(self, proxy: EgressProxy, pool: BrowserPool, delay: float = 1.0) -> None:
        self._http = httpx.AsyncClient(
            proxy=proxy.url, timeout=15, headers={"User-Agent": USER_AGENT}
        )
        self._pool = pool
        self._delay = delay
        self._robots: dict[str, RobotFileParser] = {}
        self._turns: dict[str, asyncio.Lock] = {}

    async def open(self, url: str) -> Page:
        link = url
        for _ in range(6):  # follow redirects by hand, so every new site is asked for its rules too
            site = "{0.scheme}://{0.netloc}".format(urlsplit(link))
            # One request at a time per site, with a pause, so we never flood anyone.
            async with self._turns.setdefault(site, asyncio.Lock()):
                if not await self._allowed(site, link):
                    return Page(url, "robots")
                code, body, next_link = await self._get(link)
                await asyncio.sleep(self._delay)
            if not next_link:
                break
            link = next_link
        if code in (0, 404, 410):
            return await self._from_archive(url)
        if code != 200 or not body:
            return Page(url, "failed")
        page = await asyncio.to_thread(read_html, link, body, "read")
        if len(page.text) < THIN and b"<script" in body:
            return await self._with_browser(link) or page
        return page

    async def _allowed(self, site: str, url: str) -> bool:
        if site not in self._robots:
            if len(self._robots) > 1000:  # forget old answers, so memory stays small and rules stay fresh
                self._robots.clear()
            rules = RobotFileParser()
            code, body, moved = await self._get(f"{site}/robots.txt")
            if moved:
                code, body, _ = await self._get(moved)
            if code == 200:
                rules.parse(body.decode("utf-8", "replace").splitlines())
            elif code >= 500:  # the standard (RFC 9309) says to stay out when the server is failing
                rules.disallow_all = True
            else:
                rules.allow_all = True
            self._robots[site] = rules
        return self._robots[site].can_fetch("AxonBot", url)

    async def _get(self, url: str) -> tuple[int, bytes, str]:
        """Return (status, body, redirect link if any). Status 0 means there was no answer."""
        try:
            async with self._http.stream("GET", url) as reply:
                if reply.next_request:
                    return reply.status_code, b"", str(reply.next_request.url)
                kind = reply.headers.get("content-type", "text/html")
                if not kind.startswith(("text/", "application/xhtml", "application/xml")):
                    return 415, b"", ""
                body = b""
                async for chunk in reply.aiter_bytes():
                    body += chunk
                    if len(body) > MAX_BYTES:
                        break
                return reply.status_code, body, ""
        except (httpx.HTTPError, httpx.InvalidURL):
            return 0, b"", ""

    async def _with_browser(self, url: str) -> Page | None:
        try:
            async with self._pool.window(user_agent=USER_AGENT) as (_, page):
                await page.goto(url, wait_until="domcontentloaded", timeout=20_000)
                await page.wait_for_timeout(1500)
                body = (await page.content()).encode()
                result = await asyncio.to_thread(read_html, page.url, body, "browser")
                if len(result.text) < THIN:  # small pages: take the visible words as they are
                    result.text = await page.evaluate("document.body?.innerText || ''")
                return result
        except BrowserError:
            return None

    async def _from_archive(self, url: str) -> Page:
        try:
            reply = await self._http.get("https://archive.org/wayback/available", params={"url": url})
            copy = reply.json()["archived_snapshots"]["closest"]
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return Page(url, "failed")
        # "id_" asks for the original page without the Wayback toolbar.
        link = f"https://web.archive.org/web/{copy['timestamp']}id_/{url}"
        code, body, moved = await self._get(link)
        if moved.startswith("https://web.archive.org/"):
            code, body, _ = await self._get(moved)
        if code != 200:
            return Page(url, "failed")
        return await asyncio.to_thread(read_html, url, body, "archived")

    async def close(self) -> None:
        await self._http.aclose()


def read_html(url: str, body: bytes, status: str) -> Page:
    found = trafilatura.bare_extraction(body, url=url, include_comments=False, with_metadata=True)
    if not found:
        return Page(url, status, html=body)
    return Page(url, status, title=found.title or "", text=found.text or "", date=found.date or "", html=body)


def parse(body: bytes) -> lxml.html.HtmlElement | None:
    try:
        tree = lxml.html.document_fromstring(body, parser=lxml.html.HTMLParser(encoding="utf-8"))
    except (lxml.etree.ParserError, ValueError):
        return None
    return tree


def page_links(page: Page, most: int = 80) -> list[tuple[str, str]]:
    """Links to other pages, with their text. Short labels such as "Home" say nothing, so they are left out."""
    tree = parse(page.html) if page.html else None
    if tree is None:
        return []
    links = {}
    for a in tree.xpath("//a[@href][not(ancestor::nav or ancestor::footer or ancestor::header)]"):
        label = " ".join(a.text_content().split())
        try:
            link = urljoin(page.url, a.get("href")).split("#")[0]
        except ValueError:
            continue
        if link.startswith("http") and len(label) >= 8 and link != page.url and not NOT_A_PAGE.search(link):
            links.setdefault(link, label[:200])
    return list(links.items())[:most]
