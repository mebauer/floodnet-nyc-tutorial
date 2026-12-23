"""Figures: each helper returns `(fig, ax)` for the caller to title or save.

`plot_ranked_sensors` takes geopandas `GeoDataFrame` objects from the caller.
geopandas is intentionally not imported here, so the package still imports where
it is not installed.
"""

from datetime import timedelta

import matplotlib.dates as mdates
import matplotlib.patheffects as patheffects
import matplotlib.pyplot as plt
import numpy as np
import polars as pl

from .analysis import _select_storm_events
from .constants import COLORBLIND_PALETTE, NYC_TZ

# --- Look of the Engineering lessons' figures

# Text colors: headlines and labels, then details and axes.
INK, MUTED = "#222222", "#666666"

# A white edge that keeps text readable on a map: `path_effects=floodnet.HALO`.
HALO = [patheffects.withStroke(linewidth=3, foreground="white")]


def use_lesson_style():
    """Set matplotlib's defaults to the look of the Engineering lessons.

    Call it once, after the imports. It changes only the notebook that calls it:
    a clean font, light horizontal gridlines behind the data, no box around the
    plot, legends without frames, and sharper images.
    """
    plt.rcParams.update({
        "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
        "font.size": 11,
        "text.color": INK,
        "axes.labelcolor": MUTED,
        "axes.edgecolor": "#BBBBBB",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "axes.axisbelow": True,
        "grid.color": "#E6E6E6",
        "grid.linewidth": 0.8,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "ytick.left": False,
        "lines.solid_capstyle": "round",
        "legend.frameon": False,
        "figure.facecolor": "white",
        "figure.dpi": 140,
    })


def headline(ax, title, detail, lift=0):
    """Write a bold title and a quieter line of detail above a plot, on the left.

    `title` (str) says what the figure is about; `detail` (str) says whether it is
    observed, estimated or synthetic, and gives units. `lift` (float) raises both
    by that many points, to clear titles on the panels below.

    The text belongs to the figure, so `tight_layout` doesn't squeeze the panels
    to make room for it. In a figure with several panels, pass the first one.
    """
    for text, up, style in [
        (detail, 10, {"color": MUTED, "fontsize": 11}),
        (title, 28, {"color": INK, "fontsize": 15, "fontweight": "bold"}),
    ]:
        ax.figure.add_artist(plt.Annotation(
            text, (0, 1), (0, up + lift), xycoords=ax.transAxes,
            textcoords="offset points", ha="left", va="bottom", **style,
        ))


def scale_bar(ax, length_ft):
    """Draw a scale bar `length_ft` (int) feet long at a map's lower left.

    The map must be in feet with north up, such as EPSG:2263. Call it after the
    map's limits are set.
    """
    (left, right), (bottom, top) = ax.get_xlim(), ax.get_ylim()
    x, y = left + 0.03 * (right - left), bottom + 0.03 * (top - bottom)
    ax.plot([x, x + length_ft], [y, y], color=INK, lw=2.5, solid_capstyle="butt")
    ax.annotate(f"{length_ft:,} ft, north up", (x, y), (0, 5),
                textcoords="offset points", fontsize=9, color=MUTED)


def draw_person(ax, x, height, color="#8A8A8A"):
    """Draw a standing figure, `height` tall, with its feet at 0 and centered on `x`.

    It gives a depth something to be compared with. `x` and `height` (float) are in
    the axis's own units; both axes must use the same unit and an equal aspect, or
    the figure is stretched.
    """
    body = np.array([
        # From the left foot up the left side, then down the right side.
        (-0.075, 0), (-0.085, 0.47), (-0.10, 0.50), (-0.14, 0.50), (-0.13, 0.80),
        (-0.09, 0.845), (0.09, 0.845), (0.13, 0.80), (0.14, 0.50), (0.10, 0.50),
        (0.085, 0.47), (0.075, 0), (0.015, 0), (0, 0.44), (-0.015, 0),
    ])
    style = {"facecolor": color, "edgecolor": "none", "zorder": 2}
    ax.add_patch(plt.Polygon(body * height + [x, 0], **style))
    ax.add_patch(plt.Circle((x, 0.93 * height), 0.07 * height, **style))


