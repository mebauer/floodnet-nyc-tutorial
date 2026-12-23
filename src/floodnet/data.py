"""Downloads and saved files: NYC Open Data, rain, tide, terrain and land cover.

Functions that read or save files take their paths from the caller. rasterio is
imported only inside the functions that need it.
"""

import gzip
import io
import json
import math
import shutil
import struct
import tempfile
import time
import warnings
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import polars as pl
import requests

from .analysis import grate_inflow, high_waters
from .constants import EVENT_KEY, TIDE_GAUGES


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

    Path(local_file).parent.mkdir(parents=True, exist_ok=True)

    response = requests.get(url, params=params)
    response.raise_for_status()

    print(f"Downloading from: {response.url}\n")

    with open(local_file, "wb") as f:
        f.write(response.content)


def download_attachments(
    dataset_id,
    folder,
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
    manifest_path,
    row_count=None,
    column_count=None,
    base_url="https://data.cityofnewyork.us"
):
    """Create/update a manifest file with dataset metadata.

    `manifest_path` (str) is the JSON file to create or update.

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
    events_path,
    log_path,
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
    events_path,
    log_path,
    manifest_path,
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
    events_path,
    log_path
):
    """Return the data cutoff before the latest batch, as a UTC datetime.

    This is the latest `flood_end_time` among events first seen before the
    latest batch.

    `events_path` and `log_path` are paths (str) to the downloaded flood events
    CSV and the event log CSV.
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


RADAR_URL = "https://noaa-mrms-pds.s3.amazonaws.com/CONUS"
# Radar alone, every 15 minutes; and hourly totals NOAA has corrected with gauges.
RADAR_15MIN, RADAR_HOURLY = "RadarOnly_QPE_15M_00.00", "MultiSensor_QPE_01H_Pass2_00.00"


def _read_radar_box(raw, west, south, east, north):
    """Return the rain (in) in the squares of an MRMS file that cover a box.

    Returns a tuple: the rain as a NumPy array with north up, NaN where a value is
    missing, and the latitudes and longitudes of the squares' centers. The box's
    edges are in degrees. `raw` (bytes) is a gzipped GRIB2 file: numbered sections,
    one of which holds the whole map as a PNG image. Only that packing is read;
    raises `ValueError` for any other.
    """
    from rasterio.io import MemoryFile
    from rasterio.windows import Window

    message, sections, at = gzip.decompress(raw), {}, 16
    while message[at : at + 4] != b"7777":
        size, number = struct.unpack(">IB", message[at : at + 5])
        sections[number] = message[at : at + size]
        at += size
    packing, reference = struct.unpack(">Hf", sections[5][9:15])
    if packing != 41 or sections[6][5] != 255:
        raise ValueError(f"This radar file isn't packed as a PNG (template {packing})")

    # GRIB2 marks a negative power with the top bit.
    powers = struct.unpack(">HH", sections[5][15:19])
    twos, tens = [-(p & 0x7FFF) if p & 0x8000 else p for p in powers]

    # The grid starts at its north-west square, in millionths of a degree.
    top, left = (x / 1e6 for x in struct.unpack(">II", sections[3][46:54]))
    first_row, last_row = (round((top - y) / 0.01) for y in (north, south))
    first_col, last_col = (round((x + 360 - left) / 0.01) for x in (west, east))
    window = Window(
        first_col, first_row, last_col - first_col + 1, last_row - first_row + 1
    )
    with MemoryFile(sections[7][5:]) as memory, memory.open() as image:
        stored = image.read(1, window=window).astype(float)
    rain_mm = (reference + stored * 2.0**twos) / 10.0**tens
    # Label squares from the file's own grid: the box's edges can fall anywhere in one.
    latitudes = top - np.arange(first_row, last_row + 1) * 0.01
    longitudes = left - 360 + np.arange(first_col, last_col + 1) * 0.01
    return np.where(rain_mm < 0, np.nan, rain_mm / 25.4), latitudes, longitudes


def _read_radar_square(raw, latitude, longitude):
    """Return the rain (in) in one square of an MRMS file, or `None` if missing."""
    box_in, _, _ = _read_radar_box(raw, longitude, latitude, longitude, latitude)
    rain_in = box_in[0, 0]
    return None if np.isnan(rain_in) else float(rain_in)


