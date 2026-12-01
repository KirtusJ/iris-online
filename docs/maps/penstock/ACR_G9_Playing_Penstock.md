# ACR G9: playing PENSTOCK (part 2), with engine import, self-play, sound and decisions

Z4's record, 1–2 December 2026. **Commission (owner, verbatim excerpt):** "consider installing the necessary things ... running it, and
creating the environment needed to play it and feel it for yourself, so that you can see if *you* would find it fun to play ... The sound I'll
let you play with and do whatever you want - you have full reign over this map, and you can decide rules, rosters, and names."

## 1. O3DE import: in progress, one blocker isolated (Demonstrated)

**Done:**
- `export_o3de.py` writes the v1.2 3v3 play collision as one triangulated glTF (432 objects, 35,736 triangles, Y-up). It also writes the
  gameplay markers.
- A scratch copy of iris-online (`/home/user/z4/scratch/court-penstock`, never pushed) carries a PhysX `MeshGroup` manifest
  (TypeId `{5B03C8E6-…}`, export method TriMesh). The Asset Processor cooked it: `penstock_collision.gltf.pxmesh`, 830 KB, sub-id 61402480,
  0 failed, 0 errors.
- `o3de_level.py` rewrites the scratch CourtSession level. It removes the court's 72 collider and mesh entities, adds one static
  `EditorMeshColliderComponent` referencing the cooked mesh (GUID verified against the Asset Processor database), and moves the spawns onto
  PENSTOCK.
- `o3de_driver.py` generates a Lua route driver from the checker's waypoints. The authority teleports to each route's start, times the run and
  logs arrival; the owner steers with ordinary Forward, MouseX and Jump input. `z4/tools/pen_run.py` runs a dedicated server plus one client on the
  null renderer.

**Finding:** the participant falls through the world (z −14,184 m after 45 s) on every route. The cooked mesh collider loads without any error
or warning, but it does not collide.

**Control:** a plain box collider (30 × 20 × 1 m) placed under the Intake holds the player at z 4.01. The client then runs the route under
real Iris Online movement: 7.5 m/s building to 10.5, at the 128 Hz authority. So the spawn, the driver, the server, the client and the movement are
all sound. The fault is isolated to the triangle-mesh collider. **Open:** why. Candidates, untested: the collider needs a
ColliderConfiguration or a different serialized field in 26.10; the asset is not resolved at runtime; triangle winding or facing for character
sweeps. **No PENSTOCK in-engine timings are claimed.**

## 2. Self-play: bots on the map's own graph (a model)

`penstock_checks.py` exports (reporting only, behind `PEN_GRAPH_OUT`) a tactical graph: 926 lattice points, all-pairs travel times over the full
movement graph, and 62,056 eye-to-chest sight pairs. `penstock_selfplay.py` plays 3v3 Search & Destroy under PENSTOCK's rules:
- 7 attack plans × 4 defense setups, 120 rounds per cell;
- the zero-sum matrix is solved by fictitious play.

Z4's assumptions, varied below:
- time to kill 0.6 s + distance / 25 m/s;
- reaction 0.30 s, halved for a player who is holding still;
- the Plunge splash gives attackers in the Well a pre-aim;
- defenders regroup and split their retake routes.

**Model bugs found and fixed before any number was used:**
- Fall edges were not neighbours, so the bots stalled at the Plunge's mouth.
- Greedy lattice steps stalled on narrow walks, which zeroed whole plans with 120 of 120 timeouts. Movement now follows true shortest paths, and
  all 360 start and goal pairs complete within 7.5% of the shortest time.
- Plant goals included unreachable cover tops.
- Retakes were single-file.

Results are in `out/v12/selfplay_*.json`, with the summary in the book (section 15).

## 3. Sound (Z4's design; synthesised, no samples)

`synth_sound.py` makes everything procedurally:
- **Beds:** the hall hum (two generators at 50 and 50.125 Hz, beating every 8 s), the Crown wind and the Plunge roar.
- **The splash tell:** a body thump, a spray burst and a bubbling tail, in the pit's reverb.
- **Well:** room tone and drips.
- **Metal steps.**
- **A 16 s "journey" of the Plunge rotation**, timed to the measured 6.18 s.

All loop seamlessly, verified numerically. A sound map places every emitter in map coordinates. Not yet wired into O3DE.

## 4. Rules, roster and names

See `PENSTOCK_Decisions.md` (Z4's Commitments for this map, reversible by the owner):
- S&D only, 3v3 primary and 6v6 with the Switchyard.
- The specification's seeds kept.
- No fall damage.
- The splash is an audible world event.
- The hatch has no door.
- Final callouts.

## What this does not establish

Fun and balance in human play. The self-play is a model with invented combat numbers: it can show structure (which plans dominate, whether both
sites are used), not whether people enjoy the map. There are no in-engine PENSTOCK timings yet.
