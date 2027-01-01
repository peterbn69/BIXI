import pandas as pd
import pytest

from bixi.clean import clean, is_counted_weekday
from bixi.flow import net_flow
from bixi.load import COLUMNS, load_month, month_bounds
from bixi.rank import average_flow, top_stations
from bixi.stations import find_stations, merge_stations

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


LATITUDE = 45.5
LONGITUDE = -73.5
DEGREES_PER_METRE = 1 / 111_195  # going north


def make_station_trips(uses):
    """Build cleaned trips that start and end at the same station.

    Each row is (name, metres north of a fixed point, start time in September).
    """
    times = pd.to_datetime([f"2024-09-{use[2]}" for use in uses]).tz_localize("America/Toronto")
    names = [use[0] for use in uses]
    latitudes = [LATITUDE + use[1] * DEGREES_PER_METRE for use in uses]
    return pd.DataFrame(
        {
            "STARTSTATIONNAME": names,
            "STARTSTATIONLATITUDE": latitudes,
            "STARTSTATIONLONGITUDE": LONGITUDE,
            "ENDSTATIONNAME": names,
            "ENDSTATIONLATITUDE": latitudes,
            "ENDSTATIONLONGITUDE": LONGITUDE,
            "START": times,
            "END": times + pd.Timedelta(minutes=5),
        }
    )


def test_stations_merge_names_at_the_same_place():
    # The typo appears for an hour, while the real name is in use.
    trips = make_station_trips(
        [("Rachel", 0, "01 08:00"), ("s Rachel", 0, "05 12:00"), ("Rachel", 0, "30 08:00")]
    )

    assert find_stations(trips) == {"Rachel": "Rachel", "s Rachel": "Rachel"}


def test_stations_keep_one_name_at_two_places_together():
    trips = make_station_trips([("Atwater", 0, "01 08:00"), ("Atwater", 90, "10 08:00")])

    assert find_stations(trips) == {"Atwater": "Atwater"}


@pytest.mark.parametrize("metres, merged", [(140, True), (160, False)])
def test_stations_merge_a_handover_only_within_150_metres(metres, merged):
    trips = make_station_trips(
        [
            ("old", 0, "01 08:00"),
            ("old", 0, "20 14:00"),
            ("new", metres, "20 14:30"),
            ("new", metres, "25 08:00"),
            ("new", metres, "30 08:00"),
        ]
    )

    assert find_stations(trips) == {"old": "new" if merged else "old", "new": "new"}


def test_stations_measure_east_west_distance_correctly():
    # A degree going east is shorter than one going north: this is 140 m, not 200 m.
    trips = make_station_trips([("old", 0, "01 08:00"), ("old", 0, "09 08:00"), ("new", 0, "20 08:00")])
    is_new = trips["STARTSTATIONNAME"] == "new"
    for column in ["STARTSTATIONLONGITUDE", "ENDSTATIONLONGITUDE"]:
        trips.loc[is_new, column] = LONGITUDE + 0.0018

    assert find_stations(trips) == {"old": "old", "new": "old"}


@pytest.mark.parametrize("new_starts, merged", [("20 13:00", True), ("20 11:00", False)])
def test_stations_allow_a_two_hour_overlap(new_starts, merged):
    # The last trip at the old station ends at 14:05.
    trips = make_station_trips(
        [
            ("old", 0, "01 08:00"),
            ("old", 0, "10 08:00"),
            ("old", 0, "20 14:00"),
            ("new", 50, new_starts),
            ("new", 50, "30 08:00"),
        ]
    )

    assert find_stations(trips) == {"old": "old", "new": "old" if merged else "new"}


def test_stations_keep_close_stations_apart_when_both_are_in_use():
    trips = make_station_trips(
        [
            ("north side", 0, "01 08:00"),
            ("south side", 20, "01 09:00"),
            ("north side", 0, "30 08:00"),
            ("south side", 20, "30 09:00"),
        ]
    )

    assert find_stations(trips) == {"north side": "north side", "south side": "south side"}


def test_stations_follow_a_station_that_moves_twice():
    # The first and last places are 200 m apart, but linked by the middle one.
    trips = make_station_trips(
        [
            ("first", 0, "01 08:00"),
            ("second", 100, "10 08:00"),
            ("third", 200, "20 08:00"),
            ("third", 200, "30 08:00"),
        ]
    )

    assert find_stations(trips) == {"first": "third", "second": "third", "third": "third"}