def _tz_label(tz) -> str:
    """Return the axis-label name for a column's time zone.

    Naive columns are labelled UTC, the source convention (see
    `to_local_time`).
    """
    if tz is None:
        return "UTC"
    return "ET" if tz == NYC_TZ else tz


def plot_threshold_crossings(
    profiles,
    time_col: str = "time_to_thresh_sec",
    threshold_col: str = "threshold_inches",
    name_col: str = "name",
    depth_max_col: str = "depth_max_inches",
    start_col: str = "start",
    end_col: str = "end",
    x_values_col: str = "x_values",
    y_values_col: str = "y_values",
):
    """Plot one figure per event, marking the threshold crossing.

    Consumes the output of `time_to_threshold`: each row carries its full
    profile plus the crossing time, drawn as a horizontal line at the
    threshold depth and a vertical line at the time it was reached.

    `profiles` has one row per event; pandas is accepted, and None or empty is a
    no-op. Rows with missing, empty, or mismatched profiles are skipped.
    `time_col` is the crossing time in seconds, which positions the vertical
    line, and `threshold_col` the threshold depth, which positions the
    horizontal line. `name_col`, `depth_max_col`, `start_col` and `end_col` are
    title text only. Start and end are labeled ET, so pass New York times (the
    `time_to_threshold` default). `x_values_col` holds elapsed seconds, parallel
    to `y_values_col`, which holds depths in inches.

    Returns: list[(Figure, Axes)], one pair per plotted event, undisplayed, so
        the caller can title or save each. Empty list if there is nothing to plot.
    """
    if profiles is None:
        return []
    if not isinstance(profiles, pl.DataFrame):
        profiles = pl.from_pandas(profiles)
    if profiles.is_empty():
        return []

    figures = []

    for profile in profiles.iter_rows(named=True):
        name = profile.get(name_col, "")
        depth_max_inches = profile.get(depth_max_col, np.nan)
        start = profile.get(start_col)
        end = profile.get(end_col)
        time_to_thresh = profile.get(time_col, np.nan)
        threshold_inches = profile.get(threshold_col, np.nan)

        x = profile.get(x_values_col)
        y = profile.get(y_values_col)

        # Skip unplottable rows: parallel arrays must be present and aligned.
        if x is None or y is None:
            continue
        if len(x) == 0 or len(y) == 0 or len(x) != len(y):
            continue

        fig, ax = plt.subplots(figsize=(6, 4))

        # Plot time series.
        ax.plot(x, y, marker="o", linestyle="-", color=COLORBLIND_PALETTE[0])

        # Vertical line at time-to-threshold.
        if np.isfinite(time_to_thresh):
            ax.axvline(
                x=float(time_to_thresh),
                color="grey",
                linestyle=":",
                label=f"Time to {threshold_inches:g}in",
            )

        # Horizontal threshold line.
        if np.isfinite(threshold_inches):
            ax.axhline(
                y=float(threshold_inches),
                color="grey",
                linestyle="--",
                label=f"{threshold_inches:g}in",
            )

        main_title = f"{name}"
        start_txt = (
            start.strftime("%Y-%m-%d %H:%M") if start is not None else "?"
        )
        # End is same-day in the common case, so time alone reads cleaner;
        # show its date only when the event runs past midnight.
        same_day = start is not None and end is not None and end.date() == start.date()
        end_txt = (
            end.strftime("%H:%M" if same_day else "%Y-%m-%d %H:%M")
            if end is not None else "?"
        )
        subtitle = (
            f"Threshold: {threshold_inches:g} in • "
            f"Time to threshold: {time_to_thresh:.1f} s ({time_to_thresh/60:.2f} min)\n"
            f"Max depth: {depth_max_inches:.1f} in • "
            f"{start_txt} – {end_txt} ET"
        )
        # suptitle carries the sensor; ax title carries the stats subtitle.
        fig.suptitle(main_title, fontsize=12, fontweight="bold", y=0.94)
        ax.set_title(subtitle, fontsize=10)

        ax.set_xlabel("Time (seconds)")
        ax.set_ylabel("Depth (inches)")
        ax.legend()
        ax.grid(True)
        fig.tight_layout()

        figures.append((fig, ax))

    return figures


