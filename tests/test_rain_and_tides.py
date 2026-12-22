"""Gauges, rain events, high waters, and matching them to floods."""

from datetime import date, datetime, timedelta

import numpy as np
import polars as pl
import pytest

import floodnet


def rain_record(start, values, minutes=60, station="G"):
    """Return a rain record whose first interval ends at `start`."""
    times = [start + timedelta(minutes=minutes * i) for i in range(len(values))]
    return pl.DataFrame(
        {
            "station": station,
            "time_utc": times,
            "precip_in": [None if v is None else float(v) for v in values],
        }
    ).with_columns(pl.col("time_utc").cast(pl.Datetime("us", "UTC")))


def tide_record(start, days, station="T", surge=0.0):
    """Return a 6-minute M2 tide, 3 ft either side of `surge`, high at `start`."""
    hours = np.arange(int(days * 240)) / 10
    return pl.DataFrame(
        {
            "station": station,
            "time_utc": [start + timedelta(hours=float(h)) for h in hours],
            "level_ft": surge + 3 * np.cos(2 * np.pi * hours / 12.42),
        }
    )


# --- distance_km and nearest_gauge


def test_distance_of_one_degree_of_latitude():
    # 6371 km x pi / 180.
    assert floodnet.distance_km(40, -74, 41, -74) == pytest.approx(111.19, abs=0.01)
    assert floodnet.distance_km(40, -74, 40, -74) == 0


def test_nearest_gauge_picks_the_closest():
    sensors = pl.DataFrame(
        {
            "sensor_id": ["near b", "at a"],
            "latitude": [40.9, 40.0],
            "longitude": [-74.0, -74.0],
        }
    )
    gauges = [("a", "Gauge A", "X", 40.0, -74.0), ("b", "Gauge B", "X", 41.0, -74.0)]

    out = floodnet.nearest_gauge(sensors, gauges)

    assert out["gauge"].to_list() == ["b", "a"]
    assert out["gauge_name"].to_list() == ["Gauge B", "Gauge A"]
    assert out["gauge_km"].to_list() == [11.12, 0]


# --- rain_events


def test_rain_event_totals_and_times(utc):
    record = rain_record(utc(2024, 7, 1, 1), [0, 0.25, 0.5, 0.25, 0])

    event = floodnet.rain_events(record).row(0, named=True)

    # Times label the end of each hour, so rain begins an hour before the first.
    assert event["start_utc"] == utc(2024, 7, 1, 1)
    assert event["end_utc"] == utc(2024, 7, 1, 4)
    assert event["centroid_utc"] == utc(2024, 7, 1, 2, 30)
    assert event["duration_h"] == 3
    assert event["depth_in"] == 1
    assert event["peak_60min_in_per_hr"] == 0.5


@pytest.mark.parametrize(("dry_hours", "events"), [(5, 1), (6, 2)])
def test_six_dry_hours_split_a_storm(utc, dry_hours, events):
    record = rain_record(utc(2024, 7, 1), [0.5] + [0] * dry_hours + [0.5])

    assert floodnet.rain_events(record).height == events


def test_rain_event_below_the_minimum_depth_is_dropped(utc):
    record = rain_record(utc(2024, 7, 1), [0.09] + [0] * 6 + [0.1])

    out = floodnet.rain_events(record)

    assert out["depth_in"].to_list() == [0.1]
    assert out["event_id"].to_list() == [0]


def test_missing_hours_count_as_dry_and_are_reported(utc):
    record = rain_record(utc(2024, 7, 1), [0.5, 0, 0, 0.5])
    # One hour is null and one is absent altogether.
    record = record.with_columns(
        pl.when(pl.int_range(pl.len()) == 1)
        .then(None)
        .otherwise(pl.col("precip_in"))
        .alias("precip_in")
    ).filter(pl.int_range(pl.len()) != 2)

    out = floodnet.rain_events(record)

    assert out["intervals_missing"].to_list() == [2]
    assert out["depth_in"].to_list() == [1]


def test_peak_intensity_uses_each_window_length(utc):
    record = rain_record(utc(2024, 7, 1), [0.1, 0.3, 0.1] + [0] * 12, minutes=5)

    out = floodnet.rain_events(record, step_minutes=5, durations_minutes=(5, 15))

    # 0.3 in in 5 min, and 0.5 in in 15 min.
    assert out["peak_5min_in_per_hr"].item() == pytest.approx(3.6)
    assert out["peak_15min_in_per_hr"].item() == pytest.approx(2.0)


