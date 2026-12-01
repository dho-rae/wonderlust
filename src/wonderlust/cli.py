"""Interactive command-line version of Wonderlust, in the flowchart's order.

Run with:  python -m wonderlust     (from src/, or after pip install -e .)

input and print are passed in so the tests can drive a whole conversation.
"""

from __future__ import annotations

from .data import all_languages, find_country, load_destinations, load_origins
import re

from .planner import MONTHS, VACATION_TYPES, Preferences, flight_hours, hours_words, price_band, recommend

CRITERIA_MENU = {"1": ("type", "Vacation Type"), "2": ("budget", "Low Budget"),
                 "3": ("season", "Travel Season"), "4": ("language", "Language")}
FIT_WORD = {1: "great", 2: "good", 3: "less suited"}
WHO_FOR = {"solo": "on your own", "romance": "for couples", "family": "for families",
           "friends": "for friends"}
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
        tied = self.choose("Are you tied to travelling in particular months? (Yes / No): ",
                           {"yes": True, "y": True, "no": False, "n": False})
        if not tied:
            return ()
        lookup = {m.lower(): m for m in MONTHS} | {m[:3].lower(): m for m in MONTHS}
        while True:
            words = [w for w in re.split(r"[\s,]+|\band\b|\bor\b", self.ask(
                "Which month(s)? (e.g. May, June) ").strip().lower()) if w]
            months = [lookup.get(w) for w in words]
            if words and None not in months:
                return tuple(sorted(set(months), key=MONTHS.index))
            self.say(f"{SORRY} Could you check the spelling of the month names?")

    def trip_length(self):
        return self.choose("How long is the trip? (1. Weekend / 2. One week / 3. Two weeks or more): ",
                           {"1": "weekend", "2": "week", "3": "long"})

    def origin(self, origins):
        while True:
            country = find_country(self.ask("Where will you be flying from? "), origins)
            if country:
                o = origins[country]
                if o.main == o.hub:
                    self.say(f"I recommend flying from {o.main.name} ({o.main.iata}).")
                else:
                    self.say(f"I recommend flying from {o.main.name} ({o.main.iata}) for trips nearby, "
                             f"and {o.hub.name} ({o.hub.iata}) for long-haul.")
                return o
            self.say("Sorry, I couldn't find that country. Could you check the spelling?")

    def priority(self, ordinal, exclude=None):
        menu = {k: v for k, v in CRITERIA_MENU.items() if v[0] != exclude}
        listing = " / ".join(f"{k}. {label}" for k, (_, label) in menu.items())
        return self.choose(f"What is of {ordinal} importance to you? ({listing}): ",
                           {k: code for k, (code, _) in menu.items()})

    def vacation_types(self):
        letters = dict(zip("abcdefg", VACATION_TYPES))
        self.say("Select two vacation types in order of preference:")
        self.say(", ".join(f"{k}) {v}" for k, v in letters.items()))
        first = self.choose("First choice: ", letters)
        second = self.choose("Second choice: ", {k: v for k, v in letters.items() if v != first})
        return first, second

    def budget(self):
        return self.choose("How tight is your budget? (1. Tight / 2. Moderate / 3. Totally flexible): ",
                           {"1": "tight", "2": "moderate", "3": "flexible"})

    def season(self):
        return self.choose("Which do you prefer? (1. Hot / 2. Mild / 3. Cold): ",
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
        return self.choose("Who is coming with you? (1. Nobody / 2. Partner / 3. Family / 4. Friends): ",
                           {"1": "solo", "2": "romance", "3": "family", "4": "friends"})

    # --- the whole flow ---------------------------------------------------

    def run(self, destinations=None, origins=None):
        destinations = destinations or load_destinations()
        origins = origins or load_origins()
        languages = all_languages(destinations)

        self.say("Let's find your dream vacation spot together!")
        months = self.travel_months()
        trip = self.trip_length()
        origin = self.origin(origins)
        first = self.priority("utmost")
        prefs = Preferences(trip_length=trip, origin=origin, priorities=(first, first), months=months)
        self._branch(first, prefs, languages)
        self.say("Interesting...")
        second = self.priority("secondary", exclude=first)
        prefs.priorities = (first, second)
        self._branch(second, prefs, languages)
        prefs.companions = self.companions()

        results = recommend(destinations, prefs)[:SHOW_TOP]
        if not results:
            self.say("So sorry, nowhere in my collection is within reach for a trip that short :(")
            return None
        self.say("Voila! Your dream vacation lies in one of the following:")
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
        parts = [f"{d.name} {price_band(d)}".rstrip() + f": {d.types[0]} and {d.types[1].lower()}",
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
