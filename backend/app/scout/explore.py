"""Chooses what to search and what to open next, to find as many good pages as possible.

A search engine shows only its own best guesses. Good pages also hide behind links, behind other
words, and on later result pages. The Explorer keeps every page it has heard of in one pool and
gives each a chance of being good, from six clues. Then it repeats two steps:

  1. Read the pages with the best chance.
  2. Widen the pool with three kinds of search: words learned from good pages, pages like
     a good page, and deeper result pages of earlier searches.

It also follows links out of pages that were not good, because the next page may be.
WEIGHTS were learned on one collection of papers and tested on another: see backend/bench.
"""

import math
from collections import Counter, defaultdict

from app.scout.rank import QUESTION_WORDS, words

CLUES = (
    "always 1", "like the question", "like the good pages", "like the bad pages",
    "good pages that link to it", "searches that found it", "how good those searches were",
)
WEIGHTS = (-3.2, 6.9, 4.1, -3.1, 0.8, 0.4, 0.5)
MOST_WORDS = 1500  # of each opened page
# Useless as search words. Too few pages are read to learn this from how often each word appears.
FILLER_WORDS = """
    about after all also any as at back because been before being between both but by could down each even first had has
    have having he her here him his if into its just like made make many may more most much must new no not now off one
    only other our out over own said same see she since so some still such than them then they those three through time
    two under until up upon us use used very via want way we well while within without yet
"""
FILLER = QUESTION_WORDS | set(FILLER_WORDS.split())


class Known:
    """A page we have heard of but not opened."""

    __slots__ = ("bag", "searches", "good_links")

    def __init__(self) -> None:
        self.bag: Counter[str] = Counter()
        self.searches: set[int] = set()
        self.good_links = 0


