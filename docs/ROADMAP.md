# solmaps roadmap

Development follows user journeys; new computation results flow in on the side. Order agreed with Björn Hanneke on
2026-11-11 and 2026-11-15. Done items move to the last section with their date.

## Next, in this order

1. **Electric ships in the mission planner,** from the low-thrust atlas (four reference accelerations, scaled to the ship).
2. **Business-case analyst.** Start from a resource and a budget, get ranked candidate bodies with a round-trip mission
   each, and supply runs as a timetable (tonnes per year to a destination).
3. **Strategy researcher.** An analysis view over 2026–2100: reach within a budget, temporal betweenness, chokepoints and
   inflection dates, per body and scenario, with CSV export.
4. **Data release v0.2** (after Björn's go): see the release plan below.

## Data releases to v1.0

Each release is a tag on Hugging Face and a new version of the Zenodo record (the concept DOI stays; each version gets
its own), with datasheet, audits and SHA-256 sums as for v0.1, and published only after Björn's review and go. Until v1.0
the schema may still change between versions; the datasheet lists every change. Dates are estimates from the current
compute pace.

| Release | Contents | Gate | Expected |
|---|---|---|---|
| v0.1 (tag `v0.1`) | Daily classic transfers between 30 bodies 2026–2100 (235.7 million records), ephemerides | released 2026-11-09 | done |
| v0.2 (tag `v0.2`) | First flyby run: one and two flybys for all 870 routes, 2027–2097; the 34 verification windows; low-thrust atlas (19,008 legs, four reference accelerations); screening of 1.58 million small bodies; live-mission tracks with sources | all 29 origins complete, including the retries (Eros, Ceres) and Earth's rerun; audits pass | released 2026-12-12, DOI 10.5281/zenodo.25130062 |
| v0.3 | Verified flyby routes: runs two and three of every window; the published value is the best of three, with the spread between runs as a quality figure and a flag where they disagree; a second search with a 20 km/s departure cap for the 13 routes where the 12 km/s cap left the search above the daily data (Björn, 2026-12-13) | both further runs and the cap search complete | about mid-February 2027 |
| v0.4 | Network extensions: the dwarf planets Eris, Haumea, Makemake and Quaoar (Arrokoth optional) under a longer flight-time limit; moons and Earth–Moon L1 as stops (40 places); exact departure days for the best windows | new daily transfer data for the added places | summer 2027 |
| v0.5 | Deeper search: up to three and four flybys with Saturn as a flyby planet (Tisserand pruning); waiting horizons of 5 and 10 years for journeys | search complete for all routes | autumn 2027 |
| v1.0 | The complete, verified atlas; see the criteria below | all criteria met | end of 2027 |

**v1.0 criteria**

- Coverage: every pair of places has classic, flyby (up to four flybys) and low-thrust values for every window 2027–2097.
- Verification: three independent search runs per flyby window; a comparison with the published trajectories of real
  missions (for example Lucy, Psyche, Juno), with every deviation documented.
- Reproducibility: the code in the repository rebuilds every table of the release from the ephemerides, end to end.
- Stability: column names, units and file layout fixed; after v1.0, minor versions only add, and any breaking change
  needs v2.0.
- Documentation: the datasheet covers every table, its method and its known limits.

## Mission planner, further

- Slingshot legs from the flyby search, as each origin finishes.
- Exact departure days for the chosen mission instead of the 10-day grid.
- Moons and Earth–Moon L1 as stops (all 40 places).
- Crew limits as hard limits: time in weightlessness, peak acceleration.

## Data and computation

- Flyby search for the 841 remaining routes: first run until about mid-January 2027 (compute host, with the laptop at
  night); second and third independent runs of every window until about mid-2027, all runs kept for verification.
- A view of the screening: the cheapest asteroids and comets to reach from Earth, Mars or Ceres, and when.
- Live missions: refresh the trajectories from JPL Horizons regularly.
- The Hugging Face query example on the Data page, once that service answers reliably.
- Four more bodies as full network members (Björn, 2026-11-26): the dwarf planets Eris, Haumea, Makemake and Quaoar
  (Arrokoth optional), with orbits from the JPL Small-Body Database, daily transfer data to and from all 30 bodies, and
  flyby searches. They orbit at 40–68 AU, so direct flights take 15 to over 30 years: this needs a longer flight-time
  limit than the current ones, or most of their routes come out empty. After the first flyby run.

## Science and engine, longer term

- Waiting horizons of 5 and 10 years in the journey planner; the network beyond 2100.
- Up to three and four flybys, with Saturn as a flyby planet and sequences pruned with the Tisserand graph.
- Station siting as a selection problem (QUBO), tested against classical and quantum solvers.
- Lessons for teaching (launch windows, the rocket equation, slingshots): not scheduled.

## Done

- 2026-11-09 Data release v0.1 (Zenodo DOI 10.5281/zenodo.24030357, Hugging Face).
- 2026-11-10 solmaps with all 30 bodies; Display menu with reach per body; mission planner (impulsive legs).
- 2026-11-11 Live missions (17 spacecraft, JPL Horizons); Data page and daily network snapshots; documentation check.
- 2026-11-12 Technical page brought up to date; three independent flyby runs per window decided.
- 2026-11-14 Overnight flyby runs on the laptop (automatic, mains power only); Trips with a single destination.
- 2026-12-01 Close approaches view, refreshed daily from JPL.
- 2026-11-15 Curious visitor: guided tour in six steps; Δv explained at every cost with reference values from the data;
  mission planner and mission sheet usable on a phone; views start below the header on narrow screens.
