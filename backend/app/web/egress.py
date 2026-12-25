"""A tiny forward proxy that every page load goes through.

Checking a link before opening it is not enough: a page can redirect, load
images or open sockets to any address. So the browser and the page fetcher are
both told to use this proxy, and the proxy checks every single connection, then
connects to the exact IP address it checked.
"""

import asyncio
import contextlib

from app.web.guard import Blocked, parse_url, resolve

HEADER_LIMIT = 64 * 1024


class EgressProxy:
    def __init__(self) -> None:
        self._server: asyncio.Server | None = None
        self.url = ""

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._handle, "127.0.0.1", 0, limit=HEADER_LIMIT)
        self.url = f"http://127.0.0.1:{self._server.sockets[0].getsockname()[1]}"

    async def stop(self) -> None:
        if self._server:
            self._server.close()

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        upstream = None
        try:
            head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 20)
            request_line, _, headers = head.partition(b"\r\n")
            method, target, version = request_line.decode("latin-1").split(" ")

            if method == "CONNECT":  # https and websockets: pass the bytes through
                host, _, port = target.rpartition(":")
                first = b""
            else:  # plain http: send the path, not the full link
                url, host, port = parse_url(target)
                path = "/" + url.split("://", 1)[1].partition("/")[2]
                kept = [
                    line
                    for line in headers.split(b"\r\n")
                    if line and not line.lower().startswith((b"connection:", b"proxy-"))
                ]
                lines = [f"{method} {path} {version}".encode("latin-1"), *kept, b"Connection: close"]
                first = b"\r\n".join(lines) + b"\r\n\r\n"

            ip = await resolve(host, int(port))
            remote, upstream = await asyncio.wait_for(asyncio.open_connection(ip, int(port)), 15)
            if method == "CONNECT":
                writer.write(b"HTTP/1.1 200 Connection established\r\n\r\n")
            upstream.write(first)
            await asyncio.gather(_pipe(reader, upstream), _pipe(remote, writer))
        except Blocked as reason:
            await _refuse(writer, 403, str(reason))
        except (OSError, ValueError, TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            await _refuse(writer, 502, "could not connect")
        finally:
            for w in (writer, upstream):
                if w:
                    w.close()


async def _pipe(source: asyncio.StreamReader, sink: asyncio.StreamWriter) -> None:
    with contextlib.suppress(OSError):
        while data := await source.read(65536):
            sink.write(data)
            await sink.drain()
    with contextlib.suppress(OSError, RuntimeError):
        sink.write_eof()


async def _refuse(writer: asyncio.StreamWriter, status: int, reason: str) -> None:
    with contextlib.suppress(OSError):
        body = f"Axon: {reason}".encode()
        writer.write(f"HTTP/1.1 {status} Refused\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode() + body)
        await writer.drain()
