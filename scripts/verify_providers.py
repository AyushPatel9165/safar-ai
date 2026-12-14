"""Collect headed-browser evidence for official provider search forms."""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import traceback
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from playwright.async_api import (
    Browser,
    Locator,
    Page,
    TimeoutError as PlaywrightTimeoutError,
    async_playwright,
)

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE_DIR = ROOT / "verification"
FUTURE = datetime.now() + timedelta(days=7)
TRAVEL_DATE_DD_MM_YYYY = FUTURE.strftime("%d/%m/%Y")
TRAVEL_DATE_MM_DD_YYYY = FUTURE.strftime("%m/%d/%Y")
TRAVEL_DATE_DD_MON_YYYY = FUTURE.strftime("%d-%b-%Y")
TRAVEL_DATE_DD_MM_YYYY_DASH = FUTURE.strftime("%d-%m-%Y")
FUTURE_DAY = str(FUTURE.day)
FUTURE_MONTH_NAME = FUTURE.strftime("%B")
FUTURE_MONTH_ABBR = FUTURE.strftime("%b").casefold()
FUTURE_MONTH_NUM = FUTURE.strftime("%m")
FUTURE_YEAR = str(FUTURE.year)

PROVIDERS: dict[str, dict[str, Any]] = {
    "abhibus": {
        "url": "https://www.abhibus.com/",
        "origin": ["input#source", 'input[placeholder*="Origin"]', 'input[placeholder="Leaving From"]'],
        "destination": ["input#destination", 'input[placeholder="Going To"]'],
        "date": ["input#datepicker", 'input[placeholder="Onward Journey Date"]'],
        "search": ["button#search", 'button:has-text("Search Buses")', 'button:has-text("Search")', 'text="Search"'],
        "bootstrap_wait_ms": 0,
    },
    "redbus": {
        "url": "https://www.redbus.in/",
        "origin": ["input#srcinput", "input#txtSource"],
        "destination": ["input#destinput", "input#txtDestination"],
        "date": ["input#onwardCal", "input#txtOnwardCalendar"],
        "search": ["button#search_btn", 'button:has-text("Search Buses")', 'text="SEARCH BUSES"'],
        "bootstrap_wait_ms": 0,
        "bus_tab_text": "Bus tickets",
    },
    "irctc": {
        "url": "https://www.irctc.co.in/nget/train-search",
        "origin": ['input[formcontrolname="origin"]', "input#origin"],
        "destination": ['input[formcontrolname="destination"]', "input#destination"],
        "date": ["p-calendar input", "input#jDate"],
        "search": ['button:has-text("Search Trains")', 'button:has-text("Search")'],
        "bootstrap_wait_ms": 2500,
        "language_button_text": "English",
    },
}

SUGGESTION_SELECTOR = "li.ui-menu-item, [role='option'], .suggestion-list li"


def has_requested_date(value: str) -> bool:
    day_re = rf"0?{FUTURE.day}"
    month_num_re = rf"0?{FUTURE.month}"
    month_abbr_re = re.escape(FUTURE.strftime("%b").casefold())
    month_full_re = re.escape(FUTURE.strftime("%B").casefold())
    year_re = re.escape(FUTURE_YEAR)
    return bool(
        re.search(
            rf"\b{day_re}(?:/{month_num_re}/{year_re}|-{month_num_re}-{year_re}|[- ](?:{month_abbr_re}|{month_full_re})[ ,/-]*{year_re})\b",
            value.casefold(),
        )
    )


async def first_visible(page: Page, selectors: list[str], label: str) -> Locator:
    for selector in selectors:
        locator = page.locator(selector).first
        try:
            await locator.wait_for(state="visible", timeout=3500)
            return locator
        except PlaywrightTimeoutError:
            continue
    raise RuntimeError(f"Could not find visible {label}; tried: {selectors}")


async def dismiss_overlays(page: Page) -> None:
    selectors = [
        'button:has-text("Accept")',
        'button:has-text("I Agree")',
        'button:has-text("OK")',
        ".ui-dialog-titlebar-close",
        ".close",
        '[aria-label="Close"]',
    ]
    for selector in selectors:
        locator = page.locator(selector).first
        try:
            await locator.click(timeout=800)
            await page.wait_for_timeout(250)
        except (PlaywrightTimeoutError, Exception):
            continue
    try:
        if await page.locator(".ui-dialog-mask").count() > 0:
            await page.keyboard.press("Escape")
            await page.wait_for_timeout(300)
    except Exception:
        pass


async def select_city(page: Page, selectors: list[str], city: str) -> dict[str, Any]:
    locator = await first_visible(page, selectors, f"{city} field")
    await locator.click()
    await locator.fill("")
    await locator.type(city, delay=60)
    await page.wait_for_timeout(1500)
    await page.keyboard.press("ArrowDown")
    await page.keyboard.press("Enter")
    await page.wait_for_timeout(700)

    value = await locator.input_value()
    if city.casefold() not in value.casefold():
        suggestion = page.locator(SUGGESTION_SELECTOR).first
        await suggestion.click(timeout=2500)
        await page.wait_for_timeout(700)
        value = await locator.input_value()
    return {"value": value, "selected_text_present": city.casefold() in value.casefold()}


