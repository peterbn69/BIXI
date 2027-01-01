# BIXI Rush-Hour: SPEC

**Status:** version 1, 2026-12-30. Lines marked *(proposed)* were added to the original plan and can still be changed until step 4A.

## 1. Question

**On weekdays, which BIXI stations lose or gain the most bikes to rider trips at rush hour, and does September 2024's pattern still hold in October 2024?**

The result is one sentence (it held, partly held, or did not hold) backed by a ranking and a test. "Did not hold" is a valid finish.

**Reader:** someone reviewing a portfolio. The README opens with the answer and a chart, and the code is tidy enough to be judged.

## 2. Scope

| In | Out for now |
|---|---|
| September 2024 ranking, morning and evening | Demand forecasting (see section 9) |
| October 2024 test | Weekends, other months, other years |
| Notebook, 3 charts, README | Dashboard, web app, live station data |

**Rule:** add nothing until milestone 3B is done.

## 3. Definitions

| Term | Meaning |
|---|---|
| Station | One or more names in the file. Names are merged when they were used at exactly the same place, or when they are at most 150 m apart and one started as the other stopped (an overlap of up to 2 hours is allowed). One name at several places is one station. The most used name is kept. Decided 2026-12-31, from September only. |
| Net flow | Departures minus arrivals, for one station in one window. **Positive means the station lost bikes.** Label charts "bikes lost" and "bikes gained", because the sign is easy to misread. |
| Average net flow | Total net flow divided by **all** counted weekdays in the month. A weekday with no trips counts as 0. |
| Net flow share | Net flow divided by (departures + arrivals). Shows whether a big gap only means a big station. |
| Morning, evening | 07:00-10:00 and 16:00-19:00 Montreal time. Start included, end excluded. The morning window is final (decided 2026-12-31, after September's hourly chart). The evening one can be adjusted once, using September only, in 3A. |
| Counted weekdays | September: 20 (21 minus Labour Day, Sept 2). October: 22 (23 minus Thanksgiving, Oct 14). |
| Eligible station | At least 10 departures + arrivals per counted weekday in that window, in September *(proposed)*. Stops tiny stations from distorting shares and rank correlation. |

Departures use the start time. Arrivals use the end time. One trip can therefore count in a window at one end only.

## 4. Data

- **Source:** 2024 file from [BIXI open data](https://bixi.com/en/open-data/). License CC BY 4.0, so credit BIXI Montréal.
- **File:** the ZIP (500 MB) holds one CSV, `DonneesOuvertes (2).csv` (2.6 GB unzipped). Read it in chunks through `zipfile`, without unzipping. Giving pandas the ZIP's path instead loads the whole file into memory (about 5 GB). Rows are not sorted by time, so every chunk must be read.
- **Size:** 13,275,326 trips in 2024, of which 2,013,156 started in September (before cleaning).
- **Columns used:** `STARTSTATIONNAME`, `STARTSTATIONLATITUDE`, `STARTSTATIONLONGITUDE`, `STARTTIMEMS`, and the matching `END...` columns. Borough (`...ARRONDISSEMENT`) is optional.
- **Not in the file:** station ID, member type, truck moves, riders who found no bike.
- **Missing values in September:** 11,847 trips have no end station, coordinates or time. No start values are missing.
- **Very short and long trips are still in the file.** The source says trips under 1 minute or over 2 hours are excluded, but September has 30,236 under 1 minute (29,099 of them back to the same station) and 5,321 over 2 hours. Both are dropped, which applies the source's own rule (decided 2026-12-31, from September only). Trips of exactly 1 minute or 2 hours stay.
- **Not a real station:** `Cyclo PBSC`, with coordinates 0, 0, ends 3 September trips. All 3 lasted over 2 hours, so cleaning already drops them.

**Month boundaries, in raw milliseconds.** Months start at midnight in Montreal, which is 04:00 UTC. Filter on these when saving a month, or four hours of trips land in the wrong month.

| Month | `STARTTIMEMS` from (included) | to (excluded) |
|---|---|---|
| September 2024 | 1725163200000 | 1727755200000 |
| October 2024 | 1727755200000 | 1730433600000 |

**Confirmed in 1B:** times are milliseconds in UTC. Read that way, the weekday peaks fall at 08:00 and 17:00 in Montreal, and the raw peaks move one hour earlier when daylight saving time starts in March.

## 5. Tech stack

| Tool | Used for |
|---|---|
| Python 3.15 | Language |
| pandas 3.1 | Chunked reading, cleaning, grouping |
| NumPy | Array maths, distances between coordinates |
| Matplotlib, Seaborn | Charts. A longitude/latitude scatter plot serves as the map. |
| PyArrow | Saves each month as Parquet, a compact format that reloads fast and keeps column types |
| SciPy | Spearman rank correlation |
| JupyterLab | Notebook |
| pytest | A few small tests of the net flow function |
| uv, `uv.lock` | Environment, with exact versions pinned. `requirements.txt` pins the main libraries for pip users. |
| Git, GitHub | Version control and publishing |

Left out on purpose: Polars, DuckDB and Dask (chunked pandas is enough for one month), Folium (adds an interactive map the question does not need). scikit-learn joins only in the later phase.

## 6. Repository layout

One notebook tells the story, and one small package holds the functions it calls.

```
BIXI/
├── README.md
├── SPEC.md
├── pyproject.toml      # dependencies and Python version
├── uv.lock             # exact versions of everything
├── requirements.txt    # pinned main libraries, for pip users
├── .python-version
├── .gitignore          # excludes data/, caches and the agent files below
├── src/bixi/           # load, clean, net_flow, compare
├── test_bixi.py
├── analysis.ipynb      # the story: calls bixi, shows charts
├── station_decisions.csv   # every suspect station name, with its decision
├── figures/
├── data/               # never committed
└── AGENTS.md, CLAUDE.md   # for AI agents, local only, never committed
```

September and October must go through the **same functions**, with the month as the only difference. That is what makes the test fair.

## 7. The October test

**Fairness rule:** choose the windows, eligibility, cleaning and pass marks using September only. Commit them, then tag the commit `rules-frozen` before computing any October net flow.

**Prediction:** each station's October average net flow equals its September average net flow.

**Stations compared:** eligible in September and present in October. Report how many are missing in October.

**Measures, for each window:**

| Measure | Question it answers |
|---|---|
| Average error (MAE), against predicting 0 for every station | Is September better than knowing nothing? |
| Spearman rank correlation | Do stations keep their order? |
| Top-10 overlap, for losing and gaining lists | Do the headline stations stay? |

**September yardstick** *(proposed)*: predicting 0 is easy to beat, so it proves little alone. Split September's counted weekdays into alternating days and run the same measures between the halves. This shows how well the pattern repeats *within* a month. If October scores close to it, little was lost over time. It is a rough guide, since each half has only 10 days.

**Pass marks:**

| Verdict | Rule |
|---|---|
| Held | In both windows: Spearman at least 0.7, **and** at least 6 of 10 stay in each list, **and** MAE at least 30% below the zero baseline |
| Partly held | At least one window passes all three, or both windows pass Spearman |
| Did not hold | Anything else |

These numbers are judgement calls, not standards. What matters is fixing them before seeing October.

**Two side checks** *(proposed)*. Report them, but do not let them change the verdict:
1. **Metro closure.** St-Michel, Fabre and D'Iberville stations closed around October 3-4, 2024. Fabre and D'Iberville reopened October 9. St-Michel stayed closed past the end of October. Rerun without BIXI stations within 500 m of the three.
2. **September 30.** It is not a Quebec statutory holiday, but federally regulated workers, such as bank staff, have it off. It stays in the main result. Rerun without it.

## 8. Milestones

Five stages, split into 11 steps. Hours are caps, not estimates, and total 30. At a cap, simplify and move on.

| Step | Work | Done when | Cap |
|---|---|---|---|
| **1A. Set up** | Public repo, environment, `.gitignore`, this file | A fresh clone installs, the notebook imports every library, and `git status` ignores a test file in `data/` | 1 h |
| **1B. Load September** | Read in chunks, keep needed columns, filter with section 4's boundaries, save Parquet | You can state the row count, date range and missing values per column, and the count is above 2 million | 3 h |
| **2A. Fix times and gaps** | Convert UTC to `America/Toronto`. Drop trips missing a station or time. Drop trips under 1 minute or over 2 hours. | The hourly weekday chart shows believable morning and evening peaks, and the notebook states how many trips were dropped and why | 3 h |
| **2B. Settle station identity** | Look for one name at several places, and several names at one place | Every suspect pair is listed with a decision (merge or keep), and the rule is a function in the code | 3 h |
| **3A. Compute net flow** | One function: trips in, one row per station, date and window out | Tests pass on a tiny made-up table with known answers, and the windows are final | 3 h |
| **3B. Rank stations** | Average, apply eligibility, rank by net flow, show share beside it | You have top 10 losing and gaining lists for both windows, and one station matches a count done by hand | 3 h |
| **4A. Freeze the rules** | Run the September yardstick, check that the windows, eligibility and cleaning rules are written down | Commit tagged `rules-frozen`, with no October net flow computed yet | 3 h |
| **4B. Run October** | Same functions, new month. Match station names on September and October together, so that a station renamed between the months still counts as one. | One table shows all measures, both windows, next to the baseline and yardstick | 3 h |
| **4C. Reach a verdict** | Apply pass marks, run the two side checks | One sentence states held, partly held or did not hold, with its numbers | 2 h |
| **5A. Write the README** | Question, answer, 3 charts, limits, BIXI credit | Someone reading only the first screen learns the question and the answer | 4 h |
| **5B. Prove it repeats** | Restart and run all from a fresh clone | It runs without errors and gives the README's numbers, and a friend can explain the finding after two minutes | 2 h |

**Three charts:** trips by hour, top losing and gaining stations, and September against October net flow with one dot per station.

**Minimum publishable version:** through 3B, plus a short README. If time runs out, publish that as a ranking and say the test is not done.

## 9. Later: demand forecast

Not in scope. Start only after 5B. It would predict trips per station and hour, and it needs:
- many more months, plus weather data
- training on earlier dates and testing on later ones, never a random split
- a baseline of "same station, same hour, last week" that the model must beat
- scikit-learn, starting with a simple linear model

The only preparation now: 3A keeps one row per station, **date** and window instead of just monthly averages.

## 10. Risks

| Risk | What to do |
|---|---|
| The year does not fit in memory | Read in chunks and never load it whole |
| Times are read as UTC, shifting rush hour by 4 hours | Convert in 2A and check the hourly chart |
| One station counted as two, or moved between months | Step 2B, repeated on October with the same rule |
| October is seen before the rules are set | `rules-frozen` tag in 4A |
| October has fewer trips as it gets colder, so gaps shrink | Read MAE together with rank correlation, which ignores overall size |
| Two months in one year | Claim only "September to October 2024", never "every year" |

**Wording rule:** write "loses the most bikes to rider trips", never "runs out of bikes". The data omits truck moves and riders who found no bike.

## 11. Sources

- [BIXI open data](https://bixi.com/en/open-data/): download
- [Données Québec](https://www.donneesquebec.ca/recherche/dataset/vmtl-bixi-historique-des-deplacements): columns, filters, license
- [BIXI 2024 season release](https://www.newswire.ca/news-releases/13-million-trips-for-bixi-montreal-in-2024-879816532.html): trip totals
- [McGill strike study](https://tram.mcgill.ca/Research/Publications/Strike_Bixi_impacts.pdf): why 2025 is a poor test year
- Metro closures: [Oct 9 reopening](https://globalnews.ca/news/10802630/montreal-metro-blue-stations-reopen), [St-Michel reopening](https://globalnews.ca/news/10864289/montreal-metro-blue-line-st-michel-reopens)
- [CNESST statutory holidays](https://cnesst.gouv.qc.ca/en/working-conditions/leave/statutory-holidays/statutory-holidays)
