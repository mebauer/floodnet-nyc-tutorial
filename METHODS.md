# Methods and data caveats

How the notebooks define their terms and choose their parameters, and the
caveats every FloodNet analysis here is checked against. If you build your own
analysis on this data, the caveats apply there too.

Most of the caveats below come from FloodNet's own
[data description](data/Floodnet_Open_Data_-_Data_Description_03.05.2026.pdf),
attached to the dataset on NYC Open Data and saved in `data/`. Read it before
drawing conclusions from the data.

## Approach

These tutorials aim to teach good practice, not to show off technique.

- **Use the simplest defensible method.** Teach the physical concept and
  establish the observational evidence before introducing advanced analytical
  methods. Additional complexity must serve the scientific or engineering
  question. Simplify unnecessary analytical complexity, never scientific
  correctness, methodological traceability, uncertainty or essential caveats.
  A method documented here is not a requirement to use it in every analysis.
- **The method can come from anywhere; the parameters cannot.** A purely
  statistical method is fine, but its assumptions, and how its results are
  read, must fit how flooding physically works and what these sensors can
  observe. Every threshold, grouping rule or derived metric is a hydrological
  claim, so each one traces back to an established convention or a physical
  fact about the sensors, and the notebook says which. Display choices, such as
  how many sensors a chart shows, aren't parameters in this sense. When a
  parameter has no such basis, the notebook says so
  plainly. A threshold isn't kept just because it is clever or because the
  results look good.
- **Judgment calls are named as such.** Where no convention exists, the
  notebook states the choice and its basis, and checks whether the conclusions
  survive a different choice.
- **Numbers come from code.** The data are refreshed about every two weeks, so
  counts, percentages and rankings are computed and printed in the notebooks,
  never written into the text.

## Definitions and parameters

Each basis says where a rule comes from: an official source, which is cited,
or a choice made for this project, marked **Judgment call**. The notebooks
say which when they use it.

**"Flood" here is narrower than FloodNet's.** FloodNet publishes every
QC-verified event, from just over 10 mm (about 0.4 in) upward, as a "flood
event". These notebooks reserve *flood* for events that reach 4 in at the
sensor, for two reasons: it matches the NYC Stormwater Flood Maps "nuisance"
tier, so results can be compared with the maps, and it keeps the many shallow
events from dominating counts. This is the project's choice, not FloodNet's.
Shallower events are still verified flooding, and the 4 in floor is not a
quality filter: it doesn't remove spurious readings (caveat 2), and a shallow
reading at the sensor can mean deeper water at the local low point (caveat 1).

