"""Build the clean data files from the original spreadsheet.

Reads data/raw/Destinations.xlsx (the hand-built sheet from the course
project) and writes:

    data/destinations.csv   one row per destination
    data/countries.csv      departure country -> nearest hub airport
    docs/data/*.json        the same data for the web page

Hub distances are worked out from coordinates (GeoNames, via the
geonamescache package) rather than the hand-ranked columns in the sheet,
which had several cities ranked against the wrong hub.

Run:  python scripts/build_data.py
Needs: openpyxl, geonamescache (see requirements-dev.txt)
"""

from __future__ import annotations

import csv
import json
import math
import unicodedata
from pathlib import Path

import geonamescache
import openpyxl

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "Destinations.xlsx"

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]

# Hub airports (coordinates of the airport itself).
HUBS = {
    "BOS": ("Boston Logan", 42.3656, -71.0096),
    "LHR": ("London Heathrow", 51.4700, -0.4543),
    "IST": ("Istanbul", 41.2753, 28.7519),
    "SIN": ("Singapore Changi", 1.3644, 103.9915),
}

# Some destinations are regions or islands rather than towns. Each one is
# placed at the town travellers usually fly into or base themselves in.
REPRESENTATIVE_PLACE = {
    "Algarve": ("Faro", "PT"),
    "Bali": ("Denpasar", "ID"),
    "Bora Bora": ("Papeete", "PF"),
    "Borneo": ("Kota Kinabalu", "MY"),
    "Dolomites": ("Cortina d'Ampezzo", "IT"),
    "Goa": ("Panaji", "IN"),
    "Gran Canaria": ("Las Palmas de Gran Canaria", "ES"),
    "Lake Como": ("Como", "IT"),
    "Napa Valley": ("Napa", "US"),
    "Palawan": ("Puerto Princesa", "PH"),
    "Patagonia": ("El Calafate", "AR"),
    "Santorini": ("Firá", "GR"),
    "Taghazout": ("Agadir", "MA"),
    "Tuscany": ("Florence", "IT"),
}
# Destinations that need a country hint to find the right town.
COUNTRY_HINT = {
    "Aspen": "US", "Banff": "CA", "Bruges": "BE", "Cancun": "MX", "Capri": "IT",
    "Dublin": "IE", "Granada": "ES", "Porto": "PT", "Ho Chi Minh": "VN", "Koh Samui": "TH",
    "London": "GB", "Marrakech": "MA", "Monte Carlo": "MC", "Naples": "IT",
    "Queenstown": "NZ", "Santa Barbara": "US", "Santa Fe": "US",
    "Seville": "ES", "Valencia": "ES", "Vancouver": "CA", "Venice": "IT",
    "Whistler": "CA",
}
SEARCH_NAME = {"Ho Chi Minh": "Ho Chi Minh City", "Koh Samui": "Ko Samui",
               "Monte Carlo": "Monte-Carlo", "Marrakech": "Marrakesh",
               "Bruges": "Brugge", "Seville": "Sevilla"}

# Country names in the sheet that GeoNames spells differently.
COUNTRY_ALIASES = {
    "Cape Verde": "Cabo Verde",
    "Congo": "Republic of the Congo",
    "Czech Republic": "Czechia",
    "Holy See": "Vatican",
    "Netherlands": "The Netherlands",
    "Palestine State": "Palestinian Territory",
    "Swaziland": "Eswatini",
}

TYPES = {"a": "Luxury Escape", "b": "Wellness", "c": "Urban Nightscape",
         "d": "Gastronomy", "e": "Cultural Immersion",
         "f": "Adventure Tourism", "g": "Nature Retreat"}


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return text.lower().replace("-", " ").strip()


def haversine_km(lat1, lon1, lat2, lon2) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (lat1, lon1, lat2, lon2))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * 6371 * math.asin(math.sqrt(h))


