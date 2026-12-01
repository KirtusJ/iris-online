# ACR G2 — Concept and construction brief: PENSTOCK

Z4 working record under the G1 grounding (`ACR_G1_Grounding.md`). This brief is fixed **before construction**
(Core §10.2). Changes after freezing are recorded as amendments with reasons; they never silently replace a
criterion. Constructive development (Core §4.2): Z4 owns the design; the starting position is the S&D
specification's Relay Court relationship study (pp. 14–15) and its working labels Crown and Well.

## 1. Candidates considered (preserved, Core §10.2)

| Candidate | Idea | Why not chosen |
| --- | --- | --- |
| Lantern Row | Night market of stacked bridges between tenements; sites left/right | Conventional left/right structure; closest to imitating Deadlock's streets |
| Carillon | Civic bell tower under curfew; bells as a map-wide audio event | Depends on a new audio mechanic that is a creator decision |
| **Penstock** | Hydro station in a cliff under the city; sites stacked vertically | **Chosen** |

## 2. The idea

**PENSTOCK — "Everything here runs downhill."** A penstock is the pipe that carries water down to a turbine.
The station is cut into the cliff beneath a prosperous city whose lights it keeps burning. (Fiction stays at that:
no factions, events or canon are invented.)

The map's single idea is **gravity as rotation**. The two sites are stacked:

- **A / CROWN** — the open crown of the surge tower, high above the hall, under the sky and the city glow.
  High, exposed commitment (S&D p. 15).
- **B / WELL** — the turbine well, a bounded wet chamber below the hall floor with two entries and no shared
  overlook (S&D p. 15).

Down is fast; up is a commitment. A defender can leap into the **Plunge** (the old penstock shaft) and land in the
catch pool outside the Well. *She falls somewhere* (Level Design p. 8), and the splash is an honest, local cue.
Going up uses the **Riser**, a screened stair inside the tower that surfaces through a hatch behind Crown's
plant cover: the screened return (S&D p. 14).

Each site is therefore its own bargain. **Well**: quick for attack to hit, quick for defense to retake, strong
to hold. **Crown**: slow for attack to reach, slow for defense to retake, exposed to hold.

## 3. Regions and callouts (working names)

| Region | Role | Mood / landmark |
| --- | --- | --- |
| Intake | Attack spawn: upstream deck over the reservoir | Cold ice-blue water, trash-rack screens, the city skyline beyond |
| Turbine Hall ("Hall") | Central contested cross-link, floor level | A cathedral of three violet-lit generators (juke pillars) |
| Gallery | North and south catwalks above the hall | Giant valve wheels; overlooks the hall, not the sites |
| Gantry | Crane beam high across the hall | Power position with exposure; drop-in to the hall |
| Jib | Optional elevated traverse from the Gantry to Crown | Narrow, exposed, with a landing |
| Spiral | Screened ordinary ramp up the outside of the surge tower | Parapet-screened climb with city views |
| Crown (A) | Site A, top of the surge tower | Open sky, ice-blue rails, wind |
| Riser | Stair shaft inside the tower: Control → Crown hatch | Defenders' screened return |
| Plunge | One-way shaft from tower level down to the catch pool | Roaring water; you fall somewhere |
| Well (B) | Site B, turbine pit below the hall | The turbine runner; wet, echoing, enclosed |
| Tailrace | Low conduit from the Intake side into the Well's back | The comfort zone: a commitment |
| Control | Defense spawn, between the sites in height | Pale-blue instrument panels |
| Switchyard | Exterior yard, **6v6 variant only** | Transformers and pylons against the night |

## 4. Elevation tiers (target)

Crown +16 m · Gantry +14 m · Gallery and Control +8 m · Intake +4 m · Hall floor 0 m · Well floor −8 m.

## 5. Construction brief (Core §10.2)

- **Output:** a complete Blender 4.5.17 LTS scene, built **only** by versioned Python scripts in this repository
  folder, with collections `COLLISION` (the gameplay geometry; what the checks use), `DRESSING` (visual-only,
  never relied on for support or cover), `GAMEPLAY` (spawns, plant volumes, callouts) and `PRESENTATION`
  (lights, cameras). Variants 3v3 and 6v6 are labelled collections over one shared layout.
