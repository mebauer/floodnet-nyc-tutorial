"""Draw the README's opening figure, `figures/readme-corner-and-catchment.png`.

One flooded corner, BK - Carroll St/4th Av: the ground that could send surface water
there, beside the rain and the water depth of Hurricane Ida's remnants.

Run it from the repository's root, in the activated `floodnet_env` (about 90 seconds):

    python figures/readme_corner_and_catchment.py

It uses only files saved in `data/`. The terrain rules are notebook 16's, which
explains them; the rain is prepared as in notebook 19. ENGINEERING.md defines both.
"""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import polars as pl
import rasterio
import shapely
from matplotlib.colors import LightSource, ListedColormap
from matplotlib.patches import Patch
from pyproj import Transformer
from rasterio.features import rasterize
from scipy import ndimage

import floodnet

ROOT = Path(__file__).resolve().parents[1]
TERRAIN = ROOT / "data" / "terrain"
OUTPUT = ROOT / "figures" / "readme-corner-and-catchment.png"

SENSOR_ID = "BK-carroll-st-4th-av-0ery00"
ET = ZoneInfo(floodnet.NYC_TZ)
START = datetime(2021, 9, 1, 20, tzinfo=ET).astimezone(timezone.utc)
HOURS = 4

LOW_SPOT_RADIUS_FT = 50  # ENGINEERING.md, "Low spot"
SQFT_PER_ACRE = 43_560

# Display choices: flow paths as (acres draining, width in cells, color).
PATH_STEPS = [
    (0.25, 3, "#5AA5D0"),
    (2, 5, "#3182BD"),
    (10, 9, "#1F5F99"),
    (30, 15, "#123E6B"),
]
AREA_BLUE, DIP_BLUE, CANAL_BLUE = "#BFE0EF", "#0B2545", "#88CCEE"
RAIN_COLOR, WATER_COLOR = floodnet.COLORBLIND_PALETTE[:2]
OVERFLOW_COLOR = floodnet.COLORBLIND_PALETTE[5]


# ==============================================================================
# Terrain
# ==============================================================================
def load_layer(name):
    """Return one saved city map layer in State Plane feet (EPSG:2263)."""
    return gpd.read_file(TERRAIN / f"carroll-st-{name}.geojson").to_crs(2263)


def load_heights(name, unit_m=1.0):
    """Return a saved elevation grid in feet, given its unit in meters, and its transform."""
    with rasterio.open(TERRAIN / f"carroll-st-{name}.tif") as src:
        return src.read(1).astype("float64") / unit_m, src.transform


def cell_centers(transform, shape):
    """Return the x and y of every cell's center."""
    rows, cols = np.indices(shape)
    return transform * (cols + 0.5, rows + 0.5)


def find_rim(sensor_xy):
    """Return the level (ft) at which the dip spills, and the x and y where it does.

    Works on notebook 15's 1 ft square (ENGINEERING.md, "Pour point (dip)").
    """
    ground, transform = load_heights("dem-2017-m", floodnet.M_PER_FT)
    walls = rasterize(
        load_layer("buildings").geometry, out_shape=ground.shape, transform=transform
    ).astype(bool)
    x, y = cell_centers(transform, ground.shape)

    # The low spot: the lowest open cell near the sensor.
    near = np.hypot(x - sensor_xy[0], y - sensor_xy[1]) <= LOW_SPOT_RADIUS_FT
    low = np.argmin(np.where(near & ~walls, ground, np.inf))

    # The dip: open ground connected to the low spot, below the spill level.
    filled = floodnet.fill_depressions(ground, ~walls, block_wall_diagonals=True)
    rim_ft = filled.flat[low]
    labels, _ = ndimage.label(~walls & (ground < rim_ft), np.ones((3, 3)))
    dip = labels == labels.flat[low]

    # It spills at the lowest open cell on its border.
    border = ndimage.binary_dilation(dip, np.ones((3, 3))) & ~dip & ~walls
    spill = np.argmin(np.where(border, ground, np.inf))
    return rim_ft, (x.flat[spill], y.flat[spill])


