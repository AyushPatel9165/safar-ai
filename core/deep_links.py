"""Pre-filled deep-link URL builders for AbhiBus, redBus, and IRCTC."""

from __future__ import annotations

import base64
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode

_FLIGHT_CODES_PATH = Path(__file__).resolve().parent.parent / "data" / "flight_city_codes.json"


def _load_flight_city_codes() -> dict[str, str]:
    try:
        raw = json.loads(_FLIGHT_CODES_PATH.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return {str(k).strip().casefold(): str(v).strip().upper() for k, v in raw.items()}
    except (OSError, ValueError):
        pass
    return {
        "bhopal": "BHO",
        "delhi": "DEL",
        "new delhi": "DEL",
        "mumbai": "BOM",
        "bangalore": "BLR",
        "bengaluru": "BLR",
        "indore": "IDR",
        "pune": "PNQ",
        "hyderabad": "HYD",
    }


FLIGHT_CITY_CODES: dict[str, str] = _load_flight_city_codes()

CITY_DEEP_LINK_MAP: dict[str, dict[str, Any]] = {
    "bhopal": {
        "display_name": "Bhopal",
        "abhibus_slug": "Bhopal",
        "abhibus_id": 1434,
        "redbus_slug": "bhopal",
        "redbus_id": 979,
        "irctc_station_code": "BPL",
    },
    "indore": {
        "display_name": "Indore",
        "abhibus_slug": "Indore",
        "abhibus_id": 100,
        "redbus_slug": "indore",
        "redbus_id": 313,
        "irctc_station_code": "INDB",
    },
    "delhi": {
        "display_name": "Delhi",
        "abhibus_slug": "Delhi",
        "abhibus_id": 124,
        "redbus_slug": "delhi",
        "redbus_id": 733,
        "irctc_station_code": "NDLS",
    },
    "mumbai": {
        "display_name": "Mumbai",
        "abhibus_slug": "Mumbai",
        "abhibus_id": 142,
        "redbus_slug": "mumbai",
        "redbus_id": 462,
        "irctc_station_code": "CSMT",
    },
    "bangalore": {
        "display_name": "Bangalore",
        "abhibus_slug": "Bangalore",
        "abhibus_id": 3,
        "redbus_slug": "bangalore",
        "redbus_id": 122,
        "irctc_station_code": "SBC",
    },
    "pune": {
        "display_name": "Pune",
        "abhibus_slug": "Pune",
        "abhibus_id": 4,
        "redbus_slug": "pune",
        "redbus_id": 130,
        "irctc_station_code": "PUNE",
    },
    "jaipur": {
        "display_name": "Jaipur",
        "abhibus_slug": "Jaipur",
        "abhibus_id": 243,
        "redbus_slug": "jaipur",
        "redbus_id": 807,
        "irctc_station_code": "JP",
    },
    "hyderabad": {
        "display_name": "Hyderabad",
        "abhibus_slug": "Hyderabad",
        "abhibus_id": 3,
        "redbus_slug": "hyderabad",
        "redbus_id": 124,
        "irctc_station_code": "SC",
    },
    "lucknow": {
        "display_name": "Lucknow",
        "abhibus_slug": "Lucknow",
        "abhibus_id": None,
        "redbus_slug": "lucknow",
        "redbus_id": 1439,
        "irctc_station_code": "LKO",
    },
    "nagpur": {
        "display_name": "Nagpur",
        "abhibus_slug": "Nagpur",
        "abhibus_id": None,
        "redbus_slug": "nagpur",
        "redbus_id": 624,
        "irctc_station_code": "NGP",
    },
    "rewa": {
        "display_name": "Rewa",
        "abhibus_slug": "Rewa",
        "abhibus_id": None,
        "redbus_slug": "rewa",
        "redbus_id": None,
        "irctc_station_code": "REWA",
    },
    "bilaspur": {
        "display_name": "Bilaspur",
        "abhibus_slug": "Bilaspur",
        "abhibus_id": None,
        "redbus_slug": "bilaspur",
        "redbus_id": None,
        "irctc_station_code": "BSP",
    },
    "itarsi": {
        "display_name": "Itarsi",
        "abhibus_slug": "Itarsi",
        "abhibus_id": None,
        "redbus_slug": "itarsi",
        "redbus_id": None,
        "irctc_station_code": "ET",
    },
    "ujjain": {
        "display_name": "Ujjain",
        "abhibus_slug": "Ujjain",
        "abhibus_id": None,
        "redbus_slug": "ujjain",
        "redbus_id": None,
        "irctc_station_code": "UJN",
    },
    "jabalpur": {
        "display_name": "Jabalpur",
        "abhibus_slug": "Jabalpur",
        "abhibus_id": None,
        "redbus_slug": "jabalpur",
        "redbus_id": None,
        "irctc_station_code": "JBP",
    },
    "gwalior": {
        "display_name": "Gwalior",
        "abhibus_slug": "Gwalior",
        "abhibus_id": None,
        "redbus_slug": "gwalior",
        "redbus_id": None,
        "irctc_station_code": "GWL",
    },
    "kota": {
        "display_name": "Kota",
        "abhibus_slug": "Kota",
        "abhibus_id": None,
        "redbus_slug": "kota",
        "redbus_id": None,
        "irctc_station_code": "KOTA",
    },
    "ahmedabad": {
        "display_name": "Ahmedabad",
        "abhibus_slug": "Ahmedabad",
        "abhibus_id": None,
        "redbus_slug": "ahmedabad",
        "redbus_id": 551,
        "irctc_station_code": "ADI",
    },
    "surat": {
        "display_name": "Surat",
        "abhibus_slug": "Surat",
        "abhibus_id": None,
        "redbus_slug": "surat",
        "redbus_id": None,
        "irctc_station_code": "ST",
    },
    "kolkata": {
        "display_name": "Kolkata",
        "abhibus_slug": "Kolkata",
        "abhibus_id": None,
        "redbus_slug": "kolkata",
        "redbus_id": 747,
        "irctc_station_code": "HWH",
    },
    "chennai": {
        "display_name": "Chennai",
        "abhibus_slug": "Chennai",
        "abhibus_id": 6,
        "redbus_slug": "chennai",
        "redbus_id": 123,
        "irctc_station_code": "MAS",
    },
    "chandigarh": {
        "display_name": "Chandigarh",
        "abhibus_slug": "Chandigarh",
        "abhibus_id": None,
        "redbus_slug": "chandigarh",
        "redbus_id": None,
        "irctc_station_code": "CDG",
    },
    "raipur": {
        "display_name": "Raipur",
        "abhibus_slug": "Raipur",
        "abhibus_id": None,
        "redbus_slug": "raipur",
        "redbus_id": None,
        "irctc_station_code": "R",
    },
    "satna": {
        "display_name": "Satna",
        "abhibus_slug": "Satna",
        "abhibus_id": None,
        "redbus_slug": "satna",
        "redbus_id": None,
        "irctc_station_code": "STA",
    },
    "katni": {
        "display_name": "Katni",
        "abhibus_slug": "Katni",
        "abhibus_id": None,
        "redbus_slug": "katni",
        "redbus_id": None,
        "irctc_station_code": "KTE",
    },
    "varanasi": {
        "display_name": "Varanasi",
        "abhibus_slug": "Varanasi",
        "abhibus_id": None,
        "redbus_slug": "varanasi",
        "redbus_id": None,
        "irctc_station_code": "BSB",
    },
    "patna": {
        "display_name": "Patna",
        "abhibus_slug": "Patna",
        "abhibus_id": None,
        "redbus_slug": "patna",
        "redbus_id": None,
        "irctc_station_code": "PNBE",
    },
}

ABHIBUS_VERIFIED_ROUTES = {
    ("bhopal", "indore"): ("Bhopal", 1434, "Indore", 100),
}

REDBUS_VERIFIED_ROUTES = {
    ("bhopal", "indore"): ("Bhopal", 979, "Indore", 313),
}


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")


def _parse_date(travel_date: str) -> datetime | None:
    try:
        return datetime.strptime(travel_date.strip(), "%Y-%m-%d")
    except (TypeError, ValueError, AttributeError):
        return None


def _validate_link_inputs(origin: str, destination: str, travel_date: str) -> None:
    if not isinstance(origin, str) or not origin.strip():
        raise ValueError("Origin must be a non-empty city name.")
    if not isinstance(destination, str) or not destination.strip():
        raise ValueError("Destination must be a non-empty city name.")
    if _parse_date(travel_date) is None:
        raise ValueError("Travel date must be a valid YYYY-MM-DD date.")


def _lookup_city(city: str) -> dict[str, Any]:
    cleaned = (city or "").strip()
    entry = CITY_DEEP_LINK_MAP.get(cleaned.lower())
    if entry:
        return entry
    display = cleaned.title() if cleaned else "City"
    return {
        "display_name": display,
        "abhibus_slug": display.replace(" ", "-"),
        "abhibus_id": None,
        "redbus_slug": _slugify(display),
        "redbus_id": None,
        "irctc_station_code": "",
    }


def get_station_code(city: str) -> str:
    return str(_lookup_city(city)["irctc_station_code"])


def build_abhibus_url(origin: str, destination: str, travel_date: str) -> str:
    _validate_link_inputs(origin, destination, travel_date)
    route = ABHIBUS_VERIFIED_ROUTES.get(
        (origin.strip().casefold(), destination.strip().casefold())
    )
    if route is None:
        return "https://www.abhibus.com/"
    parsed_date = _parse_date(travel_date)
    if parsed_date is None:
        raise ValueError("Travel date must be a valid YYYY-MM-DD date.")
    origin_name, origin_id, destination_name, destination_id = route
    return (
        "https://www.abhibus.com/bus_search/"
        f"{quote(origin_name, safe='')}/{origin_id}/"
        f"{quote(destination_name, safe='')}/{destination_id}/"
        f"{parsed_date.strftime('%d-%m-%Y')}/O"
    )


def build_redbus_url(origin: str, destination: str, travel_date: str) -> str:
    _validate_link_inputs(origin, destination, travel_date)
    route = REDBUS_VERIFIED_ROUTES.get(
        (origin.strip().casefold(), destination.strip().casefold())
    )
    if route is None:
        return "https://www.redbus.in/"
    parsed_date = _parse_date(travel_date)
    if parsed_date is None:
        raise ValueError("Travel date must be a valid YYYY-MM-DD date.")
    origin_name, origin_id, destination_name, destination_id = route
    route_slug = f"{_slugify(origin_name)}-to-{_slugify(destination_name)}"
    query = urlencode(
        {
            "fromCityName": origin_name,
            "fromCityId": origin_id,
            "toCityName": destination_name,
            "toCityId": destination_id,
            "doj": parsed_date.strftime("%d-%b-%Y"),
        }
    )
    return f"https://www.redbus.in/bus-tickets/{quote(route_slug, safe='')}?{query}"


def build_irctc_url(origin: str, destination: str, travel_date: str) -> str:
    _validate_link_inputs(origin, destination, travel_date)
    return "https://www.irctc.co.in/nget/train-search"


def build_indigo_url(origin: str, destination: str, travel_date: str) -> str:
    _validate_link_inputs(origin, destination, travel_date)
    return "https://www.goindigo.in/"


def get_iata_code(city: str) -> str | None:
    cleaned = (city or "").strip()
    if not cleaned:
        return None
    if re.fullmatch(r"[A-Za-z]{3}", cleaned):
        return cleaned.upper()
    return FLIGHT_CITY_CODES.get(cleaned.casefold())


def build_google_flights_url(
    origin: str, destination: str, travel_date: str
) -> str:
    _validate_link_inputs(origin, destination, travel_date)
    parsed_date = _parse_date(travel_date)
    if parsed_date is None:
        raise ValueError("Travel date must be a valid YYYY-MM-DD date.")
    origin_code = get_iata_code(origin)
    dest_code = get_iata_code(destination)
    if not origin_code or not dest_code:
        return "https://www.google.com/travel/flights"
    date_bytes = parsed_date.strftime("%Y-%m-%d").encode("ascii")
    orig_bytes = origin_code.encode("ascii")
    dest_bytes = dest_code.encode("ascii")
    raw_tfs = (
        b"\x08\x1c\x10\x02\x1a\x1e\x12\n"
        + date_bytes
        + b"j\x07\x08\x01\x12\x03"
        + orig_bytes
        + b"r\x07\x08\x01\x12\x03"
        + dest_bytes
        + b"@\x01H\x01p\x01\x82\x01\x0b\x08\xff\xff\xff\xff\xff\xff\xff\xff\xff\x01\x98\x01\x02"
    )
    tfs = base64.urlsafe_b64encode(raw_tfs).decode("ascii").rstrip("=")
    query = urlencode({"tfs": tfs, "tfu": "EgYIABAAGAA"})
    return f"https://www.google.com/travel/flights/search?{query}"


def build_provider_search_links(
    origin: str, destination: str, travel_date: str, mode: str
) -> list[dict[str, Any]]:
    _validate_link_inputs(origin, destination, travel_date)
    if not isinstance(mode, str):
        raise ValueError("Mode must be 'buses', 'trains', or 'flights'.")
    normalized_mode = mode.strip().lower()
    if normalized_mode == "buses":
        abhibus_url = build_abhibus_url(origin, destination, travel_date)
        redbus_url = build_redbus_url(origin, destination, travel_date)
        providers = (
            (
                "abhibus",
                "AbhiBus",
                abhibus_url,
                abhibus_url != "https://www.abhibus.com/",
            ),
            (
                "redbus",
                "redBus",
                redbus_url,
                redbus_url != "https://www.redbus.in/",
            ),
        )
    elif normalized_mode == "trains":
        providers = (
            (
                "irctc",
                "IRCTC",
                build_irctc_url(origin, destination, travel_date),
                False,
            ),
        )
    elif normalized_mode == "flights":
        flights_url = build_google_flights_url(origin, destination, travel_date)
        indigo_url = build_indigo_url(origin, destination, travel_date)
        providers = (
            (
                "google_flights",
                "Google Flights",
                flights_url,
                flights_url != "https://www.google.com/travel/flights",
            ),
            (
                "indigo",
                "IndiGo",
                indigo_url,
                False,
            ),
        )
    else:
        raise ValueError("Mode must be 'buses', 'trains', or 'flights'.")

    parsed_date = _parse_date(travel_date)
    if parsed_date is None:
        raise ValueError("Travel date must be a valid YYYY-MM-DD date.")
    copy_text = (
        f"{origin.strip()} → {destination.strip()} | "
        f"{parsed_date.strftime('%d-%m-%Y')}"
    )
    from_code = get_station_code(origin)
    to_code = get_station_code(destination)
    if normalized_mode == "trains" and from_code and to_code:
        copy_text = f"{copy_text} | {from_code} → {to_code}"
    if normalized_mode == "flights":
        orig_iata = get_iata_code(origin)
        dest_iata = get_iata_code(destination)
        if orig_iata and dest_iata:
            copy_text = f"{copy_text} | {orig_iata} → {dest_iata}"

    def _note(provider_name: str, is_prefilled: bool) -> str:
        if provider_name == "indigo":
            return (
                "Is exact route/date ke liye verified pre-filled link available nahi hai. "
                "Official IndiGo page khulega aur details manually bharni hongi."
            )
        if provider_name == "google_flights":
            return (
                "Google Flights pe one-way search pre-filled hai."
                if is_prefilled
                else "Airport code match nahi hua. Google Flights khulega — cities manually select karein."
            )
        if is_prefilled:
            return "Route aur date auto-filled hain. Click karke direct results khulenge."
        return (
            "Yeh route auto-fill nahi hota. Provider homepage khulega — details manually bharni hongi. "
            "Tip: Bhopal-Indore jaise verified route try karo — wahan direct results khulte hain."
        )

    return [
        {
            "provider": provider,
            "label": label,
            "url": url,
            "prefilled": prefilled,
            "note": _note(provider, prefilled),
            "copy_text": copy_text,
        }
        for provider, label, url, prefilled in providers
    ]


def build_redirect_links(
    origin: str, destination: str, travel_date: str
) -> dict[str, Any]:
    _validate_link_inputs(origin, destination, travel_date)
    dt = _parse_date(travel_date)
    if dt is None:
        raise ValueError("Travel date must be a valid YYYY-MM-DD date.")
    abhibus_url = build_abhibus_url(origin, destination, travel_date)
    redbus_url = build_redbus_url(origin, destination, travel_date)
    return {
        "abhibus_url": abhibus_url,
        "redbus_url": redbus_url,
        "irctc_url": build_irctc_url(origin, destination, travel_date),
        "irctc_from_code": get_station_code(origin),
        "irctc_to_code": get_station_code(destination),
        "irctc_date": dt.strftime("%d-%m-%Y"),
        "abhibus_prefilled": abhibus_url != "https://www.abhibus.com/",
        "redbus_prefilled": redbus_url != "https://www.redbus.in/",
        "irctc_prefilled": False,
        "prefilled": False,
    }