def plot_flood_event(
    df,
    name_col: str = "sensor_name",
    start_col: str = "flood_start_time_et",
    ts_sec_col: str = "flood_profile_time_secs",
    ts_in_col: str = "flood_profile_depth_inches",
    ax=None,
):
    """Plot one flood event's depth profile against wall-clock time.

    Uses the first row of `df` only; filter before calling. Elapsed seconds
    are re-anchored to the earliest reading and offset from the event's start
    timestamp, so the x-axis reads as real dates rather than seconds.

    `df` is a frame whose first row is the event; pandas is accepted. `name_col`
    is the sensor label for the title, and `start_col` the event start timestamp,
    which anchors the x-axis. `ts_sec_col` is the list column of elapsed seconds
    (JSON strings are decoded), and `ts_in_col` the list column of depths,
    parallel to `ts_sec_col`. `ax` is the Axes to draw on, e.g. one panel of a
    grid, and layout is then the caller's job; None creates a new figure.

    Returns: (Figure, Axes), undisplayed.

    Raises `ValueError` for an empty frame, missing columns, profile arrays that
    are missing, empty or mismatched, or a null start time.
    """
    if not isinstance(df, pl.DataFrame):
        df = pl.from_pandas(df)
    if df.is_empty():
        raise ValueError("df is empty.")
    missing = {start_col, ts_sec_col, ts_in_col} - set(df.columns)
    if missing:
        raise ValueError(
            f"df is missing columns {sorted(missing)}; "
            "select them or join them back from the full events frame."
        )

    # Decode if the profiles survived a CSV round-trip as JSON strings.
    schema = df.schema
    if schema[ts_sec_col] == pl.Utf8:
        df = df.with_columns(
            pl.col(ts_sec_col).str.json_decode(pl.List(pl.Float64))
        )
    if schema[ts_in_col] == pl.Utf8:
        df = df.with_columns(
            pl.col(ts_in_col).str.json_decode(pl.List(pl.Float64))
        )

    event = df.row(0, named=True)
    sensor_name = event.get(name_col)
    start_time = event.get(start_col)
    if start_time is None:
        raise ValueError(f"Could not parse start time from '{start_col}'.")

    secs = event.get(ts_sec_col)
    depths_in = event.get(ts_in_col)
    if secs is None or depths_in is None:
        raise ValueError(
            f"Missing time-series data in '{ts_sec_col}' and/or '{ts_in_col}'."
        )
    if len(secs) == 0 or len(depths_in) == 0:
        raise ValueError("Time-series arrays are empty.")
    # Parallel arrays: a length mismatch means silently misaligned readings.
    if len(secs) != len(depths_in):
        raise ValueError("Time-series arrays have different lengths (secs vs depths).")

    # Pair the arrays so drops and sorting keep them aligned.
    ts = (
        pl.DataFrame({"sec": secs, "depth_in": depths_in})
        .drop_nulls()
        .sort("sec")
    )
    if ts.is_empty():
        raise ValueError("Time-series data is all null after cleaning.")

    # Re-anchor to the earliest reading so a nonzero first sample starts at 0.
    ts = ts.with_columns((pl.col("sec") - pl.first("sec")).alias("sec"))

    # Offset from the event start to get absolute timestamps.
    ts = ts.with_columns(
        (pl.lit(start_time) + pl.duration(seconds=pl.col("sec"))).alias("timestamp")
    )

    timestamps = ts["timestamp"].to_list()
    depths = ts["depth_in"].to_list()

    own_fig = ax is None
    if own_fig:
        fig, ax = plt.subplots(figsize=(6, 4))
    else:
        fig = ax.figure
    ax.plot(timestamps, depths, marker="o", linestyle="-")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%d/%y %H:%M", tz=start_time.tzinfo))
    # Per-axes, not fig.autofmt_xdate: that hides x labels off the bottom row of a grid.
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right")

    title_start = start_time.strftime("%m/%d/%y %H:%M")
    ax.set_title(f"Sensor: {sensor_name}\nFlood Start: {title_start}")
    ax.set_xlabel(f"Date/Time ({_tz_label(df.schema[start_col].time_zone)})")
    ax.set_ylabel("Flood Depth (inches)")
    ax.grid(True)
    if own_fig:
        fig.tight_layout()

    return fig, ax


