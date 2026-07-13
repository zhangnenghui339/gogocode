#!/usr/bin/env python3
"""Browser smoke: Greenhouse upload does not autofill; Lever upload does."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
RESUME = ROOT / "resumes" / "A_clean_single_col.pdf"
OUT = ROOT / "results"
OUT.mkdir(exist_ok=True)


async def greenhouse() -> dict:
    url = "https://job-boards.greenhouse.io/discord/jobs/8433948002"
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        network = []
        page.on(
            "request",
            lambda r: network.append({"m": r.method, "u": r.url})
            if any(k in r.url.lower() for k in ["parse", "resume", "upload", "s3", "presign"])
            else None,
        )
        await page.goto(url, wait_until="networkidle", timeout=60000)
        await page.locator("#first_name").scroll_into_view_if_needed()
        before = {
            "first_name": await page.input_value("#first_name"),
            "last_name": await page.input_value("#last_name"),
            "email": await page.input_value("#email"),
            "phone": await page.input_value("#phone"),
        }
        await page.set_input_files("#resume", str(RESUME))
        await page.wait_for_timeout(5000)
        after = {
            "first_name": await page.input_value("#first_name"),
            "last_name": await page.input_value("#last_name"),
            "email": await page.input_value("#email"),
            "phone": await page.input_value("#phone"),
        }
        await page.screenshot(path=str(OUT / "greenhouse_discord_after_upload.png"), full_page=True)
        await browser.close()
        return {
            "url": url,
            "before": before,
            "after": after,
            "changed": before != after,
            "relevant_network": network,
        }


async def lever() -> dict:
    url = "https://jobs.lever.co/palantir/00c2c97b-8514-4617-9883-e53e486b6dcd/apply"
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto(url, wait_until="domcontentloaded", timeout=60000)
        before = {
            "name": await page.input_value("input[name=name]"),
            "email": await page.input_value("input[name=email]"),
            "phone": await page.input_value("input[name=phone]"),
            "location": await page.input_value("input[name=location]"),
            "org": await page.input_value("input[name=org]"),
        }
        await page.set_input_files("#resume-upload-input", str(RESUME))
        try:
            await page.wait_for_selector(".resume-upload-success", state="visible", timeout=30000)
            status = "success"
        except Exception:
            status = "failure_or_timeout"
        after = {
            "name": await page.input_value("input[name=name]"),
            "email": await page.input_value("input[name=email]"),
            "phone": await page.input_value("input[name=phone]"),
            "location": await page.input_value("input[name=location]"),
            "org": await page.input_value("input[name=org]"),
        }
        await page.screenshot(path=str(OUT / "lever_palantir_after_upload.png"), full_page=True)
        await browser.close()
        return {"url": url, "ui_status": status, "before": before, "after": after, "changed": before != after}


async def main() -> None:
    g = await greenhouse()
    (OUT / "greenhouse_browser_test.json").write_text(json.dumps(g, indent=2))
    print("GREENHOUSE", json.dumps(g, indent=2)[:1500])
    l = await lever()
    (OUT / "lever_browser_test.json").write_text(json.dumps(l, indent=2))
    print("LEVER", json.dumps(l, indent=2)[:1500])


if __name__ == "__main__":
    asyncio.run(main())