def test_stations_do_not_merge_a_new_neighbour_of_a_moved_station():
    # "moved" leaves its first place on day 10 but is still in use elsewhere.
    trips = make_station_trips(
        [
            ("moved", 0, "01 08:00"),
            ("moved", 90, "10 08:00"),
            ("neighbour", -90, "15 08:00"),
            ("moved", 90, "30 08:00"),
            ("neighbour", -90, "30 09:00"),
        ]
    )

    assert find_stations(trips) == {"moved": "moved", "neighbour": "neighbour"}


def test_merge_stations_adds_columns_and_keeps_every_trip():
    trips = make_station_trips([("s Rachel", 0, "01 08:00"), ("Berri", 500, "02 08:00")])
    trips["ENDSTATIONNAME"] = ["Berri", "s Rachel"]
    before = trips.copy()

    merged = merge_stations(trips, {"s Rachel": "Rachel", "Berri": "Berri"})

    assert merged["STARTSTATION"].tolist() == ["Rachel", "Berri"]
    assert merged["ENDSTATION"].tolist() == ["Berri", "Rachel"]
    pd.testing.assert_frame_equal(merged[before.columns], before)
    pd.testing.assert_frame_equal(trips, before)


def make_flow_trips(rows):
    """Build trips like merge_stations returns.

    Each row is (start station, end station, start time, end time), with times
    in September written as "day hour:minute".
    """

    def times(column):
        texts = [f"2024-09-{row[column]}" for row in rows]
        return pd.to_datetime(texts, format="ISO8601").tz_localize("America/Toronto")

    return pd.DataFrame(
        {
            "STARTSTATION": [row[0] for row in rows],
            "ENDSTATION": [row[1] for row in rows],
            "START": times(2),
            "END": times(3),
        }
    )


def flow_by_key(trips):
    """Run net_flow and return {(station, day, window): (departures, arrivals, net flow)}."""
    flow = net_flow(trips)
    days = pd.to_datetime(flow["date"]).dt.day
    keys = list(zip(flow["station"], days, flow["window"]))
    assert len(keys) == len(set(keys)), "a station, date and window appears twice"
    return dict(zip(keys, zip(flow["departures"], flow["arrivals"], flow["net_flow"])))


def test_net_flow_matches_a_count_done_by_hand():
    trips = make_flow_trips(
        [
            # Tuesday morning: A loses two bikes and gets one back.
            ("A", "B", "03 08:00", "03 08:10"),
            ("A", "B", "03 08:30", "03 08:40"),
            ("B", "A", "03 09:00", "03 09:10"),
            # Tuesday evening: one bike goes from B to A.
            ("B", "A", "03 17:00", "03 17:10"),
            # Wednesday morning: one bike goes from A to B.
            ("A", "B", "04 08:00", "04 08:10"),
        ]
    )

    assert flow_by_key(trips) == {
        ("A", 3, "morning"): (2, 1, 1),
        ("B", 3, "morning"): (1, 2, -1),
        ("A", 3, "evening"): (0, 1, -1),
        ("B", 3, "evening"): (1, 0, 1),
        ("A", 4, "morning"): (1, 0, 1),
        ("B", 4, "morning"): (0, 1, -1),
    }


def test_net_flow_places_each_end_of_a_trip_by_its_own_time():
    trips = make_flow_trips(
        [
            ("leaves in window", "arrives too late", "03 09:50", "03 10:05"),
            ("leaves too early", "arrives in window", "03 15:50", "03 16:05"),
        ]
    )

    assert flow_by_key(trips) == {
        ("leaves in window", 3, "morning"): (1, 0, 1),
        ("arrives in window", 3, "evening"): (0, 1, -1),
    }


@pytest.mark.parametrize(
    "time, window",
    [
        ("06:59:59.999", None),
        ("07:00:00", "morning"),
        ("09:59:59.999", "morning"),
        ("10:00:00", None),
        ("15:59:59.999", None),
        ("16:00:00", "evening"),
        ("18:59:59.999", "evening"),
        ("19:00:00", None),
    ],
)
def test_net_flow_includes_the_window_start_but_not_its_end(time, window):
    # The second trip only makes sure the table is never empty.
    trips = make_flow_trips(
        [("A", "B", f"03 {time}", "03 23:00"), ("other", "B", "04 08:00", "04 23:00")]
    )

    expected = {("other", 4, "morning"): (1, 0, 1)}
    if window:
        expected[("A", 3, window)] = (1, 0, 1)
    assert flow_by_key(trips) == expected