def _draw_bracket(ax, x0, x1, y, label, color="black"):
    """Draw a labeled two-headed arrow from `x0` to `x1` at height `y`."""
    ax.annotate(
        "",
        xy=(x0, y),
        xytext=(x1, y),
        arrowprops={"arrowstyle": "<->", "color": color, "lw": 1.2},
    )
    middle = x0 + (x1 - x0) / 2
    ax.text(middle, y, label, ha="center", va="bottom", fontsize=9, color=color)


def plot_hydrograph_anatomy(row, tiers=(4, 12), ax=None):
    """Draw one event's depth profile on an ET clock with its parts marked.

    Marks the rising limb and recession (shaded), the start, peak and end, and
    brackets for the published `onset_time_mins` (time to peak),
    `drain_time_mins` and `duration_mins`, so the figure shows what those
    columns measure. The peak and end are placed from the published columns,
    the readings from the profile; the two should agree (METHODS.md caveat 2).

    `row` (dict) is one event, e.g. `df.row(0, named=True)`, with decoded list
    columns `flood_profile_time_secs` and `flood_profile_depth_inches`, a
    tz-aware `flood_start_time_et`, and the published duration columns.
    `tiers` (tuple of int) are the depths, in inches, drawn as dashed lines
    with the event's published minutes at or above each; only 4, 12 and 24 have
    such columns. The default is the Flood Maps "nuisance" tier (METHODS.md,
    "Flood") and "deep and contiguous" tier (METHODS.md, "Severe flood").
    FloodNet's 10 mm event floor is drawn too. `ax` is the Axes to draw on;
    None creates a new figure.

    Returns: (Figure, Axes), undisplayed.
    """
    own_fig = ax is None
    if own_fig:
        fig, ax = plt.subplots(figsize=(11, 6))
    else:
        fig = ax.figure

    start = row["flood_start_time_et"]
    times = [start + timedelta(seconds=s) for s in row["flood_profile_time_secs"]]
    depths = row["flood_profile_depth_inches"]
    peak_time = start + timedelta(minutes=row["onset_time_mins"])
    end_time = peak_time + timedelta(minutes=row["drain_time_mins"])
    peak = row["max_depth_inches"]
    rise_color, fall_color = COLORBLIND_PALETTE[0:2]

    # The readings, with the rising limb and recession shaded.
    ax.plot(times, depths, color="black", lw=1.2, marker="o", ms=4, zorder=3)
    rising = [t <= peak_time for t in times]
    falling = [t >= peak_time for t in times]
    ax.fill_between(times, depths, where=rising, color=rise_color, alpha=0.3)
    ax.fill_between(times, depths, where=falling, color=fall_color, alpha=0.3)

    # Depth lines, labeled in the right margin: FloodNet's 10 mm event floor
    # and the tiers.
    margin = ax.get_yaxis_transform()
    floor_in = 10 / 25.4
    ax.axhline(floor_in, color="grey", ls=":", lw=1)
    ax.text(1.01, floor_in, "10 mm event floor", transform=margin, fontsize=9, va="top")
    for depth in tiers:
        minutes = row[f"duration_above_{depth}_inches_mins"]
        ax.axhline(depth, color="grey", ls="--", lw=1)
        label = f"{depth} in: {minutes:.0f} min\nat or above"
        ax.text(1.01, depth, label, transform=margin, fontsize=9, va="bottom")

    # Start, peak and end.
    ax.plot(peak_time, peak, marker="*", ms=16, color="black", zorder=4)
    ax.annotate(
        f"Peak: {peak:.1f} in at {peak_time:%H:%M}",
        xy=(peak_time, peak),
        xytext=(10, 10),
        textcoords="offset points",
        fontsize=10,
    )
    for when, word, align in [(start, "Start", "left"), (end_time, "End", "right")]:
        ax.annotate(
            f"{word}\n{when:%H:%M}",
            xy=(when, 0),
            xytext=(0, 18),
            textcoords="offset points",
            ha=align,
            fontsize=9,
            arrowprops={"arrowstyle": "-", "color": "grey"},
        )

    # Name the limbs inside their shading.
    rise_middle = start + (peak_time - start) / 2
    fall_middle = peak_time + (end_time - peak_time) / 2
    ax.text(rise_middle, peak * 0.45, "Rising\nlimb", ha="center", fontsize=10)
    ax.text(fall_middle, peak * 0.45, "Recession", ha="center", fontsize=10)

    # Brackets for the published time columns, above the curve.
    onset_label = f"Time to peak: {row['onset_time_mins']:.0f} min"
    drain_label = f"Drain time: {row['drain_time_mins']:.0f} min"
    duration_label = f"Duration: {row['duration_mins']:.0f} min"
    _draw_bracket(ax, start, peak_time, peak * 1.15, onset_label, rise_color)
    _draw_bracket(ax, peak_time, end_time, peak * 1.15, drain_label, fall_color)
    _draw_bracket(ax, start, end_time, peak * 1.3, duration_label)

    # Axes: New York clock time, labeled ET.
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M", tz=start.tzinfo))
    ax.set_xlabel(f"Time (ET), {start:%B %d, %Y}")
    ax.set_ylabel("Depth at the sensor (inches)")
    ax.set_ylim(0, peak * 1.42)
    ax.grid(alpha=0.3)
    if own_fig:
        fig.tight_layout()

    return fig, ax


