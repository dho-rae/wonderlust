"""Interactive command-line version of Wonderlust.

Run with:  python -m wonderlust     (from the src/ folder, or after pip install -e .)

input and print are passed in as arguments so the tests can drive a whole
conversation without a keyboard.
"""

from __future__ import annotations

from .data import find_country, load_country_hubs, load_destinations
from .planner import HUBS, MONTHS, VACATION_TYPES, Preferences, recommend

CRITERIA_MENU = {"1": ("type", "Vacation Type"),
                 "2": ("budget", "Low Budget"),
                 "3": ("season", "Travel Season")}
FIT_LABEL = {1: "a great fit", 2: "a good fit", 3: "less suited"}
SORRY = "Sorry, I didn't quite catch that."
SHOW_TOP = 10


class Conversation:
    def __init__(self, ask=input, say=print):
        self.ask = ask
        self.say = say

    def choose(self, prompt: str, options: dict[str, str]) -> str:
        """Ask until the answer is one of the option keys (case-insensitive)."""
        keys = ", ".join(options)
        while True:
            answer = self.ask(prompt).strip().lower()
            if answer in options:
                return options[answer]
            self.say(f"{SORRY} Could you enter one of: {keys}?")

    # --- individual questions -------------------------------------------

    def travel_month(self) -> str | None:
        tied = self.choose("Are you tied to travelling in a particular month? (Yes / No): ",
                           {"yes": True, "y": True, "no": False, "n": False})
        if not tied:
            return None
        lookup = {m.lower(): m for m in MONTHS} | {m[:3].lower(): m for m in MONTHS}
        return self.choose("Which month? ", lookup)

    def priority(self, ordinal: str, exclude: str | None = None) -> str:
        menu = {k: v for k, v in CRITERIA_MENU.items() if v[0] != exclude}
        listing = " / ".join(f"{k}. {label}" for k, (_, label) in menu.items())
        return self.choose(f"What is of {ordinal} importance to you? ({listing}): ",
                           {k: code for k, (code, _) in menu.items()})

    def vacation_types(self) -> tuple[str, str]:
        self.say("Select two vacation types in order of preference:")
        self.say(", ".join(f"{k}) {v}" for k, v in VACATION_TYPES.items()))
        first = self.choose("First choice: ", VACATION_TYPES)
        remaining = {k: v for k, v in VACATION_TYPES.items() if v != first}
        second = self.choose("Second choice: ", remaining)
        return first, second

    def hub(self, country_hubs: dict[str, str]) -> str:
        while True:
            typed = self.ask("Which country will you be flying from? ")
            country = find_country(typed, country_hubs)
            if country:
                hub = country_hubs[country]
                self.say(f"I recommend flying from {HUBS[hub]} ({hub}).")
                return hub
            self.say("Sorry, I couldn't find that country. Could you check the spelling?")

    def budget(self) -> str:
        return self.choose("How (in)flexible is your budget? (1. Tight / 2. Moderate): ",
                           {"1": "tight", "2": "moderate", "tight": "tight",
                            "moderate": "moderate"})

    def season(self) -> str:
        return self.choose("Which season would you prefer to travel in? (1. Hot / 2. Cold): ",
                           {"1": "hot", "2": "cold", "hot": "hot", "cold": "cold"})

    def companions(self) -> str | None:
        alone = self.choose("Are you travelling alone? (Yes / No): ",
                            {"yes": True, "y": True, "no": False, "n": False})
        if alone:
            return None
        return self.choose("Who's coming with you? (1. Partner / 2. Family / 3. Friends): ",
                           {"1": "romance", "2": "family", "3": "friends",
                            "partner": "romance", "family": "family",
                            "friends": "friends"})

    # --- the whole flow ---------------------------------------------------

    def run(self, destinations=None, country_hubs=None) -> str | None:
        destinations = destinations or load_destinations()
        country_hubs = country_hubs or load_country_hubs()

        self.say("Let's find your dream vacation spot together!")
        month = self.travel_month()
        first = self.priority("utmost")
        prefs = Preferences(priorities=(first, first), month=month)
        self._ask_for(first, prefs, country_hubs)
        self.say("Interesting...")
        second = self.priority("secondary", exclude=first)
        prefs.priorities = (first, second)
        self._ask_for(second, prefs, country_hubs)
        prefs.companions = self.companions()

        results = recommend(destinations, prefs)
        if not results:
            self.say("So sorry, there aren't any spots that match your criteria :(")
            return None

        shown = results[:SHOW_TOP]
        self.say("Voila! Your dream vacation lies in one of the following:")
        for i, rec in enumerate(shown, 1):
            self.say(f"  {i}. {self.describe(rec)}")
        if len(results) > len(shown):
            self.say(f"  ...plus {len(results) - len(shown)} more. "
                     "Fix a month to narrow things down.")
        results = shown

        if len(results) == 1:
            choice = results[0]
        else:
            options = {str(i): r for i, r in enumerate(results, 1)}
            options |= {r.name.lower(): r for r in results}
            choice = self.choose("Which of these most appeals to you? (number or name) ",
                                 options)
        self.say(f"So you've settled on {choice.name}. Wonderful choice!")
        return choice.name

    def _ask_for(self, criterion: str, prefs: Preferences, country_hubs) -> None:
        if criterion == "type":
            prefs.types = self.vacation_types()
        elif criterion == "budget":
            prefs.hub = self.hub(country_hubs)
            prefs.budget = self.budget()
        else:
            prefs.season = self.season()

    @staticmethod
    def describe(rec) -> str:
        d = rec.destination
        parts = [f"{d.name} ({d.types[0]} / {d.types[1]})"]
        if rec.km_from_hub is not None:
            parts.append(f"{rec.km_from_hub:,} km away")
        if rec.companion_fit is not None:
            parts.append(FIT_LABEL[rec.companion_fit])
        if rec.suggested_months and len(rec.suggested_months) < 12:
            parts.append("best in " + ", ".join(m[:3] for m in rec.suggested_months))
        if rec.note:
            parts.append(rec.note.lower())
        return " · ".join(parts)


def main() -> None:
    try:
        Conversation().run()
    except (KeyboardInterrupt, EOFError):
        print("\nSafe travels!")


if __name__ == "__main__":
    main()
