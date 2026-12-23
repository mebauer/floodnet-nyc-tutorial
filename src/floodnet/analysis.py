"""Calculations on flood, rain, tide and terrain data.

Nothing here downloads files, and `run_swmm` writes only to a temporary folder.
statsmodels is imported only inside `flood_level` and pyswmm only inside
`run_swmm`, which need them.
"""

import ast
import heapq
import re
import tempfile
from datetime import timedelta, timezone
from pathlib import Path
from string import Template

import numpy as np
import polars as pl

from .constants import (
    CFS_PER_ACRE_IN_HR,
    EVENT_KEY,
    NEW_MOON_EPOCH,
    NYC_TZ,
    SYNODIC_DAYS,
    TOY_STREET,
)


def to_local_time(df, cols=("flood_start_time", "flood_end_time")):
    """Add New York local-time copies of UTC timestamp columns.

    The data dictionary labels the flood start/end times as GMT, but the CSV
    values carry no offset, so they load as naive datetimes. Each column is
    marked as UTC in place and a `<col>_et` copy is added in `NYC_TZ`. Use the
    `_et` columns for anything read off a calendar or clock (hour, date,
    month, year); durations come out the same in either.

    `df` is a frame with the timestamp columns; pandas is accepted. `cols` (a
    tuple of str) names the columns to convert. Naive values are read as UTC;
    columns that already carry a time zone are only converted, so calling this
    twice is safe.

    Returns a Polars DataFrame with each column UTC-aware and a `<col>_et` added.
    """
    if not isinstance(df, pl.DataFrame):
        df = pl.from_pandas(df)

    utc = [
        pl.col(c).dt.replace_time_zone("UTC")
        if df.schema[c].time_zone is None
        else pl.col(c).dt.convert_time_zone("UTC")
        for c in cols
    ]

    return df.with_columns(utc).with_columns(
        pl.col(c).dt.convert_time_zone(NYC_TZ).alias(f"{c}_et") for c in cols
    )


def time_to_threshold(
    df,
    threshold_inches: float,
    top_n: int = 10,
    ts_sec_col="flood_profile_time_secs",
    ts_in_col="flood_profile_depth_inches",
    max_col="max_depth_inches",
    name_col="sensor_name",
    start_col="flood_start_time_et",
    end_col="flood_end_time_et",
):
    """Rank flood events by how fast they reached a depth threshold.

    For each event whose peak clears `threshold_inches`, finds the first
    upward crossing and linearly interpolates between the bracketing readings
    so the answer isn't quantized to the sampling interval. Events whose first
    reading is already at or above the threshold have no rise to time and are
    skipped, even if they dip and cross it again later.

    `df` has one row per flood event; pandas is accepted. `threshold_inches` is
    the depth to time; events peaking below it are skipped. `top_n` is the number
    of rows returned, fastest first.

    `ts_sec_col` (str) is the list column of elapsed seconds; JSON strings are
    decoded. `ts_in_col` (str) is the list column of depths, parallel to
    `ts_sec_col`. `max_col` (str) is the precomputed event peak, used to skip
    events cheaply. `name_col`, `start_col` and `end_col` (str) are carried
    through for labeling.

    Returns a ranked frame with the crossing time in seconds and minutes, the
    average rate to threshold, and the full profile as `x_values`/`y_values` for
    plotting. The frame is empty if nothing crosses.
    """
    if not isinstance(df, pl.DataFrame):
        df = pl.from_pandas(df)

    if df.is_empty():
        return pl.DataFrame()

    # Stable key to group by after exploding.
    df = df.with_row_index("event_id")

    # Parse list columns.
    df = df.with_columns([
        pl.col(ts_sec_col).map_elements(
            lambda x: ast.literal_eval(x) if isinstance(x, str) else x,
            return_dtype=pl.List(pl.Float64),
        ).alias("sec"),

        pl.col(ts_in_col).map_elements(
            lambda x: ast.literal_eval(x) if isinstance(x, str) else x,
            return_dtype=pl.List(pl.Float64),
        ).alias("depth"),
    ])

    # Skip events that never peak above threshold, before the costly explode.
    df = df.filter(
        pl.col("sec").is_not_null()
        & pl.col("depth").is_not_null()
        & (pl.col(max_col) >= threshold_inches)
    )

    if df.is_empty():
        return pl.DataFrame()

    # Explode to one row per reading; the two lists stay aligned.
    long = (
        df.select(
            "event_id",
            name_col,
            start_col,
            end_col,
            max_col,
            "sec",
            "depth",
        )
        .explode(["sec", "depth"])
        .with_columns([
            pl.col("sec").cast(pl.Float64),
            pl.col("depth").cast(pl.Float64),
        ])
        .drop_nulls(["sec", "depth"])
    )

    # Re-anchor each event to its own start; clamp sub-zero sensor noise.
    long = (
        long
        .with_columns(
            (pl.col("sec") - pl.first("sec").over("event_id")).alias("rel_sec")
        )
        .with_columns(
            pl.when(pl.col("depth") < 0)
            .then(0.0)
            .otherwise(pl.col("depth"))
            .alias("depth")
        )
        .sort(["event_id", "rel_sec"])
    )

    # Stash the full series before collapsing, so callers can plot the curve.
    series_data = (
        long
        .group_by("event_id")
        .agg([
            pl.col("rel_sec").implode().alias("x_values"),
            pl.col("depth").implode().alias("y_values"),
        ])
    )

    # Add previous point for interpolation.
    long = long.with_columns([
        pl.col("depth").shift(1).over("event_id").alias("prev_depth"),
        pl.col("rel_sec").shift(1).over("event_id").alias("prev_sec"),
        pl.first("depth").over("event_id").alias("start_depth"),
    ])

    # Upward crossings only: below on the previous reading, at or above now.
    # An event that starts at or above the threshold has no rise to time.
    crossings = long.filter(
        (pl.col("prev_depth") < threshold_inches) &
        (pl.col("depth") >= threshold_inches) &
        (pl.col("start_depth") < threshold_inches)
    )

    # Interpolate crossing time.
    crossings = crossings.with_columns(
        (
            pl.col("prev_sec")
            + (threshold_inches - pl.col("prev_depth"))
            / (pl.col("depth") - pl.col("prev_depth"))
            * (pl.col("rel_sec") - pl.col("prev_sec"))
        ).alias("time_to_thresh_sec")
    )

    # Collapse to one row per event; `first` takes the earliest crossing.
    crossings = (
        crossings
        .group_by("event_id")
        .agg([
            pl.first("time_to_thresh_sec"),
            pl.first("start_depth"),
            pl.first(name_col).alias("name"),
            pl.first(start_col).alias("start"),
            pl.first(end_col).alias("end"),
            pl.first(max_col).alias("depth_max_inches"),
        ])
    )

    if crossings.is_empty():
        return pl.DataFrame()

    crossings = crossings.join(series_data, on="event_id", how="left")

    # Rate is the average climb from the event's opening depth, not a slope
    # at the crossing itself.
    crossings = crossings.with_columns([
        pl.lit(threshold_inches).alias("threshold_inches"),
        pl.col("time_to_thresh_sec").round(2),
        (pl.col("time_to_thresh_sec") / 60).round(2).alias("time_to_thresh_minutes"),
        (
            (threshold_inches - pl.col("start_depth"))
            / (pl.col("time_to_thresh_sec") / 60)
        ).round(2).alias("rate_to_thresh_in_per_min"),
    ])

    return (
        crossings
        .sort("time_to_thresh_sec")
        .head(top_n)
        .select([
            "name",
            "depth_max_inches",
            "start",
            "end",
            "threshold_inches",
            "time_to_thresh_sec",
            "time_to_thresh_minutes",
            "rate_to_thresh_in_per_min",
            "x_values",
            "y_values",
        ])
    )


def _select_storm_events(
    df,
    date_storm,
    time_buffer: int,
    start_col: str,
    end_col: str,
    max_col: str,
    ts_sec_col: str,
    ts_in_col: str,
    min_depth_inches: float,
):
    """Select the flood events that fall inside one storm's window.

    Shared by `storm_events` and `plot_storm_events` so the table and the
    figure always describe the same set of events.

    Returns: (events, storm_dt, window_start, window_end): events sorted by start
        time, possibly empty; the anchor date truncated to local midnight; and
        the window bounds the events were selected against.

    Raises `ValueError` if the frame is empty.
    """
    if df is None:
        raise ValueError("df is empty.")

    if not isinstance(df, pl.DataFrame):
        df = pl.from_pandas(df)

    if df.is_empty():
        raise ValueError("df is empty.")

    # --- Match storm datetime timezone to dataframe
    # Borrow the column's zone so comparisons below don't mix naive and aware.
    tz = df.schema[start_col].time_zone

    storm_dt = (
        pl.Series([date_storm])
        .str.to_datetime()
        .dt.replace_time_zone(tz)
        .item()
    ).replace(hour=0, minute=0, second=0, microsecond=0)

    # Symmetric buffer: time_buffer hours before storm start and after storm end
    # (24h window).
    window_start = storm_dt - timedelta(hours=time_buffer)
    window_end = storm_dt + timedelta(hours=24) + timedelta(hours=time_buffer)

    # --- Select events overlapping the storm window
    # Overlap, not containment: an event straddling either edge still counts.
    events = (
        df.filter(
            (pl.col(end_col) >= window_start)
            & (pl.col(start_col) <= window_end)
            & (pl.col(max_col) >= min_depth_inches)
            & pl.col(ts_sec_col).is_not_null()
            & pl.col(ts_in_col).is_not_null()
        )
        .sort(start_col)
    )

    return events, storm_dt, window_start, window_end


