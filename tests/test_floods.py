"""Flood events: local time, thresholds, storms, episodes, deployment and shares."""

from datetime import date, datetime

import numpy as np
import polars as pl
import pytest

import floodnet

# --- to_local_time


def test_local_time_follows_daylight_saving():
    df = pl.DataFrame({"t": [datetime(2024, 1, 15, 12), datetime(2024, 7, 15, 12)]})

    out = floodnet.to_local_time(df, cols=["t"])

    # UTC-5 in winter, UTC-4 in summer.
    assert out["t_et"].dt.hour().to_list() == [7, 8]
    assert out.schema["t"].time_zone == "UTC"
    assert out.schema["t_et"].time_zone == floodnet.NYC_TZ


def test_local_time_can_change_the_calendar_date():
    df = pl.DataFrame({"t": [datetime(2021, 9, 2, 1)]})

    out = floodnet.to_local_time(df, cols=["t"])

    assert out["t_et"].dt.date().item() == date(2021, 9, 1)


def test_local_time_twice_is_the_same_as_once():
    df = pl.DataFrame({"t": [datetime(2024, 7, 15, 12)]})

    once = floodnet.to_local_time(df, cols=["t"])

    assert floodnet.to_local_time(once, cols=["t"]).equals(once)


def test_local_time_accepts_pandas():
    df = pl.DataFrame({"t": [datetime(2024, 7, 15, 12)]})

    out = floodnet.to_local_time(df.to_pandas(), cols=["t"])

    assert out["t_et"].dt.hour().item() == 8


# --- time_to_threshold


def with_profile(events, secs, depths):
    """Return one event with its profile and peak replaced."""
    return events.with_columns(
        pl.Series("flood_profile_time_secs", [secs]),
        pl.Series("flood_profile_depth_inches", [depths]),
        pl.lit(max(depths)).alias("max_depth_inches"),
    )


@pytest.fixture
def one_event(make_events):
    return make_events(("a", datetime(2024, 7, 1, 12), 10, 8))


def test_crossing_is_interpolated_between_readings(one_event):
    event = with_profile(one_event, [0.0, 60.0, 120.0], [0.0, 2.0, 6.0])

    out = floodnet.time_to_threshold(event, 4)

    # 4 in is halfway from 2 in (60 s) to 6 in (120 s).
    assert out["time_to_thresh_sec"].item() == 90
    assert out["time_to_thresh_minutes"].item() == 1.5
    # 4 in climbed in 1.5 minutes.
    assert out["rate_to_thresh_in_per_min"].item() == pytest.approx(2.67)
    assert out["x_values"].item().to_list() == [0, 60, 120]
    assert out["y_values"].item().to_list() == [0, 2, 6]


def test_crossing_is_timed_from_the_first_reading(one_event):
    event = with_profile(one_event, [30.0, 90.0], [0.0, 8.0])

    assert floodnet.time_to_threshold(event, 4)["time_to_thresh_sec"].item() == 30


def test_only_the_first_crossing_counts(one_event):
    event = with_profile(one_event, [0.0, 60.0, 120.0, 180.0], [0.0, 8.0, 0.0, 8.0])

    assert floodnet.time_to_threshold(event, 4)["time_to_thresh_sec"].item() == 30


def test_event_that_starts_above_the_threshold_is_skipped(one_event):
    event = with_profile(one_event, [0.0, 60.0, 120.0], [5.0, 1.0, 8.0])

    assert floodnet.time_to_threshold(event, 4).is_empty()


def test_event_that_never_reaches_the_threshold_is_skipped(one_event):
    assert floodnet.time_to_threshold(one_event, 12).is_empty()


def test_fastest_events_come_first(make_events):
    start = datetime(2024, 7, 1, 12)
    events = make_events(("slow", start, 60, 8), ("fast", start, 10, 8))

    out = floodnet.time_to_threshold(events, 4)

    assert out["name"].to_list() == ["Name fast", "Name slow"]
    assert floodnet.time_to_threshold(events, 4, top_n=1).height == 1


def test_profiles_stored_as_text_are_decoded(one_event):
    text = one_event.with_columns(
        pl.lit("[0.0, 60.0]").alias("flood_profile_time_secs"),
        pl.lit("[0.0, 8.0]").alias("flood_profile_depth_inches"),
    )

    assert floodnet.time_to_threshold(text, 4)["time_to_thresh_sec"].item() == 30


# --- storm_events


def test_storm_keeps_events_that_overlap_the_local_day(make_events):
    # The storm day, 2021-09-01 ET, runs from 04:00 UTC to 04:00 UTC the next day.
    events = make_events(
        ("before", datetime(2021, 9, 1, 2), 60, 8),
        ("into", datetime(2021, 9, 1, 3), 120, 8),
        ("out of", datetime(2021, 9, 2, 3), 120, 8),
        ("after", datetime(2021, 9, 2, 5), 60, 8),
    )

    out = floodnet.storm_events(events, "2021-09-01", 0, "Ida")

    assert out["sensor_id"].to_list() == ["into", "out of"]
    assert out["storm_name"].unique().to_list() == ["Ida"]


