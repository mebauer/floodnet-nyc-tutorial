"""Elevation and land-cover downloads, tested on small made-up rasters."""

import json
import zlib

import numpy as np
import pytest

import floodnet
from floodnet import data

rasterio = pytest.importorskip("rasterio")

from rasterio.io import MemoryFile  # noqa: E402
from rasterio.transform import from_origin  # noqa: E402
from shapely.geometry import box  # noqa: E402

TIFF = {"Content-Type": "image/tiff"}


def heights_ft(bbox):
    """Return made-up ground on whole hundredths of a foot, unlike in every cell."""
    x0, y0, x1, y1 = bbox
    cols, rows = np.meshgrid(np.arange(x0, x1), np.arange(y1, y0, -1))
    return 10 + (cols % 100) / 100 + (rows % 100) / 10


def as_tiff(values, bbox, crs="EPSG:2263"):
    """Return `values` as the bytes of a GeoTIFF covering `bbox`."""
    cell = (bbox[2] - bbox[0]) / values.shape[1]
    with MemoryFile() as memory:
        with memory.open(
            driver="GTiff",
            height=values.shape[0],
            width=values.shape[1],
            count=1,
            dtype="float32",
            crs=crs,
            nodata=-9999,
            transform=from_origin(bbox[0], bbox[3], cell, cell),
        ) as dst:
            dst.write(values.astype("float32"), 1)
        return memory.read()


@pytest.fixture
def dem_server(monkeypatch, fake_response):
    """Answer elevation requests in metres, as the state's server does.

    Set `change` in the returned dict to a function that alters the heights (ft)
    before they are sent. `requests` lists the parameters of each request.
    """
    server = {"requests": [], "change": lambda feet: feet}

    def get(url, params, **kwargs):
        server["requests"].append(params)
        bbox = [int(v) for v in params["bbox"].split(",")]
        metres = server["change"](heights_ft(bbox)) * floodnet.M_PER_FT
        return fake_response(content=as_tiff(metres, bbox), headers=TIFF)

    monkeypatch.setattr(data, "_get", get)
    return server


# --- fetch_dem_window


def test_dem_window_is_saved_as_served_and_reused(dem_server, tmp_path):
    path = tmp_path / "dem.tif"

    floodnet.fetch_dem_window(1000.4, 2000.4, 10, path)
    _, params = floodnet.fetch_dem_window(1002, 2000, 10, path)

    assert len(dem_server["requests"]) == 1
    # The second request is 2 ft away, so it gets the saved window.
    assert params["bbox"] == "990,1990,1010,2010"
    with rasterio.open(path) as src:
        metres = src.read(1)
    expected = heights_ft((990, 1990, 1010, 2010)) * floodnet.M_PER_FT
    assert metres == pytest.approx(expected, abs=1e-4)


def test_dem_window_too_large_is_refused_before_any_request(dem_server, tmp_path):
    with pytest.raises(ValueError, match="Refused"):
        floodnet.fetch_dem_window(1000, 2000, 5000, tmp_path / "dem.tif")

    assert dem_server["requests"] == []


def test_dem_window_with_missing_cells_is_not_kept(dem_server, tmp_path):
    dem_server["change"] = lambda feet: np.full_like(feet, -9999 / floodnet.M_PER_FT)

    with pytest.raises(RuntimeError, match="no-data"):
        floodnet.fetch_dem_window(1000, 2000, 10, tmp_path / "dem.tif")

    assert list(tmp_path.iterdir()) == []


def test_dem_window_rejects_an_error_sent_as_json(monkeypatch, fake_response, tmp_path):
    reply = fake_response("{}", headers={"Content-Type": "application/json"})
    monkeypatch.setattr(data, "_get", lambda *args, **kwargs: reply)

    with pytest.raises(RuntimeError, match="Expected a GeoTIFF"):
        floodnet.fetch_dem_window(1000, 2000, 10, tmp_path / "dem.tif")


# --- fetch_dem_area

BOUNDS = (1000, 2000, 1012, 2006)


