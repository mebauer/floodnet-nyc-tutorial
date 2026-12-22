"""FloodNet flood-event analysis, plotting, and NYC Open Data I/O.

This module is organized into sections that map cleanly onto a future package
split, so breaking it apart later is mostly a matter of moving each section
into its own module:

    Constants   ->  constants.py   (COLORBLIND_PALETTE, NYC_TZ, EVENT_KEY,
                                    RAIN_GAUGES, TIDE_GAUGES)
    Data I/O    ->  data.py        (download_*, dataset_*, update_event_log,
                                    latest_new_events, previous_cutoff,
                                    load_tide_products, load_noaa_reference,
                                    fetch_example, fetch_dem_window,
                                    fetch_open_data_box,
                                    fetch_land_cover_area)
    Analysis    ->  analysis.py    (to_local_time, time_to_threshold,
                                    storm_events, build_rain_episodes,
                                    days_deployed, distance_km, nearest_gauge,
                                    rain_events, high_waters, window_totals,
                                    match_rain_events, check_one_minute_events,
                                    flag_high_waters, sensor_storm_pairs,
                                    tide_peak_offsets, site_high_waters,
                                    minor_flood_thresholds, flood_level,
                                    wilson_interval, fill_depressions,
                                    flow_directions, route_water,
                                    contributing_area, flow_accumulation,
                                    flows_through, flow_path_length, flow_path)
    Plotting    ->  plotting.py    (plot_*)

Note that `plot_ranked_sensors` operates on geopandas `GeoDataFrame` objects
that the caller passes in. geopandas is intentionally NOT imported here, so the
module still imports in environments where geopandas is not installed.
"""

import ast
import heapq
import io
import json
import math
import os
import shutil
import tempfile
import time
import zipfile
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.patheffects as patheffects
import matplotlib.pyplot as plt
import numpy as np
import polars as pl
import requests


# ===========================================================================
# Constants
# ===========================================================================

# Colorblind-friendly palette (Paul Tol's bright scheme)
COLORBLIND_PALETTE = [
    "#4477AA",  # blue
    "#EE6677",  # red
    "#228833",  # green
    "#CCBB44",  # yellow
    "#66CCEE",  # cyan
    "#AA3377",  # purple
    "#BBBBBB",  # grey
    "#EE9944",  # orange
]

# Local time zone for analysis and display. Handles the EST/EDT switch, so
# label it "ET", never "EST".
NYC_TZ = "America/New_York"

# Flood events have no ID column; these columns together identify an event.
EVENT_KEY = ["sensor_id", "flood_start_time"]

# Mean synodic month and new-moon epoch (METHODS.md, "Moon phase"), used to
# group high waters into lunar months for the block bootstrap.
SYNODIC_DAYS = 29.530589
NEW_MOON_EPOCH = datetime(2000, 1, 6, 14, 20, tzinfo=timezone.utc)

# Rain gauges used by the Engineering notebooks (ENGINEERING.md, "Rain gauge for a
# sensor"). Coordinates from the Iowa Environmental Mesonet station tables.
RAIN_GAUGES = [
    # (station id, name, network, latitude, longitude)
    ("NYSMBRON", "Bronx (NYS Mesonet)", "NYSM", 40.87248, -73.89352),
    ("NYSMBKLN", "Brooklyn (NYS Mesonet)", "NYSM", 40.63176, -73.95368),
    ("NYSMMANH", "Manhattan (NYS Mesonet)", "NYSM", 40.76754, -73.96448),
    ("NYSMQUEE", "Queens (NYS Mesonet)", "NYSM", 40.73434, -73.81586),
    ("NYSMSTAT", "Staten Island (NYS Mesonet)", "NYSM", 40.60401, -74.14850),
    ("NYC", "Central Park (ASOS)", "ASOS", 40.77900, -73.96925),
    ("LGA", "LaGuardia Airport (ASOS)", "ASOS", 40.77945, -73.88028),
    ("JFK", "JFK Airport (ASOS)", "ASOS", 40.63861, -73.76222),
]

# Tide gauges used by the Engineering notebooks (ENGINEERING.md, "Tide gauge for a
# sensor"). All report 6-minute water level in feet above NAVD88. NOAA's Bergen
# Point gauge (Kill Van Kull) is left out: it has no published NAVD88 tie.
TIDE_GAUGES = [
    # (station id, name, agency, latitude, longitude)
    ("8518750", "The Battery", "NOAA", 40.70056, -74.01417),
    ("8516945", "Kings Point", "NOAA", 40.81028, -73.76500),
    ("8531680", "Sandy Hook", "NOAA", 40.46694, -74.00944),
    ("01311850", "Jamaica Bay at Inwood", "USGS", 40.61747, -73.75764),
    ("01311875", "Rockaway Inlet near Floyd Bennett Field", "USGS",
     40.57419, -73.88550),
    ("01311145", "East Rockaway Inlet at Atlantic Beach", "USGS", 40.59297, -73.73736),
]

# The invented street of notebooks 11 and 12: round illustrative values with no
# grounded basis, not measurements of any street (ENGINEERING.md, "Toy street").
TOY_STREET = {
    "area_acres": 1.0,     # contributing area, acres (1 acre = 43,560 ft²)
    "runoff_share": 0.9,   # share of rain that runs off a mostly paved area
    "inlet_cfs": 1.0,      # most the inlet can take, ft³/s
    "pond_ft2": 2_000,     # area of the low spot where water collects, ft²
}

# 1 in/hr of rain on 1 acre is about 1.008 ft³/s.
CFS_PER_ACRE_IN_HR = 43_560 / 12 / 3600


# ===========================================================================
# Data I/O (NYC Open Data)
# ===========================================================================

def download_data(
    dataset_id: str,
    local_file: str,
    base_url="https://data.cityofnewyork.us",
    **params
) -> None:
    """Download a dataset from NYC Open Data using dataset_id."""

    # Socrata serves a dataset's rows at /resource/<id>.csv, but only the first
    # 1,000 unless `$limit` is passed in `params`.
    url = f"{base_url}/resource/{dataset_id}.csv"

    os.makedirs(os.path.dirname(local_file), exist_ok=True)

    response = requests.get(url, params=params)
    response.raise_for_status()

    print(f"Downloading from: {response.url}\n")

    with open(local_file, "wb") as f:
        f.write(response.content)


def download_attachments(
    dataset_id,
    folder="data",
    base_url="https://data.cityofnewyork.us"
):
    """Download all attachments for a given NYC Open Data dataset.

    `dataset_id` (str) is the NYC Open Data dataset ID, `folder` (str) the local
    folder to save attachments to, and `base_url` (str) the base URL for the NYC
    Open Data API.

    Returns the saved file paths as a list of strings.
    """
    # Fetch the dataset's metadata (the ".json" view describes the dataset,
    # not its rows) and pull the attachment list out of the nested metadata.
    metadata = requests.get(f"{base_url}/api/views/{dataset_id}.json").json()
    attachments = metadata.get("metadata", {}).get("attachments", [])

    # Bail early if this dataset has no attached files.
    if not attachments:
        print(f"No attachments found for dataset: {dataset_id}")
        return []

    # Create the target folder (and any parents); no error if it already exists.
    Path(folder).mkdir(parents=True, exist_ok=True)

    saved_files = []
    for attachment in attachments:
        # Each attachment is identified by an assetId; filename is its display name.
        filename = attachment["filename"]
        asset_id = attachment["assetId"]

        # Build the download URL. The assetId locates the file; the filename
        # query param sets the returned attachment's name.
        url = f"{base_url}/api/views/{dataset_id}/files/{asset_id}?download=true&filename={filename}"

        response = requests.get(url)
        response.raise_for_status()  # turn a failed download into an exception

        # Write the raw bytes to disk (binary mode, since these may not be text).
        filepath = Path(folder) / filename
        with open(filepath, "wb") as f:
            f.write(response.content)

        print(f"Saved: {filepath}")
        saved_files.append(str(filepath))

    return saved_files


def dataset_info(
    dataset_id,
    base_url="https://data.cityofnewyork.us"
):
    """Print dataset metadata from NYC Open Data.

    Fetches dataset metadata from the Socrata API and prints a structured summary
    of key fields.

    `dataset_id` (str) is the NYC Open Data dataset ID (e.g. 'kb2e-tjy3'), and
    `base_url` (str) is the base URL for the NYC Open Data API.
    """

    def parse_timestamp(ts):
        """Convert a Unix timestamp to a human-readable UTC date string."""
        return (
            datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%B %d, %Y UTC")
            if ts else "N/A"
        )

    # Fetch the dataset metadata from the Socrata API.
    metadata = requests.get(f"{base_url}/api/views/{dataset_id}.json").json()

    # Extract attachments (e.g. data dictionaries, description PDFs).
    attachments = metadata.get("metadata", {}).get("attachments", [])

    # Basic info
    print("=== Dataset Info ===")
    print(f"Name:                {metadata.get('name')}")
    print(f"Description:         {metadata.get('description')}")
    print(f"Date Created:        {parse_timestamp(metadata.get('createdAt'))}")
    print(f"Data Last Updated:   {parse_timestamp(metadata.get('rowsUpdatedAt'))}")
    print(f"Metadata Updated:    {parse_timestamp(metadata.get('metadataUpdatedAt'))}")
    print(f"Views:               {metadata.get('viewCount')}")
    print(f"Downloads:           {metadata.get('downloadCount')}")

    # Attribution
    print("\n=== Attribution ===")
    print(f"Data Provided By:    {metadata.get('attribution')}")
    print(f"Source Link:         {metadata.get('attributionLink')}")

    # Tags
    print("\n=== Tags ===")
    print(", ".join(metadata.get("tags", [])))

    # License
    print("\n=== License ===")
    print(metadata.get("licenseId", "Unspecified"))

    # Attachments (e.g. data dictionary, data description PDF)
    print("\n=== Attachments ===")
    for attachment in attachments:
        print(f"  - {attachment['filename']}")

    # Owner
    print("\n=== Owner ===")
    owner = metadata.get("owner", {})
    print(f"Dataset Owner:       {owner.get('displayName')}")

    # Publication
    print("\n=== Publication ===")
    print(f"Date Made Public:    {parse_timestamp(metadata.get('publicationDate'))}")
    print(f"Category:            {metadata.get('category')}")
    print(f"Provenance:          {metadata.get('provenance')}")

    # Engagement
    print("\n=== Engagement ===")
    print(f"Average Rating:      {metadata.get('averageRating')}")
    print(f"Total Times Rated:   {metadata.get('totalTimesRated')}")
    print(f"Number of Comments:  {metadata.get('numberOfComments')}")

    # Column names and data types
    print("\n=== Columns ===")
    for col in metadata.get("columns", []):
        print(f"  - {col.get('fieldName'):30} {col.get('dataTypeName')}")