def trace_water(sensor_xy, buildings, canal, saved_areas):
    """Return notebook 16's contributing area, flow paths and overflow path."""
    ground, transform = load_heights("wide-dem-2017-3ft")
    grid = {"out_shape": ground.shape, "transform": transform}
    rim_ft, spill_xy = find_rim(sensor_xy)

    # Condition the ground: water is lowest, buildings are walls (ENGINEERING.md,
    # "Terrain conditioning").
    water = rasterize(canal.geometry, all_touched=True, **grid).astype(bool)
    water |= np.isnan(ground)
    heights = np.where(np.isnan(ground), -100.0, ground)
    passable = ~rasterize(buildings.geometry, **grid).astype(bool) | water
    dip = rasterize([saved_areas.geometry["dip"]], **grid).astype(bool) & passable

    # Every cell drains to its steepest downhill neighbour, with hollows full.
    routed = floodnet.route_water(
        heights, passable, water | dip, np.where(dip, rim_ft, heights)
    )
    cell_acres = abs(transform.a * transform.e) / SQFT_PER_ACRE
    area = floodnet.contributing_area(routed, dip, passable)
    drained_acres = floodnet.flow_accumulation(routed, cell_acres)

    # Fail loudly: the area must be the one notebook 16 saved.
    open_acres = area.sum() * cell_acres
    expected = saved_areas.loc["contributing area", "open_acres"]
    assert abs(open_acres - expected) < 0.01, f"{open_acres} acres, not {expected}"

    # Fill the dip too, and follow the overflow to the canal.
    overflow = floodnet.route_water(heights, passable, water, heights)
    col, row = ~transform * spill_xy
    path = floodnet.flow_path(overflow, (int(row), int(col)))
    assert water[path[0][-1], path[1][-1]], "The overflow doesn't reach the canal."

    x, y = cell_centers(transform, ground.shape)
    return {
        "ground": ground,
        "x": x,
        "y": y,
        "extent": rasterio.transform.array_bounds(*ground.shape, transform),
        "area": area,
        "open_acres": open_acres,
        "outline": ndimage.binary_fill_holes(area),
        "drained_acres": np.where(area, drained_acres, 0),
        "dip": dip,
        "water": water,
        "path": path,
    }


# ==============================================================================
# Rain and flood records
# ==============================================================================
def load_rain(gauge_id):
    """Return radar rates (in/hr) by quarter hour, and the gauge's hourly totals (in)."""
    end = START + timedelta(hours=HOURS)
    in_window = pl.col("start_utc").is_between(START, end, closed="left")
    rainfall = ROOT / "data" / "rainfall"

    radar_df = pl.read_parquet(rainfall / "carroll-st-radar.parquet")
    radar = floodnet.radar_rain_rates(radar_df).filter(in_window)

    # The gauge labels each total by the hour's end; the plot wants its start.
    gauge = (
        pl.read_parquet(rainfall / "hourly-qc.parquet")
        .filter(pl.col("station") == gauge_id)
        .select("precip_in", start_utc=pl.col("time_utc") - pl.duration(hours=1))
        .filter(in_window)
        .sort("start_utc")
    )
    assert (radar.height, gauge.height) == (HOURS * 4, HOURS), "Rain is missing."
    return radar["rain_in_hr"].to_numpy(), gauge["precip_in"].to_numpy()


def load_flood():
    """Return the flood's reading times (hours after `START`) and depths (in)."""
    events_df = floodnet.to_local_time(
        pl.read_csv(
            ROOT / "data" / "flood-events.csv",
            infer_schema_length=100000,  # sparse columns need a deep scan
            try_parse_dates=True,
        )
    )
    end = START + timedelta(hours=HOURS)
    # Fail loudly: `row` raises unless exactly one flood matches.
    flood = events_df.row(
        by_predicate=(pl.col("sensor_id") == SENSOR_ID)
        & pl.col("flood_start_time").is_between(START, end),
        named=True,
    )
    seconds = np.array(json.loads(flood["flood_profile_time_secs"]), float)
    depth = np.array(json.loads(flood["flood_profile_depth_inches"]), float)
    began = (flood["flood_start_time"] - START).total_seconds()
    return (began + seconds) / 3600, depth


