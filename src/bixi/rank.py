"""Rank stations by the bikes they lose or gain on an average weekday."""

# Quieter stations are left out of rankings: a few trips could swing them.
MIN_DAILY_USES = 10  # departures + arrivals, in one window


def average_flow(flow, weekdays):
    """Average net_flow's table over all counted weekdays, per window and station.

    Divides by the number of weekdays given, not by the days a station has rows, so a day without trips counts as 0.
    Also adds:
    - share: net flow divided by departures + arrivals, from -1 to 1
    - eligible: whether the station is busy enough to be ranked
    """
    columns = ["departures", "arrivals", "net_flow"]
    totals = flow.groupby(["window", "station"])[columns].sum()
    uses = totals["departures"] + totals["arrivals"]

    averages = totals / weekdays
    averages["share"] = totals["net_flow"] / uses
    averages["eligible"] = uses >= MIN_DAILY_USES * weekdays
    return averages.reset_index()


def top_stations(averages, window, count=10):
    """Return two tables for a window: the stations losing and gaining the most bikes."""
    ranked = averages[(averages["window"] == window) & averages["eligible"]]
    losing = ranked.nlargest(count, "net_flow")
    gaining = ranked.nsmallest(count, "net_flow")
    return losing, gaining