def dataset_manifest(
    dataset_id,
    row_count=None,
    column_count=None,
    base_url="https://data.cityofnewyork.us",
    manifest_path="data/manifest.json"
):
    """Create/update a manifest file with dataset metadata.

    Dates are UTC calendar dates, so the manifest reads the same on any machine.
    """

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    def parse_ts(ts):
        return (
            datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
            if ts else None
        )

    # Views API, the same source dataset_info prints from.
    views = requests.get(f"{base_url}/api/views/{dataset_id}.json").json()

    # Agency-set fields (e.g. update frequency), grouped by section.
    custom_fields = views.get("metadata", {}).get("custom_fields", {})

    # Build the record.
    record = {
        "dataset_id": dataset_id,
        "name": views.get("name"),

        "data_updated": parse_ts(views.get("rowsUpdatedAt")),
        "metadata_updated": parse_ts(views.get("metadataUpdatedAt")),

        "view_count": views.get("viewCount"),
        "download_count": views.get("downloadCount"),
        "comment_count": views.get("numberOfComments"),
        "average_rating": views.get("averageRating"),

        "category": views.get("category"),
        # Sorted so the manifest only changes when the tags do; the API
        # does not promise an order.
        "tags": sorted(views.get("tags") or ["unclassified"]),
        "update_frequency": (
            custom_fields.get("Update", {}).get("Update Frequency") or "unknown"
        ),

        "row_count": row_count,
        "column_count": column_count,

        "data_url": f"{base_url}/resource/{dataset_id}.csv",

        "downloaded_at": today,
        "last_checked_at": today,
    }

    # Ensure the directory exists.
    path = Path(manifest_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # Load or initialize the manifest.
    if path.exists():
        try:
            manifest = json.loads(path.read_text())
        except json.JSONDecodeError:
            # Fallback: start a new manifest if the file is corrupted.
            manifest = {"datasets": []}
    else:
        manifest = {"datasets": []}

    # Upsert the record: replace this dataset's entry, or add it.
    manifest["datasets"] = [
        d for d in manifest["datasets"]
        if d["dataset_id"] != dataset_id
    ]
    manifest["datasets"].append(record)

    # Save the manifest.
    path.write_text(json.dumps(manifest, indent=2))

    print(f"Manifest updated: {manifest_path}")


def _read_events_and_log(events_path, log_path):
    """Read the flood events CSV and the event log, which must already exist."""
    if not Path(log_path).exists():
        raise FileNotFoundError(
            f"No event log at {log_path}. Restore it rather than starting a new "
            "one: an empty log would make every event look new."
        )

    events = pl.read_csv(
        events_path,
        # Polars infers each column's type from the first rows it reads. Some
        # columns are empty for many rows, so scan more rows to type them correctly.
        infer_schema_length=100_000,
        try_parse_dates=True,
    )
    log = pl.read_csv(log_path, try_parse_dates=True)

    return events, log


def update_event_log(
    events_path="data/flood-events.csv",
    log_path="data/event-log.csv",
    allow_missing=False
):
    """Add events we haven't seen before to the event log.

    An event is identified by `EVENT_KEY`. `first_seen` is the UTC date of
    the download that first contained it, so rerunning a download or a publisher
    reload adds nothing.

    A logged event missing from the download raises an error and writes nothing,
    because a key change would otherwise log existing events as new. After
    inspecting the rows, make a one-off call with `allow_missing=True`; don't
    leave it in a notebook, or the check stays off for every later run.

    `events_path` and `log_path` are paths (str) to the downloaded flood events
    CSV and the event log CSV. `allow_missing` (bool) deletes missing events from
    the log instead of raising; an event that later returns will count as new.

    Returns the number of events added.
    """
    events, log = _read_events_and_log(events_path, log_path)

    keys = events.select(EVENT_KEY)
    added = keys.join(log, on=EVENT_KEY, how="anti").sort(EVENT_KEY)
    missing = log.join(keys, on=EVENT_KEY, how="anti")

    print(f"Events added to the log:           {added.height:,}")
    print(f"Logged events missing from data:   {missing.height:,}")

    if not missing.is_empty() and not allow_missing:
        raise ValueError(
            f"{missing.height:,} logged events are missing from the download, "
            f"so the log was not changed:\n{missing}\n"
            "After inspecting them, make a one-off call with allow_missing=True."
        )

    if added.is_empty() and missing.is_empty():
        return 0

    today = datetime.now(timezone.utc).date()
    pl.concat([
        log.join(missing, on=EVENT_KEY, how="anti"),
        added.with_columns(pl.lit(today).alias("first_seen")),
    ]).write_csv(log_path)

    return added.height


def latest_new_events(
    events_path="data/flood-events.csv",
    log_path="data/event-log.csv",
    manifest_path="data/manifest.json",
    dataset_id="aq7i-eu5q"
):
    """Return the flood events in the latest batch of the event log.

    The latest batch is the rows with the newest `first_seen`. If the latest
    download added nothing, this is still the last batch that added events, and
    a message says so.

    `events_path` and `log_path` are paths (str) to the downloaded flood events
    CSV and the event log CSV. `manifest_path` (str) is the manifest, read for the
    latest download date, and `dataset_id` (str) is the flood events dataset's
    entry in the manifest.

    Returns a Polars DataFrame of the batch's rows from `events_path`.
    """
    events, log = _read_events_and_log(events_path, log_path)

    unlogged = events.join(log, on=EVENT_KEY, how="anti")
    if not unlogged.is_empty():
        raise ValueError(
            f"{unlogged.height:,} events are not in the event log, so the latest "
            "batch can't be trusted. Run update_event_log first."
        )

    first_seen = log["first_seen"].max()
    batch = log.filter(pl.col("first_seen") == first_seen)
    new_events = events.join(batch, on=EVENT_KEY, how="semi")

    if new_events.height != batch.height:
        raise ValueError(
            f"The latest batch has {batch.height:,} logged events, but "
            f"{new_events.height:,} match the flood events data."
        )

    manifest = json.loads(Path(manifest_path).read_text())["datasets"]
    downloaded_at = {d["dataset_id"]: d for d in manifest}[dataset_id]["downloaded_at"]

    print(f"Latest batch first seen: {first_seen} (UTC)")
    if str(first_seen) < downloaded_at:
        print(
            f"The latest download ({downloaded_at}) added no new events, so "
            "this is the last batch that did."
        )

    return new_events


def previous_cutoff(
    events_path="data/flood-events.csv",
    log_path="data/event-log.csv"
):
    """Return the data cutoff before the latest batch, as a UTC datetime.

    This is the latest `flood_end_time` among events first seen before the
    latest batch.
    """
    events, log = _read_events_and_log(events_path, log_path)

    cutoff = (
        events.join(log, on=EVENT_KEY, how="inner")
        .filter(pl.col("first_seen") < pl.col("first_seen").max())
        ["flood_end_time"].max()
    )

    if cutoff is None:
        raise ValueError(
            "The event log has only one batch, so there is no previous cutoff. "
            "Run notebook 00 again after FloodNet's next refresh."
        )

    # The CSV holds UTC values with no offset (METHODS.md, "Time zones"), so
    # attach UTC rather than converting.
    return cutoff.replace(tzinfo=timezone.utc)


# --- Outside data for the Engineering notebooks (rain, tide)

IEM_URL = "https://mesonet.agron.iastate.edu/cgi-bin/request"


def _get(url, params, tries=5, pause=2.0, timeout=90):
    """Return a successful response, retrying on rate limits and server errors."""
    for attempt in range(tries):
        try:
            response = requests.get(url, params=params, timeout=timeout)
        except requests.RequestException:
            response = None
        throttled = response is not None and "Too many requests" in response.text[:200]
        if response is not None and response.ok and not throttled:
            return response
        # The Iowa Environmental Mesonet asks for one request at a time and
        # answers bursts with "Too many requests", so back off and retry.
        time.sleep(pause * (attempt + 1) * 2)
    status = response.status_code if response is not None else "no response"
    raise RuntimeError(f"Request failed after {tries} tries ({status}): {url}")


def _year_chunks(start, end, days=366):
    """Yield (start, end) UTC datetimes covering [start, end) in pieces."""
    t = start
    while t < end:
        yield t, min(t + timedelta(days=days), end)
        t = t + timedelta(days=days)


def download_mesonet_hourly(station_ids, start, end):
    """Return hourly rainfall at NYS Mesonet stations from the IEM HADS archive.

    The New York State Mesonet's quality-controlled archive is available only
    on request. Its real-time hourly totals are relayed through NOAA's
    Hydrometeorological Automated Data System (HADS) and archived by the Iowa
    Environmental Mesonet (IEM), which is what this reads. These values have
    not been through the Mesonet's own QC (ENGINEERING.md caveat 13).

    Values are returned **as transmitted**, because the feed is not consistent:
    hourly totals (SHEF code `PPH...`) arrive in millimetres until late 2024
    and in inches after (no code marks the change), and missing-data codes
    such as 9999 and +/-393.66 (9999 mm in inches) appear as if they were
    rain. Notebook 10 removes the codes and finds each station's unit change
    before any analysis. The timestamp is the end of the hour, in UTC.

    `station_ids` (list of str) are IEM ids such as "NYSMBKLN"; `start` and
    `end` (timezone-aware UTC datetimes) bound the request.

    Returns `station`, `time_utc` (hour ending, UTC) and `precip_raw`. Hours
    the station didn't report are absent, not zero.
    """
    frames = []
    # The archive takes several stations only for up to 365 days, so ask for
    # one station and one year at a time.
    chunks = [(s, t0, t1) for s in station_ids for t0, t1 in _year_chunks(start, end)]
    for station, t0, t1 in chunks:
        params = {
            "stations": station,
            "sts": t0.strftime("%Y-%m-%dT%H:%MZ"),
            "ets": t1.strftime("%Y-%m-%dT%H:%MZ"),
            "what": "txt",
            "delim": "comma",
        }
        text = _get(f"{IEM_URL}/hads.py", params).text
        df = pl.read_csv(io.StringIO(text), infer_schema_length=0)
        pph = [c for c in df.columns if c.startswith("PPH")]
        if df.height == 0 or not pph:
            continue
        frames.append(
            df.select(
                pl.col("station"),
                pl.col("utc_valid")
                .str.to_datetime("%Y-%m-%d %H:%M:%S", time_zone="UTC")
                .alias("time_utc"),
                # Several PPH codes can appear; take the first one reported.
                pl.coalesce([pl.col(c).cast(pl.Float64, strict=False) for c in pph])
                .alias("precip_raw"),
            )
        )
        time.sleep(1)
    return (
        pl.concat(frames)
        .drop_nulls("precip_raw")
        .unique(["station", "time_utc"], keep="first")
        .sort("station", "time_utc")
    )


def download_asos_hourly(station, start, end):
    """Return hourly rainfall from routine METAR reports of one ASOS station.

    Routine METARs are issued near :51 past each hour, and `p01i` is the
    rainfall since the previous routine report, in inches. Each report is
    assigned to the next clock hour, so "hour ending 14:00" covers 12:51-13:51
    UTC: a 9-minute offset from the Mesonet's clock hours (ENGINEERING.md, "Hourly
    rainfall"). Trace amounts become 0.

    `station` (str) is the IEM id ("NYC", "LGA", "JFK"); `start` and `end`
    (timezone-aware UTC datetimes) bound the request.

    Returns `station`, `time_utc` (hour ending, UTC), `report_time_utc` and
    `precip_in`.
    """
    frames = []
    for t0, t1 in _year_chunks(start, end):
        params = {
            "station": station, "data": "p01i", "tz": "Etc/UTC",
            "format": "onlycomma", "missing": "M", "trace": "0.0001",
            "report_type": "3",  # routine hourly reports only
            "year1": t0.year, "month1": t0.month, "day1": t0.day,
            "year2": t1.year, "month2": t1.month, "day2": t1.day,
        }
        text = _get(f"{IEM_URL}/asos.py", params).text
        df = pl.read_csv(io.StringIO(text), infer_schema_length=0)
        if df.height:
            frames.append(df)
        time.sleep(1)
    df = pl.concat(frames).with_columns(
        pl.col("valid").str.to_datetime("%Y-%m-%d %H:%M", time_zone="UTC")
        .alias("report_time_utc"),
        pl.col("p01i").cast(pl.Float64, strict=False).alias("precip_in"),
    )
    return (
        df.filter(pl.col("report_time_utc").is_between(start, end, closed="left"))
        .drop_nulls("precip_in")
        .with_columns(
            # Trace (coded 0.0001) counts as no measurable rain.
            pl.when(pl.col("precip_in") < 0.005).then(0.0)
            .otherwise(pl.col("precip_in"))
            .alias("precip_in"),
            pl.col("report_time_utc").dt.truncate("1h").dt.offset_by("1h")
            .alias("time_utc"),
        )
        .unique(["station", "time_utc"], keep="last")
        .select("station", "time_utc", "report_time_utc", "precip_in")
        .sort("time_utc")
    )


def download_asos_1min(station, start, end, every="5m"):
    """Return one-minute ASOS rainfall summed to `every` intervals.

    Reads NCEI's one-minute ASOS data (DSI 6405/6406) through the IEM. Each
    value is the rain in that minute, in inches. Minutes that were not
    reported are absent, so `minutes_reported` says how complete each interval
    is.

    `station` (str) is the IEM id ("LGA", "JFK"); `start` and `end`
    (timezone-aware UTC datetimes) bound the request; `every` (str, a Polars
    duration) is the output interval, labelled by its end.

    Returns `station`, `time_utc` (interval ending, UTC), `precip_in` and
    `minutes_reported`.
    """
    frames = []
    for t0, t1 in _year_chunks(start, end, days=31):
        params = {
            "station": station, "vars": "precip", "sample": "1min",
            "what": "download", "tz": "UTC",
            "sts": t0.strftime("%Y-%m-%dT%H:%MZ"),
            "ets": t1.strftime("%Y-%m-%dT%H:%MZ"),
        }
        text = _get(f"{IEM_URL}/asos1min.py", params).text
        df = pl.read_csv(io.StringIO(text), infer_schema_length=0)
        if df.height:
            frames.append(df)
        time.sleep(1)
    minutes = (
        pl.concat(frames)
        .select(
            pl.col("valid(UTC)").str.to_datetime("%Y-%m-%d %H:%M", time_zone="UTC")
            .alias("minute_utc"),
            pl.col("precip").cast(pl.Float64, strict=False).alias("precip_in"),
        )
        .drop_nulls()
        .unique("minute_utc")
        .sort("minute_utc")
    )
    # A minute's rain fell during the minute before its timestamp, so label each
    # interval by its end ("right" closed and labelled).
    return (
        minutes.group_by_dynamic(
            "minute_utc", every=every, closed="right", label="right"
        )
        .agg(
            pl.col("precip_in").sum(),
            pl.len().alias("minutes_reported"),
        )
        .rename({"minute_utc": "time_utc"})
        .with_columns(pl.lit(station).alias("station"))
        .select("station", "time_utc", "precip_in", "minutes_reported")
    )


def download_coops(station, start, end, product="water_level", datum="NAVD"):
    """Return a NOAA CO-OPS 6-minute water-level or tide-prediction series.

    `station` (str) is the CO-OPS id; `start` and `end` (timezone-aware UTC
    datetimes) bound the request; `product` is "water_level" (observed;
    verified where NOAA has reviewed it, preliminary otherwise) or
    "predictions" (astronomical tide); `datum` is the vertical datum, NAVD88 by
    default so gauges and ground elevations share one reference.

    Returns `station`, `time_utc` and `level_ft`, plus `quality` ("v" verified,
    "p" preliminary) for observations.
    """
    frames = []
    for t0, t1 in _year_chunks(start, end, days=31):
        params = {
            "product": product, "application": "floodnet_tutorial",
            "begin_date": t0.strftime("%Y%m%d %H:%M"),
            "end_date": (t1 - timedelta(minutes=6)).strftime("%Y%m%d %H:%M"),
            "datum": datum, "station": station, "time_zone": "gmt",
            "units": "english", "format": "csv",
        }
        if product == "predictions":
            params["interval"] = "6"
        url = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"
        text = _get(url, params).text
        if text.lstrip().startswith("Error") or "Date Time" not in text[:50]:
            continue
        df = pl.read_csv(io.StringIO(text), infer_schema_length=0)
        df = df.rename({c: c.strip() for c in df.columns})
        frames.append(df)
    df = pl.concat(frames, how="diagonal")
    value_col = "Water Level" if product == "water_level" else "Prediction"
    out = df.select(
        pl.lit(station).alias("station"),
        pl.col("Date Time").str.strip_chars()
        .str.to_datetime("%Y-%m-%d %H:%M", time_zone="UTC").alias("time_utc"),
        pl.col(value_col).str.strip_chars().cast(pl.Float64, strict=False)
        .alias("level_ft"),
        *(
            [pl.col("Quality").str.strip_chars().alias("quality")]
            if "Quality" in df.columns else []
        ),
    )
    return out.drop_nulls("level_ft").unique(["time_utc"]).sort("time_utc")


def download_usgs_water_level(site, start, end):
    """Return a USGS 6-minute tidal water-level series in feet above NAVD88.

    Reads parameter 62620 (estuary or ocean water surface elevation above
    NAVD88) from the USGS Water Data OGC API, which replaced the retired NWIS
    web services. `approval_status` is "Approved" or "Provisional"; USGS
    revises provisional data.

    `site` (str) is the USGS site number; `start` and `end` (timezone-aware UTC
    datetimes) bound the request.

    Returns `station`, `time_utc`, `level_ft` and `quality` ("v" for approved,
    "p" for provisional, matching `download_coops`).
    """
    frames = []
    for t0, t1 in _year_chunks(start, end, days=180):
        params = {
            "monitoring_location_id": f"USGS-{site}", "parameter_code": "62620",
            "time": f"{t0:%Y-%m-%dT%H:%M:%SZ}/{t1:%Y-%m-%dT%H:%M:%SZ}",
            "f": "csv", "limit": 50000, "skipGeometry": "true",
            "properties": "time,value,approval_status,statistic_id",
        }
        text = _get(
            "https://api.waterdata.usgs.gov/ogcapi/v0/collections/continuous/items",
            params,
        ).text
        df = pl.read_csv(io.StringIO(text), infer_schema_length=0)
        if df.height:
            frames.append(df)
        time.sleep(0.5)
    df = pl.concat(frames, how="diagonal")
    if "statistic_id" in df.columns:
        # Keep instantaneous values (statistic 00011), not daily summaries.
        df = df.filter(pl.col("statistic_id") == "00011")
    return (
        df.select(
            pl.lit(site).alias("station"),
            pl.col("time").str.replace(r"\+00:00$", "")
            .str.to_datetime("%Y-%m-%d %H:%M:%S", time_zone="UTC").alias("time_utc"),
            pl.col("value").cast(pl.Float64, strict=False).alias("level_ft"),
            pl.when(pl.col("approval_status") == "Approved").then(pl.lit("v"))
            .otherwise(pl.lit("p")).alias("quality"),
        )
        .drop_nulls("level_ft")
        .unique(["time_utc"])
        .sort("time_utc")
    )


def load_tide_products(
    data_cutoff,
    record_start=datetime(2020, 10, 1, tzinfo=timezone.utc),
    tide_dir="data/tides",
    cache_dir="data/cache/tides",
):
    """Return the tide products notebook 12 uses, rebuilding them only when stale.

    The products are derived from each gauge's 6-minute record in
    `TIDE_GAUGES` and saved in `tide_dir` (committed): hourly readings (the
    reading on each hour, with its quality flag), high waters, low waters,
    and, for NOAA gauges, hourly and high-water astronomical predictions.
    They are rebuilt only when the saved hourly record ends before
    `data_cutoff` (a timezone-aware UTC datetime, FloodNet's data cutoff), so
    a re-run without a FloodNet refresh needs no network. The raw 6-minute
    series are large and stay in `cache_dir` (git-ignored); they are
    downloaded only if missing or short of the cutoff.

    High and low waters follow `high_waters` (ENGINEERING.md, "High water"); low
    waters are the high waters of the inverted series.

    Returns (products, rebuilt): a dict of Polars DataFrames keyed
    "hourly", "high-waters", "low-waters", "predicted-hourly" and
    "predicted-high-waters", each clipped to the cutoff, and whether they
    were rebuilt on this call.
    """
    tide_dir, cache_dir = Path(tide_dir), Path(cache_dir)
    names = ["hourly", "high-waters", "low-waters", "predicted-hourly",
             "predicted-high-waters"]
    paths = {name: tide_dir / f"{name}.parquet" for name in names}
    rebuilt = not (
        all(p.exists() for p in paths.values())
        and pl.read_parquet(paths["hourly"])["time_utc"].max() >= data_cutoff
    )
    if rebuilt:
        cache_dir.mkdir(parents=True, exist_ok=True)
        tide_dir.mkdir(parents=True, exist_ok=True)
        end = (data_cutoff + timedelta(days=2)).replace(hour=0, minute=0, second=0)

        def series(gauge_id, agency, product):
            suffix = "" if product == "water_level" else "-pred"
            path = cache_dir / f"{gauge_id}{suffix}.parquet"
            if path.exists() and pl.read_parquet(path)["time_utc"].max() >= data_cutoff:
                return pl.read_parquet(path)
            if agency == "NOAA":
                df = download_coops(gauge_id, record_start, end, product=product)
            else:
                df = download_usgs_water_level(gauge_id, record_start, end)
            df.write_parquet(path)
            return df

        levels = pl.concat([series(g[0], g[2], "water_level") for g in TIDE_GAUGES])
        predictions = pl.concat([
            series(g[0], g[2], "predictions") for g in TIDE_GAUGES if g[2] == "NOAA"
        ])
        on_the_hour = pl.col("time_utc").dt.minute() == 0
        high_waters(levels).write_parquet(paths["high-waters"])
        (
            high_waters(levels.with_columns(-pl.col("level_ft")))
            .with_columns(-pl.col("level_ft"))
            .write_parquet(paths["low-waters"])
        )
        levels.filter(on_the_hour).write_parquet(paths["hourly"])
        predictions.filter(on_the_hour).write_parquet(paths["predicted-hourly"])
        high_waters(predictions).write_parquet(paths["predicted-high-waters"])

        # Record when the records were retrieved (UTC), for the data
        # availability note.
        (tide_dir / "retrieved.json").write_text(json.dumps(
            {"tide_records_retrieved_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d")}))

    # Keep only the overlap with FloodNet's record, and say what is dropped.
    products = {}
    for name, path in paths.items():
        df = pl.read_parquet(path)
        products[name] = df.filter(pl.col("time_utc") <= data_cutoff)
        print(f"{name}: {df.height:,} rows; after the data cutoff, dropped: "
              f"{df.height - products[name].height:,}")
    return products, rebuilt