async def enter_date(page: Page, selectors: list[str]) -> dict[str, Any]:
    locator = await first_visible(page, selectors, "date field")
    current_value = await locator.input_value()
    placeholder = await locator.get_attribute("placeholder") or ""
    date_type = await locator.get_attribute("type") or "text"
    readonly = await locator.get_attribute("readonly") is not None
    await locator.click()
    await page.wait_for_timeout(500)

    attempts: list[str] = []
    calendar_text = await page.locator("body").inner_text()
    if FUTURE_MONTH_NAME in calendar_text and FUTURE_YEAR in calendar_text:
        abhibus_day = page.locator(
            f'a[data-date="{FUTURE.day}"][data-month="{FUTURE.month}"][data-year="{FUTURE.year}"]'
        ).first
        if await abhibus_day.count() > 0:
            await abhibus_day.click(timeout=3000)
        else:
            day = page.get_by_text(FUTURE_DAY, exact=True).first
            await day.click(timeout=3000)
        current_value = await locator.input_value()
        attempts.append(f"selected calendar day {FUTURE_DAY} => {current_value}")
        return {
            "value": current_value,
            "placeholder": placeholder,
            "input_type": date_type,
            "attempts": attempts,
        }
    if readonly:
        raise RuntimeError(f"Readonly date picker did not show {FUTURE_MONTH_NAME} {FUTURE_YEAR}")

    for date_value in (TRAVEL_DATE_DD_MON_YYYY, TRAVEL_DATE_DD_MM_YYYY, TRAVEL_DATE_MM_DD_YYYY):
        try:
            await locator.fill(date_value, timeout=3000)
            await locator.press("Tab")
            await page.wait_for_timeout(700)
            current_value = await locator.input_value()
            attempts.append(f"{date_value} => {current_value}")
            if current_value.strip() == date_value:
                break
        except Exception as exc:
            attempts.append(f"{date_value} => {type(exc).__name__}: {exc}")

    return {
        "value": current_value,
        "placeholder": placeholder,
        "input_type": date_type,
        "attempts": attempts,
    }


async def settle_after_search(page: Page) -> None:
    try:
        await page.wait_for_load_state("networkidle", timeout=20000)
    except PlaywrightTimeoutError:
        pass
    await page.wait_for_timeout(2500)


async def collect_evidence(
    provider: str,
    page: Page,
    failure: str | None,
    origin: dict[str, Any] | None,
    destination: dict[str, Any] | None,
    date_info: dict[str, Any] | None,
    reload_info: dict[str, Any] | None,
    navigation_urls: list[str],
    failure_trace: str | None,
) -> dict[str, Any]:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    image_path = EVIDENCE_DIR / f"{provider}_final.png"
    result_path = EVIDENCE_DIR / f"{provider}_result.json"
    try:
        body = await page.locator("body").inner_text(timeout=5000)
    except Exception as exc:
        body = f"Could not read page body: {type(exc).__name__}: {exc}"

    body_lower = body.casefold()
    form_controls = await page.locator("input, [role='textbox']").evaluate_all(
        """elements => elements.map(element => {
            const rect = element.getBoundingClientRect();
            return {
                tag: element.tagName.toLowerCase(),
                id: element.id,
                name: element.getAttribute('name'),
                type: element.getAttribute('type'),
                placeholder: element.getAttribute('placeholder'),
                aria_label: element.getAttribute('aria-label'),
                role: element.getAttribute('role'),
                visible: rect.width > 0 && rect.height > 0
            };
        }).filter(element => element.visible).slice(0, 40)"""
    )
    try:
        final_url = page.url
        title = await page.title()
    except Exception as exc:
        final_url = ""
        title = f"Could not read page title: {type(exc).__name__}: {exc}"

    result = {
        "provider": provider,
        "final_url": final_url,
        "title": title,
        "has_from": "bhopal" in body_lower,
        "has_to": "indore" in body_lower,
        "has_date": FUTURE_DAY in body_lower
        and (FUTURE_MONTH_ABBR in body_lower or FUTURE_MONTH_NUM in body_lower),
        "expected_date_visible": has_requested_date(body_lower)
        or has_requested_date(final_url),
        "body_snippet": body[:2000],
        "form_controls": form_controls,
        "reload_verification": reload_info,
        "origin_input": origin,
        "destination_input": destination,
        "date_input": date_info,
        "failure": failure,
        "failure_trace": failure_trace,
        "navigation_urls": navigation_urls,
    }
    try:
        await page.screenshot(path=str(image_path), full_page=False)
        result["screenshot"] = str(image_path.relative_to(ROOT))
    except Exception as exc:
        result["screenshot_error"] = f"{type(exc).__name__}: {exc}"
    result_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return result


