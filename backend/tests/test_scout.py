import asyncio

import httpx
import pytest

from app.scout.ask import Asker, quote_is_real
from app.scout.collect import collect
from app.scout.explore import Explorer
from app.scout.fetch import Fetcher, page_links, read_html
from app.scout.rank import best_passages, keywords, split_passages, words
from app.scout.sources import Hit, wikipedia


@pytest.fixture
async def fetcher(proxy, pool):
    fetcher = Fetcher(proxy, pool, delay=0)
    yield fetcher
    await fetcher.close()


class Replies:
    """Gives prepared answers, by schema name."""

    def __init__(self, ready=True, **replies) -> None:
        self.ready, self.replies, self.prompts = ready, replies, []

    async def ask(self, system, user, schema, name):
        self.prompts.append(user)
        reply = self.replies[name]
        return reply.pop(0) if isinstance(reply, list) else reply


def hit(url, source="Test"):
    return Hit(url, "", "", source)


async def test_reads_a_page_and_obeys_robots(web, fetcher):
    page = await fetcher.open(f"{web}/article.html")
    assert page.status == "read" and "completed in 1591" in page.text and "Home About" not in page.text
    assert (await fetcher.open(f"{web}/private/index.html")).status == "robots"


async def test_a_page_that_never_answers_is_given_up(monkeypatch):
    class Stuck:
        async def open(self, url):
            await asyncio.sleep(60)

    monkeypatch.setattr("app.scout.ask.PAGE_SECONDS", 0.05)
    page = await Asker("solar pumps", None, None, Stuck(), {})._open(Hit("https://a.in", "Pumps", "Solar pumps cost less", "Test"))
    assert (page.status, page.text) == ("summary", "Solar pumps cost less")


def test_page_links_skips_menus_and_files():
    body = b"""<html><body><nav><a href="/menu">Main menu link</a></nav><p><a href="/next#top">Solar pump prices</a>
    <a href="/x.pdf">A long pdf label</a><a href="/s">Home</a><a href="javascript:x()">Run some script</a></p></body></html>"""
    assert page_links(read_html("https://a.in/b", body, "read")) == [("https://a.in/next", "Solar pump prices")]


async def test_uses_a_browser_when_a_page_needs_javascript(web, fetcher):
    page = await fetcher.open(f"{web}/app.html")
    assert page.status == "browser" and "completed in 1591" in page.text


async def test_dead_page_comes_from_the_archive(web, fetcher, monkeypatch):
    real_get = fetcher._get

    async def get(url):
        if url.startswith("https://web.archive.org/web/20200101id_/"):
            return 200, b"<html><body><article><p>" + b"Old words stay here. " * 30 + b"</p></article></body></html>", ""
        return await real_get(url)

    async def available(url, params):
        return httpx.Response(200, json={"archived_snapshots": {"closest": {"timestamp": "20200101"}}})

    monkeypatch.setattr(fetcher, "_get", get)
    monkeypatch.setattr(fetcher._http, "get", available)
    page = await fetcher.open(f"{web}/gone.html")
    assert page.status == "archived" and "Old words" in page.text


def test_explorer_prefers_what_good_pages_point_to():
    x = Explorer("solar pumps")
    assert x.next_searches(1) == [("solar pumps", 0)]
    x.add_results([("a", "Solar pumps for small farms"), ("b", "Pump sale discount offer"), ("c", "Cricket scores today")])
    assert x.next_pages(1)[0][0] == "a"
    x.add_page("a", "Solar pumps help farms with irrigation", [("d", "Irrigation cost report"), ("b", "Pump sale")], good=True)
    x.add_page("c", "Cricket", [], good=False)
    assert {url for url, _ in x.next_pages(5)} == {"b", "d"}  # opened pages never come back


def test_explorer_learns_new_search_words_and_goes_deeper():
    x = Explorer("solar pumps")
    x.next_searches(1)
    x.add_results([(str(i), f"Solar pumps note {i}") for i in range(8)])
    for i in range(3):
        x.add_page(str(i), "solar pumps also need drip irrigation", [], good=True)
    searches = x.next_searches(6)
    assert any({"solar", "pumps"} < set(s.split()) for s, _ in searches)  # the question plus a learned word
    assert not any("also" in s for s, _ in searches)
    assert ("solar pumps", 1) in searches  # the second result page
    assert len({(frozenset(s.split()), page) for s, page in searches}) == len(searches)


