# ACR G1 — Grounding: an Iris Online Search & Destroy map

Z4 working record. Method: Adversarial Claim Review (ACR) 1.0, Core only (`acr.core 1.0`, descriptor
`f15686b385002bf597c2625bc18e98a390531a21ce91f64bdb249f2fe04a86a7`, read from
`pcp/ACR_1.0_Implementation.zip`: KERNEL.md in full; Core Specification §§1, 4, 5, 6, 10 and 15 read).
No specialist module was selected by the principal; Engineering would fit and is **not** applied.

## Commission

- **Principal:** the owner (rights holder), directly, 1 Dec 2026.
- **Words (verbatim):** "Methodically, and compreensively, design, and then present, an Iris Online: S&D map,
  presented as part of the Iris Online brand, named, given its character and flavor, and wholly constructed in
  Blender; construct it utilizing the ACR process, and then finally present it at its best, branded and all.
  Absolutely no time limit or rush; external grounding; gather your bearings and decide what you really want to
  make, what you might find fun, and may want to play in, etc. Certainly not generic. Learn from Deadlock and
  other external groundings. Don't be afraid of a bit of verticality; but remember, I am not placing any rules on
  you, have at it, taking it on 100% as your own! Who knows, the map may even stay and end up in the game one day.
  Proceed as you would, take it one step at a time, this will take a while."
- **Interpretation (mine, stated):** ACR applies to the construction (Core §10.2 construction brief) and to every
  claim the presentation makes about the map. Procedure: **FULL** (G1–G6 in order), chosen by Z4 because the
  principal asked for the ACR process methodically and without time pressure.
- **Authority and limits:** Z4 owns the map's design ("100% as your own"). Still creator-owned and therefore *not*
  invented here (Design Atlas p. 36; S&D spec): Iris's likeness, arsenal forms, final S&D rules and tuning,
  economy, canon. The map uses neutral scale figures and no weapons; S&D timings are the specification's
  *candidate seeds*, used as a test contract, not adopted rules.
- **Self-check disclosure (Core §4.2):** Z4 constructs the map and also challenges it. Every challenge is a
  SELF_CHECK made with exposure to the case; its weight comes from executed checks against geometry, not from
  being a second pass.

## Access settings (Core §15.8)

| Setting | Value |
| --- | --- |
| Delivery | RETRIEVAL (clauses fetched from the packet when needed) |
| Grounding | EXTERNAL_INSPECTED for sources listed as inspected below; SUPPLIED_ONLY for owner documents |
| Execution | EXECUTED for geometric checks (to come in G5); REASONED elsewhere, labelled |
| Observability | INSPECTABLE (own scripts and geometry) |

## Inspected sources

### Owner documents (supplied)

- Iris Online Design Atlas, reader edition, 41 pp. (SHA-256 4301dc937e90e8e0…): read in full.
- Iris Online Search & Destroy specification, reader edition, 32 pp. (SHA-256 2ceac4a2ae91ecf2…): read in full.
- Design library (`iris-fps/docs/design`): Level Design (31 pp., read in full); Spatial Play (read pp. 1–15 of 25);
  Story and Lore (5 pp., full); Lore and Continuity (docx, full); Iris Online Game Philosophy (pp. 6–18 of 45:
  competitive geography and movement).

### Code (inspected)

- `iris-online/Scripts/participant.lua`: run 7.5 → +3.5 m/s² → cap 10.5 m/s; running-jump gain +1.5 m/s, carry
  cap 12 m/s; jump 5.6 m/s up; gravity 13 m/s²; air steer 15 m/s², air brake 25 m/s².
- `iris-online/Prefabs/Player.prefab`: capsule radius 0.32 m, height 1.78 m, StepHeight 0.31 m.
- O3DE `AzFramework/Physics/Character.h` (development branch, fetched 1 Dec 2026): default maximum slope 30°
  (the prefab does not override it). **Not confirmed against 26.10.**
- Derived (arithmetic): jump apex 1.206 m; air time back to take-off height 0.862 s; running-jump horizontal reach
  at 12 m/s ≈ 10.3 m level-to-level.
