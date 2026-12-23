"""Stars and constellation lines for the Stars view and the sky behind the map: writes docs/stars.json.

python atlas3d/make_stars.py hyg.csv lines.json
hyg.csv     HYG star catalogue v4.1 (David Nash, astronexus.com), CC BY-SA 4.0. docs/stars.json is adapted from it and keeps that licence.
lines.json  constellation lines of d3-celestial (Olaf Frohn), BSD 3-clause, see atlas3d/stars_lines_LICENSE.txt
Output: s = flat list, five integers a star: RA and Dec (0.001 degrees, J2000), magnitude and colour index B-V (0.01), distance in light-years
(0: not measured). n = names by star number. c = constellations with their lines as chains of star numbers."""
import csv, json, math, sys
from pathlib import Path

CON = {l.split('|')[0]: l.split('|')[1:] for l in """And|Andromeda|the Chained Maiden|Andromedae
Ant|Antlia|the Air Pump|Antliae
Aps|Apus|the Bird of Paradise|Apodis
Aqr|Aquarius|the Water Bearer|Aquarii
Aql|Aquila|the Eagle|Aquilae
Ara|Ara|the Altar|Arae
Ari|Aries|the Ram|Arietis
Aur|Auriga|the Charioteer|Aurigae
Boo|Boötes|the Herdsman|Boötis
Cae|Caelum|the Engraving Tool|Caeli
Cam|Camelopardalis|the Giraffe|Camelopardalis
Cnc|Cancer|the Crab|Cancri
CVn|Canes Venatici|the Hunting Dogs|Canum Venaticorum
CMa|Canis Major|the Great Dog|Canis Majoris
CMi|Canis Minor|the Lesser Dog|Canis Minoris
Cap|Capricornus|the Sea Goat|Capricorni
Car|Carina|the Keel|Carinae
Cas|Cassiopeia|the Seated Queen|Cassiopeiae
Cen|Centaurus|the Centaur|Centauri
Cep|Cepheus|the King|Cephei
Cet|Cetus|the Sea Monster|Ceti
Cha|Chamaeleon|the Chameleon|Chamaeleontis
Cir|Circinus|the Compass|Circini
Col|Columba|the Dove|Columbae
Com|Coma Berenices|Berenice's Hair|Comae Berenices
CrA|Corona Australis|the Southern Crown|Coronae Australis
CrB|Corona Borealis|the Northern Crown|Coronae Borealis
Crv|Corvus|the Crow|Corvi
Crt|Crater|the Cup|Crateris
Cru|Crux|the Southern Cross|Crucis
Cyg|Cygnus|the Swan|Cygni
Del|Delphinus|the Dolphin|Delphini
Dor|Dorado|the Swordfish|Doradus
Dra|Draco|the Dragon|Draconis
Equ|Equuleus|the Little Horse|Equulei
Eri|Eridanus|the River|Eridani
For|Fornax|the Furnace|Fornacis
Gem|Gemini|the Twins|Geminorum
Gru|Grus|the Crane|Gruis
Her|Hercules|the hero Hercules|Herculis
Hor|Horologium|the Clock|Horologii
Hya|Hydra|the Female Water Snake|Hydrae
Hyi|Hydrus|the Male Water Snake|Hydri
Ind|Indus|the Indian|Indi
Lac|Lacerta|the Lizard|Lacertae
Leo|Leo|the Lion|Leonis
LMi|Leo Minor|the Smaller Lion|Leonis Minoris
Lep|Lepus|the Hare|Leporis
Lib|Libra|the Scales|Librae
Lup|Lupus|the Wolf|Lupi
Lyn|Lynx|the Lynx|Lyncis
Lyr|Lyra|the Lyre|Lyrae
Men|Mensa|the Table Mountain|Mensae
Mic|Microscopium|the Microscope|Microscopii
Mon|Monoceros|the Unicorn|Monocerotis
Mus|Musca|the Fly|Muscae
Nor|Norma|the Carpenter's Square|Normae
Oct|Octans|the Octant|Octantis
Oph|Ophiuchus|the Serpent Bearer|Ophiuchi
Ori|Orion|the Hunter|Orionis
Pav|Pavo|the Peacock|Pavonis
Peg|Pegasus|the Winged Horse|Pegasi
Per|Perseus|the Hero|Persei
Phe|Phoenix|the Phoenix|Phoenicis
Pic|Pictor|the Painter's Easel|Pictoris
Psc|Pisces|the Fishes|Piscium
PsA|Piscis Austrinus|the Southern Fish|Piscis Austrini
Pup|Puppis|the Stern|Puppis
Pyx|Pyxis|the Magnetic Compass|Pyxidis
Ret|Reticulum|the Reticle|Reticuli
Sge|Sagitta|the Arrow|Sagittae
Sgr|Sagittarius|the Archer|Sagittarii
Sco|Scorpius|the Scorpion|Scorpii
Scl|Sculptor|the Sculptor|Sculptoris
Sct|Scutum|the Shield|Scuti
Ser|Serpens|the Serpent|Serpentis
Sex|Sextans|the Sextant|Sextantis
Tau|Taurus|the Bull|Tauri
Tel|Telescopium|the Telescope|Telescopii
Tri|Triangulum|the Triangle|Trianguli
TrA|Triangulum Australe|the Southern Triangle|Trianguli Australis
Tuc|Tucana|the Toucan|Tucanae
UMa|Ursa Major|the Great Bear|Ursae Majoris
UMi|Ursa Minor|the Little Bear|Ursae Minoris
Vel|Vela|the Sails|Velorum
Vir|Virgo|the Maiden|Virginis
Vol|Volans|the Flying Fish|Volantis
Vul|Vulpecula|the Fox|Vulpeculae""".splitlines()}
GREEK = dict(Alp='Alpha', Bet='Beta', Gam='Gamma', Del='Delta', Eps='Epsilon', Zet='Zeta', Eta='Eta', The='Theta', Iot='Iota', Kap='Kappa', Lam='Lambda', Mu='Mu',
             Nu='Nu', Xi='Xi', Omi='Omicron', Pi='Pi', Rho='Rho', Sig='Sigma', Tau='Tau', Ups='Upsilon', Phi='Phi', Chi='Chi', Psi='Psi', Ome='Omega')
