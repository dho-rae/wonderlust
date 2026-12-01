"""Cities people can say they're flying from.

Writes data/cities.csv (and docs/data/cities.json for the web page): every
city of 50,000 people or more in GeoNames, with the names it can be typed
as. A city matches its own name, or a short form that is the start of its
full name ("Newcastle" for Newcastle upon Tyne). Other alternative names
are left out: they match the wrong places ("Paris" would find Parys).

Run:  python scripts/build_cities.py      (needs geonamescache)
"""

import csv
import json
import unicodedata
from pathlib import Path

import geonamescache

ROOT = Path(__file__).resolve().parents[1]
MIN_POPULATION = 50_000


def key(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return " ".join(text.lower().replace("-", " ").replace("'", "").split())


def main():
    gc = geonamescache.GeonamesCache(min_city_population=15000)
    countries = {c["iso"] for c in gc.get_countries().values()}
    rows = []
    for c in gc.get_cities().values():
        if c["population"] < MIN_POPULATION or c["countrycode"] not in countries:
            continue
        full = key(c["name"])
        keys = {full}
        for alt in c.get("alternatenames", []):
            k = key(alt)
            if k and full.startswith(k + " "):
                keys.add(k)
        rows.append({"name": c["name"], "country_code": c["countrycode"],
                     "lat": round(c["latitude"], 4), "lon": round(c["longitude"], 4),
                     "population": c["population"], "keys": "|".join(sorted(keys))})
    rows.sort(key=lambda r: (-r["population"], r["name"]))
    with open(ROOT / "data" / "cities.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    web = [[r["name"], r["country_code"], r["lat"], r["lon"], r["keys"].split("|"), r["population"]] for r in rows]
    (ROOT / "docs" / "data" / "cities.json").write_text(
        json.dumps(web, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {len(rows)} cities.")


if __name__ == "__main__":
    main()