def test_dem_area_is_averaged_in_feet_across_tiles(dem_server, tmp_path):
    path = tmp_path / "area.tif"

    # Tiles of at most 6 ft, so the area takes two.
    _, sidecar = floodnet.fetch_dem_area(BOUNDS, 3, path, max_px=6)
    floodnet.fetch_dem_area(BOUNDS, 3, path, max_px=6)

    assert len(dem_server["requests"]) == len(sidecar["tiles"]) == 2
    with rasterio.open(path) as src:
        saved = src.read(1)
    blocks = heights_ft(BOUNDS).reshape(2, 3, 4, 3).mean(axis=(1, 3))
    assert saved == pytest.approx(blocks, abs=1e-4)


def test_dem_area_leaves_water_missing(dem_server, tmp_path):
    def flood_one_cell(feet):
        feet[0, 0] = 0.2 / floodnet.M_PER_FT
        return feet

    dem_server["change"] = flood_one_cell
    path = tmp_path / "area.tif"

    _, sidecar = floodnet.fetch_dem_area(BOUNDS, 3, path, water_below_ft=1)

    assert sidecar["tiles"][0]["water_cells"] == 1
    with rasterio.open(path) as src:
        # One water cell makes its whole block missing, and no other.
        assert np.argwhere(np.isnan(src.read(1))).tolist() == [[0, 0]]


def test_dem_area_in_the_wrong_units_is_refused(dem_server, tmp_path):
    # Heights already in feet, converted again.
    dem_server["change"] = lambda feet: feet / floodnet.M_PER_FT

    with pytest.raises(RuntimeError, match="off the hundredths"):
        floodnet.fetch_dem_area(BOUNDS, 3, tmp_path / "area.tif")

    assert list(tmp_path.iterdir()) == []


def test_saved_dem_area_is_not_reused_for_another_request(dem_server, tmp_path):
    path = tmp_path / "area.tif"
    floodnet.fetch_dem_area(BOUNDS, 3, path)

    with pytest.raises(RuntimeError, match="another request"):
        floodnet.fetch_dem_area(BOUNDS, 6, path)


@pytest.mark.parametrize(
    ("bounds", "options", "message"),
    [
        ((1000.5, 2000, 1012, 2006), {}, "whole feet"),
        ((1000, 2000, 1013, 2006), {}, "multiples"),
        (BOUNDS, {"resample": "median"}, "resample"),
        ((0, 0, 30_000, 30_000), {}, "Refused"),
    ],
)
def test_bad_dem_area_requests_are_never_sent(
    dem_server, tmp_path, bounds, options, message
):
    with pytest.raises(ValueError, match=message):
        floodnet.fetch_dem_area(bounds, 3, tmp_path / "area.tif", **options)

    assert dem_server["requests"] == []


# --- Land cover


def deflated_raster(blocks, magic=data.LAND_COVER_MAGIC, header_bytes=100):
    """Return `blocks` (rows, cols, 4, 4) laid out and compressed as published."""
    raw = magic.ljust(header_bytes, b"\x00") + blocks.astype(np.uint8).tobytes()
    squeeze = zlib.compressobj(wbits=-15)
    return squeeze.compress(raw) + squeeze.flush()


@pytest.mark.parametrize("chunk_bytes", [1, 7, 10_000])
@pytest.mark.parametrize("cap_bytes", [5, 10_000])
def test_window_is_cut_from_a_compressed_raster(chunk_bytes, cap_bytes):
    raster = np.arange(12 * 20).reshape(12, 20)
    # Three rows of five 4 x 4 blocks.
    blocks = raster.reshape(3, 4, 5, 4).transpose(0, 2, 1, 3)
    stream = deflated_raster(blocks)
    chunks = [stream[i : i + chunk_bytes] for i in range(0, len(stream), chunk_bytes)]

    window, largest = data._inflate_window(
        chunks,
        3,
        6,
        (6, 9),
        n_block_cols=5,
        header_bytes=100,
        block=4,
        cap_bytes=cap_bytes,
    )

    assert window.tolist() == raster[3:9, 6:15].tolist()
    assert largest <= cap_bytes


