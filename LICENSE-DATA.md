# Data and documentation licence

The solmaps code is released under the MIT licence (see `LICENSE`).

The solmaps datasets and documentation are released under the
[Creative Commons Attribution 4.0 International licence (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/):
the resource atlas (`atlas/atlas_dataset.json`), the transfer data (`data/daily`, Parquet in the release), the computed route results (`flyby/*.json`,
`network/*.json`, `surrogate/*.json`), the documentation pages in `site/` and the built pages in `docs/`.

Please cite: Björn Hanneke, solmaps: the open engine of Deep Space Strategy, a temporal transfer graph of the solar system, https://github.com/bhanneke/deep-space-strategy.

The surfaces of the planets, the Sun, Saturn's rings, Eris, Haumea and Makemake in `docs/surfaces/` come from Solar System Scope
(https://www.solarsystemscope.com/textures/, CC BY 4.0, scaled down). The other surfaces come from USGS Astrogeology maps of NASA
missions (public domain); `atlas3d/surfaces_fill.py` fills areas no spacecraft has photographed.

`docs/stars.json` holds stars from the HYG catalogue v4.1 by David Nash (https://www.astronexus.com/hyg/964), selected and rounded by
`atlas3d/make_stars.py`. This file is released under CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/), the licence of the
catalogue. Its constellation lines come from d3-celestial by Olaf Frohn (BSD 3-clause, `atlas3d/stars_lines_LICENSE.txt`).

Third-party data keep their own terms: JPL ephemerides and Small-Body Database elements (NASA/JPL),
and the sources cited per entry in the atlas.
