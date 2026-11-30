import itertools

import pytest

from wonderlust.cli import Conversation
from wonderlust.data import find_country, load_country_hubs, load_destinations
from wonderlust.planner import (BUDGET_MAX_KM, COMPANIONS, CRITERIA, MONTHS,
                                SEASONS, VACATION_TYPES, Preferences,
                                filter_by_budget, filter_by_season,
                                filter_by_types, recommend)

DESTS = load_destinations()
HUBS = load_country_hubs()
BY_NAME = {d.name: d for d in DESTS}


# ---------------------------------------------------------------- data ----

def test_data_loads_every_destination_once():
    assert len(DESTS) == 89
    assert len(BY_NAME) == len(DESTS)


def test_every_destination_has_complete_data():
    for d in DESTS:
        assert d.types[0] != d.types[1], d.name
        assert set(d.types) <= set(VACATION_TYPES.values()), d.name
        for months in (d.hot_months, d.cold_months, d.low_budget_months):
            assert months and months <= set(MONTHS), d.name
        assert not d.hot_months & d.cold_months, d.name
        assert set(d.fit.values()) <= {1, 2, 3}, d.name


def test_original_typos_are_fixed():
    assert "Rio de Janeiro" in BY_NAME
    assert "Rio ee Janeiro" not in BY_NAME
    assert "Queenstown" in BY_NAME and "Queensland" not in BY_NAME


def test_each_country_has_exactly_one_hub():
    assert len(HUBS) == 196
    assert set(HUBS.values()) == {"BOS", "LHR", "IST", "SIN"}
    for country in ("Vietnam", "Sri Lanka", "Vanuatu"):
        assert HUBS[country] == "SIN"


@pytest.mark.parametrize("country, hub", [
    ("United Kingdom", "LHR"), ("France", "LHR"), ("United States", "BOS"),
    ("Brazil", "BOS"), ("Turkey", "IST"), ("Kenya", "IST"),
    ("Australia", "SIN"), ("India", "SIN"),
])
def test_hubs_follow_geography(country, hub):
    assert HUBS[country] == hub


def test_hub_distances_follow_geography():
    # The original sheet ranked these against the wrong hub.
    assert min(BY_NAME["Sedona"].km_from, key=BY_NAME["Sedona"].km_from.get) == "BOS"
    assert min(BY_NAME["Manila"].km_from, key=BY_NAME["Manila"].km_from.get) == "SIN"
    assert BY_NAME["London"].km_from["LHR"] < 50


@pytest.mark.parametrize("typed, expected", [
    ("united kingdom", "United Kingdom"), ("  UK ", "United Kingdom"),
    ("usa", "United States"), ("côte", None), ("Sao Tome and Principe",
                                                  "Sao Tome and Principe"),
    ("narnia", None),
])
def test_country_matching_is_forgiving(typed, expected):
    assert find_country(typed, HUBS) == expected


# ------------------------------------------------------------- filters ----

def test_types_match_in_either_order():
    matches = filter_by_types(DESTS, "Wellness", "Nature Retreat")
    assert matches["Bali"] is True          # tagged Wellness, Nature Retreat
    assert matches["Byron Bay"] is False    # tagged Nature Retreat, Wellness
    assert all(set(BY_NAME[n].types) == {"Wellness", "Nature Retreat"}
               for n in matches)


def test_budget_respects_distance_and_month():
    tight = filter_by_budget(DESTS, "LHR", "tight")
    moderate = filter_by_budget(DESTS, "LHR", "moderate")
    assert tight < moderate
    assert all(BY_NAME[n].km_from["LHR"] <= BUDGET_MAX_KM["tight"] for n in tight)
    in_july = filter_by_budget(DESTS, "LHR", "tight", "July")
    assert all("July" in BY_NAME[n].low_budget_months for n in in_july)


def test_season_with_month_filters_and_without_month_keeps_all():
    hot_jan = filter_by_season(DESTS, "hot", "January")
    assert "Cape Town" in hot_jan and "Bergen" not in hot_jan
    assert filter_by_season(DESTS, "hot") == set(BY_NAME)


# ------------------------------------------------------ month suggestions --

def test_months_suggested_when_none_fixed():
    prefs = Preferences(priorities=("season", "type"), season="hot",
                        types=("Wellness", "Nature Retreat"))
    bali = next(r for r in recommend(DESTS, prefs) if r.name == "Bali")
    assert set(bali.suggested_months) == BY_NAME["Bali"].hot_months


