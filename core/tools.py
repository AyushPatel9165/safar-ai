import json
import os
import re
from datetime import date as date_type, datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv

from core.deep_links import build_provider_search_links

load_dotenv()

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DUFFEL_URL = "https://api.duffel.com/air/offer_requests?return_offers=true"
IRCTC_URL = "https://irctc1.p.rapidapi.com/api/v3/trainBetweenStations"
MAX_RESULTS = 30
NO_AIRPORT_CITIES = {"itarsi", "ujjain", "kota"}
CITY_TO_IATA = {
    "bhopal": "BHO",
    "indore": "IDR",
    "delhi": "DEL",
    "mumbai": "BOM",
    "pune": "PNQ",
    "bangalore": "BLR",
    "hyderabad": "HYD",
    "jaipur": "JAI",
    "lucknow": "LKO",
    "nagpur": "NAG",
    "jabalpur": "JLR",
    "gwalior": "GWL",
    "ahmedabad": "AMD",
    "surat": "STV",
    "kolkata": "CCU",
    "chennai": "MAA",
    "chandigarh": "IXC",
}
STATION_CODES = {
    "bhopal": "BPL",
    "indore": "INDB",
    "delhi": "NDLS",
    "mumbai": "CSMT",
    "pune": "PUNE",
    "bangalore": "SBC",
    "hyderabad": "SC",
    "jaipur": "JP",
    "lucknow": "LKO",
    "nagpur": "NGP",
    "itarsi": "ET",
    "ujjain": "UJN",
    "jabalpur": "JBP",
    "gwalior": "GWL",
    "kota": "KOTA",
    "ahmedabad": "ADI",
    "surat": "ST",
    "kolkata": "HWH",
    "chennai": "MAS",
    "chandigarh": "CDG",
}


def _validate_search(
    origin: str, destination: str, travel_date: str, airport_codes: bool = True
) -> dict[str, str] | None:
    if not isinstance(origin, str) or not isinstance(destination, str):
        return {"error": "Origin and destination must be text."}
    if not origin.strip() or not destination.strip():
        return {"error": "Origin and destination cannot be empty."}
    if airport_codes and (
        not re.fullmatch(r"[A-Za-z]{3}", origin)
        or not re.fullmatch(r"[A-Za-z]{3}", destination)
    ):
        return {"error": "Origin and destination must be valid 3-letter airport codes."}
    if not isinstance(travel_date, str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}", travel_date
    ):
        return {"error": "Date must be in YYYY-MM-DD format."}
    try:
        date_type.fromisoformat(travel_date)
    except (TypeError, ValueError):
        return {"error": "Date must be in YYYY-MM-DD format."}
    return None


def _time_minutes(value: str) -> int | None:
    match = re.fullmatch(r"(\d{2}):(\d{2})", value or "")
    if not match:
        return None
    hours, minutes = map(int, match.groups())
    if hours > 23 or minutes > 59:
        return None
    return hours * 60 + minutes


def _to_inr(amount: float, currency: str) -> float:
    cur = (currency or "INR").upper()
    if cur == "INR":
        return round(amount, 2)
    rates = {
        "USD": float(os.getenv("FX_USD_INR", "85").strip() or "85"),
        "EUR": 92.0,
        "GBP": 108.0,
    }
    rate = rates.get(cur, rates["USD"])
    return round(amount * rate)
def _duration_minutes(value: str) -> int | None:
    match = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?", value or "")
    if not match:
        return None
    return int(match.group(1) or 0) * 60 + int(match.group(2) or 0)


def _apply_preferred_time(
    results: list[dict[str, Any]],
    preferred_time: str | None,
    time_window_hours: float,
) -> dict[str, Any]:
    if preferred_time is None:
        return {"results": results[:MAX_RESULTS]}
    pref_minutes = _time_minutes(preferred_time)
    if pref_minutes is None:
        return {"error": "preferred_time must be in HH:MM format."}
    window_minutes = int(time_window_hours * 60)
    enriched: list[dict[str, Any]] = []
    for item in results:
        departs_str = str(item.get("departs") or "")
        hhmm = departs_str[11:16] if "T" in departs_str else departs_str[:5]
        dep_minutes = _time_minutes(hhmm)
        gap = abs(dep_minutes - pref_minutes) if dep_minutes is not None else 1440
        enriched.append(
            {
                **item,
                "time_gap_minutes": gap,
                "exact_match": gap <= window_minutes,
            }
        )
    enriched.sort(key=lambda item: item["time_gap_minutes"])
    in_window = [item for item in enriched if item["exact_match"]]
    if in_window:
        return {"results": in_window[:MAX_RESULTS]}
    nearest = enriched[:5]
    return {
        "results": nearest,
        "note": (
            f"No options found within {time_window_hours:g} hours of {preferred_time}; "
            f"showing the {len(nearest)} closest options."
        ),
    }


