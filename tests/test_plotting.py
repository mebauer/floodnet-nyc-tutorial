"""Figures: what they draw and how they label it, not how they look."""

from datetime import datetime

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import polars as pl
import pytest

import floodnet


@pytest.fixture
def events(make_events):
    """Return a tidal and a non-tidal event on the evening of 2021-09-01 ET."""
    return make_events(
        ("a", datetime(2021, 9, 2, 1), 60, 8), ("b", datetime(2021, 9, 2, 2), 60, 3)
    ).with_columns(pl.Series("tidally_influenced", ["Yes", "No"]))


def test_flood_event_is_drawn_on_the_new_york_clock(events):
    fig, ax = floodnet.plot_flood_event(events)

    (line,) = ax.lines
    assert line.get_ydata().tolist() == [0, 8, 0]
    # The event starts at 01:00 UTC, which is 21:00 the evening before in New York.
    assert "09/01/21 21:00" in ax.get_title()
    assert ax.get_xlabel() == "Date/Time (ET)"
    assert ax.figure is fig


def test_flood_event_starts_at_its_first_reading(events):
    late = events.head(1).with_columns(
        pl.Series("flood_profile_time_secs", [[60.0, 120.0, 180.0]])
    )

    _, ax = floodnet.plot_flood_event(late)

    first = mdates.num2date(mdates.date2num(ax.lines[0].get_xdata()[0]))
    assert first == events["flood_start_time"][0]


def test_flood_event_draws_on_the_axes_given(events):
    fig, ax = plt.subplots()

    assert floodnet.plot_flood_event(events, ax=ax) == (fig, ax)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda df: df.clear(), "empty"),
        (lambda df: df.drop("flood_profile_time_secs"), "missing columns"),
        (
            lambda df: df.with_columns(pl.col("flood_profile_time_secs").list.head(2)),
            "different lengths",
        ),
    ],
)
def test_flood_event_rejects_unusable_input(events, change, message):
    with pytest.raises(ValueError, match=message):
        floodnet.plot_flood_event(change(events))


def test_sensor_profiles_draw_one_line_per_event(events):
    _, every = floodnet.plot_sensor_profiles(events)
    _, one = floodnet.plot_sensor_profiles(events, sensor_id="a")

    assert (len(every.lines), len(one.lines)) == (2, 1)
    with pytest.raises(ValueError, match="typo"):
        floodnet.plot_sensor_profiles(events, sensor_id="typo")


def test_threshold_crossing_is_marked_where_it_was_timed(events):
    crossings = floodnet.time_to_threshold(events, 4)

    ((_, ax),) = floodnet.plot_threshold_crossings(crossings)

    # Halfway up a 30-minute rise to 8 in.
    _, vertical, horizontal = ax.lines
    assert set(vertical.get_xdata()) == {900}
    assert set(horizontal.get_ydata()) == {4}
    assert floodnet.plot_threshold_crossings(None) == []
    assert floodnet.plot_threshold_crossings(crossings.clear()) == []


def test_ranked_profiles_are_in_rank_order_and_name_the_regime(events):
    ranked = events.select("sensor_id", "flood_start_time_et").with_columns(
        pl.Series("rank", [2, 1])
    )

    fig, axes = floodnet.plot_ranked_profiles(ranked, events, threshold_inches=4)

    titles = [ax.get_title() for ax in axes.flat]
    assert titles[0].startswith("#1 · non-tidal · Sensor: Name b")
    assert titles[1].startswith("#2 · tidal · Sensor: Name a")
    assert len(fig.axes) == 2


def test_ranked_profiles_must_match_one_event_each(events):
    ranked = events.select("sensor_id", "flood_start_time_et").with_columns(
        pl.Series("rank", [1, 2])
    )

    with pytest.raises(ValueError, match="one to one"):
        floodnet.plot_ranked_profiles(ranked, events.head(1))
    with pytest.raises(ValueError, match="one to one"):
        floodnet.plot_ranked_profiles(ranked, pl.concat([events, events]))


def test_storm_figure_shows_the_events_in_the_storm_table(events):
    storm = ("2021-09-01", 0, "Ida")

    _, ax = floodnet.plot_storm_events(events, *storm, min_depth_inches=4)

    table = floodnet.storm_events(events, *storm, min_depth_inches=4)
    labels = [line.get_label() for line in ax.lines]
    assert labels == table["sensor_name"].to_list() == ["Name a"]
    assert ax.get_title() == "Ida: Sep 01, 2021"
    assert "(ET)" in ax.get_xlabel()
    first = mdates.num2date(mdates.date2num(ax.lines[0].get_xdata()[0]))
    assert (first.day, first.hour) == (1, 21)


def test_storm_figure_needs_an_event(events):
    with pytest.raises(ValueError, match="No matching events"):
        floodnet.plot_storm_events(events, "2020-01-01", 0, "Dry day")


def test_hydrograph_anatomy_labels_the_published_numbers(events):
    row = events.row(0, named=True) | {
        "onset_time_mins": 30.0,
        "drain_time_mins": 30.0,
        "duration_mins": 60.0,
        "duration_above_4_inches_mins": 25.0,
        "duration_above_12_inches_mins": 0.0,
    }

    _, ax = floodnet.plot_hydrograph_anatomy(row)

    text = "\n".join(t.get_text() for t in ax.texts)
    assert "Peak: 8.0 in at 21:30" in text
    assert "Time to peak: 30 min" in text
    assert "Duration: 60 min" in text
    assert "4 in: 25 min" in text


def test_ranked_sensors_are_colored_and_the_rest_stay_gray():
    gpd = pytest.importorskip("geopandas")
    from shapely.geometry import Point, box

    sensors = gpd.GeoDataFrame(
        {"sensor_id": ["a", "b", "c"]}, geometry=[Point(i, i) for i in range(3)]
    )
    ranked = pl.DataFrame({"sensor_id": ["c", "a"], "floods": [5, 9]})

    fig, ax = floodnet.plot_ranked_sensors(
        ranked,
        sensors,
        gpd.GeoDataFrame(geometry=[box(0, 0, 2, 2)]),
        "floods",
        "Floods per sensor",
        label="Floods",
    )

    colored = [c for c in ax.collections if c.get_array() is not None]
    assert sorted(colored[0].get_array().tolist()) == [5, 9]
    assert ax.get_title() == "Floods per sensor"
    assert fig.axes[1].get_ylabel() == "Floods"


def test_lesson_text_and_scale_bar():
    floodnet.use_lesson_style()
    fig, ax = plt.subplots()
    ax.set(xlim=(0, 1000), ylim=(0, 1000))

    floodnet.headline(ax, "Title", "Detail")
    floodnet.scale_bar(ax, 200)

    assert {a.get_text() for a in fig.artists} == {"Title", "Detail"}
    assert np.ptp(ax.lines[0].get_xdata()) == 200
    assert ax.texts[0].get_text() == "200 ft, north up"


def test_draw_person_stands_on_the_ground_at_the_given_height():
    """The figure's feet are at 0 and the top of its head at `height`."""
    fig, ax = plt.subplots()
    floodnet.draw_person(ax, x=100, height=66)

    boxes = [patch.get_extents().transformed(ax.transData.inverted())
             for patch in ax.patches]
    assert min(box.y0 for box in boxes) == pytest.approx(0)
    assert max(box.y1 for box in boxes) == pytest.approx(66)
    # Centred on x.
    left, right = min(box.x0 for box in boxes), max(box.x1 for box in boxes)
    assert (left + right) / 2 == pytest.approx(100)
    plt.close(fig)
