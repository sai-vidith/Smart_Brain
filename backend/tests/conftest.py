import functools
import re
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from app.config import settings
from app.web.browser import BrowserPool
from app.web.egress import EgressProxy

SITES = Path(__file__).parent / "sites"


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


@pytest.fixture(scope="session")
def web():
    """The sample sites, served on a local port that only the tests allow."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=SITES))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    host = f"127.0.0.1:{server.server_port}"
    settings.allow_private = [host]
    yield f"http://{host}"
    server.shutdown()


@pytest.fixture
async def proxy():
    proxy = EgressProxy()
    await proxy.start()
    yield proxy
    await proxy.stop()


@pytest.fixture
async def pool(proxy):
    pool = BrowserPool(proxy)
    yield pool
    await pool.stop()


class ScriptedLLM:
    """Stands in for the AI model: presses or types on the control whose words match."""

    ready = True

    def __init__(self, *moves: tuple) -> None:
        self.moves = list(moves)
        self.prompts: list[str] = []

    async def ask(self, system: str, user: str, schema: dict, name: str) -> dict:
        self.prompts.append(user)
        action, words, *text = self.moves.pop(0)
        found = re.search(rf"^\[(\d+)\] .*{re.escape(words)}", user, re.MULTILINE) if words else None
        return {
            "thought": "ok", "feeling": "fine", "problem": None, "action": action,
            "target": int(found[1]) if found else None, "text": text[0] if text else None,
        }
