# Wonderlust

**Try it:** [dho-rae.github.io/wonderlust](https://dho-rae.github.io/wonderlust/)

Wonderlust answers a question most travel sites dodge: *if I can only have two of good weather, a low price and the right kind of trip, where should I go?* You rank what matters most and what matters second, and it narrows 89 destinations down to the ones that fit both, along with the months to go.

It started as my final project for CS521 (Information Structures with Python) at Boston University in spring 2024: a terminal program built on sets and dictionaries. In 2026 I went back to it, fixed the bugs, cleaned up the data, added tests and gave it a web front end.

![Bar chart of destinations that are both hot and in their low-cost season, by month. June peaks at 13; January, February, November and December have none.](figures/hot_and_cheap_by_month.png)

The chart shows why ranking matters. Only 21 of the 89 destinations are ever hot and in their low-cost season at the same time, so asking for both usually leaves you with very little. Wonderlust makes you pick which one comes first.

## How it works

The logic follows [the original flowchart](docs/Flowchart.pdf):

1. **Month (optional).** Fix a travel month, or leave it open.
2. **Two priorities, in order.** Pick from *vacation type*, *low budget* and *travel season*. The second question no longer offers whatever you picked first.
3. **Each priority filters the list:**
   - **Vacation type:** you pick two of seven types (Luxury Escape, Wellness, Urban Nightscape, Gastronomy, Cultural Immersion, Adventure Tourism, Nature Retreat). Every destination is tagged with two. Matches in your order come first, but the reverse order counts too.
   - **Low budget:** your country is mapped to the nearest of four hub airports (Boston, London Heathrow, Istanbul, Singapore). A *tight* budget allows flights up to 5,000 km and a *moderate* one up to 10,000 km. If you've fixed a month, the destination also has to be in its low-cost season then.
   - **Season:** hot or cold. With a fixed month, it keeps the destinations that are hot (or cold) that month.
4. **The answer is the overlap** of the two filtered lists. Priority order decides which questions you're asked; it doesn't change who ends up on the list.
5. **Who you're travelling with (optional).** Partner, family or friends reorders the list so the best fits come first.
6. **When to go.** If you didn't fix a month, each result shows its best months: the months that suit your season, or its low-cost months, or the overlap if you chose both.

## What changed from the 2024 version

The original code is kept in [`archive/`](archive/dream_vacation_planner_2024.py) for comparison.

| Problem in 2024 | Fix |
|---|---|
| The low-budget path never finished: `"1" not in range(1, 3)` compares a string with integers, so it asked for the budget forever | Input is checked against the menu options |
| An unexpected answer to the second question crashed the program | Every question re-asks until it gets a valid answer |
| The second question could repeat the first priority | The first priority is removed from the menu |
| Country lookup was case-sensitive and three countries sat under two hubs | Matching ignores case and accents, accepts common short forms ("UK", "USA"), and each country has one hub |
| Data typos ("Rio ee Janeiro", "Queensland") silently dropped cities | One cleaned CSV, with tests that every destination has complete data |
| Hub proximity was ranked by hand, and some ranks were wrong (Sedona and Miami nearest Istanbul, Manila nearest Istanbul rather than Singapore) | Distances calculated from coordinates |
| Season with no month matched 84 of 89 cities, so it filtered almost nothing | Suggests the best months instead |
| Vacation types only matched in exact order: just 31 of the 42 ordered pairs returned anything | Either order matches, with exact order ranked first |
| About 120 lines of duplicated logic, and the program ran on import | One pure function per filter, kept apart from the input and output code |

## Data

- **`data/destinations.csv`:** 89 destinations. I hand-compiled the vacation types, hot and cold months, low-cost months and companion fit for the original project. They're judgement calls rather than measurements, so treat them as a curated guide.
- **`data/countries.csv`:** 196 countries, each mapped to its nearest hub by the distance from its capital.
- **Distances** are great-circle distances calculated from coordinates in [GeoNames](https://www.geonames.org/) (CC BY 4.0), loaded through the `geonamescache` package. Regions are placed at the town people usually fly into: the Algarve at Faro, Bali at Denpasar, Bora Bora at Papeete, Patagonia at El Calafate, and so on (the full list is in `scripts/build_data.py`).
- **`data/raw/Destinations.xlsx`** is the original spreadsheet. `scripts/build_data.py` rebuilds both CSVs from it.

## Run it

The app needs only the Python standard library (3.10 or later).

```sh
git clone https://github.com/dho-rae/wonderlust.git
cd wonderlust
pip install -e .
wonderlust            # or: PYTHONPATH=src python -m wonderlust
```

An example session:

```
Are you tied to travelling in a particular month? (Yes / No): no
What is of utmost importance to you? (1. Vacation Type / 2. Low Budget / 3. Travel Season): 1
First choice: e
Second choice: d
What is of secondary importance to you? (2. Low Budget / 3. Travel Season): 2
Which country will you be flying from? United Kingdom
I recommend flying from London Heathrow (LHR).
How (in)flexible is your budget? (1. Tight / 2. Moderate): 1
Are you travelling alone? (Yes / No): no
Who's coming with you? (1. Partner / 2. Family / 3. Friends): 1
Voila! Your dream vacation lies in one of the following:
  1. Porto (Cultural Immersion / Gastronomy) · 737 km away · a great fit · best in Jan, Feb, Nov, Dec
  2. Rome (Cultural Immersion / Gastronomy) · 1,449 km away · a great fit · best in Jan, Feb, Mar, Nov, Dec
  ...
  7. Naples (Gastronomy / Cultural Immersion) · 1,631 km away · a good fit · best in Jan, Feb, Mar, Nov, Dec
```

To run the web page locally, serve the `docs/` folder (`python -m http.server -d docs`) and open http://localhost:8000.

## Tests

```sh
pip install -r requirements-dev.txt
pytest          # 82 tests: data checks, each filter, every flowchart path, the CLI
npm test        # the web version matches Python on 432 saved cases
```

The web page reimplements the planner in JavaScript (`docs/planner.js`). To stop the two drifting apart, `scripts/export_web.py` saves Python's answers for 432 combinations of preferences, and the JS test has to reproduce every one. GitHub Actions runs both suites on every push.

## Project layout

```
src/wonderlust/   planner.py (rules), data.py (loading), cli.py (terminal app)
docs/             the web page, served by GitHub Pages, plus the flowchart
data/             cleaned CSVs; raw/ holds the original spreadsheet
scripts/          build_data.py, export_web.py, make_figures.py
tests/            pytest suite, golden cases and the JS parity test
archive/          the 2024 course submission, unchanged
```

## Limitations

- **No live prices.** "Budget" is flight distance from a hub, which stands in for cost but isn't the same thing. Real fares, hotel prices and exchange rates would make the low-budget filter far sharper.
- **Four hubs.** Everyone flies from Boston, London, Istanbul or Singapore, so someone in Lagos or Lima gets a long first leg the app doesn't count.
- **Hand-made labels.** Season, price and fit labels come from my own research in 2024 and haven't been checked against climate or pricing data.
- **89 places.** It's a curated list, not a search engine.