def _download_radar(product, end_utc):
    """Return the MRMS file (bytes) for the interval ending at `end_utc`.

    `None` where NOAA's archive has no such file.
    """
    name = f"MRMS_{product}_{end_utc:%Y%m%d-%H%M%S}.grib2.gz"
    url = f"{RADAR_URL}/{product}/{end_utc:%Y%m%d}/{name}"
    for attempt in range(4):
        try:
            response = requests.get(url, timeout=90)
        except requests.RequestException:
            response = None
        if response is not None and response.ok:
            return response.content
        if response is not None and response.status_code == 404:
            return None
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Radar download failed: {url}")


def _download_radar_square(product, end_utc, latitude, longitude):
    """Return one square's rain (in) for the interval ending at `end_utc`.

    `None` where NOAA's archive has no such file.
    """
    raw = _download_radar(product, end_utc)
    return None if raw is None else _read_radar_square(raw, latitude, longitude)


def load_radar_rain(path, latitude, longitude, windows):
    """Return radar rain at one place, downloading only what isn't saved in `path`.

    `windows` is a list of (start, end) UTC datetimes on the hour. Rain comes from
    NOAA's Multi-Radar/Multi-Sensor system (MRMS), in squares about 1 km wide. Each
    map covers the country, so an hour takes about 2 MB of downloads; only the square
    holding the point is kept, and `path` must hold one place only.

    Returns a row per 15 minutes: `start_utc`, `radar_in` (rain from radar alone) and
    `hourly_in` (the whole hour's total, corrected with gauges, repeated on its four
    rows). A value NOAA's archive lacks is null.
    """
    path = Path(path)
    quarter, hour = timedelta(minutes=15), timedelta(hours=1)
    wanted = set()
    for start, end in windows:
        wanted |= {start + k * quarter for k in range(round((end - start) / quarter))}

    schema = {
        "start_utc": pl.Datetime("us", "UTC"),
        "radar_in": pl.Float64,
        "hourly_in": pl.Float64,
    }
    saved = pl.read_parquet(path) if path.exists() else pl.DataFrame(schema=schema)
    missing = sorted(wanted - set(saved["start_utc"]))
    # Save after each day's worth, so a download that stops can pick up again.
    for first in range(0, len(missing), 96):
        batch = missing[first : first + 96]
        hours = sorted({t.replace(minute=0) for t in batch})
        jobs = [(RADAR_15MIN, t + quarter) for t in batch]
        jobs += [(RADAR_HOURLY, t + hour) for t in hours]
        with warnings.catch_warnings(), ThreadPoolExecutor(12) as pool:
            # The PNG inside each file has no coordinates of its own; that's expected.
            warnings.filterwarnings("ignore", message="Dataset has no geotransform")
            squares = pool.map(
                lambda job: _download_radar_square(*job, latitude, longitude), jobs
            )
            rain = list(squares)
        totals = dict(zip(hours, rain[len(batch) :]))
        rows = [
            (t, value, totals[t.replace(minute=0)]) for t, value in zip(batch, rain)
        ]
        new = pl.DataFrame(rows, schema=schema, orient="row")
        saved = pl.concat([saved, new]).sort("start_utc")
        saved.write_parquet(path)
    return saved.filter(pl.col("start_utc").is_in(list(wanted)))


def load_radar_map(path, bounds, start_utc, end_utc):
    """Return a storm's total rain over an area, downloading it if `path` is missing.

    `bounds` is (west, south, east, north) in degrees, and `start_utc` and `end_utc`
    are UTC datetimes on the hour. The total adds up NOAA's hourly radar rain,
    corrected with gauges, in squares about 1 km wide (see `load_radar_rain`). An hour
    takes about 1 MB of downloads; only the area is kept. `path` must hold one area
    and one storm only: a file that exists is returned as it is.

    Returns a row per square: `latitude` and `longitude` of its center, and `rain_in`,
    null where any hour is missing a value. Raises `RuntimeError` if NOAA's archive
    lacks a whole hour, because the total would come out too low.
    """
    path = Path(path)
    if path.exists():
        return pl.read_parquet(path)

    west, south, east, north = bounds
    hours = round((end_utc - start_utc) / timedelta(hours=1))
    ends = [start_utc + timedelta(hours=k + 1) for k in range(hours)]

    def read_hour(end):
        raw = _download_radar(RADAR_HOURLY, end)
        if raw is None:
            raise RuntimeError(f"NOAA has no radar map for the hour ending {end}")
        return _read_radar_box(raw, west, south, east, north)

    with warnings.catch_warnings(), ThreadPoolExecutor(6) as pool:
        # The PNG inside each file has no coordinates of its own; that's expected.
        warnings.filterwarnings("ignore", message="Dataset has no geotransform")
        hourly = list(pool.map(read_hour, ends))

    # Every hour's file has the same grid.
    _, latitudes, longitudes = hourly[0]
    total_in = sum(rain_in for rain_in, _, _ in hourly)
    latitude, longitude = np.meshgrid(latitudes, longitudes, indexing="ij")
    rain_df = pl.DataFrame(
        {
            "latitude": latitude.ravel().round(3),
            "longitude": longitude.ravel().round(3),
            "rain_in": total_in.ravel(),
        }
    ).with_columns(pl.col("rain_in").fill_nan(None))
    rain_df.write_parquet(path)
    return rain_df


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
    tide_dir,
    cache_dir,
    record_start=datetime(2020, 10, 1, tzinfo=timezone.utc),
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


