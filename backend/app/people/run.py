"""A test run: several AI test users visit the same site, then Axon writes the report."""

import asyncio
from pathlib import Path

from app.config import settings
from app.core.llm import LLM
from app.core.runner import Emit
from app.people.personas import PERSONAS
from app.people.visitor import Visitor
from app.web.browser import BrowserPool

SUCCESS = {"reached", "says_done", "stopped_safely"}

RULE_TEXT = {
    "low-contrast": ("Text is hard to read against its background", "WCAG 1.4.3"),
    "small-text": ("Text is smaller than 12 px", "Axon's own limit"),
    "small-target": ("Buttons or links are too small to tap", "WCAG 2.5.8"),
    "no-name": ("Buttons, links or boxes have no name for a screen reader", "WCAG 4.1.2"),
    "mouse-only": ("Some controls work only with a mouse", "WCAG 2.1.1"),
    "sideways-scroll": ("The page is wider than a phone screen", "WCAG 1.4.10"),
    "no-language": ("The page does not say which language it uses", "WCAG 3.1.1"),
}


async def run_test(run_id: str, given: dict, emit: Emit, pool: BrowserPool, llm: LLM) -> None:
    shots = Path(settings.data_dir) / "shots" / run_id
    shots.mkdir(parents=True, exist_ok=True)
    events: list[tuple[str, dict]] = []

    def record(type_: str, data: dict) -> None:
        events.append((type_, data))
        emit(type_, data)

    people = [PERSONAS[p] for p in given["people"]]
    emit("start", {"people": [p.public() for p in people]})
    visits = [Visitor(p, given, shots, record, llm).visit(pool) for p in people]
    await asyncio.gather(*visits)
    emit("report", build_report(events))


def build_report(events: list[tuple[str, dict]]) -> dict:
    """Combine every visitor's events into one report. Plain counting, no AI."""
    endings = {d["who"]: d["ending"] for t, d in events if t == "ending"}
    finished = {who: e for who, e in endings.items() if e != "error"}  # our own failures do not count against the site

    struggles = [
        {k: d[k] for k in ("who", "step", "problem", "feeling", "shot", "page")}
        for t, d in events
        if t == "step" and d["problem"]
    ]
    struggles.sort(key=lambda s: s["feeling"] != "frustrated")

    # Several visitors can measure the same page, so keep the largest count per page.
    pages: dict[str, dict[str, dict]] = {}
    for t, d in events:
        if t == "measured":
            best = pages.setdefault(d["rule"], {})
            if d["count"] > best.get(d["page"], {"count": 0})["count"]:
                best[d["page"]] = d
    measured = []
    for rule, by_page in pages.items():
        title, source = RULE_TEXT[rule]
        examples = [{**e, "page": page} for page, d in by_page.items() for e in d["examples"]]
        measured.append({
            "rule": rule, "title": title, "source": source, "pages": len(by_page),
            "count": sum(d["count"] for d in by_page.values()), "examples": examples[:3],
        })
    measured.sort(key=lambda m: -m["count"])
    return {
        "finished": sum(e in SUCCESS for e in finished.values()),
        "visitors": len(finished), "endings": endings, "struggles": struggles, "measured": measured,
    }