# ==============================================================================
# Figure
# ==============================================================================
def label_streets(ax, centerline, names, view):
    """Write each named street once, along its part inside `view`."""
    for name in names:
        lines = centerline.loc[centerline["stname_label"] == name, "geometry"]
        clipped = shapely.intersection(lines.union_all(), view)
        if clipped.is_empty:
            continue
        point = clipped.representative_point()
        # Turn the name to follow the street, never upside down.
        x0, y0, x1, y1 = shapely.intersection(clipped, point.buffer(150)).bounds
        angle = np.degrees(np.arctan2(y1 - y0, x1 - x0))
        west = shapely.intersection(clipped, shapely.box(x0, y0, (x0 + x1) / 2, y1))
        if west.centroid.y > (y0 + y1) / 2:
            angle = -angle
        ax.text(
            point.x,
            point.y,
            name.title(),
            fontsize=12,
            ha="center",
            va="center",
            rotation=angle,
            path_effects=floodnet.HALO,
            zorder=5,
        )


def draw_map(ax, traced, sensor_xy, buildings, basins, centerline):
    """Draw the contributing area, its flow paths and where the full dip overflows."""
    left, bottom, right, top = traced["extent"]
    extent = (left, right, bottom, top)

    def paint(cells, color):
        cells = np.ma.masked_where(~cells, cells)
        cmap = ListedColormap([color])
        ax.imshow(cells, cmap=cmap, extent=extent, interpolation="none")

    light = LightSource(azdeg=315, altdeg=45)
    relief = light.hillshade(np.nan_to_num(traced["ground"]), vert_exag=3)
    ax.imshow(relief, cmap="gray", extent=extent, alpha=0.25)
    paint(traced["area"], AREA_BLUE)
    paint(traced["dip"], DIP_BLUE)
    paint(traced["water"], CANAL_BLUE)
    buildings.plot(ax=ax, color="#DADADA", edgecolor="white", linewidth=0.15)
    # The widths are for display: they don't show how wide the water is.
    for least, width, color in PATH_STEPS:
        wide_enough = traced["drained_acres"] >= least
        paint(ndimage.maximum_filter(wide_enough, size=width), color)

    x, y, outline, path = (traced[key] for key in ("x", "y", "outline", "path"))
    ax.contour(x, y, outline, levels=[0.5], colors=[floodnet.INK], linewidths=1.3)
    basins.plot(ax=ax, color=floodnet.INK, marker="s", markersize=5, linewidth=0)
    path_x, path_y = x[path], y[path]
    ax.plot(path_x, path_y, color=OVERFLOW_COLOR, lw=2.6, ls=(0, (2, 1.5)))
    ax.plot(*sensor_xy, "*", color=WATER_COLOR, ms=27, mec="white", mew=1.5, zorder=6)

    # Zoom to the area and the overflow's path, with a margin.
    margin_ft = 200
    all_x = np.concatenate([x[outline], path_x])
    all_y = np.concatenate([y[outline], path_y])
    ax.set_xlim(all_x.min() - margin_ft, all_x.max() + margin_ft)
    ax.set_ylim(all_y.min() - margin_ft, all_y.max() + margin_ft)
    ax.set_axis_off()
    ax.set_anchor("NW")

    middle = len(path_x) // 2
    for text, at, offset, style in [
        ("FloodNet\nsensor", sensor_xy, (-16, -44), {"ha": "right"}),
        (
            "the full dip\noverflows this way",
            (path_x[middle], path_y[middle]),
            (0, 30),
            {"ha": "center", "color": OVERFLOW_COLOR},
        ),
        ("Gowanus\nCanal", (path_x[-1], path_y[-1]), (4, -44), {}),
    ]:
        ax.annotate(
            text,
            at,
            offset,
            textcoords="offset points",
            fontweight="bold",
            path_effects=floodnet.HALO,
            zorder=7,
            **style,
        )

    # Name the avenues below the area, and two side streets uphill.
    sx, sy = sensor_xy
    south = shapely.box(ax.get_xlim()[0], sy - 1750, ax.get_xlim()[1], sy - 1450)
    uphill = shapely.box(sx + 1100, sy - 2000, sx + 1500, sy + 2000)
    avenues = ["4 AVE", "5 AVE", "6 AVE", "7 AVE", "8 AVE"]
    label_streets(ax, centerline, avenues, south)
    label_streets(ax, centerline, ["CARROLL ST", "UNION ST"], uphill)
    floodnet.scale_bar(ax, 1000)
    ax.texts[-1].set_fontsize(12)

    ax.legend(
        handles=[
            Patch(fc=AREA_BLUE, ec=floodnet.INK, label="contributing area"),
            Patch(color=DIP_BLUE, label="the dip it drains to"),
            plt.Line2D(
                [], [], color="#1F5F99", lw=4, label="flow path, wider downhill"
            ),
            plt.Line2D(
                [], [], marker="s", color=floodnet.INK, ls="", ms=5, label="catch basin"
            ),
        ],
        loc="upper center",
        bbox_to_anchor=(0.5, 0),
        ncol=4,
        fontsize=13,
        handlelength=1.4,
        columnspacing=1.3,
    )


