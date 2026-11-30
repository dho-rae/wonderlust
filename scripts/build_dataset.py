"""Assemble data/destinations.csv for Wonderlust v2.

Inputs (all in data/):
    places.csv                      300 destinations with coordinates
    raw/Destinations.xlsx           Rae's 2024 labels for the original 89
    raw/destination_labels_draft.csv vacation types for the 211 new places
    sources/price_level.csv         World Bank household price level (US = 100)
    sources/climate_normals.csv     NASA POWER monthly temperature and rainfall

Output:
    data/destinations.csv           one row per destination (climate stays in
                                    sources/climate_normals.csv)

Run:  python scripts/build_dataset.py     (needs openpyxl, geonamescache, pycountry)
"""

import csv
import math
from pathlib import Path

import geonamescache
import openpyxl
import pycountry

import companion_fit as cf

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
HUBS = {"BOS": (42.3656, -71.0096), "LHR": (51.4700, -0.4543),
        "IST": (41.2753, 28.7519), "SIN": (1.3644, 103.9915)}
COMPANIONS = ["romance", "family", "friends"]
FIT_WORD = {"Great": 1, "Good": 2, "Less suited": 3}

# Where the city's main language differs from the country's first-listed one.
LANGUAGE_OVERRIDES = {
    "Montreal": ["French", "English"], "Quebec City": ["French", "English"],
    "Bruges": ["Dutch", "French"], "Barcelona": ["Catalan", "Spanish"],
    "Mallorca": ["Catalan", "Spanish"], "Ibiza": ["Catalan", "Spanish"],
    "Valencia": ["Spanish", "Catalan"], "Hong Kong": ["Cantonese", "English"],
    "Macau": ["Cantonese", "Portuguese"], "Interlaken": ["German", "French"],
    "Zermatt": ["German", "French"], "Kerala": ["Malayalam", "English"],
    "Goa": ["Konkani", "English"], "Bali": ["Indonesian", "Balinese"],
}
# The language a visitor mostly hears is GeoNames' first-listed one, with
# these corrections; a second language is added only where a country is
# genuinely bilingual for visitors (not English as a tourist lingua franca).
FIRST_LANGUAGE = {"IN": "Hindi", "PR": "Spanish", "ZA": "English", "SG": "English", "ES": "Spanish", "ME": "Montenegrin",
                  "MG": "Malagasy", "VU": "Bislama", "TW": "Chinese", "CK": "English"}
SECOND_LANGUAGE = {
    "BE": "French", "CA": "French", "CH": "French", "FI": "Swedish", "HK": "English",
    "IN": "English", "LK": "Tamil", "MA": "French", "TN": "French", "LB": "French",
    "MT": "English", "KE": "Swahili", "TZ": "English", "PH": "English", "SG": "Chinese",
    "PK": "English", "MY": "English", "NZ": "Maori", "PE": "Quechua", "BO": "Quechua",
    "US": "Spanish", "PR": "English", "SC": "French", "MG": "French", "SN": "Wolof",
    "ZA": "Zulu", "NA": "Afrikaans", "PF": "Tahitian", "MO": "Portuguese",
    "CW": "Papiamento", "FJ": "Fijian", "RW": "English", "CK": "Maori",
    "ET": "English", "NG": "Yoruba", "VU": "French",
}
LANGUAGE_NAMES = {"ber": "Tamazight", "zh": "Chinese", "cmn": "Chinese", "yue": "Cantonese",
                  "sw": "Swahili", "fil": "Filipino", "ms": "Malay",
                  "oc": "Occitan", "el": "Greek", "ne": "Nepali"}


def language_name(code):
    base = code.split("-")[0]
    if base in LANGUAGE_NAMES:
        return LANGUAGE_NAMES[base]
    lang = (pycountry.languages.get(alpha_2=base) if len(base) == 2
            else pycountry.languages.get(alpha_3=base))
    if lang is None:
        return None
    return lang.name.split(" (")[0].split(";")[0]


def country_languages(gc):
    out = {}
    for c in gc.get_countries().values():
        names = []
        for code in filter(None, c["languages"].split(",")):
            name = language_name(code)
            if name and name not in names:
                names.append(name)
        if not names:
            continue
        first = FIRST_LANGUAGE.get(c["iso"], names[0])
        second = SECOND_LANGUAGE.get(c["iso"])
        out[c["iso"]] = [first] + ([second] if second and second != first else [])
    return out


