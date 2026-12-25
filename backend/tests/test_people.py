from dataclasses import replace

import pytest
from conftest import ScriptedLLM

from app.people.personas import PERSONAS
from app.people.run import build_report
from app.people.visitor import Visitor, can_read, is_dangerous

GOAL = "Your visit is booked"


@pytest.fixture
def visit(web, pool, tmp_path):
    async def go(who, page, *moves, goal=GOAL, **changes):
        events = []
        llm = ScriptedLLM(*moves)
        given = {"url": f"{web}/{page}", "task": "Book a visit", "goal_text": goal}
        visitor = Visitor(replace(PERSONAS[who], **changes), given, tmp_path, lambda t, d: events.append((t, d)), llm)
        ending = await visitor.visit(pool)
        return ending, events, llm.prompts
    return go


def steps(events):
    return [d for t, d in events if t == "step"]


@pytest.mark.parametrize("who", ["arjun", "ravi", "meera"])
async def test_touch_mouse_and_keyboard_can_all_finish_the_good_site(visit, tmp_path, who):
    ending, events, _ = await visit(
        who, "good/index.html", ("press", "Book a visit"), ("type", "Your name", "Test User"), ("press", "Book now"))
    assert ending == "reached", events
    assert [s["did"][:7] for s in steps(events)] == ["Pressed", "Typed “", "Pressed", "Reached"]
    assert (tmp_path / f"{who}-1.jpg").stat().st_size > 1000


async def test_good_site_has_no_measured_problems(visit):
    _, events, _ = await visit("arjun", "good/index.html", ("press", "Book a visit"), ("give_up", ""))
    assert [d for t, d in events if t == "measured"] == []


async def test_planted_problems_are_all_measured(visit):
    _, events, _ = await visit("arjun", "bad/index.html", ("give_up", ""))
    found = {d["rule"]: d for t, d in events if t == "measured"}
    assert set(found) == {
        "low-contrast", "small-text", "small-target", "no-name", "mouse-only", "sideways-scroll", "no-language"}
    assert found["small-target"]["examples"][0]["measured"] == "14 by 14 px"


async def test_keyboard_user_cannot_press_a_mouse_only_button(visit):
    ending, events, prompts = await visit("meera", "bad/index.html", ("press", "Initiate"), ("give_up", ""))
    assert "They can see 'Initiate consultation' but the keyboard cannot reach it" in prompts[0]
    assert steps(events)[0]["note"] == "that control cannot be used"
    assert ending == "gave_up"


@pytest.mark.parametrize("who", ["ravi", "arjun"])  # on a phone, this too-wide page is zoomed out
async def test_mouse_and_touch_can_press_it(visit, who):
    ending, _, _ = await visit(who, "bad/index.html", ("press", "Initiate"))
    assert ending == "reached"


async def test_limits_hide_words_from_the_ai_model(visit):
    _, _, [telugu] = await visit("lakshmi", "bad/index.html", ("give_up", ""), network=None, slow_cpu=1)
    assert "omnichannel" not in telugu and "a long piece of English" in telugu
    _, _, [weak_eyes] = await visit("joseph", "bad/index.html", ("give_up", ""))
    assert "cancellation" not in weak_eyes and "too small to read" in weak_eyes and "omnichannel" in weak_eyes


async def test_never_pays_and_never_leaves_the_site(visit):
    ending, events, _ = await visit("ravi", "bad/index.html", ("press", "Partner site"), ("press", "Pay now"))
    assert "leads to another site" in steps(events)[0]["note"]
    assert ending == "stopped_safely"


async def test_saying_done_is_not_success_when_the_goal_never_appeared(visit):
    assert (await visit("ravi", "good/index.html", ("done", "")))[0] == "not_confirmed"
    assert (await visit("ravi", "good/index.html", ("done", ""), goal=""))[0] == "says_done"


async def test_stops_when_patience_runs_out(visit):
    ending, events, prompts = await visit("arjun", "good/index.html", *[("scroll_down", "")] * 7)
    assert ending == "out_of_patience" and len(steps(events)) == 7
    assert "nothing on the screen changed" in prompts[1]


async def test_missing_page_is_blocked(visit):
    ending, events, _ = await visit("ravi", "nothing.html")
    assert ending == "blocked" and "404" in events[-1][1]["why"]


def test_can_read():
    assert can_read("నమస్కారం " * 30, 16, PERSONAS["lakshmi"]).startswith("నమ")
    assert can_read("Book now", 16, PERSONAS["lakshmi"]) == "Book now"


@pytest.mark.parametrize("tag,text,dangerous", [
    ("button", "Pay ₹499", True), ("button", "Place your order", True), ("a", "Delete my account", True),
    ("a", "Buy now", False), ("button", "Pay bills", False), ("button", "Book now", False),
])
def test_dangerous_buttons(tag, text, dangerous):
    assert is_dangerous({"tag": tag, "text": text, "spoken": ""}) is dangerous


def test_report_does_not_blame_the_site_for_our_errors():
    measured = {"page": "p", "rule": "no-name", "examples": [{"what": "x", "measured": "y"}]}
    report = build_report([
        ("measured", {"who": "a", "count": 2, **measured}), ("measured", {"who": "b", "count": 3, **measured}),
        ("ending", {"who": "a", "ending": "reached"}), ("ending", {"who": "b", "ending": "error"}),
    ])
    assert (report["finished"], report["visitors"]) == (1, 1)
    assert report["measured"][0]["count"] == 3