def draw_rain(ax, radar, gauge):
    """Draw the radar's quarter hours as bars and the gauge's hours as a line."""
    ax.bar(np.arange(len(radar)) / 4, radar, 0.235, align="edge", color=RAIN_COLOR)
    ax.stairs(gauge, np.arange(HOURS + 1), baseline=None, color=floodnet.INK, lw=1.8)
    ax.set_ylim(0, 5)
    ax.set_yticks([0, 2, 4])
    ax.set_ylabel("in/hr")
    label = {"ha": "right", "fontsize": 13}
    ax.text(
        3.98,
        4.5,
        "bars: radar, every 15 min",
        color=RAIN_COLOR,
        fontweight="bold",
        **label,
    )
    ax.text(3.98, 3.75, "line: rain gauge, hourly", **label)


def draw_flood(ax, hours, depth):
    """Draw every reading, with the longest gap between readings dotted."""
    gap = int(np.diff(hours).argmax())
    line = {"color": WATER_COLOR, "lw": 2.2}
    ax.plot(hours[: gap + 1], depth[: gap + 1], **line)
    ax.plot(hours[gap : gap + 2], depth[gap : gap + 2], ls=(0, (1, 1.6)), **line)
    ax.plot(hours[gap + 1 :], depth[gap + 1 :], **line)
    ax.plot(hours, depth, "o", color=WATER_COLOR, ms=6, mec="white", mew=0.7)
    ax.set_ylim(0, 44)
    ax.set_yticks([0, 12, 24, 36])
    ax.set_ylabel("inches at the sensor")

    # "Highest reading", not "peak": the true peak may fall in the gap.
    top = int(depth.argmax())
    when = (START + timedelta(hours=hours[top])).astimezone(ET)
    ax.annotate(
        f"highest reading: {depth[top]:.1f} in at {when:%-I:%M %p}",
        (hours[top], depth[top]),
        (-8, 12),
        textcoords="offset points",
        fontsize=13,
        fontweight="bold",
        path_effects=floodnet.HALO,
    )
    ax.annotate(
        f"no reading for\n{(hours[gap + 1] - hours[gap]) * 60:.0f} min",
        (hours[gap : gap + 2].mean(), depth[gap : gap + 2].mean()),
        (-34, -6),
        textcoords="offset points",
        ha="right",
        va="center",
        fontsize=12,
        color=floodnet.MUTED,
        arrowprops={"arrowstyle": "-", "color": floodnet.MUTED, "lw": 0.8},
    )