def test_season_and_budget_months_overlap():
    prefs = Preferences(priorities=("budget", "season"), hub="LHR",
                        budget="tight", season="cold")
    for r in recommend(DESTS, prefs):
        d = r.destination
        if r.note is None:
            assert set(r.suggested_months) == d.cold_months & d.low_budget_months
        else:
            assert not d.cold_months & d.low_budget_months


def test_fixed_month_is_echoed():
    prefs = Preferences(priorities=("season", "budget"), month="July",
                        season="hot", hub="LHR", budget="moderate")
    assert all(r.suggested_months == ("July",) for r in recommend(DESTS, prefs))


# ---------------------------------------------------- every flowchart path --

def _prefs_for(first, second, month, companions):
    p = Preferences(priorities=(first, second), month=month, companions=companions)
    if "type" in p.priorities:
        p.types = ("Cultural Immersion", "Gastronomy")
    if "budget" in p.priorities:
        p.hub, p.budget = "LHR", "moderate"
    if "season" in p.priorities:
        p.season = "hot"
    return p


@pytest.mark.parametrize("first, second", list(itertools.permutations(CRITERIA, 2)))
@pytest.mark.parametrize("month", [None, "July"])
@pytest.mark.parametrize("companions", [None, *COMPANIONS])
def test_every_path_returns_a_consistent_shortlist(first, second, month, companions):
    prefs = _prefs_for(first, second, month, companions)
    results = recommend(DESTS, prefs)
    for r in results:
        d = r.destination
        if "type" in prefs.priorities:
            assert set(d.types) == {"Cultural Immersion", "Gastronomy"}
        if "budget" in prefs.priorities:
            assert d.km_from["LHR"] <= BUDGET_MAX_KM["moderate"]
            if month:
                assert month in d.low_budget_months
        if "season" in prefs.priorities and month:
            assert month in d.hot_months
        assert r.suggested_months
    # priority order doesn't change who is on the list
    swapped = recommend(DESTS, _prefs_for(second, first, month, companions))
    assert {r.name for r in results} == {r.name for r in swapped}


def test_ranking_puts_exact_order_then_best_fit_first():
    prefs = Preferences(priorities=("type", "season"), season="hot",
                        types=("Cultural Immersion", "Gastronomy"),
                        companions="family")
    results = recommend(DESTS, prefs)
    keys = [(not r.exact_type_order, r.companion_fit) for r in results]
    assert keys == sorted(keys)


@pytest.mark.parametrize("bad", [
    dict(priorities=("type", "type"), types=("Wellness", "Gastronomy")),
    dict(priorities=("type", "season"), types=("Wellness", "Wellness"), season="hot"),
    dict(priorities=("budget", "season"), hub="XXX", budget="tight", season="hot"),
    dict(priorities=("season", "type"), season="warm", types=("Wellness", "Gastronomy")),
    dict(priorities=("season", "budget"), month="Smarch", season="hot",
         hub="LHR", budget="tight"),
])
def test_invalid_preferences_are_rejected(bad):
    with pytest.raises(ValueError):
        recommend(DESTS, Preferences(**bad))


# ----------------------------------------------------------------- CLI ----

def run_cli(answers):
    answers = iter(answers)
    lines = []

    def ask(prompt):
        lines.append(prompt)
        return next(answers)

    choice = Conversation(ask=ask, say=lines.append).run(DESTS, HUBS)
    return choice, "\n".join(map(str, lines))


def test_cli_low_budget_path_completes():
    # The original looped forever here.
    choice, out = run_cli(["no", "2", "united kingdom", "1", "1", "e", "d", "yes", "1"])
    assert "London Heathrow" in out
    assert choice is not None


def test_cli_recovers_from_bad_input_and_hides_first_priority():
    choice, out = run_cli([
        "maybe", "yes", "jul",      # bad yes/no, then month as an abbreviation
        "4", "3", "1",              # bad priority, then Season: hot
        "x", "3", "1",              # bad, then Season again (not offered), then Type
        "b", "b", "g",              # same type twice is refused
        "yes", "1",
    ])
    assert "Could you enter one of" in out
    assert "secondary importance to you? (1. Vacation Type / 2. Low Budget): " in out
    assert choice is not None


def test_cli_reports_no_matches():
    # No destination is tagged both Wellness and Urban Nightscape.
    choice, out = run_cli(["no", "1", "b", "c", "3", "1", "yes"])
    assert choice is None
    assert "aren't any spots" in out
