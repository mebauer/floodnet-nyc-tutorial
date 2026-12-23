# FloodNet NYC Tutorials

**Learn how New York City streets flood, from real sensor data.**

[![Tests](https://github.com/mebauer/floodnet-nyc-tutorial/actions/workflows/tests.yml/badge.svg)](https://github.com/mebauer/floodnet-nyc-tutorial/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-4477AA.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-4477AA.svg)](pyproject.toml)

[**Start here: one sensor, up close**](notebooks/09-single-sensor.ipynb) · [**Browse all the notebooks**](#notebooks) · [**Use the data**](#data)

[![Map of the calculated contributing area and flow paths that could drain over the ground to the sensor at Carroll St/4th Av, beside charts of Hurricane Ida's rain and the water depth the sensor recorded](figures/readme-corner-and-catchment.png)](notebooks/16-where-water-comes-from.ipynb)

*One Brooklyn corner during Hurricane Ida's remnants. Left, calculated: the ground that could send surface water there, if no drain caught it first. Right: the rain, estimated by radar and measured at a gauge, and the water FloodNet's sensor recorded. The map is from [notebook 16](notebooks/16-where-water-comes-from.ipynb), and [this script](figures/readme_corner_and_catchment.py) draws the figure.*

FloodNet NYC is a network of low-cost sensors that measure hyperlocal, street-level flooding across New York City in near real time. These tutorials walk through downloading, inspecting, and analyzing the two FloodNet datasets published on NYC Open Data, from a first look at the raw data through sensor rankings and detailed flood-event profiles. They are written for anyone interested in flooding in New York City, and no engineering background is assumed.

<a name="2-tutorials"></a>

## Notebooks

The project has two tracks. **Exploratory** notebooks analyze FloodNet's two datasets mostly on their own: what the data contain, where and when sensors flood, and what the observations can and can't show. **Engineering** notebooks use the data and methods a hydrologist or stormwater engineer would: rainfall and tide records, terrain analysis, contributing areas. Neither comes first; each answers a different kind of question.

New here? [Notebook 09](notebooks/09-single-sensor.ipynb) stands on its own. For more on what each notebook covers, see the [full descriptions](notebooks/README.md).

### Exploratory

| | Notebook | What it covers |
|---|---|---|
| 00 | [Downloading Data](notebooks/00-download-data.ipynb) | Get FloodNet's data from NYC Open Data |
| 01 | [Load and Summarize Data](notebooks/01-load-inspect.ipynb) | See what the sensor and flood event datasets hold |
| 02 | [Sensor Rankings](notebooks/02-sensor-rankings.ipynb) | Rank sensors and events by depth, duration and more |
| 03 | [Flood Profiles](notebooks/03-flood-profiles.ipynb) | Read a flood through time as it rises, peaks and drains |
| 04 | [Latest Refresh](notebooks/04-latest-refresh.ipynb) | See the newest events and how they rank |
| 05 | [Temporal Patterns](notebooks/05-temporal-patterns.ipynb) | Find out when rain-driven flooding happens, and how to count it |
| 06 | [Rain Episodes](notebooks/06-rain-episodes.ipynb) | Group floods into storms, and check the grouping |
| 07 | [Rise to 12 Inches vs. Peak Depth](notebooks/07-rise-and-peak-depth.ipynb) | Ask whether water that rises faster also gets deeper |
| 08 | [Tidal Flooding](notebooks/08-tidal-flooding.ipynb) | Find the tide and the moon in flood timing |
| 09 | [One Sensor, Up Close](notebooks/09-single-sensor.ipynb) | Learn the data from a single sensor |

### Engineering

| | Notebook | What it covers |
|---|---|---|
| 10 | [Measuring the Storm](notebooks/10-rainfall-data.ipynb) | Read a rain record, and judge how rare a storm was |
| 11 | [Anatomy of a Street Flood](notebooks/11-anatomy-of-a-street-flood.ipynb) | See why a street can flood far deeper than the rain that fell |
| 12 | [Why Storms Differ](notebooks/12-why-storms-differ.ipynb) | See why one street floods in some storms and not others |
| 13 | [Why Streets Differ](notebooks/13-why-streets-differ.ipynb) | See why the same rain floods some streets and not others |
| 14 | [Tides and Flood Response](notebooks/14-tides-and-flood-response.ipynb) | Find how high the tide must be before a street floods |
| 15 | [Where Water Collects](notebooks/15-where-water-collects.ipynb) | Map a low spot, and work out how much water it holds |
| 16 | [Where the Water Comes From](notebooks/16-where-water-comes-from.ipynb) | Trace the ground that could drain to one corner |
| 17 | [How Much Rain Becomes Runoff](notebooks/17-rainfall-to-runoff.ipynb) | Follow Ida's rain over roofs, streets and yards |
| 18 | [How Water Leaves the Street](notebooks/18-how-water-leaves-the-street.ipynb) | Follow the water from gutter to inlet, sewer and outfall |
| 19 | [Building a First Stormwater Model](notebooks/19-first-swmm-model.ipynb) | Turn a real street into a model in EPA's SWMM |
| 20 | [Does the Model Explain What We Saw?](notebooks/20-model-evaluation.ipynb) | Test that model against real floods |

## Inside the notebooks

<table>
  <tr>
    <td colspan="2" valign="top">
      <a href="notebooks/03-flood-profiles.ipynb"><img src="figures/readme-beside-a-person.png" alt="Nine moments of Hurricane Ida's flood at Carroll St/4th Av, with the water drawn beside a person for scale"></a>
      <br><b>How deep did it get?</b>
      <br>Observed: Hurricane Ida's depth at the sensor on one Brooklyn corner, beside a person for scale. Water at the street's low point may have been deeper. <a href="notebooks/03-flood-profiles.ipynb">Notebook 03</a>
    </td>
  </tr>
  <tr>
    <td colspan="2" valign="top">
      <a href="notebooks/03-flood-profiles.ipynb"><img src="figures/readme-one-storm.png" alt="Ridges showing each flood's depth over time on October 30, 2025, beside a map of the sensors that recorded them, both colored by when the water peaked"></a>
      <br><b>How does one storm flood the city?</b>
      <br>Observed: October 30, 2025. Each ridge is one flood, and its color shows when the water peaked, there and on the map. <a href="notebooks/03-flood-profiles.ipynb">Notebook 03</a>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <a href="notebooks/08-tidal-flooding.ipynb"><img src="figures/readme-tide-clock.png" alt="Water depth by time of day for each day of September 2026 at Beach 84 St, with marks every 12.42 hours"></a>
      <br><b>Does the water keep the tide's time?</b>
      <br>Observed: a month of water at one street in Queens. Red marks are 12.42 hours apart, the tide's rhythm. <a href="notebooks/08-tidal-flooding.ipynb">Notebook 08</a>
    </td>
    <td width="50%" valign="top">
      <a href="notebooks/20-model-evaluation.ipynb"><img src="figures/readme-radar-rain.png" alt="Radar estimate of rain across New York City on August 23, 2026, heavier at the corner than at the rain gauge"></a>
      <br><b>Why can a rain gauge miss the heaviest rain?</b>
      <br>Estimated from radar: the heavy rain fell on that Brooklyn corner (star) and passed beside the gauge (triangle). <a href="notebooks/20-model-evaluation.ipynb">Notebook 20</a>
    </td>
  </tr>
</table>

## Getting started

You can read every notebook on GitHub without installing anything. To run them yourself, you need [conda](https://docs.conda.io/):

```bash
git clone https://github.com/mebauer/floodnet-nyc-tutorial.git
cd floodnet-nyc-tutorial
conda env create -f environment.yml
conda activate floodnet_env
jupyter lab notebooks/
```

The data are already in the repo, so you can start with any notebook.

<details>
<summary><b>More on setup, re-running the notebooks and running the tests</b></summary>

**Setup.** The notebooks are in `notebooks/`, and the code they share is a small Python package, `floodnet`, in `src/floodnet/`. From the repo folder, `conda env create -f environment.yml` creates `floodnet_env` with the package installed; `conda activate floodnet_env` turns it on. If you already have an older `floodnet_env`, run `pip install --no-deps -e .` in it once, and `pip install pyswmm` for notebooks 19 and 20.

**Re-running the notebooks.** With `floodnet_env` active, `make notebooks` re-runs notebooks 01–09 in order on the data already in `data/`. `make refresh` first downloads new data with notebook 00, then re-runs 01–09. The Engineering notebooks 10–20 teach methods and don't need the latest data, so they run only with `make engineering`; notebooks 10 and 14 then download the rain and tide records again if FloodNet's data have moved past them, which takes about 20 minutes. All three stop at the first notebook that fails.

**Running the tests.** With `floodnet_env` active, `make test` checks the `floodnet` package in a few seconds, with no network. If your `floodnet_env` has no `pytest`, run `conda install -n floodnet_env -c conda-forge pytest` once. The tests in `tests/` use small examples whose answers can be worked out by hand; they also check that the saved data are consistent and that the notebooks call only functions that exist. They don't run the notebooks. GitHub runs them on every push to `main` and every pull request.

To change the package, write the test first: add one that describes the result you want, run `make test` to see it fail, then write the code that makes it pass. For a bug, the first test is one that reproduces it.

</details>

## Data

FloodNet publishes two datasets on NYC Open Data, and copies are saved in [`data/`](data/):

- [Street Flooding Events Measured by FloodNet Sensors](https://data.cityofnewyork.us/Environment/FloodNet-Street-Flooding-Events-Measured-by-FloodN/aq7i-eu5q/about_data)

- [Sensor Deployment Metadata](https://data.cityofnewyork.us/Environment/FloodNet-Sensor-Deployment-Metadata/kb2e-tjy3/about_data)

**Methods and data caveats.** Definitions, parameters, data caveats and time-zone handling for FloodNet's data are in [METHODS.md](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/METHODS.md). The rain, tide, terrain and runoff methods the Engineering notebooks add are in [ENGINEERING.md](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/ENGINEERING.md). Read METHODS.md before building your own analysis on this data.

**Other datasets.** Elevation, land cover, drainage, rain and tide datasets for studying flooding alongside FloodNet are listed in [DATASETS.md](DATASETS.md).

<details>
<summary><b>How NYC Open Data describes these datasets</b></summary>

FloodNet NYC consists of two datasets, both can be found on [NYC Open Data](https://data.cityofnewyork.us/browse?Data-Collection_Data-Collection=FloodNet+NYC&sortBy=relevance&page=1&pageSize=20):
- [Street Flooding Events Measured by FloodNet Sensors](https://data.cityofnewyork.us/Environment/FloodNet-Street-Flooding-Events-Measured-by-FloodN/aq7i-eu5q/about_data): Data presented here were collected by the FloodNet project, which is a collaboration between researchers at academic institutions (New York University and the City University of New York) and NYC government agencies (NYC Department of Environmental Protection, Mayor's Office of Climate & Environmental Justice, Office of Technology & Innovation), working with NYC residents. Data on flood water depth were collected by FloodNet sensors in one minute intervals, then analyzed to develop the flood event summary statistics presented here. A flood event is defined as a series of water depth measurements greater than 10 mm; all measured flood events presented here have undergone QC by a member of the FloodNet team.

- [Sensor Deployment Metadata](https://data.cityofnewyork.us/Environment/FloodNet-Sensor-Deployment-Metadata/kb2e-tjy3/about_data): This data consists of metadata for each FloodNet sensor including its location. This data can be used to associate FloodNet sensor metadata with Flood Events in the ""FloodNet: Street Flooding Events Measured by FloodNet Sensors"" dataset. The ""Sensor ID"" column in each dataset should be used to make the association.

From NYC Open Data:
>See attached data description document for more details on data collection, analysis & the publication to cite if using the data or including it in any publication or public presentation.
>
>More information on the FloodNet project can be found here: https://www.floodnet.nyc
>
>Visualization of the data in an online data dashboard can be found here: https://dataviz.floodnet.nyc

</details>

## Learn more

- [RESOURCES.md](RESOURCES.md): FloodNet's own research and documentation, NYC drainage references, case studies and national engineering manuals.
- [mebauer/nyc-flood-data](https://github.com/mebauer/nyc-flood-data) — Reproducible inventory of NYC flood-related datasets.

Longer-term research ideas, none of them committed work, are collected in [IMPOSSIBLE.md](IMPOSSIBLE.md).

## Why this project

The goal of this project is to show how FloodNet's street-level observations can improve our understanding of urban flooding and support engineering investigations, while keeping the data and methods open to anyone who wants to use them. The FloodNet NYC program is one of my favorite programs in New York City, and I hope you find these tutorials helpful in advancing the study and analysis of flood risk.

The questions and methods are steered toward urban hydrology and stormwater engineering: where and when streets flood, how flood timing points to rain or tide, and what the observations can and can't tell us about why.

## Citing

Citing this repository is optional, but I'd really encourage it. If these tutorials are helpful to your work, a citation helps other people find them:

> Bauer, M. (2026). *FloodNet NYC Tutorials* [Jupyter notebooks and Python package]. GitHub. https://github.com/mebauer/floodnet-nyc-tutorial

<details>
<summary><b>BibTeX</b></summary>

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

</details>

The notebooks and data are updated regularly, so adding the date you accessed the repository is helpful.

The FloodNet data is separate from this repository, and FloodNet has its own citation request. If you use the data, FloodNet asks that publications list the project as "FloodNet (New York University and The City University of New York)" and cite:

> Mydlarz, C., et al. (2024). FloodNet: Low-cost ultrasonic sensors for real-time measurement of hyperlocal, street-level floods in New York City. *Water Resources Research*, 60, e2023WR036806. https://doi.org/10.1029/2023WR036806

## License, disclaimer and AI use

**License.** The code and tutorials are under the [MIT License](LICENSE). Data and documents from FloodNet and other sources, including the copies in `data/`, are not covered by it and remain subject to their publishers' terms. FloodNet licenses its own [data repository](https://github.com/floodnet-nyc/floodnet-data) under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) (attribution, noncommercial use, share alike). The copies here come from NYC Open Data, whose FloodNet listings don't name a license; for questions about reuse, contact FloodNet at info@floodnet.nyc.

**Disclaimer.** This analysis uses the FloodNet NYC datasets on NYC Open Data, but is not endorsed by The City of New York. The City of New York cannot vouch for the data or analyses derived from these data after the data have been retrieved from NYC Open Data or related websites.

**AI assistance.** I used Claude (Anthropic's Claude Code) to help write the code, notebooks and documentation in this repo. I reviewed the work and am responsible for it. The assistant's configuration files (`CLAUDE.md`, `.claude/`) are personal setup and aren't included. The one exception is [METHODS.md](https://github.com/mebauer/floodnet-nyc-tutorial/blob/main/METHODS.md): the assistant's instructions load it directly, so the definitions and caveats you read there are the ones the AI worked under. If you analyze this data with an AI assistant, consider giving it METHODS.md too. The assistant also works under a project scope document that sets out the project's two tracks and the engineering questions the Engineering track aims to address; it isn't published for now.

## Say hello!

Author: Mark Bauer

Feel free to reach out.

- [LinkedIn](https://www.linkedin.com/in/markebauer/)
- [Portfolio](https://mebauer.github.io/)
- [GitHub](https://github.com/mebauer)
