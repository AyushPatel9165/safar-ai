import json
import math
import random
from datetime import date, datetime, time, timedelta
from pathlib import Path

CITIES = [
    "Bhopal",
    "Indore",
    "Delhi",
    "Mumbai",
    "Pune",
    "Bangalore",
    "Hyderabad",
    "Jaipur",
    "Lucknow",
    "Nagpur",
    "Itarsi",
    "Ujjain",
    "Jabalpur",
    "Gwalior",
    "Kota",
    "Ahmedabad",
    "Surat",
    "Kolkata",
    "Chennai",
    "Chandigarh",
]

CITY_COORDS: dict[str, tuple[float, float]] = {
    "Bhopal": (23.26, 77.41),
    "Indore": (22.72, 75.86),
    "Delhi": (28.61, 77.21),
    "Mumbai": (19.08, 72.88),
    "Pune": (18.52, 73.86),
    "Bangalore": (12.97, 77.59),
    "Hyderabad": (17.39, 78.49),
    "Jaipur": (26.91, 75.79),
    "Lucknow": (26.85, 80.95),
    "Nagpur": (21.15, 79.09),
    "Itarsi": (22.61, 77.76),
    "Ujjain": (23.18, 75.78),
    "Jabalpur": (23.18, 79.99),
    "Gwalior": (26.22, 78.18),
    "Kota": (25.21, 75.86),
    "Ahmedabad": (23.02, 72.57),
    "Surat": (21.17, 72.83),
    "Kolkata": (22.57, 88.36),
    "Chennai": (13.08, 80.27),
    "Chandigarh": (30.73, 76.78),
}

CITY_AREAS: dict[str, list[str]] = {
    "Delhi": ["Connaught Place", "Paharganj", "Aerocity", "Karol Bagh"],
    "Mumbai": ["Andheri West", "Bandra", "Colaba", "Powai"],
    "Bhopal": ["MP Nagar", "Arera Colony", "New Market", "Habibganj"],
    "Indore": ["Vijay Nagar", "Palasia", "Rajwada", "Bhawarkua"],
    "Pune": ["Koregaon Park", "Hinjewadi", "Shivajinagar", "Viman Nagar"],
    "Bangalore": ["Indiranagar", "Koramangala", "MG Road", "Whitefield"],
    "Hyderabad": ["Banjara Hills", "Hitech City", "Gachibowli", "Secunderabad"],
    "Jaipur": ["MI Road", "Bani Park", "Malviya Nagar", "C-Scheme"],
    "Lucknow": ["Hazratganj", "Gomti Nagar", "Alambagh", "Charbagh"],
    "Nagpur": ["Sitabuldi", "Dharampeth", "Civil Lines", "Sadar"],
    "Itarsi": ["Station Road", "Bharat Talkies", "Gandhi Nagar", "Line Area"],
    "Ujjain": ["Freeganj", "Mahakal Marg", "Nanakheda", "Tower Chowk"],
    "Jabalpur": ["Civic Center", "Napier Town", "Wright Town", "Vijay Nagar"],
    "Gwalior": ["City Centre", "Lashkar", "Morar", "Thatipur"],
    "Kota": ["Talwandi", "Vigyan Nagar", "Gumanpura", "Dadabari"],
    "Ahmedabad": ["Navrangpura", "SG Highway", "Satellite", "Maninagar"],
    "Surat": ["Athwa", "Adajan", "Vesu", "Piplod"],
    "Kolkata": ["Park Street", "Salt Lake", "Esplanade", "New Town"],
    "Chennai": ["T Nagar", "Adyar", "Anna Nagar", "Mylapore"],
    "Chandigarh": ["Sector 17", "Sector 22", "Sector 35", "Industrial Area"],
}

HOTEL_PREFIXES = [
    "Narmada",
    "Vindhya",
    "Aravalli",
    "Lotus",
    "Saffron",
    "Horizon",
    "Palm",
    "Crest",
    "Banyan",
    "Riverview",
    "Skyline",
    "Amaltas",
]
HOTEL_SUFFIXES = ["Inn", "Suites", "Residency", "Retreat", "Stay", "Lodge", "Haven"]
AMENITY_OPTIONS = ["wifi", "breakfast", "pool", "parking", "AC"]
DATA_DIR = Path(__file__).parent / "data"


def _distance_km(c1: str, c2: str) -> float:
    lat1, lon1 = CITY_COORDS[c1]
    lat2, lon2 = CITY_COORDS[c2]
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    return max(40.0, 6371.0 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)))


def _format_duration(minutes: int) -> str:
    h, m = divmod(minutes, 60)
    return f"{h}h {m:02d}m"


def _availability_for_class(rng: random.Random) -> tuple[str, int]:
    roll = rng.random()
    if roll < 0.08:
        return "SOLD OUT", 0
    if roll < 0.22:
        return f"WL {rng.randint(2, 24)}", 0
    if roll < 0.36:
        seats = rng.randint(1, 12)
        return f"RAC {seats}", seats
    seats = rng.randint(8, 85)
    return f"AVL {seats}", seats