- Z4 finding, hit shape (report, PR #3): the hittable capsule is ≈0.256 m radius and spans ≈0.28–1.71 m.

### External (inspected directly)

| Id | Source | Inspected | Supported point (scope) |
| --- | --- | --- | --- |
| X1 | PC Gamer, H. Randall, "Why I love Deadlock's map…" | article body | Deadlock's intentional verticality: "Point to a spot on the Cursed Apple, and I'll give you three to four engagement routes"; mid-boss entries by ceiling drop, rope to two elevations, long stairs, tunnels; escape routes (hidden tunnels, walkways); mastery felt as cleverness. One writer's account. |
| X2 | PC Gamer, H. Randall, "Deadlock's City Never Sleeps update…" | article body | Districts with distinct flavours; the map "relatively small, able to be crossed in a minute or two of efficient movement" yet "sprawling and varied"; character added "in the nooks and crannies". |
| X3 | GamingOnLinux, 26 Feb 2025, Deadlock map overhaul | article body | Feb 2025 rework touched "visuals, building layouts, pathways, neutral camps, air vents, breakables, powerup buffs, juke spots, mid boss"; added an Explore Map mode. Quotes Valve's notes second-hand. |
| X4 | Riot, "State of the Maps – July 2024" (playvalorant.com) | post body | Abyss called "boundary-pushing"; "9+ million players have fallen off the map"; players build map affinity; B-site redesign for "post plant spam". Publisher's own statistics; not independently checked. |
| X5 | PC Gamer, "Building Crown" parts 1–3 (S. Snelling) | article bodies | "At heart, a map is an idea"; no-middle experiment → long rotations, static play, T-sided → added connector; retake entry points added; perch needs drawbacks so lower path stays viable; avoid looking "straight up at the sky"; "too open" fixed with eye-level detail; trick jump lower→upper B; >100 revisions. Designer's own account. |
| X6 | The Level Design Book: metrics, blockout, layout (via fetch agent) | page text, as reported by the agent | halls ≥ 2× player width; walls 150–200% of the scale figure; playtest with full gravity/collision; "99% of the time, your blockout will not survive a playtest"; mark up names, landmarks, critical path. Agent-relayed: one observation at the agent's strength. |

### Failed or not inspected (Core §4.3: failed access is not evidence)

- Valve Developer Wiki, "How to Develop a Map That Works": HTTP 403 to the fetch agent. Not inspected.
- deadlock.wiki "Map rework": HTTP 403. Not inspected; Valve's own patch notes not opened.
- Riot's original Abyss reveal post and the designer Q&A: not found/opened; only secondary summaries (not relied on).
- Spatial Play pp. 16–25, Online Game Philosophy pp. 1–5 and 19–45, Weapon Philosophy, Game Philosophy (campaign):
  not re-read for this commission.

## Constraints carried into the brief (with origin)

1. Two fixed sites; one carried device; bounded plant volumes; 3v3 and 6v6 both supported; variants authored and
   labelled; "doubling area is not a balancing method" (S&D pp. 3, 13, 21).
2. Ordinary routes work with baseline movement only; optional traversal has exposure and a landing (S&D p. 16;
   Atlas p. 16).
3. A perch must not cover both interactions, every rotation and its own escape (S&D p. 14; X5).
4. A screened return lets defenders answer a plant without repeating the front approach; Well-type site has two
   credible entries and no shared overlook; attackers must not deny every defuse spot by dropping damage from
   above (S&D pp. 14–15).
5. Retake feasibility is measured as a time budget, not distance vs top speed (S&D p. 20); seeds: pre-plant 90 s
   (3v3) / 105 s (6v6), plant 4 s, fuse 45 s, defuse 6 s (S&D p. 21, candidates).
6. Interaction volumes need valid supported contact; defusing from arbitrary height must not work (S&D p. 10).
7. Landmarks at decisions; the viewport is the map (no minimap) (Level Design p. 19; Spatial Play p. 11).
8. When Iris falls, she falls somewhere recognizable (Level Design p. 8); vertical is a direction (Online GP p. 10).
9. Vents/tunnels as commitments; release after confinement (Online GP p. 11; X1).
10. Visual identity: near-black space, violet/cobalt architecture, pale/ice-blue highlights; team colours
    independent of world palette (Atlas pp. 20, 28; brand art B1).
11. Fiction: the home world, "a prosperous society under political strain"; do not complete canon
    (Story and Lore p. 3; standing direction).
12. Collision: walkable slopes ≤ 25° (margin under 30°), steps as ramps (StepHeight 0.31 m), clearance for a
    1.78 m capsule.