def test_rain_gauges_are_kept_apart(utc):
    record = pl.concat(
        [
            rain_record(utc(2024, 7, 1), [0.5, 0], station="A"),
            rain_record(utc(2024, 7, 1), [0, 1.0], station="B"),
        ]
    )

    out = floodnet.rain_events(record)

    assert dict(out.select("station", "depth_in").iter_rows()) == {"A": 0.5, "B": 1}


# --- window_totals


def test_window_totals_count_hours_by_their_end(utc):
    record = rain_record(utc(2024, 7, 1, 1), [1, 2, 4, None]).rename(
        {"station": "gauge"}
    )
    windows = pl.DataFrame(
        {
            "gauge": ["G", "G"],
            "t0": [utc(2024, 7, 1, 1), utc(2024, 7, 1, 2)],
            "t1": [utc(2024, 7, 1, 3), utc(2024, 7, 1, 4)],
        }
    )

    out = floodnet.window_totals(windows, record, "gauge", "t0", "t1")

    # The hour ending at the window's start is outside it; the one ending at its
    # end is inside.
    assert out["total"].to_list() == [6, 4]
    assert out["expected"].to_list() == [2, 2]
    assert out["reported"].to_list() == [2, 1]


# --- match_rain_events and sensor_storm_pairs


@pytest.fixture
def storm(utc):
    """Return one rain event at gauge G, 12:00 to 15:00 UTC."""
    return pl.DataFrame(
        {
            "gauge": ["G"],
            "event_id": [7],
            "start_utc": [utc(2024, 7, 1, 12)],
            "end_utc": [utc(2024, 7, 1, 15)],
        }
    )


@pytest.mark.parametrize(
    ("gauge", "hour", "matched"),
    [("G", 10, None), ("G", 11, 7), ("G", 17, 7), ("G", 18, None), ("H", 13, None)],
)
def test_flood_matches_rain_at_its_gauge_within_the_window(
    make_events, storm, gauge, hour, matched
):
    floods = make_events(("a", datetime(2024, 7, 1, hour), 30, 8)).with_columns(
        pl.lit(gauge).alias("gauge")
    )

    out = floodnet.match_rain_events(floods, storm, lead_hours=1, lag_hours=2)

    assert out["rain_event_id"].to_list() == [matched]


def test_pairs_include_storms_a_sensor_watched_and_recorded_nothing(make_events, storm):
    ids = ["flooded", "shallow", "nothing", "not yet in", "already out"]
    sensors = pl.DataFrame(
        {
            "sensor_id": ids,
            "gauge": "G",
            "gauge_km": 1.0,
            "date_installed": [date(2024, 1, 1)] * 3
            + [date(2024, 7, 2), date(2024, 1, 1)],
            "date_removed": [None, None, date(2024, 7, 1), None, date(2024, 6, 30)],
        }
    )
    start = datetime(2024, 7, 1, 13)
    events = make_events(
        ("flooded", start, 30, 8), ("shallow", start, 30, 1)
    ).with_columns(pl.lit("G").alias("gauge"))
    floods = events.filter(pl.col("max_depth_inches") >= 4)

    out = floodnet.sensor_storm_pairs(sensors, storm, events, floods, 1, 2)

    flags = {row["sensor_id"]: row for row in out.iter_rows(named=True)}
    assert set(flags) == {"flooded", "shallow", "nothing"}
    assert (flags["flooded"]["flood"], flags["flooded"]["any_event"]) == (True, True)
    assert (flags["shallow"]["flood"], flags["shallow"]["any_event"]) == (False, True)
    assert (flags["nothing"]["flood"], flags["nothing"]["any_event"]) == (False, False)


# --- check_one_minute_events


