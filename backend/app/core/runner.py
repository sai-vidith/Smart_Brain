"""Runs jobs in the background and tells listeners when something happens."""

import asyncio
import contextlib
import logging
import secrets
from collections.abc import AsyncIterator, Awaitable, Callable

from app.config import settings
from app.core.store import Store

log = logging.getLogger("axon")
FINISHED = {"done", "failed"}
Emit = Callable[[str, dict], None]
Job = Callable[[str, dict, Emit], Awaitable[None]]


class Busy(Exception):
    pass


class Runner:
    def __init__(self, store: Store, jobs: dict[str, Job]) -> None:
        self.store = store
        self.jobs = jobs
        self._slots = asyncio.Semaphore(settings.max_active_runs)
        self._tasks: dict[str, asyncio.Task] = {}
        self._listeners: dict[str, set[asyncio.Event]] = {}

    def recover(self) -> None:
        """After a restart, close runs that were cut off, so no page waits forever."""
        for run_id in self.store.unfinished():
            self.store.add_event(run_id, "error", {"message": "The server restarted. Please start this run again."})
            self.store.set_status(run_id, "failed")

    def start(self, kind: str, given: dict) -> str:
        if len(self._tasks) >= settings.max_active_runs + settings.max_queued_runs:
            raise Busy
        run_id = secrets.token_urlsafe(12)
        self.store.create(run_id, kind, given)
        task = asyncio.create_task(self._run(run_id, kind, given))
        self._tasks[run_id] = task
        task.add_done_callback(lambda _: self._tasks.pop(run_id, None))
        return run_id

    async def _run(self, run_id: str, kind: str, given: dict) -> None:
        def emit(type_: str, data: dict) -> None:
            self.store.add_event(run_id, type_, data)
            self._wake(run_id)

        status = "failed"
        try:
            async with self._slots:
                self.store.set_status(run_id, "running")
                self._wake(run_id)
                async with asyncio.timeout(settings.run_minutes * 60):
                    await self.jobs[kind](run_id, given, emit)
                status = "done"
        except TimeoutError:
            emit("error", {"message": f"This run took longer than {settings.run_minutes} minutes, so Axon stopped it."})
        except Exception:
            log.exception("run %s failed", run_id)
            emit("error", {"message": "Something broke on our side during this run."})
        finally:
            self.store.set_status(run_id, status)
            self._wake(run_id)

    def _wake(self, run_id: str) -> None:
        for listener in self._listeners.get(run_id, ()):
            listener.set()

    async def follow(self, run_id: str, after: int) -> AsyncIterator[dict | None]:
        """Yield every event after `after`, then new ones as they happen.

        Yields None every 15 quiet seconds, so the connection stays open.
        """
        changed = asyncio.Event()
        self._listeners.setdefault(run_id, set()).add(changed)
        try:
            while True:
                changed.clear()
                run = self.store.get(run_id)  # read the status first, so the last events are never missed
                for event in self.store.events(run_id, after):
                    after = event["seq"]
                    yield event
                if run["status"] in FINISHED:
                    return
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(changed.wait(), 15)
                    continue
                yield None
        finally:
            self._listeners[run_id].discard(changed)
            if not self._listeners[run_id]:
                del self._listeners[run_id]

    async def stop(self) -> None:
        for task in list(self._tasks.values()):
            task.cancel()
        await asyncio.gather(*self._tasks.values(), return_exceptions=True)