def haversine_km(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * 6371 * math.asin(math.sqrt(h))


def main():
    places = list(csv.DictReader(open(DATA / "places.csv", encoding="utf-8")))
    prices = {r["iso2"]: r for r in csv.DictReader(open(DATA / "sources" / "price_level.csv", encoding="utf-8"))}
    climate_names = {r["destination"] for r in csv.DictReader(open(DATA / "sources" / "climate_normals.csv", encoding="utf-8"))}

    ws = openpyxl.load_workbook(DATA / "raw" / "Destinations.xlsx", data_only=True)["Sheet1"]
    rae = {}
    for r in ws.iter_rows(min_row=2, values_only=True):
        if r[0]:
            rae[r[0].strip()] = {"type_1": r[1], "type_2": r[2],
                                 "romance": int(r[12]), "family": int(r[13]), "friends": int(r[14])}
    drafts = {r["Destination"]: r for r in csv.DictReader(open(DATA / "raw" / "destination_labels_draft.csv", encoding="utf-8"))}

    gc = geonamescache.GeonamesCache()
    langs = country_languages(gc)
    cities = cf.big_cities()

    rows = []
    for p in places:
        name = p["destination"]
        if name in rae:
            t1, t2 = rae[name]["type_1"], rae[name]["type_2"]
        else:
            t1, t2 = drafts[name]["Vacation type 1"], drafts[name]["Vacation type 2"]
        price = prices.get(p["country_code"])
        price_level = round(float(price["price_level_index"]), 1) if price else None
        remote = cf.is_remote(p, cities)
        latlon = (float(p["lat"]), float(p["lon"]))
        rows.append({
            "destination": name, "country_code": p["country_code"], "located_at": p["located_at"],
            "lat": p["lat"], "lon": p["lon"], "type_1": t1, "type_2": t2,
            "price_level_index": price_level if price_level is not None else "",
            "price_year": price["year"] if price else "",
            "languages": "|".join(LANGUAGE_OVERRIDES.get(name, langs.get(p["country_code"], []))),
            "remote": int(remote), "town_population": p["town_population"],
            **{f"km_from_{h}": round(haversine_km(latlon, c)) for h, c in HUBS.items()},
            "added": p["added"],
            "_scores": {c: cf.score(c, name, t1, t2, remote, price_level) for c in [*COMPANIONS, "solo"]},
        })
        if name not in climate_names:
            raise ValueError(f"No climate data for {name}")

    # Band by rank so new places get Rae's own mix of Great / Good / Less suited.
    # Solo has no labels of Rae's, so it follows her friends mix, for all 300.
    originals = [r for r in rows if r["destination"] in rae]
    new = [r for r in rows if r["destination"] not in rae]

    def items(group, c):
        return [(r["destination"], r["_scores"][c],
                 cf.tiebreak(c, r["type_1"], r["price_level_index"] or None)) for r in group]

    agreement = {}
    for c in [*COMPANIONS, "solo"]:
        labels = [rae[r["destination"]]["friends" if c == "solo" else c] for r in originals]
        new_bands = cf.rank_bands(items(new, c), labels)
        old_bands = cf.rank_bands(items(originals, c), labels)
        for r in new:
            r[f"{c}_fit"] = new_bands[r["destination"]]
        for r in originals:
            r[f"{c}_fit"] = old_bands[r["destination"]] if c == "solo" else rae[r["destination"]][c]
        if c != "solo":
            agreement[c] = sum(old_bands[r["destination"]] == rae[r["destination"]][c] for r in originals)

    for r in rows:
        r["fit_source"] = "Rae 2024 (solo by rule)" if r["destination"] in rae else "rules"
        del r["_scores"]

    cols = ["destination", "country_code", "located_at", "lat", "lon", "type_1", "type_2",
            "romance_fit", "family_fit", "friends_fit", "solo_fit", "fit_source",
            "price_level_index", "price_year", "languages", "remote", "town_population",
            "km_from_BOS", "km_from_LHR", "km_from_IST", "km_from_SIN", "added"]
    with open(DATA / "destinations.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows)} destinations.")
    for c in COMPANIONS:
        print(f"  {c}: rules give the same label as Rae for {agreement[c]}/{len(originals)} of her places")


if __name__ == "__main__":
    main()
