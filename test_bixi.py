import pandas as pd
import pytest

from bixi.clean import clean, is_counted_weekday
from bixi.load import COLUMNS, load_month, month_bounds

# Copied from SPEC.md, section 4.
SEPTEMBER = 1725163200000
OCTOBER = 1727755200000
NOVEMBER = 1730433600000

SECOND = 1_000
MINUTE = 60 * SECOND
HOUR = 60 * MINUTE
DAY = 24 * HOUR


@pytest.fixture
def trips_zip(tmp_path):
    """A tiny yearly file, out of time order like the real one."""
    trips = [
        # start station, start time, end station, end time
        ("first of October", OCTOBER, "B", OCTOBER + MINUTE),
        ("last of September", OCTOBER - 1, "B", OCTOBER + MINUTE),
        ("last of August", SEPTEMBER - 1, "B", SEPTEMBER + MINUTE),
        ("never returned", SEPTEMBER + MINUTE, None, None),
        ("first of September", SEPTEMBER, "B", SEPTEMBER + MINUTE),
    ]
    table = pd.DataFrame(
        {
            "STARTSTATIONNAME": [trip[0] for trip in trips],
            "STARTSTATIONARRONDISSEMENT": "Ville-Marie",
            "STARTSTATIONLATITUDE": 45.5,
            "STARTSTATIONLONGITUDE": -73.5,
            "ENDSTATIONNAME": [trip[2] for trip in trips],
            "ENDSTATIONARRONDISSEMENT": "Ville-Marie",
            "ENDSTATIONLATITUDE": [45.6 if trip[2] else None for trip in trips],
            "ENDSTATIONLONGITUDE": [-73.6 if trip[2] else None for trip in trips],
            "STARTTIMEMS": [trip[1] for trip in trips],
            "ENDTIMEMS": pd.array([trip[3] for trip in trips], dtype="Int64"),
        }
    )
    path = tmp_path / "trips.zip"
    table.to_csv(path, index=False)
    return path


def test_month_bounds_match_the_spec():
    assert month_bounds("2024-09") == (SEPTEMBER, OCTOBER)
    assert month_bounds("2024-10") == (OCTOBER, NOVEMBER)


@pytest.mark.parametrize("chunksize", [1, 2, 100])
def test_keeps_only_trips_that_started_in_the_month(trips_zip, chunksize):
    trips = load_month(trips_zip, "2024-09", chunksize=chunksize)

    assert trips["STARTSTATIONNAME"].tolist() == [
        "last of September",
        "never returned",
        "first of September",
    ]


def test_same_function_loads_another_month(trips_zip):
    trips = load_month(trips_zip, "2024-10")

    assert trips["STARTSTATIONNAME"].tolist() == ["first of October"]


def test_keeps_needed_columns_and_missing_values(trips_zip):
    trips = load_month(trips_zip, "2024-09")

    assert trips.columns.tolist() == COLUMNS
    assert trips["ENDSTATIONNAME"].isna().sum() == 1
    assert trips["ENDTIMEMS"].isna().sum() == 1
    assert trips["ENDTIMEMS"].dtype == "Int64"


def make_trips(rows):
    """Build a table like load_month returns.

    Each row is (start station, end station, start time, end time).
    """
    return pd.DataFrame(
        {
            "STARTSTATIONNAME": [row[0] for row in rows],
            "ENDSTATIONNAME": [row[1] for row in rows],
            "STARTTIMEMS": [row[2] for row in rows],
            "ENDTIMEMS": pd.array([row[3] for row in rows], dtype="Int64"),
        }
    )


def test_clean_drops_trips_missing_a_station_or_time():
    trips = make_trips(
        [
            ("keep", "B", SEPTEMBER, SEPTEMBER + 10 * MINUTE),
            ("no end at all", None, SEPTEMBER, None),
            ("no end station", None, SEPTEMBER, SEPTEMBER + 10 * MINUTE),
            ("no end time", "B", SEPTEMBER, None),
            (None, "no start station", SEPTEMBER, SEPTEMBER + 10 * MINUTE),
        ]
    )

    cleaned, dropped = clean(trips)

    assert cleaned["STARTSTATIONNAME"].tolist() == ["keep"]
    assert dropped == {"missing": 4, "too_short": 0, "too_long": 0}


def test_clean_drops_short_and_long_trips_but_keeps_the_exact_limits():
    trips = make_trips(
        [
            ("59 seconds", "B", SEPTEMBER, SEPTEMBER + 59 * SECOND),
            ("just under 1 minute", "B", SEPTEMBER, SEPTEMBER + MINUTE - 1),
            ("exactly 1 minute", "B", SEPTEMBER, SEPTEMBER + MINUTE),
            ("exactly 2 hours", "B", SEPTEMBER, SEPTEMBER + 2 * HOUR),
            ("just over 2 hours", "B", SEPTEMBER, SEPTEMBER + 2 * HOUR + 1),
        ]
    )

    cleaned, dropped = clean(trips)

    assert cleaned["STARTSTATIONNAME"].tolist() == ["exactly 1 minute", "exactly 2 hours"]
    assert dropped == {"missing": 0, "too_short": 2, "too_long": 1}


def test_clean_counts_each_dropped_trip_once():
    trips = make_trips(
        [
            ("short and missing", None, SEPTEMBER, SEPTEMBER + SECOND),
            ("long and missing", None, SEPTEMBER, SEPTEMBER + 3 * HOUR),
        ]
    )

    cleaned, dropped = clean(trips)

    assert len(cleaned) == 0
    assert dropped == {"missing": 2, "too_short": 0, "too_long": 0}


def test_clean_adds_montreal_times():
    start = SEPTEMBER + 2 * DAY + 23 * HOUR + 30 * MINUTE  # September 3, 23:30
    trips = make_trips([("A", "B", start, start + HOUR)])

    cleaned, _ = clean(trips)

    assert cleaned["START"].dt.strftime("%Y-%m-%d %H:%M").tolist() == ["2024-09-03 23:30"]
    assert cleaned["END"].dt.strftime("%Y-%m-%d %H:%M").tolist() == ["2024-09-04 00:30"]


def test_clean_leaves_the_original_table_alone():
    trips = make_trips([("A", "B", SEPTEMBER, SEPTEMBER + HOUR), ("C", None, SEPTEMBER, None)])
    before = trips.copy()

    clean(trips)

    pd.testing.assert_frame_equal(trips, before)


@pytest.mark.parametrize(
    "first, last, holiday, expected",
    [
        ("2024-09-01", "2024-09-30", "2024-09-02", 20),
        ("2024-10-01", "2024-10-31", "2024-10-14", 22),
    ],
)
def test_counted_weekdays_match_the_spec(first, last, holiday, expected):
    # 23:30 in Montreal is already the next day in UTC.
    days = pd.Series(pd.date_range(f"{first} 23:30", f"{last} 23:30", tz="America/Toronto"))

    counted = days[is_counted_weekday(days)]

    assert len(counted) == expected
    assert holiday not in counted.dt.strftime("%Y-%m-%d").tolist()
    assert not counted.dt.day_name().isin(["Saturday", "Sunday"]).any()
