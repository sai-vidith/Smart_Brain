"""The ways of searching that are compared. Each opens pages until the budget is used."""

from collections import defaultdict

import numpy as np

from app.scout.explore import WEIGHTS, Explorer
from bench.offline_web import Visit, tokens


def fuse(lists: list[list[int]]) -> list[int]:
    score = defaultdict(float)
    for hits in lists:
        for place, page in enumerate(hits):
            score[page] += 1 / (60 + place)
    return sorted(score, key=lambda d: -score[d])


def learned_search(visit: Visit, used: set[frozenset[str]]) -> list[str] | None:
    """The question plus a word that is common in good pages and rare on the web."""
    if len(visit.good) < 2:
        return None
    web = visit.web
    count = np.asarray(web.has_word[visit.good].sum(0)).ravel()
    score = count * np.log((count / len(visit.good) + 1e-3) / (np.exp(-web.rarity) + 1e-3))
    score[count < 2] = 0
    best = [web.vocab[j] for j in np.argsort(-score)[:40] if score[j] > 0]
    for word in best:
        for search in ([*visit.asked, word], [word, *[w for w in best[:4] if w != word][:1]]):
            if frozenset(search) not in used:
                used.add(frozenset(search))
                return search
    return None


def normal_search(visit: Visit, budget: int) -> None:
    """One search, then keep turning result pages."""
    for page in range(60):
        if len(visit.opened) >= budget:
            return
        for d in fuse(visit.search(visit.asked, page)):
            if len(visit.opened) < budget and d not in visit.seen:
                visit.open(d)


def agent_loop(visit: Visit, budget: int) -> None:
    """Search, read the top results, write a new search from what was learned, repeat."""
    used, search, page = {frozenset(visit.asked)}, visit.asked, 0
    while len(visit.opened) < budget:
        new = [d for d in fuse(visit.search(search, page)) if d not in visit.seen]
        for d in new[:8]:
            if len(visit.opened) < budget:
                visit.open(d)
        if page and not new:
            return
        search = learned_search(visit, used)
        if search is None:
            search, page = visit.asked, page + 1
        else:
            page = 0


def focused_crawler(visit: Visit, budget: int) -> None:
    """The classic: one pool of search results and links from good pages, closest to the good pages first.

    It gets help that a real crawler would not have: true word rarity for the whole web, and a snippet for every link.
    """
    web, used = visit.web, {frozenset(visit.asked)}
    asked = np.zeros(len(web.vocab))
    columns = [web.column[w] for w in visit.asked]
    asked[columns] = web.rarity[columns]
    asked /= np.linalg.norm(asked)
    pool, search, page = set(), visit.asked, 0
    while len(visit.opened) < budget:
        for hits in visit.search(search, page):
            pool.update(hits)
        for d in visit.good:
            pool.update(web.links[d])
        waiting = [d for d in pool if d not in visit.seen]
        if waiting:
            target = asked + 2 * np.asarray(web.snippets[visit.good].mean(0)).ravel() if visit.good else asked
            for i in np.argsort(-(web.snippets[waiting] @ target))[:8]:
                if len(visit.opened) < budget:
                    visit.open(waiting[i])
        search = learned_search(visit, used)
        page = 0
        if search is None:
            if not waiting:
                return
            search, page = visit.asked, 1


def explorer(visit: Visit, budget: int, weights: tuple[float, ...] = WEIGHTS, seen: list | None = None) -> None:
    """Axon's own. The same code the product runs, given only what a live search would show."""
    web, x = visit.web, Explorer(" ".join(visit.asked), weights=weights)

    def start(d: int, count: int) -> str:
        return " ".join(web.texts[d].split()[:count])

    while len(visit.opened) < budget:
        for search, page in x.next_searches(2) if visit.searches < 150 else []:
            for hits in visit.search(tokens(search), page):
                x.add_results([(d, start(d, 35)) for d in hits])
        chosen = x.next_pages(5)
        if not chosen:
            return
        clues = x.last_clues
        for d, chance in chosen:
            if len(visit.opened) >= budget:
                return
            good = visit.open(d)
            if seen is not None:
                seen.append((clues[d], chance, good))
            x.add_page(d, web.texts[d], [(e, start(e, 10)) for e in web.links[d]], good)


METHODS = {
    "normal search": normal_search, "agent loop": agent_loop, "focused crawler": focused_crawler, "Axon explorer": explorer,
}
