"""Core recommendation logic for Wonderlust.

Every function here is pure: it takes data and preferences and returns
results, with no input() or print(). The command-line app (cli.py) and
the tests both sit on top of this module, and the web page reimplements
the same rules in JavaScript (checked against tests/golden_cases.json).

The flow follows docs/Flowchart.pdf:

1. optionally fix a travel month
2. pick a first and a second priority from vacation type, low budget
   and travel season
3. each priority narrows the shortlist; the result is the overlap
4. optionally say who you're travelling with, which reorders the list
5. when no month was fixed, suggest the months that suit the choices
"""

from __future__ import annotations

from dataclasses import dataclass, field

MONTHS = ("January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December")

VACATION_TYPES = {
    "a": "Luxury Escape",
    "b": "Wellness",
    "c": "Urban Nightscape",
    "d": "Gastronomy",
    "e": "Cultural Immersion",
    "f": "Adventure Tourism",
    "g": "Nature Retreat",
}

CRITERIA = ("type", "budget", "season")
SEASONS = ("hot", "cold")
COMPANIONS = ("romance", "family", "friends")

# Flight-distance ceilings for each budget, in km from the hub airport.
# Roughly: tight = short and medium haul, moderate = up to long haul.
BUDGET_MAX_KM = {"tight": 5_000, "moderate": 10_000}

HUBS = {
    "BOS": "Boston Logan",
    "LHR": "London Heathrow",
    "IST": "Istanbul",
    "SIN": "Singapore Changi",
}


@dataclass(frozen=True)
class Destination:
    name: str
    types: tuple[str, str]
    hot_months: frozenset[str]
    cold_months: frozenset[str]
    low_budget_months: frozenset[str]
    fit: dict[str, int]          # companion -> 1 (great), 2 (good), 3 (less suited)
    km_from: dict[str, int]      # hub code -> great-circle distance

    def season_months(self, season: str) -> frozenset[str]:
        return self.hot_months if season == "hot" else self.cold_months


@dataclass
class Preferences:
    """Everything the user tells the planner.

    Only the fields for the two chosen priorities need filling in.
    """
    priorities: tuple[str, str]
    month: str | None = None
    types: tuple[str, str] | None = None   # full names, in order of preference
    hub: str | None = None
    budget: str | None = None               # "tight" or "moderate"
    season: str | None = None               # "hot" or "cold"
    companions: str | None = None           # None = travelling solo

    def validate(self) -> None:
        first, second = self.priorities
        if first not in CRITERIA or second not in CRITERIA:
            raise ValueError(f"Priorities must be two of {CRITERIA}.")
        if first == second:
            raise ValueError("The second priority has to differ from the first.")
        if self.month is not None and self.month not in MONTHS:
            raise ValueError(f"Unknown month: {self.month!r}")
        if "type" in self.priorities:
            if not self.types or len(self.types) != 2:
                raise ValueError("Choose two vacation types.")
            unknown = set(self.types) - set(VACATION_TYPES.values())
            if unknown:
                raise ValueError(f"Unknown vacation type(s): {sorted(unknown)}")
            if self.types[0] == self.types[1]:
                raise ValueError("Choose two different vacation types.")
        if "budget" in self.priorities:
            if self.hub not in HUBS:
                raise ValueError(f"Unknown hub airport: {self.hub!r}")
            if self.budget not in BUDGET_MAX_KM:
                raise ValueError(f"Budget must be one of {tuple(BUDGET_MAX_KM)}.")
        if "season" in self.priorities and self.season not in SEASONS:
            raise ValueError(f"Season must be one of {SEASONS}.")
        if self.companions is not None and self.companions not in COMPANIONS:
            raise ValueError(f"Companions must be one of {COMPANIONS} or None.")


@dataclass
class Recommendation:
    destination: Destination
    exact_type_order: bool | None = None    # None when type wasn't a priority
    km_from_hub: int | None = None          # None when budget wasn't a priority
    companion_fit: int | None = None        # None when travelling solo
    suggested_months: tuple[str, ...] = field(default_factory=tuple)
    note: str | None = None

    @property
    def name(self) -> str:
        return self.destination.name


