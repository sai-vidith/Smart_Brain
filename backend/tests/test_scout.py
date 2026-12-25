import httpx
import pytest

from app.scout.ask import Asker, quote_is_real
from app.scout.collect import collect
from app.scout.fetch import Fetcher
from app.scout.rank import best_passages, keywords, merge, split_passages, words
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


def test_merge_prefers_pages_that_several_sources_found():
    merged = merge([[hit("https://a.com/1"), hit("https://b.com/")], [hit("https://www.b.com"), hit("https://c.com/")]])
    assert merged[0].url == "https://b.com/" and len(merged) == 3


def test_merge_limits_pages_from_one_site():
    assert len(merge([[hit(f"https://a.com/{i}") for i in range(9)]])) == 2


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

    async def good(http, query):
        return [hit(f"{web}/article.html"), hit(f"{web}/private/index.html")]

    async def broken(http, query):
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
    llm = Replies(search_plan={"searches": ["charminar year"]}, answer=[
        {"claims": claims, "missing": ["charminar height"]}, {"claims": claims, "missing": ["again"]}])
    events = await run_asker(web, fetcher, llm)
    kind, answer = events[-1]
    assert kind == "answer" and answer["dropped"] == 2
    assert [c["text"] for c in answer["claims"]] == ["It was completed in 1591."]
    assert answer["claims"][0]["url"].endswith("/article.html")
    assert any(t == "search" and d["failed"] for t, d in events)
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
