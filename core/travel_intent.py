"""Small deterministic parser and session flow for bus/train chat searches."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from core.deep_links import CITY_DEEP_LINK_MAP, build_provider_search_links, get_iata_code

_SHORT_ROUTE_CODE_ALIASES = {
    "mysore": "MYQ",
    "mysuru": "MYQ",
    "agra": "AGR",
}

SHORT_ROUTES_WITHOUT_DIRECT_FLIGHTS: frozenset[tuple[str, str]] = frozenset(
    pair
    for a, b in (
        ("BHO", "IDR"),
        ("DEL", "JAI"),
        ("BOM", "PNQ"),
        ("BLR", "MYQ"),
        ("DEL", "AGR"),
        ("MAA", "BLR"),
    )
    for pair in ((a, b), (b, a))
)


def _is_short_route_without_direct_flight(origin: str | None, destination: str | None) -> bool:
    if not origin or not destination:
        return False
    orig_code = get_iata_code(origin) or _SHORT_ROUTE_CODE_ALIASES.get(origin.strip().casefold())
    dest_code = get_iata_code(destination) or _SHORT_ROUTE_CODE_ALIASES.get(destination.strip().casefold())
    if not orig_code or not dest_code:
        return False
    return (orig_code, dest_code) in SHORT_ROUTES_WITHOUT_DIRECT_FLIGHTS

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

    numeric_match = re.search(
        r"\b(\d{1,2})[\s./-]+(\d{1,2})[\s./-]+(\d{2}|\d{4})\b", text
    )
    if numeric_match:
        day_number, month_number, year_number = numeric_match.groups()
        year = int(year_number)
        if len(year_number) == 2:
            year += 2000
        try:
            return date(year, int(month_number), int(day_number)).isoformat()
        except ValueError:
            return None

    compact_match = re.search(r"(?<!\d)(\d{2})(\d{2})(\d{4}|\d{2})(?!\d)", text)
    if compact_match:
        day_number, month_number, year_number = compact_match.groups()
        year = int(year_number)
        if len(year_number) == 2:
            year += 2000
        try:
            return date(year, int(month_number), int(day_number)).isoformat()
        except ValueError:
            return None

    lowered = text.casefold()
    if re.search(r"\b(day after tomorrow|parso|parson|pso|narson)\b", lowered):
        return (today + timedelta(days=2)).isoformat()
    if re.search(r"\b(tomorrow|tmrw|kal|cal|kl|kall)\b", lowered):
        return (today + timedelta(days=1)).isoformat()
    if re.search(r"\b(today|aaj|aj)\b", lowered):
        return today.isoformat()

    for weekday_index, name in enumerate(
        ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    ):
        if re.search(rf"\b{name}\b", lowered):
            days_ahead = (weekday_index - today.weekday()) % 7 or 7
            return (today + timedelta(days=days_ahead)).isoformat()

    month_pattern = "|".join(sorted(MONTHS, key=len, reverse=True))
    day_first = re.search(
        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?[\s./-]*({month_pattern})(?:[\s,./-]+(20\d{{2}}))?\b",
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


def _day_only_from_message(text: str) -> int | None:
    numbers = re.findall(r"(?<!\d)\d{1,2}(?!\d)", text)
    if len(numbers) != 1:
        return None
    day_number = int(numbers[0])
    return day_number if 1 <= day_number <= 31 else None


def _parse_day_with_month_context(day_number: int, context_date: str) -> str | None:
    try:
        previous_date = date.fromisoformat(context_date)
        parsed = date(previous_date.year, previous_date.month, day_number)
    except ValueError:
        return None
    return parsed.isoformat()


def _month_context_from_message(text: str, today: date) -> dict[str, int] | None:
    lowered = text.casefold()
    month_pattern = "|".join(sorted(MONTHS, key=len, reverse=True))
    match = re.search(
        rf"\b({month_pattern})\b(?:[\s,./-]+(20\d{{2}}))?", lowered
    )
    if not match:
        return None
    month_name, year_text = match.groups()
    year = int(year_text) if year_text else today.year
    month = MONTHS[month_name]
    if not year_text and month < today.month:
        year += 1
    return {"month": month, "year": year}


def _parse_day_with_stored_month(
    day_number: int, month_context: dict[str, int]
) -> str | None:
    try:
        return date(
            month_context["year"], month_context["month"], day_number
        ).isoformat()
    except ValueError:
        return None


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


def _free_form_route_from_message(text: str) -> list[tuple[int, str]]:
    if not re.search(
        r"\b(bus|busse|buses|train|trainse|trains|rail|irctc|ticket|tickets|"
        r"journey|travel|trip|safar|jana|jaana|flight|hotel|car|cab)\b",
        text,
        re.IGNORECASE,
    ):
        return []

    month_pattern = "|".join(sorted(MONTHS, key=len, reverse=True))
    end_marker = (
        r"(?:bus|busse|buses|train|trainse|trains|rail|railway|railways|irctc|"
        r"flight|flights|hotel|hotels|car|cars|cab|cabs|taxi|taxis|"
        r"ticket|tickets|journey|travel|trip|safar|jana|jaana|"
        r"today|aaj|aj|tomorrow|tmrw|kal|cal|kl|kall|parso|parson|pso|"
        + month_pattern
        + r"|\d{1,2}|20\d{2}-\d{2}-\d{2})"
    )
    patterns = (
        re.compile(
            rf"(?P<origin>[A-Za-z][A-Za-z .'-]*?)\s+se\s+"
            rf"(?P<destination>[A-Za-z][A-Za-z .'-]*?)"
            rf"(?=\s+{end_marker}\b|$)",
            re.IGNORECASE,
        ),
        re.compile(
            rf"\bfrom\s+(?P<origin>[A-Za-z][A-Za-z .'-]*?)\s+to\s+"
            rf"(?P<destination>[A-Za-z][A-Za-z .'-]*?)"
            rf"(?=\s+{end_marker}\b|$)",
            re.IGNORECASE,
        ),
    )
    for pattern in patterns:
        match = pattern.search(text)
        if not match:
            continue
        origin = re.sub(
            r"^(?:(?:please|mujhe|find|search|show|book|ticket|tickets|"
            r"route|trip|travel|safar)\s+)+",
            "",
            match.group("origin").strip(),
            flags=re.IGNORECASE,
        ).strip(" ,.-")
        destination = match.group("destination").strip(" ,.-")
        if not origin or not destination:
            continue
        return [
            (match.start("origin"), origin.title()),
            (match.start("destination"), destination.title()),
        ]
    return []


def _is_mode_only_followup(text: str) -> bool:
    return bool(
        re.fullmatch(
            r"\s*(?:bus|busse|buses|train|trainse|trains|rail|flight|flights)"
            r"(?:\s+se)?(?:\s+(?:jana|jaana)\s+hai)?[.!?]*\s*",
            text,
            re.IGNORECASE,
        )
    )


def _provider_from_message(text: str) -> str | None:
    if re.search(r"\bindigo\b", text, re.IGNORECASE):
        return "indigo"
    if re.search(r"\bgoogle\s*flights\b", text, re.IGNORECASE):
        return "google_flights"
    if re.search(r"\bir\s*ctc\b", text, re.IGNORECASE):
        return "irctc"
    if re.search(r"\babhi\s*bus\b", text, re.IGNORECASE):
        return "abhibus"
    if re.search(r"\bred\s*bus\b", text, re.IGNORECASE):
        return "redbus"
    return None


def _mode_from_message(text: str) -> str | None:
    if re.search(
        r"\b(flight|flights|airplane|indigo|air\s*india|vistara|spicejet|akasa)\b",
        text,
        re.IGNORECASE,
    ):
        return "flights"
    if re.search(
        r"\b(train|trainse|trains|rail|railway|railways|irctc)\b",
        text,
        re.IGNORECASE,
    ):
        return "trains"
    if re.search(r"\b(bus|busse|buses)\b", text, re.IGNORECASE):
        return "buses"
    return None


def _unsupported_mode_from_message(text: str) -> str | None:
    if re.search(r"\b(hotel|hotels)\b", text, re.IGNORECASE):
        return "hotels"
    if re.search(r"\b(car|cars|cab|cabs|taxi|taxis)\b", text, re.IGNORECASE):
        return "cars"
    return None


def update_travel_request(
    existing: dict[str, Any] | None,
    message: str,
    today: date | None = None,
) -> dict[str, Any] | None:
    """Merge a user turn into the active bus/train trip, preserving known details."""
    today = today or datetime.now(ZoneInfo("Asia/Kolkata")).date()
    mode = _mode_from_message(message)
    mode_only_followup = _is_mode_only_followup(message)
    cities = _cities_in_message(message)
    provider = _provider_from_message(message)
    unsupported_mode = _unsupported_mode_from_message(message)
    provider_mode = (
        "trains"
        if provider == "irctc"
        else "flights"
        if provider in {"google_flights", "indigo"}
        else "buses"
        if provider
        else None
    )
    mentions_buses = bool(re.search(r"\b(bus|busse|buses)\b", message, re.IGNORECASE))
    mentions_trains = bool(
        re.search(
            r"\b(train|trainse|trains|rail|railway|railways|irctc)\b",
            message,
            re.IGNORECASE,
        )
    )
    mentions_flights = bool(
        re.search(
            r"\b(flight|flights|airplane|indigo|air\s*india|vistara|spicejet|akasa)\b",
            message,
            re.IGNORECASE,
        )
    )
    provider_mismatch = bool(
        provider
        and provider_mode
        and (
            (mentions_buses and mentions_trains)
            or (mentions_flights and (mentions_buses or mentions_trains))
            or (mode and mode != provider_mode)
        )
    )
    travel_date = _parse_date_from_message(message, today)
    if len(cities) < 2 and not mode_only_followup:
        free_form_cities = _free_form_route_from_message(message)
        if len(free_form_cities) == 2:
            cities = free_form_cities
    day_only = _day_only_from_message(message) if travel_date is None else None
    if day_only is not None and existing:
        if existing.get("date"):
            travel_date = _parse_day_with_month_context(day_only, existing["date"])
        elif existing.get("date_month_context"):
            travel_date = _parse_day_with_stored_month(
                day_only, existing["date_month_context"]
            )
        if travel_date:
            day_only = None
    month_context = _month_context_from_message(message, today)
    asks_for_both = bool(re.search(r"\b(dono|both|sab|all)\b", message, re.IGNORECASE))
    asks_for_all = bool(re.search(r"\b(sab|all)\b", message, re.IGNORECASE))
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
        or unsupported_mode
        or mode
        or asks_for_both
        or re.search(r"\b(trip|travel|journey|safar|route)\b", message, re.IGNORECASE)
        or (has_route_phrase and len(cities) > 0)
    )
    if existing is None and not has_trip_context:
        return None
    if existing is not None and not has_trip_context and not (
        travel_date
        or cities
        or day_only is not None
        or month_context
        or asks_for_both
    ):
        return existing

    updated = {
        "origin": None,
        "destination": None,
        "date": None,
        "mode": None,
        "provider": None,
        "unsupported_mode": None,
        "provider_mismatch": None,
        "date_source": None,
        "both_modes": False,
        "date_needs_month": None,
        "date_month_context": None,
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
        updated["date_source"] = "user_input"
        updated["date_needs_month"] = None
        parsed_date = date.fromisoformat(travel_date)
        updated["date_month_context"] = {
            "month": parsed_date.month,
            "year": parsed_date.year,
        }
    elif existing and existing.get("date"):
        updated["date_source"] = "session_retained"
    elif month_context:
        updated["date_month_context"] = month_context
    if day_only is not None:
        updated["date_needs_month"] = day_only
    if mode:
        updated["mode"] = mode
        updated["unsupported_mode"] = None
        updated["provider_mismatch"] = None
        updated["both_modes"] = False
    if provider and not provider_mismatch:
        updated["provider"] = provider
        updated["mode"] = provider_mode
        updated["unsupported_mode"] = None
        updated["provider_mismatch"] = None
        updated["both_modes"] = False
    if provider_mismatch:
        updated["provider"] = None
        updated["provider_mismatch"] = {
            "provider": provider,
            "mode": mode,
        }
    if asks_for_both and not mode and not (existing and existing.get("mode")):
        updated["both_modes"] = True
        if asks_for_all:
            updated["all_modes"] = True
    elif existing and existing.get("all_modes") and not mode:
        updated["all_modes"] = True
    if unsupported_mode:
        updated["mode"] = None
        updated["provider"] = None
        updated["unsupported_mode"] = unsupported_mode
        updated["provider_mismatch"] = None
        updated["both_modes"] = False
        updated["all_modes"] = False
    if language:
        updated["language"] = language
    if provider_mismatch:
        updated["provider"] = None
    elif updated["mode"] == "trains":
        updated["provider"] = "irctc"
    elif updated["mode"] == "flights":
        if provider == "indigo" or updated["provider"] == "indigo":
            updated["provider"] = "indigo"
        else:
            updated["provider"] = "google_flights"
    elif updated["provider"] in {"irctc", "google_flights", "indigo"}:
        updated["provider"] = None

    return updated


def build_travel_search_response(request: dict[str, Any]) -> dict[str, Any]:
    mode = request.get("mode")
    provider = request.get("provider")
    unsupported_mode = request.get("unsupported_mode")
    provider_mismatch = request.get("provider_mismatch")
    both_modes = bool(request.get("both_modes")) and not mode
    missing = [
        key
        for key in ("origin", "destination", "date")
        if not request.get(key)
    ]
    if not mode and not both_modes:
        missing.append("mode")
    if unsupported_mode:
        status = "unsupported_mode"
    elif provider_mismatch:
        status = "choose_mode"
    elif request.get("date_needs_month") is not None and missing == ["date"]:
        status = "need_month"
    elif both_modes and missing:
        status = "choose_mode_both"
    elif both_modes:
        status = "ready"
    elif not mode:
        status = "choose_mode"
    elif mode == "buses" and not provider and not missing:
        status = "choose_provider"
    elif missing:
        status = "needs_details"
    else:
        status = "ready"

    links: list[dict[str, Any]] = []
    providers_group: list[dict[str, Any]] = []
    if (
        not unsupported_mode
        and not provider_mismatch
        and both_modes
        and request.get("origin")
        and request.get("destination")
    ):
        group_modes = ("buses", "trains", "flights") if request.get("all_modes") else ("buses", "trains")
        for group_mode in group_modes:
            if request.get("date"):
                group_links = build_provider_search_links(
                    request["origin"],
                    request["destination"],
                    request["date"],
                    group_mode,
                )
            else:
                group_links = build_provider_search_links(
                    "Unknown origin",
                    "Unknown destination",
                    datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat(),
                    group_mode,
                )
                route_text = " → ".join(
                    (request["origin"], request["destination"])
                )
                for link in group_links:
                    link["copy_text"] = route_text
            providers_group.append({"mode": group_mode, "providers": group_links})
            links.extend(group_links)
    elif not missing and not unsupported_mode and not provider_mismatch:
        links = build_provider_search_links(
            request["origin"], request["destination"], request["date"], mode
        )
        if provider:
            links = [link for link in links if link["provider"] == provider]
        if links:
            providers_group.append({"mode": mode, "providers": links})

    today_ist = datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()
    is_bhopal_indore = (
        str(request.get("origin", "")).strip().casefold() == "bhopal"
        and str(request.get("destination", "")).strip().casefold() == "indore"
    )
    req_date = str(request.get("date") or "")
    is_future_or_today = bool(req_date) and req_date >= today_ist
    verified_bus_link_scope = is_bhopal_indore and is_future_or_today
    for link in links:
        if link["provider"] == "indigo":
            link["prefilled"] = False
            link["url"] = "https://www.goindigo.in/"
            link["note"] = (
                "Is exact route/date ke liye verified pre-filled link available nahi hai. "
                "Official IndiGo page khulega aur details manually bharni hongi."
            )
            continue
        if link["provider"] == "google_flights":
            if req_date and not is_future_or_today:
                link["prefilled"] = False
                link["url"] = "https://www.google.com/travel/flights"
                link["note"] = (
                    "Pichhli date hai. Official page pe aaj ya future date select karein."
                )
            continue
        if link["provider"] == "irctc":
            link["prefilled"] = False
        elif not verified_bus_link_scope:
            link["prefilled"] = False
            link["url"] = (
                "https://www.abhibus.com/"
                if link["provider"] == "abhibus"
                else "https://www.redbus.in/"
            )
        if not link["prefilled"]:
            if link["provider"] == "irctc":
                link["note"] = (
                    "Is exact route/date ke liye verified pre-filled link available nahi hai. "
                    "Official provider page khulega aur details manually bharni hongi."
                )
            elif is_bhopal_indore and req_date and not is_future_or_today:
                link["note"] = (
                    "Pichhli date hai. Official page pe aaj ya future date select karein."
                )
            else:
                link["note"] = (
                    "Verified pre-filled links Bhopal → Indore ke liye future travel dates par "
                    "available hain. Past date ya baaki routes par official page khulega aur "
                    "details manually bharni hongi."
                )

    hinglish = request.get("language") == "hinglish"
    if provider_mismatch:
        mismatch = provider_mismatch
        provider_label = {
            "abhibus": "AbhiBus",
            "redbus": "redBus",
            "irctc": "IRCTC",
            "google_flights": "Google Flights",
            "indigo": "IndiGo",
        }[mismatch["provider"]]
        provider_mode_label = (
            "train"
            if mismatch["provider"] == "irctc"
            else "flight"
            if mismatch["provider"] in {"google_flights", "indigo"}
            else "bus"
        )
        answer = (
            f"{provider_label} {provider_mode_label} ke liye hai, "
            "lekin aapne doosra mode bola. Flight, bus ya train?"
        )
    elif status == "choose_mode":
        answer = (
            "Bus ya train? Aap dono ke liye alag providers dikhata hun."
            if hinglish
            else "Would you like a bus or train? I can show the providers for either."
        )
    elif status == "choose_mode_both":
        if missing == ["date"]:
            answer = "Dono ke liye alag results hain. Kaunsi date?"
        else:
            answer = (
                "Dono ke liye alag results hain. Please batayein: "
                + ", ".join(missing)
                + "."
            )
    elif status == "need_month":
        answer = (
            f"{request['date_needs_month']} kis mahine ki? "
            "(e.g. 13 December 2026)"
        )
    elif status == "unsupported_mode":
        if unsupported_mode == "hotels":
            answer = (
                "Hotel search coming soon. Filhaal bus, train, ya flight search kar sakte hain."
            )
        else:
            unsupported_label = {
                "cars": "car",
            }[unsupported_mode]
            answer = (
                f"Abhi main flight, bus ya train tickets dhoondh sakta hun; "
                f"{unsupported_label} search supported nahi hai."
                if hinglish
                else f"I can currently search flight, bus or train tickets; "
                f"{unsupported_label} search is not supported."
            )
    elif status == "choose_provider":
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
                else "Is exact route/date ke liye verified pre-filled link available nahi hai. Official provider page khulega aur details manually bharni hongi."
            )
        else:
            answer = (
                "Here is your trip summary. The route and date are pre-filled on the provider page."
                if prefilled
                else "No verified pre-filled link is available for this exact route/date. The official provider page will open and you'll need to enter the details manually."
            )

    date_text = request.get("date")
    if request.get("date_source") == "session_retained" and date_text:
        retained_date = date.fromisoformat(date_text).strftime("%d %b %Y")
        answer += (
            f" Pichhli session ki date use kar raha hun: {retained_date}. "
            "Change karni ho to nayi date bhejo."
            if hinglish
            else f" Using the previous session date: {retained_date}. "
            "Send a new date to change it."
        )
    if (
        mode == "flights"
        and status == "ready"
        and _is_short_route_without_direct_flight(
            request.get("origin"), request.get("destination")
        )
    ):
        warning_prefix = (
            f"Note: {request['origin']} → {request['destination']} ke beech direct flight nahi hai. "
            "Connections (typically via Delhi/Mumbai) 8-10 ghante aur ₹10,000+ lagte hain. "
            "Bus (~4 hr, ₹500) ya train (~3 hr, ₹400) better options hain. Phir bhi flight check karna ho to:"
        )
        answer = f"{warning_prefix}\n\n{answer}"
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
            "date_source": request.get("date_source"),
            "missing_fields": missing,
            "providers": links,
            "providers_group": providers_group,
            "copy_text": copy_text,
        },
    }
