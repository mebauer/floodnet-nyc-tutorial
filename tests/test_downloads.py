"""Downloads, tested on made-up answers: no test contacts a server."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import polars as pl
import pytest
import requests

import floodnet
from floodnet import data

# Midnight UTC on 2024-01-01, as the Unix timestamp NYC Open Data sends.
NEW_YEAR = 1_704_067_200


@pytest.fixture
def answer(monkeypatch, fake_response):
    """Return a function that sets what `requests.get` returns.

    Answers are used in order, and the last one repeats. An exception is raised
    instead of returned. The function returns the list of requests made.
    """

    def set_answers(*answers):
        queue, calls = list(answers), []

        def get(url, params=None, **kwargs):
            calls.append((url, params))
            item = queue.pop(0) if len(queue) > 1 else queue[0]
            if isinstance(item, Exception):
                raise item
            return fake_response(item) if isinstance(item, str) else item

        monkeypatch.setattr(requests, "get", get)
        return calls

    return set_answers


# --- NYC Open Data


def test_download_data_saves_the_answer(answer, tmp_path):
    calls = answer("a,b\n1,2\n")
    path = tmp_path / "new folder" / "rows.csv"

    floodnet.download_data("abcd-1234", str(path), **{"$limit": 5})

    assert path.read_text() == "a,b\n1,2\n"
    assert calls == [
        ("https://data.cityofnewyork.us/resource/abcd-1234.csv", {"$limit": 5})
    ]


def test_failed_download_raises_and_keeps_the_old_file(answer, fake_response, tmp_path):
    answer(fake_response("oops", status_code=500))
    path = tmp_path / "rows.csv"
    path.write_text("old")

    with pytest.raises(requests.HTTPError):
        floodnet.download_data("abcd-1234", str(path))

    assert path.read_text() == "old"


def test_attachments_are_saved_by_name(answer, fake_response, tmp_path):
    listing = {"metadata": {"attachments": [{"filename": "d.pdf", "assetId": "x"}]}}
    answer(fake_response(json_data=listing), fake_response(content=b"pdf"))

    saved = floodnet.download_attachments("abcd-1234", tmp_path / "docs")

    assert saved == [str(tmp_path / "docs" / "d.pdf")]
    assert (tmp_path / "docs" / "d.pdf").read_bytes() == b"pdf"


def test_dataset_without_attachments_returns_nothing(answer, fake_response, tmp_path):
    answer(fake_response(json_data={}))

    assert floodnet.download_attachments("abcd-1234", tmp_path) == []


def test_dataset_info_prints_utc_dates_and_columns(answer, fake_response, capsys):
    columns = [{"fieldName": "depth", "dataTypeName": "number"}]
    answer(
        fake_response(
            json_data={"name": "D", "createdAt": NEW_YEAR, "columns": columns}
        )
    )

    floodnet.dataset_info("abcd-1234")

    printed = capsys.readouterr().out
    assert "January 01, 2024 UTC" in printed
    assert "depth" in printed
    # NYC Open Data sends no such date, so the line could only ever say N/A.
    assert "Metadata Updated" not in printed


def test_manifest_replaces_only_its_own_dataset(answer, fake_response, tmp_path):
    answer(
        fake_response(
            json_data={"name": "New", "rowsUpdatedAt": NEW_YEAR, "tags": "ba"}
        )
    )
    path = tmp_path / "manifest.json"
    old = [{"dataset_id": "other"}, {"dataset_id": "abcd-1234", "name": "Old"}]
    path.write_text(json.dumps({"datasets": old}))

    floodnet.dataset_manifest("abcd-1234", path, row_count=3)

    other, record = json.loads(path.read_text())["datasets"]
    assert other == {"dataset_id": "other"}
    assert record["name"] == "New"
    assert record["data_updated"] == "2024-01-01"
    assert record["tags"] == ["a", "b"]
    assert record["row_count"] == 3
    # NYC Open Data sends no such date, so the field could only ever be null.
    assert "metadata_updated" not in record


# --- Retries


def test_get_retries_until_the_server_answers(answer, fake_response, no_sleep):
    calls = answer(
        requests.ConnectionError(),
        fake_response(status_code=503),
        # The Iowa archive's rate limit comes with status 200.
        "Too many requests",
        "rows",
    )

    assert data._get("https://example.test", {}).text == "rows"
    assert len(calls) == 4
    # Each wait is longer than the last.
    assert no_sleep == sorted(set(no_sleep))


def test_get_gives_up_with_the_status(answer, fake_response):
    calls = answer(fake_response(status_code=503))

    with pytest.raises(RuntimeError, match="after 3 tries .503."):
        data._get("https://example.test", {}, tries=3)

    assert len(calls) == 3


def test_year_chunks_cover_the_period_without_overlap(utc):
    chunks = list(data._year_chunks(utc(2020, 1, 1), utc(2022, 6, 1)))

    assert chunks[0][0] == utc(2020, 1, 1)
    assert chunks[-1][1] == utc(2022, 6, 1)
    assert all(a[1] == b[0] for a, b in zip(chunks, chunks[1:]))


@pytest.mark.parametrize(
    ("status", "tries", "result"), [(200, 1, "ok"), (404, 1, None), (429, 2, None)]
)
def test_fetch_example(answer, fake_response, tmp_path, status, tries, result):
    calls = answer(fake_response("ok", status_code=status))
    path = tmp_path / "example.txt"

    assert floodnet.fetch_example("https://example.test", {}, path) == result
    assert len(calls) == tries
    assert path.exists() == (result is not None)


def test_fetch_example_gives_up_if_the_server_is_down(answer, tmp_path):
    calls = answer(requests.ConnectionError())

    assert floodnet.fetch_example("https://example.test", {}, tmp_path / "x") is None
    assert len(calls) == 1


# --- Rain gauges


def test_mesonet_rain_is_returned_as_transmitted(answer, utc):
    answer(
        "station,utc_valid,PPHRGZZ,PPHRXZZ,TAIRGZZ\n"
        "NYSMBKLN,2024-07-01 02:00:00,,2.5,20\n"
        "NYSMBKLN,2024-07-01 01:00:00,9999,1,20\n"
        "NYSMBKLN,2024-07-01 03:00:00,,,20\n"
    )

    out = floodnet.download_mesonet_hourly(
        ["NYSMBKLN"], utc(2024, 7, 1), utc(2024, 7, 2)
    )

    # Missing-data codes stay in, and hours with no value are left out.
    assert out["precip_raw"].to_list() == [9999, 2.5]
    assert out["time_utc"].to_list() == [utc(2024, 7, 1, 1), utc(2024, 7, 1, 2)]


def test_asos_reports_are_assigned_to_the_next_hour(answer, utc):
    answer(
        "station,valid,p01i\n"
        "JFK,2024-07-01 12:51,0.25\n"
        "JFK,2024-07-01 13:51,0.0001\n"
        "JFK,2024-07-01 14:51,M\n"
        "JFK,2024-07-02 00:51,0.5\n"
    )

    out = floodnet.download_asos_hourly("JFK", utc(2024, 7, 1), utc(2024, 7, 2))

    # A trace becomes 0; the missing report and the one after the end are dropped.
    assert out["time_utc"].to_list() == [utc(2024, 7, 1, 13), utc(2024, 7, 1, 14)]
    assert out["precip_in"].to_list() == [0.25, 0]


def test_one_minute_rain_is_labelled_by_the_interval_end(answer, utc):
    answer(
        "station,valid(UTC),precip\n"
        "JFK,2024-07-01 12:00,0.5\n"
        "JFK,2024-07-01 12:01,0.1\n"
        "JFK,2024-07-01 12:05,0.2\n"
        "JFK,2024-07-01 12:06,\n"
    )

    out = floodnet.download_asos_1min("JFK", utc(2024, 7, 1), utc(2024, 7, 2))

    assert out["time_utc"].to_list() == [utc(2024, 7, 1, 12), utc(2024, 7, 1, 12, 5)]
    assert out["precip_in"].to_list() == pytest.approx([0.5, 0.3])
    assert out["minutes_reported"].to_list() == [1, 2]


# --- Tide gauges


def test_noaa_levels_are_parsed_and_months_joined(answer, utc):
    header = "Date Time, Water Level, Sigma, Quality \n"
    calls = answer(
        header + "2024-07-01 00:00,1.5,0.1,v\n2024-07-01 00:06,,,p\n",
        "Error: No data was found",
        header + "2024-09-10 00:00,2.5,0.1,p\n",
    )

    out = floodnet.download_coops("8518750", utc(2024, 7, 1), utc(2024, 9, 15))

    assert len(calls) == 3
    assert calls[0][1]["datum"] == "NAVD"
    assert out["level_ft"].to_list() == [1.5, 2.5]
    assert out["quality"].to_list() == ["v", "p"]


def test_noaa_predictions_have_no_quality(answer, utc):
    answer("Date Time, Prediction\n2024-07-01 00:00,1.5\n")

    out = floodnet.download_coops(
        "8518750", utc(2024, 7, 1), utc(2024, 7, 2), product="predictions"
    )

    assert out.columns == ["station", "time_utc", "level_ft"]


def test_usgs_keeps_instantaneous_values(answer, utc):
    answer(
        "time,value,approval_status,statistic_id\n"
        "2024-07-01 00:06:00+00:00,2.0,Provisional,00011\n"
        "2024-07-01 00:00:00+00:00,1.0,Approved,00011\n"
        # A daily mean, which isn't a reading.
        "2024-07-01 12:00:00+00:00,9.0,Approved,00003\n"
    )

    out = floodnet.download_usgs_water_level(
        "01311850", utc(2024, 7, 1), utc(2024, 7, 2)
    )

    assert out["level_ft"].to_list() == [1, 2]
    assert out["quality"].to_list() == ["v", "p"]


@pytest.fixture
def tide_downloads(monkeypatch):
    """Replace both gauge downloads with a made-up tide, and list the calls."""
    calls = []

    def series(station, start, end, product="water_level"):
        calls.append((station, product))
        hours = np.arange((end - start) / timedelta(minutes=6)) / 10
        frame = pl.DataFrame(
            {
                "station": station,
                "time_utc": [start + timedelta(hours=float(h)) for h in hours],
                "level_ft": 3 * np.cos(2 * np.pi * hours / 12.42),
            }
        )
        if product == "predictions":
            return frame
        return frame.with_columns(pl.lit("v").alias("quality"))

    monkeypatch.setattr(data, "download_coops", series)
    monkeypatch.setattr(data, "download_usgs_water_level", series)
    return calls


def test_tide_products_are_built_once_and_clipped(tide_downloads, tmp_path, utc):
    cutoff = utc(2024, 7, 5, 12)
    folders = tmp_path / "tides", tmp_path / "cache"

    products, rebuilt = floodnet.load_tide_products(cutoff, *folders, utc(2024, 7, 1))
    n_calls = len(tide_downloads)
    again, rebuilt_again = floodnet.load_tide_products(cutoff, *folders)

    assert (rebuilt, rebuilt_again) == (True, False)
    # Six gauges, and predictions for NOAA's three; none on the second call.
    assert n_calls == len(tide_downloads) == 9
    assert all(p["time_utc"].max() <= cutoff for p in products.values())
    assert all(again[name].equals(products[name]) for name in products)
    assert products["high-waters"]["level_ft"].min() > 2.9
    assert products["low-waters"]["level_ft"].max() < -2.9
    assert (products["hourly"]["time_utc"].dt.minute() == 0).all()


def test_noaa_reference_values_are_fetched_once(answer, fake_response, tmp_path, utc):
    datums = [
        {"name": "MHHW", "value": 9.0},
        {"name": "NAVD88", "value": 6.5},
        {"name": "GT", "value": 5.0},
    ]
    datum_answer = fake_response(json_data={"epoch": "1983-2001", "datums": datums})
    calls = answer(
        *[datum_answer] * 3,
        *["Year, Month, MHHW\n2024, 7, 2.6\n".replace(", ", ",")] * 3,
        "Date Time, Water Level, TY\n2024-01-01 00:00,2.5,HH\n",
    )

    out = floodnet.load_noaa_reference(utc(2024, 8, 1), False, tmp_path)
    floodnet.load_noaa_reference(utc(2024, 8, 1), False, tmp_path)

    # Three tables for three gauges, and nothing the second time.
    assert len(calls) == 9
    # Station datum to NAVD88: 9.0 - 6.5.
    assert out["noaa-datums"]["mhhw_noaa"].to_list() == [2.5] * 3
    # Ids stay text, so a leading zero survives.
    assert out["noaa-monthly-means"].schema["station"] == pl.String


# --- Map features


def test_open_data_box_is_saved_and_reused(answer, tmp_path):
    calls = answer(json.dumps({"type": "FeatureCollection", "features": [{}]}))
    path = tmp_path / "box.geojson"

    for _ in range(2):
        floodnet.fetch_open_data_box(
            "abcd-1234", (-74, 40, -73, 41), path, where="code = 1"
        )

    assert len(calls) == 1
    where = calls[0][1]["$where"]
    # A closed ring, longitude first, with the extra condition added.
    assert "POLYGON((-74 40, -73 40, -73 41, -74 41, -74 40))" in where
    assert where.endswith("AND (code = 1)")


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("<html>", "Not JSON"),
        ('{"type": "Error"}', "Not a GeoJSON"),
        ('{"type": "FeatureCollection", "features": [{}, {}]}', "truncated"),
    ],
)
def test_unusable_map_features_are_not_saved(answer, tmp_path, text, message):
    answer(text)
    path = tmp_path / "box.geojson"

    with pytest.raises(RuntimeError, match=message):
        floodnet.fetch_open_data_box("abcd-1234", (-74, 40, -73, 41), path, limit=2)

    assert not path.exists()


# --- NOAA radar rain


def radar_file(
    value, row=2, col=1, shape=(4, 5), template=41, first=(41_000_000, 286_000_000)
):
    """Return a small MRMS file (gzipped GRIB2) with `value` mm in one square.

    Its north-west square is centered on `first`, in millionths of a degree north and
    east (41 N, 74 W unless given), and squares are 0.01 degree.
    """
    import gzip
    import struct

    from rasterio.io import MemoryFile

    # Stored as (value + 3) x 10, as MRMS does with its -3 for "missing".
    grid = np.full(shape, 30, dtype="uint16")
    grid[row, col] = round((value + 3) * 10)
    profile = {"driver": "PNG", "width": shape[1], "height": shape[0], "count": 1}
    with MemoryFile() as memory:
        with memory.open(dtype="uint16", **profile) as image:
            image.write(grid, 1)
        png = memory.read()

    def section(number, body):
        return struct.pack(">IB", len(body) + 5, number) + body

    corner = struct.pack(">II", *first)
    return gzip.compress(
        bytes(16)
        + section(3, bytes(41) + corner + bytes(18))
        + section(5, struct.pack(">IHfHHB", grid.size, template, -30.0, 0, 1, 16))
        + section(6, b"\xff")
        + section(7, png)
        + b"7777"
    )


def test_radar_square_is_read_in_inches():
    # Row 2, column 1 is centered on 40.98 N, 73.99 W.
    raw = radar_file(25.4)

    assert data._read_radar_square(raw, 40.983, -73.988) == pytest.approx(1.0)
    assert data._read_radar_square(raw, 41.0, -74.0) == 0


def test_radar_square_marked_missing_is_none():
    assert data._read_radar_square(radar_file(-3), 40.98, -73.99) is None


def test_radar_file_in_another_format_is_refused():
    with pytest.raises(ValueError, match="packed"):
        data._read_radar_square(radar_file(1, template=0), 40.98, -73.99)


def test_radar_rain_downloads_only_what_is_not_saved(monkeypatch, tmp_path):
    asked = []

    def fake(product, end_utc, latitude, longitude):
        asked.append((product, end_utc))
        return 0.5 if product.startswith("Multi") else 0.1

    monkeypatch.setattr(data, "_download_radar_square", fake)
    path = tmp_path / "radar.parquet"
    start = pl.datetime(2024, 1, 1, time_zone="UTC")
    start = pl.select(start).item()
    first = [(start, start + timedelta(hours=1))]

    rain = floodnet.load_radar_rain(path, 40.98, -73.99, first)

    # Four quarter hours and one hourly total, each filed under its end.
    assert len(asked) == 5
    assert rain["start_utc"][0] == start
    assert rain["radar_in"].to_list() == [0.1] * 4
    assert rain["hourly_in"].to_list() == [0.5] * 4

    asked.clear()
    both = [*first, (start + timedelta(hours=1), start + timedelta(hours=2))]
    assert floodnet.load_radar_rain(path, 40.98, -73.99, both).height == 8
    assert min(end for _, end in asked) > start + timedelta(hours=1)


def test_radar_map_adds_up_the_hours_and_is_saved(monkeypatch, tmp_path):
    asked = []

    def fake(url, timeout):
        asked.append(url)
        response = requests.Response()
        response.status_code = 200
        response._content = radar_file(25.4)
        return response

    monkeypatch.setattr(data.requests, "get", fake)
    path = tmp_path / "map.parquet"
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    window = (start, start + timedelta(hours=2))

    # Two columns by two rows of squares, the wet one in the south-west.
    rain = floodnet.load_radar_map(path, (-73.99, 40.98, -73.98, 40.99), *window)

    wet = rain.filter(pl.col("rain_in") > 0)
    assert rain.height == 4
    assert wet.rows() == [pytest.approx((40.98, -73.99, 2.0))]
    # Each hour's file is named by the hour's end.
    assert [url[-24:-9] for url in sorted(asked)] == [
        "20240101-010000",
        "20240101-020000",
    ]

    asked.clear()
    floodnet.load_radar_map(path, (-73.99, 40.98, -73.98, 40.99), *window)
    assert asked == []


def test_radar_map_keeps_the_grids_own_centers(monkeypatch, tmp_path):
    # NOAA's squares are centered on half-hundredths of a degree: 40.995 N, 73.995 W.
    raw = radar_file(25.4, first=(40_995_000, 286_005_000))
    monkeypatch.setattr(data, "_download_radar", lambda *job: raw)
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    window = (start, start + timedelta(hours=1))
    box = (-73.993, 40.966, -73.976, 40.993)

    rain = floodnet.load_radar_map(tmp_path / "map.parquet", box, *window)

    # Row 2, column 1 of the file, wherever the box's edges fall.
    wet = rain.filter(pl.col("rain_in") > 0)
    assert wet.rows() == [pytest.approx((40.975, -73.985, 1.0))]
    assert rain["latitude"].max() == pytest.approx(40.995)
    assert rain["longitude"].min() == pytest.approx(-73.995)


def test_radar_map_refuses_a_missing_hour(monkeypatch, tmp_path):
    monkeypatch.setattr(data, "_download_radar", lambda *job: None)
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)

    with pytest.raises(RuntimeError, match="no radar map"):
        floodnet.load_radar_map(
            tmp_path / "map.parquet",
            (-74, 40.98, -73.99, 41),
            start,
            start + timedelta(hours=1),
        )


# --- the corner model's geometry, from the saved terrain files


def test_corner_parts_agree_with_the_lessons():
    corner = floodnet.load_corner(Path(__file__).parent.parent / "data" / "terrain")

    # Notebook 15: the dip holds water 29 in deep before it spills.
    assert corner["rim_in"] == 29
    depths, areas = zip(*corner["storage_curve"])
    assert depths[0] == areas[0] == 0
    assert list(areas) == sorted(areas)
    assert 0 < corner["least_acres"] < corner["most_acres"]
    flows = [flow for _, flow in corner["inlet_curve"]]
    assert flows[0] == 0 and flows == sorted(flows)
