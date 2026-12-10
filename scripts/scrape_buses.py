"""Playwright bus scraper for Safar AI (AbhiBus + redBus).

Usage:
    python scripts/scrape_buses.py --origin Bhopal --destination Indore --date 2026-12-11
"""

from __future__ import annotations

import argparse
import json
import random
import re
import time
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_PATH = PROJECT_ROOT / "data" / "scraped_buses.json"
DEFAULT_DEBUG_DIR = PROJECT_ROOT / "data" / "scrape_debug"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)


@dataclass
class BusRecord:
    id: str
    operator: str
    origin: str
    destination: str
    date: str
    departs: str
    arrives: str
    duration: str
    bus_type: str
    price_inr: int | None
    seats_left: int | None
    boarding_point: str
    search_url: str
    source_platform: str


def _slugify_city(city: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", city.strip().lower()).strip("-")


def build_abhibus_url(origin: str, destination: str, travel_date: str) -> str:
    dt = datetime.strptime(travel_date, "%Y-%m-%d")
    formatted_date = dt.strftime("%d-%m-%Y")
    return (
        f"https://www.abhibus.com/bus_search/"
        f"{quote(origin.strip())}/{quote(destination.strip())}/{formatted_date}"
    )


def build_redbus_url(origin: str, destination: str, travel_date: str) -> str:
    dt = datetime.strptime(travel_date, "%Y-%m-%d")
    formatted_date = dt.strftime("%d-%b-%Y")
    return (
        f"https://www.redbus.in/bus-tickets/"
        f"{_slugify_city(origin)}-to-{_slugify_city(destination)}"
        f"?onward={quote(formatted_date)}"
    )


def normalize_time(raw: str | None) -> str:
    if not raw:
        return ""
    cleaned = " ".join(raw.strip().split()).upper()
    match_24 = re.search(r"\b(\d{1,2}):(\d{2})\b", cleaned)
    if not match_24:
        return ""
    hour = int(match_24.group(1))
    minute = int(match_24.group(2))
    if "PM" in cleaned and hour < 12:
        hour += 12
    elif "AM" in cleaned and hour == 12:
        hour = 0
    if 0 <= hour <= 23 and 0 <= minute <= 59:
        return f"{hour:02d}:{minute:02d}"
    return ""


def normalize_bus_type(raw: str | None) -> str:
    text = (raw or "").lower()
    is_non_ac = "non-ac" in text or "non ac" in text or "non/ac" in text
    is_sleeper = "sleeper" in text
    if is_non_ac and is_sleeper:
        return "non-AC sleeper"
    if is_non_ac:
        return "non-AC seater"
    if is_sleeper:
        return "AC sleeper"
    return "AC seater"


def parse_price(raw: str | None) -> int | None:
    if not raw:
        return None
    cleaned = raw.replace(",", "")
    match = re.search(r"(\d+(?:\.\d+)?)", cleaned)
    if not match:
        return None
    return int(round(float(match.group(1))))


def parse_seats(raw: str | None) -> int | None:
    if not raw:
        return None
    match = re.search(r"(\d+)", raw)
    return int(match.group(1)) if match else None


def save_debug_artifacts(
    page: Any,
    debug_dir: Path,
    platform: str,
    origin: str,
    destination: str,
    stage: str,
) -> None:
    debug_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    prefix = f"{platform.lower()}_{_slugify_city(origin)}_{_slugify_city(destination)}_{stamp}_{stage}"
    html_path = debug_dir / f"{prefix}.html"
    png_path = debug_dir / f"{prefix}.png"
    try:
        html_path.write_text(page.content(), encoding="utf-8")
    except Exception as exc:
        print(f"  [debug] Could not save HTML ({html_path.name}): {exc}")
    try:
        page.screenshot(path=str(png_path), full_page=True)
    except Exception as exc:
        print(f"  [debug] Could not save screenshot ({png_path.name}): {exc}")


def _first_text(card: Any, selectors: list[str]) -> str:
    for selector in selectors:
        try:
            locator = card.locator(selector).first
            if locator.count() > 0:
                text = locator.inner_text(timeout=1000).strip()
                if text:
                    return text
        except Exception:
            continue
    return ""


def _polite_delay(min_sec: float = 1.5, max_sec: float = 3.0) -> None:
    time.sleep(random.uniform(min_sec, max_sec))


def _scroll_for_lazy_cards(page: Any) -> None:
    for fraction in (0.35, 0.7, 1.0):
        try:
            page.evaluate(f"window.scrollTo(0, document.body.scrollHeight * {fraction});")
            time.sleep(0.8)
        except Exception:
            break


def scrape_abhibus(
    page: Any,
    origin: str,
    destination: str,
    travel_date: str,
    debug_dir: Path,
    timeout_ms: int,
) -> list[dict[str, Any]]:
    url = build_abhibus_url(origin, destination, travel_date)
    print(f"[AbhiBus] Opening: {url}")
    records: list[dict[str, Any]] = []

    try:
        page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
        _polite_delay(2.0, 3.5)
        save_debug_artifacts(page, debug_dir, "abhibus", origin, destination, "open")

        card_selectors = [
            "[data-testid='bus-card']",
            ".service-card",
            ".bus-card",
            "div[id^='service-']",
        ]
        matched_selector = None
        for selector in card_selectors:
            try:
                page.wait_for_selector(selector, timeout=6000)
                if page.locator(selector).count() > 0:
                    matched_selector = selector
                    break
            except Exception:
                continue

        _scroll_for_lazy_cards(page)

        if matched_selector:
            cards = page.locator(matched_selector)
            total = cards.count()
            print(f"[AbhiBus] Found {total} candidate cards using '{matched_selector}'")
            for idx in range(total):
                card = cards.nth(idx)
                operator = _first_text(
                    card,
                    [".operator-name", "[data-testid='operator-name']", "h5", ".travel-name"],
                )
                bus_type_raw = _first_text(
                    card,
                    [".bus-type", "[data-testid='bus-type']", ".sub-text"],
                )
                departs_raw = _first_text(
                    card,
                    [".departure-time", "[data-testid='departure-time']", ".dp-time"],
                )
                arrives_raw = _first_text(
                    card,
                    [".arrival-time", "[data-testid='arrival-time']", ".bp-time"],
                )
                duration = _first_text(
                    card,
                    [".duration", "[data-testid='duration']", ".travel-time"],
                )
                price_raw = _first_text(
                    card,
                    [".fare", "[data-testid='fare']", ".seat-fare", "strong:has-text('₹')"],
                )
                seats_raw = _first_text(
                    card,
                    [".seats-left", "[data-testid='seats-left']", ":text-matches('seat', 'i')"],
                )

                if not operator:
                    continue

                records.append(
                    {
                        "operator": operator,
                        "bus_type": normalize_bus_type(bus_type_raw),
                        "departs": normalize_time(departs_raw) or "00:00",
                        "arrives": normalize_time(arrives_raw) or "00:00",
                        "duration": duration or "N/A",
                        "price_inr": parse_price(price_raw),
                        "seats_left": parse_seats(seats_raw),
                        "boarding_point": f"{origin} Bus Stand",
                        "search_url": url,
                        "source_platform": "AbhiBus",
                    }
                )
        else:
            print("[AbhiBus] No known bus card selectors matched.")

        if len(records) < 3:
            save_debug_artifacts(page, debug_dir, "abhibus", origin, destination, "low_results")

    except Exception as exc:
        print(f"[AbhiBus] Error scraping {url}: {exc}")
        save_debug_artifacts(page, debug_dir, "abhibus", origin, destination, "error")

    return records


def scrape_redbus(
    page: Any,
    origin: str,
    destination: str,
    travel_date: str,
    debug_dir: Path,
    timeout_ms: int,
) -> list[dict[str, Any]]:
    url = build_redbus_url(origin, destination, travel_date)
    print(f"[redBus] Opening: {url}")
    records: list[dict[str, Any]] = []

    try:
        page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
        _polite_delay(2.0, 3.5)
        save_debug_artifacts(page, debug_dir, "redbus", origin, destination, "open")

        card_selectors = [
            "li.row-sec",
            ".bus-item",
            "[class*='tupleWrapper']",
            "div[data-id]",
        ]
        matched_selector = None
        for selector in card_selectors:
            try:
                page.wait_for_selector(selector, timeout=6000)
                if page.locator(selector).count() > 0:
                    matched_selector = selector
                    break
            except Exception:
                continue

        _scroll_for_lazy_cards(page)

        if matched_selector:
            cards = page.locator(matched_selector)
            total = cards.count()
            print(f"[redBus] Found {total} candidate cards using '{matched_selector}'")
            for idx in range(total):
                card = cards.nth(idx)
                operator = _first_text(
                    card,
                    [".travels", "[class*='travelsName']", "div.travels.lh-24"],
                )
                bus_type_raw = _first_text(
                    card,
                    [".bus-type", "[class*='busType']", "div.bus-type"],
                )
                departs_raw = _first_text(
                    card,
                    [".dp-time", "[class*='dpTime']", "div.dp-time"],
                )
                arrives_raw = _first_text(
                    card,
                    [".bp-time", "[class*='bpTime']", "div.bp-time"],
                )
                duration = _first_text(
                    card,
                    [".dur", "[class*='duration']", "div.dur"],
                )
                price_raw = _first_text(
                    card,
                    [".fare span", ".fare", "[class*='fare']", "span.f-19"],
                )
                seats_raw = _first_text(
                    card,
                    [".seat-left", "[class*='seatLeft']", ":text-matches('Seat', 'i')"],
                )

                if not operator:
                    continue

                records.append(
                    {
                        "operator": operator,
                        "bus_type": normalize_bus_type(bus_type_raw),
                        "departs": normalize_time(departs_raw) or "00:00",
                        "arrives": normalize_time(arrives_raw) or "00:00",
                        "duration": duration or "N/A",
                        "price_inr": parse_price(price_raw),
                        "seats_left": parse_seats(seats_raw),
                        "boarding_point": f"{origin} Bus Stand",
                        "search_url": url,
                        "source_platform": "redBus",
                    }
                )
        else:
            print("[redBus] No known bus card selectors matched.")

        if len(records) < 3:
            save_debug_artifacts(page, debug_dir, "redbus", origin, destination, "low_results")

    except Exception as exc:
        print(f"[redBus] Error scraping {url}: {exc}")
        save_debug_artifacts(page, debug_dir, "redbus", origin, destination, "error")

    return records


def normalize_and_merge(
    raw_records: list[dict[str, Any]],
    origin: str,
    destination: str,
    travel_date: str,
) -> list[dict[str, Any]]:
    seen: set[tuple[str, str, str, int | None]] = set()
    normalized: list[BusRecord] = []

    for idx, item in enumerate(raw_records, start=1):
        operator = str(item.get("operator") or "").strip()
        if not operator:
            continue
        departs = str(item.get("departs") or "00:00")
        price_inr = item.get("price_inr")
        platform = str(item.get("source_platform") or "Unknown")
        dedup_key = (platform.lower(), operator.lower(), departs, price_inr)
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        prefix = "AB" if platform.lower() == "abhibus" else "RB"
        normalized.append(
            BusRecord(
                id=f"{prefix}{idx:04d}",
                operator=operator,
                origin=origin.strip(),
                destination=destination.strip(),
                date=travel_date,
                departs=departs,
                arrives=str(item.get("arrives") or "00:00"),
                duration=str(item.get("duration") or "N/A"),
                bus_type=str(item.get("bus_type") or "AC seater"),
                price_inr=price_inr,
                seats_left=item.get("seats_left"),
                boarding_point=str(item.get("boarding_point") or f"{origin} Bus Stand"),
                search_url=str(item.get("search_url") or ""),
                source_platform=platform,
            )
        )

    normalized.sort(
        key=lambda rec: (rec.price_inr is None, rec.price_inr if rec.price_inr is not None else 0)
    )
    return [asdict(rec) for rec in normalized]


def run_scraper(
    origin: str,
    destination: str,
    travel_date: str,
    output_path: Path,
    debug_dir: Path,
    headless: bool = True,
    timeout_ms: int = 30000,
) -> list[dict[str, Any]]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Playwright is not installed. Run:\n"
            "  pip install playwright\n"
            "  playwright install chromium"
        ) from exc

    all_raw: list[dict[str, Any]] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        context = browser.new_context(
            viewport={"width": 1366, "height": 768},
            user_agent=USER_AGENT,
            locale="en-IN",
            timezone_id="Asia/Kolkata",
        )
        page = context.new_page()

        abhibus_records = scrape_abhibus(
            page, origin, destination, travel_date, debug_dir, timeout_ms
        )
        all_raw.extend(abhibus_records)

        _polite_delay(2.0, 4.0)

        redbus_records = scrape_redbus(
            page, origin, destination, travel_date, debug_dir, timeout_ms
        )
        all_raw.extend(redbus_records)

        context.close()
        browser.close()

    merged = normalize_and_merge(all_raw, origin, destination, travel_date)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(merged, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n--- Scrape Summary ---")
    print(f"Route: {origin} -> {destination} ({travel_date})")
    print(f"AbhiBus extracted: {len(abhibus_records)}")
    print(f"redBus extracted:  {len(redbus_records)}")
    print(f"Total saved:       {len(merged)}")
    print(f"Output file:       {output_path}")
    print(f"Debug artifacts:   {debug_dir}")
    return merged


def parse_args() -> argparse.Namespace:
    default_date = (date.today() + timedelta(days=1)).isoformat()
    parser = argparse.ArgumentParser(
        description="Scrape public bus listings from AbhiBus and redBus into Safar AI JSON format."
    )
    parser.add_argument("--origin", default="Bhopal", help="Origin city name (default: Bhopal)")
    parser.add_argument(
        "--destination", default="Indore", help="Destination city name (default: Indore)"
    )
    parser.add_argument(
        "--date",
        default=default_date,
        help=f"Travel date in YYYY-MM-DD format (default: {default_date})",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help=f"Output JSON file path (default: {DEFAULT_OUTPUT_PATH})",
    )
    parser.add_argument(
        "--debug-dir",
        type=Path,
        default=DEFAULT_DEBUG_DIR,
        help=f"Debug HTML/screenshot directory (default: {DEFAULT_DEBUG_DIR})",
    )
    parser.add_argument(
        "--headed",
        action="store_true",
        help="Run browser in visible (headed) mode instead of headless.",
    )
    parser.add_argument(
        "--timeout-ms",
        type=int,
        default=30000,
        help="Navigation timeout per page in milliseconds (default: 30000).",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_scraper(
        origin=args.origin,
        destination=args.destination,
        travel_date=args.date,
        output_path=args.output,
        debug_dir=args.debug_dir,
        headless=not args.headed,
        timeout_ms=args.timeout_ms,
    )
