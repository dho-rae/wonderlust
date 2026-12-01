"""Core recommendation logic for Wonderlust v2.

Follows the flowchart "Wonderlust v2.1 (current)" in the Wonderlust FigJam
board. Every function here is pure (no input or print); the CLI, the tests
and the JavaScript port in docs/planner.js all sit on top of the same rules.

1. Optionally pick one or more travel months.
2. Trip length and departure country: each place gets a route (domestic,
   same continent, or long-haul via a big hub) and a flight distance;
   places out of reach for the trip length are dropped.
3. A first and a second priority from vacation type, low budget, travel
   season and language. Each gives every place a score from 0 to 1.
4. Who's coming (nobody, partner, family or friends) gives a third score.
5. Total = 2 x first + second + companions. Nothing else is a hard limit,
   so there is always an answer; the best totals come first.
6. Each place gets its best months for the choices made.

The numbers that turn data into scores are all defined below.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

MONTHS = ("January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December")
SHORT = tuple(m[:3] for m in MONTHS)

VACATION_TYPES = ("Luxury Escape", "Wellness", "Urban Nightscape", "Gastronomy",
                  "Cultural Immersion", "Adventure Tourism", "Nature Retreat")
CRITERIA = ("type", "budget", "season", "language")
TRIP_LENGTHS = ("weekend", "week", "long")
BUDGETS = ("tight", "moderate", "flexible")
SEASONS = ("hot", "mild", "cold")
COMPANIONS = ("solo", "romance", "family", "friends")
ROUTES = ("domestic", "continental", "long-haul")

# --- the numbers ---------------------------------------------------------

# Places this close to your home city are where you already are.
HOME_RADIUS_KM = 50

# How far a trip of each length can reach (km of flying).
REACH_KM = {"weekend": 3_000, "week": 9_000, "long": None}

# Weights in the total.
FIRST_WEIGHT, SECOND_WEIGHT, COMPANION_WEIGHT = 2.0, 1.0, 1.0

# Vacation type: both types in your order, both the other way round, or one.
TYPE_SCORE = {"exact": 1.0, "swapped": 0.8, "first_only": 0.5, "second_only": 0.35}

# Budget: flight distance and day-to-day prices, half each.
BUDGET_DISTANCE_KM = {"tight": 5_000, "moderate": 10_000}
# Flights cost more in the busiest holiday months. There's no free worldwide
# fare data, so this is a rule of thumb: summer holidays and Christmas, by the
# hemisphere you fly from. In those months a flight counts as 30% longer.
PEAK_MONTHS = {"north": ("July", "August", "December"), "south": ("December", "January")}
PEAK_FLIGHT_MARKUP = 0.3
PRICE_FREE, PRICE_DEAR = 20, 120   # price level index: score 1 at 20, 0 at 120
UNKNOWN_PRICE_SCORE = 0.5          # countries the World Bank has no price for

# Weather, from each month's mean temperature (deg C) and rainfall (mm).
HOT_FROM = 24
MILD_FROM, MILD_TO = 15, 24
COLD_BELOW = 10
HALF_MATCH = (10, 15)              # half a match for mild and for cold
WET_MONTH_MM = 200                 # a wetter month scores half
GOOD_MONTH = 0.75                  # a month this good or better is a "best month"
PLEASANT = (15, 27, 150)           # best months when weather wasn't asked about

# Language: the main language, or a second one that's also widely spoken.
LANGUAGE_SCORE = {0: 1.0, 1: 0.6}

# Companion fit: Great, Good, Less suited.
FIT_SCORE = {1: 1.0, 2: 0.6, 3: 0.2}

# Price signs from the World Bank price level index (US = 100): roughly
# thirds of the 300 destinations.
PRICE_BANDS = ((45, "$"), (75, "$$"), (float("inf"), "$$$"))


@dataclass(frozen=True)
class Airport:
    iata: str
    name: str
    lat: float
    lon: float


@dataclass(frozen=True)
class Origin:
    """Where the traveller starts: their country's main airport for trips at
    home or on their own continent, and the nearest big hub for the rest."""
    country: str
    country_code: str
    continent: str
    main: Airport
    hub: Airport


@dataclass(frozen=True)
class Destination:
    name: str
    country_code: str
    continent: str
    lat: float
    lon: float
    types: tuple[str, str]
    fit: dict[str, int]                 # companion -> 1, 2 or 3
    price_level: float | None           # World Bank index, US = 100
    languages: tuple[str, ...]
    temp_c: tuple[float, ...]           # 12 monthly means
    rain_mm: tuple[int, ...]            # 12 monthly totals


@dataclass
class Preferences:
    trip_length: str
    origin: Origin
    priorities: tuple[str, str]
    months: tuple[str, ...] = ()        # empty = any month
    types: tuple[str, str] | None = None
    budget: str | None = None
    season: str | None = None
    language: str | None = None
    companions: str = "solo"
    home: tuple[float, float] | None = None   # your city (lat, lon), if known

    def validate(self) -> None:
        if self.trip_length not in TRIP_LENGTHS:
            raise ValueError(f"Trip length must be one of {TRIP_LENGTHS}.")
        if not isinstance(self.origin, Origin):
            raise ValueError("Say which country you're flying from.")
        first, second = self.priorities
        if first not in CRITERIA or second not in CRITERIA:
            raise ValueError(f"Priorities must be two of {CRITERIA}.")
        if first == second:
            raise ValueError("The second priority has to differ from the first.")
        unknown = [m for m in self.months if m not in MONTHS]
        if unknown or len(set(self.months)) != len(self.months):
            raise ValueError(f"Months must be different month names: {self.months!r}")
        if "type" in self.priorities:
            if (not self.types or len(self.types) != 2 or self.types[0] == self.types[1]
                    or not set(self.types) <= set(VACATION_TYPES)):
                raise ValueError("Choose two different vacation types.")
        if "budget" in self.priorities and self.budget not in BUDGETS:
            raise ValueError(f"Budget must be one of {BUDGETS}.")
        if "season" in self.priorities and self.season not in SEASONS:
            raise ValueError(f"Season must be one of {SEASONS}.")
        if "language" in self.priorities and not self.language:
            raise ValueError("Choose a language to practise.")
        if self.companions not in COMPANIONS:
            raise ValueError(f"Companions must be one of {COMPANIONS}.")


@dataclass(frozen=True)
class Route:
    kind: str                           # domestic, continental or long-haul
    airport: Airport                    # where the flight leaves from
    km: int


@dataclass
class Recommendation:
    destination: Destination
    total: float
    scores: dict[str, float]            # criterion or "companions" -> 0..1
    route: Route
    best_months: tuple[str, ...] = field(default_factory=tuple)

    @property
    def name(self) -> str:
        return self.destination.name


# --- getting there ----------------------------------------------------------

def flight_km(lat1, lon1, lat2, lon2) -> int:
    """Great-circle distance, rounded to the nearest km (halves round up)."""
    lat1, lon1, lat2, lon2 = map(math.radians, (lat1, lon1, lat2, lon2))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return math.floor(2 * 6371 * math.asin(math.sqrt(h)) + 0.5)


def route(d: Destination, origin: Origin) -> Route:
    """Domestic or same-continent trips fly from your main airport; the rest
    go from the nearest big hub."""
    if d.country_code == origin.country_code:
        kind, airport = "domestic", origin.main
    elif d.continent == origin.continent:
        kind, airport = "continental", origin.main
    else:
        kind, airport = "long-haul", origin.hub
    return Route(kind, airport, flight_km(airport.lat, airport.lon, d.lat, d.lon))


# Flight time: cruising at about 800 km/h, plus half an hour for take-off
# and landing, rounded to the nearest half hour.
CRUISE_KMH, GROUND_HOURS = 800, 0.5


def flight_hours(km: int) -> float:
    return max(1.0, math.floor((km / CRUISE_KMH + GROUND_HOURS) * 2 + 0.5) / 2)


def hours_words(hours: float) -> str:
    whole, half = int(hours), hours % 1 == 0.5
    if whole == 1 and not half:
        return "about 1 hour"
    return f"about {whole}{'½' if half else ''} hours"


def near_home(d: Destination, home) -> bool:
    return home is not None and flight_km(home[0], home[1], d.lat, d.lon) < HOME_RADIUS_KM


def in_reach(r: Route, trip_length: str) -> bool:
    limit = REACH_KM[trip_length]
    return limit is None or r.km <= limit


# --- one scorer per branch -----------------------------------------------


def type_score(d: Destination, first: str, second: str) -> float:
    if d.types == (first, second):
        return TYPE_SCORE["exact"]
    if d.types == (second, first):
        return TYPE_SCORE["swapped"]
    if first in d.types:
        return TYPE_SCORE["first_only"]
    if second in d.types:
        return TYPE_SCORE["second_only"]
    return 0.0


def price_score(d: Destination) -> float:
    if d.price_level is None:
        return UNKNOWN_PRICE_SCORE
    return min(1.0, max(0.0, (PRICE_DEAR - d.price_level) / (PRICE_DEAR - PRICE_FREE)))


def peak_share(months, origin) -> float:
    """Share of your travel months that are peak months where you fly from (0 if no months chosen)."""
    if not months or origin is None:
        return 0.0
    peak = PEAK_MONTHS["north" if origin.main.lat >= 0 else "south"]
    return sum(m in peak for m in months) / len(months)


def budget_score(d: Destination, km: int, budget: str, months=(), origin=None) -> float:
    if budget == "flexible":
        return 1.0
    # whole kilometres, so Python and the web page agree to the last decimal
    flight_km = math.floor(km * (1 + PEAK_FLIGHT_MARKUP * peak_share(months, origin)))
    distance = max(0.0, 1 - flight_km / BUDGET_DISTANCE_KM[budget])
    both = (distance + price_score(d)) / 2
    return both if budget == "tight" else 0.5 + both / 2


def month_weather_score(d: Destination, month_index: int, season: str) -> float:
    t, rain = d.temp_c[month_index], d.rain_mm[month_index]
    if season == "hot":
        s = 1.0 if t >= HOT_FROM else 0.0
    elif season == "mild":
        s = 1.0 if MILD_FROM <= t < MILD_TO else 0.5 if HALF_MATCH[0] <= t < HALF_MATCH[1] else 0.0
    else:
        s = 1.0 if t < COLD_BELOW else 0.5 if HALF_MATCH[0] <= t < HALF_MATCH[1] else 0.0
    return s / 2 if rain > WET_MONTH_MM else s


def month_indexes(months) -> list[int]:
    """The chosen months, in calendar order; all twelve if none were chosen."""
    return sorted(MONTHS.index(m) for m in months) if months else list(range(12))


def season_score(d: Destination, season: str, months=()) -> float:
    """How well the best of the chosen months (or of the year) fits."""
    return max(month_weather_score(d, i, season) for i in month_indexes(months))


def language_score(d: Destination, language: str) -> float:
    if language in d.languages:
        return LANGUAGE_SCORE.get(d.languages.index(language), 0.0)
    return 0.0


def companion_score(d: Destination, companions: str) -> float:
    return FIT_SCORE[d.fit[companions]]


def best_months(d: Destination, prefs: Preferences) -> tuple[str, ...]:
    """The months (out of those chosen, or the whole year) that suit best:
    good for the chosen weather, or pleasant if weather wasn't asked about."""
    if "season" in prefs.priorities:
        good = [i for i in month_indexes(prefs.months)
                if month_weather_score(d, i, prefs.season) >= GOOD_MONTH]
    else:
        lo, hi, wet = PLEASANT
        good = [i for i in month_indexes(prefs.months)
                if lo <= d.temp_c[i] <= hi and d.rain_mm[i] <= wet]
    return tuple(MONTHS[i] for i in good)