def load_noaa_reference(data_cutoff, refresh, tide_dir="data/tides",
                        record_start=datetime(2020, 10, 1, tzinfo=timezone.utc)):
    """Return NOAA's reference values for its gauges, fetching any that are missing.

    Three small tables from NOAA CO-OPS, saved in `tide_dir` as CSV:
    "noaa-datums" (published tidal datums, 1983-2001 epoch, converted to feet
    above NAVD88: MHHW and the great diurnal range), "noaa-monthly-means"
    (NOAA's monthly MHHW in NAVD88 from `record_start` to `data_cutoff`), and
    "noaa-high-low-2024-01" (NOAA's published high and low waters for January
    2024, the month used to check `high_waters`). Datums and the January
    2024 table are fixed, so they are fetched once; the monthly means are
    fetched again when `refresh` is true (after a FloodNet refresh).

    Returns a dict of Polars DataFrames keyed by those names.
    """
    tide_dir = Path(tide_dir)
    tide_dir.mkdir(parents=True, exist_ok=True)
    noaa = [g for g in TIDE_GAUGES if g[2] == "NOAA"]
    api = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"

    def table(text):
        df = pl.read_csv(io.StringIO(text), infer_schema_length=0)
        return df.rename({c: c.strip() for c in df.columns})

    path = tide_dir / "noaa-datums.csv"
    if not path.exists():
        rows = []
        for g in noaa:
            url = ("https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/"
                   f"stations/{g[0]}/datums.json")
            d = _get(url, {}).json()
            v = {x["name"]: x["value"] for x in d["datums"]}
            # Datums are relative to station datum; subtract NAVD88 to express
            # them in NAVD88.
            rows.append({"station": g[0], "epoch": d["epoch"],
                         "mhhw_noaa": v["MHHW"] - v["NAVD88"], "gt_noaa": v["GT"]})
        pl.DataFrame(rows).write_csv(path)

    path = tide_dir / "noaa-monthly-means.csv"
    if refresh or not path.exists():
        frames = []
        for g in noaa:
            df = table(_get(api, {
                "product": "monthly_mean", "begin_date": f"{record_start:%Y%m%d}",
                "end_date": f"{data_cutoff:%Y%m%d}", "datum": "NAVD", "station": g[0],
                "time_zone": "gmt", "units": "english", "format": "csv",
                "application": "floodnet_tutorial"}).text)
            frames.append(df.select(
                pl.lit(g[0]).alias("station"), pl.col("Year").cast(pl.Int32),
                pl.col("Month").cast(pl.Int32), pl.col("MHHW").cast(pl.Float64)))
        pl.concat(frames).write_csv(path)

    path = tide_dir / "noaa-high-low-2024-01.csv"
    if not path.exists():
        frames = []
        for g in noaa:
            df = table(_get(api, {
                "product": "high_low", "begin_date": "20240101", "end_date": "20240131",
                "datum": "NAVD", "station": g[0], "time_zone": "gmt", "units": "english",
                "format": "csv", "application": "floodnet_tutorial"}).text)
            frames.append(df.select(pl.lit(g[0]).alias("station"), "Date Time",
                                    "Water Level", "TY"))
        pl.concat(frames).write_csv(path)

    return {
        "noaa-datums": pl.read_csv(tide_dir / "noaa-datums.csv",
                                   schema_overrides={"station": pl.String}),
        "noaa-monthly-means": pl.read_csv(tide_dir / "noaa-monthly-means.csv",
                                          schema_overrides={"station": pl.String}),
        "noaa-high-low-2024-01": pl.read_csv(tide_dir / "noaa-high-low-2024-01.csv",
                                             infer_schema_length=0),
    }


