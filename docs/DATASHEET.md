# solmaps transfer data v0.2: datasheet

Release 0.2, 2026-12-12, DOI [10.5281/zenodo.25130062](https://doi.org/10.5281/zenodo.25130062); release 0.1 (2026-11-09): DOI [10.5281/zenodo.24030357](https://doi.org/10.5281/zenodo.24030357). Every number names the script that produced it.

Release 0.2 keeps the daily transfers of 0.1 unchanged (part A) and adds four parts: flyby routes with one and two gravity assists for all 870 routes (part B), a low-thrust atlas (part C), a screening of 1.58 million asteroids and comets against Earth, Mars and Ceres (part D) and the tracks of 17 spacecraft in flight (part E).

## Motivation

The dataset lists what it costs to travel between 30 bodies of the solar system for every day from 1 November 2026 to
31 December 2100, with flights of up to 100 years. It serves strategy research on settling the solar system (Deep Space
Strategy): which places lie close to each other in cost and time, and how that changes from day to day over the century.
Björn Hanneke (Goethe University Frankfurt) created it with the solmaps engine; no funding body commissioned it.

## Composition

### A. Daily transfers (unchanged since 0.1)

**Bodies (30).** The eight planets and Pluto; Ceres, Vesta, Psyche, Pallas, Hygiea, Themis and Juno in the main belt; the
near-Earth asteroids Eros, Bennu, Ryugu, Apophis, Didymos, Itokawa, 2008 EV5, 1996 FG3 and Nereus; the Jupiter Trojans
Eurybates, Polymele, Leucus, Orus and Patroclus. Nine moons and Earth–Moon L1 share their planet's heliocentric legs; the
engine prices them from the same data (`engine/conventions.py`). "Earth" in this dataset means the Earth–Moon barycentre.

**Identifiers.** Files name planets, Pluto, Ceres, Vesta and Psyche in lower case and the other bodies by asteroid number:

| ID | Body | ID | Body | ID | Body |
| --- | --- | --- | --- | --- | --- |
| `2` | Pallas | `433` | Eros | `25143` | Itokawa |
| `3` | Juno | `3548` | Eurybates | `65803` | Didymos |
| `10` | Hygiea | `4660` | Nereus | `99942` | Apophis |
| `24` | Themis | `11351` | Leucus | `101955` | Bennu |
| `617` | Patroclus | `15094` | Polymele | `162173` | Ryugu |
| `21900` | Orus | `175706` | 1996 FG3 | `341843` | 2008 EV5 |

**Instances.** One record per ordered pair of bodies (870), departure day (27,089) and transfer option (up to 10): a Pareto
set of flight time against cost, from the fastest to the cheapest option that day.

**Files.** The release holds Parquet and npz, one file per origin. Parquet has one row per option (`engine/export_parquet.py`):

| Column | Meaning | Unit, type |
| --- | --- | --- |
| `origin`, `target` | departure and arrival body (IDs above) | text |
| `departure` | departure date, TDB | date |
| `option` | position in the day's set; 0 is the fastest | integer |
| `flight_days` | flight time | days, float32 |
| `vinf_departure_kms`, `vinf_arrival_kms` | excess speed relative to the departure and the arrival body | km/s, float32 |
| `revolutions` | full revolutions around the Sun | count, uint16 |
| `closest_to_sun_au` | closest distance to the Sun on the arc | AU, float32 |

The engine reads the same values from `<origin>.npz`, with arrays of shape (targets, days, options): `tof`, `vinf` (with a
last axis for departure and arrival), `revs`, `sun_au`, plus `targets`, `jd0` (2461345.5, TDB) and `step` (1 day). `tof` holds
NaN where a day has fewer than 10 options.

**From speed to cost.** The files hold excess speeds, so users can price other end states without recomputing. The dataset's
own choice of options uses this cost, summed over both ends (`engine/conventions.py`). At ten bodies an Oberth burn connects
to a parking orbit, √(v∞² + 2μ/r) − √(μ/r):

| Body | μ (km³/s²) | Orbit radius r (km) | | Body | μ (km³/s²) | Orbit radius r (km) |
| --- | --- | --- | --- | --- | --- | --- |
| Earth | 398,600.4 | 6,678 | | Jupiter | 126,686,534 | 1,882,700 (Callisto's distance) |
| Venus | 324,858.6 | 6,352 | | Saturn | 37,931,187 | 1,221,900 (Titan's distance) |
| Mercury | 22,031.8 | 2,640 | | Uranus | 5,793,939 | 436,298 (Titania's distance) |
| Mars | 42,828.4 | 3,696 | | Neptune | 6,836,529 | 354,800 (Triton's distance) |
| Pluto | 869.6 | 1,288 | | Ceres | 62.63 | 520 |

At the other 20 bodies the cost equals the excess speed, which neglects their gravity. Those options suit a rendezvous; the
stored set need not contain the best option for a different end state.

**Size.** 30 Parquet files, 2.96 GB; 30 npz files, 2.7 GB. 235,673,510 option records out of at most 870 × 27,089 × 10 =
235,674,300; a few days have fewer than 10 options.

### B. Flyby routes (new in 0.2)

**Instances.** One record per ordered pair of the 30 bodies (870 routes), launch window, flyby sequence and arrival variant:
153,432 records. A window spans two calendar years of launch dates, from 2027–2028 to 2097–2098 (36 windows). The
sequences per route are the direct route and up to seven routes with one or two flybys of Venus, Earth, Mars or Jupiter
(`flyby/routes3.py`, `sequences`). Arrivals at Earth and Mars come in two variants, propulsive capture into the parking
orbit and aerocapture; all other arrivals end in the parking orbit of part A or, at small bodies, in a rendezvous.

**File** `flyby/routes.parquet`, one row per record (`flyby/routes3.py`, assembled by the release script):

| Column | Meaning | Unit, type |
| --- | --- | --- |
| `origin`, `target` | departure and arrival body (IDs above) | text |
| `window` | launch window, two calendar years (`2041-2042`) | text |
| `sequence` | bodies in order, origin first (`earth-mars-ceres`) | text |
| `flybys` | number of flybys | 0–2 |
| `arrival` | `capture` or `aero` (aerocapture, Earth and Mars only) | text |
| `dv_kms` | total speed change: departure burn from the parking orbit, deep-space manoeuvres, arrival | km/s, float32 |
| `launch`, `arrival_date` | launch and arrival date, TDB | date |
| `flight_days` | flight time | days, float32 |
| `encounters_mjd2000` | dates of launch, each flyby and arrival | days since 2000-01-01 0h TDB, list |
| `vinf_departure_kms`, `vinf_arrival_kms` | excess speed at departure and arrival | km/s, float32 |
| `departure_burn_kms`, `dsm_kms` | the departure burn and the sum of deep-space manoeuvres | km/s, float32 |
| `starts_dv_kms` | best cost of each independent start of the optimiser | km/s, list |
| `decision_vector` | the optimiser's full solution (pykep MGA-1DSM encoding), enough to redraw the trajectory | list |
| `feasible`, `source_file` | below the search's 999 km/s ceiling (all records); the result file the record came from | bool, text |

**File** `flyby/verification.parquet`: 34 windows that came out dearer than the earlier searches, run a second time with
other seeds, each sequence with the first and the second run's cost (`dv_first_kms`, `dv_second_kms`; 275 rows).

### C. Low-thrust legs (new in 0.2)

**Instances.** The heliocentric leg between the 12 bodies of the first atlas (Earth, Venus, Mercury, Mars, Ceres, Vesta,
Psyche, Eros, Bennu, Ryugu, Jupiter, Saturn; 132 routes), from escape at the origin to arrival with zero excess speed, per
launch window (36, as in part B) and for four reference ships that differ only in their initial acceleration (0.05, 0.1, 0.2
and 0.4 mm/s², exhaust speed 2,500 s): 19,008 legs, 11,022 feasible. For a given acceleration and exhaust speed the
trajectory and the propellant share do not depend on the ship's mass, so a user scales the legs to any electric ship and adds
the planet ends (`engine/lt_atlas.py`, scenario `edges`).

**File** `lowthrust/legs.parquet`: `origin`, `target`, `window`, `accel_mm_s2`, `isp_s`, `feasible`, `departure` (date),
`depart_mjd2000`, `days` (flight time), `dv_equivalent_kms` (the speed change an impulsive ship of the same exhaust speed
would need for the same propellant), `propellant_share` (of the initial mass), `max_throttle`, `check_km` (miss distance of an
independent propagation of the thrust profile), `found_by` and `error`. `lowthrust/atlas_summary.json` holds the earlier
scenario with full spirals from and into 300 km parking orbits.

### D. Catalogue screening (new in 0.2)

**Instances.** Every bound object of the JPL Small-Body Database (1,580,428 screened, fetched 2026-10-31) against three hubs,
Earth, Mars and Ceres, in both directions: the cheapest single-revolution transfer from 2026-11-01 to 2100 over 20 flight
times (0.3 to 2.5 Hohmann times, at least 30 days, at most 30 years), with the hub's parking-orbit end state and a rendezvous
at the object (`engine/screen.py`). 9,471,900 records for 1,578,679 objects; objects whose shortest flight time exceeds 30
years have no record.

**File** `screening/best.parquet`, one row per object, hub and direction: `spkid`, `name`, `kind` (JPL: `an` numbered
asteroid, `au` unnumbered, `cn`/`cu` comets), `orbit_class`, `neo`, `pha`, `H`, `diameter_km` (where JPL lists one), `a_au`,
`e`, `i_deg`, `hub`, `direction` (`from_hub`, `to_hub`), `cost_kms`, `departure`, `flight_days`, `vinf_departure_kms`,
`vinf_arrival_kms`. **Archive** `screening/by_year_units.tar`: the 791 work-unit files with the cheapest cost per calendar
year of departure, 2026–2100 (`year_min`, objects × hubs × directions × years), and `meta.json`.

### E. Spacecraft in flight (new in 0.2)

`missions/missions_registry.json`: 18 spacecraft with their agencies, purpose, status and events (launch, flybys, arrivals),
each fact with its source. `missions/missions_tracks.json`: the heliocentric positions of 17 of them from JPL Horizons
(ecliptic J2000, AU; daily, every ten days for flights over 30 years), fetched 2026-12-12; Horizons holds no track for
Tianwen-2. One registry entry, the Tesla Roadster
launched on the first Falcon Heavy, serves the map's hidden view.


## How solmaps computed the data

### A. Daily transfers

- **Positions.** Planets and Pluto: JPL DE440 through pykep until 2149, JPL Horizons barycentre states (DE441) afterwards
  (`flyby/bodies.py`). Small bodies: daily JPL Horizons state vectors 2026–2205, fetched on 2026-10-31
  (`flyby/fetch_horizons.py`), with cubic Hermite interpolation between days. Bennu's Horizons solution ends in 2135; the
  latest arrival at Bennu in the data falls on 2135-09-28.
- **First run.** For each pair and day: Lambert's problem (pykep, prograde) over three log-spaced parts of flight time: 100
  values from 0.3 to 2.5 Hohmann times (at least 10 days), 40 more up to three orbits of the faster body, and 600 more up to
  100 years. The grid holds 740 values on 406 routes and 700 on 402, where three orbits of the faster body lie below 2.5 Hohmann times and the second part falls away; 62 routes keep only the
  first 100 because 2.5 Hohmann times already reach 100 years. For each flight time solmaps
  solves every number of revolutions around the Sun the flight time allows and keeps the cheapest. It then refines the
  cheapest local minima by two rounds of halving and thins the Pareto set to 10 options per day. It always keeps the fastest
  option, the cheapest option and the cheapest at or below each flight-time limit: classic flights (2.5 Hohmann times), 10
  years and 30 years (`engine/daily.py`).
- **Repair.** A pass over all routes tries the flight times of the two neighbouring days and those with the same arrival date,
  refines locally, drops arcs that pass inside the Sun and records the closest approach (`engine/repair_daily.py`).
- **Last stage.** Solves every option again at exactly its stored 32-bit flight time, so the file reproduces itself. It keeps
  flights within 100 years and scans 4,000 flight times on days that stand more than 0.5 km/s above both neighbours (3,309
  route-days). "Fastest" therefore means the shortest flight time the search tried; the lowest grid value bounds it from below.
- **Time scale.** All dates are TDB. pykep's DE440 interface reads dates as UTC; solmaps corrects the 64.184 s offset (found
  during this work, `flyby/bodies.py`).
- **Environment.** Pinned container (`env/Dockerfile`: pykep 3.0.0, numpy 2.5.4, Python 3.14). Commits of
  github.com/bhanneke/solmaps: first run `adfd502`, repair `628eba2`, last stage `0455ea4`.

  Reading flight times: each value holds for a launch on exactly that day. On a poor launch day the cheapest classic flight
  runs up to the 2.5 Hohmann limit (Earth to Saturn on 2026-12-15: 5,521 days, 24.0 km/s; on 2027-07-03: 2,397 days,
  11.7 km/s). Such a flight time is the limit of the search, so compare launch days before quoting a travel time.


### B. Flyby routes

- **Model.** Each route is a sequence of conic arcs around the Sun linked at the flyby planets, with one deep-space manoeuvre
  per leg (pykep MGA-1DSM): departure excess speed 0.5 to 12 km/s, leg flight times up to 2.5 Hohmann times. Planets come from DE440, small bodies from the Horizons states of part A (`flyby/bodies.py`).
- **Sequences.** All orders of up to two flybys of Venus, Earth, Mars and Jupiter, at most one resonant return and no loops,
  kept when a Tisserand-style energy screen puts them within 2 km/s of the direct route, plus the hand-made lists of the two
  earlier searches; at most eight per route (`sequences`).
- **Optimiser.** Per problem a population search (self-adaptive differential evolution) on eight islands connected in a ring,
  then monotonic basin hopping with compass search on the five best routes of each island (pygmo). Three independent starts per
  problem, twelve for two-flyby sequences; the record keeps the best and lists all starts (`solve`).
- **Ends.** Departure from the parking orbit of part A; arrival as in part A, or by aerocapture at Earth and Mars: the ship
  brakes in the atmosphere when its arrival excess speed stays within 6 km/s (Earth) or 7 km/s (Mars) and then raises its
  periapsis with 0.1 km/s; above the limit it first brakes the excess. These limits are solmaps assumptions.
- **Run.** On two machines, 2026-11 to 2026-12, with the commits of github.com/bhanneke/solmaps (`flyby/run_more_mini.sh`,
  `flyby/run_macbook_nights.sh`).

### C. Low-thrust legs

The leg from escape to arrival with zero excess speed. A Sims-Flanagan model (pykep) finds the route from several random
starts; its throttle profile seeds a zero-order-hold model, with thrust constant within each segment and the falling mass
integrated (heyoka), which SLSQP solves for the largest arrival mass; an independent propagation checks the result
(`check_km`). Flight times from 0.5 to 4 Hohmann times, at most 4,000 days (`engine/lowthrust.py`). The four accelerations run in
ascending order; each stronger ship also starts from the weaker ship's feasible leg, since a stronger engine can fly it with
lower throttle (`engine/lt_atlas.py`).

### D. Catalogue screening

Objects move by two-body propagation of their SBDB elements (osculating at the catalogue epoch), hubs come from DE440 and
Horizons. For every day and the 20 flight times the screening solves Lambert's problem (single revolution, prograde; compiled
kernel `engine/fortran/screen_unit`, Izzo's solver) and keeps the cheapest transfer per hub and direction overall and per
calendar year (`engine/screen.py`).

## Quality

### A. Daily transfers

| Check | Result | Script |
| --- | --- | --- |
| JPL Small-Body Mission-Design maps, 10 bodies, launches 2027–2035, 294,875 cells; tests solver and ephemerides at JPL's grid points, independent of the stored file | JPL's solution counts as found when departure lies within 0.03 km/s and arrival within 0.003 km/s: 97.7–99.98% of cells per body. In the remaining cells the arrival speed stays within 0.07 km/s; departure can differ further, because JPL keeps the lowest launch energy | `tests/external/check_mdesign.py` |
| NASA NHATS round trips, 7 trajectories | asteroid arrival and departure speeds within 0.0015 km/s; Earth departure within 0.012 km/s (Earth's centre against the barycentre) | `tests/test_nhats.py` |
| Second Lambert solver (numpy), 3,000 random single-revolution transfers | same velocities within 1e-8 (relative) | `tests/test_vlambert.py` |
| Impossible values (negative or missing speeds, unordered options, a slower option dearer than a faster one), all records | none | `tests/audit_daily.py` |
| The file reproduces itself: 3,000 random options solved again at their stored flight time | largest speed difference 6.7e-6 km/s; revolution count right on all; no flight over 100 years | `tests/audit_self.py` |
| Repair against the first run, 23,567,430 route-days, cheapest option per day | cheaper by more than 0.001 km/s on 13,484,817 and by more than 0.5 km/s on 70,259; largest gain 20.2 km/s (Mercury to Pallas). No route-day lost a solution | `tests/audit_repair.py` |
| Repair, same comparison, route-days that became dearer | 172 by more than 0.001 km/s. On 29 the first run used an arc through the Sun (largest 0.30 km/s, Pallas to Pluto); the other 143 stay at or below 0.08 km/s. Classic flights dearer by more than 0.001 km/s on 29 route-days | `tests/audit_repair.py`, `tests/audit_dearer.py` |
| Against the earlier single-revolution data, which stored 16-bit speeds and had no Sun filter | dearer by more than 0.02 km/s on 846 route-days, classic flights by more than 0.035 km/s on 28 | `tests/audit_daily.py` |
| Routes far below the earlier data's best launch window | 48 routes undercut it by more than 0.3 km/s, many between bodies on nearly the same orbit, others not (Mercury to Apophis, Ceres to Itokawa, Pallas to Patroclus, routes to Neptune). 336 of their cheapest records (flights 1.3–100 years, up to 171 revolutions) match a recomputed solution, and an independent integration (scipy DOP853, Sun only) reaches the target within a median 0.1 km and at most 1,223 km | `tests/audit_cheap_routes.py` |
| Grid resolution: cheapest stored option against a fine scan, 1,000 random route-dates | median 0.000 km/s above the optimum; 90% within 0.013, 95% within 0.027, 99% within 0.093, largest 0.604; 97.1% within 0.05 km/s | `tests/grid_error.py` |
| Ephemeris join: DE440 against the DE441 planet files, 2140–2149 | within 5.1 m at whole days | `tests/audit_join.py` |
| Reproducibility: all 29 routes from Mars through each stage | bit-identical (first run on two machines; repair and last stage repeated from their input) | `engine/daily.py`, `engine/repair_daily.py` |


### B to E (new in 0.2)

| Check | Result | Script |
| --- | --- | --- |
| Completeness of the flyby routes: every route, window, sequence and arrival variant the search defines | none missing; no duplicate keys | release audit 1–2 |
| Consistency: positive finite cost, launch inside its window, arrival = launch + flight time, flybys in order | no violation; costs 0.60–46.88 km/s, median 9.35 | release audit 3 |
| The search's direct route against the best direct transfer of part A in the same window, same flight-time bounds (31,148 route-windows) | the search is cheaper by a median 0.72 km/s (it may add a manoeuvre); dearer by more than 1 km/s on 79 route-windows of 13 routes (see Known limits) | release audit 4 |
| Do flybys pay | the cheapest route uses a flyby in 85.6% of 31,320 route-windows (capture arrivals), saving a median 3.68 km/s over the direct route | release audit 5 |
| Second run of 34 windows (other seeds) | cheaper on 26, dearer on 6, equal on 2; median −0.06 km/s, extremes ±1.12 km/s | release audit 6 |
| 40 random records re-evaluated from their stored decision vectors with the search's own model | largest difference 0.0005 km/s | release audit 8 |
| Low-thrust legs | 4,752 legs per acceleration; every feasible leg has a flight time, a speed change and a propellant share inside (0, 1) | release audit 7 |
| Screening | 1,578,679 objects with records; two rows removed where the object was the hub itself (1 Ceres at the Ceres hub). Cheapest from Earth 3.25 km/s (2026 QQ8), from Mars 1.68 km/s (2022 OL70) | release audit 9 |

The release audits ship as `AUDIT_v0.2.txt`.

## Known limits

### A. Daily transfers

- **Two-body arcs.** Each transfer is a Keplerian arc around the Sun, and the planets pull on a real ship. Six sampled arcs,
  integrated with the Sun and eight planets and no corrections, miss the target by 0.03–0.72 AU and arrive with a velocity
  shifted by 0.65–12.9 km/s (2.9 to 95 years of flight, `tests/audit_nbody.py`). A real flight would need a guided trajectory
  and propellant for it; the data has no budget for that and solmaps has not measured its size. Departure and arrival speeds
  belong to the arc. They give a mapping of relative cost across places and dates, with flights of decades as the most idealised
  part.
- **Very close passes of the Sun.** The data removes arcs inside the Sun's radius and nothing else: 5,148,062 records pass within
  10 solar radii, and the closest stays 0.0047 AU from the Sun's centre. `closest_to_sun_au` lets users set their own limit.
- **Narrow cost valleys.** Near transfer angles of 0° and 180°, and where a solution with another revolution first appears, cost
  can change by kilometres per second within a thousandth of a day (one Earth to Bennu option: 19.08 km/s at −0.01 d, 7.07 at
  its flight time, 19.09 at +0.001 d). Such options need timing to seconds, and 32-bit storage resolves flight times to 0.004
  days at 100 years.
- **Remaining spikes.** After the last stage 2,474 route-days on 207 routes stand more than 0.5 km/s above both neighbours, 119
  of them more than 2 km/s; the largest is 7.79 km/s (1996 FG3 to Pluto). A scan of 20,000 flight times on 50 of them (the 25
  largest, 25 random) closes more than half the spike on 18 and leaves the others. The median gap to that scan is 0.09 km/s, the
  largest 4.05 km/s (`tests/audit_spikes.py`). These days make up 0.01% of all route-days. Check the days around any isolated value.
- **Grid.** Daily departures and a finite list of flight times. The stored cheapest option need not be the true optimum: see the
  grid and spike figures.
- **Interpolated positions.** Flight times end between whole days, where the files interpolate. The median error per small body
  stays at or below 42 m. It grows in close planetary encounters: about 3,100 km for Apophis at its April 2029 Earth
  pass and 290 km for Bennu in 2135 (estimates, `tests/audit_hermite.py`). After 2149 Mercury's interpolated position differs by
  up to 20 km mid-day, Venus's by up to 180 m.
- **Small-body orbits.** The data takes each Horizons solution as given. These solutions carry their own uncertainty, which grows
  over the century for near-Earth asteroids with close encounters; the data does not propagate it.
- **Impulsive burns, no gravity assists** in part A; parts B and C hold flyby routes and low-thrust legs.
- **Prograde transfers only.** Retrograde transfers are always far more expensive between these bodies.
- **Choice of solution.** For each flight time the data keeps the solution with the lowest cost as defined above. Mission-design
  tools often keep the lowest launch energy instead (JPL's maps do).
- **Moons and L1** take their planet's options; the cheapest option for a moon can differ from the cheapest for its planet.


### B to E

- **One search run per window.** The flyby search is not exactly repeatable: its islands exchange candidates as each finishes a
  round, so the same seeds can end at different solutions. Release 0.2 holds one run per window. A second and third run of
  every window are under way; release 0.3 will publish the best of three and the spread between runs. The 34 verification
  windows were chosen because they came out dearer than earlier searches, so their result overstates the typical gain.
- **Departure speed cap.** The search allows departure excess speeds up to 12 km/s. Routes that need a faster departure (from
  Mercury and Venus to the outer planets and the Trojans) replace the missing speed with a dearer manoeuvre: on 79
  route-windows of 13 routes the search's direct route costs more than 1 km/s above part A's best direct transfer (Venus to
  Neptune about 3.1 km/s in every window). For those routes part A gives the cheaper direct option.
- **Aerocapture limits** (6 km/s at Earth, 7 km/s at Mars, 0.1 km/s trim) are solmaps assumptions, not results of entry studies.
- **Two-body arcs between flybys** carry the same limits as part A; flybys are patched conics without the planet's own pull
  during the pass.
- **Low-thrust legs** cover the heliocentric part only, for idealised ships of constant exhaust speed; planet ends, power that
  falls with distance from the Sun and coast constraints are left to the user.
- **The screening ranks objects.** Two-body propagation of osculating elements drifts over decades and ignores encounters; it
  finds candidates, and part A or a full search gives numbers for planning. Single-revolution transfers only.
- **Spacecraft tracks** show Horizons' solution on the fetch date; planned events can change.

## Uses

Intended: comparing places, dates and routes; network analysis over time; strategy studies and games built on travel costs;
teaching. Not intended: mission design without higher-fidelity tools (for example NASA GMAT); anything military.

## Distribution and licence

Zenodo (release 0.2: [10.5281/zenodo.25130062](https://doi.org/10.5281/zenodo.25130062); 0.1: [10.5281/zenodo.24030357](https://doi.org/10.5281/zenodo.24030357)) and Hugging Face (`Deep-Space-Strategy/solmaps-transfers`). Data under CC BY 4.0 and code under MIT
(`LICENSE-DATA.md`, `LICENSE`). JPL ephemerides and small-body data keep NASA/JPL's terms; the release archives the exact
ephemeris files it used (211 MB). Please cite as: Björn Hanneke, solmaps transfer data v0.2 (2026), Zenodo, https://doi.org/10.5281/zenodo.25130062.

## Maintenance

Björn Hanneke maintains the dataset (hanneke@wiwi.uni-frankfurt.de; issues at github.com/bhanneke/solmaps). New versions add
bodies and correct errors; each version keeps its own DOI.

## Sources to cite

- Park, R. S., Folkner, W. M., Williams, J. G., & Boggs, D. H. (2021). The JPL Planetary and Lunar Ephemerides DE440 and
  DE441. The Astronomical Journal, 161(3), 105.
- JPL Horizons system and JPL Small-Body Database, NASA/JPL Solar System Dynamics (ssd.jpl.nasa.gov).
- Izzo, D. (2015). Revisiting Lambert's problem. Celestial Mechanics and Dynamical Astronomy, 121, 1–15 (pykep's solver).
- ESA pykep, version 3.0.0 (github.com/esa/pykep).
- Biscani, F., & Izzo, D. (2020). A parallel global multiobjective framework for optimization: pagmo. Journal of Open
  Source Software, 5(53), 2338 (pygmo, the flyby optimiser).