@pytest.mark.parametrize(
    ("chunks", "message"),
    [
        ([deflated_raster(np.zeros((1, 1, 4, 4)), magic=b"x" * 26)], "start"),
        ([deflated_raster(np.zeros((1, 1, 4, 4)))], "ended before"),
        ([b"\xff" * 50], "deflate"),
    ],
)
def test_changed_land_cover_file_is_refused(chunks, message):
    with pytest.raises(RuntimeError, match=message):
        data._inflate_window(chunks, 0, 0, (8, 8), 2, 100, block=4)


def test_land_cover_window_is_widened_to_whole_cells():
    ox, oy = data.LAND_COVER_ORIGIN

    row0, col0, shape, corner = data._land_cover_window(
        (ox + 10.2, oy - 20.2, ox + 11.1, oy - 19.9)
    )

    assert (row0, col0, shape) == (39, 20, (2, 3))
    assert corner == pytest.approx((ox + 10, oy - 19.5))


def test_land_cover_window_outside_the_city_is_refused():
    with pytest.raises(ValueError, match="extent"):
        data._land_cover_window((0, 0, 10, 10))


@pytest.fixture
def land_cover():
    """Return a 10 x 10 ft window whose left half is a building, and its shapes."""
    array = np.full((20, 20), 6, np.uint8)
    array[:, :10] = 5
    transform = from_origin(0, 10, 0.5, 0.5)
    return array, transform, box(0, 0, 10, 10), [box(0, 0, 5, 10)]


def test_land_cover_that_lines_up_with_the_buildings_passes(land_cover):
    assert data._check_land_cover(*land_cover) == 1


def test_misplaced_or_damaged_land_cover_is_refused(land_cover):
    array, transform, area, _ = land_cover

    with pytest.raises(RuntimeError, match="footprint area"):
        data._check_land_cover(array, transform, area, [box(5, 0, 10, 10)])
    with pytest.raises(RuntimeError, match="No building"):
        data._check_land_cover(array, transform, area, [box(50, 50, 60, 60)])
    with pytest.raises(RuntimeError, match="no-data"):
        data._check_land_cover(array * 0, transform, area, [area])
    with pytest.raises(RuntimeError, match="isn't a land-cover class"):
        data._check_land_cover(array + 9, transform, area, [area])


def test_land_cover_area_is_saved_and_reused(monkeypatch, land_cover, tmp_path):
    array, _, _, _ = land_cover
    ox, oy = data.LAND_COVER_ORIGIN
    bounds = (ox + 100, oy - 110, ox + 110, oy - 100)
    area, roofs = box(*bounds), [box(ox + 100, oy - 110, ox + 105, oy - 100)]
    reads = []

    def read(*args):
        reads.append(args)
        return array, 1 << 20

    monkeypatch.setattr(data, "_open_land_cover_zip", lambda timeout: 0)
    monkeypatch.setattr(data, "_read_land_cover_window", read)
    # The space on the test computer's disk shouldn't matter.
    options = {"min_free_gb": 0}
    path = tmp_path / "cover.tif"

    first = floodnet.fetch_land_cover_area(bounds, path, area, roofs, **options)
    second = floodnet.fetch_land_cover_area(bounds, path, area, roofs, **options)

    assert len(reads) == 1
    assert first == second
    assert first[1]["aligned_share"] == 1
    assert json.loads(path.with_suffix(".json").read_text())["window"]["row0"] == 200
    with rasterio.open(path) as src:
        assert (src.read(1) == array).all()


def test_land_cover_area_too_large_is_refused(tmp_path):
    ox, oy = data.LAND_COVER_ORIGIN

    # The `no_network` fixture would fail this test if a request were sent.
    with pytest.raises(ValueError, match="Refused"):
        floodnet.fetch_land_cover_area(
            (ox, oy - 20_000, ox + 20_000, oy), tmp_path / "cover.tif", None, []
        )
