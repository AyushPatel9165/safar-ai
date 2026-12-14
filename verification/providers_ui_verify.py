import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from playwright.sync_api import Page, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_DIR = ROOT / "verification"
BASE_URL = "http://localhost:3000"


def chat_input(page: Page):
    for selector in (
        'textarea[placeholder*="Ask Safar AI"]',
        'input[placeholder*="Ask Safar AI"]',
        '[aria-label*="Ask Safar AI"]',
    ):
        locator = page.locator(selector).first
        if locator.count():
            return locator
    return page.locator("textarea").first


def send_message(page: Page, message: str) -> dict:
    locator = chat_input(page)
    with page.expect_response(
        lambda response: response.url.endswith("/chat")
        and response.request.method == "POST",
        timeout=60000,
    ) as response_info:
        locator.fill(message)
        locator.press("Enter")

    response = response_info.value
    if response.status != 200:
        raise AssertionError(f"Chat request failed: {response.status} {response.url}")
    payload = response.json()
    answer = payload["answer"]
    panel = page.get_by_role("region", name="Safar AI Assistant")
    panel.get_by_text(answer, exact=True).last.wait_for(timeout=30000)
    card = panel.locator('section[aria-label="Official travel provider links"]')
    return {
        "message": message,
        "answer": answer,
        "travel_search": payload["travel_search"],
        "rendered_card_text": card.last.inner_text() if card.count() else "",
    }


def start_chat(page: Page) -> None:
    page.goto(BASE_URL, wait_until="networkidle", timeout=60000)
    page.get_by_role("button", name="Toggle Safar AI Assistant").click()
    chat_input(page).wait_for(timeout=30000)


def run_scenario(browser, messages: list[str], screenshot_name: str) -> dict:
    context = browser.new_context(viewport={"width": 1440, "height": 1100})
    page = context.new_page()
    start_chat(page)
    result = {}
    for message in messages:
        result = send_message(page, message)
    result["screenshot"] = screenshot_name
    page.screenshot(path=str(EVIDENCE_DIR / screenshot_name), full_page=True)
    context.close()
    return result


def provider_ids(result: dict) -> list[str]:
    return [provider["provider"] for provider in result["travel_search"]["providers"]]


def main() -> None:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    today_ist = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    tomorrow = (today_ist + timedelta(days=1)).isoformat()
    future_label = (today_ist + timedelta(days=7)).strftime("%d %b %Y")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)

        mode_ask = run_scenario(
            browser,
            ["Indore se Mumbai jana hai"],
            "ui_intent_mode_ask.png",
        )
        assert mode_ask["travel_search"]["status"] == "choose_mode"
        assert "Bus ya train?" in mode_ask["answer"]

        both = run_scenario(
            browser,
            [f"Bhopal se Indore jana hai {future_label}", "dono dikhao"],
            "ui_intent_both.png",
        )
        assert provider_ids(both) == ["abhibus", "redbus", "irctc"]
        assert both["rendered_card_text"].count("auto-filled hain") == 1
        assert all(
            label in both["rendered_card_text"]
            for label in ("AbhiBus", "redBus", "IRCTC")
        )

        slash_date = run_scenario(
            browser,
            ["Indore se Mumbai train 14/12/2026"],
            "ui_intent_slash_date.png",
        )
        assert slash_date["travel_search"]["date"] == "2026-12-14"
        assert provider_ids(slash_date) == ["irctc"]

        relative_date = run_scenario(
            browser,
            ["Indore se Mumbai train kl"],
            "ui_intent_kl_date.png",
        )
        assert relative_date["travel_search"]["date"] == tomorrow
        assert provider_ids(relative_date) == ["irctc"]

        verified_bus = run_scenario(
            browser,
            [f"Bhopal se Indore bus {future_label} redBus"],
            "ui_intent_prefilled_redbus.png",
        )
        assert provider_ids(verified_bus) == ["redbus"]
        assert verified_bus["travel_search"]["providers"][0]["prefilled"]
        assert "auto-filled hain" in verified_bus["travel_search"]["providers"][0]["note"]

        unverified_bus = run_scenario(
            browser,
            ["Indore se Mumbai bus 12 Dec 2026 AbhiBus"],
            "ui_intent_manual_abhibus.png",
        )
        assert provider_ids(unverified_bus) == ["abhibus"]
        assert not unverified_bus["travel_search"]["providers"][0]["prefilled"]
        assert "details manually bharni hongi" in unverified_bus["travel_search"]["providers"][0]["note"]

        unverified_bus_group = run_scenario(
            browser,
            ["Indore se Mumbai bus 12 Dec 2026"],
            "ui_intent_manual_bus_group.png",
        )
        assert provider_ids(unverified_bus_group) == ["abhibus", "redbus"]
        manual_note = (
            "Verified pre-filled links Bhopal → Indore ke liye future travel dates par available hain"
        )
        assert unverified_bus_group["rendered_card_text"].count(manual_note) == 1

        followup_route = run_scenario(
            browser,
            [
                "Mumbai se Indore jana hai cal ke liye ticket batao",
                "bus se jana hai",
            ],
            "ui_intent_mode_followup_route.png",
        )
        assert "Mumbai → Indore" in followup_route["rendered_card_text"]
        assert "Bus → Jana Hai" not in followup_route["rendered_card_text"]

        browser.close()

    results = {
        "mode_ask": mode_ask,
        "both": both,
        "slash_date": slash_date,
        "relative_date": relative_date,
        "verified_bus": verified_bus,
        "unverified_bus": unverified_bus,
        "unverified_bus_group": unverified_bus_group,
        "followup_route": followup_route,
    }
    output = EVIDENCE_DIR / "providers_ui_verify.json"
    output.write_text(
        json.dumps(results, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(results, indent=2, ensure_ascii=True))
    print(f"Evidence JSON: {output}")


if __name__ == "__main__":
    main()
