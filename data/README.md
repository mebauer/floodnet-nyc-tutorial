# Data

The files the notebooks read. Each table says what a file holds and where it
comes from. **Downloaded** files hold the publisher's data, sometimes trimmed to
an area or saved in another format. **Computed** files are worked out by a
notebook.

Before drawing conclusions from the data, read [METHODS.md](../METHODS.md)
(FloodNet) and [ENGINEERING.md](../ENGINEERING.md) (rain, tides and terrain).
For more datasets to explore, see [DATASETS.md](../DATASETS.md).

| Where | What | Saved by |
|---|---|---|
| This folder | FloodNet's flood events and sensors, their documentation, and borough outlines | [Notebook 00](../notebooks/00-download-data.ipynb) |
| [`rainfall/`](rainfall/) | Rain-gauge records, radar rain and design rainfall | [Notebook 10](../notebooks/10-rainfall-data.ipynb) |
| [`tides/`](tides/) | Tide-gauge records and predictions | [Notebook 14](../notebooks/14-tides-and-flood-response.ipynb) |
| [`terrain/`](terrain/) | Elevation and street maps around one sensor, Carroll St/4th Av in Brooklyn | Notebooks [15](../notebooks/15-where-water-collects.ipynb), [16](../notebooks/16-where-water-comes-from.ipynb), [17](../notebooks/17-rainfall-to-runoff.ipynb) and [18](../notebooks/18-how-water-leaves-the-street.ipynb) |
| [`swmm/`](swmm/) | A small stormwater model of the same corner | [Notebook 19](../notebooks/19-first-swmm-model.ipynb) |

## FloodNet and borough files

FloodNet updates its data about every two weeks. `manifest.json` gives the date
of the copy saved here. Flood times are in UTC.