def _months(cell) -> list[str]:
    if not cell:
        return []
    months = [m.strip() for m in str(cell).split(",") if m.strip()]
    bad = [m for m in months if m not in MONTHS]
    if bad:
        raise ValueError(f"Unknown month name(s): {bad}")
    return sorted(months, key=MONTHS.index)


def build_city_index(gc):
    index: dict[str, list[dict]] = {}
    for city in gc.get_cities().values():
        for name in [city["name"], *city.get("alternatenames", [])]:
            if name:
                index.setdefault(_norm(name), []).append(city)
    return index


def locate(name, index):
    search, country = REPRESENTATIVE_PLACE.get(
        name, (SEARCH_NAME.get(name, name), COUNTRY_HINT.get(name)))
    found = index.get(_norm(search), [])
    if country:
        found = [c for c in found if c["countrycode"] == country]
    if not found:
        raise LookupError(f"No coordinates found for {name!r} ({search})")
    best = max(found, key=lambda c: c["population"])
    return search, best["latitude"], best["longitude"]


def read_destinations(index):
    ws = openpyxl.load_workbook(RAW, data_only=True)["Sheet1"]
    rows = []
    for r in ws.iter_rows(min_row=2, values_only=True):
        name = r[0]
        if not name:
            continue
        name = name.strip()
        t1, t2 = r[3], r[4]
        if TYPES[t1] != r[1] or TYPES[t2] != r[2]:
            raise ValueError(f"{name}: type letters and labels disagree")
        place, lat, lon = locate(name, index)
        dist = {hub: round(haversine_km(lat, lon, h[1], h[2]))
                for hub, h in HUBS.items()}
        rows.append({
            "destination": name,
            "type_1": TYPES[t1],
            "type_2": TYPES[t2],
            "hot_months": "|".join(_months(r[5])),
            "cold_months": "|".join(_months(r[6])),
            "low_budget_months": "|".join(_months(r[7])),
            "romance_fit": int(r[12]),
            "family_fit": int(r[13]),
            "friends_fit": int(r[14]),
            "located_at": place,
            "lat": round(lat, 4),
            "lon": round(lon, 4),
            **{f"km_from_{hub}": d for hub, d in dist.items()},
        })
    return sorted(rows, key=lambda row: _norm(row["destination"]))


def read_countries(gc, index):
    ws = openpyxl.load_workbook(RAW, data_only=True)["Nearest Departure City"]
    geo_countries = {_norm(c["name"]): c for c in gc.get_countries().values()}
    out = []
    for name, _old_hub in ws.iter_rows(values_only=True):
        if not name:
            continue
        name = name.strip()
        country = geo_countries.get(_norm(COUNTRY_ALIASES.get(name, name)))
        if country is None:
            raise LookupError(f"Country not in GeoNames: {name!r}")
        capital = [c for c in index.get(_norm(country["capital"]), [])
                   if c["countrycode"] == country["iso"]]
        if capital:
            cap = max(capital, key=lambda c: c["population"])
            lat, lon = cap["latitude"], cap["longitude"]
        else:  # micro-states whose capital is below the population cut-off
            cities = [c for c in gc.get_cities().values()
                      if c["countrycode"] == country["iso"]]
            cap = max(cities, key=lambda c: c["population"])
            lat, lon = cap["latitude"], cap["longitude"]
        dists = {hub: haversine_km(lat, lon, h[1], h[2]) for hub, h in HUBS.items()}
        hub = min(dists, key=dists.get)
        out.append({"country": name, "hub": hub,
                    "km_to_hub": round(dists[hub])})
    return sorted(out, key=lambda row: _norm(row["country"]))


def write_csv(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    gc = geonamescache.GeonamesCache(min_city_population=1000)
    index = build_city_index(gc)
    destinations = read_destinations(index)
    countries = read_countries(gc, index)
    write_csv(ROOT / "data" / "destinations.csv", destinations)
    write_csv(ROOT / "data" / "countries.csv", countries)
    print(f"Wrote {len(destinations)} destinations and {len(countries)} countries.")


if __name__ == "__main__":
    main()