def test_words_keeps_telugu_whole():
    assert words("హైదరాబాద్ చార్మినార్, 1591") == ["హైదరాబాద్", "చార్మినార్", "1591"]


def test_keywords():
    assert keywords("When was the Charminar built, and who built it?") == "Charminar built built"
    assert keywords("who are you") == "who are you"


async def test_a_busy_source_is_asked_once_more(monkeypatch):
    replies = [httpx.Response(429, headers={"retry-after": "0"}),
               httpx.Response(200, json={"query": {"search": [{"title": "Laad Bazaar", "snippet": "a <b>market</b>"}]}})]
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: replies.pop(0))) as http:
        [found] = await wikipedia(http, "x")
    assert (found.url, found.snippet) == ("https://en.wikipedia.org/wiki/Laad_Bazaar", "a market")


def test_best_passages_finds_the_right_one():
    pieces = split_passages("u", "", "Cats sleep all day. " * 40 + "Charminar opened in 1591. " + "Dogs run in parks. " * 40)
    assert "1591" in best_passages(pieces, "when did Charminar open")[0].text


@pytest.mark.parametrize("quote,real", [
    ("completed in 1591 by Muhammad", True), ("Completed  in 1591 by “Muhammad", False),
    ("completed in 1592 by Muhammad", False), ("1591", False),
])
def test_quote_check(quote, real):
    assert quote_is_real(quote, "The tower was completed in 1591 by Muhammad Quli.") is real


async def run_asker(web, fetcher, llm):
    events = []

    async def good(http, query, page):
        return [] if page else [hit(f"{web}/article.html"), hit(f"{web}/private/index.html")]

    async def broken(http, query, page):
        raise httpx.ConnectError("down")

    await Asker("When was the Charminar completed?", lambda t, d: events.append((t, d)), llm, fetcher,
                {"Good": good, "Broken": broken}).run()
    return events


async def test_answer_keeps_only_claims_with_a_real_quote(web, fetcher):
    claims = [
        {"text": "It was completed in 1591.", "passage": 1, "quote": "was completed in 1591 by Muhammad Quli Qutb Shah"},
        {"text": "It is 80 metres tall.", "passage": 1, "quote": "the tower is eighty metres tall"},
        {"text": "Wrong number.", "passage": 99, "quote": "was completed in 1591 by Muhammad Quli Qutb Shah"},
    ]
    llm = Replies(judge={"helpful": [1]}, search_plan={"searches": ["charminar year"]}, answer=[
        {"claims": claims, "missing": ["charminar height"]}, {"claims": claims, "missing": ["again"]}])
    events = await run_asker(web, fetcher, llm)
    kind, answer = events[-1]
    assert kind == "answer" and answer["dropped"] == 2
    assert [c["text"] for c in answer["claims"]] == ["It was completed in 1591."]
    assert answer["claims"][0]["url"].endswith("/article.html")
    assert sum(t == "search" and d["failed"] for t, d in events) <= 2  # a broken source is soon left alone
    assert sum(t == "plan" for t, _ in events) == 2  # exactly one follow-up round
    assert sum(t == "page" for t, _ in events) == 2  # and no page is opened twice


async def test_works_without_an_ai_key(web, fetcher):
    events = await run_asker(web, fetcher, Replies(ready=False))
    assert events[-1][0] == "quotes" and "1591" in events[-1][1]["quotes"][0]["quote"]


async def test_collects_a_table_from_three_kinds_of_page(web, fetcher):
    llm = Replies(rows={"rows": [{"values": ["Honey", "300"]}, {"values": ["Jaggery", "999"]}, {"values": ["Ghost", None]}]})
    events = []
    given = {"url": f"{web}/shop/index.html", "fields": ["name", "price"], "max_pages": 5}
    await collect(given, lambda t, d: events.append((t, d)), llm, fetcher)
    rows = [r for t, d in events if t == "rows" for r in d["rows"]]
    # JSON-LD, then the "next page" table without the repeated Tea, then the AI model with invented values removed.
    assert rows == [["Tea", "120"], ["Coffee", "250"], ["Sugar", "45"], ["Honey", "300"], ["Jaggery", None]]
    assert events[-1] == ("collected", {"rows": 5, "pages": 3, "removed": 2, "more": False})