| File | What it holds | Source |
|---|---|---|
| `flood-events.csv` | One row per flood event at a sensor, with its depth over time | Downloaded: NYC Open Data [`aq7i-eu5q`](https://data.cityofnewyork.us/d/aq7i-eu5q) |
| `sensor-metadata.csv` | One row per sensor: location, install and removal dates, tidal or not. Joins to the events on `sensor_id` | Downloaded: NYC Open Data [`kb2e-tjy3`](https://data.cityofnewyork.us/d/kb2e-tjy3) |
| `Flood Events_Data Dictionary.xlsx` | What each column means | Downloaded: attached to the FloodNet data |
| `Floodnet_Open_Data_-_Data_Description_03.05.2026.pdf` | How FloodNet collects and checks the data, and its limits | Downloaded: attached to the FloodNet data |
| `manifest.json` | When each FloodNet dataset was last updated and downloaded | Saved by notebook 00 |
| `event-log.csv` | When this project first saw each event. It builds up with every download, so **don't delete it**: downloading again can't recreate it | Computed |
| `boroughs.parquet` | Borough outlines, for maps | Downloaded: NYC Open Data [`gthc-hcne`](https://data.cityofnewyork.us/d/gthc-hcne) |

## `rainfall/`

`retrieved.json` gives the download dates.

| File | What it holds | Source |
|---|---|---|
| `hourly-qc.parquet` | Hourly rain at every gauge, cleaned and in inches. **The one to use for hourly rain** | Computed from the two hourly files below |
| `mesonet-raw.parquet` | Hourly rain at NYS Mesonet stations, as sent. Units change from millimetres to inches partway through | Downloaded: [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/) |
| `asos-hourly.parquet` | Hourly rain at Central Park, LaGuardia and JFK | Downloaded: Iowa Environmental Mesonet |
| `asos-5min.parquet` | Five-minute rain at LaGuardia and JFK | Computed from one-minute records, Iowa Environmental Mesonet |
| `carroll-st-radar.parquet` | Radar rain at the Carroll St/4th Av sensor, every 15 minutes, for the storms in notebooks 19 and 20 only. `radar_in` is radar alone; `hourly_in` is the whole hour's total, corrected with gauges | Downloaded: NOAA [MRMS](https://registry.opendata.aws/noaa-mrms-pds/), one grid square kept |
| `carroll-st-radar-map-2026-08-23.parquet` | Radar rain over the whole city for the storm of August 23, 2026, one total per 1 km square, corrected with gauges | Computed from NOAA [MRMS](https://registry.opendata.aws/noaa-mrms-pds/) hourly totals (notebook 20) |
| `radar-hours-2026-07-18/` | Radar rain over the whole city for four hours of the storm of July 18, 2026: one file per hour, named by the hour it ends (UTC), one total per 1 km square, corrected with gauges. Used in notebook 10 | Computed from NOAA [MRMS](https://registry.opendata.aws/noaa-mrms-pds/) hourly totals |
| `atlas14-central-park.csv` | Design rainfall depths at Central Park, by duration and return period | Downloaded: [NOAA Atlas 14](https://hdsc.nws.noaa.gov/pfds/) |
| `atlas14-60min-by-gauge.csv` | The 60-minute design depths at each gauge | Downloaded: NOAA Atlas 14 |
| `examples/` | Small sample downloads shown in the lesson | Downloaded: Iowa Environmental Mesonet |

## `tides/`

Water levels are in feet above NAVD88, the national height reference.
`retrieved.json` gives the download date.

| File | What it holds | Source |
|---|---|---|
| `hourly.parquet` | Observed water level, on the hour | Computed from [NOAA](https://tidesandcurrents.noaa.gov/) and [USGS](https://waterdata.usgs.gov/) 6-minute records |
| `high-waters.parquet`, `low-waters.parquet` | Each observed high and low water | Computed from the same records |
| `predicted-hourly.parquet`, `predicted-high-waters.parquet` | Hourly levels and high waters of NOAA's predicted tide, which leaves out the weather | Computed from NOAA's 6-minute predictions |
| `noaa-datums.csv` | NOAA's published tidal datums, converted to NAVD88 | Downloaded: NOAA |
| `noaa-monthly-means.csv` | NOAA's monthly mean higher high water | Downloaded: NOAA |
| `noaa-high-low-2024-01.csv` | NOAA's high and low waters for January 2024, used to check ours | Downloaded: NOAA |
| `examples/` | Small sample downloads shown in the lesson | Downloaded: NOAA and USGS |

## `terrain/`

Files starting `carroll-st-wide-` cover the larger area studied from notebook 16
on; the other `carroll-st-` files cover a smaller area around the sensor. A
`.json` file beside a `.tif` records where and when it was downloaded.

**Elevation and results**

| File | What it holds | Source |
|---|---|---|
| `carroll-st-dem-2017-m.tif` | Ground elevation around the sensor, in **metres** | Downloaded: [NYS 2017 elevation service](https://elevation.its.ny.gov/arcgis/rest/services/NYC_TopoBathymetric_2017_1_meter/ImageServer) (notebook 15) |
| `carroll-st-wide-dem-2017-3ft.tif` | Ground elevation over the larger area, in **feet**, averaged to 3 ft cells | Downloaded: the same service (notebook 16) |
| `carroll-st-dip-storage.csv` | How much water the street's dip holds at each depth | Computed (notebook 15) |
| `carroll-st-wide-contributing-area.geojson` | The area whose surface water could drain to the dip | Computed (notebook 16) |

**Street maps**, all downloaded from NYC Open Data

| Files | What they hold | Source |
|---|---|---|
| `carroll-st-buildings.geojson`, `carroll-st-wide-buildings.geojson` | Building outlines | [`5zhs-2jue`](https://data.cityofnewyork.us/d/5zhs-2jue) |
| `carroll-st-curbs.geojson`, `carroll-st-wide-curbs.geojson` | Curb lines | [`5xvt-8cbk`](https://data.cityofnewyork.us/d/5xvt-8cbk) |
| `carroll-st-catch-basins.geojson`, `carroll-st-wide-catch-basins.geojson` | Catch basins | [`2w2g-fk3i`](https://data.cityofnewyork.us/d/2w2g-fk3i) |
| `carroll-st-centerline.geojson`, `carroll-st-wide-centerline.geojson` | Street centerlines | [`inkn-q76z`](https://data.cityofnewyork.us/d/inkn-q76z) |
| `carroll-st-spot-elevations.geojson` | Spot heights at the centre of the road | [`9uxf-ng6q`](https://data.cityofnewyork.us/d/9uxf-ng6q) |
| `carroll-st-wide-hydrography.geojson` | Open water, such as the Gowanus Canal | [`pjs3-c3z5`](https://data.cityofnewyork.us/d/pjs3-c3z5) |
| `carroll-st-wide-roadbed.geojson` | Paved roadway | [`i36f-5ih7`](https://data.cityofnewyork.us/d/i36f-5ih7) |
| `carroll-st-wide-sidewalk.geojson` | Sidewalks | [`52n9-sdep`](https://data.cityofnewyork.us/d/52n9-sdep) |
| `carroll-st-outfalls.geojson` | Sewer outfalls | [`8rjn-kpsh`](https://data.cityofnewyork.us/d/8rjn-kpsh) |
| `carroll-st-green-infrastructure.geojson` | Rain gardens and other green infrastructure | [`df32-vzax`](https://data.cityofnewyork.us/d/df32-vzax) |

**Kept from earlier versions**, not used by the current notebooks

| File | What it holds | Source |
|---|---|---|
| `carroll-st-wide-scout-10ft.tif` | A coarse first look at the terrain, in feet | Downloaded: the 2017 elevation service |
| `carroll-st-wide-landcover-2017.tif` | Land cover, such as trees, roads and buildings | Downloaded: NYC Open Data [`he6d-2qns`](https://data.cityofnewyork.us/d/he6d-2qns) |
| `carroll-st-wide-runoff.csv` | Runoff estimates from an earlier notebook 17 | Computed |

## `swmm/`

The model of notebooks 19 and 20. Its sewer is assumed, not a record of the
city's pipes.

| File | What it holds | Source |
|---|---|---|
| `carroll-st-template.inp` | The SWMM model, with a `$name` where each value goes | Written by hand for this project; notebook 19 reads it |
| `carroll-st-baseline.json` | The starting value for each blank | Computed by notebook 19 |
| `carroll-st-storms.csv` | The storms that flooded the sensor (UTC), and whether each may tune the model or only test it | Computed by notebook 19 |
| `carroll-st-ida.inp` | A finished input file for Hurricane Ida, which opens in EPA's SWMM program | Computed by notebook 19 |

## Updating the data

`make refresh` downloads the latest FloodNet data and re-runs notebooks 01–09.
Rain and tide records catch up the next time notebooks 10 and 14 run, for
example with `make engineering`. Raw tide records are kept in `data/cache/`,
which isn't part of the repository.