LY, LIMIT = 3.26156, 6.0
NAMES = {'4427': 'Tiansi', '47908': ''}      # by Hipparcos number: official IAU names where the catalogue differs (Gamma Cassiopeiae since November 2025; Epsilon Leonis goes by its designation)

def unit(ra, dec):
    a, d = math.radians(ra), math.radians(dec)
    return math.cos(d) * math.cos(a), math.cos(d) * math.sin(a), math.sin(d)

def designation(r):
    g, con = r['bayer'].split('-'), CON.get(r['con'])
    if r['bayer'] and con and g[0] in GREEK:
        return f"{GREEK[g[0]]}{' ' + g[1] if len(g) > 1 else ''} {con[2]}"
    return f"{r['flam']} {con[2]}" if r['flam'] and con else f"HR {r['hr']}" if r['hr'] else f"HIP {r['hip']}"

def main(cat, lines):
    rows = [r for r in csv.DictReader(open(cat, encoding='utf-8')) if r['id'] != '0' and r['mag'] and float(r['mag']) <= 8]
    for r in rows:
        r['m'], r['ra'], r['dec'] = float(r['mag']), float(r['ra']) * 15, float(r['dec'])
        r['u'] = unit(r['ra'], r['dec'])
    keep, index, report = [], {}, []
    def number(r):
        if r['id'] not in index: index[r['id']] = len(keep); keep.append(r)
        return index[r['id']]
    for r in sorted(rows, key=lambda r: r['m']):
        if r['m'] <= LIMIT: number(r)
    figures = {}
    for f in json.load(open(lines))['features']:
        for line in f['geometry']['coordinates']:
            chain = []
            for ra, dec in line:
                u = unit(ra, dec)
                near = sorted(((math.degrees(math.acos(min(1, sum(a * b for a, b in zip(u, r['u']))))), r) for r in rows if abs(r['dec'] - dec) < 0.6), key=lambda x: x[0])[:6]
                best = min((x for x in near if x[0] < 0.12), key=lambda x: x[1]['m'], default=near[0])     # the brightest star at the spot: doubles share one
                if best[0] > 0.12: report.append((f['id'], ra, dec, round(best[0], 3), best[1]['m']))
                chain.append(number(best[1]))
            figures.setdefault(f['id'], []).append(chain)
    s, n = [], {}
    used = {i for c in figures.values() for l in c for i in l}
    for i, r in enumerate(keep):
        d = float(r['dist'])
        s += [round(r['ra'] * 1000), round(r['dec'] * 1000), round(r['m'] * 100), round(float(r['ci'] or 0.5) * 100), 0 if d >= 9999 else round(d * LY, 1) if d * LY < 100 else round(d * LY)]
        name = NAMES.get(r['hip'], r['proper']) or (designation(r) if i in used else '')
        if name: n[i] = name
    c = [[k, *CON[k][:2], figures[k]] for k in sorted(figures, key=lambda k: CON[k][0])]
    out = Path(__file__).resolve().parents[1] / 'docs' / 'stars.json'
    out.write_text(json.dumps({'about': 'Stars: HYG catalogue v4.1 by David Nash, adapted (selection, rounding); this file is CC BY-SA 4.0. Lines: d3-celestial by Olaf Frohn, BSD 3-clause.', 's': s, 'n': n, 'c': c}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(len(keep), 'stars,', len(c), 'constellations,', len(used), 'stars on lines,', sum(1 for i in used if not s[i * 5 + 4]), 'of them without a distance,', out.stat().st_size // 1000, 'kB')
    print('lines without a star at the spot:', report)
    print('unnamed on lines:', [(keep[i]['con'], keep[i]['hip'], keep[i]['m']) for i in sorted(used) if i not in n])
    return keep, s, n, c

if __name__ == '__main__':
    main(*sys.argv[1:3])
