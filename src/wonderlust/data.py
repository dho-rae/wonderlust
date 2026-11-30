"""Load the destination and country data from the CSV files in data/."""

from __future__ import annotations

import csv
import unicodedata
from pathlib import Path

from .planner import HUBS, Destination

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


def _months(cell: str) -> frozenset[str]:
    return frozenset(m for m in cell.split("|") if m)


def load_destinations(path: Path | None = None) -> list[Destination]:
    path = path or DATA_DIR / "destinations.csv"
    with open(path, newline="", encoding="utf-8") as f:
        return [
            Destination(
                name=row["destination"],
                types=(row["type_1"], row["type_2"]),
                hot_months=_months(row["hot_months"]),
                cold_months=_months(row["cold_months"]),
                low_budget_months=_months(row["low_budget_months"]),
                fit={"romance": int(row["romance_fit"]),
                     "family": int(row["family_fit"]),
                     "friends": int(row["friends_fit"])},
                km_from={hub: int(row[f"km_from_{hub}"]) for hub in HUBS},
            )
            for row in csv.DictReader(f)
        ]


def load_country_hubs(path: Path | None = None) -> dict[str, str]:
    """Map of country name -> nearest hub airport code."""
    path = path or DATA_DIR / "countries.csv"
    with open(path, newline="", encoding="utf-8") as f:
        return {row["country"]: row["hub"] for row in csv.DictReader(f)}


def find_country(text: str, country_hubs: dict[str, str]) -> str | None:
    """Match what the user typed to a country name, ignoring case and accents."""
    wanted = _key(text)
    lookup = {_key(name): name for name in country_hubs}
    if wanted in lookup:
        return lookup[wanted]
    alias = COUNTRY_ALIASES.get(wanted)
    return alias if alias in country_hubs else None