def storm_events(
    df,
    date_storm,
    time_buffer: int,
    storm_name: str,
    start_col: str = "flood_start_time_et",
    end_col: str = "flood_end_time_et",
    max_col: str = "max_depth_inches",
    ts_sec_col: str = "flood_profile_time_secs",
    ts_in_col: str = "flood_profile_depth_inches",
    min_depth_inches: float = 0.0,
):
    """Table the curves `plot_storm_events` draws, one row per flood event.

    Same window and depth filtering as the plot, so the rows match the curves
    on the figure. The window is what defines the storm, not any single date:
    a storm that starts at 11pm spills its flooding into the next calendar day,
    so grouping by the events' own start date would split one storm in two.
    Hurricane Ida is the clearest case -- its NYC flooding began the evening
    of 2021-09-01 and ran past midnight.

    Each row therefore carries the window it was selected by, so a count is
    reproducible from the table alone. Counting sensors means counting
    distinct sensors, not rows -- one sensor can log several events in a storm
    when its depth dips back under the flood threshold and rises again:

        table.group_by("storm_name").agg(
            pl.col("sensor_id").n_unique().alias("sensors_with_events")
        )

    `df` has one row per flood event; pandas is accepted. `date_storm` is an
    anchor date string, parsed and truncated to local midnight. It only bounds
    the window and is never reported as the date of a flood. `time_buffer` is
    the padding on each side of the 24-hour storm day, in hours. `storm_name`
    is stamped on every returned row as the grouping key.

    `start_col` is the event start, used for the window and as the sort key,
    and `end_col` is the event end, used for the window. `max_col` is the event
    peak: events whose peak is below `min_depth_inches` are dropped.
    `min_depth_inches` is an inclusive floor; the default of 0 keeps every
    event, and passing 4 keeps only floods (the repo's flood definition, see
    METHODS.md) or any other floor you can justify. `ts_sec_col` (elapsed
    seconds) and `ts_in_col` (depths) are the profile list columns; rows with
    no value in either are dropped.

    The result has `storm_name`, `window_start`, `window_end` and
    `min_depth_inches` prepended and the two profile list columns dropped.
    Every other input column, including anything the caller joined in, is
    carried through. The frame is empty if no events overlap the window.

    Counts are not comparable across storms without accounting for how many
    sensors were deployed at the time. The FloodNet network has grown since
    the first install in October 2020 (METHODS.md caveat 7), so a raw count
    across years largely measures deployment history. `window_end - window_start`
    also varies with `time_buffer`, so storms compared by count should share a
    buffer.

    Raises `ValueError` if `df` is None, or empty before window filtering.
    """
    events, _, window_start, window_end = _select_storm_events(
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

    # Drop columns we're about to (re)compute -- ts/depth because the figure
    # needs them but a table reads better without them, and the provenance
    # names in case `df` is itself a prior `storm_events()` result, so the
    # select below doesn't collide with stale values from that earlier call.
    reserved = ("storm_name", "window_start", "window_end", "min_depth_inches")
    events = events.drop(
        [c for c in (ts_sec_col, ts_in_col) + reserved if c in events.columns]
    )

    # Match the event timestamps so the bounds compare against them directly.
    # Works for a 0-row frame too: literals still broadcast against no rows.
    dt_dtype = events.schema[start_col]

    return events.select(
        pl.lit(storm_name).alias("storm_name"),
        pl.lit(window_start).cast(dt_dtype).alias("window_start"),
        pl.lit(window_end).cast(dt_dtype).alias("window_end"),
        pl.lit(float(min_depth_inches)).alias("min_depth_inches"),
        pl.all(),
    )


def build_rain_episodes(
    df,
    gap_hours: float = 6,
    depth_threshold_inches: float = 4,
    severe_threshold_inches: float = 12,
    start_col: str = "flood_start_time_et",
    end_col: str = "flood_end_time_et",
    max_col: str = "max_depth_inches",
):
    """Group flood events into rain episodes with an interevent-gap rule.

    Events are sorted by start time and walked in order. An event starts a new
    episode when it begins more than `gap_hours` after the latest end time of
    every earlier event; otherwise it joins the current episode. Comparing
    against the running maximum end time (`cum_max`), not the previous row,
    keeps a long flood at one sensor from being split by shorter floods that
    start and finish inside it.

    The 6-hour default follows the dry period commonly used to separate one
    rainstorm from the next. Note that here it is applied to flood timing
    across the whole network, not to a rainfall record, so episodes are
    inferred from flooding rather than confirmed rain events.

    `df` has one row per flood event, already filtered to the sensors to group
    (non-tidal, normally); pandas is accepted. `gap_hours` is that gap: between
    floods, not a dry period (METHODS.md caveat 4).
    `depth_threshold_inches` is the depth a sensor must reach to count as
    flooded, and `severe_threshold_inches` the depth for severe flooding.
    `start_col` is the event start and the sort key, `end_col` the event end,
    and `max_col` the event peak depth.

    Returns: (events, sensor_episodes, episodes):
        - events: the input sorted by start time, plus `latest_end_so_far`
          and `episode_id`.
        - sensor_episodes: one row per sensor per episode, with its earliest
          `start_time`, deepest `max_depth_inches`, `month_start`, and the
          `reached_4in` / `reached_12in` flags (named for the defaults).
        - episodes: one row per episode, with `episode_start`, `episode_end`,
          `sensors_4in`, `sensors_12in`, `start_date`, `end_date`, and
          `duration_hours`.

    Note that `episode_id` is a running count over the sorted record, so a data
    refresh renumbers it. Select episodes by date, not by id.
    """
    if not isinstance(df, pl.DataFrame):
        df = pl.from_pandas(df)

    events = (
        df.sort(start_col)
        # Latest end time of any earlier event.
        .with_columns(pl.col(end_col).cum_max().shift(1).alias("latest_end_so_far"))
        # Start a new episode after a gap longer than gap_hours.
        .with_columns(
            (
                (pl.col(start_col) - pl.col("latest_end_so_far"))
                > pl.duration(hours=gap_hours)
            )
            # The first event has no earlier end time, so it always starts an
            # episode.
            .fill_null(True)
            .cum_sum()
            .alias("episode_id")
        )
    )

    # One row per sensor per episode, keeping its deepest reading.
    sensor_episodes = (
        events.group_by("episode_id", "sensor_id")
        .agg(
            pl.col(start_col).min().alias("start_time"),
            pl.col(max_col).max().alias("max_depth_inches"),
        )
        .with_columns(
            pl.col("start_time").dt.truncate("1mo").dt.date().alias("month_start"),
            (pl.col("max_depth_inches") >= depth_threshold_inches).alias("reached_4in"),
            (pl.col("max_depth_inches") >= severe_threshold_inches).alias("reached_12in"),
        )
    )

    # One row per episode.
    episodes = (
        events.group_by("episode_id")
        .agg(
            pl.col(start_col).min().alias("episode_start"),
            pl.col(end_col).max().alias("episode_end"),
        )
        .join(
            sensor_episodes.group_by("episode_id").agg(
                pl.col("reached_4in").sum().alias("sensors_4in"),
                pl.col("reached_12in").sum().alias("sensors_12in"),
            ),
            on="episode_id",
        )
        .with_columns(
            pl.col("episode_start").dt.date().alias("start_date"),
            pl.col("episode_end").dt.date().alias("end_date"),
            ((pl.col("episode_end") - pl.col("episode_start")).dt.total_minutes() / 60)
            .round(1)
            .alias("duration_hours"),
        )
        .sort("episode_id")
    )

    return events, sensor_episodes, episodes


def days_deployed(
    metadata_df,
    data_cutoff,
    installed_col: str = "date_installed",
    removed_col: str = "date_removed",
):
    """Return the days each sensor was deployed, the exposure behind per-sensor rates.

    Deployment runs from installation to removal or `data_cutoff`, whichever
    comes first. Ending at the data cutoff rather than today keeps a rate from
    drifting each time the notebook is re-run, and ending at removal keeps a
    removed sensor from accruing time it wasn't watching.

    The metadata has no uptime record, so this assumes each sensor worked
    continuously while installed -- an upper bound on time actually watched.

    `metadata_df` has one row per sensor; pandas is accepted. `data_cutoff` (a
    `datetime.date`) is the date the record runs through, e.g. the end of the
    latest event in the dataset. `installed_col` is the install date or
    datetime, and `removed_col` the removal date or datetime, null while still
    deployed.

    Returns `sensor_id` and `days_deployed`. Sensors installed after the cutoff
    get zero or negative days; filter on a minimum before computing rates.
    """
    if not isinstance(metadata_df, pl.DataFrame):
        metadata_df = pl.from_pandas(metadata_df)

    cutoff = pl.lit(data_cutoff).cast(pl.Date)

    return metadata_df.select(
        "sensor_id",
        (
            pl.min_horizontal(
                pl.col(removed_col).cast(pl.Date).fill_null(cutoff), cutoff
            )
            - pl.col(installed_col).cast(pl.Date)
        )
        .dt.total_days()
        .alias("days_deployed"),
    )


def distance_km(lat1, lon1, lat2, lon2):
    """Return great-circle distance in km (haversine, spherical Earth, R = 6371 km)."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = (
        np.sin((lat2 - lat1) / 2) ** 2
        + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * 6371.0 * np.arcsin(np.sqrt(a))


def nearest_gauge(sensors, gauges, id_col="sensor_id"):
    """Return the nearest gauge to each sensor by straight-line distance.

    `sensors` has `id_col`, `latitude` and `longitude`; pandas is accepted.
    `gauges` is a list of (id, name, network or agency, latitude, longitude)
    tuples such as `RAIN_GAUGES` or `TIDE_GAUGES`.

    Straight-line distance ignores what lies between: for rain, storm
    structure; for tides, channels and inlets (ENGINEERING.md, "Rain gauge for a
    sensor" and "Tide gauge for a sensor").

    Returns `id_col`, `gauge`, `gauge_name` and `gauge_km`.
    """
    if not isinstance(sensors, pl.DataFrame):
        sensors = pl.from_pandas(sensors)
    lat = sensors["latitude"].to_numpy()[:, None]
    lon = sensors["longitude"].to_numpy()[:, None]
    g_lat = np.array([g[3] for g in gauges])[None, :]
    g_lon = np.array([g[4] for g in gauges])[None, :]
    d = distance_km(lat, lon, g_lat, g_lon)
    best = d.argmin(axis=1)
    return pl.DataFrame({
        id_col: sensors[id_col],
        "gauge": [gauges[i][0] for i in best],
        "gauge_name": [gauges[i][1] for i in best],
        "gauge_km": d[np.arange(len(best)), best].round(2),
    })


def rain_events(
    df,
    step_minutes=60,
    min_dry_hours=6,
    min_depth_in=0.1,
    durations_minutes=(60,),
):
    """Split each gauge's rainfall record into rain events.

    An event is a run of wet intervals (rain > 0) separated from the next by
    at least `min_dry_hours` without rain, the minimum interevent time used to
    separate rainstorms (Driscoll et al. 1989). Events totalling less than
    `min_depth_in` are dropped: 0.1 in is the "measurable storm event" of the
    federal stormwater sampling rule (40 CFR 122.21(g)(7)(ii)) (ENGINEERING.md,
    "Rain event").

    Missing intervals are treated as dry when splitting, so a gap in the record
    can split one storm or hide one; `intervals_missing` counts the gaps
    inside each event so they can be checked.

    `df` has `station`, `time_utc` (interval ending) and `precip_in`, at a
    regular `step_minutes`; pandas is accepted. `durations_minutes` lists the
    window lengths for peak intensity, each a multiple of the step. Peak
    intensities are maxima over windows aligned to the record's intervals
    (fixed intervals), which underestimate the true sliding maximum
    (ENGINEERING.md, "Peak intensity").

    Returns one row per event: `station`, `event_id`, `start_utc`, `end_utc`,
    `duration_h`, `depth_in`, `centroid_utc`, `intervals_missing`, and
    `peak_<d>min_in_per_hr` for each duration.
    """
    if not isinstance(df, pl.DataFrame):
        df = pl.from_pandas(df)
    step = timedelta(minutes=step_minutes)
    out = []
    for station, g in df.sort("time_utc").group_by("station", maintain_order=True):
        station = station[0]
        # Put the record on a regular grid so missing intervals are explicit.
        grid = pl.DataFrame({
            "time_utc": pl.datetime_range(
                g["time_utc"].min(), g["time_utc"].max(), step, eager=True,
                time_zone="UTC",
            )
        })
        s = grid.join(g.select("time_utc", "precip_in"), on="time_utc", how="left")
        s = s.with_columns(
            pl.col("precip_in").is_null().alias("missing"),
            pl.col("precip_in").fill_null(0.0),
        )
        for d in durations_minutes:
            k = d // step_minutes
            s = s.with_columns(
                (pl.col("precip_in").rolling_sum(window_size=k, min_samples=k)
                 * 60 / d).alias(f"peak_{d}min_in_per_hr")
            )
        wet = s.filter(pl.col("precip_in") > 0)
        if wet.height == 0:
            continue
        # A new event starts when the dry time since the last wet interval is
        # at least min_dry_hours (the gap between interval ends, minus one step).
        wet = wet.with_columns(
            (
                (pl.col("time_utc") - pl.col("time_utc").shift(1) - step)
                >= pl.duration(hours=min_dry_hours)
            ).fill_null(True).cum_sum().alias("event_id")
        )
        events = wet.group_by("event_id").agg(
            (pl.col("time_utc").min() - step).alias("start_utc"),
            pl.col("time_utc").max().alias("end_utc"),
            pl.col("precip_in").sum().alias("depth_in"),
            # Rain-weighted mean of interval midpoints.
            (
                ((pl.col("time_utc") - step / 2).dt.epoch("ms")
                 * pl.col("precip_in")).sum()
                / pl.col("precip_in").sum()
            ).cast(pl.Int64).alias("centroid_ms"),
        )
        # Peak windows may end shortly after the last wet interval, so take
        # the maxima over the event's span plus the longest window.
        spans = events.select("event_id", "start_utc", "end_utc")
        longest = timedelta(minutes=max(durations_minutes))
        peaks = (
            s.join_where(
                spans,
                pl.col("time_utc") > pl.col("start_utc"),
                pl.col("time_utc") <= pl.col("end_utc") + longest,
            )
            .group_by("event_id")
            .agg(
                *[pl.col(f"peak_{d}min_in_per_hr").max() for d in durations_minutes],
                pl.col("missing").filter(pl.col("time_utc") <= pl.col("end_utc"))
                .sum().alias("intervals_missing"),
            )
        )
        events = events.join(peaks, on="event_id").with_columns(
            pl.lit(station).alias("station"),
            pl.from_epoch("centroid_ms", time_unit="ms")
            .dt.replace_time_zone("UTC").alias("centroid_utc"),
            ((pl.col("end_utc") - pl.col("start_utc")).dt.total_minutes() / 60)
            .alias("duration_h"),
        )
        out.append(events.filter(pl.col("depth_in") >= min_depth_in))
    cols = [
        "station", "event_id", "start_utc", "end_utc", "duration_h", "depth_in",
        "centroid_utc", "intervals_missing",
        *[f"peak_{d}min_in_per_hr" for d in durations_minutes],
    ]
    return (
        pl.concat([e.select(cols) for e in out])
        .sort("station", "start_utc")
        .with_columns(pl.int_range(pl.len()).over("station").alias("event_id"))
    )


def high_waters(df, min_spacing_hours=6.2, max_gap_minutes=30):
    """Return each high water in a 6-minute water-level series.

    A high water is the highest reading in each period the water spends above
    its local mean level, taken as the centred running mean over one tidal day
    (24.84 h), which removes the tide but keeps surge. High waters less than
    `min_spacing_hours` apart are merged, keeping the higher: 6.2 h is half
    the M2 tidal period (12.42 h), the closest two high tides can be
    (ENGINEERING.md, "High water"). This is the observed maximum, not a
    curve-fitted high water like NOAA's own high/low product, so it includes
    short-period noise such as waves (a few hundredths of a foot at these
    gauges).

    The series is split wherever readings are more than `max_gap_minutes`
    apart, and peaks are found within each piece, so a gap can't produce a
    false high water; a high water at the edge of a gap may be missed. A piece
    shorter than one tidal day has no reliable mean level and is skipped, so
    its high waters are missing from the result.

    `df` has `station`, `time_utc` and `level_ft`; pandas is accepted.

    Returns `station`, `time_utc` and `level_ft` of each high water, plus
    `quality` if the input has it.
    """
    if not isinstance(df, pl.DataFrame):
        df = pl.from_pandas(df)
    # One tidal day of 6-minute readings.
    window = int(round(24.84 * 10))
    out = []
    for _, g in df.sort("time_utc").group_by("station", maintain_order=True):
        g = g.with_columns(
            (pl.col("time_utc").diff() > pl.duration(minutes=max_gap_minutes))
            .fill_null(False).cum_sum().alias("segment")
        )
        for _, seg in g.group_by("segment", maintain_order=True):
            # A segment shorter than a tidal day has no reliable mean level.
            if seg.height < window:
                continue
            seg = seg.with_columns(
                pl.col("level_ft")
                .rolling_mean(window, center=True, min_samples=window // 2)
                .alias("mean_level")
            ).with_columns(
                (pl.col("level_ft") > pl.col("mean_level")).alias("above")
            ).with_columns(
                (pl.col("above") != pl.col("above").shift(1)).fill_null(True)
                .cum_sum().alias("run")
            )
            # Highest reading of each run above the mean level.
            peaks = (
                seg.filter(pl.col("above"))
                .sort("level_ft", descending=True)
                .group_by("run").first()
                .sort("time_utc")
            )
            # Merge peaks closer than min_spacing_hours, keeping the higher.
            kept = []
            for row in peaks.iter_rows(named=True):
                if kept and (row["time_utc"] - kept[-1]["time_utc"]) < timedelta(
                    hours=min_spacing_hours
                ):
                    if row["level_ft"] > kept[-1]["level_ft"]:
                        kept[-1] = row
                else:
                    kept.append(row)
            # Drop peaks within half a spacing of the segment ends, where the
            # true high water may lie outside the segment.
            t0, t1 = seg["time_utc"].min(), seg["time_utc"].max()
            half = timedelta(hours=min_spacing_hours / 2)
            kept = [r for r in kept
                    if r["time_utc"] - t0 >= half and t1 - r["time_utc"] >= half]
            if kept:
                out.append(pl.DataFrame(kept, schema=seg.schema))
    cols = ["station", "time_utc", "level_ft"]
    if "quality" in df.columns:
        cols.append("quality")
    return pl.concat([o.select(cols) for o in out]).sort("station", "time_utc")


def window_totals(windows, series, key, start_col, end_col, step="1h",
                  value_col="precip_in"):
    """Sum a regular series over each row's time window.

    `windows` has `key` (e.g. "gauge"), `start_col` and `end_col`
    (timezone-aware UTC datetimes); `series` has `key`, `time_utc` (labelled
    by interval end, as in the rain records) and `value_col`, at the regular
    `step` (a Polars duration string). An interval counts if its end falls
    after the window's start and at or before its end.

    Each window is expanded into the interval labels it covers and joined
    exactly, which keeps memory proportional to the windows' total length
    (a join on `key` followed by a time filter would pair every window with
    every interval of its gauge).

    Returns `windows` with `total` (sum of reported values), `reported`
    (intervals with a value) and `expected` (intervals in the window), so
    `reported < expected` marks a gap in the record.
    """
    if not isinstance(windows, pl.DataFrame):
        windows = pl.from_pandas(windows)
    labels = pl.datetime_ranges(
        pl.col(start_col).dt.truncate(step).dt.offset_by(step),
        pl.col(end_col).dt.truncate(step),
        step,
        time_zone="UTC",
    )
    expanded = (
        windows.with_row_index("_row")
        .select("_row", key, labels.alias("time_utc"))
        .with_columns(pl.col("time_utc").list.len().alias("expected"))
        .explode("time_utc")
    )
    totals = (
        expanded.join(
            series.select(key, "time_utc", value_col), on=[key, "time_utc"], how="left"
        )
        .group_by("_row")
        .agg(
            pl.col(value_col).sum().alias("total"),
            pl.col(value_col).is_not_null().sum().alias("reported"),
            pl.col("expected").first(),
        )
    )
    return (
        windows.with_row_index("_row")
        .join(totals, on="_row", how="left")
        .drop("_row")
    )


def match_rain_events(floods, events, lead_hours, lag_hours):
    """Attach to each flood the rain event at its gauge that it falls in.

    A flood matches a rain event at the same `gauge` if it starts between
    `lead_hours` before the event's start and `lag_hours` after its end
    (ENGINEERING.md, "Rain–flood match"). Events at one gauge are at least 6 h
    apart, so with the project's windows a flood matches at most one.

    `floods` has `gauge` and `flood_start_time` (plus `EVENT_KEY`);
    `events` is `rain_events` output with its station renamed to `gauge`.

    Returns `floods` with `rain_event_id`, null where nothing matched.
    """
    candidates = (
        floods.select(*EVENT_KEY, "gauge")
        .join(
            events.select(
                "gauge",
                pl.col("event_id").alias("rain_event_id"),
                (pl.col("start_utc") - pl.duration(hours=lead_hours)).alias("w0"),
                (pl.col("end_utc") + pl.duration(hours=lag_hours)).alias("w1"),
            ),
            on="gauge",
        )
        .filter(pl.col("flood_start_time").is_between(pl.col("w0"), pl.col("w1")))
        .select(*EVENT_KEY, "rain_event_id")
        .unique(EVENT_KEY)
    )
    return floods.join(candidates, on=EVENT_KEY, how="left")


def check_one_minute_events(events, five_min, hourly, max_diff=0.25, min_share=0.95):
    """Mark which 5-minute rain events agree with the same gauge's hourly reports.

    The one-minute ASOS record has gaps and, at times, spurious rain, so an
    event in it is used only if (a) its total is within `max_diff` (a
    fraction) of the hourly METAR reports over the hours it spans, (b) at
    least `min_share` of its minutes were reported, and (c) none of those
    hourly reports is missing (ENGINEERING.md, "Usable one-minute event").

    A METAR hour labelled HH:00 covers (HH-2):51 to (HH-1):51. A 5-minute
    interval ending at t covers (t - 5 min, t], so the intervals inside that
    hour end from (HH-2):55 to (HH-1):50, and trunc(t + 5 min) + 1 h maps each
    to its label.

    `events` is `rain_events` output on the 5-minute record, with `station`
    renamed to `gauge`; `five_min` has `station`, `time_utc`, `precip_in` and
    `minutes_reported`; `hourly` has `station`, `time_utc` and `precip_in`.

    Returns `events` with `minutes`, `intervals`, `metar_in`, `metar_missing`
    and the boolean `usable`.
    """
    # Every 5-minute interval each event spans, joined to the record (left
    # join, so intervals with no data stay in and count as missing minutes).
    spans = (
        events.select(
            "gauge", "event_id",
            pl.datetime_ranges(
                pl.col("start_utc") + pl.duration(minutes=5), pl.col("end_utc"),
                "5m", time_zone="UTC",
            ).alias("time_utc"),
        )
        .explode("time_utc")
        .join(five_min.rename({"station": "gauge"}), on=["gauge", "time_utc"],
              how="left")
        .with_columns(
            pl.col("minutes_reported").fill_null(0),
            (pl.col("time_utc") + pl.duration(minutes=5))
            .dt.truncate("1h").dt.offset_by("1h").alias("metar_hour"),
        )
    )
    check = (
        spans.group_by("gauge", "event_id")
        .agg(pl.col("minutes_reported").sum().alias("minutes"),
             pl.len().alias("intervals"),
             pl.col("metar_hour").unique().alias("metar_hour"))
        .explode("metar_hour")
        .join(hourly.select(pl.col("station").alias("gauge"),
                            pl.col("time_utc").alias("metar_hour"),
                            pl.col("precip_in").alias("metar_in")),
              on=["gauge", "metar_hour"], how="left")
        .group_by("gauge", "event_id", "minutes", "intervals")
        .agg(pl.col("metar_in").sum(),
             pl.col("metar_in").is_null().sum().alias("metar_missing"))
    )
    return events.join(check, on=["gauge", "event_id"]).with_columns(
        (((pl.col("depth_in") / pl.col("metar_in")) - 1).abs() <= max_diff)
        .fill_null(False)
        .and_(pl.col("minutes") >= min_share * 5 * pl.col("intervals"))
        .and_(pl.col("metar_missing") == 0)
        .alias("usable")
    )


def flag_high_waters(high_waters_df, events, name, window_hours):
    """Flag each sensor's high waters that had an event within a time window.

    A high water (`sensor_id`, `hw_time`) is flagged if an event in `events`
    at the same sensor overlaps the window from `window_hours` before to
    `window_hours` after it (ENGINEERING.md, "Flooded high water"). `events` has
    `sensor_id`, `flood_start_time` and `flood_end_time`.

    Returns `high_waters_df` with a boolean column `name` (replaced if it
    already exists).
    """
    w = pl.duration(minutes=round(window_hours * 60))
    hit = (
        high_waters_df.select("sensor_id", "hw_time")
        .join(events.select("sensor_id", "flood_start_time", "flood_end_time"),
              on="sensor_id")
        .filter(
            (pl.col("flood_start_time") <= pl.col("hw_time") + w)
            & (pl.col("flood_end_time") >= pl.col("hw_time") - w)
        )
        .select("sensor_id", "hw_time")
        .unique()
        .with_columns(pl.lit(True).alias(name))
    )
    return (
        high_waters_df.drop(name, strict=False)
        .join(hit, on=["sensor_id", "hw_time"], how="left")
        .with_columns(pl.col(name).fill_null(False))
    )


def sensor_storm_pairs(sensors, rain_events, events, floods, lead_hours, lag_hours):
    """Return one row per sensor and rain event at its gauge while it was installed.

    A sensor counts as watching a rain event if it was installed on or before
    the event's first ET date and not removed before its last (ENGINEERING.md,
    "Watching a rain event"). There is no uptime record, so a sensor that was
    offline still counts (METHODS.md caveat 6).

    `sensors` (Polars DataFrame) has `sensor_id`, `gauge`, `gauge_km`,
    `date_installed` and `date_removed`. `rain_events` is `rain_events`
    output with its station renamed to `gauge`. `events` and `floods` are
    FloodNet events at these sensors (all events, and those counted as
    floods; Polars DataFrames), each with `gauge` and UTC
    `flood_start_time`/`flood_end_time`. `lead_hours` and `lag_hours` (float,
    hours) set the match window (ENGINEERING.md, "Rain–flood match").

    Returns the pairs with `flood` and `any_event` (the sensor had a matching
    flood, or any matching event), `storm_date` (the rain event's first ET
    date) and `within_record` (the rain event starts between the sensor's
    first and last recorded event).
    """
    storm_start_et = pl.col("start_utc").dt.convert_time_zone(NYC_TZ).dt.date()
    storm_end_et = pl.col("end_utc").dt.convert_time_zone(NYC_TZ).dt.date()
    first_last = events.group_by("sensor_id").agg(
        pl.col("flood_start_time").min().alias("first_event"),
        pl.col("flood_end_time").max().alias("last_event"),
    )
    # One row per sensor and rain event at its gauge while it was installed.
    pairs = (
        sensors.select(
            "sensor_id", "gauge", "gauge_km", "date_installed", "date_removed"
        )
        .join(rain_events, on="gauge")
        .filter(
            (pl.col("date_installed").cast(pl.Date) <= storm_start_et)
            & (pl.col("date_removed").is_null()
               | (pl.col("date_removed").cast(pl.Date) >= storm_end_et))
        )
        .join(first_last, on="sensor_id", how="left")
        .with_columns(
            pl.col("start_utc").is_between(pl.col("first_event"), pl.col("last_event"))
            .fill_null(False).alias("within_record"),
            storm_start_et.alias("storm_date"),
        )
    )

    # Mark the pairs with a matching flood or event (left joins: at most one
    # row per sensor and rain event, as the matches are made unique).
    for df, name in [(floods, "flood"), (events, "any_event")]:
        hit = (
            match_rain_events(df, rain_events, lead_hours, lag_hours)
            .drop_nulls("rain_event_id")
            .select("sensor_id", pl.col("rain_event_id").alias("event_id"))
            .unique()
            .with_columns(pl.lit(True).alias(name))
        )
        pairs = pairs.join(hit, on=["sensor_id", "event_id"], how="left")
    return pairs.with_columns(pl.col("flood", "any_event").fill_null(False))


def tide_peak_offsets(floods, sensors, high_waters_df, max_hours):
    """Return, per tidal sensor, how its flood peaks fall relative to gauge high water.

    Each flood's peak (`peak_time`, UTC) is paired with the nearest high water
    at the sensor's tide gauge, if one is within `max_hours` (float). The
    offset is peak minus high water, in hours; a consistent offset means the
    gauge tracks the site (ENGINEERING.md, "Gauge tracks site").

    `floods` has `sensor_id` and `peak_time`; `sensors` has `sensor_id`,
    `sensor_name`, `tide_gauge` and `tide_gauge_km`; `high_waters_df` is
    `high_waters` output (`station`, `time_utc`, `level_ft`).

    Returns one row per sensor with `floods` (floods paired with a high
    water), `median_offset_h` and `iqr_h` (the spread of the middle half of
    the offsets).
    """
    hw = high_waters_df.rename(
        {"station": "tide_gauge", "time_utc": "hw_time", "level_ft": "hw_level"}
    ).sort("hw_time")
    offsets = (
        floods.join(
            sensors.select("sensor_id", "sensor_name", "tide_gauge", "tide_gauge_km"),
            on="sensor_id",
        )
        .sort("peak_time")
        # Both sides are sorted by time; Polars can't verify that within each gauge.
        .join_asof(hw, left_on="peak_time", right_on="hw_time", by="tide_gauge",
                   strategy="nearest", tolerance=timedelta(hours=max_hours),
                   check_sortedness=False)
        .with_columns(
            ((pl.col("peak_time") - pl.col("hw_time")).dt.total_minutes() / 60)
            .alias("offset_h")
        )
    )
    return (
        offsets.drop_nulls("offset_h")
        .group_by("sensor_id", "sensor_name", "tide_gauge", "tide_gauge_km")
        .agg(
            pl.len().alias("floods"),
            pl.col("offset_h").median().round(2).alias("median_offset_h"),
            (pl.col("offset_h").quantile(0.75) - pl.col("offset_h").quantile(0.25))
            .round(2).alias("iqr_h"),
        )
    )


def site_high_waters(sensors, high_waters_df, floods, events, rain_hourly,
                     match_hours, dry_before_hours, wet_in):
    """Return each tidal sensor's high waters, marked flooded, wet or dry.

    One row per sensor and high water at its tide gauge from its install date
    through its removal date (ET calendar dates, as in ENGINEERING.md, "Watching a
    rain event"). `flood` and `any_water` say whether a flood in `floods` or
    any event in `events` at the sensor overlapped the window `match_hours`
    either side (ENGINEERING.md, "Flooded high water"). `dry` is True only if the
    sensor's rain gauge reported every hour from `dry_before_hours` before to
    `match_hours` after the high water and recorded less than `wet_in` inches
    (ENGINEERING.md, "Dry high water").

    `sensors` has `sensor_id`, `sensor_name`, `tide_gauge`, `rain_gauge`,
    `date_installed` and `date_removed`; `high_waters_df` is `high_waters`
    output; `rain_hourly` is notebook 10's cleaned hourly record (`station`,
    `time_utc`, `precip_in`, labelled by the hour's end); all are Polars
    DataFrames. `match_hours` and `dry_before_hours` are floats in hours and
    `wet_in` a float in inches.

    Returns columns `sensor_id`, `sensor_name`, `tide_gauge`, `rain_gauge`,
    `date_installed`, `date_removed`, `hw_time`, `hw_level`, `quality`,
    `flood`, `any_water` and `dry`.
    """
    hw = high_waters_df.rename(
        {"station": "tide_gauge", "time_utc": "hw_time", "level_ft": "hw_level"}
    ).sort("hw_time")
    hw_date_et = pl.col("hw_time").dt.convert_time_zone(NYC_TZ).dt.date()
    site_hw = (
        sensors.select("sensor_id", "sensor_name", "tide_gauge", "rain_gauge",
                       "date_installed", "date_removed")
        .join(hw, on="tide_gauge")
        .filter((hw_date_et >= pl.col("date_installed").cast(pl.Date))
                & (pl.col("date_removed").is_null()
                   | (hw_date_et <= pl.col("date_removed").cast(pl.Date))))
    )
    site_hw = flag_high_waters(site_hw, floods, "flood", match_hours)
    site_hw = flag_high_waters(site_hw, events, "any_water", match_hours)

    # Rain from `dry_before_hours` before to `match_hours` after, up to the
    # hour holding that time (hourly totals are labelled by the hour's end).
    rain = window_totals(
        site_hw.select(
            "sensor_id", "hw_time", pl.col("rain_gauge").alias("gauge"),
            (pl.col("hw_time") - pl.duration(hours=dry_before_hours)).alias("r0"),
            (pl.col("hw_time") + pl.duration(minutes=round(match_hours * 60) + 60))
            .alias("r1"),
        ),
        rain_hourly.rename({"station": "gauge"}), "gauge", "r0", "r1",
    )
    return site_hw.join(
        rain.select(
            "sensor_id", "hw_time",
            (pl.col("total").fill_null(0) < wet_in)
            .and_(pl.col("reported") == pl.col("expected")).alias("dry"),
        ),
        on=["sensor_id", "hw_time"],
    )


def minor_flood_thresholds(high_waters_df, low_waters_df, noaa_datums):
    """Return NOAA's minor high-tide-flooding threshold at each tide gauge.

    The threshold is 0.04 x great diurnal range + 0.50 m above mean higher
    high water (MHHW) (Sweet et al. 2018; ENGINEERING.md, "NOAA minor flood
    threshold"). Where `noaa_datums` has the gauge (NOAA's published 1983-2001
    datums: `station`, `mhhw_noaa`, `gt_noaa`, feet NAVD88) it gives NOAA's own
    value, `noaa_published`. Every gauge also gets `formula_2020_26`, the same
    formula on its own record: MHHW is the mean of each ET day's highest high
    water, the great diurnal range MHHW minus the mean of each day's lowest
    low water. That version sits higher by the sea-level rise since the epoch.

    Returns one row per gauge with `mhhw_obs`, `mllw_obs`, `gt_obs`, the NOAA
    columns, `noaa_published`, `formula_2020_26`, `threshold_ft` (NOAA's where
    it exists, else the formula) and `threshold_source`, all in feet NAVD88.
    """
    ft_per_m = 3.28084

    def daily_extreme(df, agg):
        """Return the mean of each ET day's highest (or lowest) water per gauge."""
        day = pl.col("time_utc").dt.convert_time_zone(NYC_TZ).dt.date()
        return (df.with_columns(day.alias("d")).group_by("station", "d").agg(agg)
                .group_by("station").agg(pl.col("level_ft").mean()))

    obs = (
        daily_extreme(high_waters_df, pl.col("level_ft").max())
        .rename({"level_ft": "mhhw_obs"})
        .join(daily_extreme(low_waters_df, pl.col("level_ft").min())
              .rename({"level_ft": "mllw_obs"}), on="station")
        .with_columns((pl.col("mhhw_obs") - pl.col("mllw_obs")).alias("gt_obs"))
    )
    return (
        obs.join(noaa_datums, on="station", how="left")
        .with_columns(
            (pl.col("mhhw_noaa") + 0.04 * pl.col("gt_noaa") + 0.50 * ft_per_m)
            .alias("noaa_published"),
            (pl.col("mhhw_obs") + 0.04 * pl.col("gt_obs") + 0.50 * ft_per_m)
            .alias("formula_2020_26"),
        )
        .with_columns(
            pl.coalesce("noaa_published", "formula_2020_26").alias("threshold_ft"),
            pl.when(pl.col("noaa_published").is_not_null())
            .then(pl.lit("NOAA (from its published datums)"))
            .otherwise(pl.lit("formula on 2020-26 record"))
            .alias("threshold_source"),
        )
        .sort("station")
    )


def flood_level(levels, flooded, times, n_boot=1000, seed=42):
    """Estimate the water level at which flooding becomes more likely than not.

    Fits a logistic regression of `flooded` (bool array) on `levels` (gauge
    high-water levels, ft) and returns the level where the fitted chance is
    50 % (-intercept / slope; ENGINEERING.md, "Street flood level").

    The interval comes from a block bootstrap: high waters are grouped into
    lunar months (from `times`, an array of UTC datetimes) and whole months
    are resampled, because successive tides, and tides inside one long
    event, are not independent. A resample in which some level separates
    flooded from dry tides perfectly has no finite fit; those, together with
    the rare resample whose fit fails or slopes the wrong way, are counted
    and reported as `separated_share`, not silently dropped, since they are
    mostly the steepest cases and leaving them out narrows the interval.

    Returns a dict: `level`, `low`, `high` (2.5 and 97.5 percentiles of the
    fitted resamples), `separated_share`, `n` (high waters) and `k` (flooded).
    """
    import warnings

    import statsmodels.api as sm
    from statsmodels.tools.sm_exceptions import (
        ConvergenceWarning,
        PerfectSeparationWarning,
    )

    x = np.asarray(levels, dtype=float)
    y = np.asarray(flooded, dtype=int)

    def fit(xx, yy):
        """Return the 50 % level, or None when the fit separates or fails."""
        if yy.sum() == 0 or yy.sum() == len(yy):
            return None
        try:
            # Separation makes statsmodels overflow exp(); those warnings are
            # expected, and separation is detected and returned as None.
            with warnings.catch_warnings(), np.errstate(over="ignore", divide="ignore"):
                warnings.simplefilter("error", PerfectSeparationWarning)
                warnings.simplefilter("ignore", ConvergenceWarning)
                warnings.simplefilter("ignore", RuntimeWarning)
                model = sm.Logit(yy, sm.add_constant(xx))
                b0, b1 = model.fit(disp=0, maxiter=100).params
        except Exception:
            return None
        return -b0 / b1 if b1 > 0 else None

    level = fit(x, y)
    epoch_s = NEW_MOON_EPOCH.timestamp()
    t = np.array([ti.timestamp() for ti in times])
    block = np.floor((t - epoch_s) / (SYNODIC_DAYS * 86400)).astype(int)
    blocks = np.unique(block)
    members = {b: np.flatnonzero(block == b) for b in blocks}
    rng = np.random.default_rng(seed)
    boots, separated = [], 0
    for _ in range(n_boot):
        idx = np.concatenate([members[b] for b in rng.choice(blocks, len(blocks))])
        value = fit(x[idx], y[idx])
        if value is None:
            separated += 1
        else:
            boots.append(value)
    # No interval when the bootstrap is skipped (n_boot=0) or most resamples separate.
    enough = n_boot > 0 and len(boots) >= n_boot / 2
    low, high = np.percentile(boots, [2.5, 97.5]) if enough else (np.nan, np.nan)
    return {
        "level": np.nan if level is None else level,
        "low": low, "high": high,
        "separated_share": separated / n_boot if n_boot else np.nan,
        "n": len(y), "k": int(y.sum()),
    }


def wilson_interval(k, n, z=1.96):
    """Return the Wilson (1927) score interval for k successes in n trials.

    Returns (low, high) as floats, or (nan, nan) when `n` is 0. `k` and `n`
    may be numpy arrays.
    """
    k = np.asarray(k, dtype=float)
    n = np.asarray(n, dtype=float)
    with np.errstate(invalid="ignore", divide="ignore"):
        p = k / n
        centre = (p + z**2 / (2 * n)) / (1 + z**2 / n)
        half = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / (1 + z**2 / n)
    return centre - half, centre + half


def toy_street(rain_in_hr, area_acres=TOY_STREET["area_acres"],
               runoff_share=TOY_STREET["runoff_share"],
               inlet_cfs=TOY_STREET["inlet_cfs"], pond_ft2=TOY_STREET["pond_ft2"],
               step_s=60, sewer_ft3=None, outfall_cfs=None, sewer_start_share=0.0):
    """Run the invented street's water balance, one time step at a time.

    A synthetic teaching model (ENGINEERING.md, "Toy street"), not a model of any
    real street. Runoff (`runoff_share` x rain x `area_acres`) arrives the
    moment rain falls; an inlet takes it up to `inlet_cfs` (ft³/s); what it
    can't take is stored in a flat-bottomed low spot of `pond_ft2` (ft²).
    `rain_in_hr` (array-like of float) is the rain intensity in each step of
    `step_s` seconds (int), in in/hr; the other parameters are floats.

    With `sewer_ft3` (float, ft³) and `outfall_cfs` (float, ft³/s) given, the
    inlet drains into a sewer that holds `sewer_ft3` and empties at up to
    `outfall_cfs`; it starts `sewer_start_share` full (float, 0 to 1). The
    inlet then takes no more than the sewer has room for. `outfall_cfs` can
    also be an array with one rate per step, e.g. zeros while high water holds
    the outfall shut (notebook 18). Without them the sewer is left out, as in
    notebook 11. Raises `ValueError` if only one of
    the two is given, if `sewer_start_share` is outside 0 to 1, or if it is
    set without a sewer.

    Returns a tuple of numpy arrays: inflow and inlet flow (ft³/s) during each
    step, and the water stored on the street (ft³), its depth in the low spot
    (in) and the water in the sewer (ft³, zeros without a sewer) at the end of
    each step.
    """
    if (sewer_ft3 is None) != (outfall_cfs is None):
        raise ValueError("Give both sewer_ft3 and outfall_cfs, or neither.")
    if not 0 <= sewer_start_share <= 1:
        raise ValueError("sewer_start_share must be between 0 and 1.")
    if sewer_ft3 is None and sewer_start_share:
        raise ValueError("sewer_start_share needs a sewer (sewer_ft3 and outfall_cfs).")
    rain = np.asarray(rain_in_hr, dtype=float)
    q_in = runoff_share * rain * area_acres * CFS_PER_ACRE_IN_HR
    q_out, volume, sewer = np.zeros_like(q_in), np.zeros_like(q_in), np.zeros_like(q_in)
    stored = 0.0
    in_sewer = sewer_start_share * sewer_ft3 if sewer_ft3 is not None else 0.0
    if sewer_ft3 is not None:
        outfall = np.broadcast_to(np.asarray(outfall_cfs, dtype=float), rain.shape)
    for k, inflow in enumerate(q_in):
        # The inlet takes up to its capacity, but no more than the water that is there.
        q_out[k] = min(inlet_cfs, stored / step_s + inflow)
        if sewer_ft3 is not None:
            # Nor more than the sewer has room for, counting what it empties
            # this step.
            room_cfs = (sewer_ft3 - in_sewer) / step_s + outfall[k]
            q_out[k] = min(q_out[k], room_cfs)
            emptied = min(outfall[k], in_sewer / step_s + q_out[k])
            in_sewer = in_sewer + (q_out[k] - emptied) * step_s
            in_sewer = min(max(in_sewer, 0.0), sewer_ft3)  # no rounding past the ends
        # The street's store can't round below empty.
        stored = max(stored + (inflow - q_out[k]) * step_s, 0.0)
        volume[k] = stored
        sewer[k] = in_sewer
    return q_in, q_out, volume, volume / pond_ft2 * 12, sewer


def triangle_storm(total_in, duration_min, length_min=180):
    """Return a one-minute rain series (in/hr) for a storm that rises and falls evenly.

    A synthetic storm for the toy street (ENGINEERING.md, "Toy street"):
    `total_in` (float) inches over `duration_min` (int) minutes, peaking
    halfway, in a series `length_min` (int) minutes long. Raises `ValueError`
    if the storm doesn't fit in the series.
    """
    if duration_min > length_min:
        raise ValueError("duration_min must not exceed length_min.")
    t = np.arange(length_min)
    peak_in_hr = 2 * total_in / (duration_min / 60)
    return np.interp(t, [0, duration_min / 2, duration_min], [0, peak_in_hr, 0],
                     right=0)


# --- Terrain


def fill_depressions(
    heights,
    passable,
    outlets=None,
    outlet_level=None,
    epsilon=False,
    block_wall_diagonals=False,
):
    """Return `heights` with every dip filled flat to its spill level.

    `heights` (a 2-D float64 array) is the ground; squares where `passable` (a
    boolean array of the same shape) is False (buildings) are walls. Water
    leaves across the map's edge and, if given, at the cells where `outlets` (a
    boolean array) is True. Those enter at `outlet_level` (a float or an array;
    default their own height) and are never filled, so a dip given as an outlet
    at its full level drains everything that reaches it (ENGINEERING.md, "Pour point
    (dip)"). Priority flood (Barnes et al. 2014): grow inward from the outlets,
    always from the lowest square reached so far.

    With `epsilon`, each newly reached square is raised at least to the next
    representable number above the square it was reached from, so filled flats
    still slope gently toward their outlet and every square drains
    (Priority-Flood+ε). With `block_wall_diagonals`, water can't step diagonally
    between two walls that meet at a corner (ENGINEERING.md, "Terrain
    conditioning"). Both default to off, which is notebook 15's fill.

    Squares water from an outlet can't reach (walled in by buildings) keep their own
    heights.
    """
    # Fail loudly: a missing height would break the queue's ordering silently.
    if np.isnan(heights[passable]).any():
        raise ValueError("Open squares have no height (NaN): make them walls.")
    filled = heights.copy()
    done = ~passable
    queue = []
    n_rows, n_cols = heights.shape

    # Extra outlets enter at their own level and are never filled; first, so an
    # outlet on the edge enters at its level too.
    if outlets is not None:
        levels = np.broadcast_to(
            heights if outlet_level is None else outlet_level, heights.shape
        )
        for r, c in zip(*np.nonzero(outlets & passable)):
            filled[r, c] = levels[r, c]
            heapq.heappush(queue, (filled[r, c], r, c))
            done[r, c] = True

    # The map's edge: water leaves across it at the ground's own height.
    for r, c in zip(*np.nonzero(passable)):
        if (r in (0, n_rows - 1) or c in (0, n_cols - 1)) and not done[r, c]:
            heapq.heappush(queue, (heights[r, c], r, c))
            done[r, c] = True

    while queue:
        level, r, c = heapq.heappop(queue)
        floor = np.nextafter(level, np.inf) if epsilon else level
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                nr, nc = r + dr, c + dc
                if 0 <= nr < n_rows and 0 <= nc < n_cols and not done[nr, nc]:
                    # A diagonal step between two walls would slip through a
                    # corner where buildings meet.
                    if (
                        block_wall_diagonals
                        and dr
                        and dc
                        and not passable[nr, c]
                        and not passable[r, nc]
                    ):
                        continue
                    done[nr, nc] = True
                    filled[nr, nc] = max(heights[nr, nc], floor)
                    heapq.heappush(queue, (filled[nr, nc], nr, nc))
    return filled


def _shifted(a, dr, dc, fill):
    """Return `a` moved so that each cell holds its neighbour's value at (dr, dc)."""
    out = np.full(a.shape, fill, dtype=a.dtype)
    n_rows, n_cols = a.shape
    src = (
        slice(max(dr, 0), n_rows + min(dr, 0)),
        slice(max(dc, 0), n_cols + min(dc, 0)),
    )
    dst = (
        slice(max(-dr, 0), n_rows + min(-dr, 0)),
        slice(max(-dc, 0), n_cols + min(-dc, 0)),
    )
    out[dst] = a[src]
    return out


def flow_directions(surface, passable, terminal, block_wall_diagonals=True):
    """Return each cell's downhill neighbour, as a flat index into `surface`.

    The D8 rule (ENGINEERING.md, "Flow direction"): each cell drains to the open
    neighbour with the steepest descent, the drop divided by the distance. Cells
    where `passable` (a boolean array) is False are walls and never receive water.
    With `block_wall_diagonals`, no diagonal step passes between two walls meeting
    at a corner. Cells where `terminal` (a boolean array) is True, such as outlets
    and walls, and cells with no lower neighbour point to themselves.
    """
    n_cols = surface.shape[1]
    index = np.arange(surface.size).reshape(surface.shape)
    best_drop = np.zeros(surface.shape)
    receiver = index.copy()
    neighbours = [(dr, dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if dr or dc]
    for dr, dc in neighbours:
        target_open = _shifted(passable, dr, dc, False)
        if dr and dc and block_wall_diagonals:
            target_open &= _shifted(passable, dr, 0, False) | _shifted(
                passable, 0, dc, False
            )
        drop = (surface - _shifted(surface, dr, dc, np.inf)) / np.hypot(dr, dc)
        steeper = target_open & (drop > best_drop)
        best_drop = np.where(steeper, drop, best_drop)
        receiver = np.where(steeper, index + dr * n_cols + dc, receiver)
    return np.where(terminal, index, receiver).ravel()


def route_water(
    heights, passable, outlets, outlet_level, fill=True, block_wall_diagonals=True
):
    """Prepare the ground and trace where each cell's water goes.

    `heights` (a 2-D float64 array) is the ground and `passable` (a boolean array of
    the same shape) is False at walls. Water leaves at the map's edge and at
    `outlets` (a boolean array), which enter at `outlet_level` (an array). With
    `fill`, every other dip is filled so each cell drains; without it, dips keep
    their own water (ENGINEERING.md, "Terrain conditioning").

    Returns a dict: the prepared `surface`; each cell's `receiver`, its downhill
    neighbour (see `flow_directions`); and `end`, the cell where its path stops.
    """
    if fill:
        surface = fill_depressions(
            heights,
            passable,
            outlets=outlets,
            outlet_level=outlet_level,
            epsilon=True,
            block_wall_diagonals=block_wall_diagonals,
        )
    else:
        surface = np.where(outlets, outlet_level, heights)
    receiver = flow_directions(
        surface, passable, outlets | ~passable, block_wall_diagonals
    )

    # Follow every path to its end, doubling the stride each time.
    end = receiver.copy()
    while not np.array_equal(end[end], end):
        end = end[end]
    return {"surface": surface, "receiver": receiver, "end": end}


def _downhill_order(surface):
    """Return flat cell indices from lowest to highest.

    Every flow direction goes strictly downhill, so in this order a cell's downhill
    neighbour always comes first.
    """
    return np.argsort(surface, axis=None, kind="stable").tolist()


def contributing_area(routed, pour, passable):
    """Return the open cells whose flow paths end in `pour`, itself included.

    `routed` comes from `route_water`, where `pour` (a boolean array) was an outlet
    (ENGINEERING.md, "Contributing area (terrain)").
    """
    return pour.ravel()[routed["end"]].reshape(pour.shape) & passable


def flow_accumulation(routed, cell_area):
    """Return the area draining through each cell, itself included.

    `routed` comes from `route_water`; `cell_area` (a float) sets the unit.
    """
    surface, to = routed["surface"], routed["receiver"].tolist()
    total = np.full(surface.size, float(cell_area)).tolist()
    for i in reversed(_downhill_order(surface)):
        if to[i] != i:
            total[to[i]] += total[i]
    return np.array(total).reshape(surface.shape)


def flows_through(routed, cells):
    """Return which cells' flow paths pass through `cells`, themselves included.

    `routed` comes from `route_water`; `cells` is a boolean array.
    """
    hit, to = cells.ravel().tolist(), routed["receiver"].tolist()
    for i in _downhill_order(routed["surface"]):
        if not hit[i] and hit[to[i]]:
            hit[i] = True
    return np.array(hit).reshape(cells.shape)


def flow_path_length(routed, cell_ft):
    """Return the distance (ft) along the flow path from each cell to its end.

    `routed` comes from `route_water`; `cell_ft` (a float) is the cell size.
    """
    surface, to = routed["surface"], routed["receiver"].tolist()
    n_cols = surface.shape[1]
    length = np.zeros(surface.size).tolist()
    for i in _downhill_order(surface):
        j = to[i]
        if j != i:
            diagonal = abs(j - i) not in (1, n_cols)
            length[i] = length[j] + cell_ft * (np.sqrt(2) if diagonal else 1)
    return np.array(length).reshape(surface.shape)


def flow_path(routed, start):
    """Return the rows and columns of the flow path from `start`, a (row, col)."""
    shape = routed["surface"].shape
    path = [np.ravel_multi_index(start, shape)]
    while routed["receiver"][path[-1]] != path[-1]:
        path.append(routed["receiver"][path[-1]])
    return np.unravel_index(path, shape)


def grate_inflow(depth_in):
    """Return the most one clean DEP grate takes (ft³/s) in a low spot.

    `depth_in` (array-like) is the water's depth over the grate, in inches. Shallow
    water falls over the grate's three open edges like a weir; deep water pushes
    through its slots like an orifice; the smaller of the two limits
    (ENGINEERING.md, "Sag inlet capacity").
    """
    edge_ft = (47.75 + 2 * 25.75) / 12
    slots_ft2 = 64 * ((4.5 - 0.75) * 1.5 + np.pi * 0.75**2 / 2) / 144
    depth_ft = np.clip(depth_in, 0, None) / 12
    weir = 0.37 * np.sqrt(64.4) * edge_ft * depth_ft**1.5
    orifice = 0.67 * slots_ft2 * np.sqrt(64.4 * depth_ft)
    return np.minimum(weir, orifice)


def radar_rain_rates(radar_df):
    """Return 15-minute rain rates from `load_radar_rain`'s two products.

    Each hour's total is NOAA's corrected one (`hourly_in`), split between its quarter
    hours as the radar alone saw them (`radar_in`) (ENGINEERING.md, "Radar rain").
    Where the radar saw nothing or missed a quarter hour, the total is spread evenly;
    where the corrected total is missing, the radar stands alone.

    Returns `start_utc` and `rain_in_hr`, which is null where both are missing.
    """
    hour = pl.col("start_utc").dt.truncate("1h")
    seen = pl.col("radar_in").sum().over(hour)
    whole = (pl.col("radar_in").count().over(hour) == 4) & (seen > 0)
    share = pl.when(whole).then(pl.col("radar_in") / seen).otherwise(0.25)
    rain_in = pl.coalesce(pl.col("hourly_in") * share, pl.col("radar_in"))
    return radar_df.sort("start_utc").select("start_utc", rain_in_hr=rain_in * 4)


def fill_swmm(template, rain_df, start_utc, end_utc, tide_df=None, **settings):
    """Fill in a SWMM input file's blanks and return its text.

    `template` (str) is a SWMM input file with a `$name` wherever a value goes.
    Each entry of `settings` fills the blank of the same name; a list of number
    pairs, such as a storage curve, is written out one pair a line. The run's dates
    fill `$start_date`, `$start_time`, `$end_date` and `$end_time`, and `rain_df`
    fills `$rain`. It needs `start_utc`, when each rain interval begins, and
    `rain_in_hr`, and it becomes a time series called RAIN. `tide_df`, if given,
    fills `$tide` with a series called TIDE. It needs `time_utc` and `level_ft`, and
    is written from an hour before the run to an hour after.

    Every time is UTC, so clock changes can't shift a storm. Raises `KeyError` if
    a blank has no value.
    """
    clock = "%m/%d/%Y %H:%M:%S"
    rain_df = rain_df.filter(
        pl.col("start_utc") >= start_utc, pl.col("start_utc") < end_utc
    )
    blanks = {
        "rain": "\n".join(
            f"RAIN {time:{clock}} {rain}"
            for time, rain in rain_df.select("start_utc", "rain_in_hr").iter_rows()
        )
    }
    if tide_df is not None:
        hour = timedelta(hours=1)
        near = pl.col("time_utc").is_between(start_utc - hour, end_utc + hour)
        levels = tide_df.filter(near).select("time_utc", "level_ft")
        blanks["tide"] = "\n".join(
            f"TIDE {time:{clock}} {level}" for time, level in levels.iter_rows()
        )
    for name, time in [("start", start_utc), ("end", end_utc)]:
        blanks[f"{name}_date"], blanks[f"{name}_time"] = f"{time:{clock}}".split()
    for name, value in settings.items():
        if isinstance(value, (list, tuple)):
            # One pair a line, each starting with the curve's name: SWMM ignores
            # whatever follows the 40th word on a line, without a warning.
            curve = re.search(rf"^(\S+) .*\${name}\b", template, re.MULTILINE)
            pairs = [f"{x:.6g} {y:.6g}" for x, y in value]
            value = f"\n{curve[1] if curve else ''} ".join(pairs)
        blanks[name] = value
    return Template(template).substitute(blanks)


def corner_settings(settings):
    """Return a corner model's settings plus the blanks that follow from them.

    `settings` (dict) holds notebook 19's parameters. The street's area is cut to the
    share whose rain reaches the sewer, and its width is that area over the path to a
    gutter. The pipe runs from `pipe_depth_ft` below the low spot, at its slope, to
    the outfall.
    """
    sewer_acres = settings["street_acres"] * settings["reaches_sewer"]
    top_end = settings["low_spot_ft"] - settings["pipe_depth_ft"]
    drop = settings["pipe_length_ft"] * settings["pipe_slope"]
    return settings | {
        "sewer_acres": sewer_acres,
        "width_ft": sewer_acres * 43_560 / settings["flow_path_ft"],
        "pipe_ft": settings["pipe_in"] / 12,
        "pipe_top_end_ft": top_end,
        "pipe_low_end_ft": top_end - drop,
    }


def run_swmm(inp_text, nodes=(), links=()):
    """Run EPA's SWMM on an input file's text and return minute-by-minute results.

    `inp_text` (str) is a complete SWMM input file in US units, such as `fill_swmm`
    returns, with its times in UTC. `nodes` and `links` (lists of str) name the
    parts to record. The files SWMM needs go in a temporary folder and are deleted.
    Needs pyswmm.

    Returns a tuple: a Polars DataFrame with `time_utc`, the water depth in each
    node (`<name>_ft`) and the flow in each link (`<name>_cfs`); and a dict with
    the share of water SWMM lost or gained in its sums, in percent, for `runoff`
    and `routing`. Far from zero means the results can't be trusted. `routing` also
    counts sea water that stood in a pipe at the start, so with a tide use
    `unaccounted`: the runoff that neither left nor flooded out, which is meaningful
    only if the model has drained by the end.
    """
    from pyswmm import Links, Nodes, Simulation, SystemStats

    rows = []
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "model.inp"
        path.write_text(inp_text)
        with Simulation(str(path)) as sim:
            node_list = [Nodes(sim)[name] for name in nodes]
            link_list = [Links(sim)[name] for name in links]
            sim.step_advance(60)
            for _ in sim:
                time = sim.current_time.replace(tzinfo=timezone.utc)
                depths = [node.depth for node in node_list]
                rows.append([time, *depths, *(link.flow for link in link_list)])
            water = SystemStats(sim).routing_stats
            sim.report()
        report = path.with_suffix(".rpt").read_text(errors="replace")
    found = re.findall(r"Continuity Error \(%\) \.+\s+(\S+)", report)
    errors = dict(zip(("runoff", "routing"), map(float, found), strict=True))
    entered, left = water["wet_weather_inflow"], water["outflow"] + water["flooding"]
    errors["unaccounted"] = 100 * (entered - left) / entered if entered else 0.0
    schema = {"time_utc": pl.Datetime("us", "UTC")}
    schema |= {f"{name}_ft": pl.Float64 for name in nodes}
    schema |= {f"{name}_cfs": pl.Float64 for name in links}
    return pl.DataFrame(rows, schema=schema, orient="row"), errors
