# Engineering methods and data caveats

How the Engineering notebooks (10–20) define their terms and choose their
parameters when they add other data and methods to FloodNet's: rain and tide
gauges, terrain, land cover, runoff, drainage and a stormwater model.

[METHODS.md](METHODS.md) comes first. It covers FloodNet's own data, and its
Approach applies here too. Terms such as *event*, *flood* and "Time at the
sensor" are defined there, and so are caveats 1–11; the numbering continues
here with 12–20.

## Definitions and parameters

### Rain and tide gauges (notebooks 10–14)

The Engineering notebooks bring in rain gauges and tide gauges. Their rules
follow the same practice: each has a basis, and judgment calls are checked at
another value in the notebook that uses them. Caveats 12–14 cover the data
themselves.

| Term | Rule | Basis | Where |
|---|---|---|---|
| Rain gauge for a sensor | The nearest of eight hourly gauges (five NYS Mesonet standard stations, and the ASOS stations at Central Park, LaGuardia and JFK) by straight-line distance | **Judgment call:** the nearest gauge is the usual default; notebook 10 estimates how well a gauge at that distance tracks rain at the sensor. See caveat 12 | `floodnet.nearest_gauge`; notebooks 10, 12, 13, 14, 17, 19, 20 |
| Hourly rainfall | Mesonet: clock-hour totals, labelled by the hour's end. ASOS: routine METAR `p01i`, which covers :51 to :51 and is assigned to the next clock hour, 9 minutes off the Mesonet's hours | Source conventions (NWS ASOS User's Guide; IEM HADS archive) | `floodnet.download_mesonet_hourly`, `floodnet.download_asos_hourly`; notebook 10; notebook 11 Appendix B2; notebook 12; notebook 13 (hourly bars, section 1); notebook 17 section 5 |
| Rain event | A run of wet intervals at one gauge, separated from the next by at least 6 h without rain, totalling at least 0.1 in. Missing intervals count as dry when splitting and are counted per event | 6 h minimum interevent time (Driscoll et al. 1989); 0.1 in is the "measurable storm event" of the federal stormwater sampling rule (40 CFR 122.21(g)(7)(ii)). Notebook 10 prints event counts at 3 h and 12 h | `floodnet.rain_events`; notebooks 10, 11, 13 and 17; notebook 12 sections 1, 3 |
| Peak intensity | Largest rain total in a fixed 15- or 60-minute window aligned to the record's intervals, in in/hr. Hourly gauges give clock-hour maxima only | Fixed-interval maxima understate the true (sliding) maximum; the conventional factor for one clock hour is 1.13 on average (Hershfield 1961; Weiss 1964), but a single storm's ratio can be anywhere from 1 to above it. So where a storm is compared with a design value (NOAA Atlas 14 return periods, notebook 10), both the clock-hour value and the value × 1.13 are shown, as a range. Notebook 10 section 2 labels a depth with the two Atlas 14 return-period columns it falls between, without interpolating; a storm longer than an hour also gets its total, read at the next longer tabulated duration, which gives a floor ("at least"). Appendix A9 interpolates between columns on log scales, a display reading (**judgment call**) | notebooks 10–13 (notebook 10 sections 1 and 2) |
| Usable one-minute event | A rain event in the LaGuardia or JFK 5-minute record is used only if its total is within 25 % of the same gauge's hourly reports over the same hours, at least 95 % of its minutes were reported, and none of those hourly reports is missing. A 5-minute interval ending at t falls in the METAR hour labelled trunc(t + 5 min) + 1 h | **Judgment call:** the one-minute record has gaps and, at times, spurious rain (notebook 10 Appendix A4); the hourly reports from the same gauge are the reference. Notebook 11 Appendix B1 plots how many events pass | `floodnet.check_one_minute_events`; notebook 10 section 1 and Appendix A4, notebook 11 |
| Mesonet cleaning | Values below 0 or of 393 or more are missing-data codes and are dropped; each station's switch from millimetres to inches (late 2024) is the date that best fits its daily totals against the nearest ASOS gauge, using days with at least 0.2 in at that gauge (**judgment call:** enough rain for a ratio to mean something; notebook 10 suggests trying 0.5 in); rain reported inside the window where the unit can't be determined is set to missing | Physical bounds (rain is not negative; the world-record hourly rainfall is about 305 mm). The two units differ 25-fold, far more than daily rain differs between gauges a few kilometres apart | notebook 10 Appendix A2 |
| Inter-gauge correlation | Pearson correlation of hourly totals between two gauges, over hours when at least one recorded rain and both reported; fitted as ρ(d) = ρ₀ exp(−d/d₀), separately for May–September and October–April | Standard description of rainfall spatial dependence (Habib et al. 2001; Ciach & Krajewski 2006). Notebook 10 Appendix A6 repeats it with Spearman (rank) correlation and by network; only one pair of gauges is closer than about 5 km, so the curve's shape at short distances is assumed | notebook 10 section 3; Appendix A6 |
| Complete gauge day | A gauge's day counts only if it reported at least 23 of its 24 hours; in a gauge-to-gauge comparison of daily totals, both gauges must | **Judgment call:** a missing hour or two can't hide much of a day's rain; more would bias the comparison low | notebook 10 section 3 and Appendix A3 |
| Watching a rain event | A sensor counts as watching a rain event if it was installed before the event and not removed before it ended | Sensor metadata; assumes continuous operation (caveat 6), which dilutes effects toward none. **Judgment call:** notebook 13 Appendix D1 also compares counting only events between each sensor's first and last recorded event, which leans the other way (it keeps sites that do flood); conclusions rest on what both agree on. Notebook 13 splits each pair's outcome: a flood, a shallower event only (the sensor was recording), or no event recorded, inside or outside the sensor's recorded span (its first to last recorded event); coverage is unknown for the last two, which are never counted as dry. Its recorded-span check (Appendix D1) also keeps storms with a matched event, because a storm starts before the flood it causes and a sensor's first flood would otherwise fall outside the span. Results give the number of ET dates their floods' rain events started on ("storm dates") as a rough count of separate storms: one storm can span two dates, and two can share one | `floodnet.sensor_storm_pairs`; notebooks 12, 13 |
| Rain–flood match | A flood belongs to a rain event at the sensor's gauge if it starts between 1 h before the event starts and 3 h after it ends | **Judgment call:** the 1 h lead allows for rain reaching the sensor before the gauge; 3 h allows for slow-draining sites. Notebooks 12 and 13 (appendices) plot the flooded storms and the match rate with (0 h, 1 h) and (2 h, 6 h) windows | `floodnet.sensor_storm_pairs`; notebook 11; notebook 12 (sections 1–5, Appendix C); notebook 13 (sections 1–6, Appendix D2); notebook 17 section 5 |
| Time inside storm windows | For each flood at a non-tidal sensor, the share of the sensor's installed hours (install date to removal or data cutoff, hours its gauge reported) that fall inside the union of its gauge's "Rain–flood match" windows; averaged over floods. Compared with the share of floods matched to a rain event | Descriptive benchmark: what the match rate would be if floods fell at random times while sensors were installed. Not a probability: floods cluster in seasons and storms. The union means windows aren't counted twice where they overlap | notebook 13 section 5 |
| Delay after the burst | For one worked storm: time from the middle of the wettest 15 minutes at a one-minute gauge to a nearby sensor's flood peak (deepest profile reading); nearby means within 5 km of the gauge | **Judgment call** for nearby: notebook 10 shows how agreement between gauges falls with distance (caveat 12). Descriptive timing for one storm; no network-wide timing statistic is drawn, because few storms have one-minute rain near enough sensors, and hourly rain can't time a lag of minutes | notebook 11 section 4 |
| Toy street | A synthetic single-storage water balance used to teach, not fitted or applied to any sensor: runoff C·i·A arrives at once (C = 0.9, A = 1 acre), an inlet drains it up to a fixed capacity (1 ft³/s), and depth is stored volume ÷ the low spot's area (2,000 ft², flat-bottomed); one-minute steps. Its invented storm is 1 in over 60 min, rising and falling evenly (over 30 min in some of notebook 12's runs and in notebook 18). In notebook 12 the inlet can also drain into an invented sewer: one storage (2,000 ft³) that empties to its outfall at a fixed rate below the inlet's capacity (0.4 ft³/s) and starts empty or partly full; the inlet then passes no more than the sewer has room for. In notebook 18 one thing is changed at a time: half the inlet capacity, a sewer full at the start, or an outfall held at zero for 2 h to stand for high water | **Teaching example; the parameter values have no grounded basis** and describe no real street or sewer. The structure is the runoff side of SWMM's surface water balance (Rossman & Huber 2016, Eq. 3-1) and its ponded node (Rossman 2017, section 3.3.6), with the rational method's C·i·A inflow (ASCE & WEF 1992); the sewer is a lumped form of SWMM's nodes and conduits, where a node floods when the pipe below it is full (Rossman 2017, sections 3.3.5–3.3.7). Compared with observations on timing only, never on depth; notebook 12 compares them only by the shape of the response, never on depth or exact timing | `floodnet.toy_street`; notebook 11 sections 2–5; notebook 12 section 2; notebook 18 section 6 |
| Storm response at a sensor | For one sensor, every rain event at its gauge while it was installed ("Watching a rain event"), with the deepest reading of any event matched to it ("Rain–flood match"), a storm with no matched event is "no event recorded", never 0: the sensor may have been offline or the rain may have missed the street (caveats 6, 12) | No new parameter: combines the two rows it names. The match window is applied to every event (> 10 mm), and the deepest reading tells floods (≥ 4 in) apart | notebook 12 sections 1, 4 |
| Antecedent rain | For one storm, the rain at the sensor's rain gauge in the 1, 3 and 5 days before the storm's first wet hour began, the storm's own rain excluded; a window counts only if at least 23 hours per day of it reported | **Judgment call, no grounded basis yet:** a sewer that drains freely to its outfall empties within hours of the rain ending, so the 1-day window is the one closest to its state; the 3- and 5-day windows describe wet spells. Shown side by side rather than one chosen. The 6 h dry rule can split one weather system into several storms, so a window can hold the earlier part of the same system. The completeness rule is "Complete gauge day"'s. Descriptive only: wet spells and intense storms both cluster in late summer, gauge rain is not the sewer's state (caveats 4, 12), and storms with no event include storms the sensor missed (caveat 6) | notebook 12 section 4 |
| Rain bands | Rain–sensor pairs grouped by the storm total (0–0.5, 0.5–1, 1–2, ≥ 2 in) and the wettest hour (0–0.25, 0.25–0.5, 0.5–1, ≥ 1 in) at the gauge, with finer bins for the share-by-bin chart | **Judgment call, no grounded basis yet:** round numbers chosen to keep enough pairs in each band. Notebook 13 Appendix D3 re-draws the main comparisons with splits at 0.4 and 0.6 in (hour) and 1.5 and 2.5 in (total) | notebook 13 (sections 5 and 6, Appendix D3) |
| Tide gauge for a sensor | The nearest of six tide gauges with a NAVD88 tie (NOAA: The Battery, Kings Point, Sandy Hook; USGS: Jamaica Bay at Inwood, Rockaway Inlet, East Rockaway Inlet) by straight-line distance | **Judgment call:** distance ignores channels and inlets; notebook 14 prints each assignment and its distance and checks it against the timing of flood peaks relative to high water. NOAA's Bergen Point gauge (Kill Van Kull) has no published NAVD88 tie and is left out. See caveat 14 | `floodnet.nearest_gauge`; notebook 14 |
| High water | The highest 6-minute reading in each period the water is above its tidal-day (24.84 h) running mean; peaks less than 6.2 h apart merged, keeping the higher | Half the M2 period (as in "Separate tidal rise"); the running mean removes the tide but keeps surge. Notebook 14 Appendix E1 compares these with NOAA's own high/low product | `floodnet.high_waters`; notebook 14 |
| Gauge tracks site | A tidal sensor's gauge counts as tracking it if the interquartile range of its flood-peak offsets (flood peak minus the nearest gauge high water) is at most 2.07 h, a sixth of the M2 period, over at least 3 floods. Sensors that fail are left out of the flood-level comparisons | **Judgment call:** a gauge that represents a site should give it a consistent lag. Notebook 14 Appendix E2 prints the count at 1 h and 3 h | `floodnet.tide_peak_offsets`; notebook 14 sections 4 and 7 |
| Flooded high water | A gauge high water when the sensor recorded an event (or, for the flood level, a flood ≥ 4 in) overlapping the window from 3.1 h before to 3.1 h after it | 3.1 h is a quarter of the M2 period, so successive windows don't overlap. An event spanning several tides credits each one (caveat 3) | `floodnet.site_high_waters`; notebook 14 |
| Dry high water | A high water with no rain (< 0.01 in) at the sensor's rain gauge from 6 h before to 3.1 h after it | **Judgment call:** 6 h matches the rain-event gap; separates tide-only flooding from flooding where rain may have added water. 0.01 in is the gauges' resolution | `floodnet.site_high_waters`; notebook 14 |
| Street flood level | For one tidal sensor, its dry high waters grouped into 0.25 ft bands of gauge level; bands holding fewer than 3 high waters are not counted; the flood level is the lowest remaining band in which at least half of the high waters flooded the sensor (≥ 4 in), given only for sensors with ≥ 3 flooded dry high waters. It is a first crossing: bands above it can fall back below half | **Judgment call:** "more often than not": the lowest level at which the street flooded at least half the time. 0.25 ft is a display choice; the minimum of 3 as in "Minimum floods". The true trigger can sit anywhere in the band. Biased upward by sensor downtime (caveat 6). Notebook 14 Appendix E4 re-draws it with 0.5 ft bands and a ±2 h window | notebook 14 sections 5–7 |
| NOAA minor flood threshold | 0.04 × great diurnal range + 0.50 m above MHHW at the gauge | Sweet et al. (2018), NOAA's nationally consistent high-tide-flooding threshold. NOAA gauges: NOAA's published value (from its 1983–2001 epoch datums). USGS gauges have no published datums, so the formula is applied to their 2020–2026 record and labelled so; that version sits higher by the sea-level rise since the epoch, which overstates how far below it a site floods | `floodnet.minor_flood_thresholds`; notebook 14 sections 3, 6 and 7 |