class Explorer:
    def __init__(self, question: str, first_searches: list[str] | None = None, weights: tuple[float, ...] = WEIGHTS) -> None:
        self.weights = weights
        first_searches = first_searches or [question]
        self.question = Counter(w for w in words(question) if w not in QUESTION_WORDS)
        self.pool: dict[str, Known] = {}
        self.opened: dict[str, bool] = {}
        self.good: list[str] = []
        self._bags: dict[str, Counter[str]] = {}  # short text of opened pages
        self._sums = {True: Counter(), False: Counter()}  # all good pages together, and all bad ones
        self._page_words: Counter[str] = Counter()  # in how many good pages each word is
        self._seen_in: Counter[str] = Counter()  # in how many texts we have seen each word is
        self._texts = 0
        self._found_by: dict[int, set[str]] = defaultdict(set)
        self._asked: list[tuple[str, int]] = []  # (search, next result page)
        self._waiting = [(s, 0) for s in first_searches]
        self._used = {frozenset(words(s)) for s in first_searches}
        self._copied: set[str] = set()
        self._turn = 0
        self._searches = 0

    # What the caller tells us

    def add_results(self, hits: list[tuple[str, str]]) -> int:
        """Results of one search on one source: (link, title and snippet). Returns how many were new."""
        self._searches += 1
        new = 0
        for url, text in hits:
            if url in self.opened:
                self._found_by[self._searches].add(url)
                continue
            new += url not in self.pool
            page = self._know(url, text)
            page.searches.add(self._searches)
            self._found_by[self._searches].add(url)
        return new

    def add_page(self, url: str, text: str, links: list[tuple[str, str]], good: bool) -> None:
        """An opened page: its text, its links as (link, link text), and if it helps with the question."""
        if url in self.opened:
            return
        page = self.pool.pop(url, None)
        self.opened[url] = good
        bag = page.bag if page else Counter()
        self._bags[url] = bag
        body = Counter(self._clean(text)[:MOST_WORDS])
        for w, c in self._unit(body).items():
            self._sums[good][w] += c
        self._seen_in.update(set(body))
        self._texts += 1
        if good:
            self.good.append(url)
            self._page_words.update(set(body))
        for link, label in dict(links).items():
            if link not in self.opened:
                known = self._know(link, label)
                known.good_links += good

    # What we tell the caller

    def next_searches(self, count: int = 2) -> list[tuple[str, int]]:
        """Up to `count` searches worth doing, as (words, result page)."""
        chosen = self._waiting
        self._waiting = []
        self._asked += [(s, 1) for s, _ in chosen]
        ways = (self._learned_words, self._like_a_good_page, self._deeper)
        for _ in range(count - len(chosen)):
            for i in range(len(ways)):
                search = ways[(self._turn + i) % len(ways)]()
                if search:
                    chosen.append(search)
                    break
            self._turn += 1
        return chosen

    def ask_next(self, searches: list[str]) -> None:
        """Put these searches first in line."""
        self._waiting += [(s, 0) for s in searches]
        self._used |= {frozenset(words(s)) for s in searches}

    def next_pages(self, count: int = 5) -> list[tuple[str, float]]:
        """The unopened pages with the best chance of being good, as (link, chance)."""
        rarity = self._rarity()
        question = _scaled(self.question, rarity)
        good, bad = (_scaled(self._sums[kind], rarity) for kind in (True, False))
        yields = {
            n: (sum(self.opened.get(u, False) for u in urls) + 0.3) / (sum(u in self.opened for u in urls) + 1)
            for n, urls in self._found_by.items()
        }
        chances = []
        for url, page in self.pool.items():
            bag = _scaled(page.bag, rarity)
            clues = (
                1, _dot(bag, question), _dot(bag, good), _dot(bag, bad), math.log1p(page.good_links),
                math.log1p(len(page.searches)), max((yields[n] for n in page.searches), default=0),
            )
            score = sum(w * c for w, c in zip(self.weights, clues, strict=True))
            chances.append((1 / (1 + math.exp(-max(-30, min(30, score)))), url, clues))
        chances.sort(key=lambda c: -c[0])
        self.last_clues = {url: clues for _, url, clues in chances[:count]}  # used to learn WEIGHTS
        return [(url, chance) for chance, url, _ in chances[:count]]

    # Three ways to search wider

    def _learned_words(self) -> tuple[str, int] | None:
        """The question plus one word that good pages share and other pages do not."""
        if len(self.good) < 2:
            return None
        def value(w: str) -> float:
            share = self._page_words[w] / len(self.good)
            return self._page_words[w] * math.log((share + 0.001) / (self._seen_in[w] / max(self._texts, 1) + 0.001))
        best = sorted((w for w, c in self._page_words.items() if c > 1), key=lambda w: -value(w))[:40]
        question = list(self.question)[:6]
        for word in best:
            for search in ([*question, word], [word, *(w for w in best[:4] if w != word)][:2]):
                if frozenset(search) not in self._used:
                    self._used.add(frozenset(search))
                    self._asked.append((" ".join(search), 1))
                    return " ".join(search), 0
        return None

    def _like_a_good_page(self) -> tuple[str, int] | None:
        """The five rarest words from the title and snippet of a good page."""
        rarity = self._rarity()
        for url in reversed(self.good):
            if url not in self._copied and self._bags[url]:
                self._copied.add(url)
                search = sorted(self._bags[url], key=lambda w: -rarity(w))[:5]
                if frozenset(search) not in self._used:
                    self._used.add(frozenset(search))
                    return " ".join(search), 0
        return None

    def _deeper(self) -> tuple[str, int] | None:
        if not self._asked:
            return None
        search, page = self._asked.pop(0)
        self._asked.append((search, page + 1))
        return search, page

    # Text

    def _clean(self, text: str) -> list[str]:
        return [w for w in words(text) if len(w) > 1 and w not in FILLER and not w.isdigit()]

    def _know(self, url: str, text: str) -> Known:
        page = self.pool.setdefault(url, Known())
        bag = Counter(self._clean(text)[:40])
        if len(bag) > len(page.bag):  # keep the longest description of the page we have met
            self._seen_in.subtract(set(page.bag))
            self._texts += not page.bag
            page.bag = bag
            self._seen_in.update(set(bag))
        return page

    def _rarity(self):
        texts, seen = self._texts, self._seen_in
        return lambda w: math.log(1 + (texts + 1) / (max(seen[w], 0) + 0.5))

    @staticmethod
    def _unit(bag: Counter[str]) -> dict[str, float]:
        size = math.sqrt(sum(c * c for c in bag.values())) or 1
        return {w: c / size for w, c in bag.items()}


def _scaled(bag: Counter[str], rarity) -> dict[str, float]:
    """Words weighted by how rare they are, scaled so that long and short texts compare fairly."""
    out = {w: min(c, 2) * rarity(w) if isinstance(c, int) else c * rarity(w) for w, c in bag.items()}
    size = math.sqrt(sum(v * v for v in out.values())) or 1
    return {w: v / size for w, v in out.items()}


def _dot(small: dict[str, float], big: dict[str, float]) -> float:
    return sum(v * big[w] for w, v in small.items() if w in big)
