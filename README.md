# Wonderlust

**Try it:** [dho-rae.github.io/wonderlust](https://dho-rae.github.io/wonderlust/)

Wonderlust picks three places for your next trip from 300 around the world. You fill in a short story about the trip ("I'm travelling in May, it's going to be a week away, flying from Leeds...") and say what matters most to you and what matters second: how you'd like to spend your days, keeping costs down, the weather, or a language you'd like to practise. As you go, it tells you what it's doing with each answer and how many places are still a good fit, then deals out three airmail postcards.

It began as my final project for CS521 (Information Structures with Python) at Boston University in spring 2024: a terminal program over 89 destinations I'd labelled by hand. In 2026 I rebuilt it: fixed the bugs, swapped my hand-made weather and price labels for real climate and price data, grew the list to 300 places, and gave it a web front end.

![Stacked bar chart of how many of the 300 places are hot each month, split into cheap and pricier. Hot places rise from 54 in January to 119 in August, while hot and cheap places only go from 32 to 38.](figures/hot_and_cheap_by_month.png)

The chart is why ranking your priorities matters. In August, 119 of the 300 places average 24 °C or more, more than twice as many as in January. But 71 of the 95 places that warm up are pricier ones (in the US, Italy, Spain, Japan and Greece, mostly), while 18 cheap ones drop out, most of them for their rainy season. So the number that are both hot and cheap barely moves, from 32 to 38. If you want both, Wonderlust asks which one comes first.

## How it works

The questions follow a flowchart I drew for the original project ([2024 version](docs/Flowchart.pdf)), updated for v2.

1. **When.** One or more months, or any time.
2. **How long, and from where.** A weekend means up to about 4½ hours in the air, a week up to about 12, and two weeks or more has no limit. You type your city; if the name exists in several countries (Durham, Newcastle, Cambridge), it asks which one. Places within 50 km of home are left out.
3. **Two priorities, in order,** from four:
   - **How you spend your days:** two of seven trip types (being pampered, slowing down, out after dark, eating your way around, soaking up the culture, chasing adrenaline, out in the wild). Every place has two. Both in your order scores 100%, both the other way round 80%, and just one of them 50% or 35%.
   - **Keeping costs down:** "a real bargain" or "good value". Scores the flight distance and how everyday prices (food, transport, places to stay) compare with the rest of the world.
   - **The weather:** hot (24 °C or more), mild (15 to 24 °C) or cold (under 10 °C), from each place's average temperature that month. Very wet months (over 200 mm of rain) count half.
   - **A language to practise:** full marks where it's the main language, 60% where it's widely spoken as a second one.
4. **Who's coming:** on your own, with a partner, family or friends.
5. **Ranking.** Each place's match is twice its score on your first priority, plus its score on the second, plus its fit for who's coming, out of four. Places are ranked, not ruled out: flight time is the only hard limit. You get three suggestions, each with its best months to go.

### Flights

Nobody has to pick an airport. Within your own country or continent, you fly from your country's main airport: a world hub near its biggest city if there is one, otherwise the airport there with the longest runway. Further afield, you fly long-haul from the nearest of 32 of the world's busiest hubs. Flight times are distance divided by 800 km/h, plus half an hour, rounded to the nearest half hour.

### The running count

On the web page, a small number under each answer counts the places that are still a good fit on everything you've said so far, meaning they score at least 60% on every part. 60% is where each scale turns from "partly" to "good": a good fit for couples, a second language spoken there, most of your months suiting. If the count reaches zero, the story stops and asks you to change an answer. If fewer than three places are a good fit, the extra postcards say they're the next closest.

## Data

| What | Source | Licence |
|---|---|---|
| 300 destinations, trip types, companion fit | My 2024 labels for the original 89; the 211 new places drafted with the same seven types | This repo |
| Monthly temperature and rainfall | [NASA POWER](https://power.larc.nasa.gov/) long-term monthly averages (`T2M`, `PRECTOTCORR`) | Free to use, with credit |
| Everyday prices | World Bank, [price level ratio of PPP to market exchange rate](https://data.worldbank.org/indicator/PA.NUS.PRVT.PLI) (`PA.NUS.PRVT.PLI`) | CC BY 4.0 |
| Coordinates, cities, languages | [GeoNames](https://www.geonames.org/), through the `geonamescache` package | CC BY 4.0 |
| Airports and runways | [OurAirports](https://ourairports.com/data/) | Public domain |

- **Places** are pinned to where you'd actually go: the Algarve at Faro, Bali at Denpasar, Patagonia at El Calafate (the full list is in `scripts/build_data.py`).
- **Prices** cover 295 of the 300 places, mostly 2025 figures. Cuba, Monaco, Taiwan and the Cook Islands aren't in the World Bank data, so they get a middling score for cost. On the postcards, $ means everyday prices under 45% of the US level, $$ 45 to 75%, and $$$ above that.
- **Companion fit** (Great, Good or Less suited): for the original 89 places, partner, family and friends are my own 2024 labels, kept as they were. Everything else, including going solo for all 300, comes from rules written from how I described each kind of trip (`scripts/companion_fit.py`). For example, a good solo trip is cultural, adventurous or sociable, not remote unless it's a wellness retreat, and not too expensive. As a check, I ran the rules on my original 89. They give the same label as I did for 43 of 89 places for couples, 42 for families and 62 for friends. Guessing at random in my own proportions would get about 30, 34 and 41.
- **Home towns** are the 33,961 towns of 15,000 people or more in GeoNames.

Climate and prices are downloaded with `scripts/fetch_sources.py` (standard library only); the other `scripts/build_*.py` files rebuild everything in `data/` from there.

## What changed from the 2024 version

The original code is kept in [`archive/`](archive/dream_vacation_planner_2024.py) for comparison.

| In 2024 | Now |
|---|---|
| The low-budget path never finished: `"1" not in range(1, 3)` compares a string with integers, so it asked for the budget forever | Every answer is checked against the menu, and asked again if it doesn't fit |
| An unexpected answer to the second question crashed the program | As above |
| The second question could offer the first priority again | It's removed from the menu |
| Data typos ("Rio ee Janeiro", "Queensland") silently dropped cities | One cleaned dataset, with tests that every place has complete data |
| Hot, cold and low-cost months were my own labels | Real monthly temperature, rainfall and price data |
| Four hub airports, with proximity ranked by hand (some wrongly) | Your country's main airport or the nearest of 32 hubs, by distance |
| Trip types only matched in exact order | Either order counts, with your order scoring higher |
| Each priority filtered the list, so two priorities often left nothing | Places are scored and ranked; only flight time is a hard limit |
| 89 places, budget and season only | 300 places, plus trip length, a language to practise and going solo |
| About 120 lines of duplicated logic, and the program ran on import | Pure scoring functions kept apart from the question-and-answer code |

## Run it

The planner needs only the Python standard library (3.10 or later).

```sh
git clone https://github.com/dho-rae/wonderlust.git
cd wonderlust
pip install -e .
wonderlust            # or: PYTHONPATH=src python -m wonderlust
```

An example session:

```
Are you tied to travelling in particular months? (Yes / No): no
How long is the trip? (1. Weekend / 2. One week / 3. Two weeks or more): 2
Which city will you be flying from? Leeds
I recommend flying from London Heathrow Airport (LHR).
What is of utmost importance to you? (1. Vacation Type / 2. Keeping costs down / 3. Travel Season / 4. Language): 1
Select two vacation types in order of preference:
a) Luxury Escape, b) Wellness, c) Urban Nightscape, d) Gastronomy, e) Cultural Immersion, f) Adventure Tourism, g) Nature Retreat
First choice: e
Second choice: d
What is of secondary importance to you? (2. Keeping costs down / 3. Travel Season / 4. Language): 2
What are you after? (1. A real bargain / 2. Good value): 1
Who is coming with you? (1. Nobody / 2. Partner / 3. Family / 4. Friends): 2
Voila! Your dream vacation lies in one of the following:
  1. Porto $$: Cultural Immersion and Gastronomy; about 2 hours from LHR; great for couples; best in May, Jun, Jul, Aug, Sep, Oct
  2. Seville $$: Cultural Immersion and Gastronomy; about 2½ hours from LHR; great for couples; best in Apr, May, Jun, Sep, Oct
  3. Rome $$: Cultural Immersion and Gastronomy; about 2½ hours from LHR; great for couples; best in May, Jun, Jul, Aug, Sep, Oct
Which of these most appeals to you? (number or name) 1
So you've settled on Porto. Wonderful choice!
```

To run the web page locally, serve the `docs/` folder (`python -m http.server -d docs`) and open http://localhost:8000.

## Tests

```sh
pip install -r requirements-dev.txt
pytest          # 343 tests: the data, each scoring rule, routing, every question path in the terminal app
npm test        # the web version matches Python on 864 saved cases
```

The web page runs its own copy of the planner in JavaScript (`docs/planner.js`). To stop the two drifting apart, `scripts/export_web.py` saves Python's answers for 864 combinations of preferences, and the JavaScript test has to reproduce every one. GitHub Actions runs both on every push.

## Project layout

```
src/wonderlust/   planner.py (scoring and routing), data.py (loading), cli.py (terminal app)
docs/             the web page, served by GitHub Pages, plus the 2024 flowchart
data/             the built datasets; sources/ holds the climate and price downloads, raw/ the original spreadsheet
scripts/          fetch_sources.py, build_*.py, export_web.py, make_figures.py
figures/          the chart above
tests/            pytest suite, saved cases and the JavaScript test
archive/          the 2024 course submission, unchanged
```

## Limitations

- **Country-level prices.** Everyday costs are a national average, so Venice and the Dolomites look the same as rural Italy, and hotel prices in peak season aren't counted at all.
- **Flight times are estimates.** They come from straight-line distance, not timetables, and assume a direct flight. A long-haul trip from a small country may well need a connection first, which isn't counted.
- **Averages, not forecasts.** The weather is what a place is typically like that month, not what it'll be like on your dates.
- **Judgement calls.** Trip types and companion fit are opinions, mine or rules built from mine, and the 211 new places weren't reviewed one by one.
- **300 places.** It's a curated list to spark ideas, not a search engine.