def search_flights(
    origin: str,
    destination: str,
    date: str,
    return_date: str | None = None,
    adults: int = 1,
    cabin_class: str = "economy",
    max_price: float | None = None,
    departure_after: str | None = None,
    departure_before: str | None = None,
    max_stops: int | None = None,
    sort_by: str = "price",
    preferred_time: str | None = None,
    time_window_hours: float | None = 2.0,
) -> dict[str, Any]:
    import os

    if isinstance(origin, str) and origin.strip().casefold() in NO_AIRPORT_CITIES:
        return {"error": "No airport in this city."}
    if isinstance(destination, str) and destination.strip().casefold() in NO_AIRPORT_CITIES:
        return {"error": "No airport in this city."}
    if isinstance(origin, str) and origin.strip().casefold() in CITY_TO_IATA:
        origin = CITY_TO_IATA[origin.strip().casefold()]
    if isinstance(destination, str) and destination.strip().casefold() in CITY_TO_IATA:
        destination = CITY_TO_IATA[destination.strip().casefold()]

    invalid = _validate_search(origin, destination, date)
    if invalid:
        return invalid
    if return_date:
        if not isinstance(return_date, str) or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}", return_date
        ):
            return {"error": "Return date must be in YYYY-MM-DD format."}
        try:
            date_type.fromisoformat(return_date)
        except (TypeError, ValueError):
            return {"error": "Return date must be in YYYY-MM-DD format."}
    if not isinstance(adults, int) or adults < 1:
        return {"error": "At least 1 adult passenger is required."}
    if sort_by not in {"price", "duration", "departure"}:
        return {"error": "sort_by must be price, duration, or departure."}
    if max_price is not None:
        try:
            max_price = float(max_price)
        except (TypeError, ValueError):
            return {"error": "max_price must be a number."}
    for label, value in (
        ("departure_after", departure_after),
        ("departure_before", departure_before),
        ("preferred_time", preferred_time),
    ):
        if value is not None and _time_minutes(value) is None:
            return {"error": f"{label} must be in HH:MM format."}
    window_hours = 2.0 if time_window_hours is None else float(time_window_hours)
    if window_hours < 0:
        return {"error": "time_window_hours must be zero or positive."}
    if max_stops is not None and (
        not isinstance(max_stops, int) or max_stops < 0
    ):
        return {"error": "max_stops must be zero or a positive integer."}

    api_key = os.getenv("DUFFEL_API_KEY")
    if not api_key:
        return {"error": "DUFFEL_API_KEY is not set in .env."}

    slices = [{"origin": origin.upper(), "destination": destination.upper(), "departure_date": date}]
    if return_date:
        slices.append(
            {
                "origin": destination.upper(),
                "destination": origin.upper(),
                "departure_date": return_date,
            }
        )
    payload = {
        "data": {
            "slices": slices,
            "passengers": [{"type": "adult"} for _ in range(adults)],
            "cabin_class": cabin_class,
        }
    }

    try:
        response = requests.post(
            DUFFEL_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Duffel-Version": "v2",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json=payload,
            timeout=30,
        )
        if response.status_code >= 400:
            try:
                details = response.json().get("errors", response.text)
            except ValueError:
                details = response.text
            return {"error": f"Duffel API error ({response.status_code}): {details}"}
        offers = response.json().get("data", {}).get("offers", [])
    except requests.Timeout:
        return {"error": "Duffel request timed out. Please try again shortly."}
    except requests.RequestException as exc:
        return {"error": f"Duffel request failed: {exc}"}
    except (ValueError, AttributeError):
        return {"error": "Invalid response from Duffel."}

    after_minutes = _time_minutes(departure_after) if departure_after else None
    before_minutes = _time_minutes(departure_before) if departure_before else None
    results: list[dict[str, Any]] = []
    for offer in offers:
        try:
            journeys = offer["slices"]
            segments = [segment for journey in journeys for segment in journey["segments"]]
            first_segment = journeys[0]["segments"][0]
            last_segment = journeys[-1]["segments"][-1]
            departure = first_segment["departing_at"]
            departure_time = departure[11:16]
            departure_minutes = _time_minutes(departure_time)
            stops = max(
                (max(0, len(journey["segments"]) - 1) for journey in journeys),
                default=0,
            )
            duration = journeys[0].get("duration") or ""
            if not duration and segments:
                duration = segments[0].get("duration") or ""
            raw_price = float(offer["total_amount"])
            raw_currency = offer.get("total_currency", "USD")
            price = _to_inr(raw_price, raw_currency)
            if max_price is not None and price > max_price:
                continue
            if max_stops is not None and stops > max_stops:
                continue
            if after_minutes is not None and (
                departure_minutes is None or departure_minutes < after_minutes
            ):
                continue
            if before_minutes is not None and (
                departure_minutes is None or departure_minutes > before_minutes
            ):
                continue

            owner = offer.get("owner") or {}
            seats_available = None
            if segments and isinstance(segments[0], dict):
                seats_available = segments[0].get("seats_remaining")
            results.append(
                {
                    "offer_id": offer.get("id"),
                    "airline": owner.get("name", "Unknown airline"),
                    "price": price,
                    "currency": "INR",
                    "departs": departure,
                    "arrives": last_segment["arriving_at"],
                    "duration": duration,
                    "stops": stops,
                    "expires_at": offer.get("expires_at"),
                    "seats_available": seats_available,
                    "_duration_minutes": _duration_minutes(duration),
                    "_departure_minutes": departure_minutes,
                }
            )
        except (KeyError, TypeError, ValueError, IndexError):
            continue

    if sort_by == "duration":
        results.sort(
            key=lambda item: (
                item["_duration_minutes"]
                if item["_duration_minutes"] is not None
                else float("inf")
            )
        )
    elif sort_by == "departure":
        results.sort(
            key=lambda item: (
                item["_departure_minutes"]
                if item["_departure_minutes"] is not None
                else float("inf")
            )
        )
    else:
        results.sort(key=lambda item: item["price"])
    for item in results:
        item.pop("_duration_minutes")
        item.pop("_departure_minutes")
    if not results:
        return {"error": "No flights found for this route and date."}
    return _apply_preferred_time(results, preferred_time, window_hours)