def main():
    """Draw and save the figure."""
    sensor_df = pl.read_csv(
        ROOT / "data" / "sensor-metadata.csv", try_parse_dates=True
    ).filter(pl.col("sensor_id") == SENSOR_ID)
    sensor = sensor_df.row(0, named=True)
    gauge = floodnet.nearest_gauge(sensor_df, floodnet.RAIN_GAUGES).row(0, named=True)

    # Fail loudly: `only_best` needs PROJ's New York grid, which the activated
    # floodnet_env downloads; without it, positions shift.
    to_state_plane = Transformer.from_crs(4326, 2263, always_xy=True, only_best=True)
    sensor_xy = to_state_plane.transform(
        sensor["longitude"], sensor["latitude"], errcheck=True
    )

    # The Gowanus Canal and the basin beside it: named, or touching one that is.
    water = load_layer("wide-hydrography")
    named = water["name"].fillna("").str.contains("GOWANUS|BASIN")
    canal = water[water.intersects(water[named].union_all().buffer(1))]
    buildings = load_layer("wide-buildings")
    saved_areas = load_layer("wide-contributing-area").set_index("feature")
    traced = trace_water(sensor_xy, buildings, canal, saved_areas)

    floodnet.use_lesson_style()
    plt.rcParams["font.size"] = 14
    fig = plt.figure(figsize=(16, 9.3))
    map_ax = fig.add_axes([0.012, 0.115, 0.585, 0.72])
    rain_ax = fig.add_axes([0.665, 0.575, 0.31, 0.205])
    flood_ax = fig.add_axes([0.665, 0.165, 0.31, 0.33])

    basins, centerline = load_layer("wide-catch-basins"), load_layer("wide-centerline")
    draw_map(map_ax, traced, sensor_xy, buildings, basins, centerline)
    draw_rain(rain_ax, *load_rain(gauge["gauge"]))
    draw_flood(flood_ax, *load_flood())
    for ax in (rain_ax, flood_ax):
        ax.set_xlim(0, HOURS)
        ax.set_xticks(range(HOURS + 1), [])
    flood_ax.set_xticks(range(HOURS + 1), ["8 PM", "9", "10", "11", "12 AM"])
    flood_ax.set_xlabel("September 1, 2021 (ET)")

    # Titles, and what kind of evidence each panel shows.
    where = f"{sensor['sensor_name']}, Brooklyn, in the remnants of Hurricane Ida"
    inlet_acres = saved_areas.loc["inlet-bounded area", "open_acres"]
    limits = (
        f"Up to {traced['open_acres']:.0f} acres of open ground drain toward this "
        "corner if no drain catches anything on the way; "
        f"about {inlet_acres:.0f} acres if every\n"
        "mapped catch basin uphill catches everything. The real share is unknown, "
        "and sewers can carry water along other routes."
    )
    title = "One flooded corner, and the ground above it"
    fig.text(0.012, 0.955, title, fontsize=25, fontweight="bold")
    fig.text(0.012, 0.922, where, fontsize=15, color=floodnet.MUTED)
    fig.text(0.012, 0.03, limits, fontsize=13, linespacing=1.4)
    for x, y, heading, detail in [
        (
            0.012,
            0.852,
            "Where surface water could come from",
            "CALCULATED from 2017 ground heights: buildings as walls, hollows full. "
            "Not a map of the flood",
        ),
        (
            0.635,
            0.795,
            "The rain",
            "ESTIMATED by radar over 1 km; MEASURED by a gauge "
            f"{gauge['gauge_km']:.1f} km away",
        ),
        (0.635, 0.51, "The water", "OBSERVED by FloodNet; each dot is one reading"),
    ]:
        fig.text(x, y + 0.024, heading, fontsize=16, fontweight="bold")
        fig.text(x, y, detail, fontsize=12.5, color=floodnet.MUTED)
    fig.savefig(OUTPUT, dpi=125)
    print(f"Saved {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
