# BIXI Rush Hour

**On weekdays, which BIXI stations lose or gain the most bikes to rider trips at rush hour, and does September 2024's pattern still hold in October 2024?**

## Answer so far

In September 2024, these stations changed the most on an average weekday:

| | Loses the most bikes to rider trips | Gains the most bikes |
|---|---|---|
| **Morning**, 07:00-10:00 | Parc Jeanne-Mance (du Mont-Royal / du Parc): 34 | Square-Victoria (Viger / du Square-Victoria): 159 |
| **Evening**, 16:00-19:00 | McTavish / Sherbrooke: 62 | de la Commune / Place Jacques-Cartier: 30 |

Four of the ten stations that gain the most bikes in the morning are among the ten that lose the most in the evening. This fits people riding to work or class and back.

![Top 10 stations losing and gaining bikes, morning and evening, September 2024](figures/top_stations.png)

> **Status:** in progress. The October test has not been run yet, so the second half of the question is still open.

BIXI is Montreal's bike-share system. When more trips start at a station than end there, the station loses bikes. When more end there, it gains bikes. This project ranks stations by that imbalance in September 2024, then tests whether the ranking holds a month later.

## Method

1. **Measure.** For each station, count departures minus arrivals on weekdays, from 07:00 to 10:00 and from 16:00 to 19:00. Public holidays are excluded.
2. **Rank.** Average over September's weekdays to find the stations that lose and gain the most bikes. Only stations with at least 10 departures and arrivals combined per weekday in the window are ranked.
3. **Freeze the rules.** Fix the time windows, cleaning rules and pass marks using September only, and tag that commit `rules-frozen`.
4. **Test.** Run the same code on October and report whether the pattern held, partly held or did not hold.

[analysis.ipynb](analysis.ipynb) has the full analysis. [SPEC.md](SPEC.md) has the definitions, pass marks and milestones.

## Setup

You need [uv](https://docs.astral.sh/uv/). From the project folder, run:

```bash
uv sync
uv run jupyter lab
```

The trip data is not in this repository. Download the 2024 file from [BIXI open data](https://bixi.com/en/open-data/) and save it as `data/OpenData2024.zip`. Leave it zipped.

## Limits

- The data covers rider trips only. It leaves out bikes moved by truck and riders who found no bike, so it cannot show when a station runs out.
- Two months of one year cannot show what happens every year.

## Credit

Trip data: BIXI Montréal, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