def _search_local(
    filename: str,
    origin: str,
    destination: str,
    travel_date: str,
    max_price: float | None,
    departure_after: str | None,
    category_field: str,
    category: str | None,
    preferred_time: str | None = None,
    time_window_hours: float | None = 2.0,
) -> dict[str, Any]:
    invalid = _validate_search(origin, destination, travel_date, airport_codes=False)
    if invalid:
        return invalid
    if max_price is not None:
        try:
            max_price = float(max_price)
        except (TypeError, ValueError):
            return {"error": "max_price must be a number."}
    if departure_after is not None and _time_minutes(departure_after) is None:
        return {"error": "departure_after must be in HH:MM format."}
    if preferred_time is not None and _time_minutes(preferred_time) is None:
        return {"error": "preferred_time must be in HH:MM format."}
    window_hours = 2.0 if time_window_hours is None else float(time_window_hours)
    if window_hours < 0:
        return {"error": "time_window_hours must be zero or positive."}
    if category is not None and not isinstance(category, str):
        return {"error": f"{category_field} must be a string."}
    try:
        with (DATA_DIR / filename).open(encoding="utf-8") as data_file:
            entries = json.load(data_file)
    except FileNotFoundError:
        return {"error": f"Data file not found: data/{filename}. Run python generate_data.py first."}
    except (OSError, json.JSONDecodeError):
        return {"error": f"Could not read data/{filename}."}
    if not isinstance(entries, list):
        return {"error": f"Invalid format in data/{filename}."}

    after_minutes = _time_minutes(departure_after) if departure_after else None
    results: list[dict[str, Any]] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if str(entry.get("origin") or "").casefold() != origin.strip().casefold():
            continue
        if str(entry.get("destination") or "").casefold() != destination.strip().casefold():
            continue
        if entry.get("date") != travel_date:
            continue
        try:
            price = float(entry["price_inr"])
        except (KeyError, TypeError, ValueError):
            continue
        if max_price is not None and price > max_price:
            continue
        if after_minutes is not None:
            departure_minutes = _time_minutes(str(entry.get("departs", "")))
            if departure_minutes is None or departure_minutes < after_minutes:
                continue
        if category and filename == "trains.json" and isinstance(entry.get("classes"), dict):
            cls_key = category.upper()
            cls_data = entry["classes"].get(cls_key)
            if not isinstance(cls_data, dict):
                continue
            result = dict(entry)
            result["travel_class"] = cls_key
            result["price_inr"] = float(cls_data.get("price_inr", entry["price_inr"]))
            result["availability_status"] = cls_data.get("availability_status")
            result["seats_available"] = cls_data.get("seats_available")
            results.append(result)
            continue
        if category and str(entry.get(category_field, "")).casefold() != category.casefold():
            continue
        result = dict(entry)
        result["price_inr"] = price
        results.append(result)

    results.sort(key=lambda item: float(item.get("price_inr", float("inf"))))
    if not results:
        return {"error": f"No {filename[:-5]} found for this route and date."}
    return _apply_preferred_time(results, preferred_time, window_hours)


