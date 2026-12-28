# The smallest ±30-day travel table

26 December 2026, limits narrowed on 28 December 2026 · 30 bodies, 870 directed pairs, built from the solmaps v0.2 dataset

A ship is ready at one body on day k and has b units of 0.01 km/s to spend. The table gives the earliest day it can arrive at another body, written A(k,b). Day 0 is 1 November 2026, k runs to 27,088 (end of 2100) and b from 0 to 10,000. The ship may wait and may stop at other bodies. A later start never makes the arrival earlier, and a larger allowance never makes it later.

A list of entries, here called a network, holds the whole table. An exact network needs 387,492,240 entries. If every answer may be up to 30 days off, far fewer are enough. The simple method fixes the possible answers in advance, on a grid with steps of 61 days. I calculated how many entries remain when the network may choose any day as an answer.

**Result.** Over all 870 pairs, the smallest network with freely chosen output days needs **between 33,154,503 and 33,224,200 entries**. With answers on the fixed grid it has 50,286,783. The free choice therefore saves between 33.9% and 34.1%. The two limits lie 0.21% apart. For 120 pairs they meet, so the minimum is exact there.

## An example

Two neighbouring allowances have the arrival days 61 and 60. The fixed grid with steps of 61 days answers 91 and 30, which takes two entries. The answer 60 is within 30 days of both, so one entry is enough.

## The rules

An entry (a "proposal" in the code) has a whole-number day i, a whole-number allowance c and an answer v. It applies to every query with ready day k ≤ i and allowance b ≥ c. The network returns the smallest answer that applies. Every reachable query must get an answer within 30 days of the true arrival A(k,b), and unreachable queries must get none.

## When two queries can share an entry

Take two queries with arrivals A₁ and A₂. Let y be the cell with the later of the two days and the smaller of the two allowances.

**They can share an entry exactly when y is reachable and A(y) ≤ min(A₁, A₂) + 60.**

*Proof.* An entry that serves both also applies at y. So y must be reachable, and v ≥ A(y) − 30. The entry also needs v ≤ min(A₁, A₂) + 30. Together this gives the condition. For the other direction, place the entry at y with v = A(y) − 30. Every query it applies to arrives no later than A(y), so the answer is never more than 30 days early there. It serves both queries by the condition. ∎

The limits come from two calculations. The first one gave 32,799,953 to 33,594,310 entries, and the second one narrowed this range.

## First calculation

**Lower limit.** If no two queries of a set can share an entry, the network needs at least one entry per query of the set. The program goes through the days once, from last to first, and collects such a set. Two arrays per allowance decide whether a new query fits: the smallest arrival collected at an equal or smaller allowance, and the arrival in y for collected queries with a larger allowance. The program repeats this in a second order and with days and allowances swapped, and keeps the best of the four sets.

**Upper limit.** The program builds a network. It always takes the entry that covers the most queries still open, and at the end drops entries that became superfluous.

## Second calculation

1. **Shrinking.** An entry is superfluous if another entry serves every query it serves. A query is superfluous if every entry that serves some other query also serves it. A query with a single remaining entry forces this entry. The program repeats these three rules until nothing changes. The three rules leave the minimum unchanged. This settles 31,771,816 entries: some smallest network contains these entries.
2. **Splitting.** The rest splits into 77,496 pieces that share no entry. The program treats each piece on its own.
3. **Lower limit per piece.** The program gives the queries weights such that no entry serves more than weight 1. The sum of the weights is a lower limit. For sparse pieces the solver SCIP then searches further.
4. **Upper limit per piece.** A local search drops the least useful entry, covers a random open query again and raises the weight of open queries. Smaller pieces also use exact search.

## Numbers

| | Entries, all 870 pairs |
|---|---:|
| Exact network | 387,492,240 |
| ±30 days, fixed grid | 50,286,783 |
| ±30 days, free, at most, first calculation | 33,594,310 |
| **±30 days, free, at most** | **33,224,200** |
| **±30 days, free, at least** | **33,154,503** |
| ±30 days, free, at least, first calculation | 32,799,953 |

