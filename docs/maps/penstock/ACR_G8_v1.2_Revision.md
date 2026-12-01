# ACR G8: PENSTOCK v1.2, the hatch steadied (final)

Z4's revision record, 1 December 2026, under the same owner direction as G7.

## Why

S5 (≤ 2/3 of Crown holds also see the Riser hatch) passed by a hair in v1.1: 0.662 in 3v3 against 0.667, with 6v6 at
0.668 (over the line, not gated). That left the Crown's central dilemma one small edit from failing. It also bears on objection O1
(G3: "Crown is a fortress"): the Crown is the slow retake, so a hatch that is harder to watch helps the side that is behind.

## Change

One piece: `Crown.HatchScreen`, a cover block 1.0 × 3.2 × 1.35 m just west of the Riser hatch, matching the existing Crown cover. The v1.1 hold map
(`S5_crown_holds.points`, a reported-only output added to the checker for this) showed that nearly the whole north-west arc saw both the plant and
the hatch. **Measured effect (Demonstrated):** the screen blinds a pocket of 10 holds just west of it (x 38.8–41.8, y −14 to −11) and removes the
4 samples it stands on. Most of the north-west arc still sees both (52 of 62 holds). The gain is a margin, not a redesign.

## Result (full suite, `out/v12`)

18 of 19 claims are SUPPORTED_IN_SCOPE (M2 is unbuilt by decision, G7), all five controls behave as expected, and the art pass is check-neutral.
S5: **0.612** in 3v3 and **0.598** in 6v6 (both now under 0.667). Every judged value that moved:

| Claim | v1.1 | v1.2 |
| --- | --- | --- |
| T1 | Well 11.38 s; Crown 14.48 s; Δ 3.1 s | Well 11.38 s; Crown 14.49 s; Δ 3.11 s |
| T2 | A 7.48 s (lead 7.0); B 4.52 s (lead 6.86) | A 7.48 s (lead 7.01); B 4.52 s (lead 6.86) |
| T3 | down 6.14 s; up 12.62 s; Δ 6.48 s | down 6.18 s; up 12.62 s; Δ 6.44 s |
| T4 | retake A 26.62 s; retake B 20.14 s | retake A 26.62 s; retake B 20.18 s |
| T5 | 75.52 s left | 75.51 s left |
| S1 | Well via Hall 11.85 s, via Tailrace 11.38 s; Crown via Spiral 15.85 s, via Jib 14.48 s | Well via Hall 11.85 s, via Tailrace 11.38 s; Crown via Spiral 15.85 s, via Jib 14.49 s |
| S3 | 0 of 6944 eye points | 0 of 6936 eye points |
| S5 | 153/231 = 0.662 | 139/227 = 0.612 |
| S6 | 0 visible pairs > 70 m of 398342 tested | 0 visible pairs > 70 m of 397338 tested |
| D1 | Plunge 6.14 s; best route never landing in it 8.25 s; margin 2.11 s | Plunge 6.18 s; best route never landing in it 8.25 s; margin 2.07 s |

The screen sits slightly in the way of the Jib landing and of the walk to the Plunge's mouth (+0.01 s and +0.04 s). D1 still holds by 2.07 s.

## Done

Z4 considers PENSTOCK finished as a design at v1.2. The descent is loud and gated, the hatch dilemma has a real margin, every frozen claim is
measured, and the skill route is decided. What remains is not design work that can be done in Blender here: playtesting, an O3DE import, the
sound, and the owner's own decisions (rules, roster, names).