# ---------------------------------------------------------------------------
# One filter per criterion
# ---------------------------------------------------------------------------

def filter_by_types(destinations, first: str, second: str) -> dict[str, bool]:
    """Destinations tagged with both types, in either order.

    Returns {name: exact} where exact is True when the destination lists
    the types in the same order the user ranked them.
    """
    wanted = {first, second}
    return {d.name: d.types == (first, second)
            for d in destinations if set(d.types) == wanted}


def filter_by_budget(destinations, hub: str, budget: str,
                     month: str | None = None) -> set[str]:
    """Destinations within the budget's flight distance from the hub.

    If a month is fixed, the destination must also be in its low-cost
    season that month (as in the original program).
    """
    limit = BUDGET_MAX_KM[budget]
    return {d.name for d in destinations
            if d.km_from[hub] <= limit
            and (month is None or month in d.low_budget_months)}


def filter_by_season(destinations, season: str,
                     month: str | None = None) -> set[str]:
    """Destinations that are hot (or cold) in the chosen month.

    With no month fixed, every destination has a hot and a cold spell
    somewhere in the year, so nothing is removed here; instead
    suggest_months() tells the user when to go.
    """
    if month is None:
        return {d.name for d in destinations if d.season_months(season)}
    return {d.name for d in destinations if month in d.season_months(season)}


# ---------------------------------------------------------------------------
# Month suggestions (used when no month was fixed)
# ---------------------------------------------------------------------------

def suggest_months(dest: Destination, prefs: Preferences) -> tuple[tuple[str, ...], str | None]:
    """Months that suit the chosen season and/or budget.

    Returns (months, note). If season and budget are both priorities but
    the two never overlap, the season months are returned with a note.
    """
    if prefs.month is not None:
        return (prefs.month,), None

    use_season = "season" in prefs.priorities
    use_budget = "budget" in prefs.priorities

    season_months = dest.season_months(prefs.season) if use_season else None
    budget_months = dest.low_budget_months if use_budget else None

    if season_months is not None and budget_months is not None:
        both = season_months & budget_months
        if both:
            months, note = both, None
        else:
            months = season_months
            note = f"No low-cost months during its {prefs.season} season"
    elif season_months is not None:
        months, note = season_months, None
    elif budget_months is not None:
        months, note = budget_months, None
    else:
        return (), None
    return tuple(sorted(months, key=MONTHS.index)), note


# ---------------------------------------------------------------------------
# Putting it together
# ---------------------------------------------------------------------------

def recommend(destinations, prefs: Preferences) -> list[Recommendation]:
    """Apply both priorities, then rank the overlap.

    Ranking: exact vacation-type order first, then best companion fit,
    then shortest flight, then alphabetical.
    """
    prefs.validate()
    by_name = {d.name: d for d in destinations}

    type_matches: dict[str, bool] = {}
    shortlists: list[set[str]] = []
    for criterion in prefs.priorities:
        if criterion == "type":
            type_matches = filter_by_types(destinations, *prefs.types)
            shortlists.append(set(type_matches))
        elif criterion == "budget":
            shortlists.append(filter_by_budget(destinations, prefs.hub,
                                               prefs.budget, prefs.month))
        else:
            shortlists.append(filter_by_season(destinations, prefs.season,
                                               prefs.month))
    overlap = shortlists[0] & shortlists[1]

    results = []
    for name in overlap:
        d = by_name[name]
        months, note = suggest_months(d, prefs)
        results.append(Recommendation(
            destination=d,
            exact_type_order=type_matches.get(name) if type_matches else None,
            km_from_hub=d.km_from[prefs.hub] if "budget" in prefs.priorities else None,
            companion_fit=d.fit[prefs.companions] if prefs.companions else None,
            suggested_months=months,
            note=note,
        ))

    results.sort(key=lambda r: (
        0 if r.exact_type_order in (True, None) else 1,
        r.companion_fit or 0,
        r.km_from_hub or 0,
        r.name,
    ))
    return results