def _search_trains_rapidapi(
    origin: str,
    destination: str,
    travel_date: str,
    max_price: float | None,
    departure_after: str | None,
    travel_class: str | None,
) -> list[dict[str, Any]] | None:
    rapidapi_key = os.getenv("RAPIDAPI_KEY", "").strip()
    from_code = STATION_CODES.get(origin.strip().casefold())
    to_code = STATION_CODES.get(destination.strip().casefold())
    if not rapidapi_key or not from_code or not to_code:
        return None
    try:
        response = requests.get(
            IRCTC_URL,
            headers={
                "X-RapidAPI-Key": rapidapi_key,
                "X-RapidAPI-Host": "irctc1.p.rapidapi.com",
            },
            params={
                "fromStationCode": from_code,
                "toStationCode": to_code,
                "dateOfJourney": travel_date,
            },
            timeout=15,
        )
        if response.status_code >= 400:
            return None
        trains = response.json().get("data", [])
        if not isinstance(trains, list) or not trains:
            return None
    except (requests.RequestException, ValueError, AttributeError):
        return None

    after_minutes = _time_minutes(departure_after) if departure_after else None
    results: list[dict[str, Any]] = []
    for train in trains:
        if not isinstance(train, dict):
            continue
        departs = str(train.get("from_std") or "")[:5]
        if after_minutes is not None:
            dep_mins = _time_minutes(departs)
            if dep_mins is None or dep_mins < after_minutes:
                continue
        classes = train.get("class_type") or []
        if travel_class and isinstance(classes, list):
            if travel_class.upper() not in [str(c).upper() for c in classes]:
                continue
        results.append(
            {
                "train_name": train.get("train_name", "Express"),
                "train_no": str(train.get("train_number", "")),
                "origin": origin.strip().title(),
                "destination": destination.strip().title(),
                "date": travel_date,
                "departs": departs,
                "arrives": str(train.get("to_sta") or "")[:5],
                "duration": train.get("duration", ""),
                "travel_class": travel_class or (classes[0] if classes else "SL"),
                "price_inr": None,
            }
        )
    if max_price is not None and not results:
        return None
    return results[:10] if results else None


def search_trains(
    origin: str,
    destination: str,
    date: str,
    max_price: float | None = None,
    departure_after: str | None = None,
    travel_class: str | None = None,
    preferred_time: str | None = None,
    time_window_hours: float | None = 2.0,
) -> dict[str, Any]:
    if os.getenv("USE_REAL_TRAIN_API", "false").strip().lower() == "true":
        invalid = _validate_search(origin, destination, date, airport_codes=False)
        if invalid:
            return invalid
        real_results = _search_trains_rapidapi(
            origin, destination, date, max_price, departure_after, travel_class
        )
        if real_results:
            window_hours = 2.0 if time_window_hours is None else float(time_window_hours)
            result = _apply_preferred_time(real_results, preferred_time, window_hours)
            return _attach_provider_search_links(result, origin, destination, date, "trains")
    result = _search_local(
        "trains.json",
        origin,
        destination,
        date,
        max_price,
        departure_after,
        "travel_class",
        travel_class,
        preferred_time,
        time_window_hours,
    )
    return _attach_provider_search_links(result, origin, destination, date, "trains")


