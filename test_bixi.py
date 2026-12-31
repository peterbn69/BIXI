import pandas as pd
import pytest

from bixi.load import COLUMNS, load_month, month_bounds

# Copied from SPEC.md, section 4.
SEPTEMBER = 1725163200000
OCTOBER = 1727755200000
NOVEMBER = 1730433600000

MINUTE = 60_000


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
