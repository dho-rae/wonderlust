import csv
import itertools
from pathlib import Path

import pytest

from wonderlust.data import all_languages, find_country, load_destinations, load_origins
from wonderlust.planner import (
    BUDGET_DISTANCE_KM, COMPANIONS, CRITERIA, FIT_SCORE, MAX_TOTAL, MONTHS, REACH_KM,
    TYPE_SCORE, VACATION_TYPES, Preferences, budget_score, language_score,
    month_weather_score, recommend, route, season_score, type_score,
)

ROOT = Path(__file__).resolve().parents[1]
DESTS = load_destinations()
ORIGINS = load_origins()
UK = ORIGINS["United Kingdom"]
BY_NAME = {d.name: d for d in DESTS}


def prefs(**kw):
    base = dict(trip_length="long", origin=UK, priorities=("type", "season"),
                types=("Gastronomy", "Cultural Immersion"), season="mild")
    base.update(kw)
    return Preferences(**base)


# ---------------------------------------------------------------- data ----

def test_three_hundred_destinations_with_complete_data():
    assert len(DESTS) == 300 and len(BY_NAME) == 300
    for d in DESTS:
        assert d.types[0] != d.types[1] and set(d.types) <= set(VACATION_TYPES), d.name
        assert set(d.fit) == set(COMPANIONS) and set(d.fit.values()) <= {1, 2, 3}, d.name
        assert len(d.temp_c) == 12 and len(d.rain_mm) == 12, d.name
        assert all(-45 < t < 45 for t in d.temp_c), d.name
        assert all(0 <= r < 1500 for r in d.rain_mm), d.name
        assert d.languages, d.name
        assert d.price_level is None or 10 < d.price_level < 200, d.name


def test_raes_2024_labels_are_kept_exactly():
    rows = list(csv.DictReader(open(ROOT / "data" / "destinations.csv", encoding="utf-8")))
    import openpyxl
    ws = openpyxl.load_workbook(ROOT / "data" / "raw" / "Destinations.xlsx", data_only=True)["Sheet1"]
    rae = {r[0].strip(): r for r in ws.iter_rows(min_row=2, values_only=True) if r[0]}
    assert len(rae) == 89
    for row in rows:
        if row["destination"] in rae:
            r = rae[row["destination"]]
            assert (row["type_1"], row["type_2"]) == (r[1], r[2])
            assert (int(row["romance_fit"]), int(row["family_fit"]), int(row["friends_fit"])) == (r[12], r[13], r[14])


def test_places_are_in_the_right_country():
    expected = {"Porto": "PT", "London": "GB", "Zion": "US", "Cornwall": "GB",
                "Paraty": "BR", "Monteverde": "CR", "Bora Bora": "PF"}
    for name, cc in expected.items():
        assert BY_NAME[name].country_code == cc, name


def test_climate_is_plausible():
    # Hand checks against well-known climates.
    assert max(BY_NAME["Dubai"].temp_c) > 33
    assert min(BY_NAME["Lapland"].temp_c) < -8
    assert BY_NAME["Kerala"].rain_mm[MONTHS.index("July")] > 300
    seville = BY_NAME["Seville"].temp_c
    assert seville[MONTHS.index("July")] > seville[MONTHS.index("January")] + 15


def test_every_country_has_a_main_airport_and_a_hub():
    assert len(ORIGINS) == 196
    hubs = {o.hub.iata for o in ORIGINS.values()}
    assert {"LHR", "AMS", "DXB", "JFK", "SIN"} <= hubs
    assert ORIGINS["Netherlands"].main.iata == "AMS"
    assert ORIGINS["United States"].main.iata == "JFK"
    assert ORIGINS["Turkey"].main.iata == "IST"


@pytest.mark.parametrize("country, place, kind, airport", [
    ("United States", "Las Vegas", "domestic", "JFK"),
    ("United States", "Cancun", "continental", "JFK"),
    ("United Kingdom", "Edinburgh", "domestic", "LHR"),
    ("United Kingdom", "Paris", "continental", "LHR"),
    ("United Kingdom", "Tokyo", "long-haul", "LHR"),
    ("India", "Goa", "domestic", "BOM"),
    ("Kenya", "Zanzibar", "continental", "NBO"),
    ("Kenya", "Rome", "long-haul", "ADD"),
])
def test_routes_follow_the_rules(country, place, kind, airport):
    r = route(BY_NAME[place], ORIGINS[country])
    assert (r.kind, r.airport.iata) == (kind, airport)


