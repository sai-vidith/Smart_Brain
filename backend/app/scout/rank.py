"""Chooses which pages to open and which passages to read. Plain maths, no AI."""

import math
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from urllib.parse import urlsplit

from app.scout.sources import Hit

# Split on spaces and punctuation, not on \w: Python's \w breaks Telugu and Hindi
# words apart at their vowel signs.
SPLIT = re.compile(r"[\s.,;:!?()\[\]{}\"'“”‘’…/|<>—–\-।]+")


def words(text: str) -> list[str]:
    return [w for w in SPLIT.split(text.casefold()) if w]


QUESTION_WORDS = {
    "a", "an", "and", "are", "be", "can", "did", "do", "does", "for", "from", "how", "i", "in",
    "is", "it", "me", "my", "of", "on", "or", "should", "tell", "that", "the", "their", "there", "these",
    "this", "to", "was", "were", "what", "when", "where", "which", "who", "whom", "whose", "why", "will", "with",
    "would", "you", "your",
}


def keywords(question: str) -> str:
    """Drop words like "when was the", which make plain keyword searches find nothing."""
    kept = [w for w in SPLIT.split(question) if w and w.casefold() not in QUESTION_WORDS]
    return " ".join(kept) or question


def url_key(url: str) -> str:
    parts = urlsplit(url)
    return f"{(parts.hostname or '').removeprefix('www.')}{parts.path.rstrip('/')}?{parts.query}"


def merge(lists: Iterable[list[Hit]], per_site: int = 2) -> list[Hit]:
    """Combine many ranked lists into one with reciprocal rank fusion.

    A page scores 1/(60+rank) in each list it appears in, so pages that several
    sources agree on rise, without comparing scores that mean different things.
    """
    scores: Counter[str] = Counter()
    first: dict[str, Hit] = {}
    for hits in lists:
        for rank, hit in enumerate(hits, 1):
            key = url_key(hit.url)
            scores[key] += 1 / (60 + rank)
            first.setdefault(key, hit)
    result, used = [], Counter()
    for key, _ in scores.most_common():
        site = key.split("/")[0].split("?")[0]
        if used[site] < per_site:
            used[site] += 1
            result.append(first[key])
    return result


@dataclass
class Passage:
    url: str
    title: str
    text: str
    score: float = 0


def split_passages(url: str, title: str, text: str, size: int = 90) -> list[Passage]:
    """Join short lines and cut long ones into pieces of about `size` words."""
    passages, current = [], []
    for sentence in re.split(r"\n+|(?<=[.!?।])\s+", text):
        current += sentence.split()
        while len(current) >= size:
            passages.append(current[: size * 2])
            current = current[size * 2 :]
    if current:
        passages.append(current)
    return [Passage(url, title, " ".join(p)) for p in passages]


def best_passages(passages: list[Passage], query: str, limit: int = 14, per_page: int = 4) -> list[Passage]:
    """BM25: a passage scores high when it has the query's rare words, often, for its length."""
    if not passages:
        return []
    counts = [Counter(words(f"{p.title} {p.text}")) for p in passages]
    lengths = [sum(c.values()) for c in counts]
    average = sum(lengths) / len(lengths)
    wanted = set(words(query)) - QUESTION_WORDS or set(words(query))
    seen_in = {w: sum(w in c for c in counts) for w in wanted}
    for passage, count, length in zip(passages, counts, lengths, strict=True):
        passage.score = sum(
            math.log(1 + (len(passages) - seen_in[w] + 0.5) / (seen_in[w] + 0.5))
            * count[w] * 2.2 / (count[w] + 1.2 * (0.25 + 0.75 * length / average))
            for w in wanted if count[w]
        )
    result, used = [], Counter()
    for passage in sorted(passages, key=lambda p: -p.score):
        if passage.score > 0 and used[passage.url] < per_page and len(result) < limit:
            used[passage.url] += 1
            result.append(passage)
    return result
