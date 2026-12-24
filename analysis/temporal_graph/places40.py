"""All 40 places of the solmaps engine as the base of the journey problem (24 December 2026).

The analysis so far used 14 places (steps123.py: the paper's 12 sites, Earth-Moon L1, and the Moon as a stop).
The engine holds daily flights between 30 bodies; nine moons and Earth-Moon L1 use their planet's flights.
Here each of the 40 places is an origin, a destination and a possible stop. Same flights, same search limit
(2.5 Hohmann times of the pair), same three stages of fuel places.
Use: utility_graph.load_problem(root, wait_days, base=places40).
"""
import json, pathlib
import steps123 as s                                  # puts the repository root on the path
from engine.conventions import HELIO, PLACES, MOONS, NAMES, helio

ROOT = pathlib.Path(__file__).resolve().parents[2]
STEP, jd_of, STAGES = s.STEP, s.jd_of, s.STAGES
SITES = list(HELIO)                                   # bodies with flights of their own
NODES = list(PLACES)                                  # every place of the journey graph
ENDS = NODES                                          # each one an origin and a destination


def _orbit_sizes():
    """semi-major axes in au: the 12 sites keep the values the analysis has used; the others come from the engine's files"""
    small = json.load(open(ROOT / 'engine' / 'small_bodies.json'))['bodies']
    atlas = {b['id']: b for b in json.load(open(ROOT / 'atlas' / 'atlas_dataset.json'))['bodies']}
    a = dict(s.A_AU)
    for b in HELIO:
        if b not in a:
            a[b] = float(small[b]['a_au']) if b in small else float(atlas[b]['orbit']['semi_major_axis_au'])
    return a


A_AU = _orbit_sizes()


def load(root, drop_at_limit=False):
    return s.load(root, drop_at_limit, sites=SITES, nodes=NODES, a_au=A_AU)
