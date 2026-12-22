# Datasets to explore

Datasets on [NYC Open Data](https://opendata.cityofnewyork.us/) and elsewhere
for studying flooding alongside FloodNet. How the notebooks use data is
described in [METHODS.md](METHODS.md) for FloodNet and
[ENGINEERING.md](ENGINEERING.md) for everything else.

## FloodNet

| Dataset | Link | Why it's here |
|---|---|---|
| FloodNet: Street Flooding Events Measured by FloodNet Sensors | https://data.cityofnewyork.us/d/aq7i-eu5q | Quality-checked flood events at each sensor, from water deeper than 10 mm, with each event's depth over time. The observations every other dataset here is compared with |
| FloodNet: Sensor Deployment Metadata | https://data.cityofnewyork.us/d/kb2e-tjy3 | One row per sensor, with its location, install and removal dates, and whether it is tidally influenced. Joins to the flood events on `sensor_id` |

## Elevation, land cover and drainage

| Dataset | Link | Why it's here |
|---|---|---|
| Topobathymetric LiDAR Data (2017) | https://data.cityofnewyork.us/City-Government/Topobathymetric-LiDAR-Data-2017-/7sc8-jtbz/about_data | The 2017 LiDAR survey of land and shallow water, newer than the 2010 DEM. The 2017 products below come in one 180 GB download; single tiles are at https://finder.nyc.gov/orthoimagery |
| [Hydro-enforced DEM, unfilled (2017)](https://github.com/CityOfNewYork/nyc-geo-metadata/blob/main/Metadata/Metadata_HydroEnforcedElevationModelUnfilled.md) | https://data.cityofnewyork.us/City-Government/Topobathymetric-LiDAR-Data-2017-/7sc8-jtbz/about_data | Cut through culverts, keeping the low spots where street water pools. For flow paths, not elevations; in the 2017 download |
| [Hydroflattened DEM (2017)](https://github.com/CityOfNewYork/nyc-geo-metadata/blob/main/Metadata/Metadata_HydroflattenedDigitalElevationModel.md) | https://data.cityofnewyork.us/City-Government/Topobathymetric-LiDAR-Data-2017-/7sc8-jtbz/about_data | Bare earth with rivers and lakes flattened, the city's choice for reading elevations. In the 2017 download |
| [Base Bare Earth DEM (2017)](https://github.com/CityOfNewYork/nyc-geo-metadata/blob/main/Metadata/Metadata_BareEarthDigitalElevationModel.md) | https://data.cityofnewyork.us/City-Government/Topobathymetric-LiDAR-Data-2017-/7sc8-jtbz/about_data | Ground surface with buildings and trees removed, the 2017 version of the 1 foot DEM. In the 2017 download |
| [Hydro-enforced DEM, filled (2017)](https://github.com/CityOfNewYork/nyc-geo-metadata/blob/main/Metadata/Metadata_HydroEnforcedElevationModelFilled.md) | https://data.cityofnewyork.us/City-Government/Topobathymetric-LiDAR-Data-2017-/7sc8-jtbz/about_data | Low spots filled so every cell drains downhill, for tracing flow paths and contributing areas. Can't show ponding; in the 2017 download |
| [Highest Hit Digital Surface Model (2017)](https://github.com/CityOfNewYork/nyc-geo-metadata/blob/main/Metadata/Metadata_HighestHitDigitalSurfaceModel.md) | https://data.cityofnewyork.us/City-Government/Topobathymetric-LiDAR-Data-2017-/7sc8-jtbz/about_data | Top surface including buildings and trees. Minus the bare earth, it shows where water can't go; in the 2017 download |
| NYC TopoBathymetric 2017 elevation service (NYS ITS) | https://elevation.its.ny.gov/arcgis/rest/services/NYC_TopoBathymetric_2017_1_meter/ImageServer | The city's 2017 bare-earth DEM (hydroflattened), 1 ft cells, served by the state so a small square can be cut out (`exportImage`) instead of downloading the whole survey. Heights are in metres above NAVD88, although the city's metadata gives feet; divide by 0.3048. Used by notebook 15, and by notebook 16, which fetches it in 1 ft tiles and averages them to 3 ft |
| 1 foot Digital Elevation Model (DEM) | https://data.cityofnewyork.us/City-Government/1-foot-Digital-Elevation-Model-DEM-/dpc8-z3jc/about_data | Bare-earth ground surface from 2010 LiDAR. Shows where water runs and pools around a sensor |
| 1 foot Digital Elevation Model (DEM) Integer Raster | https://data.cityofnewyork.us/City-Government/1-foot-Digital-Elevation-Model-DEM-Integer-Raster/7kuu-zah7/about_data | The 2010 DEM rounded to whole feet. Too coarse for street-scale depths |
| NYC Planimetric Database: Elevation Points | https://data.cityofnewyork.us/Transportation/NYC-Planimetric-Database-Elevation-Points/9uxf-ng6q/about_data | Spot elevations from the city's planimetric map ([capture rules](https://github.com/CityOfNewYork/nyc-planimetrics/blob/master/Capture_Rules.md)). A point check on the raster surfaces |
| Land Cover Raster Data (2017), 6 in resolution | https://data.cityofnewyork.us/Environment/Land-Cover-Raster-Data-2017-6in-Resolution/he6d-2qns/about_data | Eight surface classes, including roads, buildings and other impervious. Shows how much ground around a sensor sheds rain. Published only as one 1.3 GB zip (97.7 GB unpacked), so notebook 17 streams it once and keeps a small clip (`floodnet.fetch_land_cover_area`) |
| DEP's Citywide Parcel-Based Impervious Area GIS Study | https://data.cityofnewyork.us/City-Government/DEP-s-Citywide-Parcel-Based-Impervious-Area-GIS-St/uex9-rfq8/about_data | DEP's survey of every tax parcel's surfaces and percent impervious (about 4.6 GB). Streets aren't parcels, so the roadway is likely not covered |
| Building Footprints (BUILDING) | https://data.cityofnewyork.us/d/5zhs-2jue | Building outlines with ground elevation and roof height. Raised into a bare-earth DEM, they make water flow around blocks |
| [Centerline](https://github.com/CityOfNewYork/nyc-geo-metadata/blob/main/Metadata/Metadata_StreetCenterline.md) (CSCL) | https://data.cityofnewyork.us/d/inkn-q76z | The street network, one line per roadway, with width and grade level, updated weekly. Draped over a DEM, it shows which streets drain toward a sensor |
| NYC Planimetric Database: Roadbed | https://data.cityofnewyork.us/d/i36f-5ih7 | The paved roadway, inside the edge of pavement, from 2022–23 imagery. With the sidewalks it marks the right-of-way, where runoff always reaches the street; notebook 17 uses it to find pavement hidden under street trees |
| NYC Planimetric Database: Sidewalk | https://data.cityofnewyork.us/d/52n9-sdep | Paved sidewalks in the right-of-way, from 2022–23 imagery; tree pits were not cut out when they were drawn ([capture rules](https://github.com/CityOfNewYork/nyc-planimetrics/blob/master/Capture_Rules.md)). Used by notebook 17 with the roadbed |
| NYC Planimetric Database: Curbs | https://data.cityofnewyork.us/d/5xvt-8cbk | Curb lines between roadway and sidewalk, without heights. Shows whether a sensor is over the road or the sidewalk, and where curbs steer water |
| NYC Planimetric Database: Hydrography | https://data.cityofnewyork.us/d/pjs3-c3z5 | Outlines of open water: rivers, canals, basins and ponds. Marks where surface water leaves a terrain map; notebook 16 uses the Gowanus Canal as an outlet |
| NYCDEP Citywide Catch Basins | https://data.cityofnewyork.us/d/2w2g-fk3i | Locations of more than 150,000 catch basins, without size or capacity. Shows how many drains serve a sensor's street |
| DEP Green Infrastructure Map (All Layers) | https://data.cityofnewyork.us/d/h3ce-uahi | DEP's map of every green infrastructure layer in one place. Useful for browsing before downloading single layers |
| DEP Green Infrastructure (Point Layer) | https://data.cityofnewyork.us/d/df32-vzax | Rain gardens, bioswales and porous pavement that catch runoff before it reaches the sewer. Includes type, size, status, sewer type and the outfall each one drains to; notebook 18 uses the last two |
| DEP Green Infrastructure (Regulated Projects) | https://data.cityofnewyork.us/d/fm4z-qud6 | Stormwater controls that private developments are required to build. Same fields as the Point Layer |
| DEP Green Infrastructure (Porous Pavement Right of Way Practices) | https://data.cityofnewyork.us/d/n7f2-dyvt | Permeable pavement in streets and sidewalks, where sensors sit. Same fields as the Point Layer |
| DEP Green Infrastructure (Medians) | https://data.cityofnewyork.us/d/drep-uzs7 | Green infrastructure built in roadway medians. Same fields as the Point Layer |
| Municipal Separate Storm Sewer System (MS4) Data | https://data.cityofnewyork.us/d/j57c-rqtq | Storm sewer outfalls and the areas that drain to them. Covers only separately sewered areas, not the combined sewers that serve most of the city |
| Citywide Outfalls | https://data.cityofnewyork.us/d/8rjn-kpsh | Where sewers discharge, with type, size and receiving water. At tidal sites, high water can back up through outfalls into streets; notebook 18 maps the one near its sensor |
| Tidally Coordinated Shoreline | https://data.cityofnewyork.us/d/pawq-tjb4 | The low-tide shoreline from the 2017 LiDAR. The edge a tidal flood spreads in from |
| NYC Planimetric Database: Hydrography Structures | https://data.cityofnewyork.us/d/6hbv-tek4 | About 1,000 seawalls, plus piers and jetties, each with an elevation in feet. A seawall's height decides when a tide tops it, but the datum and what the elevation measures aren't documented |

## Rainfall

| Dataset | Link | Why it's here |
|---|---|---|
| NYS Mesonet hourly rainfall (five NYC stations) | https://mesonet.agron.iastate.edu/request/dcp/fe.phtml | Real-time hourly totals at five NYC stations, via the Iowa Environmental Mesonet. Not quality-controlled, and switched from millimetres to inches in late 2024 |
| NYS Mesonet and NYC Micronet five-minute data | https://nysmesonet.org/networks/nyc | FloodNet's recommended rain source, at five-minute resolution. The quality-controlled archive is available on request |
| ASOS hourly rainfall (Central Park, LaGuardia, JFK) | https://mesonet.agron.iastate.edu/request/download.phtml | Hourly rain at three National Weather Service stations, via the Iowa Environmental Mesonet. Each hour runs from :51 to :51 |
| ASOS one-minute rainfall (LaGuardia, JFK) | https://mesonet.agron.iastate.edu/request/asos/1min.phtml | One-minute rain, fine enough to time the 15-minute bursts behind street flooding. Has gaps and occasional spurious rain |
| NOAA Multi-Radar/Multi-Sensor (MRMS) rainfall | https://registry.opendata.aws/noaa-mrms-pds/ | Radar rainfall on a 1 km grid every 2 minutes, giving rain at every sensor. Can be biased in heavy downpours, so it complements gauges rather than replacing them |
| NOAA Atlas 14 precipitation frequency | https://hdsc.nws.noaa.gov/pfds/ | Design rainfall depths by duration and return period. Shows how rare a storm was |

## Tides

| Dataset | Link | Why it's here |
|---|---|---|
| NOAA tide gauges: The Battery, Kings Point, Sandy Hook | https://tidesandcurrents.noaa.gov/stationhome.html?id=8518750 | Six-minute water levels in feet above NAVD88, and the predicted tide. The link is The Battery; Kings Point is station 8516945 and Sandy Hook 8531680 |
| USGS tide gauges: Jamaica Bay at Inwood, Rockaway Inlet, East Rockaway Inlet | https://waterdata.usgs.gov/monitoring-location/USGS-01311850/ | Six-minute water levels in feet above NAVD88 in Jamaica Bay and its inlets. The link is Inwood; Rockaway Inlet is site 01311875 and East Rockaway Inlet 01311145 |

## Modeled flood hazards

Model outputs and mapped estimates of flood extent, not observations.

| Dataset | Link | Why it's here |
|---|---|---|
| NYC Stormwater Flood Maps | https://data.cityofnewyork.us/d/9i7c-xyvv | DEP's modeled rain flooding at 4 in and 1 ft for moderate (2.13 in/hr) and extreme (3.66 in/hr) storms, with and without sea level rise. The method is in the [Stormwater Resiliency Plan](https://www.nyc.gov/assets/orr/pdf/publications/stormwater-resiliency-plan.pdf), Appendix B |
| Sandy Inundation Zone | https://data.cityofnewyork.us/d/uyj8-7rv5 | The area of the city flooded by Hurricane Sandy in 2012. A mapped past event, not a forecast |