def load_noaa_reference(data_cutoff, refresh, tide_dir,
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
    `url` (str) and `params` (dict) are the request; `path` (str or `Path`) is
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
            Path(path).write_text(response.text)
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


def load_corner(terrain_dir, prefix="carroll-st", outfall="OH-007"):
    """Return a corner's measured and derived parts for a SWMM model.

    Reads the files notebooks 15 to 18 saved in `terrain_dir` (str), all of which
    start with `prefix`. `outfall` (str) names the sewer outfall notebook 18 found.

    Returns a dict: `rim_in`, the dip's depth before it spills; `storage_curve`, pairs
    of depth (ft) and water surface (ft²); `least_acres` and `most_acres`, the roadbed
    and sidewalk that drain here if every inlet uphill works and if none does;
    `low_spot_ft`, the lowest ground (NAVD88); `inlet_curve`, pairs of depth at the low
    spot (ft) and what all the dip's `grates` take together, clean (ft³/s); and
    `outfall_ft`, the straight distance to the outfall.
    """
    import geopandas as gpd
    import rasterio
    from rasterio.features import geometry_mask

    folder = Path(terrain_dir)

    def read_shapes(name):
        return gpd.read_file(folder / f"{prefix}-{name}.geojson").to_crs(2263)

    # The dip, up to the last inch before it spills (notebook 15).
    dip_df = pl.read_csv(folder / f"{prefix}-dip-storage.csv").filter(
        ~pl.col("joins_lower") & ~pl.col("at_edge")
    )
    rim_in = dip_df["depth_in"].max()
    storage_curve = [(0, 0)] + [
        (depth / 12, area)
        for depth, area in dip_df.select("depth_in", "area_ft2").rows()
    ]

    # Roadbed and sidewalk inside notebook 16's two areas.
    area_of = read_shapes("wide-contributing-area").set_index("feature").geometry
    roadbed, sidewalk = [
        read_shapes(f"wide-{name}").make_valid().union_all()
        for name in ("roadbed", "sidewalk")
    ]
    streets = roadbed.union(sidewalk)
    least_acres, most_acres = [
        area_of[name].intersection(streets).area / 43_560
        for name in ("inlet-bounded area", "contributing area")
    ]

    with rasterio.open(folder / f"{prefix}-dem-2017-m.tif") as src:
        ground_ft = src.read(1).astype(float) / M_PER_FT
        transform = src.transform

    def lowest_ground(shape):
        outside = geometry_mask([shape], ground_ft.shape, transform, all_touched=True)
        return ground_ft[~outside].min()

    # Each grate takes water under its own depth, so add them up. A basin belongs to
    # the dip within 3 ft (ENGINEERING.md, "Catch basins at the dip").
    dip = area_of["dip"]
    basins = read_shapes("wide-catch-basins")
    basins = basins[basins.distance(dip) <= 3]
    low_spot_ft = lowest_ground(dip)
    grate_ft = np.array([lowest_ground(p.buffer(3)) for p in basins.geometry])
    heights_in = (grate_ft - low_spot_ft) * 12
    inlet_curve = [
        (depth / 12, grate_inflow(depth - heights_in).sum())
        for depth in range(0, 61, 2)
    ]
    outfall_point = read_shapes("outfalls").set_index("unitid").geometry[outfall]
    return {
        "rim_in": rim_in,
        "storage_curve": storage_curve,
        "least_acres": least_acres,
        "most_acres": most_acres,
        "low_spot_ft": low_spot_ft,
        "grates": len(basins),
        "inlet_curve": inlet_curve,
        "outfall_ft": round(outfall_point.distance(dip)),
    }
