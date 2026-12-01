"""Interactive command-line version of Wonderlust, in the flowchart's order.

The wording matches the web page (docs/app.js), so both read the same.

Run with:  python -m wonderlust     (from src/, or after pip install -e .)

input and print are passed in so the tests can drive a whole conversation.
"""

from __future__ import annotations

from .data import _key, all_languages, city_candidates, find_country, load_cities, load_destinations, load_origins
import re

from .planner import MONTHS, VACATION_TYPES, Preferences, flight_hours, hours_words, price_band, recommend

CRITERIA_MENU = {"1": ("type", "How I spend my days"), "2": ("budget", "Keeping costs down"),
                 "3": ("season", "The weather"), "4": ("language", "Practising a language")}
# The words for each vacation type; the data keeps the original names.
DAYS = {"Luxury Escape": "being pampered", "Wellness": "slowing down",
        "Urban Nightscape": "out after dark", "Gastronomy": "eating my way around",
        "Cultural Immersion": "soaking up the culture", "Adventure Tourism": "chasing adrenaline",
        "Nature Retreat": "out in the wild"}
FIT_WORD = {1: "great", 2: "good", 3: "less suited"}
WHO_FOR = {"solo": "on your own", "romance": "for couples", "family": "for families",
           "friends": "with friends"}
SORRY = "Sorry, I didn't quite catch that."
SHOW_TOP = 3


