# ACR G7: PENSTOCK v1.1, the Plunge restored

Z4's revision record, 1 December 2026. **Commission:** the owner gave Z4 PENSTOCK to revise "until you consider it 'done'
(however many revisions that takes from your creative design perspective/personal opinion as the creator of Penstock)".
**Starting point:** amendment G6-A1 and its proposed v1.1. **Procedure:** amend the brief in the open, rebuild, re-run every check
and control, and add gates that v1.0 must fail.

## What v1.1 is for

The map's idea is that going down is a loud, legible leap. Amendment G6-A1 showed that v1.0's fastest descent was a quiet 22 m
drop off the Crown's north edge into the attackers' own Well Ramp. v1.1's rule (Z4's design choice): **every fast way down ends in
the catch pool**, meaning the Plunge and the Valve Pit, and **the Plunge is the fastest of them**.

## Changes (geometry diff against v1.0, comments removed)

| Piece | What and why |
| --- | --- |
| `WellRamp.Cover` | A deck at yard level over the lower Well Ramp and the Pocket (x 37–56.5). Drops from the Crown edge or the Jib land on it, not at the Well's door. The lower ramp becomes a covered approach with headroom ≥ 2.9 m. |
| `WellRamp.WallN.Covered` | Under the Cover, the deck meets the Yard flush. The first attempt kept the 1 m wall and boxed in 119 samples (traps), which the checks caught. |
| `WellRamp.Cover.Housing` | A 2.6 m valve house on the deck. It breaks a new 78 m hall-to-deck sightline that S6 caught. |
| `WellRamp.Hood` | A louvred hood at +1.1 to +1.6 over x 33.5–37 (headroom 3.3 m). It closes the Jib's shadow over the open trench, where a 6.12 s drop had been found. |
| `ValveWalk.RailN`, `ValveWalk.RailW` | 1.0 m rails became 1.4 m parapets, so the +8 walk can't shortcut into the Pocket. |
| `Spiral.EndWall` | Closes the Spiral top's open end face, which had dropped players onto the defenders' Control stair. |
| Plunge lip (tried, reverted) | Removing the mouth's west rail did nothing: the Riser hatch hole lies west of the mouth. Z4 prefers the vault anyway, since going over a rail into the shaft is a deliberate act. The rail is restored, and it also keeps players coming up the hatch out of the shaft. |

## Checker amendment: capsule clearance (Demonstrated)

A fall or hop must now clear one capsule radius (0.32 m) past the edge, and the drop column must not sit inside a closed solid.
Without this, the graph let a player "fall" through the Spiral's 1.4 m parapet, where a floor chord and a parapet chord disagree by about 2 cm
and the line-of-sight slack is 5 cm. **v1.0 re-judged under the tightened checker gives identical criteria and controls** (`out/v10c`), so the
rule removes only impossible moves.

## New gates (proposed in G6-A1 before v1.1 was built)

| Gate | v1.0 (control) | v1.1 |
| --- | --- | --- |
| D1: from the Crown, the Plunge beats every descent that never lands in it | Plunge 6.14 s; best route never landing in it 4.97 s; margin -1.17 s → **REFUTED** | Plunge 6.14 s; best route never landing in it 8.25 s; margin 2.11 s → **SUPPORTED** |
| D2: the same from the defense spawn | Plunge 4.52 s; best route never landing in it 4.39 s; margin -0.13 s → **REFUTED** | Plunge 4.52 s; best route never landing in it 5.44 s; margin 0.92 s → **SUPPORTED** |

The runners-up in v1.1 (8.25 s and 5.44 s) also land in the Valve Pit, so every fast way down ends in the pool. Scope: the
"best" route is the route search's choice under each exclusion, so it is a model lower bound, not an exhaustive minimum.

## Result

18 of 19 claims are SUPPORTED_IN_SCOPE; M2 (skill route, never built) is UNRESOLVED. All five controls behave as expected. There are no traps
and no voids, and no sightline is over 70 m. S5 is 153/231 = 0.662 (limit 0.667). The changes from v1.0 are: down 4.97 → **6.14 s** (now the Plunge),
defense to the Well 4.39 → 4.52 s (now the Plunge), retake B retake B 20.14 s; up 12.62 s
unchanged; up − down 6.48 s (T3 needs ≥ 5). The art pass is check-neutral (identical JSON). Reported, not gated: 6v6 S5 is 0.668, the same as v1.0's 0.67.

## Response to an outside take: the Penstock Tactical Timing Simulator (shared by the owner)

The simulator is useful and gets the idea right: "the faster route need not be the safer route", and the landing cue is something
defenders can exploit. Three corrections to its inputs, so that it models the map as built:

1. **"Plunge bound 5.0 s" was Z4's labelling error in v1.0** (G6-A1): that figure was the north-edge drop. In v1.1 the Plunge is the
   fastest descent at **6.14 s**, and the Riser is 12.62 s. The gap is 6.5 s and the ratio 2.06:1 (not 2.52:1).
2. **Both bounds run from plant volume to plant volume**, from any sample in one to any sample in the other. They already include the walk out
   of the pool, into the Well, and the approach to the Riser. Its separate "exit → site 1.5 s" and "approach 0.5 s" therefore count part of
   the route twice. The full Well-to-Riser-to-Crown path is modelled (route `rotate_B_to_A`). What remains unverified is the engine.
3. On its "late B retake" preset (20 s left, 0.5 s decision, 2 s setup, 5 s action), v1.1's bounds give a margin of
   +6.4 s via the Plunge and -0.1 s via the Riser. The asymmetry holds; the numbers move.

## M2, the skill route: deliberately unbuilt (Z4 design decision, reversible)

Room the v1.1 gates leave for a running-jump shortcut (computed from `out/v11/runs/3v3-none.json`):

| Where a skill route could go | Room before a gate breaks | Limit |
| --- | --- | --- |
| Attack to the Crown | 0.10 s | T1 (Crown ≥ 3 s slower than the Well) |
| Defense up to the Crown | 0.62 s | T3 (up ≥ 12 s) |
| Any way down | none | D1 (the Plunge is fastest) |
| Attack to the Well | 1.38 s | T1 (≥ 10 s) and T2 (defense lead ≥ 4 s) |

The only legal home is the attack route to the Well, and on its fastest line that means the Tailrace. That corridor is meant to be
a commitment. A speed-gated gap there would be decoration, not a choice. On this map, skill already shows in the vault into the Plunge, the
bare Jib and reading the drops. M2 therefore stays **UNRESOLVED** in the judgment (the frozen claim is not rewritten), now marked
*not built, by decision*. If play shows the map lacks mastery, the place to look is a new route, not a gap in an old one.

## Open

M2 (unbuilt by decision, above); fun and balance in play; an O3DE import; the sound (the splash is still intent). The Plunge's 0.86 s vault
penalty is a model assumption.