def price_band(d: Destination) -> str:
    """$, $$ or $$$ for day-to-day costs; empty where there's no price data."""
    if d.price_level is None:
        return ""
    return next(sign for limit, sign in PRICE_BANDS if d.price_level < limit)


# --- putting it together -------------------------------------------------

def criterion_score(d: Destination, criterion: str, prefs: Preferences, km: int) -> float:
    if criterion == "type":
        return type_score(d, *prefs.types)
    if criterion == "budget":
        return budget_score(d, km, prefs.budget, prefs.months, prefs.origin)
    if criterion == "season":
        return season_score(d, prefs.season, prefs.months)
    return language_score(d, prefs.language)


def recommend(destinations, prefs: Preferences) -> list[Recommendation]:
    """Every destination in reach (and not where you live), best total first.

    Equal totals: more best months first, then the shorter flight, then A-Z.
    """
    prefs.validate()
    first, second = prefs.priorities
    results = []
    for d in destinations:
        if near_home(d, prefs.home):
            continue
        trip = route(d, prefs.origin)
        if not in_reach(trip, prefs.trip_length):
            continue
        scores = {first: criterion_score(d, first, prefs, trip.km),
                  second: criterion_score(d, second, prefs, trip.km),
                  "companions": companion_score(d, prefs.companions)}
        total = (FIRST_WEIGHT * scores[first] + SECOND_WEIGHT * scores[second]
                 + COMPANION_WEIGHT * scores["companions"])
        results.append(Recommendation(d, round(total, 4), scores, trip, best_months(d, prefs)))
    results.sort(key=lambda r: (-r.total, -len(r.best_months), r.route.km, r.name))
    return results


MAX_TOTAL = FIRST_WEIGHT + SECOND_WEIGHT + COMPANION_WEIGHT
