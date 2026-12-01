from wonderlust.cli import Conversation
from wonderlust.data import load_destinations, load_origins

DESTS = load_destinations()
ORIGINS = load_origins()


def run(answers):
    answers = iter(answers)
    lines = []

    def ask(prompt):
        lines.append(prompt)
        return next(answers)

    choice = Conversation(ask=ask, say=lines.append).run(DESTS, ORIGINS)
    return choice, "\n".join(map(str, lines))


def test_language_then_type_path():
    choice, out = run(["no", "2", "United Kingdom", "4", "Spanish", "1", "e", "d", "2", "1"])
    assert "(LHR)" in out and "speaks Spanish" in out
    assert out.count(" from LHR") == 3         # top three only, as flight times
    assert choice is not None and "Wonderful choice!" in out


def test_budget_and_season_with_a_month():
    choice, out = run(["yes", "jul, aug", "1", "usa", "2", "1", "3", "1", "4", "1"])
    assert "(JFK)" in out
    assert "Jan" not in out              # suggestions only come from July and August
    assert choice is not None


def test_months_typed_badly_are_asked_again():
    choice, out = run(["yes", "julyish", "May and June", "2", "Spain", "3", "2", "1", "a", "b", "1", "1"])
    assert "check the spelling of the month names" in out
    assert choice is not None


def test_bad_answers_are_asked_again_and_first_priority_is_not_offered_twice():
    choice, out = run([
        "maybe", "no",          # bad yes/no
        "9", "1",               # bad trip length, then weekend
        "narnia", "France",     # unknown country
        "3", "1",               # first priority: Travel Season, hot
        "klingon", "3",         # second priority: nonsense, then Season again (not offered)
        "2", "1",               # ...then Low Budget, tight
        "5", "1", "1",          # bad companion, then nobody; pick the first
    ])
    assert "Could you try one of" in out
    assert "couldn't find that country" in out
    assert "secondary importance to you? (1. Vacation Type / 2. Low Budget / 4. Language)" in out
    assert choice is not None


def test_same_vacation_type_twice_is_refused():
    choice, out = run(["no", "3", "Japan", "1", "a", "a", "b", "2", "3", "3", "1"])
    assert out.count("Second choice:") == 2
    assert choice is not None
