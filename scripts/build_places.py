"""Write data/places.csv: every destination with the coordinates and country
used for distances, climate and costs.

Originals come from data/raw/Destinations.xlsx (via build_data.py's lookups);
new destinations from data/raw/new_destinations.csv.

Run:  python scripts/build_places.py      (needs openpyxl, geonamescache)
"""
import csv
from pathlib import Path

import geonamescache

import build_data as bd

ROOT = Path(__file__).resolve().parents[1]

# Places where the name lookup finds the wrong town, or none: pinned by hand.
# Populations are approximate figures for the town itself.
PINNED = {
    "Zion": ("Springdale, Utah", "US", 37.1889, -112.9986, 600),
    "Cornwall": ("St Ives, Cornwall", "GB", 50.2083, -5.4908, 11000),
    "Siargao": ("General Luna, Siargao", "PH", 9.7836, 126.1578, 20000),
    "Boracay": ("Balabag, Boracay", "PH", 11.9674, 121.9248, 30000),
    "Monteverde": ("Santa Elena, Monteverde", "CR", 10.3175, -84.8253, 7000),
    "Paraty": ("Paraty", "BR", -23.2178, -44.7131, 40000),
}


def lookup(index, place, country):
    found = [c for c in index.get(bd._norm(place), []) if c["countrycode"] == country]
    if not found:
        raise LookupError(f"No match for {place}, {country}")
    best = max(found, key=lambda c: c["population"])
    return best["latitude"], best["longitude"], best["population"]


def main():
    gc = geonamescache.GeonamesCache(min_city_population=1000)
    index = bd.build_city_index(gc)
    rows = []

    import openpyxl
    ws = openpyxl.load_workbook(bd.RAW, data_only=True)["Sheet1"]
    for r in ws.iter_rows(min_row=2, values_only=True):
        if not r[0]:
            continue
        name = r[0].strip()
        search, country = bd.REPRESENTATIVE_PLACE.get(
            name, (bd.SEARCH_NAME.get(name, name), bd.COUNTRY_HINT.get(name)))
        found = [c for c in index.get(bd._norm(search), []) if not country or c["countrycode"] == country]
        best = max(found, key=lambda c: c["population"])
        rows.append({"destination": name, "located_at": search,
                     "country_code": best["countrycode"],
                     "lat": round(best["latitude"], 4), "lon": round(best["longitude"], 4),
                     "town_population": best["population"], "added": "2024"})

    with open(ROOT / "data" / "raw" / "new_destinations.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            name = r["destination"]
            if name in PINNED:
                place, country, lat, lon, pop = PINNED[name]
            else:
                place, country = r["place"], r["country"]
                lat, lon, pop = lookup(index, place, country)
            rows.append({"destination": name, "located_at": place, "country_code": country,
                         "lat": round(lat, 4), "lon": round(lon, 4),
                         "town_population": pop, "added": "2026"})

    names = [r["destination"] for r in rows]
    dupes = {n for n in names if names.count(n) > 1}
    if dupes:
        raise ValueError(f"Duplicate destinations: {sorted(dupes)}")
    rows.sort(key=lambda r: bd._norm(r["destination"]))
    bd.write_csv(ROOT / "data" / "places.csv", rows)
    print(f"Wrote {len(rows)} places.")


if __name__ == "__main__":
    main()
