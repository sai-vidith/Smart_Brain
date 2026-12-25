"""Axon's web API."""

import json
import re
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field, StringConstraints

from app.config import settings
from app.core.llm import LLM
from app.core.runner import Busy, Emit, Runner
from app.core.store import Store
from app.people.personas import PERSONAS
from app.people.run import run_test
from app.scout.ask import Asker
from app.scout.collect import collect
from app.scout.fetch import Fetcher
from app.scout.sources import active_sources
from app.web.browser import BrowserPool
from app.web.egress import EgressProxy
from app.web.guard import Blocked, check_url


def short(most: int, least: int = 1):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=least, max_length=most)]


class NewTest(BaseModel):
    url: short(2000)
    task: short(300, 5)
    goal_text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""
    people: list[str] = Field(min_length=1, max_length=len(PERSONAS))
    allowed: bool  # "this is my site, or I have permission to test it"


class NewQuestion(BaseModel):
    question: short(500, 5)
    thorough: bool = False


class NewCollection(BaseModel):
    url: short(2000)
    fields: list[short(40)] = Field(min_length=1, max_length=8)
    max_pages: int = Field(5, ge=1, le=20)


@asynccontextmanager
async def lifespan(app: FastAPI):
    proxy = EgressProxy()
    await proxy.start()
    pool, llm = BrowserPool(proxy), LLM()
    fetcher = Fetcher(proxy, pool)

    async def test_job(run_id: str, given: dict, emit: Emit) -> None:
        await run_test(run_id, given, emit, pool, llm)

    async def ask_job(run_id: str, given: dict, emit: Emit) -> None:
        await Asker(given["question"], emit, llm, fetcher, active_sources(), given["thorough"]).run()

    async def collect_job(run_id: str, given: dict, emit: Emit) -> None:
        await collect(given, emit, llm, fetcher)

    runner = Runner(Store(Path(settings.data_dir) / "axon.db"), {"test": test_job, "ask": ask_job, "collect": collect_job})
    runner.recover()
    app.state.runner, app.state.llm = runner, llm
    yield
    await runner.stop()
    await fetcher.close()
    await pool.stop()
    await proxy.stop()


app = FastAPI(title="Axon", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET", "POST"], allow_headers=["*"])
recent: dict[str, deque[float]] = defaultdict(deque)


def visitor_ip(request: Request) -> str:
    """The real visitor's address. Only entries added by our own host's proxy are trusted."""
    hops = settings.trusted_proxy_hops
    forwarded = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    if hops and len(forwarded) >= hops:
        return forwarded[-hops]
    return request.client.host if request.client else "unknown"


def start(request: Request, kind: str, given: dict) -> dict:
    now, times = time.monotonic(), recent[visitor_ip(request)]
    while times and now - times[0] > 3600:
        times.popleft()
    if len(times) >= settings.runs_per_ip_per_hour:
        raise HTTPException(429, "You have reached this hour's limit. Please try again later.")
    try:
        run_id = request.app.state.runner.start(kind, given)
    except Busy as error:
        raise HTTPException(503, "Axon is full right now. Please try again in a few minutes.") from error
    times.append(now)
    return {"id": run_id}


async def safe_link(url: str) -> str:
    try:
        return await check_url(url)
    except Blocked as reason:
        raise HTTPException(422, f"Axon cannot open that link: {reason}.") from reason


@app.get("/api/info")
def info(request: Request) -> dict:
    return {
        "ai_ready": request.app.state.llm.ready,
        "people": [p.public() for p in PERSONAS.values()],
        "sources": list(active_sources()),
    }


@app.post("/api/tests", status_code=201)
async def new_test(body: NewTest, request: Request) -> dict:
    if not body.allowed:
        raise HTTPException(422, "Please test only your own site, or one you have permission to test.")
    if not request.app.state.llm.ready:
        raise HTTPException(503, "Test users need an AI key. Set GROQ_API_KEY on the server.")
    people = [p for p in PERSONAS if p in body.people]
    if not people:
        raise HTTPException(422, "Choose at least one test user.")
    return start(request, "test", {
        "url": await safe_link(body.url), "task": body.task, "goal_text": body.goal_text, "people": people,
    })


@app.post("/api/questions", status_code=201)
async def new_question(body: NewQuestion, request: Request) -> dict:
    return start(request, "ask", {"question": body.question, "thorough": body.thorough})


@app.post("/api/collections", status_code=201)
async def new_collection(body: NewCollection, request: Request) -> dict:
    return start(request, "collect", {
        "url": await safe_link(body.url), "fields": list(dict.fromkeys(body.fields)), "max_pages": body.max_pages,
    })


def find_run(request: Request, run_id: str) -> dict:
    run = request.app.state.runner.store.get(run_id)
    if not run:
        raise HTTPException(404, "There is no run with this link.")
    return run


@app.get("/api/runs/{run_id}")
async def get_run(run_id: str, request: Request) -> dict:
    return find_run(request, run_id)


@app.get("/api/runs/{run_id}/events")
async def get_events(run_id: str, request: Request, last_event_id: Annotated[int, Header()] = 0) -> StreamingResponse:
    """A live stream. After a lost connection the browser sends the last id it saw, and the stream continues there."""
    find_run(request, run_id)

    async def stream():
        async for event in request.app.state.runner.follow(run_id, last_event_id):
            if event is None:
                yield ": still working\n\n"
            else:
                yield f"id: {event['seq']}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
        yield "event: end\ndata: {}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/api/runs/{run_id}/shots/{name}")
async def get_shot(run_id: str, name: str, request: Request) -> FileResponse:
    find_run(request, run_id)
    path = Path(settings.data_dir) / "shots" / run_id / name
    if not re.fullmatch(r"[a-z]+-\d+\.jpg", name) or not path.is_file():
        raise HTTPException(404, "There is no such picture.")
    return FileResponse(path, headers={"Cache-Control": "public, max-age=31536000, immutable"})