async def run_provider(
    provider: str, browser: Browser
) -> dict[str, Any]:
    config = PROVIDERS[provider]
    context = await browser.new_context(
        locale="en-IN",
        timezone_id="Asia/Kolkata",
        viewport={"width": 1440, "height": 1000},
    )
    page = await context.new_page()
    page.set_default_timeout(7000)
    origin: dict[str, Any] | None = None
    destination: dict[str, Any] | None = None
    date_info: dict[str, Any] | None = None
    failure: str | None = None
    reload_info: dict[str, Any] | None = None
    verification_context = None
    navigation_urls: list[str] = []
    failure_trace: str | None = None
    page.on("framenavigated", lambda frame: navigation_urls.append(frame.url) if frame == page.main_frame else None)

    try:
        await page.goto(config["url"], wait_until="domcontentloaded", timeout=45000)
        if config["bootstrap_wait_ms"]:
            await page.wait_for_timeout(config["bootstrap_wait_ms"])
        if config.get("bus_tab_text"):
            await page.get_by_text(config["bus_tab_text"], exact=True).first.click()
            await page.wait_for_timeout(1500)
        if config.get("language_button_text"):
            try:
                await page.get_by_text(
                    config["language_button_text"], exact=True
                ).first.click(timeout=3500, force=True)
                await page.get_by_text(
                    "Please select your preferred language", exact=False
                ).wait_for(state="hidden", timeout=5000)
                await page.wait_for_timeout(500)
            except PlaywrightTimeoutError:
                pass
        await dismiss_overlays(page)

        origin = await select_city(page, config["origin"], "Bhopal")
        destination = await select_city(page, config["destination"], "Indore")
        date_info = await enter_date(page, config["date"])
        search_button = await first_visible(page, config["search"], "search button")
        await search_button.click(force=provider == "irctc")
        await settle_after_search(page)
        search_final_url = page.url
        if provider == "redbus":
            observed_target_urls = [
                url
                for url in navigation_urls
                if f"onward={TRAVEL_DATE_DD_MON_YYYY}" in url
                or f"doj={TRAVEL_DATE_DD_MON_YYYY}" in url
            ]
            if observed_target_urls:
                search_final_url = observed_target_urls[-1]
        verification_context = await browser.new_context(
            locale="en-IN",
            timezone_id="Asia/Kolkata",
            viewport={"width": 1440, "height": 1000},
        )
        verification_page = await verification_context.new_page()
        try:
            await verification_page.goto(
                search_final_url, wait_until="domcontentloaded", timeout=45000
            )
            await settle_after_search(verification_page)
            reloaded_body = await verification_page.locator("body").inner_text(timeout=10000)
            reloaded_lower = reloaded_body.casefold()
            reload_info = {
                "final_url": verification_page.url,
                "has_from": "bhopal" in reloaded_lower,
                "has_to": "indore" in reloaded_lower,
                "has_date": FUTURE_DAY in reloaded_lower
                and (FUTURE_MONTH_ABBR in reloaded_lower or FUTURE_MONTH_NUM in reloaded_lower),
                "expected_date_visible": has_requested_date(reloaded_lower)
                or has_requested_date(verification_page.url),
                "results_visible": (
                    "showing" in reloaded_lower and "buses on this route" in reloaded_lower
                    if provider == "abhibus"
                    else any(
                        label in reloaded_lower
                        for label in ("view price", "select seats", "view seats")
                    )
                    if provider == "redbus"
                    else "train name" in reloaded_lower
                ),
            }
            page = verification_page
        except Exception as exc:
            reload_info = {"error": f"{type(exc).__name__}: {exc}"}
    except Exception as exc:
        failure = f"{type(exc).__name__}: {exc}"
        failure_trace = traceback.format_exc()
        print(json.dumps({"provider": provider, "flow_stopped": failure}, ensure_ascii=True))

    result = await collect_evidence(
        provider,
        page,
        failure,
        origin,
        destination,
        date_info,
        reload_info,
        navigation_urls,
        failure_trace,
    )
    await context.close()
    if verification_context:
        await verification_context.close()
    return result


async def main(selected_provider: str) -> int:
    providers = list(PROVIDERS) if selected_provider == "all" else [selected_provider]
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=False, slow_mo=120)
        results: list[dict[str, Any]] = []
        try:
            for provider in providers:
                print(f"\n--- {provider} ---")
                results.append(await run_provider(provider, browser))
        finally:
            await browser.close()

    failed = [result for result in results if result["failure"]]
    return 1 if failed else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("provider", choices=("abhibus", "redbus", "irctc", "all"))
    args = parser.parse_args()
    raise SystemExit(asyncio.run(main(args.provider)))
