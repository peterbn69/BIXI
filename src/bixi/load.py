"""Load one month of trips from the yearly BIXI file."""

import zipfile

import pandas as pd

TIMEZONE = "America/Toronto"

COLUMNS = [
    "STARTSTATIONNAME",
    "STARTSTATIONLATITUDE",
    "STARTSTATIONLONGITUDE",
    "STARTTIMEMS",
    "ENDSTATIONNAME",
    "ENDSTATIONLATITUDE",
    "ENDSTATIONLONGITUDE",
    "ENDTIMEMS",
]


def month_bounds(month):
    """Return the start and end of a month in Montreal, in UTC milliseconds.

    The start belongs to the month. The end is the first moment of the next one.
    """
    start = pd.Timestamp(month, tz=TIMEZONE)
    end = start + pd.DateOffset(months=1)
    return int(start.timestamp() * 1000), int(end.timestamp() * 1000) # ty: ignore


def load_month(path, month, chunksize=1_000_000):
    """Return every trip that started in the month, such as "2024-09".

    The year is too big to load at once, so this reads it in chunks and keeps only the matching rows.
    Nothing is cleaned here: trips with missing values are kept.
    """
    start, end = month_bounds(month)
    kept = []

    # Open the CSV inside the ZIP ourselves.
    # Given only the ZIP's path, pandas unpacks the whole file into memory first, which takes about 5 GB.
    with zipfile.ZipFile(path) as archive:
        [csv_name] = archive.namelist()  # fails if there is more than one file
        with archive.open(csv_name) as csv_file:
            chunks = pd.read_csv(
                csv_file,
                usecols=COLUMNS,
                dtype={"ENDTIMEMS": "Int64"},  # whole numbers that can be missing
                chunksize=chunksize,
            )
            for chunk in chunks:
                start_time = chunk["STARTTIMEMS"]
                kept.append(chunk[(start_time >= start) & (start_time < end)])

    return pd.concat(kept, ignore_index=True)[COLUMNS]