def _attach_provider_search_links(
    result: dict[str, Any],
    origin: str,
    destination: str,
    travel_date: str,
    mode: str,
) -> dict[str, Any]:
    error = str(result.get("error") or "")
    if error and not error.casefold().startswith(f"no {mode[:-1]}s found"):
        return result
    links = build_provider_search_links(origin, destination, travel_date, mode)
    is_bhopal_indore = (
        origin.strip().casefold() == "bhopal"
        and destination.strip().casefold() == "indore"
    )
    try:
        parsed_date = date_type.fromisoformat(travel_date.strip())
    except (AttributeError, TypeError, ValueError):
        parsed_date = None
    today_ist = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    is_future_or_today = parsed_date is not None and parsed_date >= today_ist
    verified_bus_scope = mode == "buses" and is_bhopal_indore and is_future_or_today
    for link in links:
        provider = link["provider"]
        verified_bus_provider = (
            verified_bus_scope and provider in {"abhibus", "redbus"}
        )
        if not verified_bus_provider:
            link["prefilled"] = False
            link["url"] = {
                "abhibus": "https://www.abhibus.com/",
                "redbus": "https://www.redbus.in/",
                "irctc": "https://www.irctc.co.in/nget/train-search",
            }[provider]
            if mode == "buses" and is_bhopal_indore and not is_future_or_today:
                link["note"] = (
                    "Pichhli date hai. Official page pe aaj ya future date select karein."
                )
            else:
                link["note"] = (
                    "Verified pre-filled links Bhopal → Indore ke liye hain. Baaki routes manual entry."
                )
    items = result.get("results")
    if isinstance(items, list):
        result["results"] = [
            {
                **item,
                "search_links": links,
            }
            for item in items
            if isinstance(item, dict)
        ]
        for item in result["results"]:
            item.pop("book_url", None)
    result["search_links"] = links
    return result


# TODO: real API se replace karna hai
def search_buses(
    origin: str,
    destination: str,
    date: str,
    max_price: float | None = None,
    departure_after: str | None = None,
    bus_type: str | None = None,
    preferred_time: str | None = None,
    time_window_hours: float | None = 2.0,
) -> dict[str, Any]:
    result = _search_local(
        "buses.json",
        origin,
        destination,
        date,
        max_price,
        departure_after,
        "bus_type",
        bus_type,
        preferred_time,
        time_window_hours,
    )
    return _attach_provider_search_links(result, origin, destination, date, "buses")


