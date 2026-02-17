#!/usr/bin/env python3
"""
Seed data generator for HomeMatch AI.

Generates a diverse set of Indian real-estate properties and writes them
to backend/data/properties.json.

Usage:
    python seed_data.py            # writes 20 properties (default)
    python seed_data.py --count 30 # writes 30 properties
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

DATA_FILE = Path(__file__).parent / "data" / "properties.json"

# ---------------------------------------------------------------------------
# Seed catalogue – realistic Indian real-estate data
# ---------------------------------------------------------------------------

LOCALITIES: list[dict] = [
    {"locality": "Andheri West", "city": "Mumbai"},
    {"locality": "Powai", "city": "Mumbai"},
    {"locality": "Bandra East", "city": "Mumbai"},
    {"locality": "Nerul", "city": "Navi Mumbai"},
    {"locality": "Thane West", "city": "Thane"},
    {"locality": "Whitefield", "city": "Bengaluru"},
    {"locality": "Koramangala", "city": "Bengaluru"},
    {"locality": "Electronic City", "city": "Bengaluru"},
    {"locality": "HSR Layout", "city": "Bengaluru"},
    {"locality": "Sarjapur Road", "city": "Bengaluru"},
    {"locality": "Gachibowli", "city": "Hyderabad"},
    {"locality": "HITEC City", "city": "Hyderabad"},
    {"locality": "Kondapur", "city": "Hyderabad"},
    {"locality": "Baner", "city": "Pune"},
    {"locality": "Hinjewadi", "city": "Pune"},
    {"locality": "Kharadi", "city": "Pune"},
    {"locality": "Noida Sector 62", "city": "Noida"},
    {"locality": "Noida Sector 150", "city": "Noida"},
    {"locality": "Gurgaon Sector 56", "city": "Gurgaon"},
    {"locality": "Dwarka Expressway", "city": "Gurgaon"},
    {"locality": "Ghaziabad", "city": "Ghaziabad"},
    {"locality": "Adyar", "city": "Chennai"},
    {"locality": "OMR", "city": "Chennai"},
    {"locality": "Salt Lake", "city": "Kolkata"},
    {"locality": "New Town", "city": "Kolkata"},
]

AMENITY_POOL = [
    "parking",
    "gym",
    "pool",
    "security",
    "metro_nearby",
    "garden",
    "clubhouse",
    "school_nearby",
    "play_area",
    "lift",
    "power_backup",
    "coworking_lounge",
    "sea_view",
    "jogging_track",
    "rainwater_harvesting",
]

NAME_PREFIXES = [
    "Sunset", "Greenview", "Lakefront", "Metroline", "Palm", "CityCore",
    "Skyline", "Harbor", "Budget", "Willow", "Royal", "Prestige", "Godrej",
    "Oberoi", "Lodha", "Brigade", "Sobha", "DLF", "Hiranandani", "Mahindra",
    "Birla", "Tata", "Shapoorji", "Puravankara", "Sunteck",
]

NAME_SUFFIXES = [
    "Residency", "Heights", "Villas", "Homes", "Enclave", "Studio",
    "Park", "View", "Nest", "Garden", "Towers", "Greens", "Horizon",
    "Avenue", "Pinnacle", "Crest", "Meadows",
]

PROPERTY_TYPES = ["apartment", "villa", "studio"]

# Price ranges by type (INR)
PRICE_RANGES: dict[str, tuple[int, int]] = {
    "apartment": (4_500_000, 25_000_000),
    "villa": (18_000_000, 45_000_000),
    "studio": (3_000_000, 8_000_000),
}

BEDROOM_RANGES: dict[str, tuple[int, int]] = {
    "apartment": (1, 4),
    "villa": (3, 5),
    "studio": (1, 1),
}


def _generate_property(idx: int) -> dict:
    prop_type = random.choice(PROPERTY_TYPES)
    loc = random.choice(LOCALITIES)
    bedrooms = random.randint(*BEDROOM_RANGES[prop_type])
    bathrooms = max(1, bedrooms - random.choice([0, 1]))
    price_lo, price_hi = PRICE_RANGES[prop_type]
    price = round(random.randint(price_lo, price_hi), -5)  # round to nearest lakh

    area_per_bed = random.randint(350, 550)
    area_sqft = bedrooms * area_per_bed + random.randint(100, 300)

    num_amenities = random.randint(3, 7)
    amenities = random.sample(AMENITY_POOL, min(num_amenities, len(AMENITY_POOL)))

    prefix = random.choice(NAME_PREFIXES)
    suffix = random.choice(NAME_SUFFIXES)
    title = f"{prefix} {suffix} {bedrooms}BHK" if prop_type != "studio" else f"{prefix} {suffix}"

    return {
        "id": f"P-{200 + idx}",
        "title": title,
        "locality": loc["locality"],
        "city": loc["city"],
        "type": prop_type,
        "price": price,
        "bedrooms": bedrooms,
        "bathrooms": bathrooms,
        "area_sqft": area_sqft,
        "amenities": sorted(amenities),
        "distance_to_metro_km": round(random.uniform(0.3, 6.0), 1),
        "builder_rating": round(random.uniform(3.5, 4.9), 1),
    }


def generate(count: int = 20) -> list[dict]:
    random.seed(42)  # reproducible
    return [_generate_property(i) for i in range(1, count + 1)]


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed property data for HomeMatch AI")
    parser.add_argument("--count", type=int, default=20, help="Number of properties to generate (default: 20)")
    args = parser.parse_args()

    properties = generate(args.count)
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(json.dumps(properties, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(properties)} properties to {DATA_FILE}")


if __name__ == "__main__":
    main()
