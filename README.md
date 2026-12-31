# BIXI Rush Hour

**On weekdays, which BIXI stations lose or gain the most bikes to rider trips at rush hour, and does September 2024's pattern still hold in October 2024?**

> **Status:** in progress. There are no results yet. The answer and charts will go here.

BIXI is Montreal's bike-share system. When more trips start at a station than end there, riders drain it; when more end there, riders fill it. This project ranks stations by that imbalance in September 2024, then tests whether the ranking holds a month later.

## Method

1. **Measure.** For each station, count departures minus arrivals on weekdays, from 07:00 to 10:00 and from 16:00 to 19:00. Public holidays are excluded.
2. **Rank.** Average over September's weekdays to find the stations that lose and gain the most bikes.
3. **Freeze the rules.** Fix the time windows, cleaning rules and pass marks using September only, and tag that commit `rules-frozen`.
4. **Test.** Run the same code on October and report whether the pattern held, partly held or did not hold.

[SPEC.md](SPEC.md) has the full definitions, pass marks and milestones.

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
