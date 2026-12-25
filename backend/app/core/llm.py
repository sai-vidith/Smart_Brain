"""Asks the AI model a question and gets back JSON in a fixed shape."""

import asyncio
import json

import httpx

from app.config import settings


class LLMError(Exception):
    pass


class LLM:
    def __init__(self) -> None:
        self._http = httpx.AsyncClient(timeout=60)
        self._resume_at = 0.0  # when the model says "slow down", every caller waits

    @property
    def ready(self) -> bool:
        return bool(settings.api_key)

    async def ask(self, system: str, user: str, schema: dict, name: str) -> dict:
        body = {
            "model": settings.llm_model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0.3,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": name, "strict": True, "schema": schema},
            },
        }
        clock = asyncio.get_running_loop().time
        failures = 0
        while failures < 4:
            if (pause := self._resume_at - clock()) > 0:
                await asyncio.sleep(pause)
                continue
            try:
                reply = await self._http.post(
                    f"{settings.llm_base_url}/chat/completions",
                    json=body,
                    headers={"Authorization": f"Bearer {settings.api_key}"},
                )
            except httpx.HTTPError as error:
                problem, wait = type(error).__name__, 2.0**failures
            else:
                if reply.status_code == 200:
                    try:
                        return json.loads(reply.json()["choices"][0]["message"]["content"])
                    except (ValueError, KeyError, IndexError, TypeError):
                        problem, wait = "the reply was not valid JSON", 0.5
                elif reply.status_code == 429:
                    # Free plans allow few tokens a minute. This is a queue, not a
                    # failure, so wait for as long as the run's own time limit allows.
                    self._resume_at = clock() + _wait_time(reply)
                    continue
                elif reply.status_code >= 500:
                    problem, wait = f"status {reply.status_code}", 2.0**failures
                else:
                    raise LLMError(f"The AI model refused the request (status {reply.status_code}).")
            failures += 1
            await asyncio.sleep(wait)
        raise LLMError(f"The AI model did not answer: {problem}.")


def _wait_time(reply: httpx.Response) -> float:
    try:
        return max(1.0, min(float(reply.headers.get("retry-after", "")), 60))
    except ValueError:
        return 5.0


def obj(**fields: dict) -> dict:
    """Build a strict JSON schema object: every field required, nothing extra."""
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


TEXT = {"type": "string"}
MAYBE_TEXT = {"type": ["string", "null"]}
MAYBE_INT = {"type": ["integer", "null"]}


def many(item: dict) -> dict:
    return {"type": "array", "items": item}