### Terrain (notebooks 15–16)

Notebook 15 reads the ground around one sensor from NYC's 2017 elevation
model. Its baseline is the city's own method for the Stormwater Flood Maps
(Stormwater Resiliency Plan 2021, Appendix B): the same survey, buildings as
voids, and the Flood Maps' depth tiers. Notebook 16 traces where surface water
reaching that sensor's dip could come from, on a wider, coarser version of the
same elevation model. Caveat 15 covers the elevation data, caveat 16 what a
terrain contributing area can and can't say.

| Term | Rule | Basis | Where |
|---|---|---|---|
| Elevation model | NYC's 2017 bare-earth DEM (hydroflattened), 1 ft cells, as served by NYS ITS (`NYC_TopoBathymetric_2017_1_meter`) in metres above NAVD88 and converted back to feet by ÷ 0.3048; a 1,000 ft square around the sensor, nearest-neighbour; buildings (NYC building footprints) are voids | NYC DEM metadata; the 2017 LiDAR Technical Data Report (Quantum Spatial 2017) for accuracy (caveat 15). The conversion recovers the city's 0.01 ft values exactly, which is the units check: every height must land on a whole hundredth of a foot (notebook 15 section 2). Notebook 15 Appendix A3 also compares the city's road-centre spot heights: it passes if their median difference is under 1 ft (**judgment call:** a units error would show about 12 ft, a difference between surveys a fraction of a foot). Within the square it is the same surface as the hydro-enforced DEM the Flood Maps used, because no water crosses it. The square's size is a display choice, except where a spill is found only at its edge ("Ponding potential, spill depth"). Notebook 16 uses a 3 ft version over a wider window ("Elevation model, wide area") | `floodnet.fetch_dem_window`; notebook 15; notebook 16 (the corner at 1 ft) |
| Low spot | The lowest DEM cell, outside building footprints, within 50 ft of a sensor's published location, provided it lies inside the circle (more than 1 ft from its edge); otherwise there is no dip within 50 ft | **Judgment call:** about a sidewalk plus half a roadway, the area FloodNet's "lowest nearby point" plausibly refers to. Notebook 15 repeats it at 25 and 100 ft (Appendix A1) and checks it against the nearest DEP catch basin, since inlets are built at low points | notebook 15 section 4; notebook 16 section 1 |
| Sensor-to-low-spot difference (DEM) | DEM elevation at the sensor's published location minus at the low spot; also the range over cells within 10 ft of that location on the sidewalk side of the nearest curb line | DEM reading. **Judgment call:** 10 ft allows for the sensor's mounting point not being published; the sidewalk side because sensors hang over the sidewalk (caveat 1). Where the ground rises steeply behind the curb the range is wide and can't confirm an offset by containing it; notebook 15 Appendix A2 prints it at 3, 5 and 15 ft. **Judgment call:** whether the DEM agrees with FloodNet's offset is judged within 3 ft of the published location, allowing for a few feet of error in it; Appendix A2 shows 5 ft. Notebook 15 also prints the nearest sidewalk cell where the DEM gives FloodNet's offset | notebook 15 sections 4 and 6 |
| Ponding potential, spill depth | Cells at or below a level water surface connected (8-neighbour, buildings excluded) to the low spot, raised in 1 in steps; the dip spills at the first level whose wet area takes in a cell lower than the low spot or touches the edge of the square. Lower ground means the dip overflows into a neighbouring depression; the two pool together only once that one is full, which depends on its own way out, possibly beyond the square. The ground beyond the edge is unknown and could rise again, so a spill found only at the edge is a lower bound and is reported as "at least". The notebook prints which rule fired, where the dip overflows and what lies beyond. Spill depth is reported as the 1 in range it lies in; volume (and area) against depth is the dip's storage curve. The Flood Maps comparison counts the contiguous area where water would stand ≥ 4 in deep with the dip full | Depression storage by flat filling (Planchon & Darboux 2001), cross-checked by a priority-flood fill of the square (Barnes et al. 2014; notebook 15 Appendix A4), which shares the edge assumption, so it checks the calculation, not the rim. A level surface is a fair first approximation within one dip (caveat 11), not beyond it. Buildings as voids and the 4 in / 12 in tiers follow DEP's Flood Maps method (Stormwater Resiliency Plan 2021, Appendix B); its 0.25-acre minimum is quoted for comparison, not applied. 1 in steps are a display resolution. **Teaching estimate, not a flood extent** | notebook 15 section 5, which saves the storage curve that notebook 17 reads (`data/terrain/carroll-st-dip-storage.csv`) |
| Depth at the low spot (estimate) | Sensor depth plus the height difference, either FloodNet's `lowest_point_height_delta_inches` or the DEM's; compared with the spill depth as a range over both differences and the DEM's range within 3 ft of the published location | FloodNet's own example (data description; caveat 1). Assumes a level water surface between sensor and low spot; flowing water slopes, which makes the estimate rougher | notebook 15 section 6; notebook 17 section 1 (FloodNet's offset only) |
| Elevation model, wide area | The 2017 DEM over a fixed rectangle around a sensor, fetched as 1 ft tiles, each converted to feet and units-checked, then averaged over 3 × 3 cells to 3 ft; a 3 ft cell holding any missing 1 ft cell is missing. Cells below 1 ft NAVD88 are water and set missing, counted per tile. The rectangle is set from a 10 ft nearest-neighbour scout of the contributing area plus at least 500 ft on every side, and is large enough only if the edge tests ("Contributing area (terrain)") pass; where one fails, the rectangle is enlarged on that side within the 20 MB guard and fetched again (at Carroll St this happened once, 1,200 ft east and south) | **Judgment call:** 3 ft keeps 60–100 ft streets 20–33 cells wide and the file within 20 MB; block averaging is a common way to coarsen a DEM, and it lowers ridges, raises pits and smooths a curb into a slope about 3 ft wide. Notebook 16's appendix repeats the area at 6 ft. Units check: each tile's land heights must be whole hundredths of a foot, and saved values whole multiples of 1/900 ft, which a mean of nine hundredths must be. The water rule exists because the hydroflattened DEM sets open water to one flat level (0.2 m at the Gowanus Canal), which is not a hundredth of a foot; land here lies well above 1 ft. Hydroflattened, not hydro-enforced: the city's hydro-enforced DEM, which carries water under bridges and culverts, isn't served by NYS ITS, and the city's hydrography maps no water in this window but the canal and its basin | `floodnet.fetch_dem_area`; notebook 16 |
| Terrain conditioning | Buildings are walls (a cell whose centre lies in a footprint); no diagonal step between two walls; water leaves at the window edge, at the Gowanus Canal's mapped water (any cell it touches) and at missing cells; every other depression is filled (Priority-Flood+ε) so each cell drains. Cells the fill can't reach, walled in on every side, send no water out | Buildings as voids follow DEP's Flood Maps method (Stormwater Resiliency Plan 2021, Appendix B); filling before delineation, Jenson & Domingue (1988), Planchon & Darboux (2001), Barnes et al. (2014). **Judgment calls:** the cell-centre rule and the diagonal rule; notebook 16's appendix repeats the area with every touched cell a wall, and with diagonals allowed. Filling assumes every depression uphill is already full, the large-storm case. It also fills back yards walled in by rowhouses, which their real drainage (soil, yard drains) may never let happen, so the area it gives is an upper limit for surface flow under these rules. Notebook 16 section 3 shows the paths without walls or filling, and its appendix gives the area with no hollow filled | `floodnet.fill_depressions`, `floodnet.route_water`; notebook 16 |
| Flow direction | D8: each cell drains to the neighbour with the steepest descent (drop ÷ distance) on the conditioned surface; walls are never targets | O'Callaghan & Mark (1984), the standard for delineating drainage areas: it gives one clear boundary. Multiple-direction methods (Quinn et al. 1991; Tarboton 1997) share flow where it splits, as at a crowned intersection, and would turn the divide into a band of partial contribution, whose width isn't computed here | `floodnet.flow_directions`; notebook 16 |
| Pour point (dip) | Notebook 15's dip full: the open cells connected to the low spot strictly below its fill level, taken as one sink and entered in the fill as an outlet at that level | **Judgment call:** inside a filled dip D8 directions are arbitrary, so a single cell's area is unstable. Strictly below, because heights come in hundredths of a foot and ground beyond the rim can sit exactly at the fill level. Water standing above the rim can join the dip to lower ground beyond it, which this rule leaves out | notebook 16 |
| Contributing area (terrain) | Every open cell whose flow path reaches the pour point; reported as open ground, and as the gross area inside its outline, buildings included. Edge tests: (a) the area doesn't touch the window's edge; (b) its outline borders no ground that drains into hollows spilling at the edge | Definition (O'Callaghan & Mark 1984). Bounds where **surface** water could come from if nothing drained on the way (caveat 16); a backed-up sewer can bring water from beyond it. Ground beyond the edge is unknown, and (b) catches a hollow that would join the area if the map were larger. Notebook 16 computes (a). Test (b) was run when the rectangle was chosen: it failed once, and passed after the rectangle was enlarged ("Elevation model, wide area"). Repeat it if the rectangle or a rule changes | `floodnet.contributing_area`; notebook 16 section 4; its appendix repeats the area under other rules |
| Inlet-bounded area | The part of the terrain contributing area whose flow path reaches the pour point without passing within 10 ft of a DEP catch basin; basins within 10 ft of the dip count as arriving | **Judgment call:** assumes every mapped inlet uphill captures all flow reaching it, the opposite extreme to the terrain area; a bound only under the mapped inlets. 10 ft is about a gutter's width plus the inlet's offset from the curb line and the 3 ft cell; notebook 16's appendix prints 5 and 20 ft. Not an engineered subcatchment: real inlets let flow bypass, and DEP's subcatchments come from pipes and manholes | notebook 16; notebook 17 section 6 |
| Longest flow path, relief, slope | Longest D8 path to the pour point (ft); elevation where it starts minus the dip's fill level (ft); their ratio (%), an average along the path | Standard catchment descriptors (ASCE & WEF 1992). D8 lengths run up to ≈ 8 % long off the grid's axes; on a 3 ft DEM with buildings as walls the path follows streets, not a straight line | `floodnet.flow_path_length`; notebook 16 section 5 |
| Flow arrows (map) | Each arrow points along the average D8 step of the moving cells in a 7 × 7 cell (21 ft) square around it; one arrow every 7 cells, all drawn the same length, none inside the dip | **Display choice:** D8 allows only eight directions, so single-cell arrows are jumpy. The averaging is for the map only; areas and path lengths use the unaveraged D8 directions. An arrow shows direction, not speed or depth | notebook 16 section 3 |

### Land cover and runoff (notebook 17)

Notebook 17 estimates how much of Ida's rain ran off the streets and sidewalks
on notebook 16's contributing area. It works a water balance hour by hour from the
nearest rain gauge, the idea behind a SWMM subcatchment, without routing. Caveat
17 covers what such an estimate can and can't say.

| Term | Rule | Basis | Where |
|---|---|---|---|
| Land cover | NYC Land Cover 2017 (6 in cells, eight classes), clipped to an area's bounding box plus a margin. Checked before saving: values 0–8, no missing cells in the area, and at least 70 % of the building-footprint area over it classed buildings or tree canopy | City dataset (OTI; made from the 2017 LiDAR and 2016 orthoimagery). Seen from above: canopy hides the pavement or roof under it. **Judgment call** for the 70 %: a misplaced window puts most footprints on street and yard classes, while canopy can hang over roofs. Published only as one 1.3 GB zip (97.7 GB unpacked), so the window is read from one pass through the compressed stream | `floodnet.fetch_land_cover_area`; no notebook uses it at present |
| Roofs of an area | Building footprints inside the area's filled outline, clipped to it; footprint edges overlapping open ground count once. The area with its roofs = open ground + roofs | **Judgment call:** notebook 16's polygons hold open ground with buildings as holes, so roofs must be added back by a rule | notebook 17 sections 1 and 4, Appendix |
| Area draining to the street | Open ground inside the city's roadbed and sidewalk polygons. Roofs drain to the sewer, and yards, parks and other private ground send nothing to the street. Notebook 17's appendix also sends every roof to the street | Roofs: the city's flood model "rerouted to the right-of-way" roof runoff "as most buildings in NYC have internal roof drainage that is connected to the sewer system" (Stormwater Resiliency Plan 2021, Appendix B), and NYC Plumbing Code (2022) §1101.2 sends the roofs, paved areas and yards of new work to a sewer "or to a place of disposal approved by the commissioner". Appendix B doesn't say whether the model put roof water on the surface or in the pipes, and some older rowhouses may spill a leader onto the sidewalk (unsourced), hence the appendix. **Judgment call** for yards and parks: many yards are walled in, but some of this ground sheds water to the street in a large storm, so the area leans low | notebook 17 sections 4–6, Appendix |
| Example block | Land enclosed by street centerlines, so it reaches the middle of the streets around it; more than 1 acre, at least 98 % inside the contributing area's filled outline, and holding the most of the dip. Its streets, roofs and yards each get the gauge's storm total times their area | **Judgment call:** the acre drops slivers between crossing centerlines, and 98 % allows for ragged edges. One block chosen for being at the corner, not a typical one. Volumes are the rain that fell on each part, before any loss; where it went follows "Area draining to the street" | notebook 17 section 5 |
| Streets and sidewalks as pavement | All open ground inside the roadbed and sidewalk polygons counts as pavement, tree pits and planted strips included | **Judgment call:** pits and strips are a small part of it, and the sidewalk polygons don't cut them out (planimetric Capture Rules). Splitting them out with the 2017 land cover changed Ida's runoff by less than 1 % | notebook 17 sections 4–6 |
| Depression storage | Pavement and roofs: 0.075 in, the middle of 0.05–0.10 in; includes interception; empty when the storm starts, and not emptied within it | ASCE (1992), as printed in the SWMM 5.2 User's Manual (Rossman & Simon 2022), Table A.5. **Judgment call** for the middle; in a storm of several inches either end changes the runoff by about 0.03 in | notebook 17 section 5, Appendix |
| Storm hours | A rain event's hourly totals at the sensor's gauge, from the hour ending one hour after its start to the hour ending at its end | The rain event's own hours ("Rain event", "Hourly rainfall"). Notebook 17 stops if the nearest gauge missed any hour of the storm | notebook 17 section 5 |
| Event runoff | Step by step: soil takes up to its soak-in rate, depression storage fills from what is left, and the rest runs off. On pavement nothing soaks in. Volume = depth × area (1 in on 1 acre = 3,630 ft³), also given in full dips: the volume notebook 15's dip holds at the last step before it spills ("Ponding potential, spill depth"). With no inlet catching anything the area is all of "Area draining to the street"; with every inlet catching everything, only its part inside the "Inlet-bounded area" | Water balance of a SWMM subarea, without routing (Rossman & Huber 2016). The two areas are extremes for the inlets; the real catch isn't known (caveats 4, 16). Notebook 17's appendix repeats the sum with the next nearest gauge's overlapping rain event | notebook 17 sections 3, 5 and 6, Appendix |
| Three-surface example | A synthetic storm (1 in over 60 min, rising and falling evenly, `floodnet.triangle_storm`; then 3 in over the same 60 min) on a roof (0.05 in storage, no infiltration), a road (0.10 in) and a lawn (0.20 in, 0.5 in/hr), minute by minute | **Teaching example; values chosen from the tables' ranges** (SWMM 5.2 Tables A.3 and A.5), describing no real surface | notebook 17 section 3 |

### Drainage (notebook 18)

Notebook 18 asks how fast water leaves the dip at Carroll St/4th Av. Caveat 18
covers the city's drainage records.

| Term | Rule | Basis | Where |
|---|---|---|---|
| Emptying rate (lower bound) | For one flood: the water the dip loses between two depths at the low spot (24 and 14 in, from "Ponding potential, spill depth"'s storage curve), divided by the time from the last fall through the upper depth to the last fall through the lower, each interpolated between readings at most 6 min apart. A lower bound on the water leaving: anything still flowing in had to leave as well | Water balance of the dip. **Judgment call** for the depths: 24 in is below the spill at 30 in, and 14 in is above the sensor's own ground under every estimate of its height. Notebook 18 Appendix A1 moves the band; 6 min as in "Time at the sensor". Assumes a level pond on the 2017 ground (caveats 11, 15) and is shown as a range over the estimates of the sensor's height (caveat 1), its low end also taking the longest fall the gaps between readings allow (caveat 2). Not the capacity of an inlet or a sewer (caveat 4) | notebook 18 sections 1 and 5 |
| Emptying maps | The depth at the low spot (the sensor's reading plus FloodNet's offset only, not the range of height estimates), at the last time it fell through 29, 24, 14 and 8 in, drawn as a level surface on the 2017 ground inside the dip. A grate counts as under water when that level is above its height in the elevation model | 29 in is the dip's fill level and 24 and 14 in are the "Emptying rate" depths; 8 in is a **display choice**. **Teaching estimate, not an observed extent** (METHODS.md caveat 11): the level is drawn in every hollow of the dip, joined to the pond or not | notebook 18 section 5 |
| Sag inlet capacity | The smaller of weir flow, 0.37 √(2g) P d^1.5, and orifice flow, 0.67 A √(2g d), for the depth d over DEP's standard catch-basin grate: P is its three open sides and A its 64 slots. The curb opening is left out, which understates deep flow. A half-clogged grate keeps half of P and of A | FHWA HEC-22 (2024) equations 7.14 and 7.15 and section 7.3.1; sizes from DEP drawing SE59A (2025). **Judgment call:** half clogged is a round number. HEC-22 (Example 7.5) also assumes 50 %, but clogged from the curb out, which keeps more of the edge; halving both is simpler and harsher in shallow water. Calculated for the standard design, not measured (caveat 18) | notebook 18 sections 3 and 5 |
| Catch basins at the dip | DEP catch basins within 3 ft of the full dip; each one's depth of water is measured from the lowest 2017 ground within 3 ft of it | **Judgment call:** 3 ft allows for the basin's mapped point sitting off the gutter. Notebook 18 Appendix A3 prints the count at 1, 5 and 10 ft | notebook 18 sections 4 and 5 |
| Sewer type and outfall | What DEP's green infrastructure layer records for its installations within 150 m of the sensor | DEP's own records of where those installations drain. **Judgment call:** 150 m is about one long block; notebook 18 prints 400 m too. Not proof of where this corner's basins drain (caveat 18) | notebook 18 section 4 |

### A stormwater model (notebooks 19–20)

Notebook 19 builds a small SWMM model of Carroll St/4th Av, and notebook 20
compares it with FloodNet's floods. Caveat 19 covers what it can and can't say.

| Term | Rule | Basis | Where |
|---|---|---|---|
| Corner model (SWMM) | EPA SWMM 5.2 with dynamic-wave routing: 15-minute "Radar rain" on one subcatchment (streets and sidewalks) → the dip as a storage unit ("Ponding potential, spill depth") → its mapped grates as one outlet, each under its own depth of water ("Sag inlet capacity", clean) → a manhole → one round pipe → an outfall that follows the hourly water level at the Battery. Water above 29 in, the last inch before the dip spills, leaves for good over a 100 ft weir (coefficient 3.0). Baseline area: the geometric mean of the streets inside the "Inlet-bounded area" and the "Contributing area (terrain)" | Structure: Rossman & Huber (2016), Rossman (2017). Weir coefficient and pipe roughness (0.013): SWMM 5.2 User's Manual. **Judgment calls, no grounded basis yet:** the baseline area, the 500 ft path to a gutter, the 100 ft rim, and the pipe's 0.5 % slope and 8 ft depth. Roofs, wastewater, other blocks' water and flow back from the next street are left out | `floodnet.load_corner`, `floodnet.corner_settings`, `floodnet.fill_swmm`, `floodnet.run_swmm`; notebooks 19, 20 |
| Rain reaching the sewer | 70 % of the rain on the streets, applied as a smaller area; puddles 0.02 in on three quarters of the pavement and none on the rest; surface roughness 0.01 | DEP (2012), Tables 3-3 and 3-4: values fitted to a flow meter on the sewer at 4th Avenue and 12th Street (site OH #16, 185 acres, 89 % hard surfaces) and used for the city's own model. **Judgment call:** DEP's share covers roofs, yards and streets together; streets alone may send more | notebooks 19, 20 |
| Radar rain | NOAA's MRMS rain for the 1 km square over the sensor. Each clock hour's total is the gauge-corrected product (`MultiSensor_QPE_01H_Pass2`), split between its quarter hours as the radar alone saw them (`RadarOnly_QPE_15M`). Where the radar saw nothing or missed a quarter hour, the total is spread evenly; where the total is missing, the radar stands alone | DEP (2012), section 2.2.2, also tuned its sewer models with 1 km radar rain. Splitting an hourly total by a finer record's pattern is a standard way to disaggregate rain. Chosen by comparing rain with rain, before running the model on it. See caveat 20 | `floodnet.load_radar_rain`, `floodnet.radar_rain_rates`; notebooks 19, 20 |
| Radar map | One storm's total in every 1 km square over the city: NOAA's hourly gauge-corrected product (`MultiSensor_QPE_01H_Pass2`) added up over the storm's run, from 12 h before the hour of the first flood to 9 h after the hour of the last | The same product and hours as "Radar rain", so the square over the sensor has the same total. Shows where rain fell, as radar estimates it (caveat 20) | `floodnet.load_radar_map`; notebook 20 section 5 |
| Hourly radar maps | "Radar map" for one hour at a time: the four hours in a row with the most rain on average at the eight gauges that day. Rain over a place is the nearest square's | The same product as "Radar map". Four hours is a **display choice**. An hour's total smears a moving cell into a streak, and the maps are corrected with gauges, so agreement with a gauge isn't independent (caveat 20) | `floodnet.load_radar_map`; notebook 10 section 3 |
| Baseline pipe | The smallest pipe, in 3 in steps from 12 in, whose full flow (Manning) carries the runoff of a 5-year, 60-minute rain (1.75 in) from the baseline area, divided by 2.67 | 1.75 in/hr is the city's sewer design standard (Stormwater Resiliency Plan 2021, p. 5). DEP's own model floods this corner in a 5-year storm, and its plan includes raising the 4th Avenue sewer's capacity by 167 %, to 2.67 times today's (DEP 2023, slides 48–49). **Judgment call:** it assumes the enlarged sewer would just carry a 5-year storm. The full plan has two more phases, so this may be off either way. A stand-in for our streets' share of a shared sewer, not an estimate of the real pipe | notebook 19 section 3 |
| Modeled water in the dip | The corner model's level at one minute minus the 2017 ground, drawn only inside the dip and, on the maps, no higher than its rim. The side views join the water levels SWMM gives at the pipe's two ends with a straight line | SWMM's storage unit is one level pool, and with one pipe it calculates levels only at that pipe's ends. **A picture of the model, not an estimate of where water stood** (METHODS.md caveat 11). The cut follows a straight line to the outfall because the real sewer's route isn't published (caveat 18) | notebook 19 section 5; notebook 20 section 5 |
| Water-balance check | The share of the runoff that entered but neither left nor flooded out by the end of the run, when the street has drained. Under 1 % for the scenarios and for every setting carried forward. Full pipes use SWMM's slot method; the default method (EXTRAN) created more water than entered in this model | Standard first check of a model run (Rossman & Simon 2022). SWMM's own routing error isn't used, because it also counts canal water standing in the pipe at the start. **Judgment call** for the 1 %. In notebook 20's grid one setting slightly exceeds it, far from the good ones. So do a few small storms in its Appendix B that carry a trickle and don't flood | `floodnet.run_swmm`; notebook 19 sections 4 and 6; notebook 20 |
| Model score | For one storm, the mean of two misses at the sensor: deepest water ÷ 6 in, and time ≥ 4 in ("Time at the sensor") ÷ 30 min; averaged over storms. Model depth is depth at the low spot minus FloodNet's offset, never below 0. The time of the peak is reported, not scored | **Judgment call:** 6 in is about the spread between FloodNet's and the elevation model's heights for the sensor (notebook 15); 30 min is two steps of the radar rain. It is lenient with small floods, so notebook 20 also lists whether the model floods at all. Not a blind test: an earlier version of the model, with gauge rain and a larger pipe, had been scored on all of these storms before this one was built. The score, the split and the tolerances were kept from it | notebook 19 section 7; notebook 20 |
| Withheld storms | Floods at the sensor less than 6 h apart are one storm. Those before 2023 may be used to tune the model; those from 2023 on only test it. The list ends with October 2026, and so do the storms in notebook 20's Appendix B. Each run starts 12 h before the hour of the first flood and ends 9 h after the hour of the last | Split-sample test (Klemeš 1986). **Judgment call** for the year. The fixed end keeps newer storms from changing the test after its result is known; October 2026 was the last full month covered by the rain, tide and flood records when it was set. A correction to an older flood would still change it. The drains changed too: a new storm sewer opened nearby in July 2023 (caveat 18), and DEP planned to finish a larger sewer on 7th Street in 2024 (DEP 2023). So the test may cross a change in the street's drainage | notebook 19 section 7; notebook 20 |
| Sensitivity ranges | One change at a time from the baseline: area between its two extremes; pipe 36 to 12 in; pipe slope 0.25 to 1 %; the canal held at its lowest and highest hour since October 2020, when the saved tide record starts (Sandy's surge in 2012 isn't in it); rain reaching the sewer 45 to 80 %; grates half clogged; the dip's area ± 20 %; path to the gutter 250 to 1,000 ft; puddles up to 0.10 in; the rim 100 to 10 ft wide. Section 5 also shuts the spill (a 0.01 ft rim) to see how much depth the spilled water could add | Areas from notebook 16; share reaching the sewer from the range DEP (2012) fitted; puddles from SWMM Table A.5. **Judgment calls** for the rest. The ranking is for Ida, this baseline and time ≥ 4 in; the rim changes depth more than time. The pipe's size, slope and depth and the canal's level all set how much it can carry, so only its size is tuned | notebook 20 Appendix A |
| Good settings | Every pairing of nine areas (evenly spaced ratios between the extremes) and nine pipes (12 to 36 in) whose score on the tuning storms is within 25 % of the best | The idea of keeping every acceptable model: Beven (2006). **Judgment call** for the 25 %; the boxes show similar fits, not a probability | notebook 20 sections 3 and 4 |

## Data caveats

### Rain and tide gauges (notebooks 10–14)
12. **A rain gauge measures a point, often kilometres from the sensor.**
    Summer convective storms vary over a few kilometres, so the nearest
    gauge can miss a downpour at the sensor or record one that missed it.
    Notebook 10 measures how quickly agreement between gauges falls with
    distance. A flood with no rain at its gauge is not evidence that rain
    didn't cause it, and a rain event with no flood is not evidence that the
    site coped (caveat 6 also applies).
13. **Rain records have their own errors.** Gauges catch less rain in wind,
    and the shortfall grows with intensity and exposure. The NYS Mesonet's
    hourly totals used here are its real-time transmissions, not its
    quality-controlled archive (available on request), and they need cleaning
    before use: the feed carries missing-data codes that look like rain, and
    it switched from millimetres to inches in late 2024 with nothing in the
    data to mark it (notebook 10, "Mesonet cleaning"). ASOS one-minute
    records have gaps and occasional spurious rain, and METAR hours are
    offset 9 minutes from clock hours. Hourly totals can't resolve the
    15-minute bursts that often drive street flooding; only LaGuardia and JFK
    have open one-minute records. Notebook 10 checks the gauges against one
    another.
14. **A tide gauge measures water level at the gauge, not at the street.**
    High water at a street sensor differs in time and height from the gauge
    with distance, channel shape, wind and local drainage: water reaches
    streets through storm drains, tide gates and low bulkheads, which no
    gauge records. Gauge levels are in feet above NAVD88; NOAA's "verified"
    and USGS's "approved" data are reviewed, the most recent months are
    preliminary or provisional and can change. FloodNet's depths are above
    the street, not above a datum, so a site's flood level is a gauge reading,
    not a water level on the street.

### Terrain (notebooks 15–16)
15. **An elevation model is a smoothed, dated picture of the ground.** NYC's
    2017 DEM is built from LiDAR flown in May 2017; resurfacing, curb work
    and construction since then aren't in it. The LiDAR's published accuracy
    on open ground is about 1.5 in RMSE (2.9 in at 95 % confidence), and
    about 1 in between overlapping flight lines (Quantum Spatial 2017); the
    1 ft DEM interpolated from it, and ground at curbs, can be worse: parked
    cars hide the gutter from the laser, and the lowest of many cells is
    pulled low by random error, so a height difference to a low spot is less
    certain than the published figures, by an amount no source gives. Its
    1 ft cells blur a curb (a step of a few inches over less than a foot)
    into a slope, so it can't show exactly where water tops the curb. The copy
    served by NYS ITS is in metres although the city's metadata gives feet:
    check units before use (notebooks 15 and 16 check that every converted
    height is a whole hundredth of a foot, and notebook 15 compares the
    city's road spot heights, a separate 2022 survey with its own, larger
    error). Open water is flattened to a single level that fails that check;
    notebook 16 sets it missing ("Elevation model, wide area"). Averaging to
    3 ft (notebook 16) blurs a curb further, across a whole cell. Terrain
    says where water could pond, not where it did (caveat 11), and nothing
    about the drains and sewers beneath the street (caveat 4).
16. **Where terrain sends water isn't where the drains take it.** A terrain
    contributing area is everything uphill whose surface flow would end at a
    point if nothing drained on the way. Inlets are meant to catch gutter
    flow close to where it starts; how much they catch, and whether the sewer
    can take it, the terrain can't say (caveat 4). The sewer also carries
    water across surface divides to an outfall, so its drainage area (the
    sewershed) has different boundaries, and an engineer's subcatchment for a
    model is drawn from pipes and manholes, not from terrain alone. The
    terrain area bounds surface flow only: when the sewer backs up, water can
    rise at a corner from beyond the surface divide. It is also only as good
    as the elevation model (caveat 15): curbs blurred by coarse cells,
    buildings taken as perfect walls, gaps between buildings, and changes
    since 2017 all move divides.

### Runoff (notebook 17)
17. **Estimated runoff is not measured flow.** Nothing in the data measures
    runoff. The estimates rest on a gauge kilometres away (caveat 12), on
    storage depths from national tables, and on rules about which surfaces drain
    to the street. Maps don't show roof leaders or yard drains, and the plumbing
    code says what new work must do, not what a 19th-century rowhouse does. Read
    the volumes for scale, never as observations. Runoff made in an area need
    not reach a sensor's dip, and water can reach the dip from beyond the area;
    an observed depth can't say which happened (caveats 4, 16).

### Drainage (notebook 18)
18. **A map of drains says where they are, not what they do.** The city publishes
    where its catch basins and outfalls are, but not the pipes between them,
    their sizes, how they connect, or whether a grate is clear. A capacity
    calculated for a standard grate is not a measurement of the one on the
    street. Drainage also changes: in July 2023 the city finished a new storm
    sewer in Gowanus and switched existing catch basins to it, so floods before
    and after that date may have drained through different pipes.

### A stormwater model (notebooks 19–20)
19. **A model of an unseen sewer is a hypothesis.** The city publishes no pipe
    data (caveat 18), so the corner model's sewer is assumed, and one pipe
    stands in for a network that also carries roof water, wastewater and other
    blocks' runoff. Floods can't settle its size: several pairings of
    street area and pipe size fit about equally well. Tuned values also
    absorb other errors, such as those in the rain (caveat 20), so they aren't
    estimates of the real area or pipe. Matching a flood doesn't show why the
    street flooded (caveat 4). The model is for learning and for choosing what
    to measure next, not for design, forecasting or judging the city's drainage.
20. **Radar estimates rain; it doesn't catch it.** It measures echoes from
    drops high above the street, in squares about 1 km wide, and turns them
    into rain with formulas that can be well off in a downpour or hail. NOAA
    corrects the hourly totals with gauges, probably including the ones used
    here, so a good match at a gauge isn't independent proof. The 15-minute
    pattern is radar alone. It still beats a gauge kilometres away for a small,
    intense storm (caveat 12), but one storm's burst at one corner can be wrong.

## References

References for notebooks 10–14:
- Driscoll, E. D., Palhegyi, G. E., Strecker, E. W., & Shelley, P. E. (1989).
  *Analysis of Storm Event Characteristics for Selected Rainfall Gauges
  Throughout the United States.* U.S. EPA.
- American Society of Civil Engineers & Water Environment Federation (1992).
  *Design and Construction of Urban Stormwater Management Systems.* ASCE
  Manuals and Reports of Engineering Practice No. 77; WEF Manual of Practice
  FD-20. (The rational method and time of concentration, notebook 11
  sections 3 and 4.)
- Brotzge, J. A., et al. (2020). A technical overview of the New York State
  Mesonet standard network. *Journal of Atmospheric and Oceanic Technology*,
  37(10), 1827–1845. <https://doi.org/10.1175/JTECH-D-19-0220.1>
- Ciach, G. J., & Krajewski, W. F. (2006). Analysis and modeling of spatial
  correlation structure in small-scale rainfall in Central Oklahoma.
  *Advances in Water Resources*, 29(10), 1450–1463.
  <https://doi.org/10.1016/j.advwatres.2005.11.003>
- Habib, E., Krajewski, W. F., & Ciach, G. J. (2001). Estimation of rainfall
  interstation correlation. *Journal of Hydrometeorology*, 2(6), 621–629.
  <https://doi.org/10.1175/1525-7541(2001)002%3C0621:EORIC%3E2.0.CO;2>
- Hershfield, D. M. (1961). *Rainfall Frequency Atlas of the United States*
  (Technical Paper No. 40). U.S. Weather Bureau. (Source, with Weiss 1964, of
  the 1.13 clock-hour factor.)
- NOAA National Weather Service (1998). *Automated Surface Observing System
  (ASOS) User's Guide.*
- Perica, S., et al. (2015). *NOAA Atlas 14, Volume 10, Version 3:
  Precipitation-Frequency Atlas of the United States, Northeastern States.*
  NOAA National Weather Service. <https://hdsc.nws.noaa.gov/pfds/>
- Rossman, L. A. (2017). *Storm Water Management Model Reference Manual
  Volume II – Hydraulics.* EPA/600/R-17/111. U.S. EPA.
  <https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P100S9AS.txt>
- Rossman, L. A., & Huber, W. C. (2016). *Storm Water Management Model
  Reference Manual Volume I – Hydrology (Revised).* EPA/600/R-15/162A.
  U.S. EPA. <https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P100NYRA.txt>
- Rossman, L. A., & Simon, M. A. (2022). *Storm Water Management Model
  User's Manual Version 5.2.* EPA/600/R-22/030. U.S. EPA.
  <https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P10145M6.txt>
- Sweet, W. V., Dusek, G., Obeysekera, J., & Marra, J. J. (2018). *Patterns
  and Projections of High Tide Flooding Along the U.S. Coastline Using a
  Common Impact Threshold.* NOAA Technical Report NOS CO-OPS 086.
- Weiss, L. L. (1964). Ratio of true to fixed-interval maximum rainfall.
  *Journal of the Hydraulics Division, ASCE*, 90(HY1), 77–82.
- Code of Federal Regulations, 40 CFR 122.21(g)(7)(ii): storm-event sampling
  requirements (storm events greater than 0.1 inch, at least 72 hours after
  the previous measurable event).

References for notebooks 15–16:
- Barnes, R., Lehman, C., & Mulla, D. (2014). Priority-flood: An optimal
  depression-filling and watershed-labeling algorithm for digital elevation
  models. *Computers & Geosciences*, 62, 117–127.
  <https://doi.org/10.1016/j.cageo.2013.04.024>
- City of New York. Metadata for the 2017 elevation products
  ([Hydroflattened DEM](https://github.com/CityOfNewYork/nyc-geo-metadata/blob/main/Metadata/Metadata_HydroflattenedDigitalElevationModel.md))
  and the planimetric database
  ([Capture Rules](https://github.com/CityOfNewYork/nyc-planimetrics/blob/master/Capture_Rules.md)).
- NYS ITS Geospatial Services. NYC TopoBathymetric 2017 elevation service.
  <https://elevation.its.ny.gov/arcgis/rest/services/NYC_TopoBathymetric_2017_1_meter/ImageServer>
- Jenson, S. K., & Domingue, J. O. (1988). Extracting topographic structure
  from digital elevation data for geographic information system analysis.
  *Photogrammetric Engineering and Remote Sensing*, 54(11), 1593–1600.
- O'Callaghan, J. F., & Mark, D. M. (1984). The extraction of drainage
  networks from digital elevation data. *Computer Vision, Graphics, and Image
  Processing*, 28(3), 323–344. <https://doi.org/10.1016/S0734-189X(84)80011-0>
- Planchon, O., & Darboux, F. (2001). A fast, simple and versatile algorithm
  to fill the depressions of digital elevation models. *Catena*, 46, 159–176.
- Quantum Spatial (2017). *New York City Topobathymetric LiDAR Technical Data
  Report.* Copy at NOAA Office for Coastal Management:
  <https://noaa-nos-coastal-lidar-pds.s3.amazonaws.com/laz/geoid18/9306/supplemental/New_York_City_2017_Topobathymetric_LiDAR_Report_FINAL.pdf>
- Quinn, P., Beven, K., Chevallier, P., & Planchon, O. (1991). The
  prediction of hillslope flow paths for distributed hydrological modelling
  using digital terrain models. *Hydrological Processes*, 5(1), 59–79.
  <https://doi.org/10.1002/hyp.3360050106>
- Tarboton, D. G. (1997). A new method for the determination of flow
  directions and upslope areas in grid digital elevation models. *Water
  Resources Research*, 33(2), 309–319. <https://doi.org/10.1029/96WR03137>
- NYC Mayor's Office of Climate & Environmental Justice / DEP (2021).
  *Stormwater Resiliency Plan* (methodology for the Stormwater Flood Maps
  depth tiers). <https://www.nyc.gov/assets/orr/pdf/publications/stormwater-resiliency-plan.pdf>
  Appendix B: Modeling Approach.

References for notebook 17:
- City of New York, Office of Technology and Innovation. *Land Cover Raster
  Data (2017), 6 in Resolution.* NYC Open Data `he6d-2qns`.
  <https://data.cityofnewyork.us/d/he6d-2qns>
- NYC Department of Buildings (2022). *NYC Plumbing Code*, Chapter 11: Storm
  Drainage, §1101.2.
- The SWMM 5.2 User's Manual (Rossman & Simon 2022), listed above: Appendix A,
  Tables A.3 and A.5. The Stormwater Resiliency Plan (2021), Appendix B, and the
  planimetric Capture Rules, listed above.

References for notebook 18:
- Federal Highway Administration (2024). *Urban Drainage Design.* Hydraulic
  Engineering Circular No. 22, 4th edition, FHWA-HIF-24-006. (Sections 7.1.3 and
  7.3: clogging, and inlets in sags.)
- NYC DEP. *Sewer Design Standards*, revised September 2025, drawing SE59A.
  <https://www.nyc.gov/assets/ddc/downloads/publications/NYCDEPSEWERDESIGNSTANDARDS_RevisedSep2025.pdf>
- NYC DEP (July 12, 2023). *Newly Completed $54 Million Storm Sewer Project
  Alleviates Flooding Along 3rd Avenue in Gowanus, Brooklyn.*
  <https://www.nyc.gov/site/dep/news/23-032/newly-completed-54-million-storm-sewer-project-alleviates-flooding-3rd-avenue-gowanus->

References for notebooks 19 and 20:
- NOAA National Severe Storms Laboratory. *Multi-Radar/Multi-Sensor System
  (MRMS)*, archive on AWS. <https://registry.opendata.aws/noaa-mrms-pds/>
- NYC DEP (2012). *InfoWorks Citywide Recalibration Report: Updates to and
  Recalibration of October 2007 NYC Landside Models.*
  <https://www.nyc.gov/assets/dep/downloads/pdf/water/nyc-waterways/citywide-ltcp/infoworks-citywide-recalibration-report.pdf>
- NYC DEP (2023). Flooding and sewer systems, slides 42–52 in *Gowanus
  Oversight Task Force Quarterly Public Meeting #3*, September 28, 2023. Copy
  hosted by Streetsblog NYC.
  <https://nyc.streetsblog.org/wp-content/uploads/sites/9/2023/10/GOTF-Quarterly-Public-Meeting_Sep-28-2023_FINAL-Deck.pdf>
- Beven, K. (2006). A manifesto for the equifinality thesis. *Journal of
  Hydrology*, 320, 18–36. <https://doi.org/10.1016/j.jhydrol.2005.07.007>
- Klemeš, V. (1986). Operational testing of hydrological simulation models.
  *Hydrological Sciences Journal*, 31(1), 13–24.
  <https://doi.org/10.1080/02626668609491024>
- The SWMM 5.2 User's Manual (Rossman & Simon 2022), the SWMM Reference Manual
  (Rossman & Huber 2016; Rossman 2017) and the Stormwater Resiliency Plan
  (2021), Appendix B, listed above.
