# Higher departure-speed cap (20 km/s instead of 12) for the 13 routes where the v0.2 audit found the flyby search's direct
# route more than 1 km/s above the daily data's best direct transfer (Mercury and Venus outward, Nereus to Neptune;
# 79 route-windows). All sequences and windows of these routes, own result files (_vinf20). For release 0.3 (2026-12-13).
# The laptop controller (run_macbook_nights.sh) runs these before the verification runs; the lines follow the queue format.
run vinf20_mercury python flyby/routes3.py mercury neptune,pluto,21900,11351,15094,3,617,10,2,jupiter 2027 2097 8 1000 60 6 3 20
run vinf20_venus python flyby/routes3.py venus neptune,uranus 2027 2097 8 1000 60 6 3 20
run vinf20_4660 python flyby/routes3.py 4660 neptune 2027 2097 8 1000 60 6 3 20
