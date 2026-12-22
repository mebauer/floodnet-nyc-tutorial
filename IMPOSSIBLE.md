# IMPOSSIBLE — FloodNet research moonshots

> A living list of ambitious tasks, what agents tried, and the checks that failed. Not a delivery roadmap, a claim of feasibility, or an instruction to implement every idea.

## Purpose and inspiration

This document follows Addy Osmani's essay [Your Ambition is your Agent's Bottleneck](https://x.com/addyosmani/article/2128026328871952420) (2 December 2026). Its advice: "Keep an IMPOSSIBLE.md in your repo: what your agent tried and failed at, with the task, the prompt, the context and the check that failed." Four of its ideas shape this file:

- **Start with the hardest version you can check.** "You can skip rungs, but you can't skip the checks."
- **Give the agent the goal, not the steps:** "the goal, along with guardrails, a clear definition of done and a way to check its work."
- **There are two estimates to get past, yours and the model's.** Models learned from cautious human writing and can be "modest about scope". The impossible list "tests both estimates, yours and the model's, against what actually happened."
- **Many impossible things are underspecified.** When the next model comes out, rerun the list with "a better input and a better check".

The file has two parts. **Ambitious tasks with checks** come first: each names its check before work starts, so an attempt ends either in a pass or in a ledger entry that says which check failed. **Moonshots** come second: longer-range questions, many of which nobody can check yet. The tasks are the parts of the moonshots that can be checked now.

For FloodNet, the central question is not merely what analyses can be performed with flood sensor data, but what previously unobservable urban hydraulic processes might become observable through distributed measurements.

**North star — Urban Flood Observability:** Develop methods that use distributed street-level flood observations to infer, reconstruct, explain and predict the hydraulic behavior of cities.

**Grand question:** Can a distributed network of relatively inexpensive surface flood sensors make an entire city's hidden hydraulic behavior observable, explainable and ultimately predictable?

These are speculative research ambitions, not official FloodNet commitments or established findings. The repository is an independent research effort. The ideas may overlap existing research; novelty must be established through literature review.

## Philosophy: Progressive Ambition

This document serves two complementary purposes:

- Identify extraordinarily ambitious scientific problems that FloodNet could one day help address.
- Empirically discover the limits of agent capabilities by attempting increasingly difficult, scientifically verifiable tasks.

The moonshots documented here are research ambitions, not demonstrated impossibilities. They need not be attempted immediately, sequentially, or in their entirety. As agent capabilities, scientific methods, computational resources and available datasets improve, previously impractical questions may become tractable.

When a moonshot is attempted, preserve the task, original prompt, execution context, verification criteria, results and failed checks. Revisit unsuccessful attempts when there is a meaningful change in capabilities or evidence.

Do not prematurely constrain ambition based on assumptions about what agents can accomplish. Equally, do not confuse successful implementation with scientific validity.

**Attempt the hardest version of a problem that can be rigorously verified.**

Expand ambition continuously. Discover limitations empirically. Maintain scientific rigor throughout.

This is a FloodNet-specific adaptation of Osmani's philosophy, not a literal reproduction of his template. He writes for product teams, whose checks are tests, revert rates and kill dates. In research, the checks are data the agent never saw: storms withheld from it, predictions frozen before FloodNet publishes the outcome, synthetic systems whose answer key the agent can't read, and faults planted in a copy of the data. Passing a check shows the task met its stated standard. It doesn't establish the science beyond that standard. Educational notebooks remain governed by progressive learning and the simplest defensible method; exploratory research may challenge the capability frontier without relaxing scientific standards or automatically expanding project scope.

## How to use this file

- Keep this file separate from `PROJECT_SCOPE.md`, the active backlog and implementation plans. Ideas here do not authorize scope expansion.
- Do not confuse agent limitations with missing observations, mathematical non-identifiability, physical constraints or institutional dependencies.
- When choosing to attempt an ambition, challenge the agent with the hardest scientifically verifiable version. Specify baselines, independent validation, success criteria and stopping conditions. Smaller experiments are useful fallbacks or diagnostic probes, not mandatory starting points.
- Record failed and successful experiments, including the original prompt, execution context, model/tool version, data provenance, code revision and evidence. Revisit when a specific blocker changes.
- Do not mark an idea impossible merely because one agent failed. Conversely, do not declare a scientific breakthrough because an agent produced convincing code or maps.
- Prefer useful partial results and quantified uncertainty over unsupported claims of complete solutions.
- Before an attempt, try the essay's divide-by-30 exercise: ask what it would take to finish in a day instead of a month. The answers fall into three groups, as in the essay's SSO example. Here, real constraints include data access and outside review; assumed constraints are steps that exist only because building used to be slow; missing verification is checks we don't have yet. Build the missing checks first; [Checks we don't have yet](#checks-we-dont-have-yet) lists the known ones.
- Write down both estimates before starting, ours and the model's: can it be done, and how long will it take. The ledger compares them with what happened.
- Set a stopping condition or kill date before starting, as the essay does for experiments.
- Watch one slop signal. The essay uses revert rate. Here, use the share of recorded results later overturned by an independent check or review. If it climbs, build the checks before attempting a bigger task. Also note whether each attempt stopped at its kill date: a kill date that isn't kept is no check.
- Attempt one task at a time. Tasks that check part of [my questions](#my-moonshot-questions) (T3, T4, T6) come first; among them, choose the one that would teach the most about what the agent can do. Record the choice and why in the ledger before starting.

## Research status

Statuses describe evidence recorded in this document, not inherent feasibility. Update them organically as research proceeds; no immediate experiments are required.

| Status | Meaning |
|---|---|
| Unattempted | No attempt is documented here. |
| Exploring | Investigating feasibility and available evidence. |
| Attempted | An agent has attempted the task; assessment is pending or inconclusive. |
| Blocked | A specific limitation has been demonstrated for the stated task and context. |
| Partially achieved | Meaningful progress, but the full acceptance criteria have not been satisfied. |
| Achieved | Defined scientific acceptance criteria have been satisfied for the stated scope. |

**Unattempted does not mean impossible.** A failed attempt does not establish universal impossibility; a successful subtask does not establish that an entire moonshot has been achieved.

The ledger uses its own statuses (proposed, attempted, blocked, partially supported, supported, falsified) for the result of one attempt. The statuses above summarize all the attempts recorded for a task or moonshot. A falsified hypothesis leaves the task Attempted or Partially achieved; it doesn't make it Blocked.

## Ambitious tasks with checks

Each task is the hardest version of a moonshot fragment that can be checked with data that exists today or can be generated. Each names its goal, its check, what counts as done, and the guardrails that keep a pass from being read as more than it is. The check is fixed before the attempt. If it fails, record the task, prompt, context and failed check in the [experiment ledger](#experiment-ledger). Listing a task here doesn't schedule it or widen the project's scope.

| Task | Moonshots it tests | Check | New data or tools needed |
|---|---|---|---|
| T1. Blind storm-response prediction | 5; 8 in its harder version | Predictions frozen before FloodNet publishes the storm | None beyond the existing rain gauges |
| T2. Tide-only flood calendar | 6 | Predictions frozen months ahead from published tide predictions | NOAA tide predictions (scope review first) |
| T3. Rainfall recovered from floods | 4 | A rain gauge withheld from the agent | None |
| T4. Drainage tomography in a synthetic city | 2, 4, 5 | Answer key the agent can't read | EPA SWMM (scope review first) |
| T5. Planted changes in real hydrographs | 5, 6 | List of planted changes the agent can't read | None |
| T6. Rank sensors before they are installed | 2 | Records of sensors installed after a cutoff | Terrain data (scope review first) |
| T7. Investigate every storm in a season, with planted faults | 10 | Planted faults and claims audited against METHODS.md and ENGINEERING.md | None |

**Keeping the checks blind.** A check is only blind if the agent truly can't see the outcome:

- **Prospective tasks (T1, T2):** the agent gets no access to FloodNet's live dashboard or any other real-time feed, which show floods within minutes. Freeze before the storm's rain ends, or record in the ledger how live access was blocked.
- **Freezing:** the freeze needs a timestamp from outside the repo, because a local commit date can be set to anything and the agent can edit the ledger. Use a pushed commit or an emailed hash.
- **Answer keys (T4, T5, T7):** the generating process keeps the key where the solving agent's shell can't reach it, such as another account or machine, or an encrypted file whose key the solver never has.
- **Public originals (T3, T5, T6, T7):** the hidden data is public, and the original is in the repo's `data/`, so comparing against it would reveal the answer. The solving agent works outside the repo, in a fresh folder holding only the prepared copy and the code it needs, with no git history (which would give `data/` back) and no network access.

### T1. Blind storm-response prediction

**Status:** Unattempted

**Goal:** For each rain event at the project's gauges, predict the probability that each watching non-tidal sensor records a flood (≥ 4 in), using only gauge rain and the FloodNet record available before the storm. Freeze the predictions before FloodNet publishes the storm's events.

**Check:** A prospective test. Freeze the prediction file before the outcome exists, with a timestamp from outside the repo, as set out in [Keeping the checks blind](#ambitious-tasks-with-checks). Score after the storm is published and at least one more refresh has passed (caveat 8). Use the Brier score and a reliability diagram. Compare with two baselines: each sensor's past flood rate within the storm's rain band, and a per-sensor threshold on the wettest hour.

**Done:** Beats both baselines over a predeclared number of storms, with an interval from resampling whole storms, not sensor–storm pairs.

**Guardrails:** "No event recorded" is not a dry outcome (caveat 6), so predeclare which sensor–storm pairs are scored, for example sensors with recorded events both before and after the storm. Rain at the gauge is not rain at the sensor (caveat 12). Because it uses the storm's observed rain, this is a prediction that is blind only to FloodNet's outcome, not a forecast. The harder version, a true forecast that tests moonshot 8, uses rain forecasts or radar issued before the storm, which needs a scope review for the new dataset.

### T2. Tide-only flood calendar

**Status:** Unattempted

**Goal:** From NOAA's published astronomical tide predictions, plus any mean-sea-level term declared before the attempt, predict the ET dates on which each tidal sensor will flood during the next three months.

**Check:** A prospective test, frozen as in T1. Score on tidal flood days with the Brier score. Compare with the sensor's past flood-day rate by month, and with notebook 14's street flood level applied to the predicted high waters. That flood level was measured in observed gauge levels, which include surge, so this baseline is biased when applied to predicted tides; report it as such.

**Done:** Calibrated, and beats the monthly baseline across the tidal sensors whose gauge tracks the site.

**Guardrails:** Surge and rain will cause misses that the tide can't predict, so report dry high waters separately. A tide gauge is not the street (caveat 14). A day with no recorded event is not a dry day (caveat 6); predeclare which sensor-days are scored, as in T1. Astronomical predictions leave out the seasonal and monthly mean-sea-level anomaly, often a few tenths of a foot, and the sea-level rise since their 1983–2001 epoch. Either can move a high water across a street's flood level. If the method adds a mean-sea-level term, that term is part of what is tested. USGS gauges have no published predictions, so an attempt that covers their sensors must make its own harmonic predictions from the past record, and those count as part of the method being tested.

### T3. Rainfall recovered from floods

**Status:** Unattempted

**Goal:** Withhold one rain gauge. Estimate its hourly rainfall during storms from FloodNet hydrographs and the remaining gauges.

**Check:** The withheld gauge's record. Floods are a censored signal of rain: a sensor responds only once rain passes its site's threshold, and says nothing below it. So score what floods can carry, rain onset and whether the wettest hour passed a predeclared depth, against two baselines: inverse-distance weighting of the remaining gauges, and the nearest remaining gauge. Report the share of storm-hours in which no nearby sensor responded. Rotate through every gauge with a predeclared minimum of sensors nearby.

**Done:** Beats both baselines across a predeclared set of storms and across the rotation.

**Guardrails:** The gauge has its own errors (caveat 13), so the check measures agreement with the gauge, not truth. Mounting height changes when a sensor first registers water (caveat 1). Some gauges have few sensors near them; report which.

### T4. Drainage tomography in a synthetic city

**Status:** Unattempted

**Goal:** A separate process builds a synthetic catchment in EPA SWMM with known parameters, including inlet capacity, pipe sizes, a partial blockage and a tidal outfall. It generates hydrographs at chosen nodes, with FloodNet's 10 mm event threshold, noise, gaps and offsets like caveat 1's. The solving agent gets only the hydrographs, the rain, the network layout and the tidal outfall's water-level series. It must estimate the parameters with intervals and say which ones it cannot identify.

**Check:** An answer key kept where the solving agent can't read it. Judge identifiability against an independent sensitivity or profile-likelihood analysis run by the generating process.

**Done:** Across a predeclared batch of synthetic cities, the intervals cover the truth at their stated rate, and every non-identifiable parameter is flagged. A second batch is generated with a different model structure from the one the solver assumes, for example dual drainage or different surface routing, and the attempt reports how far coverage drops. Without that batch, the test is an identical-twin experiment and flatters the method. The extension (moonshot 2): choose extra sensor sites and compare the uncertainty they remove with a hazard-only placement.

**Guardrails:** A pass shows what the method can recover when the model's structure is right. It says nothing about NYC's sewers.

### T5. Planted changes in real hydrographs

**Status:** Unattempted

**Goal:** A separate process plants changes in a copy of the real FloodNet record. From a random date, chosen sensors drain more slowly by a set factor, or start flooding at lower rain. Other sensors are left untouched. The agent finds which sensors changed, when, and by how much.

**Check:** The list of planted changes. Report the detection rate by change size, the false-alarm rate and the timing error. Compare with a simple before-and-after comparison of each sensor's median drain time. The real record already holds changes (replacements under caveat 9, the 5-minute sampling before November 2021 under caveat 2, maintenance), so a detection on an "untouched" sensor may be real. Plant the changes in a copy whose storms have been randomly reordered in time, which removes real trends, and count false alarms there. Planted hydrographs must be indistinguishable in form from real ones, or the agent can find the edits instead of the changes. Before scoring, a separate pass tries to tell planted hydrographs from real ones; if it does better than chance, the planting is redone.

**Done:** Meets a predeclared detection rate at a stated change size, with a false-alarm rate below a predeclared limit.

**Guardrails:** Detecting planted changes shows the method's power. A change it then finds in the unaltered record is a candidate to check against maintenance records, not evidence of deterioration (caveat 4).

### T6. Rank sensors before they are installed

**Status:** Unattempted

**Goal:** Using only sensors installed before a cutoff, plus terrain and rain, rank the sensors installed after the cutoff by how readily each floods in a given storm.

**Check:** Records of the later sensors, which the agent never sees. Measure rank correlation with their flood rate within rain bands, and compare with a random ranking and with the pre-cutoff network's average by borough.

**Done:** Beats both baselines with an interval from resampling sensors.

**Guardrails:** Exclude sensors installed after the cutoff within 100 m of an earlier one ("Same spot", caveat 9): a replacement can be predicted from its predecessor's record. New sensors have short records, so predeclare a minimum number of storms watched before one is scored. New sites are also chosen because they are flood-prone (caveat 5), so this tests ranking among chosen sites, not finding hotspots citywide. The fully prospective version, which ranks sites before anyone installs a sensor, needs FloodNet's cooperation. Terrain data needs a scope review first.

### T7. Investigate every storm in a season, with planted faults

**Status:** Unattempted

**Goal:** The agent investigates, end to end, every rain event with a flood during a held-out season. For each, it writes a report: what was observed, the competing explanations, what evidence would separate them, and what the data cannot say. The data copy contains planted faults: a sensor's clock shifted by hours, a spurious spike, a duplicated event, a flipped tidal flag, and a Mesonet unit error. Rain is supplied already cleaned as in notebook 10 (caveat 13), so the planted unit error is the only one.

**Check:** The share of planted faults found and named. Check each report's claims against the caveats in METHODS.md and ENGINEERING.md with the hydrology-reviewer agent, and have a human audit a random sample. The reviewer is also an agent, so its verdicts need human sampling too.

**Done:** Finds a predeclared share of the faults, and none of the reports attributes a flood to sewer capacity or storm intensity beyond what the data support (caveat 4).

**Guardrails:** Passing shows careful investigation under the planted conditions. It doesn't show that the explanations are right.

### Checks we don't have yet

The essay calls these "missing verification": checks to build, or data to find, before a harder task can be attempted. Each is a bottleneck to hunt, not a reason to drop the moonshot.

| Missing check | What it would unlock |
|---|---|
| Independent wet/dry evidence for a dated storm (imagery, high-water marks, field surveys) | Flood extent layers (1) |
| Sewer flow or water-level observations | Drainage inference on NYC's real network (5) |
| Dated maintenance and construction records | Deterioration and intervention studies (5, 7) |
| A sensor uptime record | Any claim that a sensor saw no flooding (caveat 6) |
| Dated, located basement-flooding reports (311 complaints, insurance claims, field surveys) and records of where basements are | Basement flooding risk (3). This data is on hold in the project's scope |
| A synthetic city with one sensor removed, its answer key hidden from the solver | Which existing sensors matter most (2) |

## My moonshot questions

These are the questions I most want this project to answer one day. They come before everything below: they are [moonshots](#moonshots) 1–4, and when choosing a task to attempt, the tasks that check part of them come first. They are on my mind, not in scope; any notebook still goes through the Engineering scope gate.

| # | Question | Moonshots | Task that checks part of it now | Main blocker |
|---:|---|---|---|---|
| 1 | Where did water stand during a past storm, beyond the sensors? (post-event flood extent layers) | 1 | None yet | Independent wet/dry evidence (see [Checks we don't have yet](#checks-we-dont-have-yet)) |
| 2 | Sensor prioritization: where should the next sensor go, and which existing sensors matter most? | 2 | T4's extension, for the next sensor; none yet for existing sensors | On the real network, both need FloodNet: installing at the chosen sites, or knowing what is lost without a sensor |
| 3 | How can FloodNet identify basement flooding risk? | 3 | None yet | Dated, located basement-flooding reports and records of where basements are; that data is on hold in the project's scope |
| 4 | Can FloodNet's floods sharpen a rainfall map between gauges? | 4 | T3 | Floods are a censored signal of rain: they say only that rain passed a site's threshold |
| 5 | Where are the flood hotspots nobody has watched yet? | 2 | T6 | Sensor sites are chosen because they flood (caveat 5) |

What I expect to be hardest about each:

1. **Extent layers.** Caveat 11 says projecting a sensor's level across a DEM, or interpolating between sensors, probably isn't best practice for rain-driven flooding. Tidal flooding, where a level surface connected to the shore is a common first approximation, is the more tractable start. Until independent evidence exists, any map is an unvalidated hypothesis.
2. **Sensor prioritization.** Both halves rest on a model of the drainage, and FloodNet can't check that model on NYC's real sewers. A synthetic city can show whether the method works when the model is right, by adding a sensor or removing one and measuring the uncertainty it removes or adds, but not whether NYC's sewers match the model.
3. **Basement risk.** Water reaches basements from the street, through sewer backup and through groundwater, and FloodNet sees only the first directly (see [moonshot 3](#3-identify-basement-flooding-risk)). Depth at a sensor isn't the depth at a building's door, and isn't vulnerability (caveat 5).
4. **Rainfall map.** T3 scores only what floods can carry (onset, and whether the wettest hour passed a depth), and much of the time no sensor near a gauge responds at all.
5. **Hotspots.** T6 tests ranking among sites FloodNet chose, not finding hotspots citywide. The full test is prospective: predict a site, install a sensor, wait for storms. It is question 2's feedback loop.

### Question 1 in detail: post-event urban flood reanalysis

**Status:** Proposed; not yet evaluated here. It is the plan for [moonshot 1](#1-post-event-flood-extent-layers).

Reconstruct the spatial and temporal extent of historical flooding from FloodNet observations, terrain and complementary evidence. Unlike a purely forward hydraulic simulation, this starts with observations of an actual event and uses physical or statistical constraints to infer unobserved conditions. A forward model can ultimately become part of the reconstruction system.

Progression:

1. Terrain-connected inundation mapping within individual ponding depressions using verified water-surface elevations.
2. Probabilistic neighborhood-scale extent reconstruction with uncertainty and independent wet/dry evidence.
3. Citywide maximum extent reconstruction, explicitly identifying unsupported areas.
4. Time-varying depth, onset, duration and extent estimation using full hydrographs.
5. Coupled surface/sewer hydraulic data assimilation and retrospective smoothing.
6. A reproducible historical flood reanalysis archive and transferability tests in other cities.

**Critical validation:** Compare against simple terrain-based baselines; withhold entire sensors, neighborhoods and storms; use independent high-water marks, imagery or field surveys for spatial extent validation. Point-depth accuracy alone does not establish extent accuracy. Never treat a reconstruction as ground truth or use assimilated observations as independent validation. Missing data are not evidence of dry conditions. Event-only records may be insufficient for distinguishing these states.

**Ambition ladder (illustrative, not mandatory):**

1. Reconstruct flood extent around one sensor.
2. Reconstruct flooding across a neighborhood.
3. Reconstruct citywide maximum flooding during a historical storm.
4. Reconstruct the dynamic evolution of flooding throughout the storm.
5. Reconstruct hundreds of historical NYC flood events.
6. Develop and validate a transferable urban flood reanalysis system across cities.

Choose the hardest level that can be meaningfully verified with available evidence. Do not require completion of every preceding level. A candidate ambitious task is to develop and independently validate a post-event flood extent reconstruction for a significant historical NYC storm using FloodNet and available public datasets.

**Diagnostic fallback:** Select a well-observed ponding site, verify sensor reference elevation and vertical datum, derive connected inundation under plausible elevation uncertainty, and test against independent evidence. If no independent evidence exists, label the result an unvalidated hypothesis and record the validation blocker.

## Moonshots

Ten longer-range questions. Most can't be checked end to end today; the [tasks](#ambitious-tasks-with-checks) are the parts that can. When a new check becomes available, turn the part it covers into a task.

### Ranking

Moonshots 1–4 are [my questions](#my-moonshot-questions). The rest are ranked by value to drainage practice, what FloodNet adds that other data don't, and how close each is to a check. Difficulty is a subjective judgment, not a feasibility estimate.

| # | Moonshot | Why it ranks here | Tasks that check part of it | Difficulty /10 |
|---:|---|---|---|---:|
| 1 | Post-event flood extent layers | My question 1. Mapped extent is controlled by terrain error and drainage (caveat 11), and the NYC Stormwater Flood Maps exist. Can't be checked until independent wet/dry evidence becomes available | None yet; see [Checks we don't have yet](#checks-we-dont-have-yet) | 10 |
| 2 | Sensor prioritization | My questions 2 and 5. A synthetic city can check it completely; on the real network the test is prospective. Finding hotspots is its feedback loop | T4, T6 | 9 |
| 3 | Basement flooding risk | My question 3. Basements are where street flooding becomes most dangerous to people. Most sensors hang over sidewalks, near building fronts, but nothing checks the link to basements until basement-flooding reports and basement locations are available | None yet; see [Checks we don't have yet](#checks-we-dont-have-yet) | 9 |
| 4 | What FloodNet can observe | My question 4. A synthetic experiment can check it completely, and it sets limits on moonshots 1, 2 and 5 | T3, T4 | 10 |
| 5 | Drainage behavior at each sensor | The rainfall at which the street itself floods, by condition, whether it drifts over time, and what that says about the pipes. Sewer flow monitors measure the pipes; street sensors measure when the street floods. Without sewer flow or level data, the network part stays synthetic | T1, T4, T5 | 10 |
| 6 | Compound flooding: rain, tide and sea-level rise | Coastal streets flood when rain falls on a high tide that blocks outfalls. FloodNet has tidal sensors, and notebook 14 already brings in tide gauges. Sea-level rise moves sites across their flood level | T2, T5 | 10 |
| 7 | Does flood infrastructure work? | Large investments, and little measurement of street flooding after construction. Before-and-after comparison at treated and untreated sites is a standard method; the blocker is construction records, an institutional one | None yet; see [Checks we don't have yet](#checks-we-dont-have-yet) | 8 |
| 8 | Predicting a storm's flooding at each sensor | T1 checks blind prediction now. A true forecast also depends on radar and nowcast skill, which this project doesn't control | T1 | 9 |
| 9 | How sites respond to storms | Hydrograph types can be studied from FloodNet alone. The cheapest moonshot, and it gives the others their vocabulary | None yet | 10 |
| 10 | Autonomous flood scientist | Tests the agent end to end, which is half of this file's purpose | T7 | 9 |

### 1. Post-event flood extent layers

**Status:** Unattempted

Urban flood state estimation

FloodNet measures water depth at individual locations. Could we reconstruct where water stood during a past storm across every street in New York City (every intersection, underpass and low-lying roadway), as a layer of estimated depth, extent, onset and duration for each storm?

This is not a spatial interpolation problem. Floodwater does not behave like air temperature. Buildings, curbs, elevation differences, drainage infrastructure and disconnected depressions fundamentally constrain its movement.

The solution would potentially combine two-dimensional hydrodynamic modeling, high-resolution terrain and urban infrastructure data, radar-derived rainfall, sequential data assimilation, physics-informed machine learning and probabilistic uncertainty estimation. Weather forecasting systems already assimilate observations into numerical models; this would be an analogous system for street-level flooding.

The layers would form a permanent, versioned archive, with uncertainty and supporting evidence for each storm. It would keep observed and inferred values apart and mask locations the evidence doesn't support. [Question 1 in detail](#question-1-in-detail-post-event-urban-flood-reanalysis) sets out the progression and the validation it needs.

**Breakthrough:** An observation-constrained record of street flooding for historical storms, comparable in purpose to meteorological reanalysis archives, and in the long run a continuously updated urban flood digital twin.

### 2. Sensor prioritization

**Status:** Unattempted

Optimal experimental design

Where should the next sensor go, and which existing sensors matter most?

Select locations by expected information gain and uncertainty reduction, while balancing hazard monitoring, equity, redundancy, operational feasibility and maintenance. Test whether a sensor in a moderately flood-prone area can provide more scientific information than another sensor at a known hotspot. The same model answers the reverse question: which existing sensors could be lost with the least information lost, and so which most deserve repair when several are down.

Finding unwatched hotspots is the feedback loop. Learn the physical characteristics associated with observed flooding and transfer that knowledge to unmonitored locations. FloodNet's installation locations are selected for particular reasons, so a model trained naively on them could learn the sensor placement process rather than the flood-generating process. A credible system must account for selection bias, spatial dependence, terrain, drainage infrastructure and uncertainty.

The most exciting part would be prospective validation. The model identifies a likely hotspot, a sensor is installed, and future storms determine whether the prediction was correct.

**Breakthrough:** A self-improving urban flood observation network that discovers where its own knowledge is incomplete and increases the scientific value of each new measurement.

### 3. Identify basement flooding risk

**Status:** Unattempted

Building-scale risk

Basements are where street flooding becomes most dangerous: water reaches people below ground, with few ways out. Could FloodNet help identify which buildings near a sensor face basement flooding, and in which storms?

Water reaches a basement in three main ways, and FloodNet sees them unevenly:

- **Surface water** entering through doors, window wells and stairwells once the sidewalk or street is deep enough. FloodNet comes closest here: most sensors hang over sidewalks, near building fronts (caveat 1). But the height of each building's openings is unknown.
- **Sewer backup** through a building's sewer connection when the sewer surcharges. FloodNet sees this only indirectly, as water at the street surface (caveat 4).
- **Groundwater seepage**, which FloodNet doesn't observe.

A check needs dated, located reports of basement flooding (311 complaints, insurance claims, field surveys) and records of where basements are. That data is on hold in the project's scope. Caveat 5 applies throughout: depth at a sensor is not vulnerability, which also depends on who is below grade and how they can get out.

The long-range version is a catastrophe model grounded in observations.

Flood risk models must estimate the probability and consequences of extreme events that may never have occurred during the observational record.

The problem is particularly difficult for urban pluvial flooding, where small spatial differences in terrain and drainage can produce radically different outcomes.

Imagine a catastrophe model that learns from observed street flooding rather than relying exclusively on simulated hazard surfaces.

FloodNet could help constrain local hazard distributions, flood depth exceedance probabilities, event duration distributions, spatial dependencies and model biases.

But several major scientific problems remain. Sensor locations are not a random sample of the city. Extreme events are rare. Climate conditions are changing. Street flooding does not directly establish building inundation or financial loss.

Solving these problems would require combining FloodNet with stochastic rainfall catalogs, hydraulic models, building characteristics, vulnerability functions and insurance loss observations.

**Breakthrough:** Street-level observations that show which basements are at risk in a given storm, and in the long run a catastrophe model with an explicit empirical foundation and quantified uncertainty.

### 4. What FloodNet can observe

**Status:** Unattempted

Information theory

Determine which hydraulic states and parameters can be recovered from distributed depth measurements, how many sensors are needed, and where they should be placed. Use synthetic experiments, sensitivity analysis, observability analysis and uncertainty bounds to distinguish practical limitations from structural non-identifiability.

Rain is one of the things to test. Can flood timing at many sensors sharpen a rainfall map between gauges? Floods are a censored signal of rain: a sensor responds only once rain passes its site's threshold, and says nothing below it. So a rainfall map informed by FloodNet could at best refine where and when rain passed those thresholds, not measure rain everywhere.

**Breakthrough:** A mathematical framework for designing informative urban flood observation networks and identifying what remains unknowable, about drainage and about rain.

### 5. Drainage behavior at each sensor

**Status:** Unattempted

Hydraulic system identification

Estimate the effective drainage performance at each sensor, how it changes, and what it reveals of the network beneath.

- **Performance.** Estimate condition-dependent rainfall thresholds for flooding and the effective performance of surface storage, catch basins, sewers and downstream boundaries. Distinguish empirical rainfall tolerance from physical pipe discharge capacity; the former does not uniquely identify the latter. Account for antecedent conditions and forcing uncertainty.
- **Change.** Investigate whether repeated storms reveal declining performance through lower rainfall thresholds, longer recession times or longer floods. Control for rainfall, tide, groundwater, land use and sensor changes (caveat 9), and validate against independent inspection and maintenance records.
- **The network beneath.** Pipes deteriorate, sediment accumulates and catch basins become obstructed; engineering drawings describe the designed system, not necessarily the functioning one. Repeated observations could constrain hypotheses about effective capacity, persistent bottlenecks and surcharge locations. Synchronized or lagged responses at different sensors might reveal shared drainage constraints or downstream backwater, once common rainfall, tide and spatial dependence are accounted for.

The almost impossible part is **identifiability**. Different combinations of sewer capacity, inlet efficiency, rainfall and terrain can produce nearly identical flooding. FloodNet alone cannot reconstruct a sewer network, but repeated storms, combined with sewer records and hydraulic measurements, could substantially constrain the explanations. Test inferred connections against network records or independent hydraulic measurements.

**Breakthrough:** An empirically derived map of condition-dependent drainage performance, with early warning when it declines.

### 6. Untangle the causes of compound urban flooding

**Status:** Unattempted

Causal hydrology

Suppose a street experiences 18 inches of flooding during a storm.

How much of that flooding was caused by rainfall? How much by elevated coastal water levels? How much by groundwater? How much by sewer surcharge or restricted outfalls?

These processes interact. Their effects are not necessarily additive.

Elevated tides might restrict sewer discharge. Elevated groundwater might reduce infiltration capacity. Rainfall might then overwhelm a drainage system that would otherwise have handled the storm.

Separating these mechanisms is extraordinarily difficult.

FloodNet's long-term observational record, combined with rainfall, groundwater, tide and sewer measurements, could support natural experiments and counterfactual hydraulic modeling.

The ultimate question is not simply what correlates with flooding. It is what would have happened had one of those contributing processes been different.

Sea-level rise adds a slower question: can incremental rises in sea level or groundwater produce disproportionately large changes in flooding? Test whether flood frequency, rainfall sensitivity, recession times and recovery at tidal sites reveal reproducible regime shifts, and distinguish genuine transitions from changing forcing, sensor coverage and measurement practices.

**Breakthrough:** Defensible attribution of urban flooding to interacting physical mechanisms, and early warning as sea-level rise moves streets across their flood levels.

### 7. Determine whether flood infrastructure actually works

**Status:** Unattempted

Counterfactual infrastructure evaluation

Cities spend enormous amounts of money on drainage improvements, cloudburst infrastructure, green infrastructure, detention systems and sewer upgrades.

But how do we establish that an intervention actually reduced flooding?

You cannot reproduce the exact same storm before and after construction. Every storm differs in intensity, duration, spatial distribution and antecedent conditions.

A rigorous approach could involve matched storms, comparison locations, Bayesian hierarchical models, synthetic controls and physically informed counterfactual simulations.

FloodNet could eventually help quantify avoided flood depth, avoided flood duration, changes in flood onset, downstream consequences and the persistence of intervention benefits.

This could transform infrastructure investment from a largely model-based decision into an increasingly observation-validated process.

**Breakthrough:** Empirically measuring the real-world flood reduction delivered per dollar of infrastructure investment.

### 8. Predict flash flooding before it happens at individual intersections

**Status:** Unattempted

Hyperlocal flood nowcasting

Imagine issuing the following hypothetical warning:

> Within 24 minutes, this intersection has an 85 percent probability of experiencing more than 12 inches of flooding.

Not a borough-wide warning. Not a regional flash flood watch.

An intersection-level prediction, with expected depth, onset, duration and uncertainty.

The hardest part is not building a machine learning model. It is predicting extreme events that have rarely or never occurred at a particular location.

A system that memorizes historical storms is insufficient. It must generalize to previously unseen rainfall intensities, storm trajectories and infrastructure conditions.

FloodNet could provide the observational foundation for developing and testing such models.

**Breakthrough:** Moving urban flood management from reactive emergency response toward anticipatory intervention.

### 9. Discover how sites respond to storms

**Status:** Unattempted

Scientific discovery

This might be the most academically ambitious problem on the list.

Urban flooding is governed by established physical laws, but the effective relationships between rainfall, drainage, urban morphology and observed street flooding remain difficult to characterize.

Could FloodNet help discover transferable relationships that describe how cities flood?

For example, could researchers identify whether locations exhibit distinct hydraulic regimes?

**Threshold response**

Flooding begins after capacity is exceeded.

**Storage-controlled**

Water accumulates within a depression.

**Rapid surcharge**

Abrupt response consistent with hydraulic surcharge.

**Compound response**

Multiple interacting flood drivers.

Illustrative hydrograph response hypotheses, not established diagnostic signatures.

Perhaps certain combinations of contributing area, depression storage, imperviousness, inlet density and rainfall intensity explain flood behavior across otherwise very different neighborhoods.

The ultimate goal would be to identify relationships that generalize beyond individual sensors and potentially beyond New York City.

This would move FloodNet from descriptive data science into scientific discovery.

**Breakthrough:** An observation-driven theory of urban flood response that complements existing hydraulic theory.

### 10. Develop an autonomous urban flood scientist

**Status:** Unattempted

AI-driven scientific discovery

This is where agentic programming and scientific data science could converge.

Imagine a system that autonomously investigates every significant flood event in New York City.

It retrieves relevant observations, identifies unusual hydraulic behavior, formulates competing hypotheses, runs simulations, evaluates evidence, challenges its own conclusions and proposes additional experiments.

Instead of simply producing a dashboard, it produces a scientific investigation.

**Observe**

Detect an anomalous flood response

**Hypothesize**

Generate competing physical explanations

**Investigate**

Retrieve rainfall, terrain, tide and infrastructure data

**Experiment**

Run statistical and hydraulic simulations

**Challenge**

Attempt to falsify each explanation

**Conclude**

Report evidence, uncertainty and unresolved questions

The difficult part is ensuring scientific validity.

An autonomous scientist must distinguish correlation from causation, avoid data leakage, recognize unidentifiable mechanisms, preserve reproducibility and admit when evidence is insufficient.

It should not autonomously invent scientific conclusions. It should autonomously conduct investigations whose evidence and reasoning can be independently evaluated by human experts.

**Breakthrough:** Continuous, large-scale scientific investigation of urban flooding that would otherwise require an enormous research team.

## Which additional datasets would unlock these problems?

FloodNet cannot solve most of these problems independently. Its value increases dramatically when paired with other observations and physical descriptions of the city.

| Priority | Dataset                                              | What it unlocks                  |
| -------- | ---------------------------------------------------- | -------------------------------- |
| 1        | High-resolution rainfall time series and radar       | Flood-generating inputs          |
| 2        | Sensor uptime, calibration and installation metadata | Reliable observational inference |
| 3        | High-resolution terrain and street geometry          | Surface flow and storage         |
| 4        | Sewer and catch basin network data                   | Drainage mechanisms              |
| 5        | Sewer flow and water-level observations              | Underground hydraulic validation |
| 6        | Coastal water levels                                 | Compound flooding                |
| 7        | Groundwater observations                             | Subsurface interactions          |
| 8        | Infrastructure construction and maintenance records  | Causal intervention studies      |
| 9        | Independent flood extent observations                | Spatial model validation         |
| 10       | Building exposure, basement and damage records       | Basement risk, catastrophe modeling |

The precise priority would change depending on the research question.


## Research progression

| Phase | Focus | Purpose |
|---|---|---|
| 1 | Urban flood characterization | Establish trustworthy observations, hydrographs, rainfall and terrain context. |
| 2 | Urban flood forensics | Test competing physical explanations and response regimes. |
| 3 | Inverse modeling | Constrain unknown hydraulic parameters with repeated events. |
| 4 | State estimation | Reconstruct flooding with observations and physical constraints. |
| 5 | Predictive and autonomous science | Forecast, discover transferable relationships and automate verified investigations. |

These phases are conceptual, not scheduled commitments. Machine learning, terrain delineation and SWMM should serve explicit research questions rather than become disconnected demonstrations.

## Priority research portfolio

The research program is [moonshots](#moonshots) 1–5. It is a direction, not an approved implementation backlog.

## Taxonomy of impossibility

| Barrier | Meaning |
|---|---|
| Computational | Available algorithms or hardware are insufficient. |
| Agent capability | Current agents cannot reliably execute or verify the work. |
| Observational | Required measurements do not exist or lack sufficient quality or coverage. |
| Mathematical | The target is underdetermined or non-identifiable under the stated assumptions. |
| Physical | The proposed outcome violates physical constraints. |
| Scientific | Necessary theoretical understanding is incomplete. |
| Validation | Results cannot currently be independently verified. |
| Institutional | Data access, permissions or collaboration are unavailable. |

Multiple barriers may apply. Better agents cannot manufacture missing physical information. A proof of non-identifiability is itself a useful scientific result.

## Minimum viable breakthroughs

These are candidate bounded experiments, not completed results or mandatory first steps. Use them to diagnose blockers or establish meaningful partial progress when a more ambitious verifiable task cannot be completed. Define quantitative success criteria before running them.

| Moonshot | Smallest meaningful experiment |
|---|---|
| Extent layers (1) | Independently validate inundation extent at one depression. |
| Sensor prioritization (2) | Compare information gain against a hazard-only placement baseline in a synthetic network. |
| Basement flooding risk (3) | Compare one sensor's flood days with dated basement-flooding reports from the buildings beside it. |
| Observability (4) | Demonstrate an identifiable parameter and a non-identifiable parameter under explicit observation assumptions. |
| Drainage behavior (5) | Estimate and validate a conditional rainfall threshold at one sensor; recover one effective drainage parameter in a controlled synthetic experiment; test one inferred connection against independent network evidence. |
| Compound flooding (6) | Detect a reproducible change in a tidal site's flood response after accounting for confounders. |
| Infrastructure evaluation (7) | Detect one documented drainage intervention retrospectively with controls. |

## Conditions for revisiting failed experiments

Record the precise blocker, evidence, and a concrete retry trigger. Examples include newly released LiDAR, verified sensor elevations, sewer observations, independent flood extent surveys, a new hydraulic solver, improved agent verification capabilities, or newly installed validation sensors. Revisit when a new model, improved prompt or context, stronger verification method, or another meaningful change could alter the outcome; preserve prior negative results and compare new attempts against the same baseline. A structural impossibility requires changed assumptions or additional information, not merely a more powerful agent.

## Experiment ledger

No experiments have been recorded in this document yet. All entries above are proposed ambitions, not demonstrated failures.

Copy this template for each attempt:

```markdown
### EXP-YYYY-MM-DD-001 — Experiment title
- Moonshot / research question:
- Task and intended ambition level:
- Original prompt (verbatim or path to preserved prompt):
- Execution context (instructions, inputs, permissions and relevant constraints):
- Status: proposed | attempted | blocked | partially supported | supported | falsified
- Estimates before the attempt (ours and the model's: can it be done, and how long):
- Hypothesis and competing explanations:
- Data sources, coverage, quality and limitations:
- Code revision, environment, agent/model and tools:
- Baseline and method:
- Independent validation, predeclared success criteria and stopping conditions:
- Frozen before the outcome existed? (SHA-256 of the prediction file and its timestamp from outside the repo, such as a pushed commit or an emailed hash, for prospective checks):
- Stopped at the kill date? (yes / no, and why if not):
- Result and uncertainty:
- Failed checks / evidence / artifact paths:
- Blocker type(s): observational | mathematical | physical | computational | agent | scientific | institutional | validation
- Retry trigger and evidence required to establish that the blocker has changed:
- What would change the result or justify a retry:
- Next attempt (including a more ambitious task if justified):

#### Attempt history
| Date | Agent/model | Changed inputs or checks | Outcome and evidence |
|---|---|---|---|
```

## Scientific guardrails

FloodNet measures local street-level water depth, not continuous flood extent, sewer flow, building damage or causal mechanisms directly. Sensor placement, uptime, reference elevations, measurement uncertainty and changing network coverage must be accounted for. Distinguish observed quantities from inferred quantities, and distinguish hypothetical examples from actual events. Preserve reproducibility, independent validation and the ability to report that a question cannot be answered with available evidence.

Review this file when new datasets, methods or agent capabilities become available. Increase ambition without decreasing scientific rigor.

**Be extraordinarily ambitious about the questions. Be extraordinarily conservative about the conclusions.**