| Gap between the limits, per pair | First calculation | Second calculation |
|---|---:|---:|
| smallest | 0.02% | 0 (120 pairs) |
| middle | 2.3% | 0.10% |
| largest | 16.9% (Mercury to Mars, about 5,000 entries) | 2.2% (Neptune to Pluto, 1,772 entries) |

For the 20 pairs between Venus, Earth, Mars, Itokawa and Bennu the first calculation gives 13,135 and 13,233, with 16,405 on the fixed grid. At 6 bytes per entry, the free network takes at most 199 MB without an index, against 302 MB.

## Checks

First calculation:

- **Small tables.** In 2,016 random tables, an exhaustive search found the exact minimum. It lay between the limits every time. The simple upper limit was exact in 2,016 tables, the lower limit in 1,995.
- **Every pair in full.** A separate program that shares no code with the others tested all 870 networks on every day and every allowance, 235.7 billion cells, and found no violations. It also compared all collected queries with each other, 722 billion comparisons, and found none that could share an entry.
- **Planted mistakes.** The same program noticed 40 of 40: 20 times a missing entry, 20 times one query too many.
- **Arrival tables.** Two separately written solvers produced the exact networks from the dataset. Their checksums agree for all 870 pairs.

Second calculation:

- **Every pair in full.** The same separate program tested the 870 new networks on every day and every allowance and found no wrong answer.
- **Lower limit.** The weights alone prove at least 33,093,681 entries. Another program checked them on the original problem, without shrinking and splitting. The remaining 60,822 entries rest on steps 1 to 3 above.
- **Second opinion.** Two other solvers, HiGHS and CP-SAT, solved 300 random smaller pieces again whose lower limit rests on SCIP's search. At least one of them confirmed 289. The other 11 stayed undecided after 20 seconds, and no result contradicted SCIP.

## What this does not show

- The exact minimum stays open for 750 pairs. Over all pairs it lies inside the 0.21% range.
- The rules matter. Fractional days and allowances, or a different way of combining entries, can lead to smaller networks.
- The count is about entries. It says nothing about bits, speed or energy, and a table with the same entries does the same job.
- I calculated ±30 days only. ±1, ±7 and ±90 days are open.
- The covering problem behind these limits comes from earlier work. It is a special case of set cover for orthants in three dimensions, which is NP-hard in general (Bringmann, Kisfaludi-Bak, Pilipczuk, van Leeuwen 2019, [On Geometric Set Cover for Orthants](https://doi.org/10.4230/LIPIcs.ESA.2019.26)).

## Files

    code/gap.c       lower limit and simple upper limit
    code/tight2.c    better upper limit, saves memory by storing runs  (tight.c: first version, same results)
    code/verify.c    full check from the definitions
    code/small.py    random small tables with exact minimum, uses check.py
    code/total.py    adds up the logs and compares them with limits_30.csv
    code/best.py     picks the best query set of each pair for the full check
    limits_30.csv    both limits of the first calculation for each of the 870 pairs
    bodies.csv       which number stands for which body
    logs/            outputs of the first calculation

The programs, networks and limits per pair of the second calculation are not in this repository.

    clang -O3 -mcpu=native -o gap code/gap.c;  ./gap 27089 10001 63614 30 9 <network files>
    clang -O3 -mcpu=native -o tight2 code/tight2.c;  ./tight2 27089 10001 63614 30 4 1500 -w <folder> <network files>
    clang++ -std=c++17 -O3 -mcpu=native -x c++ -o verify code/verify.c

    python3 code/total.py

The exact networks (2.3 GB) are the input. This repository does not contain them, so from here you can repeat the small tables and the totals, but not the full run. A network file holds one pair, with three 16-bit integers per entry. The first is the day, the second the allowance and the third the arrival. Days fall, and allowances rise within a day.

`limits_30.csv` and the file names use numbers from 0 to 29 for the bodies. `bodies.csv` lists them.