def plot_sensor_profiles(df, sensor_id=None, alpha=None, marker="o"):
    """Overlay flood depth-vs-time curves, one line per event.

    `df` is a frame with list columns `flood_profile_time_secs` and
    `flood_profile_depth_inches`, plus `sensor_id`; pandas is accepted. Any
    subsetting beyond `sensor_id` is the caller's job. `sensor_id` (str) plots
    only this sensor; None plots every event in `df`. `alpha` (float) is the line
    opacity, 0-1; None scales it to row count so dense overlays stay legible.
    `marker` (str) is the marker on each reading, which shows irregular sampling.
    Pass None for many events, where markers merge into a block.

    Returns: (Figure, Axes), undisplayed, so the caller can title or save.

    Raises `ValueError` if there are no rows to plot.
    """
    if not isinstance(df, pl.DataFrame):
        df = pl.from_pandas(df)

    if sensor_id is not None:
        df = df.filter(pl.col("sensor_id") == sensor_id)

    # Fail loudly: a typo'd sensor_id would otherwise render a blank grid.
    if df.is_empty():
        raise ValueError(
            f"No events to plot for sensor_id={sensor_id!r}."
            if sensor_id is not None
            else "No events to plot; `df` is empty."
        )

    # Fade lines as they pile up so dense overlays stay legible.
    if alpha is None:
        n_events = df.height
        alpha = 1.0 if n_events <= 1 else max(0.1, min(1.0, 5.0 / n_events))

    fig, ax = plt.subplots(figsize=(6, 4))

    # iter_rows yields each event's two lists as parallel sequences.
    for secs, depths in df.select([
        "flood_profile_time_secs",
        "flood_profile_depth_inches"
    ]).iter_rows():
        ax.plot(
            secs,
            depths,
            color=COLORBLIND_PALETTE[0],
            alpha=alpha,
            marker=marker,
            linestyle="-",
        )

    ax.set_xlabel("Seconds from start")
    ax.set_ylabel("Flood depth (inches)")
    ax.grid(True)
    fig.tight_layout()

    return fig, ax


