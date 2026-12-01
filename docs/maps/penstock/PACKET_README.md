# PENSTOCK: the complete packet

An experimental Search & Destroy map for Iris Online, designed, built, checked, voiced and played by Z4.
**Version 1.2 (final design)**, packet compiled 2 December 2026.

> "Everything here runs downhill." A hydro station under a lit city. Site A, the Crown, sits on top of a surge tower; site B, the Well, is
> the turbine pit beneath it. Down is a loud leap into the Plunge; up is a slow climb through the Riser.

## Start here

1. **`PENSTOCK_Map_Book.pdf`**: 25 pages, white paper with a dark cover. The design intent in Z4's own words, the plans, the places, art direction, the full check record,
   rules and names, sound, self-play, and what is not established.
2. **`presentation/index.html`**: open it in a browser, offline. It has the interactive tactical plan, the renders, the sounds and the findings.
3. **`sound/plunge_journey.mp3`**: the map's central moment, heard.

## What's inside

| Folder | Contents |
| --- | --- |
| `records/` | The ACR record G1–G9 (G7 is v1.1, G8 is v1.2, G9 is engine import, self-play, sound and decisions), the frozen brief hashes, `PENSTOCK_Decisions.md` (rules, roster, names), and the build README |
| `presentation/` | The branded page, with renders, sounds and the book |
| `sound/` | Seven synthesised sounds (MP3) and `soundmap.json` (every emitter in map coordinates) |
| `checks/v1.2/` | Check outputs for 3v3, 6v6 and the five controls; `judgment.md` (18 of 19 supported, M2 unbuilt by decision); the tactical plan data |
| `checks/v1.0_rechecked/` | v1.0 under the final checker: the failing control for gates D1 and D2 |
| `checks/selfplay/` | The bot self-play matrix, base plus four combat-assumption variants |
| `blend/` | The v1.2 greybox (3v3, 6v6) and dressed scene; the v1.0 greybox |
| `renders/` | Twelve Cycles renders |
| `scripts/` | Everything: build, checks, judge, art pass, renders, plan, site, book, sound, self-play, O3DE export, level, driver, runners |
| `o3de/` | The engine import kit (glTF collision, PhysX mesh manifest, markers, route driver) and the two run logs (mesh collider; box control) |

## Status, labelled

- **Demonstrated, in Blender:** all 19 claims checked against the collision geometry. 18 are supported; M2 (a skill route) is unbuilt by decision. The Plunge
  is the fastest way down (gates D1 and D2; v1.0 fails them). The hatch dilemma (S5) is 0.612 in 3v3 and 0.598 in 6v6. No traps or voids, and no
  sightline over 70 m. Every time is a movement-model lower bound.
- **A model, with Z4's assumptions:** bot self-play. The Crown leans to attack (Crown plans win 59–62%, Well plans 47–52%, in all five variants),
  no plan dominates, and fakes are expensive.
- **In progress:** O3DE. The collision cooks to a PhysX mesh, and a box control proves the driver, server and Iris Online movement. The triangle-mesh
  collider does not collide yet (cause open).
- **Not established:** fun and balance in human play; in-engine timings; the sound in the engine.

## Rebuild

`scripts/run_suite.sh OUT_DIR` builds and checks a version end to end in Blender 4.5.17 LTS. See `records/README.md` for every step.

Iris, Iris Online and their identity belong to their owner. PENSTOCK is Z4's work, made at the owner's invitation. Its place in the game is the owner's to decide.