@pytest.mark.parametrize(
    ("metar", "minutes", "usable"),
    [
        (1.0, 5, True),
        # Totals 50% apart.
        (2.0, 5, False),
        # Four minutes in five reported.
        (1.0, 4, False),
        # The hourly report is missing.
        (None, 5, False),
    ],
)
def test_one_minute_event_must_agree_with_the_hourly_report(
    utc, metar, minutes, usable
):
    # Twelve 5-minute intervals ending 12:55 to 13:50: METAR hour "15:00".
    five_min = rain_record(utc(2024, 7, 1, 12, 55), [1 / 12] * 12, minutes=5)
    five_min = five_min.with_columns(pl.lit(minutes).alias("minutes_reported"))
    events = floodnet.rain_events(
        five_min, step_minutes=5, durations_minutes=(5,)
    ).rename({"station": "gauge"})
    hourly = rain_record(utc(2024, 7, 1, 14), [metar])

    out = floodnet.check_one_minute_events(events, five_min, hourly)

    assert out["usable"].to_list() == [usable]
    assert out["minutes"].item() == 12 * minutes


def test_one_minute_event_needs_every_hourly_report(utc):
    # Two METAR hours; the second has little rain, and its report is missing.
    values = [0.9 / 12] * 12 + [0.1 / 12] * 12
    five_min = rain_record(utc(2024, 7, 1, 12, 55), values, minutes=5)
    five_min = five_min.with_columns(pl.lit(5).alias("minutes_reported"))
    events = floodnet.rain_events(
        five_min, step_minutes=5, durations_minutes=(5,)
    ).rename({"station": "gauge"})
    hourly = rain_record(utc(2024, 7, 1, 14), [0.9, None])

    out = floodnet.check_one_minute_events(events, five_min, hourly)

    # The totals agree within 25%, but the comparison isn't complete.
    assert out["metar_missing"].item() == 1
    assert out["usable"].to_list() == [False]


# --- high_waters


def test_high_waters_are_one_tidal_period_apart(utc):
    out = floodnet.high_waters(tide_record(utc(2024, 1, 1), days=4))

    assert out["level_ft"].to_list() == pytest.approx([3] * out.height, abs=0.01)
    gaps = out["time_utc"].diff().drop_nulls().dt.total_minutes() / 60
    assert gaps.to_list() == pytest.approx([12.42] * len(gaps), abs=0.11)
    # Highs fall at 0, 12.42, ... 86.94 h. The first is at the record's edge.
    assert out.height == 7


def test_surge_is_kept_in_the_high_water_level(utc):
    out = floodnet.high_waters(tide_record(utc(2024, 1, 1), days=4, surge=2))

    assert out["level_ft"].to_list() == pytest.approx([5] * out.height, abs=0.01)


def test_gap_does_not_create_a_high_water(utc):
    record = tide_record(utc(2024, 1, 1), days=8)
    # Cut the record as the water nears a high, and resume it near low water. The
    # last reading before the gap is the highest of its tide, but not a high water.
    gap = pl.col("time_utc").is_between(utc(2024, 1, 4, 13), utc(2024, 1, 4, 22))

    whole = floodnet.high_waters(record)
    cut = floodnet.high_waters(record.filter(~gap))

    assert 0 < cut.height < whole.height
    assert cut.join(whole, on="time_utc", how="anti").is_empty()


# --- flag_high_waters


def test_high_water_is_flagged_if_an_event_overlaps_its_window(make_events, utc):
    high = pl.DataFrame(
        {
            "sensor_id": ["a", "a", "b"],
            "hw_time": [utc(2024, 7, 1, 12), utc(2024, 7, 2, 0), utc(2024, 7, 1, 12)],
        }
    )
    # Ends exactly 2 h before the first high water.
    events = make_events(("a", datetime(2024, 7, 1, 9), 60, 8))

    out = floodnet.flag_high_waters(high, events, "flood", 2)
    again = floodnet.flag_high_waters(out, events, "flood", 1.9)

    assert out["flood"].to_list() == [True, False, False]
    assert again["flood"].to_list() == [False, False, False]


# --- tide_peak_offsets


def test_peak_offsets_use_the_nearest_high_water(utc):
    high = pl.DataFrame(
        {
            "station": ["T", "T"],
            "time_utc": [utc(2024, 7, 1, 0), utc(2024, 7, 1, 12)],
            "level_ft": [3.0, 3.0],
        }
    )
    sensors = pl.DataFrame(
        {
            "sensor_id": ["a"],
            "sensor_name": ["A"],
            "tide_gauge": ["T"],
            "tide_gauge_km": [1.0],
        }
    )
    floods = pl.DataFrame(
        {
            "sensor_id": ["a"] * 4,
            "peak_time": [
                utc(2024, 7, 1, 1),
                utc(2024, 7, 1, 11),
                utc(2024, 7, 1, 13),
                # 6 h from both: too far to pair.
                utc(2024, 7, 1, 6),
            ],
        }
    )

    out = floodnet.tide_peak_offsets(floods, sensors, high, max_hours=3)

    # Offsets of +1, -1 and +1 h: the median is 1, and the quartiles 0 or 1 apart.
    assert out["floods"].item() == 3
    assert out["median_offset_h"].item() == 1


