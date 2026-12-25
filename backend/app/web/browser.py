"""One shared Chromium, and a fresh private window for each visitor."""

import asyncio
import contextlib
from collections.abc import AsyncIterator

from playwright.async_api import Browser, BrowserContext, Page, Playwright, async_playwright

from app.config import settings
from app.web.egress import EgressProxy

NORMAL = {"viewport": {"width": 1280, "height": 800}, "locale": "en-IN"}


class BrowserPool:
    def __init__(self, proxy: EgressProxy) -> None:
        self._proxy = proxy
        self._slots = asyncio.Semaphore(settings.max_browsers)
        self._starting = asyncio.Lock()
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None

    async def _get_browser(self) -> Browser:
        async with self._starting:
            if not self._browser or not self._browser.is_connected():
                self._playwright = self._playwright or await async_playwright().start()
                self._browser = await self._playwright.chromium.launch(
                    executable_path=settings.chromium_path or None,
                    # "<-loopback>" sends even localhost through our checking proxy.
                    proxy={"server": self._proxy.url, "bypass": "<-loopback>"},
                    # WebRTC opens direct connections that would skip the proxy.
                    args=["--force-webrtc-ip-handling-policy=disable_non_proxied_udp", "--disable-quic"],
                )
            return self._browser

    @contextlib.asynccontextmanager
    async def window(self, network: dict | None = None, slow_cpu: int = 1, **options) -> AsyncIterator[tuple[BrowserContext, Page]]:
        async with self._slots:
            browser = await self._get_browser()
            context = await browser.new_context(
                **{**NORMAL, **options}, accept_downloads=False, service_workers="block"
            )
            try:
                page = await context.new_page()
                page.set_default_timeout(10_000)
                if network or slow_cpu > 1:
                    session = await context.new_cdp_session(page)
                    if network:
                        await session.send("Network.enable")
                        await session.send("Network.emulateNetworkConditions", {"offline": False, **network})
                    if slow_cpu > 1:
                        await session.send("Emulation.setCPUThrottlingRate", {"rate": slow_cpu})
                yield context, page
            finally:
                await context.close()

    async def stop(self) -> None:
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()
