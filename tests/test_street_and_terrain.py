"""The invented street, and tracing water across terrain."""

import numpy as np
import pytest

import floodnet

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
