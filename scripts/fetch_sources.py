"""Download the open data Wonderlust v2 is built on.

Reads data/places.csv and writes:

    data/sources/climate_normals.csv   monthly mean temperature and rainfall
                                       for every destination (NASA POWER)
    data/sources/price_level.csv       price level index by country (US = 100)
                                       (World Bank, PA.NUS.PRVT.PLI)
    data/sources/fetch_log.json        when it ran and what period the data covers

Standard library only; run from the repo folder:

    python3 scripts/fetch_sources.py

It's safe to stop and rerun: places already downloaded are skipped.
To download some places again (say their coordinates changed):

    python3 scripts/fetch_sources.py --refresh Porto "Lake Bled"
Sources and licences are listed in the README.
"""

import csv
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLACES = ROOT / "data" / "places.csv"
OUT = ROOT / "data" / "sources"

POWER_URL = ("https://power.larc.nasa.gov/api/temporal/climatology/point"
             "?parameters=T2M,PRECTOTCORR&community=RE"
             "&latitude={lat}&longitude={lon}&format=JSON")
# Price level index for household consumption (US = 100): what everyday
# things cost compared with the US. mrnev=1 asks for each country's most
# recent value. (PA.NUS.PPPC.RF, the GDP-wide ratio, has been archived.)
WORLD_BANK_URLS = [
    "https://api.worldbank.org/v2/country/all/indicator/PA.NUS.PRVT.PLI?format=json&per_page=500&mrnev=1",
    "https://api.worldbank.org/v2/country/all/indicator/PA.NUS.PRVT.PLI?format=json&per_page=500&mrnev=1&source=2",
]
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN",
          "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
DAYS_IN_MONTH = [31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def get_json(url, tries=4):
    for attempt in range(1, tries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "wonderlust-portfolio/2.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.load(resp)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as err:
            if attempt == tries:
                raise
            wait = 5 * attempt
            print(f"    retrying in {wait}s ({err})")
            time.sleep(wait)


def drop_places(path, names):
    """Remove these destinations' rows so they are downloaded again."""
    if not path.exists() or not names:
        return
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        keep = [row for row in reader if row["destination"] not in names]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(keep)
    print(f"Will download again: {', '.join(sorted(names))}")


def fetch_climate(places):
    path = OUT / "climate_normals.csv"
    done = set()
    if path.exists():
        with open(path, newline="", encoding="utf-8") as f:
            done = {row["destination"] for row in csv.DictReader(f)}
    todo = [p for p in places if p["destination"] not in done]
    print(f"Climate: {len(done)} already saved, {len(todo)} to download.")

    new_file = not path.exists()
    period = None
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(["destination", "month", "mean_temp_c", "rain_mm"])
        for i, p in enumerate(todo, 1):
            data = get_json(POWER_URL.format(lat=p["lat"], lon=p["lon"]))
            values = data["properties"]["parameter"]
            header = data.get("header", {})
            period = header  # kept whole: it says which years the averages cover
            for m, days in zip(MONTHS, DAYS_IN_MONTH):
                rain_per_day = values["PRECTOTCORR"][m]
                writer.writerow([p["destination"], m.title(),
                                 round(values["T2M"][m], 1),
                                 round(rain_per_day * days)])
            f.flush()
            print(f"  [{i}/{len(todo)}] {p['destination']}")
            time.sleep(0.5)  # be polite to a free public service
    return period


def world_bank_rows(url):
    """All pages of a World Bank API answer, or raise with the API's own message."""
    rows, page, pages, meta = [], 1, 1, {}
    while page <= pages:
        answer = get_json(f"{url}&page={page}")
        if not isinstance(answer, list) or len(answer) < 2 or answer[1] is None:
            raise ValueError(f"World Bank said: {json.dumps(answer)[:400]}")
        meta, chunk = answer
        rows.extend(chunk)
        pages = int(meta.get("pages", 1))
        page += 1
    return meta, rows


def fetch_price_levels():
    print("Price levels: downloading from the World Bank...")
    for url in WORLD_BANK_URLS:
        try:
            meta, rows = world_bank_rows(url)
            break
        except ValueError as err:
            print(f"  that request didn't work: {err}")
    else:
        sys.exit("The World Bank requests all failed. Check the messages above and try again later.")

    path = OUT / "price_level.csv"
    kept = 0
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["iso2", "iso3", "country", "year", "price_level_index"])
        for r in rows:
            if r.get("value") is None:
                continue
            writer.writerow([r["country"]["id"], r["countryiso3code"], r["country"]["value"],
                             r["date"], r["value"]])
            kept += 1
    print(f"  saved {kept} values (World Bank last updated {meta.get('lastupdated', '?')}).")
    return meta.get("lastupdated")


def main():
    if not PLACES.exists():
        sys.exit("Can't find data/places.csv. Run this from the wonderlust folder.")
    OUT.mkdir(parents=True, exist_ok=True)
    with open(PLACES, newline="", encoding="utf-8") as f:
        places = list(csv.DictReader(f))

    refresh = set(sys.argv[sys.argv.index("--refresh") + 1:]) if "--refresh" in sys.argv else set()
    unknown = refresh - {p["destination"] for p in places}
    if unknown:
        sys.exit(f"Not in data/places.csv: {', '.join(sorted(unknown))}")
    drop_places(OUT / "climate_normals.csv", refresh)
    period = fetch_climate(places)
    wb_updated = fetch_price_levels()

    log_path = OUT / "fetch_log.json"
    log = json.loads(log_path.read_text()) if log_path.exists() else {}
    log.update({"fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "places": len(places),
                "world_bank_last_updated": wb_updated})
    if period:
        log["nasa_power_header"] = period
    log_path.write_text(json.dumps(log, indent=2))
    print("All done. Now run the build scripts.")


if __name__ == "__main__":
    main()