def test_storm_buffer_widens_both_sides(make_events):
    events = make_events(
        ("before", datetime(2021, 9, 1, 2), 60, 8),
        ("after", datetime(2021, 9, 2, 5), 60, 8),
    )

    out = floodnet.storm_events(events, "2021-09-01", 1, "Ida")

    assert out["sensor_id"].to_list() == ["before", "after"]
    hours = (out["window_end"] - out["window_start"]).dt.total_hours()
    assert hours.to_list() == [26, 26]


def test_storm_depth_floor_is_inclusive(make_events):
    start = datetime(2021, 9, 1, 12)
    events = make_events(("a", start, 60, 3.9), ("b", start, 60, 4))

    out = floodnet.storm_events(events, "2021-09-01", 0, "Ida", min_depth_inches=4)

    assert out["sensor_id"].to_list() == ["b"]


def test_storm_with_no_events_keeps_its_columns(make_events):
    events = make_events(("a", datetime(2021, 9, 1, 12), 60, 8))

    out = floodnet.storm_events(events, "2022-01-01", 0, "Dry day")

    assert out.is_empty()
    assert {"storm_name", "window_start", "sensor_id"} <= set(out.columns)


def test_storm_rejects_an_empty_frame(make_events):
    events = make_events(("a", datetime(2021, 9, 1, 12), 60, 8))

    with pytest.raises(ValueError, match="empty"):
        floodnet.storm_events(events.clear(), "2021-09-01", 0, "Ida")


# --- build_rain_episodes


def test_episode_gap_must_be_longer_than_six_hours(make_events):
    events = make_events(
        ("a", datetime(2024, 7, 1, 0), 60, 8),
        # Starts exactly 6 h after the first ends: the same episode.
        ("b", datetime(2024, 7, 1, 7), 60, 8),
        # Starts 6 h and 1 min after the second ends: a new one.
        ("c", datetime(2024, 7, 1, 14, 1), 60, 8),
    )

    grouped, _, episodes = floodnet.build_rain_episodes(events)

    assert grouped["episode_id"].to_list() == [1, 1, 2]
    assert episodes["duration_hours"].to_list() == [8, 1]


def test_long_flood_is_not_split_by_a_short_one_inside_it(make_events):
    events = make_events(
        ("long", datetime(2024, 7, 1, 0), 20 * 60, 8),
        ("short", datetime(2024, 7, 1, 1), 10, 8),
        # 18 h after the short flood, but the long one is still going.
        ("late", datetime(2024, 7, 1, 19), 10, 8),
    )

    grouped, _, _ = floodnet.build_rain_episodes(events)

    assert grouped["episode_id"].n_unique() == 1


def test_episode_counts_sensors_not_events(make_events):
    events = make_events(
        ("a", datetime(2024, 7, 1, 0), 30, 3),
        ("a", datetime(2024, 7, 1, 1), 30, 12),
        ("b", datetime(2024, 7, 1, 1), 30, 4),
        ("c", datetime(2024, 7, 1, 1), 30, 3.9),
    )

    _, sensor_episodes, episodes = floodnet.build_rain_episodes(events)

    assert sensor_episodes.height == 3
    # Both depth thresholds are inclusive.
    assert episodes["sensors_4in"].item() == 2
    assert episodes["sensors_12in"].item() == 1


# --- days_deployed


def test_deployment_ends_at_removal_or_the_cutoff():
    sensors = pl.DataFrame(
        {
            "sensor_id": ["still up", "removed", "removed later", "too new"],
            "date_installed": [date(2024, 1, 1)] * 3 + [date(2024, 2, 10)],
            "date_removed": [None, date(2024, 1, 11), date(2024, 3, 1), None],
        }
    )

    out = floodnet.days_deployed(sensors, date(2024, 1, 31))

    assert out["days_deployed"].to_list() == [30, 10, 30, -10]


# --- wilson_interval


def test_wilson_interval_matches_a_published_example():
    # Newcombe (1998), Statistics in Medicine 17, 857-872, Table I: 81 of 263.
    low, high = floodnet.wilson_interval(81, 263)

    assert low == pytest.approx(0.2553, abs=1e-4)
    assert high == pytest.approx(0.3662, abs=1e-4)


def test_wilson_interval_stays_inside_zero_to_one():
    low, high = floodnet.wilson_interval([0, 10], [10, 10])

    assert low[0] == pytest.approx(0)
    assert high[1] == pytest.approx(1)


def test_wilson_interval_of_no_trials_is_nan():
    assert np.isnan(floodnet.wilson_interval(0, 0)).all()