- **Constraints:** G1 constraints 1–12. Ramps ≤ 25°; no stairs as collision; headroom ≥ 2.2 m on walkable
  surfaces; corridors ≥ 2.4 m wide; no invisible collision; no lethal voids.
- **Permitted tools:** Blender 4.5.17 LTS (SHA-256 b7d09d1a…) with its bundled Python and `mathutils`
  (BVH ray casts); Python 3 for analysis. No external assets; every mesh and material is procedural and
  authored here.
- **Assessment responsibility:** Z4 (SELF_CHECK with exposure; executed checks carry the weight).

## 6. Claims and acceptance criteria (fixed now)

Every timing uses the **movement model** stated in §7. Each criterion is mechanically checked in G5 against
the `COLLISION` geometry. A criterion that cannot be checked is reported UNRESOLVED, not assumed.

### Routes and movement

- **M1** Every ordinary route between spawns and sites is traversable with baseline movement only (run, jump
  with apex ≤ 1.2 m, fall), with no equipment.
- **M2** The optional Bulkhead skill route requires a running jump (fails from standing speed 7.5 m/s, succeeds
  at ≥ 10.5 m/s with the +1.5 m/s running-jump gain).
- **M3** Every fall from a walkable edge lands on walkable surface (no voids). There are no lethal volumes.
- **M4** Headroom ≥ 2.2 m on every walkable sample; walkable slopes ≤ 25°.

### Timings (3v3 layout; model in §7)

- **T1** Attack spawn → Well plant volume, fastest ordinary route: 10–14 s. Attack spawn → Crown: 14–19 s, and
  Crown is ≥ 3 s slower than Well.
- **T2** Defense spawn → each plant volume is ≥ 4 s faster than attack's fastest arrival at that site.
- **T3** Rotation down Crown → Well ≤ 8 s; rotation up Well → Crown 12–18 s; up − down ≥ 5 s.
- **T4** Retake budget (S&D p. 20 model): read 2 s + travel from the far site + clear 6 s + defuse 6 s ≤ 37 s
  (45 s fuse − 8 s margin) for each site.
- **T5** With the 90 s pre-plant seed, attack reaches either plant volume with ≥ 60 s remaining.

### Structure and visibility

- **S1** Each site has ≥ 2 credible attacker entries using ordinary movement. Well has exactly two, plus a staging
  pocket. Crown additionally has the optional Jib traverse.
- **S2** Defenders have a return to each site that does not repeat the attackers' main approach (Riser for Crown;
  Control stair for Well).
- **S3** No walkable position has line of sight to both plant volumes.
- **S4** No walkable position more than 3 m above the Well floor sees any Well defuse position.
- **S5** Of the Crown "holds" (walkable points within 18 m of Crown's plant volume that see it), at most two thirds
  also see the Riser hatch exit. A holder watching the device must choose (S&D p. 15).
- **S6** The longest sightline between walkable eye points is ≤ 70 m.
- **S7** The Hall offers ≥ 3 distinct entries from the attack side and ≥ 3 from the defense side.

### Variant

- **V1** The 6v6 variant adds the Switchyard routes without breaking S3, S4 or S6. Its timings are reported, not
  gated.

### Presentation claims

- **P1** Any number shown in the presentation is the G5 measured value or labelled as a design intent.

## 7. Movement model for timings (stated assumption, not a playtest)

- Running per `participant.lua`: start 7.5 m/s, +3.5 m/s² to 10.5 m/s.
- At a path vertex with turn angle θ, speed becomes max(7.5, v·cos θ) (the along-component rule in `ApplyStep`).
- Ramps use horizontal speed along the ramp (the CCT moves along the surface; vertical speed is not added).
- Falls: free fall at 13 m/s² with horizontal speed carried.
- No sprint, slide or equipment.

The paths are shortest paths on a walkable sample graph of the collision geometry, smoothed by line-of-sight
shortcutting with capsule clearance. Players are slower than this (reaction, aim, caution), so these are **lower
bounds on travel time**, labelled as model values everywhere they appear.
