"""The invented street, and tracing water across terrain."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import polars as pl
import pytest

import floodnet

DATA = Path(__file__).parent.parent / "data"

# --- toy_street and triangle_storm


def test_inlet_that_keeps_up_leaves_the_street_dry():
    # 1 in/hr on 1 acre at 90% runoff is about 0.9 ft³/s, under the inlet's 1.
    q_in, q_out, volume, depth, _ = floodnet.toy_street([1.0] * 10)

    assert q_in[0] == pytest.approx(0.9075)
    assert q_out == pytest.approx(q_in)
    assert volume.max() == depth.max() == 0


def test_street_stores_what_the_inlet_cannot_take():
    # 2 ft³/s arrives, 1 leaves, so 60 ft³ is stored each minute.
    rain = [2 / (0.9 * floodnet.CFS_PER_ACRE_IN_HR)] * 3

    _, _, volume, depth, _ = floodnet.toy_street(rain)

    assert volume == pytest.approx([60, 120, 180])
    # 180 ft³ over 2,000 ft² is 1.08 in.
    assert depth[-1] == pytest.approx(1.08)


@pytest.mark.parametrize(
    "sewer",
    [{}, {"sewer_ft3": 500, "outfall_cfs": 0.5, "sewer_start_share": 0.4}],
)
def test_street_neither_makes_nor_loses_water(sewer):
    rain = floodnet.triangle_storm(3, 60)

    q_in, q_out, volume, _, in_sewer = floodnet.toy_street(rain, **sewer)

    assert q_in.sum() * 60 == pytest.approx(q_out.sum() * 60 + volume[-1])
    assert in_sewer.max() <= sewer.get("sewer_ft3", 0)


def test_full_sewer_with_a_shut_outfall_takes_nothing():
    _, q_out, volume, _, sewer = floodnet.toy_street(
        [1.0] * 5, sewer_ft3=100, outfall_cfs=np.zeros(5), sewer_start_share=1
    )

    assert q_out.max() == 0
    assert volume[-1] == pytest.approx(5 * 60 * 0.9075)
    assert sewer.tolist() == [100] * 5


@pytest.mark.parametrize(
    "bad",
    [
        {"sewer_ft3": 100},
        {"outfall_cfs": 1},
        {"sewer_start_share": 0.5},
        {"sewer_ft3": 100, "outfall_cfs": 1, "sewer_start_share": 1.5},
    ],
)
def test_street_rejects_half_a_sewer(bad):
    with pytest.raises(ValueError, match="sewer"):
        floodnet.toy_street([1.0], **bad)


def test_triangle_storm_holds_the_rain_asked_for():
    rain = floodnet.triangle_storm(2, 60)

    assert len(rain) == 180
    assert rain.sum() / 60 == pytest.approx(2)
    # Twice the average rate, halfway through.
    assert rain.argmax() == 30
    assert rain.max() == 4


def test_triangle_storm_must_fit():
    with pytest.raises(ValueError, match="length_min"):
        floodnet.triangle_storm(1, 200, length_min=180)


# --- fill_depressions


@pytest.fixture
def pit():
    """Return a plain at 5 ft with a dip to 1 ft and a gap in its rim at 3 ft."""
    heights = np.full((5, 5), 5.0)
    heights[2, 2] = 1
    heights[2, 3] = heights[2, 4] = 3
    return heights


def everywhere(heights):
    return np.ones(heights.shape, bool)


def test_dip_fills_to_its_spill_level(pit):
    filled = floodnet.fill_depressions(pit, everywhere(pit))

    assert filled[2, 2] == 3
    # Nothing else changes, and the input is left alone.
    assert (filled != pit).sum() == 1
    assert pit[2, 2] == 1


def test_outlet_is_never_filled(pit):
    filled = floodnet.fill_depressions(pit, everywhere(pit), outlets=pit == 1)

    assert filled[2, 2] == 1


def test_wall_raises_the_spill_level(pit):
    passable = everywhere(pit)
    passable[2, 3] = False

    assert floodnet.fill_depressions(pit, passable)[2, 2] == 5


def test_water_cannot_slip_between_walls_that_touch_at_a_corner():
    heights = np.full((3, 3), 5.0)
    heights[1, 1] = 1
    passable = everywhere(heights)
    # Only the top-left corner is open, reached diagonally between two walls.
    passable[:] = False
    passable[0, 0] = passable[1, 1] = True

    through = floodnet.fill_depressions(heights, passable)
    blocked = floodnet.fill_depressions(heights, passable, block_wall_diagonals=True)

    assert through[1, 1] == 5
    # Walled in, so it keeps its own height.
    assert blocked[1, 1] == 1


def test_missing_heights_are_refused(pit):
    pit[0, 0] = np.nan

    with pytest.raises(ValueError, match="NaN"):
        floodnet.fill_depressions(pit, everywhere(pit))


# --- Routing


@pytest.fixture
def ramp():
    """Route a 3 x 4 plane that falls to the left, toward outlets in column 0."""
    heights = np.tile([0.0, 1.0, 2.0, 3.0], (3, 1))
    passable = everywhere(heights)
    outlets = np.zeros(heights.shape, bool)
    outlets[:, 0] = True
    return floodnet.route_water(heights, passable, outlets, heights), passable


def test_water_takes_the_steepest_way_down(ramp):
    routed, _ = ramp

    # Straight left beats either diagonal; outlets point to themselves.
    assert routed["receiver"].reshape(3, 4).tolist() == [
        [0, 0, 1, 2],
        [4, 4, 5, 6],
        [8, 8, 9, 10],
    ]


def test_every_cell_ends_at_the_outlet_of_its_row(ramp):
    routed, passable = ramp
    pour = np.zeros((3, 4), bool)
    pour[1, 0] = True

    area = floodnet.contributing_area(routed, pour, passable)

    assert area.tolist() == [[False] * 4, [True] * 4, [False] * 4]


def test_flow_accumulates_downhill(ramp):
    routed, _ = ramp

    total = floodnet.flow_accumulation(routed, cell_area=9)

    assert total.tolist() == [[36, 27, 18, 9]] * 3


def test_flows_through_marks_everything_uphill(ramp):
    routed, _ = ramp
    cells = np.zeros((3, 4), bool)
    cells[1, 2] = True

    out = floodnet.flows_through(routed, cells)

    assert np.argwhere(out).tolist() == [[1, 2], [1, 3]]


def test_flow_path_and_its_length(ramp):
    routed, _ = ramp

    rows, cols = floodnet.flow_path(routed, (1, 3))
    length = floodnet.flow_path_length(routed, cell_ft=3)

    assert (rows.tolist(), cols.tolist()) == ([1, 1, 1, 1], [3, 2, 1, 0])
    assert length[1].tolist() == [0, 3, 6, 9]


def test_diagonal_steps_are_longer():
    heights = np.array([[0.0, 9.0], [9.0, 1.0]])
    outlets = heights == 0

    routed = floodnet.route_water(heights, everywhere(heights), outlets, heights)

    length = floodnet.flow_path_length(routed, cell_ft=1)
    assert length[1, 1] == pytest.approx(np.sqrt(2))


def test_dips_keep_their_water_unless_filled(pit):
    passable = everywhere(pit)
    outlets = np.zeros(pit.shape, bool)
    outlets[2, 4] = True
    centre = np.ravel_multi_index((2, 2), pit.shape)
    outlet = np.ravel_multi_index((2, 4), pit.shape)

    filled = floodnet.route_water(pit, passable, outlets, pit)
    unfilled = floodnet.route_water(pit, passable, outlets, pit, fill=False)

    assert filled["end"][centre] == outlet
    assert unfilled["end"][centre] == centre


# --- SWMM models


# A bathtub in SWMM: 1 acre of bare pavement drains to a flat 2,000 ft² tub with
# no way out.
TUB = """[OPTIONS]
FLOW_UNITS CFS
FLOW_ROUTING DYNWAVE
START_DATE $start_date
START_TIME $start_time
END_DATE $end_date
END_TIME $end_time
REPORT_STEP 00:01:00
WET_STEP 00:01:00
DRY_STEP 00:01:00
ROUTING_STEP 1
[RAINGAGES]
GAGE INTENSITY 1:00 1.0 TIMESERIES RAIN
[SUBCATCHMENTS]
STREET GAGE TUB $area_acres 100 1000 1 0
[SUBAREAS]
STREET 0.01 0.1 0 0 100 OUTLET
[INFILTRATION]
STREET 3 0.5 4 7 0
[STORAGE]
TUB 0 10 0 TABULAR TUB_SHAPE 0 0
[OUTFALLS]
AWAY 0 FREE NO
[WEIRS]
RIM TUB AWAY TRANSVERSE 9 3.0 NO 0 0 NO
[XSECTIONS]
RIM RECT_OPEN 1 1 0 0
[CURVES]
TUB_SHAPE STORAGE $tub_curve
[TIMESERIES]
$rain
"""


def fill_tub(rain_in_hr=1.0):
    start = datetime(2024, 1, 1, 0, tzinfo=timezone.utc)
    rain = pl.DataFrame({"start_utc": [start], "rain_in_hr": [rain_in_hr]})
    return floodnet.fill_swmm(
        TUB,
        rain,
        start,
        start + timedelta(hours=3),
        area_acres=1,
        tub_curve=[(0, 2000), (10, 2000)],
    )


def test_fill_swmm_writes_times_rain_and_curves():
    text = fill_tub()

    assert "START_DATE 01/01/2024\nSTART_TIME 00:00:00" in text
    assert "END_TIME 03:00:00" in text
    # One pair a line: SWMM ignores whatever follows the 40th word on a line.
    assert "TUB_SHAPE STORAGE 0 2000\nTUB_SHAPE 10 2000\n" in text
    assert "RAIN 01/01/2024 00:00:00 1.0" in text


def test_fill_swmm_rejects_a_missing_setting():
    now = datetime(2024, 1, 1, tzinfo=timezone.utc)
    rain = pl.DataFrame({"start_utc": [now], "rain_in_hr": [1.0]})

    with pytest.raises(KeyError):
        floodnet.fill_swmm("$area_acres", rain, now, now)


def test_run_swmm_stores_the_rain_in_the_tub():
    pytest.importorskip("pyswmm")
    # 1 in on 1 acre is 3,630 ft³; on 2,000 ft² that stands 1.815 ft deep.
    series, errors = floodnet.run_swmm(fill_tub(), nodes=["TUB"], links=["RIM"])

    assert series["TUB_ft"][-1] == pytest.approx(1.815, rel=0.01)
    assert series["RIM_cfs"].max() == 0
    assert series["time_utc"].dtype == pl.Datetime("us", "UTC")
    assert abs(errors["runoff"]) < 1 and abs(errors["routing"]) < 1


def test_run_swmm_without_rain_stays_dry():
    pytest.importorskip("pyswmm")
    series, _ = floodnet.run_swmm(fill_tub(0.0), nodes=["TUB"])

    assert series["TUB_ft"].max() == 0


def test_fill_swmm_writes_the_tide_from_the_hour_before():
    start = datetime(2024, 1, 1, 6, tzinfo=timezone.utc)
    rain = pl.DataFrame({"start_utc": [start], "rain_in_hr": [1.0]})
    hours = [start + timedelta(hours=h) for h in range(-3, 6)]
    tide = pl.DataFrame({"time_utc": hours, "level_ft": [float(h) for h in range(9)]})

    text = floodnet.fill_swmm("$tide", rain, start, start + timedelta(hours=1), tide)

    # From an hour before the run to an hour after, so SWMM never runs out.
    assert text.splitlines() == [
        "TIDE 01/01/2024 05:00:00 2.0",
        "TIDE 01/01/2024 06:00:00 3.0",
        "TIDE 01/01/2024 07:00:00 4.0",
        "TIDE 01/01/2024 08:00:00 5.0",
    ]


# --- the corner's grates and rain


def test_grate_is_a_weir_when_shallow_and_an_orifice_when_deep():
    # Edges 8.271 ft and slots 2.893 ft². At 6 in the weir limits:
    # 0.37 x 8.025 x 8.271 x 0.5^1.5 = 8.68. At 24 in the slots do:
    # 0.67 x 2.893 x sqrt(64.4 x 2) = 22.0.
    assert floodnet.grate_inflow([-3, 0, 6, 24]) == pytest.approx(
        [0, 0, 8.68, 22.0], rel=0.002
    )


def radar_hour(radar_in, hourly_in):
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    return pl.DataFrame(
        {
            "start_utc": [start + timedelta(minutes=15 * k) for k in range(4)],
            "radar_in": radar_in,
            "hourly_in": [hourly_in] * 4,
        },
        schema_overrides={"radar_in": pl.Float64, "hourly_in": pl.Float64},
    )


@pytest.mark.parametrize(
    ("radar_in", "hourly_in", "rates"),
    [
        # Radar saw 1 in, NOAA's corrected total is 2: double each quarter hour.
        ([0.0, 0.75, 0.25, 0.0], 2.0, [0, 6, 2, 0]),
        # No usable shape: spread the hour's total evenly.
        ([0.0, 0.0, 0.0, 0.0], 0.4, [0.4] * 4),
        ([0.1, None, 0.1, 0.1], 0.4, [0.4] * 4),
        # No corrected total: the radar stands alone.
        ([0.1, 0.2, 0.0, 0.0], None, [0.4, 0.8, 0, 0]),
    ],
)
def test_radar_rain_rates_keep_the_hours_total(radar_in, hourly_in, rates):
    rain = floodnet.radar_rain_rates(radar_hour(radar_in, hourly_in))

    assert rain["rain_in_hr"].to_list() == pytest.approx(rates)


def test_corner_settings_follow_from_the_parameters():
    settings = floodnet.corner_settings(
        {
            "street_acres": 10,
            "reaches_sewer": 0.5,
            "flow_path_ft": 435.6,
            "low_spot_ft": 16,
            "pipe_depth_ft": 8,
            "pipe_length_ft": 1000,
            "pipe_slope": 0.005,
            "pipe_in": 18,
        }
    )

    assert settings["sewer_acres"] == 5
    assert settings["width_ft"] == pytest.approx(500)
    assert settings["pipe_ft"] == 1.5
    assert settings["pipe_top_end_ft"] == 8
    assert settings["pipe_low_end_ft"] == 3


DRAIN = """[OPTIONS]
FLOW_UNITS CFS
FLOW_ROUTING DYNWAVE
START_DATE $start_date
START_TIME $start_time
END_DATE $end_date
END_TIME $end_time
WET_STEP 00:01:00
ROUTING_STEP 1
[RAINGAGES]
GAGE INTENSITY 1:00 1.0 TIMESERIES RAIN
[SUBCATCHMENTS]
STREET GAGE TOP $acres 100 500 2 0
[SUBAREAS]
STREET 0.01 0.1 0 0 100 OUTLET
[INFILTRATION]
STREET 3 0.5 4 7 0
[JUNCTIONS]
TOP 2 10 0 0 0
[CONDUITS]
PIPE TOP SEA 500 0.013 0 0
[XSECTIONS]
PIPE CIRCULAR 2 0 0 0 1
[OUTFALLS]
SEA 0 TIMESERIES TIDE NO
[TIMESERIES]
$rain
$tide
"""


def test_run_swmm_checks_the_storms_water_apart_from_the_tides():
    pytest.importorskip("pyswmm")
    # The sea fills the pipe at first and has left by the end. That isn't rain, so
    # it must not count as rain lost.
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    hours = [start + timedelta(hours=h) for h in range(-1, 8)]
    rain = pl.DataFrame({"start_utc": [start], "rain_in_hr": [1.0]})
    tide = pl.DataFrame({"time_utc": hours, "level_ft": [3.0 - h for h in range(9)]})
    end = start + timedelta(hours=6)

    text = floodnet.fill_swmm(DRAIN, rain, start, end, tide, acres=1)
    _, errors = floodnet.run_swmm(text)

    assert abs(errors["routing"]) > 1
    assert abs(errors["unaccounted"]) < 1


@pytest.mark.parametrize("share", [0.1, 0.5, 0.9])
def test_swmm_holds_the_whole_dip(share):
    pytest.importorskip("pyswmm")
    # The dip's curve has more points than SWMM reads from one line. Fill the dip
    # part way and compare its depth with the trapezoid rule's.
    curve = floodnet.load_corner(DATA / "terrain")["storage_curve"]
    depths, areas = np.array(curve).T
    slices = (areas[1:] + areas[:-1]) / 2 * np.diff(depths)
    volumes = np.concatenate([[0], np.cumsum(slices)])
    # Notebook 15 counts 26,381 ft³ square by square; trapezoids run a little under.
    assert volumes[-1] == pytest.approx(26_381, rel=0.05)

    volume = share * volumes[-1]
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    rain = pl.DataFrame({"start_utc": [start], "rain_in_hr": [1.0]})
    end = start + timedelta(hours=3)
    # 1 in of rain on an acre is 3,630 ft³.
    text = floodnet.fill_swmm(
        TUB, rain, start, end, area_acres=volume / 3630, tub_curve=curve
    )
    series, _ = floodnet.run_swmm(text, nodes=["TUB"])

    by_hand = np.interp(volume, volumes, depths)
    assert series["TUB_ft"][-1] == pytest.approx(by_hand, rel=0.02)
