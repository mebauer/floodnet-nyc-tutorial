# IMPOSSIBLE — FloodNet research moonshots

> A living research agenda and experiment ledger. Not a delivery roadmap, a claim of feasibility, or an instruction to implement every idea.

## Purpose and inspiration

This document is inspired by Addy Osmani’s article [Your ambition is your agent’s bottleneck](https://x.com/addyosmani/status/2128026328871952420). The idea is to challenge inherited assumptions about what is feasible with increasingly capable AI agents, test ambitious objectives empirically, and record failed attempts so they can be revisited as models, tools, data and verification methods improve. The original X article has not been independently verified for this document; this framing follows the earlier discussion of it.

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

This is a FloodNet-specific adaptation of Osmani's philosophy, not a literal reproduction of his template. Educational notebooks remain governed by progressive learning and the simplest defensible method; exploratory research may challenge the capability frontier without relaxing scientific standards or automatically expanding project scope.

## How to use this file

- Keep this file separate from `PROJECT_SCOPE.md`, the active backlog and implementation plans. Ideas here do not authorize scope expansion.
- Do not confuse agent limitations with missing observations, mathematical non-identifiability, physical constraints or institutional dependencies.
- When choosing to attempt an ambition, challenge the agent with the hardest scientifically verifiable version. Specify baselines, independent validation, success criteria and stopping conditions. Smaller experiments are useful fallbacks or diagnostic probes, not mandatory starting points.
- Record failed and successful experiments, including the original prompt, execution context, model/tool version, data provenance, code revision and evidence. Revisit when a specific blocker changes.
- Do not mark an idea impossible merely because one agent failed. Conversely, do not declare a scientific breakthrough because an agent produced convincing code or maps.
- Prefer useful partial results and quantified uncertainty over unsupported claims of complete solutions.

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

## Original ten nearly impossible problems FloodNet could help solve

### 1. Reverse-engineer a city's underground drainage system

**Status:** Unattempted

Inverse hydrology

Imagine being able to infer the hydraulic behavior of an underground sewer network by observing flooding above it.

Most cities do not have a perfectly accurate representation of their effective drainage capacity. Pipes deteriorate. Sediment accumulates. Catch basins become obstructed. Infrastructure records become outdated.

Even when engineering drawings exist, they describe the designed system rather than necessarily the functioning system.

Could repeated observations of rainfall and street flooding reveal hidden characteristics of the underground drainage network?

Use observed surface responses to constrain hypotheses about hidden underground hydraulic processes.

The scientific challenge is known as an inverse problem. Instead of starting with infrastructure parameters and predicting flooding, you start with flooding and attempt to infer infrastructure parameters.

Potential discoveries include effective drainage capacity, persistent hydraulic bottlenecks, deteriorating drainage performance, and possible surcharge locations.

The almost impossible part is **identifiability**. Different combinations of sewer capacity, inlet efficiency, rainfall and terrain can produce nearly identical flooding observations.

FloodNet alone cannot uniquely reconstruct a sewer network. But repeated storms, combined with sewer records and additional hydraulic measurements, could substantially constrain the possible explanations.

**Breakthrough:** A city capable of diagnosing aspects of its drainage system through its observed response to rainfall.

### 2. Reconstruct flooding everywhere from observations at a few hundred locations

**Status:** Unattempted

Urban flood state estimation

FloodNet measures water depth at individual locations. But imagine reconstructing the evolving flood conditions across every street in New York City.

Every intersection. Every underpass. Every low-lying roadway.

This is not a spatial interpolation problem. Floodwater does not behave like air temperature. Buildings, curbs, elevation differences, drainage infrastructure and disconnected depressions fundamentally constrain its movement.

The solution would potentially combine:

- Two-dimensional hydrodynamic modeling.
- High-resolution terrain and urban infrastructure data.
- Radar-derived rainfall.
- Sequential data assimilation.
- Physics-informed machine learning.
- Probabilistic uncertainty estimation.

Weather forecasting systems already assimilate observations into numerical models. Imagine developing an analogous system for street-level flooding.

Every new FloodNet observation could update the estimated hydraulic state of the city.

**Breakthrough:** A continuously updated, observation-constrained urban flood digital twin.

### 3. Predict flash flooding before it happens at individual intersections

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

### 4. Discover the fundamental laws governing urban flooding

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

### 5. Untangle the causes of compound urban flooding

**Status:** Unattempted

Causal hydrology

Suppose a street experiences 18 inches of flooding during a storm.

How much of that flooding was caused by rainfall? How much by elevated coastal water levels? How much by groundwater? How much by sewer surcharge or restricted outfalls?

These processes interact. Their effects are not necessarily additive.

Elevated tides might restrict sewer discharge. Elevated groundwater might reduce infiltration capacity. Rainfall might then overwhelm a drainage system that would otherwise have handled the storm.

Separating these mechanisms is extraordinarily difficult.

FloodNet's long-term observational record, combined with rainfall, groundwater, tide and sewer measurements, could support natural experiments and counterfactual hydraulic modeling.

The ultimate question is not simply what correlates with flooding. It is what would have happened had one of those contributing processes been different.

**Breakthrough:** Defensible attribution of urban flooding to interacting physical mechanisms.

### 6. Determine whether billions of dollars of flood infrastructure actually work

**Status:** Unattempted

Counterfactual infrastructure evaluation

Cities spend enormous amounts of money on drainage improvements, cloudburst infrastructure, green infrastructure, detention systems and sewer upgrades.

But how do we establish that an intervention actually reduced flooding?

You cannot reproduce the exact same storm before and after construction. Every storm differs in intensity, duration, spatial distribution and antecedent conditions.

A rigorous approach could involve matched storms, comparison locations, Bayesian hierarchical models, synthetic controls and physically informed counterfactual simulations.

FloodNet could eventually help quantify avoided flood depth, avoided flood duration, changes in flood onset, downstream consequences and the persistence of intervention benefits.

This could transform infrastructure investment from a largely model-based decision into an increasingly observation-validated process.

**Breakthrough:** Empirically measuring the real-world flood reduction delivered per dollar of infrastructure investment.

### 7. Build an empirically grounded climate catastrophe model

**Status:** Unattempted

Catastrophe risk science

Flood risk models must estimate the probability and consequences of extreme events that may never have occurred during the observational record.

The problem is particularly difficult for urban pluvial flooding, where small spatial differences in terrain and drainage can produce radically different outcomes.

Imagine a catastrophe model that learns from observed street flooding rather than relying exclusively on simulated hazard surfaces.

FloodNet could help constrain local hazard distributions, flood depth exceedance probabilities, event duration distributions, spatial dependencies and model biases.

But several major scientific problems remain. Sensor locations are not a random sample of the city. Extreme events are rare. Climate conditions are changing. Street flooding does not directly establish building inundation or financial loss.

Solving these problems would require combining FloodNet with stochastic rainfall catalogs, hydraulic models, building characteristics, vulnerability functions and insurance loss observations.

**Breakthrough:** A next-generation urban flood catastrophe model with an explicit empirical foundation and quantified uncertainty.

### 8. Discover previously unknown flood hotspots without installing sensors there

**Status:** Unattempted

Spatial generalization

Could FloodNet teach us to recognize flood-prone locations that have never been monitored?

The goal would be to learn the physical characteristics associated with observed flooding and transfer that knowledge to unmonitored locations.

The challenge is that FloodNet's installation locations are selected for particular reasons. A model trained naively on those locations could learn the sensor placement process rather than the actual flood-generating process.

A scientifically credible system would need to account for selection bias, spatial dependence, terrain characteristics, drainage infrastructure and uncertainty.

The most exciting part would be prospective validation.

The model identifies a previously unmonitored location as a likely flood hotspot. A new sensor is installed. Future storms determine whether the prediction was correct.

This creates a scientific feedback loop.

**Breakthrough:** A self-improving urban flood observation network that discovers where its own knowledge is incomplete.

### 9. Develop an autonomous urban flood scientist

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

### 10. Create a universal urban flood foundation model

**Status:** Unattempted

Global scientific ambition

Imagine a model trained on flood observations from New York, London, Tokyo, Miami, Copenhagen, Singapore and hundreds of other cities.

It learns relationships between rainfall, urban morphology, topography, drainage systems, climate and flooding.

A city with limited monitoring infrastructure could provide its terrain, rainfall and available drainage information. The model could then produce preliminary flood susceptibility estimates, identify important uncertainties and recommend where sensors should be installed.

Local observations would progressively improve its performance.

The central scientific challenge would be transferability. Cities have different drainage designs, building patterns, climates, maintenance practices and sensor technologies.

A model that works in New York might fail catastrophically elsewhere.

FloodNet could help establish the scientific methods, observation standards and evaluation protocols necessary for such an international effort.

**Breakthrough:** A transferable, observation-trained understanding of how cities flood.

## Additional research moonshots (11–20)

These extensions emphasize continuous hydrographs, hydraulic inference, experimental design and independent validation. They are proposed research directions, not literature-verified gaps.

### 11. Discover urban hydraulic tipping points

**Status:** Unattempted

Nonlinear dynamics — Difficulty: 10/10.

Investigate whether incremental sea-level rise, groundwater elevation or drainage deterioration can produce disproportionately large changes in flooding. Test whether recession times, rainfall sensitivity, frequency and recovery reveal reproducible regime shifts. Distinguish genuine transitions from changing forcing, sensor coverage and measurement practices.

**Breakthrough:** Early warning of declining hydraulic resilience before conventional assessments recognize it.

### 12. Measure the mathematical limits of flood observability

**Status:** Unattempted

Information theory — Difficulty: 10/10.

Determine which hydraulic states and parameters can be recovered from distributed depth measurements, how many sensors are needed, and where they should be placed. Use synthetic experiments, sensitivity analysis, observability analysis and uncertainty bounds to distinguish practical limitations from structural non-identifiability.

**Breakthrough:** A mathematical framework for designing informative urban flood observation networks and identifying what remains unknowable.

### 13. Automatically discover deteriorating drainage infrastructure

**Status:** Unattempted

Infrastructure diagnostics — Difficulty: 9/10.

Investigate whether repeated storms reveal declining effective drainage performance through lower rainfall thresholds, longer recession times or increasing flood duration. Control for rainfall, tide, groundwater, land use and sensor changes; validate against independent inspection and maintenance records.

**Breakthrough:** Observation-driven predictive maintenance for urban drainage infrastructure.

### 14. Reconstruct the urban flood water balance

**Status:** Unattempted

Inverse hydrology — Difficulty: 10/10.

Estimate surface storage and constrain rainfall inputs, sewer discharge, surface inflows and outflows, infiltration and groundwater exchange. Convert local depth to storage only where terrain and water-surface assumptions are defensible. FloodNet alone cannot close the water balance or separate unknown fluxes.

**Breakthrough:** Empirically constrained urban stormwater budgets with explicit residuals and uncertainty.

### 15. Discover hidden hydraulic connections between neighborhoods

**Status:** Unattempted

Network science — Difficulty: 10/10.

Investigate whether repeated synchronized or lagged flood responses reveal shared drainage constraints, underground connections or downstream backwater. Account for common rainfall forcing, tidal influences and spatial dependence; test inferred connections against network records or independent hydraulic measurements.

**Breakthrough:** Discover functional hydraulic relationships absent from conventional infrastructure maps.

### 16. Create a historical flood event library for every NYC street

**Status:** Unattempted

Urban flood reanalysis — Difficulty: 9.5/10.

Extend the priority reanalysis candidate into a permanent, versioned archive of estimated flood depth, extent, onset, duration, uncertainty and supporting evidence for historical storms. Preserve observed versus inferred values and explicitly mask unsupported locations. This is the archival product of moonshot 2 and the priority candidate, not a separate competing modeling approach.

**Breakthrough:** An observation-constrained historical record of urban flooding comparable in purpose to meteorological reanalysis archives.

### 17. Discover the effective drainage capacity of every NYC street

**Status:** Unattempted

Hydraulic system identification — Difficulty: 10/10.

Estimate condition-dependent rainfall thresholds for flooding and investigate the effective performance of surface storage, catch basins, sewers and downstream boundaries. Distinguish empirical rainfall tolerance from physical pipe discharge capacity; the former does not uniquely identify the latter. Account for antecedent conditions and forcing uncertainty.

**Breakthrough:** An empirically derived map of condition-dependent drainage performance.

### 18. Predict cascading infrastructure failures from flooding

**Status:** Unattempted

Systemic catastrophe risk — Difficulty: 10/10.

Combine reconstructed inundation with transportation, power, building, emergency access and economic dependency data. Investigate how flood impacts propagate across interconnected systems. Validate dependencies and failure thresholds independently; street depth alone does not establish infrastructure failure.

**Breakthrough:** Predict how flood consequences propagate throughout the city, not merely where water accumulates.

### 19. Determine the optimal location of every future flood sensor

**Status:** Unattempted

Optimal experimental design — Difficulty: 9/10.

Select locations based on expected information gain and uncertainty reduction, while balancing hazard monitoring, equity, redundancy, operational feasibility and maintenance. Test whether a sensor in a moderately flood-prone area can provide more scientific information than another sensor at a known hotspot. Validate prospectively where possible.

**Breakthrough:** An observation network that systematically increases the scientific value of each new measurement.

### 20. Build an independent benchmark for urban flood models

**Status:** Unattempted

Scientific benchmarking — Difficulty: 9.5/10.

Create standardized comparisons of EPA SWMM, InfoWorks ICM, HEC-RAS 2D, LISFLOOD-FP, terrain-based, statistical and hybrid methods where their configurations and intended outputs are comparable. Use common forcing and evaluation domains, transparent calibration rules, withheld storms and sensors, independent extent evidence and reproducible metrics. Access to proprietary models may require collaboration. Evaluate depth, timing, duration, extent, uncertainty calibration and computational cost separately.

**Breakthrough:** An independent observation-based benchmark revealing which modeling approaches work under different urban hydraulic conditions and data constraints.

### Difficulty and FloodNet relevance of additions

Subjective judgments, not empirical feasibility estimates. Relevance is distinct from the potential-impact scores for the original ten.

| Moonshot | Difficulty /10 | FloodNet relevance /10 |
|---|---:|---:|
| 12. Limits of observability | 10 | 10 |
| 17. Effective drainage capacity | 10 | 10 |
| 15. Hidden hydraulic connectivity | 10 | 10 |
| 14. Urban flood water balance | 10 | 10 |
| 11. Hydraulic tipping points | 10 | 9 |
| 18. Cascading failures | 10 | 8 |
| 16. Historical reanalysis archive | 9.5 | 10 |
| 20. Independent model benchmark | 9.5 | 10 |
| 13. Infrastructure deterioration | 9 | 10 |
| 19. Optimal sensor placement | 9 | 10 |

## Difficulty and potential impact of the original ten

This subjective ranking considers scientific difficulty, potential societal impact and the extent to which FloodNet could contribute something distinctive.

These scores are judgments, not measured research outcomes.

| Research problem                        | Difficulty /10 | Potential impact /10 |
| --------------------------------------- | -------------- | -------------------- |
| Universal urban flood foundation model  | 10             | 10                   |
| Reverse-engineering drainage systems    | 10             | 10                   |
| Citywide flood state reconstruction     | 10             | 10                   |
| Fundamental urban flood relationships   | 10             | 10                   |
| Hyperlocal flood forecasting            | 9              | 10                   |
| Compound flood attribution              | 9              | 10                   |
| Autonomous flood scientist              | 9              | 9                    |
| Climate catastrophe modeling            | 9              | 10                   |
| Infrastructure effectiveness evaluation | 8              | 10                   |
| Discovery of unmonitored hotspots       | 8              | 9                    |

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
| 10       | Building exposure and damage records                 | Catastrophe modeling             |

The precise priority would change depending on the research question.


## Priority candidate: post-event urban flood reanalysis

**Status:** Proposed; not yet evaluated here. This is an additional candidate from the subsequent discussion, not one of the original ten entries.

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

Post-event flood reanalysis remains the priority candidate. The following five directions form a coherent research program, not an approved implementation backlog:

1. Post-event urban flood reanalysis (moonshots 2 and 16).
2. Effective drainage capacity estimation (17).
3. Urban hydraulic tomography (1 and 15).
4. Independent hydraulic model benchmarking (20).
5. Mathematical limits of flood observability (12).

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
| Citywide reconstruction (2, 16) | Independently validate inundation extent at one depression. |
| Hydraulic tomography (1) | Recover one effective drainage parameter in a controlled synthetic experiment. |
| Universal flood model (10) | Demonstrate transfer between two held-out neighborhoods. |
| Infrastructure diagnostics (13) | Detect one documented drainage intervention retrospectively with controls. |
| Model benchmarking (20) | Compare two methods against one withheld storm. |
| Hydraulic tipping points (11) | Detect a reproducible change in rainfall–flood response after accounting for confounders. |
| Observability (12) | Demonstrate an identifiable parameter and a non-identifiable parameter under explicit observation assumptions. |
| Water balance (14) | Bound storage change and aggregate unknown fluxes at one site. |
| Hidden connectivity (15) | Test one inferred connection against independent network evidence. |
| Drainage capacity (17) | Estimate and validate a conditional rainfall threshold at one sensor. |
| Cascading failures (18) | Test one flood-to-service-disruption relationship against independent records. |
| Sensor placement (19) | Compare information gain against a hazard-only placement baseline in a synthetic network. |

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
- Hypothesis and competing explanations:
- Data sources, coverage, quality and limitations:
- Code revision, environment, agent/model and tools:
- Baseline and method:
- Independent validation, predeclared success criteria and stopping conditions:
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