def fetch_example(url, params, path):
    """Fetch one small example request and save its text; return None on failure.

    Used by notebooks 10 and 12 to show one request per public source.
    `url` (str) and `params` (dict) are the request; `path` (a `Path`) is
    where the answer is saved, so later runs need no network.

    Public archives ask for one request at a time and answer bursts with 429
    ("Too Many Requests"); they also have outages (5xx). So pause, and retry
    once if the server answers that way. If it doesn't answer at all (5 s to
    connect, 20 s to reply), it's down: give up at once and return None, and
    the notebook falls back to its saved record.
    """
    for wait in [2, 10]:
        time.sleep(wait)
        try:
            response = requests.get(url, params=params, timeout=(5, 20))
        except requests.RequestException:
            return None
        if response.ok:
            path.write_text(response.text)
            return response.text
        if response.status_code not in (429, 500, 502, 503, 504):
            break
    return None


# --- Outside data for the Engineering notebooks (terrain)

# NYC's 2017 bare-earth DEM (hydroflattened), 1 ft cells, as served by NYS ITS
# Geospatial Services: values are metres above NAVD88, although the city's
# metadata gives feet (ENGINEERING.md, "Elevation model"; caveat 15).
DEM_2017_URL = (
    "https://elevation.its.ny.gov/arcgis/rest/services/"
    "NYC_TopoBathymetric_2017_1_meter/ImageServer"
)
NYC_OPEN_DATA_URL = "https://data.cityofnewyork.us/resource"


