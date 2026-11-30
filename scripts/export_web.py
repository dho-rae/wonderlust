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

from wonderlust.data import all_languages, load_country_hubs, load_destinations  # noqa: E402
from wonderlust.planner import CRITERIA, Preferences, price_band, recommend  # noqa: E402


import geonamescache  # noqa: E402

COUNTRY_NAMES = {c["iso"]: c["name"] for c in geonamescache.GeonamesCache().get_countries().values()}
COUNTRY_NAMES.update({"US": "USA", "GB": "UK", "AE": "UAE", "NL": "Netherlands", "CZ": "Czechia"})


def destination_json(d):
    return {"name": d.name, "country": COUNTRY_NAMES.get(d.country_code, d.country_code),
            "priceBand": price_band(d), "types": list(d.types), "fit": d.fit,
            "price": d.price_level, "languages": list(d.languages), "km": d.km_from,
            "temp": list(d.temp_c), "rain": list(d.rain_mm)}


def golden_cases(dests):
    cases = []
    for (first, second), month, companions, trip, hub, types, budget, season, language in itertools.product(
            itertools.permutations(CRITERIA, 2),
            [(), ("March",), ("July", "August")],
            ["solo", "family"],
            ["weekend", "long"],
            ["LHR", "SIN"],
            [("Gastronomy", "Cultural Immersion")],
            ["tight", "flexible"],
            ["hot", "cold"],
            ["Spanish"]):
        p = Preferences(trip_length=trip, hub=hub, priorities=(first, second), months=month,
                        types=types, budget=budget, season=season, language=language,
                        companions=companions)
        cases.append({
            "prefs": {"tripLength": trip, "hub": hub, "priorities": [first, second],
                      "months": list(month), "types": list(types), "budget": budget,
                      "season": season, "language": language, "companions": companions},
            "expected": [[r.name, r.total, list(r.best_months)] for r in recommend(dests, p)[:15]],
        })
    return cases


def main():
    dests = load_destinations()
    out = ROOT / "docs" / "data"
    out.mkdir(parents=True, exist_ok=True)
    (out / "destinations.json").write_text(
        json.dumps({"languages": all_languages(dests),
                    "destinations": [destination_json(d) for d in dests]},
                   ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out / "countries.json").write_text(
        json.dumps(load_country_hubs(), ensure_ascii=False, indent=1), encoding="utf-8")
    cases = golden_cases(dests)
    (ROOT / "tests" / "golden_cases.json").write_text(
        json.dumps(cases, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Exported {len(dests)} destinations and {len(cases)} test cases.")


if __name__ == "__main__":
    main()
