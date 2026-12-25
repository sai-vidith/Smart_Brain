import json

import pytest
from conftest import ScriptedLLM
from fastapi.testclient import TestClient

import app.main as main
from app.config import settings
from app.core.runner import Runner
from app.core.store import Store


@pytest.fixture
def client(web, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    monkeypatch.setattr(main, "LLM", lambda: ScriptedLLM(("press", "Book a visit"), ("type", "Your name", "T"), ("press", "Book now")))
    main.recent.clear()
    with TestClient(main.app) as client:
        yield client


def events(client, run_id, **headers):
    text = client.get(f"/api/runs/{run_id}/events", headers=headers).text
    return [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: {\"seq\"")], text


def new_test(web, **changes):
    body = {"url": f"{web}/good/index.html", "task": "Book a visit", "goal_text": "is booked", "people": ["ravi"], "allowed": True}
    return body | changes


def test_a_whole_test_run(client, web):
    run_id = client.post("/api/tests", json=new_test(web)).json()["id"]
    seen, text = events(client, run_id)
    assert text.endswith("event: end\ndata: {}\n\n")
    assert seen[-1]["type"] == "report" and seen[-1]["data"]["finished"] == 1
    assert client.get(f"/api/runs/{run_id}").json()["status"] == "done"
    shot = client.get(f"/api/runs/{run_id}/shots/ravi-1.jpg")
    assert shot.headers["content-type"] == "image/jpeg"
    assert client.get(f"/api/runs/{run_id}/shots/..%2F..%2Faxon.db").status_code == 404
    later, _ = events(client, run_id, **{"Last-Event-ID": "3"})  # reconnecting continues, without repeats
    assert later == seen[3:]


def test_bad_requests_are_refused(client, web):
    assert client.post("/api/tests", json=new_test(web, allowed=False)).status_code == 422
    assert client.post("/api/tests", json=new_test(web, url="http://169.254.169.254/")).status_code == 422
    assert client.post("/api/tests", json=new_test(web, people=["nobody"])).status_code == 422
    assert client.get("/api/runs/unknown").status_code == 404


def test_hourly_limit(client, web, monkeypatch):
    monkeypatch.setattr(settings, "runs_per_ip_per_hour", 0)
    assert client.post("/api/tests", json=new_test(web)).status_code == 429


async def test_restart_closes_unfinished_runs(tmp_path):
    store = Store(tmp_path / "a.db")
    store.create("r", "ask", {})
    runner = Runner(store, {})
    runner.recover()
    assert [e["type"] async for e in runner.follow("r", 0)] == ["error"]


async def test_a_crashing_job_is_reported(tmp_path):
    async def job(run_id, given, emit):
        raise RuntimeError("boom")

    runner = Runner(Store(tmp_path / "a.db"), {"x": job})
    run_id = runner.start("x", {})
    assert [e["type"] async for e in runner.follow(run_id, 0)] == ["error"]
    assert runner.store.get(run_id)["status"] == "failed"