def _check_dem_file(path, bbox, side_px, tolerance_ft=0.5):
    """Return the bounds of `path`, or raise `RuntimeError` unless it's a usable window.

    Usable means a GeoTIFF in EPSG:2263 of `side_px` cells a side, whose corners
    are within `tolerance_ft` of `bbox`, that reads whole and has no no-data
    cells (which would show up as pits thousands of feet deep).
    """
    import rasterio

    try:
        with rasterio.open(path) as src:
            crs_ok = src.crs is not None and src.crs.to_epsg() == 2263
            shape_ok = src.shape == (side_px, side_px)
            bounds = tuple(src.bounds)
            bounds_ok = all(abs(a - b) <= tolerance_ft for a, b in zip(bounds, bbox))
            # Read every cell: a truncated file fails here, not later.
            values = src.read(1) if crs_ok and shape_ok and bounds_ok else None
            nodata = src.nodata
    except rasterio.errors.RasterioError as error:
        msg = f"{path} is not a readable GeoTIFF ({error}); delete it to fetch again."
        raise RuntimeError(msg) from error
    if values is None:
        msg = f"{path} doesn't match the requested window {bbox}"
        raise RuntimeError(f"{msg}; delete it to fetch again.")
    if nodata is not None and (values == nodata).any():
        msg = f"{path} has no-data cells (outside the DEM's coverage?)"
        raise RuntimeError(f"{msg}; choose another window.")
    return bounds


def fetch_dem_window(x_ft, y_ft, half_width_ft, path, max_mb=20, max_px=4000):
    """Fetch a square of NYC's 2017 DEM around a point and save it as a GeoTIFF.

    `x_ft` and `y_ft` (float) are the centre in New York State Plane, Long
    Island zone, US feet (EPSG:2263); `half_width_ft` (float) is half the
    square's side. The square is snapped to whole feet so its cells line up
    with the DEM's own 1 ft grid. One `exportImage` request to the NYS ITS
    ImageServer, nearest neighbour, values as served: metres above NAVD88
    (ENGINEERING.md, "Elevation model"). `path` (a `Path`) is where the GeoTIFF is
    saved; a file already there is checked and reused, so later runs need no
    network. It is reused if its corners are within 5 ft of the request, so a
    small correction to a sensor's published position doesn't force a new
    download; the returned `bbox` is then the saved file's.

    Storage guard: the size is computed before anything is sent, and the
    request is refused if a side exceeds `max_px` pixels or the raster
    `max_mb` megabytes (float32). A full DEM tile runs to gigabytes; this never
    fetches one. The download is written to a temporary file and renamed only
    once it reads whole as a GeoTIFF of the requested window with no no-data
    cells.

    Returns `(path, params)`: the saved file and the request's parameters, so
    a notebook can show the request. Raises `ValueError` if the guard refuses
    the request, and `RuntimeError` if the server sends anything other than a
    usable GeoTIFF of the requested window (the service reports errors as JSON
    with status 200).
    """
    x0 = round(x_ft - half_width_ft)
    y0 = round(y_ft - half_width_ft)
    side_px = round(2 * half_width_ft)  # 1 ft cells
    size_mb = side_px**2 * 4 / 1e6  # 4 bytes per float32 cell
    if side_px > max_px or size_mb > max_mb:
        raise ValueError(
            f"Refused: {side_px} px a side, {size_mb:.0f} MB "
            f"(limits {max_px} px, {max_mb} MB)."
        )
    bbox = (x0, y0, x0 + side_px, y0 + side_px)
    params = {
        "bbox": ",".join(str(v) for v in bbox),
        "bboxSR": 2263,
        "imageSR": 2263,
        "size": f"{side_px},{side_px}",
        "format": "tiff",
        "pixelType": "F32",
        "noData": -9999,
        "interpolation": "RSP_NearestNeighbor",
        "f": "image",
    }
    path = Path(path)
    if path.exists():
        saved = _check_dem_file(path, bbox, side_px, tolerance_ft=5)
        params["bbox"] = ",".join(f"{v:g}" for v in saved)
        return path, params

    response = _get(f"{DEM_2017_URL}/exportImage", params, timeout=120)
    content_type = response.headers.get("Content-Type", "")
    if "tiff" not in content_type:
        raise RuntimeError(f"Expected a GeoTIFF, got {content_type!r}.")

    # Save under a temporary name; keep it only if it is the window asked for.
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_bytes(response.content)
    try:
        _check_dem_file(part, bbox, side_px)
    except Exception:
        part.unlink()
        raise
    part.replace(path)
    return path, params


M_PER_FT = 0.3048  # international foot, the conversion the state's server used


def _off_grid_share(values_ft, per_ft, tolerance):
    """Return the share of finite `values_ft` off whole multiples of 1/`per_ft` ft."""
    scaled = values_ft[np.isfinite(values_ft)] * per_ft
    return float((np.abs(scaled - np.round(scaled)) >= tolerance).mean())


def _dem_area_request(bbox, size):
    """Return `exportImage` parameters for `bbox` (x0, y0, x1, y1) and `size`."""
    return {
        "bbox": ",".join(str(v) for v in bbox),
        "bboxSR": 2263,
        "imageSR": 2263,
        "size": f"{size[0]},{size[1]}",
        "format": "tiff",
        "pixelType": "F32",
        "noData": -9999,
        "interpolation": "RSP_NearestNeighbor",
        "f": "image",
    }


def _read_dem_tile(response, bbox, size):
    """Return a tile's heights in feet (NaN where missing), or raise `RuntimeError`."""
    from rasterio.io import MemoryFile

    content_type = response.headers.get("Content-Type", "")
    if "tiff" not in content_type:
        raise RuntimeError(f"Expected a GeoTIFF, got {content_type!r}.")
    with MemoryFile(response.content) as memory, memory.open() as src:
        ok = (
            src.crs is not None
            and src.crs.to_epsg() == 2263
            and src.shape == (size[1], size[0])
            and all(abs(a - b) <= 0.5 for a, b in zip(src.bounds, bbox))
        )
        if not ok:
            raise RuntimeError(f"The server's tile doesn't match the request {bbox}.")
        metres = src.read(1).astype("float64")
    return np.where(metres == -9999, np.nan, metres / M_PER_FT)


def _check_dem_area(path, sidecar_path, bounds, cell_ft, resample, water_below_ft):
    """Return the saved area's sidecar, or raise `RuntimeError` unless it's usable."""
    import rasterio

    advice = "delete both files to fetch again."
    if not sidecar_path.exists():
        raise RuntimeError(f"{path} has no sidecar {sidecar_path.name}; {advice}")
    try:
        sidecar = json.loads(sidecar_path.read_text())
        same_request = (
            tuple(sidecar["bounds"]) == tuple(bounds)
            and sidecar["cell_ft"] == cell_ft
            and sidecar["resample"] == resample
            and sidecar["water_below_ft"] == water_below_ft
            and all(tile["passed"] for tile in sidecar["tiles"])
        )
        saved_shape = tuple(sidecar["shape"])
    except (ValueError, KeyError, TypeError) as error:
        raise RuntimeError(f"{sidecar_path} is unreadable; {advice}") from error
    if not same_request:
        raise RuntimeError(f"{sidecar_path} is for another request; {advice}")
    try:
        with rasterio.open(path) as src:
            shape_ok = src.shape == saved_shape
            crs_ok = src.crs is not None and src.crs.to_epsg() == 2263
            bounds_ok = all(abs(a - b) < 1e-6 for a, b in zip(src.bounds, bounds))
            # Read every cell: a truncated file fails here, not later.
            values = src.read(1).astype("float64")
    except rasterio.errors.RasterioError as error:
        raise RuntimeError(f"{path} is not a readable GeoTIFF; {advice}") from error
    if not (shape_ok and crs_ok and bounds_ok):
        raise RuntimeError(f"{path} doesn't match {bounds}; {advice}")

    # Units check on the saved values: a mean of nine whole hundredths of a foot
    # is a whole multiple of 1/900 ft; a single cell is a whole hundredth.
    per_ft, tolerance = (900, 0.1) if resample == "mean" else (100, 0.01)
    if _off_grid_share(values, per_ft, tolerance) > 0:
        raise RuntimeError(f"{path} fails the units check (1/{per_ft} ft); {advice}")
    return sidecar