class Conversation:
    def __init__(self, ask=input, say=print):
        self.ask = ask
        self.say = say

    def choose(self, prompt: str, options: dict):
        """Ask until the answer is one of the option keys (case-insensitive)."""
        while True:
            answer = self.ask(prompt).strip().lower()
            if answer in options:
                return options[answer]
            self.say(f"{SORRY} Could you try one of: {', '.join(list(options)[:8])}?")

    # --- questions, in flowchart order -----------------------------------

    def travel_months(self):
        tied = self.choose("Are you travelling in particular months? (Yes / No): ",
                           {"yes": True, "y": True, "no": False, "n": False})
        if not tied:
            return ()
        lookup = {m.lower(): m for m in MONTHS} | {m[:3].lower(): m for m in MONTHS}
        while True:
            words = [w for w in re.split(r"[\s,]+|\band\b|\bor\b", self.ask(
                "Which months? (e.g. May, June) ").strip().lower()) if w]
            months = [lookup.get(w) for w in words]
            if words and None not in months:
                return tuple(sorted(set(months), key=MONTHS.index))
            self.say(f"{SORRY} Could you check the spelling of the month names?")

    def trip_length(self):
        return self.choose("How long is the trip? (1. A weekend away / 2. A week away / 3. Two weeks or more): ",
                           {"1": "weekend", "2": "week", "3": "long"})

    def origin(self, origins, cities):
        """Ask for a city; work out the country, asking only if it's unclear."""
        by_code = {o.country_code: name for name, o in origins.items()}
        codes = {_key(name): o.country_code for name, o in origins.items()}
        typed = self.ask("Which city are you flying from? ")
        found = [c for c in city_candidates(typed, cities, codes) if c["country_code"] in by_code]
        home = None
        if len(found) == 1:
            home = found[0]
        elif found:
            options = {str(i): c for i, c in enumerate(found, 1)}
            options |= {by_code[c["country_code"]].lower(): c for c in found}
            listing = " / ".join(f"{i}. {by_code[c['country_code']]}" for i, c in enumerate(found, 1))
            home = self.choose(f"Which {typed.split(',')[0].strip().title()}? ({listing}): ", options)
        if home:
            country = by_code[home["country_code"]]
        else:
            country = find_country(typed.split(",")[-1], origins)
            while not country:
                country = find_country(self.ask("I don't know that town yet. Which country is it in? "), origins)
        o = origins[country]
        if o.main == o.hub:
            self.say(f"You'd fly from {o.main.name} ({o.main.iata}).")
        else:
            self.say(f"You'd fly from {o.main.name} ({o.main.iata}) for trips nearby, "
                     f"and {o.hub.name} ({o.hub.iata}) for long-haul.")
        return o, ((home["lat"], home["lon"]) if home else None)

    def priority(self, question, exclude=None):
        menu = {k: v for k, v in CRITERIA_MENU.items() if v[0] != exclude}
        listing = " / ".join(f"{k}. {label}" for k, (_, label) in menu.items())
        return self.choose(f"{question} ({listing}): ",
                           {k: code for k, (code, _) in menu.items()})

    def vacation_types(self):
        letters = dict(zip("abcdefg", VACATION_TYPES))
        self.say("How would you love to spend your days? Pick two, favourite first:")
        self.say(", ".join(f"{k}) {DAYS[v]}" for k, v in letters.items()))
        first = self.choose("First choice: ", letters)
        second = self.choose("Second choice: ", {k: v for k, v in letters.items() if v != first})
        return first, second

    def budget(self):
        # Only asked when keeping costs down is a priority, so there's no "flexible" here.
        return self.choose("What are you after? (1. A real bargain / 2. Good value): ",
                           {"1": "tight", "2": "moderate"})

    def season(self):
        return self.choose("How would you like the weather? (1. Hot / 2. Mild / 3. Cold): ",
                           {"1": "hot", "2": "mild", "3": "cold"})

    def language(self, languages):
        lookup = {l.lower(): l for l in languages}
        self.say("For example: " + ", ".join(languages[1:9]) + ".")
        while True:
            typed = self.ask("Which language would you like to practise? ").strip().lower()
            if typed in lookup:
                return lookup[typed]
            self.say("I don't have anywhere that speaks that one yet. Could you try another?")

    def companions(self):
        return self.choose("Who's coming? (1. On my own / 2. With my partner / 3. With family / 4. With friends): ",
                           {"1": "solo", "2": "romance", "3": "family", "4": "friends"})

    # --- the whole flow ---------------------------------------------------

    def run(self, destinations=None, origins=None, cities=None):
        destinations = destinations or load_destinations()
        origins = origins or load_origins()
        cities = cities or load_cities()
        languages = all_languages(destinations)

        self.say("Where should you go? Let's find out.")
        months = self.travel_months()
        trip = self.trip_length()
        origin, home = self.origin(origins, cities)
        first = self.priority("What matters most to you?")
        prefs = Preferences(trip_length=trip, origin=origin, priorities=(first, first), months=months, home=home)
        self._branch(first, prefs, languages)
        second = self.priority("And second to that?", exclude=first)
        prefs.priorities = (first, second)
        self._branch(second, prefs, languages)
        prefs.companions = self.companions()

        results = recommend(destinations, prefs)[:SHOW_TOP]
        if not results:
            self.say("Nowhere in the collection is in reach for a trip that short. Try a week away.")
            return None
        self.say("So here's where I'd send you:")
        for i, r in enumerate(results, 1):
            self.say(f"  {i}. {self.describe(r, prefs)}")
        options = {str(i): r for i, r in enumerate(results, 1)} | {r.name.lower(): r for r in results}
        choice = self.choose("Which of these most appeals to you? (number or name) ", options)
        self.say(f"So you've settled on {choice.name}. Wonderful choice!")
        return choice.name

    def _branch(self, criterion, prefs, languages):
        if criterion == "type":
            prefs.types = self.vacation_types()
        elif criterion == "budget":
            prefs.budget = self.budget()
        elif criterion == "season":
            prefs.season = self.season()
        else:
            prefs.language = self.language(languages)

    @staticmethod
    def describe(r, prefs) -> str:
        d = r.destination
        parts = [f"{d.name} {price_band(d)}".rstrip() + f": {DAYS[d.types[0]]} and {DAYS[d.types[1]]}",
                 f"{hours_words(flight_hours(r.route.km))} from {r.route.airport.iata}",
                 f"{FIT_WORD[d.fit[prefs.companions]]} {WHO_FOR[prefs.companions]}"]
        if "language" in prefs.priorities and prefs.language in d.languages:
            parts.append(f"speaks {prefs.language}")
        if not prefs.months and len(r.best_months) == 12:
            parts.append("good all year round")
        elif r.best_months and r.best_months != prefs.months:
            parts.append("best in " + ", ".join(m[:3] for m in r.best_months))
        elif prefs.months and not r.best_months:
            parts.append("not at its best in your months")
        return "; ".join(parts)


def main() -> None:
    try:
        Conversation().run()
    except (KeyboardInterrupt, EOFError):
        print("\nSafe travels!")


if __name__ == "__main__":
    main()
