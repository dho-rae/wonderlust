"""Companion fit for destinations Rae didn't label by hand.

Rae labelled partner, family and friends fit for the 89 original
destinations in 2024; those are kept exactly. Every other label comes from
the rules below, which put her own descriptions into numbers. Solo is new,
so it is worked out by rule for all destinations.

Rae's descriptions (30 Nov 2026):
- Partner: romantic, or activity-filled, depending on the kind of trip; and
  some places simply feel romantic (historically romantic cities).
- Family: activity-filled, exploratory, conventional sightseeing; food is
  high on the list.
- Friends: nightlife and music, wellness, activities; not expensive;
  lazing around comes last.
- Solo: culture, adventure, sociable places; not remote ones unless it's a
  wellness retreat; not overly expensive.

How a fit is worked out:
1. Each vacation type gets a weight from 0 to 2 for each companion.
   The destination's first type counts 60%, its second 40%.
2. Adjustments: +0.5 for a romantic reputation (partner); -0.5 when the
   country is expensive (friends, solo); -0.6 when the place is remote and
   isn't a wellness place (solo).
3. Places are ranked by score and banded so the new places get Great, Good
   and Less suited in the same proportions as Rae gave her own 89 (solo
   follows her friends proportions). Ties go to the cheaper place, or for
   partner to the stronger first trip type. Ranking her own 89 the same way
   and comparing with her labels is the check on the rules.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

TYPES = ["Luxury Escape", "Wellness", "Urban Nightscape", "Gastronomy",
         "Cultural Immersion", "Adventure Tourism", "Nature Retreat"]

WEIGHTS = {  #        Lux Well Urb Gas Cul Adv Nat
    "romance": dict(zip(TYPES, [2, 2, 1, 2, 1, 2, 2])),
    "family":  dict(zip(TYPES, [1, 1, 0, 2, 2, 2, 2])),
    "friends": dict(zip(TYPES, [0, 2, 2, 1, 1, 2, 1])),
    "solo":    dict(zip(TYPES, [0, 1, 2, 1, 2, 2, 0])),
}

# Places whose feel is romantic whatever their trip types, going by their
# reputation. Edit this list to change who they suit.
ROMANTIC_REPUTATION = {
    "Prague", "Vienna", "Lake Bled", "Kotor", "Amalfi Coast", "Cinque Terre",
    "Provence", "Nice", "Bordeaux", "Isle of Skye", "Lofoten", "Tromsø",
    "Lapland", "Luxor", "Chefchaouen", "Essaouira", "Zanzibar", "Seychelles",
    "Mauritius", "Maldives", "Udaipur", "Luang Prabang", "Ha Long Bay", "Fiji",
    "Cook Islands", "Big Sur", "Maui", "Quebec City", "Charleston", "Havana",
    "Cartagena", "Valparaíso", "Paraty", "Mendoza", "Sicily",
}

REMOTE_MAX_TOWN = 20_000        # people in the town the place is based in
REMOTE_MIN_KM_TO_CITY = 200     # ...and at least this far from a big city
BIG_CITY = 250_000
# Small and far from a city, but busy, sociable traveller hubs all the same.
SOCIABLE_HUBS = {"Queenstown", "Pai", "Santorini"}
EXPENSIVE_PRICE_LEVEL = 85      # World Bank household price level index (US = 100)


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(math.radians, (lat1, lon1, lat2, lon2))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * 6371 * math.asin(math.sqrt(h))


def big_cities():
    import geonamescache
    return [(c["latitude"], c["longitude"])
            for c in geonamescache.GeonamesCache().get_cities().values()
            if c["population"] >= BIG_CITY]


def is_remote(place, cities):
    if place["destination"] in SOCIABLE_HUBS or int(place["town_population"]) >= REMOTE_MAX_TOWN:
        return False
    lat, lon = float(place["lat"]), float(place["lon"])
    nearest = min(haversine_km(lat, lon, a, b) for a, b in cities)
    return nearest > REMOTE_MIN_KM_TO_CITY


def score(companion, name, t1, t2, remote, price_level):
    w = WEIGHTS[companion]
    s = 0.6 * w[t1] + 0.4 * w[t2]
    if companion == "romance" and name in ROMANTIC_REPUTATION:
        s += 0.5
    if companion in ("friends", "solo") and price_level is not None \
            and price_level >= EXPENSIVE_PRICE_LEVEL:
        s -= 0.5
    if companion == "solo" and remote and "Wellness" not in (t1, t2):
        s -= 0.6
    return s


def band(s, cuts):
    great, good = cuts
    return 1 if s >= great else 2 if s >= good else 3


def calibrate(scores, labels):
    """Cut-offs that match Rae's labels most often (ties: keep more 'Good')."""
    candidates = sorted({round(x, 2) for x in scores} | {0.0, 2.5})
    best, best_hits = None, -1
    for good in candidates:
        for great in candidates:
            if great <= good:
                continue
            hits = sum(band(s, (great, good)) == l for s, l in zip(scores, labels))
            if hits > best_hits:
                best, best_hits = (great, good), hits
    return best, best_hits


def rank_bands(items, rae_labels):
    """Band places by rank so they get Rae's own mix of Great/Good/Less suited.

    items: list of (name, score, tiebreak). Higher score first; among equal
    scores the higher tiebreak first, then the name. Returns {name: 1|2|3}.
    """
    n = len(rae_labels)
    share_great = sum(l == 1 for l in rae_labels) / n
    share_good = sum(l == 2 for l in rae_labels) / n
    ranked = sorted(items, key=lambda x: (-x[1], -x[2], x[0]))
    n_great = round(share_great * len(ranked))
    n_good = round((share_great + share_good) * len(ranked))
    return {name: 1 if i < n_great else 2 if i < n_good else 3
            for i, (name, _, _) in enumerate(ranked)}


def tiebreak(companion, t1, price_level):
    """Breaks ties between equal scores: cheaper first, or for partner the
    stronger first trip type."""
    if companion == "romance":
        return WEIGHTS["romance"][t1]
    return -(price_level if price_level is not None else 60)
