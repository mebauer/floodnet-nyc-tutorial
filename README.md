# FloodNet NYC Tutorials
Author: Mark Bauer

### Disclaimer
This analysis uses the FloodNet NYC datasets on NYC Open Data, but is not endorsed by The City of New York. The City of New York cannot vouch for the data or analyses derived from these data after the data have been retrieved from NYC Open Data or related websites.

--------------- 

# FloodNet NYC Data
FloodNet NYC consists of two datasets, both can be found on [NYC Open Data](https://data.cityofnewyork.us/browse?Data-Collection_Data-Collection=FloodNet+NYC&sortBy=relevance&page=1&pageSize=20):
- [Street Flooding Events Measured by FloodNet Sensors](https://data.cityofnewyork.us/Environment/FloodNet-Street-Flooding-Events-Measured-by-FloodN/aq7i-eu5q/about_data): Data presented here were collected by the FloodNet project, which is a collaboration between researchers at academic institutions (New York University and the City University of New York) and NYC government agencies (NYC Department of Environmental Protection, Mayor's Office of Climate & Environmental Justice, Office of Technology & Innovation), working with NYC residents. Data on flood water depth were collected by FloodNet sensors in one minute intervals, then analyzed to develop the flood event summary statistics presented here. A flood event is defined as a series of water depth measurements greater than 10 mm; all measured flood events presented here have undergone QC by a member of the FloodNet team.

- [Sensor Deployment Metadata](https://data.cityofnewyork.us/Environment/FloodNet-Sensor-Deployment-Metadata/kb2e-tjy3/about_data): This data consists of metadata for each FloodNet sensor including its location. This data can be used to associate FloodNet sensor metadata with Flood Events in the ""FloodNet: Street Flooding Events Measured by FloodNet Sensors"" dataset. The ""Sensor ID"" column in each dataset should be used to make the association.

From NYC Open Data:
>See attached data description document for more details on data collection, analysis & the publication to cite if using the data or including it in any publication or public presentation.
>
>More information on the FloodNet project can be found here: https://www.floodnet.nyc
>
>Visualization of the data in an online data dashboard can be found here: https://dataviz.floodnet.nyc

# 1. Introduction
FloodNet NYC is a network of low-cost sensors that measure hyperlocal, street-level flooding across New York City in near real time. These tutorials walk through downloading, inspecting, and analyzing the two FloodNet datasets published on NYC Open Data, from a first look at the raw data through sensor rankings and detailed flood-event profiles. They are written for anyone interested in flooding in New York City, and no engineering background is assumed. The questions and methods are steered toward urban hydrology and stormwater engineering: where and when streets flood, how its timing points to rain or tide, and what the observations can and can't tell us about why.

The project has two tracks. **Exploratory** notebooks analyze FloodNet's two datasets mostly on their own: what the data contain, where and when sensors flood, and what the observations can and can't show. **Engineering** notebooks use the data and methods a hydrologist or stormwater engineer would: rainfall and tide records, terrain analysis, contributing areas. Neither comes first; each answers a different kind of question.

Longer-term research ideas, none of them committed work, are collected in [IMPOSSIBLE.md](IMPOSSIBLE.md).

### Goals
The goal of this project is to show how FloodNet's street-level observations can improve our understanding of urban flooding and support engineering investigations, while keeping the data and methods open to anyone who wants to use them. The FloodNet NYC program is one of my favorite programs in New York City, and I hope you find these tutorials helpful in advancing the study and analysis of flood risk.

# 2. Tutorials
**Exploratory notebooks.** Notebooks 00–09:

- [00-download-data.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/00-download-data.ipynb): How to download the FloodNet NYC data from NYC Open Data.

- [01-load-inspect.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/01-load-inspect.ipynb): Demonstrates how to inspect both the Sensor Metadata and Flood Events datasets.

- [02-sensor-rankings.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/02-sensor-rankings.ipynb): Ranks sensors and flood events by various statistics (e.g., max flood depth).

- [03-flood-profiles.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/03-flood-profiles.ipynb): Reads a flood through time, what sets FloodNet apart from flood hazard maps: the parts of a hydrograph (rising limb, peak, recession) on Hurricane Ida at Carroll St/4th Av, how timestamps are stored and what they can't resolve, floods with the same peak but different timing, and how sensors flood at different times during notable storms.

- [04-latest-refresh.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/04-latest-refresh.ipynb): Shows the flood events added in the most recent data refresh and how they rank against every event on record.

- [05-temporal-patterns.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/05-temporal-patterns.ipynb): Explores when rain-driven flooding happens, and how to count it: separating tidal from rain-driven flooding, depth thresholds, grouping events into storm episodes, why raw counts mislead, seasonality, time of day, and widespread storms, with "what not to do" notes and the limits of what this data can tell us.

- [06-rain-episodes.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/06-rain-episodes.ipynb): Checks the rain-episode grouping introduced in notebook 05: a storm walked through event by event, why the gap is measured against a running maximum, how sensitive the results are to the 6-hour threshold, and what the grouping produced across the whole record.

- [07-rise-and-peak-depth.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/07-rise-and-peak-depth.ipynb): Asks whether water that rises faster also gets deeper: how often flooding reaches 12 inches, time and rate of rise to a foot of water at tidal vs. non-tidal sensors, rank correlation on skewed data, and two checks on that correlation (measuring the rise away from the peak, and separating storm from site).

- [08-tidal-flooding.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/08-tidal-flooding.ipynb): Looks at tidal sensors on their own, using flood timing alone: how the tidal network grew and how much a few sensors dominate it, one event that spans two high tides, gaps between events that follow the 12.4-hour tide, flooding through the spring-neap cycle, and tidal floods by calendar month.

- [09-single-sensor.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/09-single-sensor.ipynb): An introduction to the data from one sensor, and a good place to start: it stands on its own and needs only notebook 00. Works for any non-tidal sensor: what its metadata says, including its height above the street's low point, what each column of an event means, how one event's depth readings produce its published numbers, every event over time by depth, the shape of each flood, and its basic statistics in one place: counts, rates, totals, a typical flood, events by year and month, and how its flood rate compares with other non-tidal sensors.

**Engineering notebooks: rain, tides and terrain.** Notebooks 00–09 use only FloodNet's two datasets (plus borough boundaries for maps), so notebooks 05, 06 and 08 infer rain and tide from *when* sensors flooded. Notebooks 10–14 bring in the rain and tide themselves, measured by public rain gauges and tide gauges, and notebooks 15 to 18 bring in the ground and its drains, from the city's elevation model, street and building maps, and drainage records. After notebook 10 introduces the rain records, they grow one step at a time: one storm at one sensor, every storm at one sensor, then every sensor, and the same steps for the tide. They use plots, counts and shares, and in notebooks 11, 12 and 18 a small invented street to experiment with; checks for specialists are in an appendix.

- [10-rainfall-data.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/10-rainfall-data.ipynb): **Measuring the Storm.** How to read a rain record: one storm's depth, duration and intensity from a hyetograph, and why an hourly report hides the burst a street drain has to take; how rare the storm was, and why the answer depends on the duration (NOAA Atlas 14); and why the nearest gauge, often kilometres away, is only an estimate of the rain on a street. It also prepares the rain records notebooks 11–14 use (NYS Mesonet and airport weather stations), including fixing a raw feed's missing-data codes and silent change of units.

- [11-anatomy-of-a-street-flood.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/11-anatomy-of-a-street-flood.ipynb): Why a street can flood many times deeper than the rain that fell, taught with one storm and one non-tidal sensor near an airport gauge: how runoff gathers into a low spot, a small invented street whose water balance you can experiment with (rain delivery, inlet capacity, contributing area, ponding area), the real storm's hyetograph and the street's depth profile on one clock (rise, peak, recession, lag), and why one depth record can't say which explanation is right.

- [12-why-storms-differ.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/12-why-storms-differ.ipynb): Why the same street floods in one storm and not another, taught with one non-tidal sensor and every storm at its gauge: a puzzle (more rain, less water), notebook 11's invented street with a sewer behind its inlet (rate-limited and storage-limited flooding, bursts close together, a part-full start), contrasting real storms, every storm's deepest water against its wettest hour and total, how long the water stayed and the rain before each storm, and why a storm with nothing recorded is not a dry one.

- [13-why-streets-differ.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/13-why-streets-differ.ipynb): Why the same rain floods some streets and not others: one storm across the sensors at one gauge, whether they got the same rain, what makes streets differ, every sensor paired with every storm (counting the ones where nothing was recorded), both ways of flooding across many storms and streets, and a map of where the sensors are.

- [14-tides-and-flood-response.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/14-tides-and-flood-response.ipynb): How to get NOAA and USGS tide-gauge records on a common height reference, read a month of tide, surge and high waters, and build NOAA's flood threshold from tidal datums by hand; then one high tide at one street, every tide at that street and the gauge level at which it floods more often than not, compared with NOAA's threshold, and the same level for every tidal street (provisional).

- [15-where-water-collects.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/15-where-water-collects.ipynb): **Where Water Collects.** Where street water gathers and how much a street can hold, taught at the Carroll St/4th Av sensor during Hurricane Ida with the city's 2017 elevation model: the ground around the sensor on a map and in cross-sections, the low spot beside a catch basin and its height below the sensor compared with FloodNet's recorded offset, how deep a level pool can get before it spills (with its storage curve), and why water standing above that depth needs more than terrain to explain it. The first of a series that follows one street from its terrain to a stormwater model.

- [16-where-water-comes-from.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/16-where-water-comes-from.ipynb): **Where Water Comes From.** Where the surface water that fills notebook 15's dip at Carroll St/4th Av could come from. Flow direction, contributing areas and divides are taught on a made-up hillside, then traced across Park Slope on the city's elevation model, with buildings as walls and hollows filled. It shows why the map must be large enough, how far the water travels, and how much smaller the area gets if every catch basin caught all the water reaching it.
- [17-rainfall-to-runoff.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/17-rainfall-to-runoff.ipynb): **How Much Rain Becomes Runoff.** Where Ida's rain went on the ground uphill of Carroll St/4th Av: held on the surface, soaked in, or run off. One invented storm on a roof, a road and a lawn shows that in a big storm nearly all the rain on pavement runs off; a map of streets, roofs and yards shows why paved isn't the same as draining to the street; and a sum you can do by hand compares Ida's street runoff with what notebook 15's dip holds, with and without the inlets on the way.
- [18-how-water-leaves-the-street.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/18-how-water-leaves-the-street.ipynb): **How Water Leaves the Street.** What decides how fast floodwater can leave Carroll St/4th Av: the chain from gutter to inlet, sewer and outfall, how much one standard city grate can take, what the city's drainage maps show and leave out, and how a falling FloodNet depth becomes a lower bound on the water leaving. It separates the time water stands from the time it takes to fall, then closes one link at a time on an invented street to show what each does to a flood.

- [19-first-swmm-model.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/19-first-swmm-model.ipynb): **Building a First Stormwater Model.** How a street becomes a model in SWMM, the EPA's stormwater model. The invented street of notebook 11 is worked out by hand and in SWMM; then Carroll St/4th Av is built from the dip, streets and grates of notebooks 15–18, radar rain, the recorded tide, and a sewer pipe that has to be assumed from what the city says about it. The model is laid over the real street map, and Hurricane Ida is followed through the dip and the pipe minute by minute. It checks that the model keeps track of its water, breaks one part at a time, and sets the rules for testing it. The comparison with real floods is in notebook 20.
- [20-model-evaluation.ipynb](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/notebooks/20-model-evaluation.ipynb): **Does the Model Explain What We Saw?** Notebook 19's model beside FloodNet's floods. It teaches the difference between verifying, calibrating and validating a model, tunes two guesses on three storms, tests the result on storms kept out of the tuning, and shows why several versions of the model fit about equally well. It ends with what the misses teach, starting with a radar map of the rain.

**Setup.** The notebooks are in `notebooks/`, and the code they share is a small Python package, `floodnet`, in `src/floodnet/`. From the repo folder, `conda env create -f environment.yml` creates `floodnet_env` with the package installed; `conda activate floodnet_env` turns it on. If you already have an older `floodnet_env`, run `pip install --no-deps -e .` in it once, and `pip install pyswmm` for notebooks 19 and 20.

**Re-running the notebooks.** With `floodnet_env` active, `make notebooks` re-runs notebooks 01–09 in order on the data already in `data/`. `make refresh` first downloads new data with notebook 00, then re-runs 01–09. The Engineering notebooks 10–20 teach methods and don't need the latest data, so they run only with `make engineering`; notebooks 10 and 14 then download the rain and tide records again if FloodNet's data have moved past them, which takes about 20 minutes. All three stop at the first notebook that fails.

**Running the tests.** With `floodnet_env` active, `make test` checks the `floodnet` package in a few seconds, with no network. If your `floodnet_env` has no `pytest`, run `conda install -n floodnet_env -c conda-forge pytest` once. The tests in `tests/` use small examples whose answers can be worked out by hand; they also check that the saved data are consistent and that the notebooks call only functions that exist. They don't run the notebooks. GitHub runs them on every push to `main` and every pull request.

To change the package, write the test first: add one that describes the result you want, run `make test` to see it fail, then write the code that makes it pass. For a bug, the first test is one that reproduces it.

# 3. Data 
- Street Flooding Events Measured by FloodNet Sensors. Retrieved from https://data.cityofnewyork.us/Environment/FloodNet-Street-Flooding-Events-Measured-by-FloodN/aq7i-eu5q/about_data

- Sensor Deployment Metadata. Retrieved from https://data.cityofnewyork.us/Environment/FloodNet-Sensor-Deployment-Metadata/kb2e-tjy3/about_data

**Methods and data caveats.** Definitions, parameters, data caveats and time-zone handling for FloodNet's data are in [METHODS.md](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/METHODS.md). The rain, tide, terrain and runoff methods the Engineering notebooks add are in [ENGINEERING.md](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/ENGINEERING.md). Read METHODS.md before building your own analysis on this data.

**Other datasets.** Elevation, land cover, drainage, rain and tide datasets for studying flooding alongside FloodNet are listed in [DATASETS.md](DATASETS.md).

**License.** The code and tutorials are under the [MIT License](LICENSE). Data and documents from FloodNet and other sources, including the copies in `data/`, are not covered by it and remain subject to their publishers' terms. FloodNet licenses its own [data repository](https://github.com/floodnet-nyc/floodnet-data) under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) (attribution, noncommercial use, share alike). The copies here come from NYC Open Data, whose FloodNet listings don't name a license; for questions about reuse, contact FloodNet at info@floodnet.nyc.

**AI assistance.** I used Claude (Anthropic's Claude Code) to help write the code, notebooks and documentation in this repo. I reviewed the work and am responsible for it. The assistant's configuration files (`CLAUDE.md`, `.claude/`) are personal setup and aren't included. The one exception is [METHODS.md](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/METHODS.md): the assistant's instructions load it directly, so the definitions and caveats you read there are the ones the AI worked under. If you analyze this data with an AI assistant, consider giving it METHODS.md too. The assistant also works under a project scope document (`PROJECT_SCOPE.md`) that sets out the project's two tracks and the engineering questions the Engineering track aims to address; it isn't published for now.

# 4. FloodNet Resources

Start here to understand the FloodNet sensor network, datasets, methodology, quality control, and applications of hyperlocal street-flood measurements in New York City.

## Foundational Research

* [Mydlarz et al. (2024) — *FloodNet: Low-Cost Ultrasonic Sensors for Real-Time Measurement of Hyperlocal, Street-Level Floods in New York City*](https://doi.org/10.1029/2023WR036806): The primary technical paper describing FloodNet's low-cost sensor system, deployment, data collection, and measurement of hyperlocal street flooding across New York City.

* [Silverman et al. (2022) — *Making Waves: Uses of Real-Time, Hyperlocal Flood Sensor Data for Emergency Management, Resiliency Planning, and Flood Impact Mitigation*](https://doi.org/10.1016/j.watres.2022.118648): Foundational paper examining how hyperlocal flood measurements can support emergency management, resilience planning, research, and flood-impact mitigation.

* [Ceferino et al. (2023) — Developing a Framework to Optimize FloodNet Sensor Deployments around NYC for Equitable and Impact-Based Hyper-Local Street-Level Flood Monitoring and Data Collection](https://rosap.ntl.bts.gov/view/dot/68526): Research report presenting a framework for optimizing FloodNet sensor placement across New York City, emphasizing equitable deployment, flood impacts, and improved spatial coverage of hyperlocal street-level flooding.

## Community Engagement

* [FloodNet Community Engagement](https://www.floodnet.nyc/community-engagement) — Through the integration of a designated community engagement (CE) team, FloodNet NYC aims to foster sustainable impact within communities most at risk. Informed by community-based participation research methodology and implementation frameworks, our CE strategy has three prongs--community outreach, community education, and community action--and leverages a public health lens to ground our approach in both theory and practice.


## FloodNet Project & Methodology

* [FloodNet NYC](https://www.floodnet.nyc): The project's main website and central starting point for information about the FloodNet NYC program.

* [FloodNet Data Dashboard](https://dataviz.floodnet.nyc): Interactive dashboard for viewing and exploring real-time and historical measurements from FloodNet sensors across New York City.

* [FloodNet NYC — Sensors & Data / Methodology](https://www.floodnet.nyc/methodology): Background on FloodNet sensor hardware, deployment, data collection, and the quality-control processes behind the published datasets.

* [FloodNet NYC — Flood Event Summaries](https://www.floodnet.nyc/flood-event-summaries): Describes FloodNet flood-event summary statistics and provides visualizations for selected measured flood events.

* [FloodNet Documentation](https://floodnet-nyc.github.io/): Technical documentation covering the sensor network, real-time data pipeline, quality assurance, and quality control.

* [Science and Resilience Institute at Jamaica Bay (SRIJB) — FloodNet NYC](https://srijb.org/floodnet-nyc/): Institutional and community-engagement context for FloodNet NYC, including the FloodNet Community Engagement Network Map.

# 5. NYC Engineering Reference Library

Official NYC resources for understanding stormwater runoff, sewer hydraulics, drainage infrastructure and modeled flood risk.

1. [NYC DEP — 2021 Stormwater Resiliency Plan](https://www.nyc.gov/assets/orr/pdf/publications/stormwater-resiliency-plan.pdf) — Methodology behind NYC's Stormwater Flood Maps, including coupled 1D–2D hydraulic modeling and design-storm scenarios. Read the modeling methodology section and Appendix B.

2. [NYC DEP — 2024 Stormwater Analysis](https://www.nyc.gov/assets/dep/downloads/pdf/water/stormwater/2024-stormwater-analysis-report.pdf) — Citywide hydraulic modeling, 86 priority drainage areas and neighborhood flood-risk assessments.

3. [NYC Stormwater Flood Maps](https://www.nyc.gov/stormwater-map) — Modeled rainfall-driven flood extents and depths for comparison with FloodNet observations under appropriate conditions.

4. [NYC DEP — InfoWorks Citywide Recalibration Report](https://www.nyc.gov/assets/dep/downloads/pdf/water/nyc-waterways/citywide-ltcp/infoworks-citywide-recalibration-report.pdf) — Technical documentation of NYC's sewer-system modeling, including subcatchments, runoff and hydraulic calibration.

5. [NYC Stormwater Manual](https://www.nyc.gov/assets/dep/downloads/pdf/water/stormwater/unified-stormwater-rule/uswr_nyc_stormwater_manual.pdf) — Design criteria and sizing methods for stormwater retention, detention and green infrastructure.

6. [NYC DEP Sewer Design Standards (2025)](https://www.nyc.gov/assets/ddc/downloads/publications/NYCDEPSEWERDESIGNSTANDARDS_RevisedSep2025.pdf) — Standard engineering drawings and details for sewers, manholes, catch basins and related infrastructure.

7. [NYC Stormwater Management Program Plan (MS4)](https://www.nyc.gov/site/dep/water/municipal-separate-storm-sewer-system.page) — NYC's separate storm sewer program, drainage mapping and stormwater management requirements.

8. [DEP Standard Sewer and Water Main Specifications (2022)](https://www.nyc.gov/assets/ddc/downloads/publications/scops/NYCDEPStandard%20Sewer_WaterSpecifications_2022-08-08.pdf) — Construction specifications for sewer and water-main materials, installation and associated infrastructure.

# 6. Applied Case Studies

NYC engineering studies and academic research illustrating how hydrology, hydraulics and drainage infrastructure influence urban flooding.

## NYC Case Studies

- [FiDi & Seaport Master Plan — Stormwater Management Studies (NYC EDC, 2024)](https://edc.nyc/sites/default/files/2024-03/FiDi-Master-Plan-Stormwater-Management-Studies.pdf) — Refinement of an existing sewer model into a higher-resolution 1D–2D model of flooding in Lower Manhattan.

- [NYC DEP — 2024 Stormwater Analysis](https://www.nyc.gov/assets/dep/downloads/pdf/water/stormwater/2024-stormwater-analysis-report.pdf) — Drainage assessments and potential interventions for Dyker Heights, Knickerbocker, Kissena Park and Jewel Streets.

- [Flushing Bay Long Term Control Plan](https://www.nyc.gov/assets/dep/downloads/pdf/water/nyc-waterways/flushing-bay/ltcp-flushing-bay-cso.pdf) — Sewer-system modeling, subcatchment delineation, imperviousness and runoff characterization.

- [Newtown Creek Long Term Control Plan](https://www.nyc.gov/assets/dep/downloads/pdf/water/nyc-waterways/newtown-creek/ltcp-newtown-creek-cso.pdf) — Combined-sewer modeling, including regulators, interceptors, outfalls and storage alternatives.

- [NYC Cloudburst Resiliency Planning Study](https://www.nyc.gov/assets/dep/downloads/pdf/climate-resiliency/nyc-cloudburst-study.pdf) — Extreme-rainfall flooding, overland flow and surface-storage strategies in Southeast Queens.

## Academic Case Studies

- [Tallman Island Sewershed Study (2026)](https://www.sciencedirect.com/science/article/pii/S221458182600162X) — SWMM-based analysis of sewer-network performance, hydraulic constraints and flooding in NYC.

- [Pluvial and Potential Compound Flooding During Hurricane Ida (HESS, 2025)](https://hess.copernicus.org/articles/29/2043/2025/) — Coupled coastal and rainfall-driven flood modeling in NYC, evaluated using high-water marks and additional FloodNet observations.

- [Compounding Effects of Changing Sea Level and Rainfall Regimes on Pluvial Flooding in NYC (Natural Hazards, 2024)](https://link.springer.com/article/10.1007/s11069-024-06466-8) — Modeling the combined effects of extreme rainfall and elevated coastal water levels on urban flooding.

# 7. National Engineering References

Federal engineering manuals, modeling documentation and precipitation data for urban stormwater analysis and drainage design.

1. [EPA Storm Water Management Model (SWMM)](https://www.epa.gov/water-research/storm-water-management-model-swmm) — Official software and documentation for urban runoff and drainage-network modeling.

2. [EPA SWMM Fact Sheet](https://www.epa.gov/sites/default/files/2016-09/documents/swmm_factsheet_final_16sep01-508_compliant.pdf) — Brief overview of SWMM's capabilities and engineering applications.

3. [SWMM 5.2 User's Manual](https://www.epa.gov/system/files/documents/2022-04/swmm-users-manual-version-5.2.pdf) — Practical guide to building, running and interpreting SWMM models.

4. [SWMM Reference Manual, Volume I — Hydrology (2016)](https://nepis.epa.gov/Exe/ZyPDF.cgi/P100NYRA.PDF?Dockey=P100NYRA.PDF) — Mathematical foundations of rainfall–runoff modeling, infiltration and subcatchment routing.

5. [SWMM Reference Manual, Volume II — Hydraulics (2017)](https://nepis.epa.gov/Exe/ZyPDF.cgi/P100S9AS.PDF?Dockey=P100S9AS.PDF) — Hydraulic methods for pipe flow, dynamic-wave routing, backwater, surcharge and flooding.

6. [FHWA HEC-22: Urban Drainage Design, Fourth Edition (2024)](https://www.fhwa.dot.gov/engineering/hydraulics/pubs/hif24006.pdf) — Engineering methods for runoff estimation, gutter hydraulics, inlet interception and storm-drain design.

7. [NOAA Atlas 14](https://hdsc.nws.noaa.gov/pfds/) — Location-specific precipitation-frequency estimates for rainfall analysis and design-storm development.

# 8. Related Projects

- [mebauer/nyc-flood-data](https://github.com/mebauer/nyc-flood-data) — Reproducible inventory of NYC flood-related datasets.

# 9. Citing

Citing this repository is optional, but I'd really encourage it. If these tutorials are helpful to your work, a citation helps other people find them:

> Bauer, M. (2026). *FloodNet NYC Tutorials* [Jupyter notebooks and Python package]. GitHub. https://github.com/mebauer/floodnet-nyc-tutorial

Here is a ready-made BibTeX entry:

```bibtex
@misc{Bauer2026,
    author = {Mark Bauer},
    title = {FloodNet NYC Tutorials},
    year = {2026},
    howpublished = {GitHub},
    url = {https://github.com/mebauer/floodnet-nyc-tutorial}
}
```

The notebooks and data are updated regularly, so adding the date you accessed the repository is helpful.

The FloodNet data is separate from this repository, and FloodNet has its own citation request. If you use the data, FloodNet asks that publications list the project as "FloodNet (New York University and The City University of New York)" and cite:

> Mydlarz, C., et al. (2024). FloodNet: Low-cost ultrasonic sensors for real-time measurement of hyperlocal, street-level floods in New York City. *Water Resources Research*, 60, e2023WR036806. https://doi.org/10.1029/2023WR036806

# 10. Say Hello!

Feel free to reach out.

- [LinkedIn](https://www.linkedin.com/in/markebauer/)
- [Portfolio](https://mebauer.github.io/)
- [GitHub](https://github.com/mebauer)