def fetch_dem_area(
    bounds, cell_ft, path, resample="mean", water_below_ft=None, max_mb=20, max_px=4000
):
    """Fetch a rectangle of NYC's 2017 DEM at a coarser cell size and save it in feet.

    `bounds` (tuple) is `(x0, y0, x1, y1)` in New York State Plane, Long Island
    zone, US feet (EPSG:2263), on whole feet of the DEM's 1 ft grid, with both
    sides whole multiples of `cell_ft` (int). `path` (a `Path`) is where the
    GeoTIFF is saved, in feet above NAVD88 (÷ 0.3048, ENGINEERING.md, "Elevation
    model"), with a JSON sidecar beside it (same name, `.json`) recording each
    request and its checks; fetch times are UTC.

    `resample="mean"` (ENGINEERING.md, "Elevation model, wide area") fetches the
    1 ft DEM in tiles whose edges fall on the `cell_ft` grid, checks each tile's
    units (every height a whole hundredth of a foot), and averages each
    `cell_ft` × `cell_ft` block; a block holding a missing cell is missing (NaN).
    Only the averaged raster is kept. `resample="nearest"` makes one request at
    `cell_ft` cells, nearest neighbour, so every value is an original 1 ft cell
    (used for a coarse scout).

    If `water_below_ft` (float, ft above NAVD88, or None for no rule) is given,
    lower cells are taken as water and set missing before the units check and
    the averaging: the state flattened water surfaces in metres (the Gowanus
    Canal at exactly 0.2 m), so they aren't the city's hundredths of a foot.
    Choose it per site, below every street: land that low would silently
    become water. Missing cells are outlets for routing (ENGINEERING.md, "Terrain
    conditioning"). Each tile's counts of water and of all missing cells (water
    included) are in the sidecar.

    Storage guard: the saved raster's size (float32) is checked against
    `max_mb` before anything is sent, and every request against `max_mb` and
    `max_px` pixels a side. A saved file is reused only if it matches the
    request exactly, its sidecar is there for the same request with every tile
    passed, it reads whole, and its values pass the units check again (whole
    multiples of 1/900 ft after averaging, of 1/100 ft for nearest).

    Returns `(path, sidecar)`. Raises `ValueError` if the guard refuses the
    request or `bounds` isn't on the grid, and `RuntimeError` if a tile or a
    saved file is unusable.
    """
    import rasterio
    from rasterio.transform import from_origin

    # Check the request and the guard before sending anything.
    if resample not in ("mean", "nearest"):
        raise ValueError(f"resample must be 'mean' or 'nearest', not {resample!r}.")
    if not all(float(v).is_integer() for v in bounds):
        raise ValueError(f"{bounds} isn't on whole feet.")
    x0, y0, x1, y1 = (int(v) for v in bounds)
    width_ft, height_ft = x1 - x0, y1 - y0
    if width_ft % cell_ft or height_ft % cell_ft:
        raise ValueError(f"{bounds} isn't in multiples of {cell_ft} ft.")
    n_cols, n_rows = width_ft // cell_ft, height_ft // cell_ft
    saved_mb = n_cols * n_rows * 4 / 1e6
    if saved_mb > max_mb:
        raise ValueError(f"Refused: the saved raster would be {saved_mb:.1f} MB.")

    path = Path(path)
    sidecar_path = path.with_suffix(".json")
    if path.exists():
        return path, _check_dem_area(
            path, sidecar_path, bounds, cell_ft, resample, water_below_ft
        )

    # One request per tile; for "nearest" the whole area is one tile.
    if resample == "nearest":
        tile_ft, px_per_ft = max(width_ft, height_ft), 1 / cell_ft
    else:
        side_px = min(max_px, int((max_mb * 1e6 / 4) ** 0.5))
        tile_ft, px_per_ft = side_px // cell_ft * cell_ft, 1
    out = np.full((n_rows, n_cols), np.nan, dtype="float32")
    tiles = []
    for ty in range(y1, y0, -tile_ft):
        for tx in range(x0, x1, tile_ft):
            bbox = (tx, max(ty - tile_ft, y0), min(tx + tile_ft, x1), ty)
            size = (
                round((bbox[2] - bbox[0]) * px_per_ft),
                round((bbox[3] - bbox[1]) * px_per_ft),
            )
            if max(size) > max_px or size[0] * size[1] * 4 / 1e6 > max_mb:
                raise ValueError(f"Refused: a {size} px tile is over the guard.")
            params = _dem_area_request(bbox, size)
            heights = _read_dem_tile(
                _get(f"{DEM_2017_URL}/exportImage", params, timeout=120), bbox, size
            )

            # Water's flattened surface is in metres, not the city's hundredths.
            water = np.zeros(heights.shape, bool)
            if water_below_ft is not None:
                water = heights < water_below_ft
                heights[water] = np.nan

            # Fail loudly: heights off the hundredths mean the units are wrong.
            off_grid = _off_grid_share(heights, 100, 0.01)
            if off_grid > 0:
                raise RuntimeError(f"Tile {bbox}: {off_grid:.1%} off the hundredths.")
            tiles.append(
                {
                    "bbox": list(bbox),
                    "size": list(size),
                    "whole_hundredths_share": 1 - off_grid,
                    "water_cells": int(water.sum()),
                    "missing_cells": int(np.isnan(heights).sum()),
                    "passed": True,
                }
            )

            # Average each block (NaN if any cell is missing) and place it.
            if resample == "mean":
                rows, cols = heights.shape
                heights = heights.reshape(
                    rows // cell_ft, cell_ft, cols // cell_ft, cell_ft
                ).mean(axis=(1, 3))
            row0 = (y1 - bbox[3]) // cell_ft
            col0 = (bbox[0] - x0) // cell_ft
            rows, cols = heights.shape
            out[row0 : row0 + rows, col0 : col0 + cols] = heights

    # Save the raster and the sidecar under temporary names, then rename: the
    # sidecar first, so a raster is never left without one.
    path.parent.mkdir(parents=True, exist_ok=True)
    sidecar = {
        "source": f"{DEM_2017_URL}/exportImage",
        "bounds": list(bounds),
        "cell_ft": cell_ft,
        "resample": resample,
        "water_below_ft": water_below_ft,
        "shape": [n_rows, n_cols],
        "units": "ft above NAVD88 (served in metres, divided by 0.3048)",
        "fetched_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tiles": tiles,
    }
    part = path.with_name(path.name + ".part")
    sidecar_part = sidecar_path.with_name(sidecar_path.name + ".part")
    profile = {
        "driver": "GTiff",
        "height": n_rows,
        "width": n_cols,
        "count": 1,
        "dtype": "float32",
        "crs": "EPSG:2263",
        "transform": from_origin(x0, y1, cell_ft, cell_ft),
        "nodata": np.nan,
        "compress": "deflate",
        "predictor": 3,
    }
    try:
        with rasterio.open(part, "w", **profile) as dst:
            dst.write(out, 1)
        sidecar_part.write_text(json.dumps(sidecar, indent=1))
        sidecar_part.replace(sidecar_path)
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)
        sidecar_part.unlink(missing_ok=True)
    return path, _check_dem_area(
        path, sidecar_path, bounds, cell_ft, resample, water_below_ft
    )


