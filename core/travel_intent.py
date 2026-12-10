"""Small deterministic parser and session flow for bus/train chat searches."""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from core.deep_links import CITY_DEEP_LINK_MAP, build_provider_search_links

MONTHS = {
    name.casefold(): number
    for number, names in enumerate(
        (
            ("jan", "january"),
            ("feb", "february"),
            ("mar", "march"),
            ("apr", "april"),
            ("may",),
            ("jun", "june"),
            ("jul", "july"),
            ("aug", "august"),
            ("sep", "sept", "september"),
            ("oct", "october"),
            ("nov", "november"),
            ("dec", "december"),
        ),
        start=1,
    )
    for name in names
}

CITY_ALIASES = {
    "bengaluru": "bangalore",
    "bombay": "mumbai",
    "new delhi": "delhi",
}


def _parse_date_from_message(text: str, today: date) -> str | None:
    iso_match = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", text)
    if iso_match:
        try:
            return date.fromisoformat(iso_match.group(1)).isoformat()
        except ValueError:
            return None

    lowered = text.casefold()
    if re.search(r"\b(day after tomorrow|parson|narson)\b", lowered):
        return (today + timedelta(days=2)).isoformat()
    if re.search(r"\b(tomorrow|kal)\b", lowered):
        return (today + timedelta(days=1)).isoformat()

    for weekday_index, name in enumerate(
        ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    ):
        if re.search(rf"\b{name}\b", lowered):
            days_ahead = (weekday_index - today.weekday()) % 7 or 7
            return (today + timedelta(days=days_ahead)).isoformat()

    month_pattern = "|".join(sorted(MONTHS, key=len, reverse=True))
    day_first = re.search(
        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?[\s./-]+({month_pattern})(?:[\s,./-]+(20\d{{2}}))?\b",
        lowered,
    )
    month_first = re.search(
        rf"\b({month_pattern})[\s./-]+(\d{{1,2}})(?:st|nd|rd|th)?(?:[\s,./-]+(20\d{{2}}))?\b",
        lowered,
    )
    match = day_first or month_first
    if not match:
        return None
    if match is day_first:
        day_number, month_name, year_text = match.groups()
    else:
        month_name, day_number, year_text = match.groups()
    year = int(year_text) if year_text else today.year
    try:
        parsed = date(year, MONTHS[month_name], int(day_number))
    except ValueError:
        return None
    if not year_text and parsed < today:
        try:
            parsed = parsed.replace(year=year + 1)
        except ValueError:
            return None
    return parsed.isoformat()


def _cities_in_message(text: str) -> list[tuple[int, str]]:
    aliases = {**{key: key for key in CITY_DEEP_LINK_MAP}, **CITY_ALIASES}
    city_names = {
        key: str(CITY_DEEP_LINK_MAP[canonical]["display_name"])
        for key, canonical in aliases.items()
    }
    matches: list[tuple[int, int, str]] = []
    for alias, display_name in city_names.items():
        pattern = r"(?<!\w)" + re.escape(alias).replace(r"\ ", r"\s+") + r"(?!\w)"
        for match in re.finditer(pattern, text, re.IGNORECASE):
            matches.append((match.start(), match.end(), display_name))
    matches.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    selected: list[tuple[int, str]] = []
    last_end = -1
    for start, end, display_name in matches:
        if start >= last_end:
            selected.append((start, display_name))
            last_end = end
    return selected


def _provider_from_message(text: str) -> str | None:
    if re.search(r"\bir\s*ctc\b", text, re.IGNORECASE):
        return "irctc"
    if re.search(r"\babhi\s*bus\b", text, re.IGNORECASE):
        return "abhibus"
    if re.search(r"\bred\s*bus\b", text, re.IGNORECASE):
        return "redbus"
    return None


def _mode_from_message(text: str) -> str | None:
    if re.search(r"\b(train|trains|rail)\b", text, re.IGNORECASE):
        return "trains"
    if re.search(r"\b(bus|buses)\b", text, re.IGNORECASE):
        return "buses"
    return None


