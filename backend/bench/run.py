"""Compare ways of searching. See README.md in this folder.

python -m bench.run path/to/citeulike-t --questions 100 --pages 400
"""

import argparse
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from bench.methods import METHODS, explorer
from bench.offline_web import OfflineWeb, Visit

MARKS = (25, 50, 100, 200, 400)
web: OfflineWeb


def score(job: tuple[str, int, int]) -> list[float]:
    name, number, budget = job
    question = web.questions[number]
    visit = Visit(web, question)
    METHODS[name](visit, budget)
    found = visit.found + visit.found[-1:] * (budget - len(visit.found))
    return [found[m - 1] / len(question[2]) for m in MARKS if m <= budget] + [visit.searches]


def promises(job: tuple[int, int]) -> list[tuple[float, bool]]:
    seen = []
    explorer(Visit(web, web.questions[job[0]]), job[1], seen=seen)
    return [(chance, good) for _, chance, good in seen]


def main() -> None:
    global web
    args = argparse.ArgumentParser()
    args.add_argument("folder", type=Path)
    args.add_argument("--first", type=int, default=0)
    args.add_argument("--questions", type=int, default=100)
    args.add_argument("--pages", type=int, default=400)
    args = args.parse_args()
    web = OfflineWeb(args.folder)
    numbers = range(args.first, args.first + args.questions)
    with Pool() as pool:
        rows = pool.map(score, [(m, i, args.pages) for m in METHODS for i in numbers], chunksize=2)
        kept = [p for part in pool.map(promises, [(i, 100) for i in numbers], chunksize=2) for p in part]
    table = np.array(rows).reshape(len(METHODS), len(numbers), -1)
    marks = [m for m in MARKS if m <= args.pages]
    print(f"{web.size} pages, {len(numbers)} questions. Share of all right pages found after opening N pages:")
    print(f"{'':16}", *(f"{m:>6}" for m in marks), "  searches")
    for name, part in zip(METHODS, table, strict=True):
        print(f"{name:16}", *(f"{x:6.1%}" for x in part.mean(0)[:-1]), f"{part[:, -1].mean():8.0f}")
    rng = np.random.default_rng(0)
    for name, part in list(zip(METHODS, table, strict=True))[:-1]:
        gap = (table[-1] - part)[:, :-1]
        for column, mark in enumerate(marks):
            draws = [gap[rng.integers(0, len(gap), len(gap)), column].mean() for _ in range(4000)]
            low, high = np.percentile(draws, [2.5, 97.5])
            if mark in (50, marks[-1]):
                print(f"Explorer minus {name} at {mark}: {gap[:, column].mean():+.1%} (95% range {low:+.1%} to {high:+.1%})")
    chance, good = np.array(kept, float).T
    print("When the Explorer gives a page this chance, how often is it judged good?")
    for low, high in ((0, 0.1), (0.1, 0.3), (0.3, 0.6), (0.6, 1.01)):
        inside = (chance >= low) & (chance < high)
        if inside.any():
            print(f"  {chance[inside].mean():4.0%} promised, {good[inside].mean():4.0%} true, {inside.sum()} pages")


if __name__ == "__main__":
    main()
