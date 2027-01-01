"""Decide which station names mean the same station."""

import numpy as np
import pandas as pd
from scipy.sparse.csgraph import connected_components

MAX_MOVE_METRES = 150
MAX_OVERLAP = pd.Timedelta(hours=2)  # the longest a trip can last

METRES_PER_DEGREE = 111_195
MONTREAL_LATITUDE = 45.5


def distances(places):
    """Return the distance in metres between every pair of places, as a grid."""
    latitude = places["latitude"].to_numpy()
    longitude = places["longitude"].to_numpy()

    north = (latitude[:, None] - latitude) * METRES_PER_DEGREE
    east = (longitude[:, None] - longitude) * METRES_PER_DEGREE
    east = east * np.cos(np.radians(MONTREAL_LATITUDE))  # shorter than going north
    return np.hypot(north, east)


def find_stations(trips):
    """Match every station name to one station.

    Returns a dictionary from each name in the trips to its station's name, which is the most used name in its group.
    Names belong to one station when:
    - they were used at exactly the same place, or
    - they are at most 150 m apart, and one started when the other stopped. 
      An overlap of up to 2 hours is allowed, the longest a trip can last.

    A name used at several places is one station.
    """
    # One row per use of a station, whether a trip started or ended there.
    columns = ["name", "latitude", "longitude", "time"]
    ends = [
        trips[[f"{end}STATIONNAME", f"{end}STATIONLATITUDE", f"{end}STATIONLONGITUDE", end]]
        .set_axis(columns, axis=1)
        for end in ["START", "END"]
    ]
    uses = pd.concat(ends)

    # One row per place, with how much and when its name was used anywhere.
    summary = uses.groupby("name")["time"].agg(count="size", first="min", last="max")
    places = uses[["name", "latitude", "longitude"]].drop_duplicates()
    places = places.merge(summary, on="name")

    # Compare every place (rows) with every other place (columns).
    name = places["name"].to_numpy()
    first = places["first"].to_numpy()
    last = places["last"].to_numpy()
    metres = distances(places)

    same_name = name[:, None] == name
    same_place = metres < 1
    starts_after = first[:, None] >= last - MAX_OVERLAP
    handover = starts_after | starts_after.T
    linked = same_name | same_place | ((metres <= MAX_MOVE_METRES) & handover)

    # Give linked places one group number, even when linked through another place.
    _, places["group"] = connected_components(linked, directed=False)

    # Name each group after its most used name.
    places = places.sort_values("count", ascending=False)
    places["station"] = places.groupby("group")["name"].transform("first")
    return dict(zip(places["name"], places["station"]))


def merge_stations(trips, stations):
    """Add STARTSTATION and ENDSTATION columns, using find_stations' result."""
    return trips.assign(
        STARTSTATION=trips["STARTSTATIONNAME"].map(stations),
        ENDSTATION=trips["ENDSTATIONNAME"].map(stations),
    )
