"""Diagnose the headless browser inside a deployment: `python scripts/browser_check.py [url]`.

Starts the Playwright driver, launches Chromium exactly like the app does and loads a page.
Exits non-zero (with the reason) if any stage fails.
"""

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.browser import LAUNCH_ARGS  # noqa: E402
from app.config import settings  # noqa: E402


async def main(url: str) -> None:
    from playwright.async_api import async_playwright

    print("executable:", settings.browser_executable or "(playwright default)", flush=True)
    async with async_playwright() as pw:
        print("driver: ok", flush=True)
        kwargs = {"args": LAUNCH_ARGS, "headless": True}
        if settings.browser_executable:
            kwargs["executable_path"] = settings.browser_executable
        browser = await pw.chromium.launch(**kwargs)
        print("chromium:", browser.version, flush=True)
        page = await browser.new_page()
        await page.goto(url, timeout=30_000)
        print("page:", await page.title(), flush=True)
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "https://example.com"))