def test_flight_distances_are_about_right():
    assert 330 < route(BY_NAME["Paris"], UK).km < 380
    assert 9_400 < route(BY_NAME["Tokyo"], UK).km < 9_700


@pytest.mark.parametrize("typed, expected", [
    ("united kingdom", "United Kingdom"), ("  UK ", "United Kingdom"),
    ("usa", "United States"), ("narnia", None),
])
def test_country_matching_is_forgiving(typed, expected):
    assert find_country(typed, ORIGINS) == expected


def test_language_menu_puts_common_languages_first():
    langs = all_languages(DESTS)
    assert langs[:3] == ["English", "Spanish", "French"]
    assert "Arabic" in langs[:6]


# ------------------------------------------------------------- scorers ----

def test_trip_length_caps_flight_distance():
    weekend = recommend(DESTS, prefs(trip_length="weekend"))
    assert weekend and all(r.route.km <= REACH_KM["weekend"] for r in weekend)
    names = {r.name for r in weekend}
    assert "Paris" in names and "Bora Bora" not in names
    assert len(recommend(DESTS, prefs(trip_length="long"))) == 300


def test_vacation_type_scores():
    bali = BY_NAME["Bali"]                      # Wellness, Nature Retreat
    assert type_score(bali, "Wellness", "Nature Retreat") == TYPE_SCORE["exact"]
    assert type_score(bali, "Nature Retreat", "Wellness") == TYPE_SCORE["swapped"]
    assert type_score(bali, "Wellness", "Gastronomy") == TYPE_SCORE["first_only"]
    assert type_score(bali, "Gastronomy", "Wellness") == TYPE_SCORE["second_only"]
    assert type_score(bali, "Gastronomy", "Luxury Escape") == 0


def test_budget_prefers_near_and_cheap_and_flexible_ignores_cost():
    near_cheap, far_dear = BY_NAME["Marrakech"], BY_NAME["Bora Bora"]
    near, far = route(near_cheap, UK).km, route(far_dear, UK).km
    assert budget_score(near_cheap, near, "tight") > budget_score(far_dear, far, "tight")
    assert budget_score(far_dear, far, "moderate") >= 0.5
    assert budget_score(near_cheap, near, "flexible") == budget_score(far_dear, far, "flexible") == 1
    assert BUDGET_DISTANCE_KM["tight"] < BUDGET_DISTANCE_KM["moderate"]


def test_unknown_price_is_neutral_not_penalised():
    havana = BY_NAME["Havana"]
    assert havana.price_level is None
    assert 0 < budget_score(havana, 2_000, "tight") < 1


def test_weather_bands():
    jul, jan = MONTHS.index("July"), MONTHS.index("January")
    assert month_weather_score(BY_NAME["Dubai"], jul, "hot") == 1
    assert month_weather_score(BY_NAME["Lapland"], jan, "cold") == 1
    assert month_weather_score(BY_NAME["Lapland"], jan, "hot") == 0
    # a very wet month scores half
    kerala = BY_NAME["Kerala"]
    assert month_weather_score(kerala, jul, "hot") <= 0.5
    # no month fixed: the best month counts
    assert season_score(BY_NAME["Seville"], "hot", None) == 1


def test_language_main_beats_second():
    assert language_score(BY_NAME["Fes"], "Arabic") > language_score(BY_NAME["Fes"], "French") > 0
    assert language_score(BY_NAME["Fes"], "Japanese") == 0


# ---------------------------------------------------- whole-flow checks ----

def test_first_priority_counts_double():
    r = recommend(DESTS, prefs(priorities=("language", "type"), language="Italian",
                               types=("Luxury Escape", "Wellness")))[0]
    expected = 2 * r.scores["language"] + r.scores["type"] + r.scores["companions"]
    assert r.total == pytest.approx(expected)
    assert r.total <= MAX_TOTAL


def test_results_are_sorted_best_first_and_months_match():
    results = recommend(DESTS, prefs(season="hot", priorities=("season", "type")))
    totals = [r.total for r in results]
    assert totals == sorted(totals, reverse=True)
    for r in results[:20]:
        for m in r.best_months:
            assert month_weather_score(r.destination, MONTHS.index(m), "hot") >= 0.75


