"""Count the bikes each station loses or gains at rush hour."""

import pandas as pd

from bixi.clean import is_counted_weekday

# Hours in Montreal time. The start is included, the end is not.
WINDOWS = {"morning": (7, 10), "evening": (16, 19)}


def count_ends(trips, end):
    """Count one end of the trips, "START" or "END", per station, date and window."""
    times = trips[end]
    hour = times.dt.hour

    uses = pd.DataFrame(
        {"station": trips[f"{end}STATION"], "date": times.dt.date, "window": None}
    )
    for window, (first_hour, end_hour) in WINDOWS.items():
        uses.loc[(hour >= first_hour) & (hour < end_hour), "window"] = window

    counted = uses["window"].notna() & is_counted_weekday(times)
    return uses[counted].groupby(["station", "date", "window"]).size()


def net_flow(trips):
    """Count departures and arrivals per station, date and window.

    Takes the trips returned by merge_stations.
    Returns a table with the columns station, date, window, departures, arrivals and net_flow.
    Net flow is departures minus arrivals, so a positive number means the station lost bikes.

    Only weekdays that are not public holidays count.
    A station with no departures or arrivals in a window has no row for it.
    """
    flow = pd.DataFrame(
        {"departures": count_ends(trips, "START"), "arrivals": count_ends(trips, "END")}
    )
    flow = flow.fillna(0).astype(int)  # no departures, or no arrivals, means 0
    flow["net_flow"] = flow["departures"] - flow["arrivals"]
    return flow.reset_index()