# --- site_high_waters


def test_high_water_is_dry_only_with_a_full_rainless_record(make_events, utc):
    noon = [utc(2024, 7, day, 12) for day in (1, 2, 3, 4)]
    high = pl.DataFrame(
        {"station": "T", "time_utc": noon, "level_ft": 3.0, "quality": "v"}
    )
    sensors = pl.DataFrame(
        {
            "sensor_id": ["a"],
            "sensor_name": ["A"],
            "tide_gauge": ["T"],
            "rain_gauge": ["G"],
            "date_installed": [date(2024, 7, 1)],
            "date_removed": [date(2024, 7, 3)],
        }
    )
    hours = 4 * 24
    rain = rain_record(utc(2024, 6, 30, 1), [0] * (hours + 24)).with_columns(
        # Rain before the second high water, and an hour missing before the third.
        pl.when(pl.col("time_utc") == utc(2024, 7, 2, 11))
        .then(1.0)
        .when(pl.col("time_utc") == utc(2024, 7, 3, 11))
        .then(None)
        .otherwise(pl.col("precip_in"))
        .alias("precip_in")
    )
    events = make_events(("a", datetime(2024, 7, 1, 12), 30, 8))

    out = floodnet.site_high_waters(
        sensors,
        high,
        events,
        events,
        rain,
        match_hours=2,
        dry_before_hours=6,
        wet_in=0.1,
    ).sort("hw_time")

    # The fourth high water comes after the sensor was removed.
    assert out["hw_time"].to_list() == noon[:3]
    assert out["dry"].to_list() == [True, False, False]
    assert out["flood"].to_list() == [True, False, False]


# --- minor_flood_thresholds


def test_minor_flood_threshold_formula(utc):
    noon = utc(2024, 7, 1, 12)
    high = pl.DataFrame(
        {
            "station": ["A", "A", "B"],
            # Two highs on one day: only the higher counts.
            "time_utc": [noon, noon + timedelta(hours=6), noon],
            "level_ft": [3.0, 2.0, 3.0],
        }
    )
    low = pl.DataFrame(
        {"station": ["A", "B"], "time_utc": [noon, noon], "level_ft": [-2.0, -2.0]}
    )
    datums = pl.DataFrame({"station": ["A"], "mhhw_noaa": [2.5], "gt_noaa": [5.0]})

    out = floodnet.minor_flood_thresholds(high, low, datums)

    # MHHW + 0.04 x 5 ft + 0.5 m (1.64042 ft).
    assert out["formula_2020_26"].to_list() == pytest.approx([4.84042] * 2)
    # Gauge A has NOAA datums, so it uses them; B falls back to the formula.
    assert out["threshold_ft"].to_list() == pytest.approx([4.34042, 4.84042])
    assert out["threshold_source"][0].startswith("NOAA")


# --- flood_level


def test_flood_level_recovers_a_known_level(utc):
    rng = np.random.default_rng(0)
    levels = rng.uniform(2, 6, 600)
    # The chance of flooding is 50% at 4 ft.
    flooded = rng.random(600) < 1 / (1 + np.exp(-4 * (levels - 4)))
    times = [utc(2022, 1, 1) + timedelta(hours=12.42 * i) for i in range(600)]

    out = floodnet.flood_level(levels, flooded, times, n_boot=50)

    assert out["level"] == pytest.approx(4, abs=0.15)
    assert out["low"] < out["level"] < out["high"]
    assert (out["n"], out["k"]) == (600, flooded.sum())


def test_flood_level_is_nan_if_nothing_flooded(utc):
    times = [utc(2022, 1, 1) + timedelta(days=i) for i in range(5)]

    out = floodnet.flood_level([1, 2, 3, 4, 5], [False] * 5, times, n_boot=5)

    assert np.isnan(out["level"])
    assert out["separated_share"] == 1