# TODO: real API se replace karna hai
def search_hotels(
    city: str,
    check_in: str,
    check_out: str,
    guests: int = 1,
    area: str | None = None,
    min_stars: int | None = None,
    max_price: float | None = None,
    amenities: list[str] | str | None = None,
    sort_by: str = "price",
) -> dict[str, Any]:
    if not isinstance(city, str) or not city.strip():
        return {"error": "City name is required."}
    for label, val in (("check_in", check_in), ("check_out", check_out)):
        if not isinstance(val, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", val):
            return {"error": f"{label} must be in YYYY-MM-DD format."}
    try:
        in_date = date_type.fromisoformat(check_in)
        out_date = date_type.fromisoformat(check_out)
    except ValueError:
        return {"error": "check_in and check_out must be valid dates."}
    nights = (out_date - in_date).days
    if nights < 1:
        return {"error": "check_out must be after check_in."}
    if not isinstance(guests, int) or guests < 1:
        return {"error": "At least 1 guest is required."}
    if min_stars is not None and (not isinstance(min_stars, int) or min_stars < 1 or min_stars > 5):
        return {"error": "min_stars must be between 1 and 5."}
    if max_price is not None:
        try:
            max_price = float(max_price)
        except (TypeError, ValueError):
            return {"error": "max_price must be a number."}
    if sort_by not in {"price", "rating", "stars"}:
        return {"error": "sort_by must be price, rating, or stars."}

    required_amenities: list[str] = []
    if isinstance(amenities, str) and amenities.strip():
        required_amenities = [a.strip().casefold() for a in amenities.split(",") if a.strip()]
    elif isinstance(amenities, list):
        required_amenities = [str(a).strip().casefold() for a in amenities if str(a).strip()]

    try:
        with (DATA_DIR / "hotels.json").open(encoding="utf-8") as data_file:
            entries = json.load(data_file)
    except FileNotFoundError:
        return {"error": "Data file not found: data/hotels.json. Run python generate_data.py first."}
    except (OSError, json.JSONDecodeError):
        return {"error": "Could not read data/hotels.json."}
    if not isinstance(entries, list):
        return {"error": "Invalid format in data/hotels.json."}

    results: list[dict[str, Any]] = []
    city_folded = city.strip().casefold()
    area_folded = area.strip().casefold() if isinstance(area, str) and area.strip() else None

    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if str(entry.get("city") or "").casefold() != city_folded:
            continue
        if area_folded and area_folded not in str(entry.get("area") or "").casefold():
            continue
        stars = int(entry.get("stars") or 0)
        if min_stars is not None and stars < min_stars:
            continue
        try:
            per_night = float(entry["price_per_night_inr"])
        except (KeyError, TypeError, ValueError):
            continue
        if max_price is not None and per_night > max_price:
            continue
        hotel_amenities = [str(a).casefold() for a in (entry.get("amenities") or [])]
        if required_amenities and not all(req in hotel_amenities for req in required_amenities):
            continue

        item = dict(entry)
        item["price_per_night_inr"] = per_night
        item["nights"] = nights
        item["total_price_inr"] = round(per_night * nights, 2)
        results.append(item)

    if sort_by == "rating":
        results.sort(key=lambda x: float(x.get("rating", 0)), reverse=True)
    elif sort_by == "stars":
        results.sort(key=lambda x: int(x.get("stars", 0)), reverse=True)
    else:
        results.sort(key=lambda x: float(x.get("price_per_night_inr", float("inf"))))

    if not results:
        return {"error": "No hotels found matching your criteria."}
    return {"results": results[:MAX_RESULTS]}


def _load_bookings() -> list[dict[str, Any]]:
    path = DATA_DIR / "bookings.json"
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def _save_booking(record: dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    bookings = _load_bookings()
    bookings.insert(0, record)
    (DATA_DIR / "bookings.json").write_text(
        json.dumps(bookings, indent=2), encoding="utf-8"
    )


def list_bookings(client_id: str | None = None) -> list[dict[str, Any]]:
    if not isinstance(client_id, str) or not client_id.strip():
        return []
    cid = client_id.strip()
    return [b for b in _load_bookings() if b.get("client_id") == cid]


def book_flight(
    offer_id: str,
    passenger: dict[str, Any],
    confirmed: bool = False,
    client_id: str | None = None,
) -> dict[str, Any]:
    if not confirmed:
        return {"error": "User confirmation is required for booking."}
    if not isinstance(offer_id, str) or not offer_id.strip():
        return {"error": "Valid offer_id is required."}
    required_fields = ("given_name", "family_name", "email", "phone_number", "born_on")
    for field in required_fields:
        if not str(passenger.get(field) or "").strip():
            return {"error": f"Passenger {field} is required."}

    api_key = os.getenv("DUFFEL_API_KEY", "").strip()
    if not api_key:
        return {"error": "DUFFEL_API_KEY is not set in .env."}
    if not api_key.startswith("duffel_test_"):
        return {"error": "Only Duffel test API keys may be used for demo bookings."}

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Duffel-Version": "v2",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    try:
        offer_resp = requests.get(
            f"https://api.duffel.com/air/offers/{offer_id.strip()}",
            headers=headers,
            timeout=20,
        )
        if offer_resp.status_code >= 400:
            return {"error": f"Duffel offer fetch error ({offer_resp.status_code})."}
        offer_data = offer_resp.json().get("data") or {}
        total_amount = offer_data.get("total_amount")
        total_currency = offer_data.get("total_currency", "USD")
        offer_passengers = offer_data.get("passengers") or []
        if not total_amount or not offer_passengers:
            return {"error": "Offer details are incomplete."}
        passenger_id = offer_passengers[0].get("id")
        if not passenger_id:
            return {"error": "Offer passenger ID not found."}

        order_payload = {
            "data": {
                "type": "instant",
                "selected_offers": [offer_id.strip()],
                "payments": [
                    {
                        "type": "balance",
                        "amount": str(total_amount),
                        "currency": total_currency,
                    }
                ],
                "passengers": [
                    {
                        "id": passenger_id,
                        "title": str(passenger.get("title") or "mr"),
                        "gender": str(passenger.get("gender") or "m"),
                        "given_name": str(passenger["given_name"]).strip(),
                        "family_name": str(passenger["family_name"]).strip(),
                        "born_on": str(passenger["born_on"]).strip(),
                        "email": str(passenger["email"]).strip(),
                        "phone_number": str(passenger["phone_number"]).strip(),
                    }
                ],
            }
        }
        order_resp = requests.post(
            "https://api.duffel.com/air/orders",
            headers=headers,
            json=order_payload,
            timeout=30,
        )
        if order_resp.status_code >= 400:
            try:
                details = order_resp.json().get("errors", order_resp.text)
            except ValueError:
                details = order_resp.text
            return {"error": f"Duffel order error ({order_resp.status_code}): {details}"}
        order_data = order_resp.json().get("data") or {}
    except requests.Timeout:
        return {"error": "Duffel order request timed out."}
    except requests.RequestException as exc:
        return {"error": f"Duffel order request failed: {exc}"}
    except (ValueError, AttributeError):
        return {"error": "Invalid order response from Duffel."}

    inr_amount = _to_inr(float(total_amount), total_currency)
    record = {
        "booking_id": order_data.get("booking_reference") or order_data.get("id") or "TEST-FLT",
        "order_id": order_data.get("id"),
        "client_id": client_id.strip() if isinstance(client_id, str) and client_id.strip() else None,
        "type": "flight",
        "offer_id": offer_id.strip(),
        "total_amount": inr_amount,
        "currency": "INR",
        "status": "TEST BOOKING",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    _save_booking(record)
    return record


def book_hotel(
    hotel_id: str,
    check_in: str,
    check_out: str,
    guests: int = 1,
    confirmed: bool = False,
    client_id: str | None = None,
) -> dict[str, Any]:
    if not confirmed:
        return {"error": "User confirmation is required for booking."}
    if not isinstance(hotel_id, str) or not hotel_id.strip():
        return {"error": "Valid hotel_id is required."}
    for label, val in (("check_in", check_in), ("check_out", check_out)):
        if not isinstance(val, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", val):
            return {"error": f"{label} must be in YYYY-MM-DD format."}
    try:
        nights = (date_type.fromisoformat(check_out) - date_type.fromisoformat(check_in)).days
    except ValueError:
        return {"error": "check_in and check_out must be valid dates."}
    if nights < 1:
        return {"error": "check_out must be after check_in."}
    if not isinstance(guests, int) or guests < 1:
        return {"error": "At least 1 guest is required."}

    try:
        hotels = json.loads((DATA_DIR / "hotels.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"error": "Could not read data/hotels.json."}

    hotel = next((h for h in hotels if isinstance(h, dict) and h.get("id") == hotel_id.strip()), None)
    if not hotel:
        return {"error": f"Hotel not found: {hotel_id}"}

    per_night = float(hotel["price_per_night_inr"])
    total = round(per_night * nights, 2)
    existing = _load_bookings()
    booking_id = f"BK{len(existing) + 1:04d}"
    record = {
        "booking_id": booking_id,
        "client_id": client_id.strip() if isinstance(client_id, str) and client_id.strip() else None,
        "type": "hotel",
        "hotel_id": hotel["id"],
        "hotel_name": hotel["name"],
        "city": hotel["city"],
        "check_in": check_in,
        "check_out": check_out,
        "nights": nights,
        "guests": guests,
        "total_price_inr": total,
        "currency": "INR",
        "status": "DEMO",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    _save_booking(record)
    return record