def _check_feature_collection(text, limit):
    """Return the parsed GeoJSON, or raise `RuntimeError` if it's unusable."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise RuntimeError(f"Not JSON: {text[:200]!r}") from error
    if data.get("type") != "FeatureCollection":
        raise RuntimeError(f"Not a GeoJSON FeatureCollection: {text[:200]!r}")
    # Fail loudly: a full page means rows were cut off.
    if len(data["features"]) >= limit:
        raise RuntimeError(f"Hit the {limit}-row limit; the answer is truncated.")
    return data


def fetch_open_data_box(dataset_id, bounds, path, where=None, limit=50_000):
    """Fetch an NYC Open Data dataset's features inside a box and save them as GeoJSON.

    `dataset_id` (str) is the Socrata id, e.g. `"2w2g-fk3i"` for DEP's catch
    basins; the dataset's geometry column must be `the_geom`. `bounds` (tuple)
    is `(west, south, east, north)` in degrees longitude and latitude. `where`
    (str or None) adds a SoQL condition, e.g. `"sub_code = 300000"`. `path` (a
    `Path`) is where the GeoJSON is saved; a file already there is checked and
    reused. The check covers its form only, not which box or condition it was
    fetched for: after changing `bounds` or `where`, delete the file.

    The box is sent as a polygon to SoQL's `intersects`, so lines and polygons
    crossing its edge come back whole; `within_box` would drop them (about half
    the curbs and a quarter of the buildings around notebook 15's sensor).
    Socrata returns 1,000 rows unless `$limit` is set; `limit` sets it, and a
    full page is refused as truncated.

    Returns `path`. Raises `RuntimeError` if the answer isn't a GeoJSON
    FeatureCollection or hits `limit`. An empty FeatureCollection is accepted:
    the box may hold no features of this kind.
    """
    path = Path(path)
    if path.exists():
        _check_feature_collection(path.read_text(), limit)
        return path

    west, south, east, north = bounds
    ring = f"{west} {south}, {east} {south}, {east} {north}, {west} {north}"
    condition = f"intersects(the_geom, 'POLYGON(({ring}, {west} {south}))')"
    if where:
        condition = f"{condition} AND ({where})"
    params = {"$where": condition, "$limit": limit}
    response = _get(f"{NYC_OPEN_DATA_URL}/{dataset_id}.geojson", params)
    _check_feature_collection(response.text, limit)

    # Save under a temporary name, then rename, so a failed write leaves nothing.
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_text(response.text)
    part.replace(path)
    return path


# --- Land cover (NYC Land Cover 2017, 6 in; ENGINEERING.md, "Land cover")

# The city's only download is one zip; these describe it as published, so a
# re-packaged file fails loudly and a saved clip can be reused offline.
LAND_COVER_BLOB_ID = "64c49dc7-c17f-43db-a4e3-669a28f73234"
LAND_COVER_ZIP_URL = (
    "https://data.cityofnewyork.us/api/views/he6d-2qns/files/"
    f"{LAND_COVER_BLOB_ID}?download=true&filename=Land_Cover.zip"
)
LAND_COVER_ZIP_BYTES = 1_334_211_225
LAND_COVER_MEMBER = "Land_Cover/NYC_2017_LiDAR_LandCover"
LAND_COVER_ROWS, LAND_COVER_COLS = 314_414, 310_844
LAND_COVER_ORIGIN = (912_286.93, 273_618.30)  # top-left corner, EPSG:2263 ft
LAND_COVER_CELL_FT = 0.5
LAND_COVER_BLOCK = 64  # cells a side; uncompressed uint8 blocks, row by row
LAND_COVER_HEADER_BYTES = 2_987_173  # the data file's header, before the blocks
LAND_COVER_IGE_BYTES = 97_743_545_509
LAND_COVER_MAGIC = b"ERDAS_IMG_EXTERNAL_RASTER\x00"
LAND_COVER_CLASSES = {
    1: "tree canopy",
    2: "grass/shrub",
    3: "bare soil",
    4: "water",
    5: "buildings",
    6: "roads",
    7: "other impervious",
    8: "railroads",
}


class _HttpRangeFile(io.RawIOBase):
    """Read-only, seekable view of a URL, fetched by HTTP range requests."""

    def __init__(self, url, size, timeout):
        self.url, self.size, self.timeout, self.pos = url, size, timeout, 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = {0: offset, 1: self.pos + offset, 2: self.size + offset}[whence]
        return self.pos

    def readinto(self, buffer):
        n = min(len(buffer), self.size - self.pos)
        if n <= 0:
            return 0
        data = _get_range(self.url, self.pos, self.pos + n - 1, self.timeout).content
        buffer[: len(data)] = data
        self.pos += len(data)
        return len(data)


def _get_range(url, first, last, timeout):
    """Return a 206 response for bytes `first`–`last` (inclusive) of `url`."""
    # Socrata redirects to a storage address signed for 300 s, so every
    # request starts again at `url` rather than reusing the redirect.
    response = requests.get(
        url, headers={"Range": f"bytes={first}-{last}"}, timeout=timeout
    )
    if response.status_code != 206:
        raise RuntimeError(f"Range request refused ({response.status_code}): {url}")
    return response


def _land_cover_window(bounds):
    """Return the window's first row and column, its shape and its top-left corner.

    `bounds` (tuple) is `(x0, y0, x1, y1)` in EPSG:2263 feet; it is widened to
    whole cells of the land cover's 0.5 ft grid.
    """
    x0, y0, x1, y1 = bounds
    ox, oy = LAND_COVER_ORIGIN
    col0 = math.floor((x0 - ox) / LAND_COVER_CELL_FT)
    col1 = math.ceil((x1 - ox) / LAND_COVER_CELL_FT)
    row0 = math.floor((oy - y1) / LAND_COVER_CELL_FT)
    row1 = math.ceil((oy - y0) / LAND_COVER_CELL_FT)
    rows_ok = 0 <= row0 < row1 <= LAND_COVER_ROWS
    cols_ok = 0 <= col0 < col1 <= LAND_COVER_COLS
    if not (rows_ok and cols_ok):
        raise ValueError(f"{bounds} isn't inside the land cover's extent.")
    corner = (ox + col0 * LAND_COVER_CELL_FT, oy - row0 * LAND_COVER_CELL_FT)
    return row0, col0, (row1 - row0, col1 - col0), corner


def _inflate_window(
    chunks, row0, col0, shape, n_block_cols, header_bytes, block=64, cap_bytes=64 << 20
):
    """Return the window of a raw-deflated, block-ordered uint8 raster as an array.

    `chunks` (iterable of bytes) is the compressed data file from its start.
    The uncompressed file is `header_bytes` (int) of header, then `block` ×
    `block` cells per block, blocks row by row, `n_block_cols` (int) per block
    row. The window starts at cell (`row0`, `col0`) (ints) and has `shape`
    (rows, cols). Reading stops after the window's last block.

    No inflate call returns more than `cap_bytes` (int): empty stretches of a
    raster compress about 1000:1, so one compressed chunk could otherwise
    expand to a gigabyte. Raises `RuntimeError` if the data file doesn't start
    with `LAND_COVER_MAGIC` or ends before the window.

    Returns `(array, largest)`, where `largest` is the most bytes one inflate
    call returned, for the memory check.
    """
    rows, cols = shape
    block_bytes = block * block
    brow0, brow1 = row0 // block, (row0 + rows - 1) // block
    bcol0, bcol1 = col0 // block, (col0 + cols - 1) // block
    n_bcols = bcol1 - bcol0 + 1
    span_bytes = n_bcols * block_bytes
    out = np.zeros(((brow1 - brow0 + 1) * block, n_bcols * block), np.uint8)

    # One contiguous span of the uncompressed file per block row.
    spans = [
        (header_bytes + (br * n_block_cols + bcol0) * block_bytes, br)
        for br in range(brow0, brow1 + 1)
    ]
    inflater = zlib.decompressobj(-15)
    position, largest, span_index = 0, 0, 0
    buffer, head = bytearray(), bytearray()
    magic_checked = False

    def take(data):
        # Copy the part of `data` (starting at `position`) that falls in spans.
        nonlocal span_index, buffer
        start = position
        while span_index < len(spans) and data:
            span_start, block_row = spans[span_index]
            span_end = span_start + span_bytes
            lo, hi = max(start, span_start), min(start + len(data), span_end)
            if lo < hi:
                buffer += data[lo - start : hi - start]
            if start + len(data) < span_end:
                return
            # The span is complete: one block row, its blocks side by side.
            row_blocks = np.frombuffer(bytes(buffer), np.uint8).reshape(
                n_bcols, block, block
            )
            r = (block_row - brow0) * block
            out[r : r + block] = row_blocks.transpose(1, 0, 2).reshape(block, -1)
            buffer = bytearray()
            span_index += 1

    for chunk in chunks:
        pending = chunk
        while pending:
            try:
                data = inflater.decompress(pending, cap_bytes)
            except zlib.error as error:
                msg = "The data file isn't a deflate stream at the expected offset."
                raise RuntimeError(msg) from error
            pending = inflater.unconsumed_tail
            largest = max(largest, len(data))
            # Fail loudly: the data file must be the one the header describes.
            if not magic_checked:
                head += data[: len(LAND_COVER_MAGIC) - len(head)]
                if len(head) == len(LAND_COVER_MAGIC):
                    if bytes(head) != LAND_COVER_MAGIC:
                        raise RuntimeError("The data file doesn't start as expected.")
                    magic_checked = True
            take(data)
            position += len(data)
            if span_index == len(spans):
                r, c = row0 - brow0 * block, col0 - bcol0 * block
                return out[r : r + rows, c : c + cols].copy(), largest
    raise RuntimeError("The data file ended before the window.")


def _stream_land_cover(data_start, timeout):
    """Yield the zip's compressed data file in 1 MB chunks, from `data_start` (int)."""
    response = requests.get(
        LAND_COVER_ZIP_URL,
        headers={"Range": f"bytes={data_start}-"},
        stream=True,
        timeout=timeout,
    )
    if response.status_code != 206:
        raise RuntimeError(f"Range request refused ({response.status_code}).")
    with response:
        yield from response.iter_content(1 << 20)


def _read_land_cover_window(data_start, row0, col0, shape, timeout, cap_bytes):
    """Stream the data file once and return the window, retrying once."""
    n_block_cols = math.ceil(LAND_COVER_COLS / LAND_COVER_BLOCK)
    for attempt in (1, 2):
        try:
            return _inflate_window(
                _stream_land_cover(data_start, timeout),
                row0,
                col0,
                shape,
                n_block_cols,
                LAND_COVER_HEADER_BYTES,
                LAND_COVER_BLOCK,
                cap_bytes,
            )
        except requests.RequestException as error:
            # A raw deflate stream can't resume partway, so a retry starts over.
            if attempt == 2:
                raise RuntimeError(f"The stream failed twice: {error}") from error


def _check_land_cover(array, transform, open_area, footprints, min_aligned=0.70):
    """Check a land-cover window and return the share of footprints it calls buildings.

    `array` (uint8) is the window with its `transform` (affine, EPSG:2263).
    `open_area` (shapely geometry) is where no cell may be no-data (0);
    `footprints` (list of shapely geometries) are building footprints. A cell
    belongs to a shape if its centre does. The share counts footprint cells
    classed buildings (5) or tree canopy (1), which can hang over roofs
    (ENGINEERING.md, "Land cover", **judgment call** of 0.70: a misplaced window or
    swapped stride puts most footprints on street and yard classes).

    Raises `RuntimeError` if a value is outside 0–8, if a cell inside
    `open_area` is no-data, or if the share is below `min_aligned` (float).
    """
    from rasterio.features import geometry_mask

    if array.max() > max(LAND_COVER_CLASSES):
        raise RuntimeError(f"Value {array.max()} isn't a land-cover class.")
    inside = geometry_mask(
        [open_area], out_shape=array.shape, transform=transform, invert=True
    )
    missing = int((array[inside] == 0).sum())
    if missing:
        raise RuntimeError(f"{missing:,} no-data cells inside the area.")
    on_roof = geometry_mask(
        footprints, out_shape=array.shape, transform=transform, invert=True
    )
    if not on_roof.any():
        raise RuntimeError("No building footprint falls in the window.")
    share = float(np.isin(array[on_roof], (1, 5)).mean())
    if share < min_aligned:
        msg = f"Only {share:.0%} of footprint area is buildings or canopy."
        raise RuntimeError(msg)
    return share


def _open_land_cover_zip(timeout):
    """Return the data file's offset in the zip, after checking the header.

    The header files are read into a temporary folder (a few KB) and opened
    with rasterio; their shape, corner, cell size, CRS and blocks must match
    the constants.
    """
    import rasterio

    size_text = _get_range(LAND_COVER_ZIP_URL, 0, 0, timeout).headers["Content-Range"]
    size = int(size_text.rsplit("/", 1)[1])
    if size != LAND_COVER_ZIP_BYTES:
        raise RuntimeError(f"The zip is {size:,} bytes, not {LAND_COVER_ZIP_BYTES:,}.")
    remote = io.BufferedReader(
        _HttpRangeFile(LAND_COVER_ZIP_URL, size, timeout), buffer_size=1 << 16
    )
    archive = zipfile.ZipFile(remote)
    data = archive.getinfo(f"{LAND_COVER_MEMBER}.ige")
    blocks = math.ceil(LAND_COVER_ROWS / LAND_COVER_BLOCK) * math.ceil(
        LAND_COVER_COLS / LAND_COVER_BLOCK
    )
    if (
        data.file_size != LAND_COVER_IGE_BYTES
        or data.compress_type != zipfile.ZIP_DEFLATED
        or LAND_COVER_HEADER_BYTES + blocks * LAND_COVER_BLOCK**2 != data.file_size
    ):
        raise RuntimeError("The data file's size or compression has changed.")

    with tempfile.TemporaryDirectory() as folder:
        for suffix in (".img", ".img.aux.xml"):
            name = Path(LAND_COVER_MEMBER).name + suffix
            (Path(folder) / name).write_bytes(archive.read(LAND_COVER_MEMBER + suffix))
        header = Path(folder) / (Path(LAND_COVER_MEMBER).name + ".img")
        with rasterio.open(header) as ds:
            t = ds.transform
            ok = (
                (ds.height, ds.width) == (LAND_COVER_ROWS, LAND_COVER_COLS)
                and ds.dtypes[0] == "uint8"
                and ds.block_shapes[0] == (LAND_COVER_BLOCK, LAND_COVER_BLOCK)
                and ds.crs.to_epsg() == 2263
                and np.allclose((t.c, t.f), LAND_COVER_ORIGIN)
                and np.allclose((t.a, -t.e), LAND_COVER_CELL_FT)
            )
    if not ok:
        raise RuntimeError("The land cover's header has changed.")

    # The compressed data starts after the member's local header.
    local = _get_range(
        LAND_COVER_ZIP_URL, data.header_offset, data.header_offset + 29, timeout
    ).content
    name_length = int.from_bytes(local[26:28], "little")
    extra_length = int.from_bytes(local[28:30], "little")
    return data.header_offset + 30 + name_length + extra_length


def fetch_land_cover_area(
    bounds,
    path,
    open_area,
    footprints,
    max_mb_array=200,
    min_free_gb=1,
    inflate_cap_mb=64,
    timeout=60,
):
    """Fetch NYC's 2017 land cover over a rectangle and save it as a GeoTIFF.

    `bounds` (tuple) is `(x0, y0, x1, y1)` in New York State Plane, Long
    Island zone, US feet (EPSG:2263), widened to whole 0.5 ft cells. `path` (a
    `Path`) is where the clip is saved (uint8, nodata 0), with a JSON sidecar
    beside it (same name, `.json`). `open_area` (shapely geometry) and
    `footprints` (list of shapely geometries), both EPSG:2263, are for
    `_check_land_cover`.

    The city publishes the land cover only as a 1.3 GB zip holding one raster
    whose data file is 97.7 GB uncompressed, deflated as a single stream, so a
    window can't be read directly or extracted (ENGINEERING.md, "Land cover"). This
    reads the raster's header by range requests, streams the data file once
    (about 0.5 GB transferred and 3 minutes for a window in Brooklyn), keeps
    only the window's blocks in memory and stops after the last one. Nothing
    large is written.

    Guards, all before any request: the window array must be at most
    `max_mb_array` MB, and the disk holding `path` must have `min_free_gb` GB
    free. No inflate call returns more than `inflate_cap_mb` MB. Each read
    waits at most `timeout` seconds; a dropped stream is retried once from the
    start. The written file must be at most 20 MB.

    A saved file is reused, with no network, if its sidecar names the same
    window and the same published zip (`LAND_COVER_BLOB_ID`,
    `LAND_COVER_ZIP_BYTES`); the checks run again on it.

    Returns `(path, sidecar)`. Raises `ValueError` if a guard refuses, and
    `RuntimeError` if the published file has changed or a check fails.
    """
    import rasterio
    from rasterio.transform import from_origin

    # Check the window and the guards before sending anything.
    row0, col0, shape, corner = _land_cover_window(bounds)
    array_mb = shape[0] * shape[1] / 1e6
    if array_mb > max_mb_array:
        raise ValueError(f"Refused: the window would be {array_mb:.0f} MB in memory.")
    path = Path(path)
    sidecar_path = path.with_suffix(".json")
    transform = from_origin(*corner, LAND_COVER_CELL_FT, LAND_COVER_CELL_FT)
    window = {"row0": row0, "col0": col0, "shape": list(shape), "corner": list(corner)}

    # Reuse a saved clip of the same window from the same published zip.
    if path.exists() and sidecar_path.exists():
        sidecar = json.loads(sidecar_path.read_text())
        same = (
            sidecar.get("window") == window
            and sidecar.get("blob_id") == LAND_COVER_BLOB_ID
            and sidecar.get("zip_bytes") == LAND_COVER_ZIP_BYTES
        )
        if same:
            with rasterio.open(path) as src:
                array = src.read(1)
                same_grid = src.transform == transform and src.shape == shape
            # Fail loudly: the clip must be the window its sidecar describes.
            if not same_grid:
                raise RuntimeError(f"{path} doesn't match its sidecar; delete both.")
            _check_land_cover(array, transform, open_area, footprints)
            return path, sidecar

    path.parent.mkdir(parents=True, exist_ok=True)
    free_gb = shutil.disk_usage(path.parent).free / 1e9
    if free_gb < min_free_gb:
        raise ValueError(f"Refused: only {free_gb:.1f} GB free.")

    # Header, then one pass through the data file.
    data_start = _open_land_cover_zip(timeout)
    array, largest = _read_land_cover_window(
        data_start, row0, col0, shape, timeout, inflate_cap_mb << 20
    )
    share = _check_land_cover(array, transform, open_area, footprints)

    # Save under temporary names, then rename: the sidecar last.
    sidecar = {
        "source": LAND_COVER_ZIP_URL,
        "blob_id": LAND_COVER_BLOB_ID,
        "zip_bytes": LAND_COVER_ZIP_BYTES,
        "window": window,
        "bounds_requested": list(bounds),
        "cell_ft": LAND_COVER_CELL_FT,
        "classes": LAND_COVER_CLASSES,
        "aligned_share": round(share, 4),
        "largest_inflate_mb": round(largest / 2**20, 1),
        "fetched_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    profile = {
        "driver": "GTiff",
        "height": shape[0],
        "width": shape[1],
        "count": 1,
        "dtype": "uint8",
        "crs": "EPSG:2263",
        "transform": transform,
        "nodata": 0,
        "compress": "deflate",
        "tiled": True,
    }
    part = path.with_name(path.name + ".part")
    sidecar_part = sidecar_path.with_name(sidecar_path.name + ".part")
    try:
        with rasterio.open(part, "w", **profile) as dst:
            dst.write(array, 1)
        # Fail loudly: the clip must stay small enough to commit.
        written_mb = part.stat().st_size / 1e6
        if written_mb > 20:
            raise RuntimeError(f"The clip is {written_mb:.1f} MB, over 20 MB.")
        sidecar["written_mb"] = round(written_mb, 2)
        sidecar_part.write_text(json.dumps(sidecar, indent=1))
        # The sidecar goes last: it marks the clip as complete.
        part.replace(path)
        sidecar_part.replace(sidecar_path)
    finally:
        part.unlink(missing_ok=True)
        sidecar_part.unlink(missing_ok=True)
    # Read back, so a fetch and a reuse return the same types.
    return path, json.loads(sidecar_path.read_text())


# ===========================================================================
# Analysis
# ===========================================================================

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


# ===========================================================================
# Plotting
# ===========================================================================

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