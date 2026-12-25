import asyncio

import httpx
import pytest

from app.web.guard import Blocked, check_url, is_public, same_site


@pytest.mark.parametrize("address", [
    "127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254", "100.64.0.1", "0.0.0.0",
    "::1", "fd00::1", "fe80::1", "::ffff:10.0.0.1", "64:ff9b::a00:1", "2002:a00:1::", "224.0.0.1",
])
def test_private_addresses_are_refused(address):
    assert not is_public(address)


@pytest.mark.parametrize("address", ["8.8.8.8", "2606:4700:4700::1111"])
def test_public_addresses_are_allowed(address):
    assert is_public(address)


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/", "http://2130706433/", "http://0x7f.1/", "http://[::1]/", "http://localhost/",
    "http://8.8.8.8:22/", "file:///etc/passwd", "http://user:pw@8.8.8.8/", "javascript:alert(1)", "http://[bad",
])
async def test_unsafe_links_are_refused(url):
    with pytest.raises(Blocked):
        await check_url(url)


def test_same_site():
    assert same_site("https://www.shop.in/a", "http://shop.in")
    assert same_site("https://pay.shop.in", "https://www.shop.in")
    assert not same_site("https://evilshop.in", "https://shop.in")


async def test_proxy_serves_allowed_and_refuses_private(web, proxy):
    async with httpx.AsyncClient(proxy=proxy.url) as http:
        assert "Asha Clinic" in (await http.get(f"{web}/good/index.html")).text
        refused = await http.get("http://169.254.169.254/latest/meta-data")
        assert refused.status_code == 403
        with pytest.raises(httpx.ProxyError):
            await http.get("https://127.0.0.1/")


async def test_browser_cannot_reach_private_addresses(web, pool):
    """Even a page's own script must not get past the proxy."""
    hits = []

    async def private_server(reader, writer):
        hits.append(await reader.read(100))
        writer.close()

    server = await asyncio.start_server(private_server, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    async with pool.window() as (_, page):
        await page.goto(f"{web}/good/index.html")
        await page.evaluate(f"fetch('http://127.0.0.1:{port}/', {{mode: 'no-cors'}}).catch(() => 0)")
        await page.evaluate(f"new Promise(r => {{ const w = new WebSocket('ws://localhost:{port}/'); w.onerror = w.onopen = r }})")
    server.close()
    assert hits == []