| Term | Rule | Basis | Where |
|---|---|---|---|
| Event | A run of depth readings > 10 mm, verified as a flood by FloodNet QC; FloodNet calls each one a "flood event" | FloodNet's definition; one row in the Flood Events dataset | dataset |
| Flood | Event with peak depth ≥ 4 in at the sensor | **Project definition, not FloodNet's.** NYC Stormwater Flood Maps "nuisance" tier (4 in to < 1 ft), for comparison with the maps; also keeps shallow events from dominating counts (caveat 10). Matches `duration_above_4_inches_mins` | notebooks 02, 03, 05–09 |
| Severe flood | Event with peak depth ≥ 12 in at the sensor | Flood Maps "deep and contiguous" tier (≥ 1 ft); "severe" is this project's name for it. Matches `duration_above_12_inches_mins` | notebooks 02, 03, 05–07, 09 |
| 24 in depth | Time to 24 in and time above 24 in (`duration_above_24_inches_mins`) | FloodNet's dataset column. Not a Flood Maps tier, so it doesn't classify floods | notebook 02 section 2 |
| Rain episode | **Exploratory grouping, not a definition of an event.** Non-tidal events grouped across the whole network: a new episode starts when an event begins more than 6 h after the latest end time of all earlier events | The 6 h default borrows the minimum interevent time used to separate rainstorms (e.g. Driscoll et al. 1989), adapted to flood timing. Results are worth checking at other gaps. See caveat 4 | `floodnet.build_rain_episodes`; notebook 06 checks episode counts across gaps |
| Deployment (exposure) | Days from install to removal or to the data cutoff, whichever comes first (notebook 05 section 3.2: to the end of its window, the last complete month, because it counts floods only through then) | Sensor metadata; assumes continuous operation (caveat 6) | `floodnet.days_deployed`; notebook 05 section 3.2; notebook 09 section 6 |
| Data cutoff | End of the latest event in the dataset, not the download date | Keeps rates stable across re-runs. See caveat 8 | notebooks 02, 08, 09 |
| New event | An event not in `data/event-log.csv` when a download is compared with it, matched on `sensor_id` + `flood_start_time`. The latest batch is the events with the newest `first_seen`. `first_seen` is when this repo first saw the event, not a publish date; events from before the first logged download share that download's date | Row-load timestamps can't be used: a full reload re-stamps every row. A skipped refresh merges two publishes into one batch, and a removed event that returns counts as new | `floodnet.update_event_log`; notebooks 00, 04 |
| Started before the previous cutoff | Latest-batch event whose start is earlier than the latest end time among events first seen before that batch | Same idea as the data cutoff, applied to the previous batch. Marks events that reached us late; publication has no sharp line, so it isn't a QC measure | `floodnet.previous_cutoff`; notebook 04 |
| Active sensor-month | Sensor installed on or before the month's last day and not removed before its first | Sensor metadata | notebooks 05, 08 |
| Active sensor (storm) | Sensor installed on or before the storm's ET calendar date and not removed before it | Sensor metadata; assumes continuous operation (caveat 6). **Judgment call:** uses the storm date, not the padded window, so a sensor installed or removed within the buffer hours counts by that date | notebook 03 section 2 |
| Minimum record | Only sensors deployed ≥ 180 days are ranked by rate | **Judgment call:** keeps one early flood from producing an extreme rate. Not hydrological; doesn't guarantee a full seasonal cycle. Notebook 02 prints how much each top 10 changes at a minimum of 90 or 365 days | notebooks 02, 05, 09 |
| Minimum floods | Only sensors with ≥ 3 qualifying events (floods for the 4 in average, severe floods for the 12 in average) are ranked by average time above a depth. Notebook 07 uses the same minimum of 3 severe floods per sensor for its within-site correlation (`MIN_EVENTS_PER_SENSOR`) | **Judgment call:** keeps one or two events from standing in for an average. Not hydrological; notebook 02 prints how much each top 10 changes at a minimum of 2 or 5, and notebook 07 suggests trying 2 or 4 | notebook 02 section 5; notebook 07 section 4 |
| Share of sensors flooded | Rain episodes are ranked by the lower bound of the 95% Wilson score interval for the share of active non-tidal sensors that reached 4 in | Wilson (1927) interval, a standard choice for small counts. **Judgment call:** ranking on the lower bound keeps episodes with few active sensors from ranking first on a high share alone. Sensors aren't a random sample of the city (caveat 5), so the interval reflects how few sensors were counted, not uncertainty about the city as a whole | notebook 05 sections 3.4 and 6 |
| Storm window | `storm_events` / `plot_storm_events` keep events overlapping the storm's ET calendar day, padded by `time_buffer` hours on each side | **Judgment call, no grounded basis yet:** the buffer is set per storm (0 to 12 h) to take in its flooding. Counts depend on it, so storms compared by count should share a buffer | `floodnet.storm_events`; notebook 03 |
| Outlier (metadata) | A `lowest_point_height_delta_inches` value more than 1.5 × IQR below the first quartile or above the third | Tukey's (1977) box-plot rule, a standard screening convention. Flags values to check, not errors | notebook 01 |
| Storm plot floor | `storm_events` / `plot_storm_events` keep events with peak ≥ `min_depth_inches`; the default of 0 keeps every event | No filter by default. Pass 4 to show floods only, or another floor with a stated basis | `floodnet.storm_events`; notebook 03 |
| Separate tidal rise | Within one flood at a tidal sensor, a run of profile readings ≥ 4 in, located by its peak (deepest reading); rises whose peaks are less than 6.2 h apart are joined into one, keeping the deeper peak. A gap in the readings doesn't end a rise | Flood tier for the depth. The 6.2 h spacing is half the M2 tidal period (12.42 h): two high-tide peaks can't be closer than that, so closer peaks are depth flickering around 4 in or one uneven crest. A multi-rise flood is a candidate for merged tides, not a confirmed one: peaks spaced far from 12.4 or 24.8 h point to rain, surge or a bad reading. The count can also miss tides that stay below 4 in at the sensor (caveat 1). The notebook prints counts at 3 h and 9 h too | notebook 08 section 2 |
| Tidal flood day | A New York calendar date (ET) on which at least one tidal sensor recorded a flood; counted once however many sensors flooded | **Judgment call:** one high tide can flood many sensors, so counting floods would treat one tide as many observations. Consecutive days still aren't independent | notebook 08 section 4 |
| Moon phase | Days since the most recent new or full moon (0 to ≈ 14.77), from the UTC instant of the day's first flood, using the mean synodic month (29.530589 days) counted from the mean new moon of 2000-01-06 14:20 UTC | Mean lunar cycle and epoch (Meeus, *Astronomical Algorithms*, ch. 49); actual new and full moons differ from the mean by up to about 14 h | notebook 08 section 4 |

Flood and severe flood are nested, not exclusive: every severe flood is also a
flood. For mutually exclusive bins, use < 4 in, 4 to < 12 in, and ≥ 12 in.

### Outside data (Engineering notebooks 10–14)

The Engineering notebooks bring in rain gauges and tide gauges. Their rules
follow the same practice: each has a basis, and judgment calls are checked at
another value in the notebook that uses them. Caveats 12–14 cover the data
themselves.