def test_net_flow_ignores_weekends_and_holidays():
    trips = make_flow_trips(
        [
            ("Sunday", "B", "01 08:00", "01 08:10"),
            ("Labour Day", "B", "02 08:00", "02 08:10"),
            ("Tuesday", "B", "03 08:00", "03 08:10"),
            ("Saturday", "B", "07 17:00", "07 17:10"),
        ]
    )

    assert flow_by_key(trips) == {
        ("Tuesday", 3, "morning"): (1, 0, 1),
        ("B", 3, "morning"): (0, 1, -1),
    }


def test_net_flow_is_zero_for_a_round_trip():
    trips = make_flow_trips([("A", "A", "03 08:00", "03 08:30")])

    assert flow_by_key(trips) == {("A", 3, "morning"): (1, 1, 0)}


def test_net_flow_returns_whole_numbers_and_leaves_the_trips_alone():
    trips = make_flow_trips([("A", "B", "03 08:00", "03 08:10")])
    before = trips.copy()

    flow = net_flow(trips)

    columns = ["station", "date", "window", "departures", "arrivals", "net_flow"]
    assert flow.columns.tolist() == columns
    for column in ["departures", "arrivals", "net_flow"]:
        assert pd.api.types.is_integer_dtype(flow[column])
    pd.testing.assert_frame_equal(trips, before)


def make_flow(rows):
    """Build a table like net_flow returns.

    Each row is (station, day in September, window, departures, arrivals).
    """
    flow = pd.DataFrame(rows, columns=["station", "date", "window", "departures", "arrivals"])
    flow["net_flow"] = flow["departures"] - flow["arrivals"]
    return flow


def test_average_flow_divides_by_all_weekdays():
    # A has trips on 2 of the 4 days. The other 2 days count as 0.
    flow = make_flow(
        [("A", 3, "morning", 50, 10), ("A", 4, "morning", 30, 10), ("A", 3, "evening", 0, 20)]
    )

    averages = average_flow(flow, weekdays=4).set_index(["station", "window"])

    assert averages.loc[("A", "morning"), ["departures", "arrivals", "net_flow"]].tolist() == [20, 5, 15]
    assert averages.loc[("A", "evening"), ["departures", "arrivals", "net_flow"]].tolist() == [0, 5, -5]
    assert averages.loc[("A", "morning"), "share"] == pytest.approx(60 / 100)
    assert averages.loc[("A", "evening"), "share"] == -1


@pytest.mark.parametrize("arrivals, eligible", [(196, False), (197, True), (198, True)])
def test_average_flow_needs_ten_uses_per_weekday(arrivals, eligible):
    # 3 departures + 197 arrivals over 20 weekdays is exactly 10 per day.
    flow = make_flow([("A", 3, "morning", 3, arrivals)])

    assert average_flow(flow, weekdays=20)["eligible"].tolist() == [eligible]


def test_average_flow_decides_eligibility_for_each_window():
    flow = make_flow([("A", 3, "morning", 20, 0), ("A", 3, "evening", 5, 0)])

    averages = average_flow(flow, weekdays=1).set_index("window")

    assert averages["eligible"].to_dict() == {"morning": True, "evening": False}


def test_top_stations_ranks_eligible_stations_in_one_window():
    flow = make_flow(
        [
            ("loses most", 3, "morning", 50, 10),
            ("loses some", 3, "morning", 30, 20),
            ("balanced", 3, "morning", 40, 40),
            ("gains some", 3, "morning", 20, 30),
            ("gains most", 3, "morning", 10, 50),
            ("too quiet", 3, "morning", 9, 0),
            ("other window", 3, "evening", 90, 0),
        ]
    )

    losing, gaining = top_stations(average_flow(flow, weekdays=1), "morning", count=2)

    assert losing["station"].tolist() == ["loses most", "loses some"]
    assert gaining["station"].tolist() == ["gains most", "gains some"]


def test_top_stations_never_lists_a_quiet_station():
    flow = make_flow([("busy", 3, "morning", 6, 5), ("too quiet", 3, "morning", 9, 0)])

    losing, _ = top_stations(average_flow(flow, weekdays=1), "morning")

    assert losing["station"].tolist() == ["busy"]
