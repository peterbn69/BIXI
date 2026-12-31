"""Clean one month of trips."""

import pandas as pd

from bixi.load import TIMEZONE

REQUIRED_COLUMNS = ["STARTSTATIONNAME", "ENDSTATIONNAME", "STARTTIMEMS", "ENDTIMEMS"]
MIN_DURATION_MS = 60_000  # 1 minute
MAX_DURATION_MS = 7_200_000  # 2 hours

# Labour Day and Thanksgiving, the only public holidays in the two months.
HOLIDAYS = ["2024-09-02", "2024-10-14"]


def to_montreal(milliseconds):
    """Convert UTC milliseconds to Montreal time."""
    return pd.to_datetime(milliseconds, unit="ms", utc=True).dt.tz_convert(TIMEZONE)


def clean(trips):
    """Drop unusable trips and add Montreal times.

    Returns two things: the cleaned table, with START and END columns added,
    and a dictionary counting the trips dropped as "missing", "too_short" and "too_long".
    """
    missing = trips[REQUIRED_COLUMNS].isna().any(axis=1)
    complete = trips[~missing]

    duration = complete["ENDTIMEMS"] - complete["STARTTIMEMS"]
    too_short = duration < MIN_DURATION_MS
    too_long = duration > MAX_DURATION_MS

    cleaned = complete[~(too_short | too_long)].assign(
        START=lambda table: to_montreal(table["STARTTIMEMS"]),
        END=lambda table: to_montreal(table["ENDTIMEMS"]),
    )
    dropped = {
        "missing": int(missing.sum()),
        "too_short": int(too_short.sum()),
        "too_long": int(too_long.sum()),
    }
    return cleaned, dropped


def is_counted_weekday(times):
    """Mark the times that fall on a weekday that is not a public holiday."""
    is_holiday = times.dt.strftime("%Y-%m-%d").isin(HOLIDAYS)
    return (times.dt.day_of_week < 5) & ~is_holiday
