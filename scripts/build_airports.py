"""Work out which airport each traveller flies from.

Rules (Rae, 30 Nov 2026):
- A destination in your own country is a domestic flight from your
  country's main airport.
- A destination on your own continent is a direct flight from your
  country's main airport.
- Anywhere else, you fly from the nearest of the world's big international
  hubs (the HUBS list below).

A country's main airport: among large airports with scheduled flights
within 100 km of its biggest city, a world hub if there is one, otherwise
the one with the longest runway (long-haul airports need long runways;
OurAirports has no passenger numbers). Countries without one use their
nearest large airport at home, then their own medium airport, then the
nearest large airport across a border.

Writes:
    data/airports.csv    every airport used (hubs and main airports)
    data/countries.csv   country, its code and continent, main airport, hub

Airport data: OurAirports (public domain), downloaded to data/raw/ourairports.csv
on first run. Run:  python scripts/build_airports.py   (needs geonamescache, openpyxl)
"""

import csv
import math
import urllib.request
from pathlib import Path

import geonamescache
import openpyxl

import build_data as bd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "ourairports.csv"
RUNWAYS = ROOT / "data" / "raw" / "ourairports_runways.csv"
SOURCE = "https://raw.githubusercontent.com/davidmegginson/ourairports-data/main/"
NEAR_CITY_KM = 100

# Where the rule picks the wrong airport, by country code, and why.
MAIN_AIRPORT_OVERRIDES = {
    "GH": "ACC",  # Accra is the international airport (GeoNames lists Kumasi as biggest)
    "TZ": "DAR",  # Dar es Salaam, not Zanzibar
    "FJ": "NAN",  # Nadi is Fiji's international airport
    "RU": "SVO",  # Moscow Sheremetyevo
    "CY": "LCA",  # Larnaca is the island's international airport
    "PS": "AMM",  # the usual route out is via Amman
}

# The world's big international hubs, by IATA code.
HUBS = ["LHR", "AMS", "CDG", "FRA", "MUC", "MAD", "FCO", "IST", "DXB", "DOH",
        "CAI", "ADD", "JNB", "DEL", "BOM", "SIN", "KUL", "BKK", "HKG", "PVG",
        "PEK", "ICN", "HND", "SYD", "JFK", "ATL", "ORD", "LAX", "YYZ", "MEX",
        "BOG", "GRU"]


def km(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * 6371 * math.asin(math.sqrt(h))


def download(path, name):
    if not path.exists():
        print(f"Downloading OurAirports {name}...")
        path.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(SOURCE + name, path)


def load_airports():
    download(RAW, "airports.csv")
    download(RUNWAYS, "runways.csv")
    longest = {}
    with open(RUNWAYS, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["length_ft"]:
                longest[r["airport_ident"]] = max(longest.get(r["airport_ident"], 0), int(r["length_ft"]))
    with open(RAW, newline="", encoding="utf-8") as f:
        out = [a for a in csv.DictReader(f)
               if a["scheduled_service"] == "yes" and a["iata_code"]
               and a["type"] in ("large_airport", "medium_airport")]
    for a in out:
        a["runway_ft"] = longest.get(a["ident"], 0)
    return out


def main():
    airports = load_airports()
    by_iata = {a["iata_code"]: a for a in airports}
    pos = lambda a: (float(a["latitude_deg"]), float(a["longitude_deg"]))  # noqa: E731

    gc = geonamescache.GeonamesCache(min_city_population=1000)
    geo_countries = {bd._norm(c["name"]): c for c in gc.get_countries().values()}
    biggest_city = {}
    for c in gc.get_cities().values():
        cc = c["countrycode"]
        if cc not in biggest_city or c["population"] > biggest_city[cc]["population"]:
            biggest_city[cc] = c

    ws = openpyxl.load_workbook(bd.RAW, data_only=True)["Nearest Departure City"]
    used, rows = set(), []
    for name, _old in ws.iter_rows(values_only=True):
        if not name:
            continue
        name = name.strip()
        country = geo_countries[bd._norm(bd.COUNTRY_ALIASES.get(name, name))]
        cc = country["iso"]
        city = biggest_city[cc]
        here = (city["latitude"], city["longitude"])

        def nearest(cands):
            return min(cands, key=lambda a: km(here, pos(a))) if cands else None

        large_home = [a for a in airports if a["iso_country"] == cc and a["type"] == "large_airport"]
        near_city = [a for a in large_home if km(here, pos(a)) <= NEAR_CITY_KM]
        hubs_near = [a for a in near_city if a["iata_code"] in HUBS]
        main_airport = (nearest(hubs_near)
                        or (max(near_city, key=lambda a: a["runway_ft"]) if near_city else None)
                        or nearest(large_home)
                        or nearest([a for a in airports if a["iso_country"] == cc])
                        or nearest([a for a in airports if a["type"] == "large_airport"]))
        if cc in MAIN_AIRPORT_OVERRIDES:
            main_airport = by_iata[MAIN_AIRPORT_OVERRIDES[cc]]
        hub = min(HUBS, key=lambda h: km(here, pos(by_iata[h])))
        used.update({main_airport["iata_code"], hub})
        rows.append({"country": name, "country_code": cc, "continent": country["continentcode"],
                     "main_airport": main_airport["iata_code"], "hub": hub})

    rows.sort(key=lambda r: bd._norm(r["country"]))
    bd.write_csv(ROOT / "data" / "countries.csv", rows)
    bd.write_csv(ROOT / "data" / "airports.csv", [
        {"iata": a["iata_code"], "name": a["name"], "city": a["municipality"],
         "country_code": a["iso_country"], "lat": round(float(a["latitude_deg"]), 4),
         "lon": round(float(a["longitude_deg"]), 4), "is_hub": int(a["iata_code"] in HUBS)}
        for a in sorted((by_iata[i] for i in used | set(HUBS)), key=lambda a: a["iata_code"])])
    print(f"Wrote {len(rows)} countries and {len(used | set(HUBS))} airports.")


if __name__ == "__main__":
    main()