| Term | Rule | Basis | Where |
|---|---|---|---|
| Rain gauge for a sensor | The nearest of eight hourly gauges (five NYS Mesonet standard stations, and the ASOS stations at Central Park, LaGuardia and JFK) by straight-line distance | **Judgment call:** the nearest gauge is the usual default; notebook 10 estimates how well a gauge at that distance tracks rain at the sensor. See caveat 12 | `floodnet.nearest_gauge`; notebooks 10, 12, 13, 14 |
| Hourly rainfall | Mesonet: clock-hour totals, labelled by the hour's end. ASOS: routine METAR `p01i`, which covers :51 to :51 and is assigned to the next clock hour, 9 minutes off the Mesonet's hours | Source conventions (NWS ASOS User's Guide; IEM HADS archive) | `floodnet.download_mesonet_hourly`, `floodnet.download_asos_hourly`; notebook 10; notebook 11 Appendix B2; notebook 12; notebook 13 (hourly bars, section 1) |
| Rain event | A run of wet intervals at one gauge, separated from the next by at least 6 h without rain, totalling at least 0.1 in. Missing intervals count as dry when splitting and are counted per event | 6 h minimum interevent time (Driscoll et al. 1989); 0.1 in is the "measurable storm event" of the federal stormwater sampling rule (40 CFR 122.21(g)(7)(ii)). Notebook 10 prints event counts at 3 h and 12 h | `floodnet.rain_events`; notebooks 10, 11 and 13; notebook 12 sections 1, 3 |
| Peak intensity | Largest rain total in a fixed 15- or 60-minute window aligned to the record's intervals, in in/hr. Hourly gauges give clock-hour maxima only | Fixed-interval maxima understate the true (sliding) maximum; the conventional factor for one clock hour is 1.13 on average (Hershfield 1961; Weiss 1964), but a single storm's ratio can be anywhere from 1 to above it. So where a storm is compared with a design value (NOAA Atlas 14 return periods, notebook 10), both the clock-hour value and the value × 1.13 are shown, as a range. Notebook 10 section 2 labels a depth with the two Atlas 14 return-period columns it falls between, without interpolating; a storm longer than an hour also gets its total, read at the next longer tabulated duration, which gives a floor ("at least"). Appendix A9 interpolates between columns on log scales, a display reading (**judgment call**) | notebooks 10–13 (notebook 10 sections 1 and 2) |
| Usable one-minute event | A rain event in the LaGuardia or JFK 5-minute record is used only if its total is within 25 % of the same gauge's hourly reports over the same hours, at least 95 % of its minutes were reported, and none of those hourly reports is missing. A 5-minute interval ending at t falls in the METAR hour labelled trunc(t + 5 min) + 1 h | **Judgment call:** the one-minute record has gaps and, at times, spurious rain (notebook 10 Appendix A4); the hourly reports from the same gauge are the reference. Notebook 11 Appendix B1 plots how many events pass | `floodnet.check_one_minute_events`; notebook 10 section 1 and Appendix A4, notebook 11 |
| Mesonet cleaning | Values below 0 or of 393 or more are missing-data codes and are dropped; each station's switch from millimetres to inches (late 2024) is the date that best fits its daily totals against the nearest ASOS gauge, using days with at least 0.2 in at that gauge (**judgment call:** enough rain for a ratio to mean something; notebook 10 suggests trying 0.5 in); rain reported inside the window where the unit can't be determined is set to missing | Physical bounds (rain is not negative; the world-record hourly rainfall is about 305 mm). The two units differ 25-fold, far more than daily rain differs between gauges a few kilometres apart | notebook 10 Appendix A2 |
| Inter-gauge correlation | Pearson correlation of hourly totals between two gauges, over hours when at least one recorded rain and both reported; fitted as ρ(d) = ρ₀ exp(−d/d₀), separately for May–September and October–April | Standard description of rainfall spatial dependence (Habib et al. 2001; Ciach & Krajewski 2006). Notebook 10 Appendix A6 repeats it with Spearman (rank) correlation and by network; only one pair of gauges is closer than about 5 km, so the curve's shape at short distances is assumed | notebook 10 section 3; Appendix A6 |
| Complete gauge day | A gauge's day counts only if it reported at least 23 of its 24 hours; in a gauge-to-gauge comparison of daily totals, both gauges must | **Judgment call:** a missing hour or two can't hide much of a day's rain; more would bias the comparison low | notebook 10 section 3 and Appendix A3 |
| Watching a rain event | A sensor counts as watching a rain event if it was installed before the event and not removed before it ended | Sensor metadata; assumes continuous operation (caveat 6), which dilutes effects toward none. **Judgment call:** notebook 13 Appendix D1 also compares counting only events between each sensor's first and last recorded event, which leans the other way (it keeps sites that do flood); conclusions rest on what both agree on. Notebook 13 splits each pair's outcome: a flood, a shallower event only (the sensor was recording), or no event recorded, inside or outside the sensor's recorded span (its first to last recorded event); coverage is unknown for the last two, which are never counted as dry. Its recorded-span check (Appendix D1) also keeps storms with a matched event, because a storm starts before the flood it causes and a sensor's first flood would otherwise fall outside the span. Results give the number of ET dates their floods' rain events started on ("storm dates") as a rough count of separate storms: one storm can span two dates, and two can share one | `floodnet.sensor_storm_pairs`; notebooks 12, 13 |
| Rain–flood match | A flood belongs to a rain event at the sensor's gauge if it starts between 1 h before the event starts and 3 h after it ends | **Judgment call:** the 1 h lead allows for rain reaching the sensor before the gauge; 3 h allows for slow-draining sites. Notebooks 12 and 13 (appendices) plot the flooded storms and the match rate with (0 h, 1 h) and (2 h, 6 h) windows | `floodnet.sensor_storm_pairs`; notebook 11; notebook 12 (sections 1–5, Appendix C); notebook 13 (sections 1–6, Appendix D2) |
| Time inside storm windows | For each flood at a non-tidal sensor, the share of the sensor's installed hours (install date to removal or data cutoff, hours its gauge reported) that fall inside the union of its gauge's "Rain–flood match" windows; averaged over floods. Compared with the share of floods matched to a rain event | Descriptive benchmark: what the match rate would be if floods fell at random times while sensors were installed. Not a probability: floods cluster in seasons and storms. The union means windows aren't counted twice where they overlap | notebook 13 section 5 |
| Delay after the burst | For one worked storm: time from the middle of the wettest 15 minutes at a one-minute gauge to a nearby sensor's flood peak (deepest profile reading); nearby means within 5 km of the gauge | **Judgment call** for nearby: notebook 10 shows how agreement between gauges falls with distance (caveat 12). Descriptive timing for one storm; no network-wide timing statistic is drawn, because few storms have one-minute rain near enough sensors, and hourly rain can't time a lag of minutes | notebook 11 section 4 |
| Usable example peak | A worked example's flood is used only if no gap between its readings that reaches into the 30 minutes either side of the peak is longer than 5 minutes | **Judgment call:** readings are usually a minute apart; a wider gap could hide the peak and blur its timing (caveat 2) | notebook 11 |
| Toy street | A synthetic single-storage water balance used to teach, not fitted or applied to any sensor: runoff C·i·A arrives at once (C = 0.9, A = 1 acre), an inlet drains it up to a fixed capacity (1 ft³/s), and depth is stored volume ÷ the low spot's area (2,000 ft², flat-bottomed); one-minute steps. Its invented storm is 1 in over 60 min, rising and falling evenly. In notebook 12 the inlet can also drain into an invented sewer: one storage (2,000 ft³) that empties to its outfall at a fixed rate below the inlet's capacity (0.4 ft³/s) and starts empty or partly full; the inlet then passes no more than the sewer has room for | **Teaching example; the parameter values have no grounded basis** and describe no real street or sewer. The structure is the runoff side of SWMM's surface water balance (Rossman & Huber 2016, Eq. 3-1) and its ponded node (Rossman 2017, section 3.3.6), with the rational method's C·i·A inflow (ASCE & WEF 1992); the sewer is a lumped form of SWMM's nodes and conduits, where a node floods when the pipe below it is full (Rossman 2017, sections 3.3.5–3.3.7). Compared with observations on timing only, never on depth; notebook 12 compares them only by the shape of the response, never on depth or exact timing | `floodnet.toy_street`; notebook 11 sections 2–5; notebook 12 section 2 |
| Storm response at a sensor | For one sensor, every rain event at its gauge while it was installed ("Watching a rain event"), with the deepest reading of any event matched to it ("Rain–flood match"), a storm with no matched event is "no event recorded", never 0: the sensor may have been offline or the rain may have missed the street (caveats 6, 12) | No new parameter: combines the two rows it names. The match window is applied to every event (> 10 mm), and the deepest reading tells floods (≥ 4 in) apart | notebook 12 sections 1, 4 |
| Silent stretch | For one sensor, the longest interval while installed and up to the data cutoff with no recorded event: from the install date (start of that ET day) or the end of an event, to the start of the next event or the cutoff (or the end of the removal date) | Descriptive, no threshold. Shows where installed time may not have been observed time (caveat 6); not evidence of downtime on its own. Notebook 12 prints how many other non-tidal sensors sharing the same gauge, installed throughout and with events both before and after it, were silent over the same stretch | notebook 12 sections 1, 5 |
| Antecedent rain | For one storm, the rain at the sensor's rain gauge in the 1, 3 and 5 days before the storm's first wet hour began, the storm's own rain excluded; a window counts only if at least 23 hours per day of it reported | **Judgment call, no grounded basis yet:** a sewer that drains freely to its outfall empties within hours of the rain ending, so the 1-day window is the one closest to its state; the 3- and 5-day windows describe wet spells. Shown side by side rather than one chosen. The 6 h dry rule can split one weather system into several storms, so a window can hold the earlier part of the same system. The completeness rule is "Complete gauge day"'s. Descriptive only: wet spells and intense storms both cluster in late summer, gauge rain is not the sewer's state (caveats 4, 12), and storms with no event include storms the sensor missed (caveat 6) | notebook 12 section 4 |
| Time at the sensor | For one event, from its first to its last profile reading > 10 mm; time ≥ 4 in is the sum of the intervals between consecutive readings both ≥ 4 in and at most 6 min apart; for a storm, summed over the events matched to it | FloodNet's event threshold and the Flood tier. **Judgment call:** 6 min allows one step of the 5-minute sampling some sensors used before November 2021, with the few seconds of drift in its readings; a longer gap is left out and counted. Computed from the profile because the summary columns (`duration_mins`, `duration_above_4_inches_mins`) can disagree with it (caveat 2). Not drainage performance (caveat 4); shorter at a sensor mounted higher above the low point (caveat 1) | notebook 12 section 4; notebook 15 section 6 (time Ida's water stood above the dip's spill level) |
| Rain bands | Rain–sensor pairs grouped by the storm total (0–0.5, 0.5–1, 1–2, ≥ 2 in) and the wettest hour (0–0.25, 0.25–0.5, 0.5–1, ≥ 1 in) at the gauge, with finer bins for the share-by-bin chart | **Judgment call, no grounded basis yet:** round numbers chosen to keep enough pairs in each band. Notebook 13 Appendix D3 re-draws the main comparisons with splits at 0.4 and 0.6 in (hour) and 1.5 and 2.5 in (total) | notebook 13 (sections 5 and 6, Appendix D3) |
| Tide gauge for a sensor | The nearest of six tide gauges with a NAVD88 tie (NOAA: The Battery, Kings Point, Sandy Hook; USGS: Jamaica Bay at Inwood, Rockaway Inlet, East Rockaway Inlet) by straight-line distance | **Judgment call:** distance ignores channels and inlets; notebook 14 prints each assignment and its distance and checks it against the timing of flood peaks relative to high water. NOAA's Bergen Point gauge (Kill Van Kull) has no published NAVD88 tie and is left out. See caveat 14 | `floodnet.nearest_gauge`; notebook 14 |
| High water | The highest 6-minute reading in each period the water is above its tidal-day (24.84 h) running mean; peaks less than 6.2 h apart merged, keeping the higher | Half the M2 period (as in "Separate tidal rise"); the running mean removes the tide but keeps surge. Notebook 14 Appendix E1 compares these with NOAA's own high/low product | `floodnet.high_waters`; notebook 14 |
| Gauge tracks site | A tidal sensor's gauge counts as tracking it if the interquartile range of its flood-peak offsets (flood peak minus the nearest gauge high water) is at most 2.07 h, a sixth of the M2 period, over at least 3 floods. Sensors that fail are left out of the flood-level comparisons | **Judgment call:** a gauge that represents a site should give it a consistent lag. Notebook 14 Appendix E2 prints the count at 1 h and 3 h | `floodnet.tide_peak_offsets`; notebook 14 sections 4 and 7 |
| Same spot | Two sensors within 100 m of each other are treated as the same street location, e.g. a replacement sensor (caveat 9) | **Judgment call:** a street block's length; used only to show other sensors at a worked example's spot and to compare nearby sensors' flood levels, not to merge records | notebook 14 sections 4 and 7 |
| Flooded high water | A gauge high water when the sensor recorded an event (or, for the flood level, a flood ≥ 4 in) overlapping the window from 3.1 h before to 3.1 h after it | 3.1 h is a quarter of the M2 period, so successive windows don't overlap. An event spanning several tides credits each one (caveat 3) | `floodnet.site_high_waters`; notebook 14 |
| Dry high water | A high water with no rain (< 0.01 in) at the sensor's rain gauge from 6 h before to 3.1 h after it | **Judgment call:** 6 h matches the rain-event gap; separates tide-only flooding from flooding where rain may have added water. 0.01 in is the gauges' resolution | `floodnet.site_high_waters`; notebook 14 |
| Street flood level | For one tidal sensor, its dry high waters grouped into 0.25 ft bands of gauge level; bands holding fewer than 3 high waters are not counted; the flood level is the lowest remaining band in which at least half of the high waters flooded the sensor (≥ 4 in), given only for sensors with ≥ 3 flooded dry high waters. It is a first crossing: bands above it can fall back below half | **Judgment call:** "more often than not": the lowest level at which the street flooded at least half the time. 0.25 ft is a display choice; the minimum of 3 as in "Minimum floods". The true trigger can sit anywhere in the band. Biased upward by sensor downtime (caveat 6). Notebook 14 Appendix E4 re-draws it with 0.5 ft bands and a ±2 h window | notebook 14 sections 5–7 |
| NOAA minor flood threshold | 0.04 × great diurnal range + 0.50 m above MHHW at the gauge | Sweet et al. (2018), NOAA's nationally consistent high-tide-flooding threshold. NOAA gauges: NOAA's published value (from its 1983–2001 epoch datums). USGS gauges have no published datums, so the formula is applied to their 2020–2026 record and labelled so; that version sits higher by the sea-level rise since the epoch, which overstates how far below it a site floods | `floodnet.minor_flood_thresholds`; notebook 14 sections 3, 6 and 7 |

### Terrain (Engineering notebooks 15–16)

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
| Sensor-to-low-spot difference (DEM) | DEM elevation at the sensor's published location minus at the low spot; also the range over cells within 10 ft of that location on the sidewalk side of the nearest curb line | DEM reading. **Judgment call:** 10 ft allows for the sensor's mounting point not being published; the sidewalk side because sensors hang over the sidewalk (caveat 1). Where the ground rises steeply behind the curb the range is wide and can't confirm an offset by containing it; notebook 15 Appendix A2 prints it at 3, 5 and 15 ft. **Judgment call:** whether the DEM agrees with FloodNet's offset is judged within 3 ft of the published location, allowing for a few feet of error in it; Appendix A2 shows 5 ft. Notebook 15 also prints the nearest sidewalk cell where the DEM gives FloodNet's offset | notebook 15 sections 4 and 6; notebook 16 section 1 |
| Ponding potential, spill depth | Cells at or below a level water surface connected (8-neighbour, buildings excluded) to the low spot, raised in 1 in steps; the dip spills at the first level whose wet area takes in a cell lower than the low spot or touches the edge of the square. Lower ground means the dip overflows into a neighbouring depression; the two pool together only once that one is full, which depends on its own way out, possibly beyond the square. The ground beyond the edge is unknown and could rise again, so a spill found only at the edge is a lower bound and is reported as "at least". The notebook prints which rule fired, where the dip overflows and what lies beyond. Spill depth is reported as the 1 in range it lies in; volume (and area) against depth is the dip's storage curve. The Flood Maps comparison counts the contiguous area where water would stand ≥ 4 in deep with the dip full | Depression storage by flat filling (Planchon & Darboux 2001), cross-checked by a priority-flood fill of the square (Barnes et al. 2014; notebook 15 Appendix A4), which shares the edge assumption, so it checks the calculation, not the rim. A level surface is a fair first approximation within one dip (caveat 11), not beyond it. Buildings as voids and the 4 in / 12 in tiers follow DEP's Flood Maps method (Stormwater Resiliency Plan 2021, Appendix B); its 0.25-acre minimum is quoted for comparison, not applied. 1 in steps are a display resolution. **Teaching estimate, not a flood extent** | notebook 15 section 5 |
| Depth at the low spot (estimate) | Sensor depth plus the height difference, either FloodNet's `lowest_point_height_delta_inches` or the DEM's; compared with the spill depth as a range over both differences and the DEM's range within 3 ft of the published location | FloodNet's own example (data description; caveat 1). Assumes a level water surface between sensor and low spot; flowing water slopes, which makes the estimate rougher | notebook 15 section 6; notebook 16 section 1 |
| Elevation model, wide area | The 2017 DEM over a fixed rectangle around a sensor, fetched as 1 ft tiles, each converted to feet and units-checked, then averaged over 3 × 3 cells to 3 ft; a 3 ft cell holding any missing 1 ft cell is missing. Cells below 1 ft NAVD88 are water and set missing, counted per tile. The rectangle is set from a 10 ft nearest-neighbour scout of the contributing area plus at least 500 ft on every side, and is large enough only if the edge tests ("Contributing area (terrain)") pass; where one fails, the rectangle is enlarged on that side within the 20 MB guard and fetched again (notebook 16 did so once, 1,200 ft east and south) | **Judgment call:** 3 ft keeps 60–100 ft streets 20–33 cells wide and the file within 20 MB; block averaging is a common way to coarsen a DEM, and it lowers ridges, raises pits and smooths a curb into a slope about 3 ft wide. Notebook 16 reads the corner at 1 ft and compares 1 ft with 3 ft there, and 3 ft with 6 ft over the whole window (Appendix A3). Units check: each tile's land heights must be whole hundredths of a foot, and saved values whole multiples of 1/900 ft, which a mean of nine hundredths must be. The water rule exists because the hydroflattened DEM sets open water to one flat level (0.2 m at the Gowanus Canal), which is not a hundredth of a foot; land here lies well above 1 ft, and notebook 16 Appendix A5 lists the mapped water the rule touches. Hydroflattened, not hydro-enforced: the city's hydro-enforced DEM, which carries water under bridges and culverts, isn't served by NYS ITS, and the city's hydrography maps no water in this window but the canal and its basin (notebook 16 Appendix A5) | `floodnet.fetch_dem_area`; notebook 16 |
| Terrain conditioning | Buildings are walls (a cell whose centre lies in a footprint); no diagonal step between two walls; water leaves at the window edge, at the Gowanus Canal's mapped water (any cell it touches) and at missing cells; every other depression is filled (Priority-Flood+ε) so each cell drains. Cells the fill can't reach are "no surface outlet" | Buildings as voids follow DEP's Flood Maps method (Stormwater Resiliency Plan 2021, Appendix B); filling before delineation, Jenson & Domingue (1988), Planchon & Darboux (2001), Barnes et al. (2014). **Judgment calls:** the cell-centre rule (checked with every touched cell a wall) and the diagonal rule (checked with diagonals allowed). Filling assumes every depression uphill is already full, the large-storm case; notebook 16 Appendix A2 also shows unfilled dips and buildings ignored | `floodnet.fill_depressions`; notebook 16 |
| Flow direction | D8: each cell drains to the neighbour with the steepest descent (drop ÷ distance) on the conditioned surface; walls are never targets | O'Callaghan & Mark (1984), the standard for delineating drainage areas: it gives one clear boundary. Multiple-direction methods (Quinn et al. 1991; Tarboton 1997) share flow where it splits, as at a crowned intersection, and would turn the divide into a band of partial contribution, whose width isn't computed here; notebook 16 Appendix A3's 6 ft comparison indicates how firm the divide is | notebook 16 |
| Pour point (dip) | Notebook 15's dip full: the open cells connected to the low spot strictly below its fill level, taken as one sink and entered in the fill as an outlet at that level | **Judgment call:** inside a filled dip D8 directions are arbitrary, so a single cell's area is unstable (notebook 16 Appendix A1). Strictly below, because heights come in hundredths of a foot and ground beyond the rim can sit exactly at the fill level. If lower ground beyond the rim (the lowland: the lowest ground the dip's water reaches when raised one more inch, notebook 15's step) drains into the sink in the large-storm case, the two pool together: notebook 16 traces the overflow, prints the share of the area that drains through that lowland and how far apart the two fill levels are, and reports the area with the lowland's ground as one of the alternatives, because a margin within the elevation model's error can't settle it and water standing above both levels joins them | notebook 16 |
| Contributing area (terrain) | Every open cell whose flow path reaches the pour point; reported as open ground, as the gross area inside its outline, with building footprints and no-surface-outlet cells separately; given as a range over the reasonable alternatives (cell rule for buildings, diagonal rule, 6 ft cells, dip and lowland as one pond), with the largest source named; also the depth of rain the filled hollows inside it hold, and the area without ground behind deep hollows ("Deep hollow"). Edge tests: (a) the area doesn't touch the window's edge; (b) its outline borders no ground that drains into hollows spilling at the edge | Definition (O'Callaghan & Mark 1984). Bounds where **surface** water could come from if nothing drained on the way (caveat 16); a backed-up sewer can bring water from beyond it. Valid only if both edge tests pass: ground beyond the edge is unknown, and (b) catches a hollow that would join the area if the map were larger. Notebook 16 Appendix A6 compares the 10 ft scout's area, printed only | notebook 16 |
| Deep hollow | A filled hollow (cells the depression fill raised, connected 8-neighbour) whose deepest fill exceeds 1 ft. The contributing area is also reported without the ground whose flow path reaches the pour point only through such a hollow; 3 ft is printed as a check | **Judgment call, no grounded basis yet:** filling every hollow ("Terrain conditioning") also fills back yards walled in by rowhouses, sunken stairwells and lots to the level of their lowest surface gap, often many feet, which their real drainage (soil, yard drains) never lets happen. 1 ft is well above the pits of LiDAR noise and blurred curbs (caveat 15) and below a yard's walls. The two areas bracket the terrain's surface contribution before inlets (caveat 16); neither is an observed extent. Not every deep hollow is a yard: a small, deep pit in the open is often a stair or opening below street level, which takes water in, and a broad sag a foot deep in a street really does pond, so notebook 16 prints the share of deep-hollow cells within 15 ft of a building and names the hollows that hold back the most ground. 15 ft is descriptive, **judgment call:** about the depth of a stairwell or areaway plus a cell, well under a rowhouse yard; it labels no hollow |  notebook 16 section 5 |
| Inlet-bounded area | The part of the terrain contributing area whose flow path reaches the pour point without passing within 10 ft of a DEP catch basin; basins within 10 ft of the dip count as arriving | **Judgment call:** assumes every mapped inlet uphill captures all flow reaching it, the opposite extreme to the terrain area; a bound only under the mapped inlets. 10 ft is about a gutter's width plus the inlet's offset from the curb line and the 3 ft cell; notebook 16 Appendix A4 prints 5 and 20 ft. Not an engineered subcatchment: real inlets let flow bypass, and DEP's subcatchments come from pipes and manholes | notebook 16 |
| Roadway (street geometry) | An open cell is roadway if the straight segment from its centre to the nearest street centreline (CSCL) crosses no curb line; no centreline within 60 ft: unclassified. Applied to flow-path cells draining at least 0.25 acre (the maps' display threshold), and reported over all of them as well as over the classified ones | **Judgment call:** the same "which side of the curb" idea as "Sensor-to-low-spot difference (DEM)"; curb lines are lines with gaps, so no roadway polygon is built. 60 ft is about half the widest street here (4th Av, ≈ 100 ft) plus a sidewalk. The unclassified share is printed; in Park Slope it is mostly paths through the back yards in the middle of blocks | notebook 16 |
| Longest flow path, relief, slope | Longest D8 path to the pour point (ft); elevation where it starts minus the dip's fill level (ft); their ratio (%), an average along the path | Standard catchment descriptors (ASCE & WEF 1992). D8 lengths run up to ≈ 8 % long off the grid's axes; on a 3 ft DEM with buildings as walls the path follows streets, not a straight line | notebook 16 |

## FloodNet data caveats

### What the sensors can see
1. **Depth is measured at the sensor, not at the lowest point.** Sensors
   hang from existing street infrastructure such as sign posts, so they usually
   sit above the lowest nearby point, where water collects first. The offset
   is in `lowest_point_height_delta_inches`. FloodNet's example: a sensor 4 in
   above the local low point misses floods shallower than 4 in, and a 10 in
   reading means about 14 in at the low point. Most sensors are also mounted
   over sidewalks, so they don't register water in the roadway until it tops
   the curb. Two consequences:
   - The flood and severe-flood tiers apply to depth at the sensor, which is a
     lower bound on the deepest water nearby. The Flood Maps tiers classify
     modeled flood areas; applying them at one sensor is an adaptation.
   - Comparing raw depths across sensors partly compares mounting height.
     Notebooks that rank or compare depths across sensors say so.
2. **Peaks can be spurious, and snow interferes.** Objects under a sensor
   (people, vehicles, trash) can leave anomalous readings. A single bad point
   can inflate `max_depth_inches` and distort `onset_time_mins` and
   `drain_time_mins`. Snow piled under a sensor can produce false readings or
   hide a flood shallower than the pile. Rankings by maximum depth and winter
   results deserve the most scrutiny. An unusually long event at a non-tidal
   sensor can be spurious (an object or snow pile left under the sensor can
   hold readings above 10 mm for hours or days) or real (water ponding where
   it can't drain); check the depth profile before reading it either way.
   Readings are usually a minute apart, but gaps of 5 minutes or more occur
   throughout the record, not only before November 2021, when some sensors
   sampled every 5 minutes. Where readings are sparse, onset, drain and
   threshold-crossing times are coarser. A few events also disagree with
   themselves or with the metadata: the deepest reading in the depth profile
   can differ from `max_depth_inches`, and an event can start before its
   sensor's `date_installed`. Check both before relying on a single event.

### What the observations mean
3. **Split tidal vs. non-tidal.** `tidally_influenced` (sensor metadata) marks
   two distinct flooding regimes. Analyze them separately or facet/color by the
   flag. A table or statistic that pools both groups is acceptable only when
   it is followed by the same view broken out by the flag. Tidal sensors flood
   with high tides, roughly twice a day, so a few coastal sites can dominate
   any pooled count. The flag is per sensor, not per event: a tidal sensor can
   still record rain-driven floods. Rain-based rules such as the episode
   grouping apply to non-tidal sensors only.
   - Exception: notebook 03's storm plots (`plot_storm_events`) pool both
     groups, because each shows the timing and shape of the events in one
     storm's window and doesn't rank or summarize sensors. This doesn't extend
     to other plots, or to counts or statistics taken from a storm, which still
     follow the rule above.
   - An event at a tidal sensor can span several high tides. FloodNet's
     events can include stretches where depth drops to 10 mm or below, so
     successive tides can join into one event even if the water drains
     between them. That event counts once, its `duration_mins` includes the
     low-tide troughs, and it outranks single-tide events in any per-event
     duration ranking or average. `duration_above_4_inches_mins` excludes
     time below 4 in but still adds up every tide. Where this happens,
     per-event results partly measure how many tides merged. Many long tidal
     events show one sustained peak instead, and notebook 08 section 2 counts
     how many floods hold more than one separate rise. Check that count, and
     the depth profile, before reading a long tidal event either way.
4. **Surface observations only.** These data contain no rainfall or drainage
   records. Conclusions stay at the surface hydrology the sensors observe:
   don't attribute floods to sewer capacity or storm intensity.
   `drain_time_mins` is recession at the sensor, not sewer performance. Rain
   episodes are an exploratory way to group events, inferred from flood timing,
   not confirmed rain events. The event itself is FloodNet's definition; the
   episode is ours, and a different gap would give different episodes. The
   6 h rule is also applied differently from its origin:
   - In rainfall analysis it is a dry gap in one gauge's record. Here it is a
     gap between flood events anywhere in the non-tidal network. A gap between
     floods is not a dry period: it is shortened by the time water takes to
     drain and lengthened by the time it takes to rise.
   - Because it is network-wide, the rule depends on network size. With more
     sensors deployed, it is more likely that some sensor is flooded within any
     6 h window, so later episodes may chain together and run longer than early
     ones. Compare episode counts or durations across years with this in mind.

   For rainfall, FloodNet recommends NYS Mesonet / NYC Micronet 5-minute
   station data; for tides, NOAA and USGS tide gauges.
5. **Observations ≠ vulnerability.** High depth or frequency at a sensor reflects
   where rain fell, where the sensor could be mounted (caveat 1) and how the
   site was chosen. Sites are not a random sample of the city: FloodNet installs
   sensors at known flood-prone locations (see Mydlarz et al. 2024 and Ceferino
   et al. 2023 for how sites are selected). Describe rankings as "observed at this sensor".
   Don't generalize them to neighborhoods or boroughs or treat them as a
   ranking of vulnerability, which also depends on exposure and the capacity to
   cope. Even comparing how prone sites are to flooding requires conditioning on
   rainfall.

### Coverage over time
6. **No events ≠ no flooding.** The dataset has no sensor uptime record. A
   sensor misses floods while offline awaiting repair, when weak connectivity
   leaves too few readings to confirm an event, or under snow. Many deployed
   sensors have recorded no events at all. Exposure calculations assume
   continuous operation, which makes them an upper bound on time actually
   observed; say so.
7. **Normalize for staggered deployment.** The first sensor was installed in
   October 2020; the network has grown since and some sensors were removed.
   Raw counts by year or month therefore track network growth as much as
   flooding. For any time comparison, use exposure (events per sensor-year) or
   a fixed cohort active for the whole period. Check the install-date
   distribution first, and flag partial years and years whose sensor count is
   thin relative to the rest.
8. **Recent weeks are incomplete.** Events are published only after QC, and
   each biweekly refresh adds older events that only just cleared review
   (notebook 04 counts the new events that started before the previous
   cutoff, calling them late arrivals). The record runs only to the data
   cutoff, and the weeks just before it are likely undercounted. Don't read a
   drop in the latest weeks as a drop in flooding.
9. **A sensor is not a site.** When a sensor is replaced at the same location
   it gets a new `sensor_id`, and the replacement's metadata (including
   `tidally_influenced`) can differ from the original's. Per-sensor results
   split such a site's record across ids; `sensor_name` identifies the
   location. Say whether a result is per sensor or per site.

### Which events count
10. **FloodNet's events aren't all floods in this project's sense.** Every
    event is a verified flood to FloodNet, but it starts at > 10 mm, so many events
    are shallow, and the shallow share differs between tidal and non-tidal
    sensors. Raw event counts can skew frequency results. Whether to filter to
    floods (≥ 4 in) depends on the question, so decide deliberately and state
    which definition a count uses. `duration_above_24_inches_mins` also exists
    but is not used as a tier.

### Mapping flood extent
11. **A sensor measures a point, not an area.** Turning sensor depths into a
    flood extent, whether by projecting a sensor's water level across a DEM
    ("bathtub" mapping) or by interpolating depths between sensors, probably
    isn't best practice for street flooding. For rain-driven flooding the water
    surface is rarely level beyond the local low spot: water pools in separate
    dips and flows along streets, and curbs, buildings and storm drains shape
    where it goes, none of which a single reading captures. DEM vertical error
    can be similar in size to the depths involved, the depth at the sensor
    understates the low point (caveat 1), and sensors peak at different times.
    Modeled products such as the NYC Stormwater Flood Maps are a better starting
    point for extent, with sensor depths as point checks against them. For tidal
    flooding, a level water surface limited to land connected to the shoreline
    is a common first approximation. Any mapped extent is an estimate, not an
    observation, and is worth labeling that way.

### Outside data (Engineering notebooks 10–14)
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

### Terrain (Engineering notebooks 15–16)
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

## Time zones
Flood start and end times are published in UTC (the data dictionary labels them
GMT), with no offset in the values. The notebooks keep these UTC columns and add
New York local-time copies with an `_et` suffix (`America/New_York`, which
handles daylight saving) using `floodnet.to_local_time()`. Anything read off a
calendar or clock (hour of day, date, month, year) uses the `_et` columns, and
times shown in tables and plots are labeled ET. Durations are the same in either
zone. Sensor install and removal dates are calendar dates and are not converted.

## References
- FloodNet. *FloodNet NYC – Data Description* (March 2026). Attached to the
  NYC Open Data datasets; copy in
  [`data/`](data/Floodnet_Open_Data_-_Data_Description_03.05.2026.pdf).
- Mydlarz, C., et al. (2024). FloodNet: Low-cost ultrasonic sensors for
  real-time measurement of hyperlocal, street-level floods in New York City.
  *Water Resources Research*, 60, e2023WR036806.
  <https://doi.org/10.1029/2023WR036806>
- Ceferino, L., et al. (2023). *Developing a Framework to Optimize FloodNet
  Sensor Deployments around NYC for Equitable and Impact-Based Hyper-Local
  Street-Level Flood Monitoring and Data Collection.*
  <https://rosap.ntl.bts.gov/view/dot/68526>
- NYC Mayor's Office of Climate & Environmental Justice / DEP (2021).
  *Stormwater Resiliency Plan* (methodology for the Stormwater Flood Maps
  depth tiers). <https://www.nyc.gov/assets/orr/pdf/publications/stormwater-resiliency-plan.pdf>
- NYC Stormwater Flood Maps. <https://www.nyc.gov/stormwater-map>
- Driscoll, E. D., Palhegyi, G. E., Strecker, E. W., & Shelley, P. E. (1989).
  *Analysis of Storm Event Characteristics for Selected Rainfall Gauges
  Throughout the United States.* U.S. EPA. (Source of the 6 h minimum
  interevent time convention.)
- Tukey, J. W. (1977). *Exploratory Data Analysis.* Addison-Wesley. (Source
  of the 1.5 × IQR outlier rule.)
- Wilson, E. B. (1927). Probable inference, the law of succession, and
  statistical inference. *Journal of the American Statistical Association*,
  22(158), 209–212. <https://doi.org/10.2307/2276774>

References for the Engineering notebooks (10–14):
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
- The Stormwater Resiliency Plan (2021), listed above, Appendix B: Modeling
  Approach.

**Citing the data.** FloodNet asks that publications list the project as
"FloodNet (New York University and The City University of New York)" and cite
Mydlarz et al. (2024).
