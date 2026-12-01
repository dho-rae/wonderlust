from wonderlust.cli import Conversation
from wonderlust.data import load_cities, load_destinations, load_origins

DESTS = load_destinations()
ORIGINS = load_origins()
CITIES = load_cities()


def run(answers):
    answers = iter(answers)
    lines = []

    def ask(prompt):
        lines.append(prompt)
        return next(answers)

    choice = Conversation(ask=ask, say=lines.append).run(DESTS, ORIGINS, CITIES)
    return choice, "\n".join(map(str, lines))


def test_language_then_type_path():
    choice, out = run(["no", "2", "Leeds", "4", "Spanish", "1", "e", "d", "2", "1"])
    assert "(LHR)" in out and "speaks Spanish" in out
    assert out.count(" from LHR") == 3         # top three only, as flight times
    assert choice is not None and "Wonderful choice!" in out


def test_budget_and_season_with_a_month():
    choice, out = run(["yes", "jul, aug", "1", "Chicago", "2", "1", "3", "1", "4", "1"])
    assert "(JFK)" in out
    assert "Jan" not in out              # suggestions only come from July and August
    assert choice is not None


def test_months_typed_badly_are_asked_again():
    choice, out = run(["yes", "julyish", "May and June", "2", "Edinburgh", "3", "2", "1", "a", "b", "1", "1"])
    assert "check the spelling of the month names" in out
    assert choice is not None


def test_bad_answers_are_asked_again_and_first_priority_is_not_offered_twice():
    choice, out = run([
        "maybe", "no",          # bad yes/no
        "9", "1",               # bad trip length, then weekend
        "narnia", "France",     # unknown town, then its country
        "3", "1",               # first priority: the weather, hot
        "klingon", "3",         # second priority: nonsense, then Season again (not offered)
        "2", "1",               # ...then keeping costs down, a real bargain
        "5", "1", "1",          # bad companion, then nobody; pick the first
    ])
    assert "Could you try one of" in out
    assert "I don't know that town yet" in out
    assert "And second to that? (1. How I spend my days / 2. Keeping costs down / 4. Practising a language)" in out
    assert choice is not None


def test_same_vacation_type_twice_is_refused():
    choice, out = run(["no", "3", "Osaka", "1", "a", "a", "b", "2", "2", "3", "1"])
    assert out.count("Second choice:") == 2
    assert choice is not None


def test_a_city_in_several_countries_asks_which_one():
    choice, out = run(["no", "2", "Newcastle", "United Kingdom", "3", "1", "1", "a", "b", "1", "1"])
    assert "Which Newcastle?" in out and "United Kingdom" in out
    assert "(LHR)" in out


def test_your_own_city_is_never_suggested():
    from wonderlust.planner import Preferences, recommend
    london = (51.5074, -0.1278)
    p = Preferences(trip_length="weekend", origin=ORIGINS["United Kingdom"], priorities=("type", "season"),
                    types=("Urban Nightscape", "Cultural Immersion"), season="mild", companions="friends")
    assert "London" in [r.name for r in recommend(DESTS, p)]
    p.home = london
    assert "London" not in [r.name for r in recommend(DESTS, p)]


def test_obvious_cities_dont_ask_and_a_country_can_be_given():
    from wonderlust.data import city_candidates
    codes = {"canada": "CA", "united kingdom": "GB"}
    assert [c["country_code"] for c in city_candidates("London", CITIES, codes)] == ["GB"]
    assert [c["country_code"] for c in city_candidates("London, Canada", CITIES, codes)] == ["CA"]
    assert len(city_candidates("Newcastle", CITIES, codes)) == 3


def test_budget_has_no_flexible_option_once_cost_is_a_priority():
    choice, out = run(["no", "2", "Leeds", "2", "3", "1", "3", "3", "1", "1"])
    assert out.count("What are you after?") == 2      # "3" is refused, "1" (a real bargain) accepted
    assert "Totally flexible" not in out
    assert choice is not None