def test_best_months_come_only_from_the_chosen_months():
    chosen = ("May", "October")
    results = recommend(DESTS, prefs(months=chosen, season="mild"))
    for r in results:
        assert set(r.best_months) <= set(chosen)
    assert any(len(r.best_months) == 2 for r in results)
    assert any(len(r.best_months) == 1 for r in results)


def test_several_months_score_on_the_best_of_them():
    lapland = BY_NAME["Lapland"]
    from wonderlust.planner import season_score
    assert season_score(lapland, "cold", ("January",)) == 1
    assert season_score(lapland, "cold", ("July",)) == 0
    assert season_score(lapland, "cold", ("January", "July")) == 1


def test_price_signs_split_roughly_in_thirds():
    from collections import Counter
    from wonderlust.planner import price_band
    counts = Counter(price_band(d) for d in DESTS)
    assert set(counts) == {"$", "$$", "$$$", ""}
    assert counts[""] == 5
    assert all(80 <= counts[s] <= 120 for s in ("$", "$$", "$$$"))
    assert price_band(BY_NAME["Zermatt"]) == "$$$" and price_band(BY_NAME["Hanoi"]) == "$"


def test_companions_change_the_order():
    base = dict(priorities=("type", "budget"), types=("Urban Nightscape", "Gastronomy"),
                budget="flexible")
    friends = [r.name for r in recommend(DESTS, prefs(companions="friends", **base))[:10]]
    family = [r.name for r in recommend(DESTS, prefs(companions="family", **base))[:10]]
    assert friends != family


def _full(first, second, months, companions, trip):
    return prefs(priorities=(first, second), months=months, companions=companions,
                 trip_length=trip, types=("Nature Retreat", "Adventure Tourism"),
                 budget="tight", season="cold", language="Spanish")


@pytest.mark.parametrize("first, second", list(itertools.permutations(CRITERIA, 2)))
@pytest.mark.parametrize("months", [(), ("July",), ("March", "April")])
@pytest.mark.parametrize("companions", COMPANIONS)
@pytest.mark.parametrize("trip", ["weekend", "long"])
def test_every_flowchart_path_gives_an_answer(first, second, months, companions, trip):
    results = recommend(DESTS, _full(first, second, months, companions, trip))
    assert results, "nothing is a hard limit, so there is always an answer"
    for r in results:
        assert set(r.scores) == {first, second, "companions"}
        assert all(0 <= s <= 1 for s in r.scores.values())
        assert r.scores["companions"] == FIT_SCORE[r.destination.fit[companions]]


@pytest.mark.parametrize("bad", [
    dict(priorities=("type", "type")),
    dict(types=("Wellness", "Wellness")),
    dict(origin="LHR"),
    dict(trip_length="fortnight"),
    dict(priorities=("budget", "type"), budget="cheap"),
    dict(season="warm"),
    dict(priorities=("language", "type"), language=None),
    dict(months=("Smarch",)),
    dict(months=("May", "May")),
    dict(companions="pets"),
])
def test_invalid_preferences_are_rejected(bad):
    with pytest.raises(ValueError):
        recommend(DESTS, prefs(**bad))


@pytest.mark.parametrize("km, words", [
    (353, "about 1 hour"), (1_200, "about 2 hours"), (1_836, "about 3 hours"),
    (9_574, "about 12½ hours"), (16_000, "about 20½ hours"),
])
def test_flight_time_in_words(km, words):
    from wonderlust.planner import flight_hours, hours_words
    assert hours_words(flight_hours(km)) == words


# --- peak-season flights ---------------------------------------------------

def test_peak_months_make_flights_count_for_more():
    from wonderlust.planner import peak_share
    dests = {d.name: d for d in load_destinations()}
    origins = load_origins()
    uk, kenya = origins["United Kingdom"], origins["Kenya"]
    porto = dests["Porto"]
    km = route(porto, uk).km
    assert peak_share(("July", "August"), uk) == 1 and peak_share(("May",), uk) == 0
    assert peak_share(("July", "May"), uk) == 0.5
    assert peak_share((), uk) == 0                      # no months chosen: no adjustment
    assert peak_share(("January",), kenya) == 1 and peak_share(("July",), kenya) == 0
    off = budget_score(porto, km, "tight", ("May",), uk)
    peak = budget_score(porto, km, "tight", ("August",), uk)
    assert peak < off
    assert off == budget_score(porto, km, "tight")      # unchanged outside peak months
    assert budget_score(porto, km, "flexible", ("August",), uk) == 1
