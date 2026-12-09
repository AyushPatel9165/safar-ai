import json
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
]
DATA_DIR = Path(__file__).parent / "data"


def create_entries(mode: str) -> list[dict[str, object]]:
    rng = random.Random(42 if mode == "train" else 43)
    entries: list[dict[str, object]] = []
    train_names = [
        "Intercity Express",
        "Superfast Express",
        "Mail Express",
        "Sampark Kranti",
        "Jan Shatabdi",
        "Duronto Express",
    ]
    train_classes = ["SL", "3A", "2A", "1A"]
    bus_types = ["AC sleeper", "non-AC seater", "AC seater"]

    time_buckets = [(6, 11), (12, 16), (17, 21), (21, 24)]

    for day_offset in range(30):
        travel_date = date.today() + timedelta(days=day_offset)
        for origin in CITIES:
            for destination in CITIES:
                if origin == destination:
                    continue
                for start_hour, end_hour in time_buckets:
                    departure = datetime.combine(
                        travel_date,
                        time(rng.randrange(start_hour, end_hour), rng.choice([0, 15, 30, 45])),
                    )
                    duration_hours = rng.randint(3, 22)
                    arrival = departure + timedelta(hours=duration_hours, minutes=30)
                    duration = f"{duration_hours}h 30m"

                    if mode == "train":
                        train_number = rng.randint(10000, 99999)
                        entry: dict[str, object] = {
                            "id": f"TR{len(entries) + 1:04d}",
                            "train_name": rng.choice(train_names),
                            "train_no": str(train_number),
                            "origin": origin,
                            "destination": destination,
                            "date": travel_date.isoformat(),
                            "departs": departure.strftime("%H:%M"),
                            "arrives": arrival.strftime("%H:%M"),
                            "duration": duration,
                            "travel_class": rng.choice(train_classes),
                            "price_inr": rng.randrange(250, 3001, 50),
                            "book_url": "https://www.irctc.co.in",
                        }
                    else:
                        entry = {
                            "id": f"BU{len(entries) + 1:04d}",
                            "operator": rng.choice(
                                ["Safar Travels", "CityLink", "Highway Express", "RoadStar"]
                            ),
                            "origin": origin,
                            "destination": destination,
                            "date": travel_date.isoformat(),
                            "departs": departure.strftime("%H:%M"),
                            "arrives": arrival.strftime("%H:%M"),
                            "duration": duration,
                            "bus_type": rng.choice(bus_types),
                            "price_inr": rng.randrange(300, 2501, 50),
                            "book_url": "https://www.redbus.in",
                        }
                    entries.append(entry)

    return entries


CITY_AREAS = {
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