def update_travel_request(
    existing: dict[str, Any] | None,
    message: str,
    today: date | None = None,
) -> dict[str, Any] | None:
    """Merge a user turn into the active bus/train trip, preserving known details."""
    today = today or date.today()
    cities = _cities_in_message(message)
    provider = _provider_from_message(message)
    mode = _mode_from_message(message)
    travel_date = _parse_date_from_message(message, today)
    language = (
        "hinglish"
        if re.search(r"\b(se|ko|par|kahan|kaunsa|kaunsi|batao|chahiye|hai)\b", message, re.I)
        else None
    )
    has_route_phrase = bool(
        re.search(r"\b(from|to|se|tak|origin|destination)\b|->|→", message, re.IGNORECASE)
    )
    has_trip_context = bool(
        provider
        or mode
        or re.search(r"\b(trip|travel|journey|safar|route)\b", message, re.IGNORECASE)
        or (has_route_phrase and len(cities) > 0)
    )
    if existing is None and not has_trip_context:
        return None
    if existing is not None and not has_trip_context and not (travel_date or cities):
        return existing

    updated = {
        "origin": None,
        "destination": None,
        "date": None,
        "mode": None,
        "provider": None,
        "language": "english",
        **(existing or {}),
    }

    if len(cities) >= 2:
        updated["origin"], updated["destination"] = cities[0][1], cities[1][1]
    elif len(cities) == 1 and has_route_phrase:
        prefix = message[: cities[0][0]]
        if re.search(r"\b(from|se|origin|starting)\b", prefix, re.IGNORECASE):
            updated["origin"] = cities[0][1]
        elif re.search(r"\b(to|tak|destination)\b", prefix, re.IGNORECASE):
            updated["destination"] = cities[0][1]

    if travel_date:
        updated["date"] = travel_date
    if mode:
        updated["mode"] = mode
    if provider:
        updated["provider"] = provider
        updated["mode"] = "trains" if provider == "irctc" else "buses"
    if language:
        updated["language"] = language
    if updated["mode"] == "trains":
        updated["provider"] = "irctc"
    elif updated["provider"] == "irctc":
        updated["provider"] = None

    return updated


def build_travel_search_response(request: dict[str, Any]) -> dict[str, Any]:
    missing = [
        key
        for key in ("origin", "destination", "date", "mode")
        if not request.get(key)
    ]
    mode = request.get("mode")
    provider = request.get("provider")
    if mode == "buses" and not provider and not missing:
        status = "choose_provider"
    elif missing:
        status = "needs_details"
    else:
        status = "ready"

    links: list[dict[str, Any]] = []
    if not missing:
        links = build_provider_search_links(
            request["origin"], request["destination"], request["date"], mode
        )
        if provider:
            links = [link for link in links if link["provider"] == provider]

    hinglish = request.get("language") == "hinglish"
    if status == "choose_provider":
        answer = (
            "Bus ke liye kaunsa provider chahenge: AbhiBus ya redBus?"
            if hinglish
            else "Which bus provider would you like to use: AbhiBus or redBus?"
        )
    elif status == "needs_details":
        questions = {
            "origin": "kahaan se (origin city)" if hinglish else "origin city",
            "destination": "kahaan tak (destination city)" if hinglish else "destination city",
            "date": "kis date ko" if hinglish else "travel date",
            "mode": "bus ya train" if hinglish else "bus or train",
        }
        missing_labels = [questions[key] for key in missing]
        answer = (
            "Please batayein: " + ", ".join(missing_labels) + "."
            if hinglish
            else "Please tell me the " + ", ".join(missing_labels) + "."
        )
    else:
        prefilled = bool(links) and all(link["prefilled"] for link in links)
        if hinglish:
            answer = (
                "Aapke trip ki summary neeche hai. Route aur date provider page par pre-filled hain."
                if prefilled
                else "Aapke trip ki summary neeche hai. Provider page ke liye pre-filled link verify nahi hua, isliye wahan details bharni pad sakti hain."
            )
        else:
            answer = (
                "Here is your trip summary. The route and date are pre-filled on the provider page."
                if prefilled
                else "Here is your trip summary. The provider page does not have a verified pre-filled search link, so you may need to enter the trip details there."
            )

    date_text = request.get("date")
    copy_text = " → ".join(
        value for value in (request.get("origin"), request.get("destination")) if value
    )
    if date_text:
        copy_date = date.fromisoformat(date_text).strftime("%d-%m-%Y")
        copy_text = f"{copy_text} | {copy_date}"
    if len(links) == 1:
        copy_text = links[0]["copy_text"]

    return {
        "answer": answer,
        "travel_search": {
            "status": status,
            "origin": request.get("origin"),
            "destination": request.get("destination"),
            "date": date_text,
            "mode": mode,
            "provider": provider,
            "missing_fields": missing,
            "providers": links,
            "copy_text": copy_text,
        },
    }
