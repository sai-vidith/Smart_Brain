"""A small copy of the web, made of real research papers, where the right answers are known.

Pages are papers (title and abstract), links are citations, and the right answers to a question
are the papers that CiteULike users gave the same tag. Three made-up search engines each know only
part of it, popular papers more often, and 15% of papers are in no engine: only links lead there.
"""

import csv
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import scipy.sparse as sp

COMMON = """
    the of and a in to is that for we with are on by this as an be from which it at or our have these can has not using was
    were been their its also between based results show used more such than how new study data paper into both use may other
    one two here they but however through most within approach method methods analysis model models
"""
STOP = set(COMMON.split())


def tokens(text: str) -> list[str]:
    found = (w for w in re.findall(r"[a-z]{2,}", text.lower()) if w not in STOP)
    return [w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss") else w for w in found]


def lines(path: Path) -> list[str]:
    return path.read_text(encoding="latin-1").splitlines()


class OfflineWeb:
    def __init__(self, folder: Path, seed: int = 0) -> None:
        if (folder / "raw-data.csv").exists():  # citeulike-a
            with (folder / "raw-data.csv").open(encoding="latin-1") as file:
                self.texts = [f"{r[3] or r[1]} . {r[4]}" for r in list(csv.reader(file))[1:]]
            tagged = [(i, int(t)) for i, line in enumerate(lines(folder / "item-tag.dat")) for t in line.split()[1:]]
        else:  # citeulike-t
            self.texts = (folder / "rawtext.dat").read_text(encoding="latin-1").split("\n")[1::2]
            tagged = [(int(i), t) for t, line in enumerate(lines(folder / "tag-item.dat")) for i in line.split()[1:]]
        n = self.size = len(self.texts)
        words = [tokens(t) for t in self.texts]
        seen_in = Counter(w for page in words for w in set(page))
        self.vocab = [w for w, c in seen_in.items() if 2 <= c < n * 0.3]
        self.column = {w: j for j, w in enumerate(self.vocab)}
        self.rarity = np.array([np.log(1 + (n - seen_in[w] + 0.5) / (seen_in[w] + 0.5)) for w in self.vocab])
        pages = self._bm25(words)
        self.has_word = (pages > 0).tocsr()
        self._by_word = pages.tocsc()
        snippets = self._bm25([page[:30] for page in words])
        size = np.sqrt(np.asarray(snippets.multiply(snippets).sum(1)).ravel())
        self.snippets = sp.diags(1 / np.maximum(size, 1e-9)) @ snippets
        self.links = [[int(x) for x in line.split()[1:]] for line in lines(folder / "citations.dat")]
        self.links += [[] for _ in range(n - len(self.links))]

        readers = np.zeros(n)
        for line in lines(folder / "users.dat"):
            for x in line.split()[1:]:
                readers[int(x)] += 1
        rng = np.random.default_rng(seed)
        fame = readers.argsort().argsort() / n
        hidden = rng.random(n) < 0.15
        self.engines = [~hidden & (rng.random(n) < 0.35 + 0.4 * fame) for _ in range(3)]
        self.questions = self._questions(lines(folder / "tags.dat"), tagged)

    def _bm25(self, pages: list[list[str]]) -> sp.csr_matrix:
        length = np.array([len(p) for p in pages])
        average = length.mean()
        rows, cols, values = [], [], []
        for i, page in enumerate(pages):
            for word, count in Counter(page).items():
                j = self.column.get(word)
                if j is not None:
                    rows.append(i)
                    cols.append(j)
                    values.append(count * 2.2 / (count + 1.2 * (0.25 + 0.75 * length[i] / average)) * self.rarity[j])
        return sp.csr_matrix((values, (rows, cols)), shape=(len(pages), len(self.vocab)))

    def _questions(self, tags: list[str], tagged: list[tuple[int, int]]) -> list[tuple[str, list[str], set[int]]]:
        """Tags with 30 to 150 papers, where at least a fifth of those papers use the words of the tag."""
        papers = defaultdict(set)
        for item, tag in tagged:
            papers[tag].add(item)
        questions = []
        for tag, right in papers.items():
            asked = [w for w in tokens(re.sub("[-_]", " ", tags[tag])) if w in self.column] if tag < len(tags) else []
            if not 30 <= len(right) <= 150 or len("".join(asked)) < 5:
                continue
            rows = self.has_word[sorted(right)][:, [self.column[w] for w in asked]]
            if (np.asarray(rows.sum(1)).ravel() == len(set(asked))).mean() >= 0.2:
                questions.append((tags[tag], asked, right))
        random.Random(1).shuffle(questions)
        return questions

    def search(self, engine: int, words: list[str], page: int = 0, count: int = 10) -> list[int]:
        score = np.zeros(self.size)
        for j in {self.column[w] for w in words if w in self.column}:
            part = slice(self._by_word.indptr[j], self._by_word.indptr[j + 1])
            score[self._by_word.indices[part]] += self._by_word.data[part]
        score *= self.engines[engine]
        most = min((page + 1) * count, self.size - 1)
        best = np.argpartition(-score, most)[:most]
        best = best[np.argsort(-score[best], kind="stable")]
        return [int(d) for d in best[page * count :] if score[d] > 0]


class Visit:
    """One question being answered. Counts what was opened and what was right."""

    def __init__(self, web: OfflineWeb, question: tuple[str, list[str], set[int]], seed: int = 0) -> None:
        self.web = web
        name, self.asked, self.right = question
        self.rng = np.random.default_rng([seed, *name.encode()])
        self.opened: list[int] = []
        self.seen: set[int] = set()
        self.good: list[int] = []
        self.found: list[int] = []  # how many right pages after each opened page
        self.searches = 0

    def search(self, words: list[str], page: int = 0) -> list[list[int]]:
        self.searches += 1
        return [self.web.search(e, words, page) for e in range(len(self.web.engines))]

    def open(self, page: int) -> bool:
        """Open a page and judge it. The judge is wrong at times, like an AI model: it misses 10% and invents 2%."""
        self.seen.add(page)
        self.opened.append(page)
        right = page in self.right
        judged = self.rng.random() > 0.10 if right else self.rng.random() < 0.02
        if judged:
            self.good.append(page)
        self.found.append((self.found[-1] if self.found else 0) + right)
        return bool(judged)