def plot_ranked_profiles(
    ranked_df, events_df, rank_col="rank", ncols=2,
    threshold_inches=None, crossing_col=None,
):
    """Plot a grid of depth profiles for ranked events, one panel per event.

    Rows of `ranked_df` are matched back to `events_df` by sensor and start
    time, so a ranking table needs only its rank and key columns, not the
    profile arrays.

    `ranked_df` holds ranked events with `rank_col`, `sensor_id` and
    `flood_start_time_et`; subset it (e.g. `.head(5)`) to plot fewer. Pandas is
    accepted. `events_df` is the full events frame with profiles and
    `tidally_influenced`. `rank_col` (str) is the rank column, shown in each
    panel title and used for order. `ncols` (int) is the number of panels per
    row; rows grow with the event count.

    `threshold_inches` (float) is a depth marked with a dashed line on every
    panel, e.g. the threshold a ranking timed. `crossing_col` (str) is a column
    of `ranked_df` holding seconds from the event's first reading to the
    threshold crossing (`time_to_thresh_sec` from `time_to_threshold`), marked
    with a dotted line. For either, None draws no line.

    Returns: (Figure, ndarray of Axes), undisplayed and untitled.

    Raises `ValueError` if `ranked_df` is empty, or a ranked row matches no event
    or more than one.
    """
    if not isinstance(ranked_df, pl.DataFrame):
        ranked_df = pl.from_pandas(ranked_df)
    if not isinstance(events_df, pl.DataFrame):
        events_df = pl.from_pandas(events_df)
    if ranked_df.is_empty():
        raise ValueError("ranked_df is empty; nothing to plot.")

    # No event ID in the dataset; sensor + start time identifies an event.
    event_key = ["sensor_id", "flood_start_time_et"]
    events = (
        ranked_df.select([rank_col, *event_key, *([crossing_col] if crossing_col else [])])
        .join(events_df, on=event_key, how="left")
        .sort(rank_col)
    )
    # Fail loudly: a missed match would break mid-grid, a double match would
    # silently duplicate panels.
    if (
        events.height != ranked_df.height
        or events.select(event_key).is_duplicated().any()
        or events["flood_profile_time_secs"].null_count() > 0
    ):
        raise ValueError(
            "Ranked rows don't match events one to one on "
            f"{event_key}; check the ranking query's key columns."
        )

    nrows = -(-events.height // ncols)  # ceiling division
    fig, axes = plt.subplots(
        nrows, ncols, figsize=(10, 3.2 * nrows),
        sharey=True, squeeze=False, layout="constrained",
    )
    for ax, event in zip(axes.flat, events.iter_slices(1)):
        plot_flood_event(event, ax=ax)
        if threshold_inches is not None:
            ax.axhline(threshold_inches, color="grey", linestyle="--", linewidth=1)
        if crossing_col is not None:
            # Both time_to_threshold and plot_flood_event measure from the
            # event's first reading, so start + offset lands on the curve.
            ax.axvline(
                event["flood_start_time_et"][0]
                + timedelta(seconds=event[crossing_col][0]),
                color="grey", linestyle=":", linewidth=1,
            )
        # Tidal vs non-tidal are different regimes (METHODS.md caveat 3); the
        # metadata flag is "Yes"/"No", and null when an event lacks metadata.
        regime = {"Yes": "tidal", "No": "non-tidal"}.get(
            event["tidally_influenced"][0], "tidal flag unknown"
        )
        ax.set_title(
            f"#{event[rank_col][0]} · {regime} · {ax.get_title()}", fontsize=10
        )

    # Drop panels left over when the count doesn't fill the last row.
    for ax in axes.flat[events.height:]:
        ax.remove()

    return fig, axes


def plot_storm_events(
    df,
    date_storm,
    time_buffer: int,
    storm_name: str,
    legend_out: bool = False,
    start_col: str = "flood_start_time_et",
    end_col: str = "flood_end_time_et",
    max_col: str = "max_depth_inches",
    sensor_col: str = "sensor_name",
    ts_sec_col: str = "flood_profile_time_secs",
    ts_in_col: str = "flood_profile_depth_inches",
    min_depth_inches: float = 0.0,
):
    """Overlay every sensor's flood profile for one storm on a shared clock.

    Unlike the per-event plots, all curves share a real datetime x-axis, so
    sensors can be compared for onset order and peak timing. Events are kept
    if they overlap the storm window at all, not just if they start inside it.

    `df` has one row per flood event; pandas is accepted. `date_storm` is the
    storm date string, parsed then truncated to local midnight. `time_buffer` is
    the hours of padding on each side of the 24-hour storm day, `storm_name` the
    title text, and `legend_out` places the legend outside the axes for crowded
    plots.

    `start_col` is the event start, also the anchor for each profile's
    timestamps, and `end_col` the event end, used for window overlap and
    x-limits. `max_col` is the event peak: events below `min_depth_inches` are
    dropped. `sensor_col` is the grouping key for color and legend entries.
    Colors repeat past the 8 in `COLORBLIND_PALETTE`, so for crowded storms hide
    the legend or filter (e.g. `min_depth_inches`). `ts_sec_col` is the list
    column of elapsed seconds, parallel to `ts_in_col`, the list column of
    depths. `min_depth_inches` is an inclusive floor on peak depth. The default
    of 0 keeps every event; pass 4 to keep only floods (the repo's flood
    definition, see METHODS.md) or any other floor you can justify.

    Returns: (Figure, Axes), undisplayed.

    Raises `ValueError` for an empty frame, or no events overlapping the window.
    """
    events, storm_dt, _, _ = _select_storm_events(
        df,
        date_storm,
        time_buffer,
        start_col=start_col,
        end_col=end_col,
        max_col=max_col,
        ts_sec_col=ts_sec_col,
        ts_in_col=ts_in_col,
        min_depth_inches=min_depth_inches,
    )

    if events.is_empty():
        raise ValueError("No matching events found for the requested storm window.")

    # --- Sensor color map (colorblind-friendly)
    unique_sensors = (
        events.select(sensor_col)
        .drop_nulls()
        .unique(maintain_order=True)
        .to_series()
        .to_list()
    )

    # Repeat the palette so more sensors than colors still maps cleanly.
    palette = COLORBLIND_PALETTE * ((len(unique_sensors) // len(COLORBLIND_PALETTE)) + 1)
    sensor_colors = {sensor: palette[i] for i, sensor in enumerate(unique_sensors)}

    # Scope the style so it doesn't leak into other plots in the session.
    with plt.style.context("seaborn-v0_8-whitegrid"):
        fig, ax = plt.subplots(figsize=(8, 6))

        seen_sensors = set()
        cols = [sensor_col, start_col, ts_sec_col, ts_in_col]

        for row in events.select(cols).iter_rows(named=True):

            sensor_name = row.get(sensor_col)
            start_time = row.get(start_col)

            secs = row.get(ts_sec_col)
            depths = row.get(ts_in_col)

            # Skip unplottable rows: parallel arrays must be present and aligned.
            if secs is None or depths is None or start_time is None:
                continue

            if len(secs) == 0 or len(depths) == 0 or len(secs) != len(depths):
                continue

            # Clamp sub-zero sensor noise to the dry baseline.
            secs = np.asarray(secs, dtype=float)
            depths = np.maximum(np.asarray(depths, dtype=float), 0)

            # Drop NaN pairwise so both arrays stay index-aligned.
            mask = ~np.isnan(secs) & ~np.isnan(depths)
            secs = secs[mask]
            depths = depths[mask]

            if secs.size == 0:
                continue

            order = np.argsort(secs)
            secs = secs[order]
            depths = depths[order]

            # Re-anchor to the earliest reading so a nonzero first sample starts at 0.
            secs = secs - secs[0]

            # Strip tzinfo only here, just before passing to matplotlib, so it draws
            # the column's wall-clock time (New York time for the default _et columns).
            timestamps = [
                (start_time + timedelta(seconds=float(s))).replace(tzinfo=None)
                for s in secs
            ]

            # A sensor with several events gets one legend entry, not one per curve.
            label = None
            if sensor_name not in seen_sensors:
                label = sensor_name
                seen_sensors.add(sensor_name)

            color = sensor_colors.get(sensor_name)

            ax.plot(
                timestamps,
                depths,
                linestyle="-",
                linewidth=1.5,
                color=color,
                label=label,
                zorder=2,
            )

        # --- Axis bounds
        # Bound to observed events, not the requested window, so a wide buffer
        # doesn't leave dead space on either side.
        x_start = events[start_col].min()
        x_end = events[end_col].max()

        if x_end is None:
            x_end = events[start_col].max()

        x_start_naive = x_start.replace(tzinfo=None)
        x_end_naive = x_end.replace(tzinfo=None)
        ax.set_xlim(x_start_naive - timedelta(hours=1), x_end_naive + timedelta(hours=1))

        # --- Axis formatting
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%d %H:%M"))
        ax.xaxis.set_major_locator(mdates.HourLocator(interval=3))

        ax.set_title(
            f"{storm_name}: {storm_dt.strftime('%b %d, %Y')}",
            fontsize=12,
            fontweight="bold",
        )
        ax.set_xlabel(
            f"Date / Time ({_tz_label(events.schema[start_col].time_zone)})",
            fontsize=10,
        )
        ax.set_ylabel("Flood Depth (inches)", fontsize=10)

        if legend_out:
            ax.legend(title="Sensor", bbox_to_anchor=(1.02, 1), loc="upper left", fontsize=8, title_fontsize=9)
        else:
            ax.legend(title="Sensor", loc="upper right", fontsize=8, title_fontsize=9)

        fig.autofmt_xdate()

    return fig, ax


def plot_ranked_sensors(
    ranked_df,
    metadata_gdf,
    boro_gdf,
    value_col,
    title,
    label=None,
    join_col="sensor_id",
    figsize=(8, 8),
    cmap="viridis",
):
    """Plot ranked FloodNet sensors on a NYC borough map.

    Merges a ranked sensor DataFrame onto point geometries and renders
    each sensor as a choropleth dot scaled by value_col. All sensors
    in metadata_gdf are shown as light gray reference points; only those
    present in ranked_df are colored.

    `ranked_df` (pl.DataFrame) is a Polars DataFrame of ranked sensors and must
    contain `join_col` and `value_col`. `metadata_gdf` (gpd.GeoDataFrame) holds
    point geometries for all deployed sensors and must contain `join_col`.
    `boro_gdf` (gpd.GeoDataFrame) holds the NYC borough boundary polygons used as
    the base map.

    `value_col` (str) is the column in `ranked_df` to use for color mapping, and
    `title` (str) the map title displayed above the plot. `label` (str, optional)
    is the colorbar label; if None, no label is added to the legend. `join_col`
    (str, optional) is the column to join `ranked_df` onto `metadata_gdf`
    (default "sensor_id"). `figsize` (tuple of float, optional) is the figure
    dimensions as (width, height) in inches (default (8, 8)), and `cmap` (str,
    optional) the Matplotlib colormap name (default "viridis").

    Returns: (fig, ax), the Matplotlib figure and axes objects.
    """
    # Convert Polars to pandas, which geopandas merges with.
    ranked_pd = ranked_df.to_pandas()

    # Merge ranked metrics onto geometry; the inner join keeps only ranked sensors.
    plot_gdf = (
        metadata_gdf
        .merge(
            ranked_pd,
            on=join_col,
            how="inner",
        )
        .sort_values(value_col)
    )

    legend_kwds = {
        "shrink": 0.70,
    }

    # Optional legend label.
    if label is not None:
        legend_kwds["label"] = label

    # Create the figure.
    fig, ax = plt.subplots(figsize=figsize)

    # Plot the ranked sensors, colored by value_col.
    plot_gdf.plot(
        column=value_col,
        ax=ax,
        legend=True,
        cmap=cmap,
        zorder=2,
        legend_kwds=legend_kwds,
    )

    # Plot the borough boundaries.
    boro_gdf.plot(
        ax=ax,
        facecolor="None",
        linewidth=.5,
        edgecolor="gray",
        zorder=0,
    )

    # Plot every deployed sensor as a gray reference point.
    metadata_gdf.plot(
        ax=ax,
        color="lightgray",
        alpha=0.35,
        zorder=1,
    )

    # Label the plot.
    ax.set_title(title, fontsize=13)
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")

    plt.tight_layout()

    return fig, ax
