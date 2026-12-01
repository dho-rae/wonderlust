# Wonderlust

[![tests](https://github.com/dho-rae/wonderlust/actions/workflows/tests.yml/badge.svg)](https://github.com/dho-rae/wonderlust/actions/workflows/tests.yml)

**Try it:** [dho-rae.github.io/wonderlust](https://dho-rae.github.io/wonderlust/)

Wonderlust picks three places for your next trip from 300 around the world. You fill in a short story about the trip ("I'm travelling in May, it's going to be a week away, flying from Leeds...") and say what matters most to you and what matters second: how you'd like to spend your days, keeping costs down, the weather, or a language you'd like to practise. As you go, it tells you what it's doing with each answer and how many places are still a good fit, then deals out three airmail postcards.

Wonderlust started life as my final project for CS521 (Information Structures with Python) at Boston University in spring 2024. The brief was Python only, so it was a terminal program: you answered questions at the command line and it searched 89 destinations I'd labelled by hand. In 2026 I came back to it to turn it into something people could actually play with. I swapped my hand-made labels for real climate and price data, grew the list to 300 places, and built a web version on top. The Python planner is still the heart of it. The web page runs a JavaScript copy, tested against the Python on 864 sets of answers so the two always agree.

## How it works

The questions follow a flowchart I first drew for the course project ([2024 version](docs/Flowchart.pdf)) and have kept up to date in FigJam as the app grew.

<details>
<summary><b>See the current flowchart</b></summary>
<br>
<img src="docs/flowchart-v2.png" alt="Flowchart of Wonderlust: travel months, trip length, home city (asking which country if the name is shared), flight routing, two ranked priorities each with its own question, who's coming, ranking, and the top three postcards." width="700">
</details>


1. **When.** One or more months, or any time.
2. **How long, and from where.** A weekend means up to about 4½ hours in the air, a week up to about 12, and two weeks or more has no limit. You type your city; if the name exists in several countries (Durham, Newcastle, Cambridge), it asks which one. Places within 50 km of home are left out.
3. **Two priorities, in order,** from four:
   - **How you spend your days:** two of seven trip types (being pampered, slowing down, out after dark, eating your way around, soaking up the culture, chasing adrenaline, out in the wild). Every place has two. Both in your order scores 100%, both the other way round 80%, and just one of them 50% or 35%.
   - **Keeping costs down:** "a real bargain" or "good value". Scores the flight distance and how everyday prices (food, transport, places to stay) compare with the rest of the world. Flights in the busiest holiday months tend to cost more, so if you're travelling in July, August or December (December or January if you fly from the southern hemisphere), flights count as 30% longer.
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

## What's new since 2024

| 2024 | 2026 |
|---|---|
| A terminal program | The same Python planner, plus a web page anyone can try |
| 89 places, with weather and price seasons labelled by hand | 300 places, with real monthly temperature, rainfall and price data |
| Four hub airports | Your country's main airport, or the nearest of 32 world hubs |
| Each priority narrowed the list down | Places are scored and ranked, so there's always a shortlist |
| Budget, season and trip type | Plus trip length, a language to practise and going solo |
| Trip types matched in your order | Either order counts, with your order scoring higher |
| Checked by hand | 343 automated tests, run on every push |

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
Where should you go? Let's find out.
Are you travelling in particular months? (Yes / No): no
How long is the trip? (1. A weekend away / 2. A week away / 3. Two weeks or more): 2
Which city are you flying from? Leeds
You'd fly from London Heathrow Airport (LHR).
What matters most to you? (1. How I spend my days / 2. Keeping costs down / 3. The weather / 4. Practising a language): 1
How would you love to spend your days? Pick two, favourite first:
a) being pampered, b) slowing down, c) out after dark, d) eating my way around, e) soaking up the culture, f) chasing adrenaline, g) out in the wild
First choice: e
Second choice: d
And second to that? (2. Keeping costs down / 3. The weather / 4. Practising a language): 2
What are you after? (1. A real bargain / 2. Good value): 1
Who's coming? (1. On my own / 2. With my partner / 3. With family / 4. With friends): 2
So here's where I'd send you:
  1. Porto $$: soaking up the culture and eating my way around; about 2 hours from LHR; great for couples; best in May, Jun, Jul, Aug, Sep, Oct
  2. Seville $$: soaking up the culture and eating my way around; about 2½ hours from LHR; great for couples; best in Apr, May, Jun, Sep, Oct
  3. Rome $$: soaking up the culture and eating my way around; about 2½ hours from LHR; great for couples; best in May, Jun, Jul, Aug, Sep, Oct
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
docs/             the web page, served by GitHub Pages, plus the flowcharts (2024 and current)
data/             the built datasets; sources/ holds the climate and price downloads, raw/ the original spreadsheet
scripts/          fetch_sources.py, build_*.py, export_web.py
tests/            pytest suite, saved cases and the JavaScript test
```

## Limitations

- **Country-level prices.** Everyday costs are a national average, so Venice and the Dolomites look the same as rural Italy, and hotel prices in peak season aren't counted at all.
- **Flight prices are estimated, not looked up.** Month-by-month fares for routes worldwide are only sold commercially, so cost goes by distance with a simple peak-season markup. It can't see a cheap deal or a route that's pricey for its length.
- **Flight times are estimates.** They come from straight-line distance, not timetables, and assume a direct flight. A long-haul trip from a small country may well need a connection first, which isn't counted.
- **Averages, not forecasts.** The weather is what a place is typically like that month, not what it'll be like on your dates.
- **Judgement calls.** Trip types and companion fit are opinions, mine or rules built from mine, and the 211 new places weren't reviewed one by one.
- **300 places.** It's a curated list to spark ideas, not a search engine.