def create_entries(mode: str) -> list[dict[str, object]]:
    rng = random.Random(42 if mode == "train" else 43)
    entries: list[dict[str, object]] = []
    time_buckets = [(6, 11), (12, 16), (17, 21), (21, 24)]
    train_templates = [
        "{o} {d} Express",
        "{o} Superfast",
        "{o} {d} Intercity",
        "{d} Mail Express",
    ]
    bus_operators = ["Safar Travels", "CityLink", "Highway Express", "RoadStar"]
    bus_types = ["AC sleeper", "non-AC seater", "AC seater"]

    for day_offset in range(30):
        travel_date = date.today() + timedelta(days=day_offset)
        for origin in CITIES:
            for destination in CITIES:
                if origin == destination:
                    continue
                dist = _distance_km(origin, destination)
                for bucket_idx, (start_hour, end_hour) in enumerate(time_buckets):
                    departure = datetime.combine(
                        travel_date,
                        time(
                            rng.randrange(start_hour, end_hour),
                            rng.choice([0, 15, 30, 45]),
                        ),
                    )
                    if mode == "train":
                        speed = rng.uniform(52.0, 72.0)
                        dur_mins = max(85, int((dist / speed) * 60))
                        arrival = departure + timedelta(minutes=dur_mins)
                        base_sl = max(180, int(round((dist * 0.65) / 10) * 10))
                        class_prices = {
                            "SL": base_sl,
                            "3A": int(round((base_sl * 2.1) / 50) * 50),
                            "2A": int(round((base_sl * 3.0) / 50) * 50),
                            "1A": int(round((base_sl * 4.6) / 50) * 50),
                        }
                        classes_info: dict[str, dict[str, object]] = {}
                        for cls_name, cls_price in class_prices.items():
                            status, seats = _availability_for_class(rng)
                            classes_info[cls_name] = {
                                "price_inr": cls_price,
                                "availability_status": status,
                                "seats_available": seats,
                            }
                        default_cls = rng.choice(["SL", "3A", "2A", "1A"])
                        default_info = classes_info[default_cls]
                        entries.append(
                            {
                                "id": f"TR{len(entries) + 1:05d}",
                                "train_name": train_templates[bucket_idx].format(
                                    o=origin, d=destination
                                ),
                                "train_no": str(12000 + ((len(entries) + 1) % 8000)),
                                "origin": origin,
                                "destination": destination,
                                "date": travel_date.isoformat(),
                                "departs": departure.strftime("%H:%M"),
                                "arrives": arrival.strftime("%H:%M"),
                                "duration": _format_duration(dur_mins),
                                "travel_class": default_cls,
                                "price_inr": default_info["price_inr"],
                                "availability_status": default_info["availability_status"],
                                "seats_available": default_info["seats_available"],
                                "classes": classes_info,
                                "book_url": "https://www.irctc.co.in",
                            }
                        )
                    else:
                        speed = rng.uniform(44.0, 58.0)
                        dur_mins = max(90, int((dist / speed) * 60))
                        arrival = departure + timedelta(minutes=dur_mins)
                        b_type = rng.choice(bus_types)
                        mult = 1.0 if b_type == "non-AC seater" else 1.4 if b_type == "AC seater" else 1.75
                        price = max(250, int(round((dist * 1.15 * mult) / 50) * 50))
                        seats_left = 0 if rng.random() < 0.08 else rng.randint(1, 32)
                        boarding = f"{origin} Bus Stand"
                        entries.append(
                            {
                                "id": f"BU{len(entries) + 1:05d}",
                                "operator": bus_operators[bucket_idx],
                                "origin": origin,
                                "destination": destination,
                                "date": travel_date.isoformat(),
                                "departs": departure.strftime("%H:%M"),
                                "arrives": arrival.strftime("%H:%M"),
                                "duration": _format_duration(dur_mins),
                                "bus_type": b_type,
                                "price_inr": price,
                                "seats_left": seats_left,
                                "boarding_point": boarding,
                                "book_url": "https://www.redbus.in",
                            }
                        )
    return entries


def create_hotel_entries() -> list[dict[str, object]]:
    rng = random.Random(44)
    entries: list[dict[str, object]] = []
    for city in CITIES:
        areas = CITY_AREAS[city]
        count = rng.randint(15, 20)
        for idx in range(count):
            hotel_id = f"HT{len(entries) + 1:04d}"
            stars = rng.randint(1, 5)
            base_price = stars * 900 + rng.randrange(200, 1500, 100)
            amenities = sorted(rng.sample(AMENITY_OPTIONS, rng.randint(2, 5)))
            if "wifi" not in amenities and stars >= 3:
                amenities.append("wifi")
            rooms_left = 0 if rng.random() < 0.08 else rng.randint(1, 14)
            entries.append(
                {
                    "id": hotel_id,
                    "name": f"{rng.choice(HOTEL_PREFIXES)} {rng.choice(HOTEL_SUFFIXES)} {city} {idx + 1}",
                    "city": city,
                    "area": areas[idx % len(areas)],
                    "stars": stars,
                    "price_per_night_inr": base_price,
                    "rating": round(rng.uniform(max(2.5, stars - 0.8), 4.9), 1),
                    "amenities": sorted(set(amenities)),
                    "free_cancellation": rng.choice([True, False]),
                    "rooms_left": rooms_left,
                    "book_url": f"https://example.com/hotel/{hotel_id}",
                }
            )
    return entries


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for mode in ("train", "bus"):
        filename = "trains.json" if mode == "train" else "buses.json"
        (DATA_DIR / filename).write_text(
            json.dumps(create_entries(mode), indent=2), encoding="utf-8"
        )
    (DATA_DIR / "hotels.json").write_text(
        json.dumps(create_hotel_entries(), indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
