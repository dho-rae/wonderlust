"""Export the data for the web page, plus test cases for the JS port.

Writes:
    docs/data/destinations.json
    docs/data/countries.json
    tests/golden_cases.json   (Python's answers the JS version must reproduce)

Run:  python scripts/export_web.py      (needs geonamescache, for country names)
"""

import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from wonderlust.data import all_languages, load_destinations, load_origins  # noqa: E402
from wonderlust.planner import CRITERIA, Preferences, price_band, recommend  # noqa: E402


import geonamescache  # noqa: E402

COUNTRY_NAMES = {c["iso"]: c["name"] for c in geonamescache.GeonamesCache().get_countries().values()}
COUNTRY_NAMES.update({"US": "USA", "GB": "UK", "AE": "UAE", "NL": "Netherlands", "CZ": "Czechia"})


def destination_json(d):
    return {"name": d.name, "country": COUNTRY_NAMES.get(d.country_code, d.country_code),
            "countryCode": d.country_code, "continent": d.continent, "lat": d.lat, "lon": d.lon,
            "priceBand": price_band(d), "types": list(d.types), "fit": d.fit,
            "price": d.price_level, "languages": list(d.languages),
            "temp": list(d.temp_c), "rain": list(d.rain_mm)}


def airport_json(a):
    return {"iata": a.iata, "name": a.name, "lat": a.lat, "lon": a.lon}


PRICES = {}
with open(ROOT / "data" / "sources" / "price_level.csv", encoding="utf-8") as f:
    import csv as _csv
    for row in _csv.DictReader(f):
        PRICES[row["iso2"]] = round(float(row["price_level_index"]), 1)


def origin_json(o):
    return {"country": o.country, "code": o.country_code, "continent": o.continent,
            "price": PRICES.get(o.country_code), "main": airport_json(o.main), "hub": airport_json(o.hub)}


# Some cases start from a city, to check places at home are left out.
HOMES = {"United Kingdom": (51.5074, -0.1278), "Kenya": (-1.2833, 36.8167)}


def golden_cases(dests, origins):
    cases = []
    for (first, second), month, companions, trip, hub, types, budget, season, language in itertools.product(
            itertools.permutations(CRITERIA, 2),
            [(), ("January",), ("July", "August")],
            ["friends"],
            ["weekend", "long"],
            ["United Kingdom", "United States", "Kenya"],
            [("Gastronomy", "Cultural Immersion")],
            ["tight", "flexible"],
            ["hot", "cold"],
            ["Spanish"]):
        home = HOMES.get(hub)
        p = Preferences(trip_length=trip, origin=origins[hub], priorities=(first, second), months=month, home=home,
                        types=types, budget=budget, season=season, language=language,
                        companions=companions)
        cases.append({
            "prefs": {"tripLength": trip, "country": hub, "home": list(home) if home else None,
                      "priorities": [first, second],
                      "months": list(month), "types": list(types), "budget": budget,
                      "season": season, "language": language, "companions": companions},
            "expected": [[r.name, r.total, r.route.kind, r.route.airport.iata, r.route.km, list(r.best_months)]
                         for r in recommend(dests, p)[:10]],
        })
    return cases


def main():
    dests = load_destinations()
    origins = load_origins()
    out = ROOT / "docs" / "data"
    out.mkdir(parents=True, exist_ok=True)
    (out / "destinations.json").write_text(
        json.dumps({"languages": all_languages(dests),
                    "destinations": [destination_json(d) for d in dests]},
                   ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out / "countries.json").write_text(
        json.dumps({name: origin_json(o) for name, o in origins.items()},
                   ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    cases = golden_cases(dests, origins)
    (ROOT / "tests" / "golden_cases.json").write_text(
        json.dumps(cases, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Exported {len(dests)} destinations and {len(cases)} test cases.")


if __name__ == "__main__":
    main()
