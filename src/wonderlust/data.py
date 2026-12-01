"""Load destinations, climate and countries from the CSV files in data/."""

from __future__ import annotations

import csv
import unicodedata
from collections import defaultdict
from pathlib import Path

from .planner import SHORT, Airport, Destination, Origin

DATA_DIR = Path(__file__).resolve().parents[2] / "data"

# Common ways people type a country that differ from the names in the data.
COUNTRY_ALIASES = {
    "uk": "United Kingdom", "great britain": "United Kingdom",
    "britain": "United Kingdom", "england": "United Kingdom",
    "scotland": "United Kingdom", "wales": "United Kingdom",
    "northern ireland": "United Kingdom",
    "usa": "United States", "us": "United States", "america": "United States",
    "united states of america": "United States",
    "uae": "United Arab Emirates", "holland": "Netherlands",
    "the netherlands": "Netherlands", "czechia": "Czech Republic",
    "turkiye": "Turkey", "eswatini": "Swaziland", "cabo verde": "Cape Verde",
    "vatican": "Holy See", "vatican city": "Holy See",
    "palestine": "Palestine State", "korea": "South Korea",
}


def _key(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return " ".join(text.lower().replace("-", " ").split())


def load_climate(path: Path | None = None) -> dict[str, tuple[tuple[float, ...], tuple[int, ...]]]:
    path = path or DATA_DIR / "sources" / "climate_normals.csv"
    temp, rain = defaultdict(dict), defaultdict(dict)
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            temp[row["destination"]][row["month"]] = float(row["mean_temp_c"])
            rain[row["destination"]][row["month"]] = int(row["rain_mm"])
    return {name: (tuple(temp[name][m] for m in SHORT), tuple(rain[name][m] for m in SHORT))
            for name in temp}


def load_destinations(path: Path | None = None, climate_path: Path | None = None) -> list[Destination]:
    path = path or DATA_DIR / "destinations.csv"
    climate = load_climate(climate_path)
    out = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            temp, rain = climate[row["destination"]]
            out.append(Destination(
                name=row["destination"],
                country_code=row["country_code"],
                continent=row["continent"],
                lat=float(row["lat"]), lon=float(row["lon"]),
                types=(row["type_1"], row["type_2"]),
                fit={"romance": int(row["romance_fit"]), "family": int(row["family_fit"]),
                     "friends": int(row["friends_fit"]), "solo": int(row["solo_fit"])},
                price_level=float(row["price_level_index"]) if row["price_level_index"] else None,
                languages=tuple(l for l in row["languages"].split("|") if l),
                temp_c=temp, rain_mm=rain,
            ))
    return out


def load_airports(path: Path | None = None) -> dict[str, Airport]:
    path = path or DATA_DIR / "airports.csv"
    with open(path, newline="", encoding="utf-8") as f:
        return {r["iata"]: Airport(r["iata"], r["name"], float(r["lat"]), float(r["lon"]))
                for r in csv.DictReader(f)}


def load_origins(path: Path | None = None) -> dict[str, Origin]:
    """Country name -> where people from there fly from."""
    path = path or DATA_DIR / "countries.csv"
    airports = load_airports()
    with open(path, newline="", encoding="utf-8") as f:
        return {r["country"]: Origin(r["country"], r["country_code"], r["continent"],
                                     airports[r["main_airport"]], airports[r["hub"]])
                for r in csv.DictReader(f)}


def load_cities(path: Path | None = None) -> dict[str, list[dict]]:
    """Typed city name -> matching cities, biggest first."""
    path = path or DATA_DIR / "cities.csv"
    out: dict[str, list[dict]] = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            city = {"name": r["name"], "country_code": r["country_code"],
                    "lat": float(r["lat"]), "lon": float(r["lon"]), "population": int(r["population"])}
            for k in r["keys"].split("|"):
                out.setdefault(k, []).append(city)
    return out


# One city name in several countries: if the biggest is this many times
# bigger than the next, it's almost certainly the one meant.
CLEAR_WINNER = 10


def city_candidates(text: str, cities: dict[str, list[dict]], country_codes: dict[str, str] | None = None) -> list[dict]:
    """The biggest matching city in each country, biggest first.

    "London, Canada" picks the country. Where one city dwarfs the rest
    (London, UK against London, Ontario), only that one is returned.
    """
    name, _, country = text.partition(",")
    best: dict[str, dict] = {}
    for c in cities.get(_key(name).replace("'", ""), []):
        if c["country_code"] not in best or c["population"] > best[c["country_code"]]["population"]:
            best[c["country_code"]] = c
    found = sorted(best.values(), key=lambda c: -c["population"])
    if country.strip() and country_codes:
        wanted = country_codes.get(_key(country)) or country_codes.get(_key(COUNTRY_ALIASES.get(_key(country), "")))
        found = [c for c in found if c["country_code"] == wanted] or found
    if len(found) > 1 and found[0]["population"] >= CLEAR_WINNER * found[1]["population"]:
        found = found[:1]
    return found


def find_country(text: str, country_hubs) -> str | None:
    """Match what the user typed to a country name, ignoring case and accents."""
    wanted = _key(text)
    lookup = {_key(name): name for name in country_hubs}
    if wanted in lookup:
        return lookup[wanted]
    alias = COUNTRY_ALIASES.get(wanted)
    return alias if alias in country_hubs else None


def all_languages(destinations) -> list[str]:
    """Languages in the data, most widespread first (for menus)."""
    counts: dict[str, int] = {}
    for d in destinations:
        for lang in d.languages:
            counts[lang] = counts.get(lang, 0) + 1
    return sorted(counts, key=lambda l: (-counts[l], l))
