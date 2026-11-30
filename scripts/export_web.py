"""Export the CSV data for the web page, plus test cases for the JS port.

Writes:
    docs/data/destinations.json
    docs/data/countries.json
    tests/golden_cases.json   (Python results the JS version must reproduce)

Run:  python scripts/export_web.py      (standard library only)
"""

import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from wonderlust.data import load_country_hubs, load_destinations  # noqa: E402
from wonderlust.planner import CRITERIA, MONTHS, Preferences, recommend  # noqa: E402


def destination_json(d):
    by_month = lambda ms: sorted(ms, key=MONTHS.index)  # noqa: E731
    return {"name": d.name, "types": list(d.types),
            "hot": by_month(d.hot_months), "cold": by_month(d.cold_months),
            "lowBudget": by_month(d.low_budget_months),
            "fit": d.fit, "km": d.km_from}


def golden_cases(dests):
    cases = []
    for (first, second), month, companions, types, (hub, budget), season in itertools.product(
            itertools.permutations(CRITERIA, 2),
            [None, "January", "July"],
            [None, "family"],
            [("Wellness", "Nature Retreat"), ("Cultural Immersion", "Gastronomy")],
            [("LHR", "tight"), ("SIN", "moderate"), ("BOS", "tight")],
            ["hot", "cold"]):
        prefs = Preferences(priorities=(first, second), month=month, types=types,
                            hub=hub, budget=budget, season=season,
                            companions=companions)
        cases.append({
            "prefs": {"priorities": [first, second], "month": month,
                      "types": list(types), "hub": hub, "budget": budget,
                      "season": season, "companions": companions},
            "expected": [[r.name, list(r.suggested_months), r.note]
                         for r in recommend(dests, prefs)],
        })
    return cases


def main():
    dests = load_destinations()
    out = ROOT / "docs" / "data"
    out.mkdir(parents=True, exist_ok=True)
    (out / "destinations.json").write_text(
        json.dumps([destination_json(d) for d in dests], ensure_ascii=False, indent=1),
        encoding="utf-8")
    (out / "countries.json").write_text(
        json.dumps(load_country_hubs(), ensure_ascii=False, indent=1), encoding="utf-8")
    cases = golden_cases(dests)
    (ROOT / "tests" / "golden_cases.json").write_text(
        json.dumps(cases, ensure_ascii=False), encoding="utf-8")
    print(f"Exported {len(dests)} destinations and {len(cases)} test cases.")


if __name__ == "__main__":
    main()
