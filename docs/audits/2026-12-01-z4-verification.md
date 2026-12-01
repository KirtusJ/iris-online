# Iris and Iris Online — independent verification

**Z4, 1 December 2026.** A worker report for the directors. It reproduces the builds and the recorded runtime evidence independently, attacks the verifiers, audits the Arena specimen (iris-online PR #2) and consolidates the documentation findings. It does not change a creative decision. Where an Assumption is needed to proceed, it is stated and reversible.

Repositories at review start: iris-fps `3affdc6`, iris-online `ba8f488` (both `master`). Changes proposed: iris-fps PR #1 and iris-online PR #3, branch `claude/compassionate-bell-67568r`.

## Summary

- **Both games build and their CI checks pass** from the pinned O3DE 26.10 SDK on Linux. **Gameplay runs live without rendering**: the Spillway PhysX probe, the full 18-milestone Weir expedition, and CourtSession with a dedicated server and two clients (join and disconnect, 128 Hz clock, both seat handoffs, and the coast and maneuver trials under the hardened verifier) all pass. Rendering is impossible in this container (O3DE's Vulkan RHI asserts under Mesa's software driver), so no pixel or frame-time claim is made.
- **The motion verifier had residual false acceptances.** An observer track could stall, run at the wrong speed or jump between two samples and pass, because the observer/authority path error was printed but never bounded; the same mutation applied to the owner was rejected. The branch adds an interpolation-based criterion (RMS ≤ 0.65 m, peak ≤ 1.2 m, latency excluded) and a 24 m/s sample-speed ceiling. Real logs sit far inside the limits; they remain uncalibrated against Windows clients.
- **Movement-law coverage had two gaps.** A gravity change passed both campaign verifiers; the CourtSession movement law (`ApplyStep`) had no automated test. Both are closed; every movement number in the Online README is now checked, and mutations of each law are rejected.
- **The Arena specimen holds under 17 adversarial probes** (no defects; sanitizers clean). Nine probes record integration obligations or open rules. Arena and the match-ending ultimate interact concretely (count bounds tied to wins required, unbounded draws, same-tick settlement); the options are laid out, none selected.
- **The 281 ms and 295 ms opening frames remain unexplained.** The vsync explanation is excluded by the timeline; the failures are consistent with the tail of one distribution straddling the 250 ms gate, and in one session both clients stalled together. The driver now records when long frames occur.
- **Six documentation findings from the earlier reviews are resolved; nine remain open**, including the TDM pages that predate Arena, the networking volume's self-contradiction, the absent continuity register, and the unretrievable lore source.
- **128 Hz is kept in three senses:** the configured 7.8125 ms step (enforced), measured throughput of 127.8–128.3 Hz from zero to six participants, idle or all moving and firing (about 33 server frames/s running up to five steps each), and heavier combat on separate machines (not measured). Per-step latency is a fourth sense: at the default 30 Hz server cap (`sv_DedicatedMaxRate`), steps complete 17 ms late on median and up to 45 ms late; raising the cap on the command line to 128 or 256 cuts that to 4.7 or 2.5 ms for 1.5–2× the CPU. Server CPU stayed at 6–9 % of one core throughout.
- **Experiment (opt-in, Z4's design choice): the authority applies each input's own steps under a 128 Hz step credit.** Owner corrections fall from 14–20 per lane to 0 in every trial, the 15 % / 150 ms trial that the baseline rejected passes, and a speed-hack control is held to legitimate speed.
- **On a perfect network the owner is routinely corrected backward (consequential for feel).** The owner predicts each input's steps at once, while the server allocates 128 Hz steps to inputs differently for about 40 % of inputs. The owner is corrected 19–20 times per trial and its camera is pulled back 6–30 cm a few times in the first 0.8 s of a run; its position also updates only at the 30 Hz input rate. Options are listed; none chosen.
- **Simulated impairment:** movement and the damage specimen pass at 2 % / 50 ± 15 ms and 5 % / 100 ± 30 ms. At 15 % / 150 ± 50 ms and 30 % / 250 ± 80 ms the verifier rejects visible corrections and a 1.75 m owner snap. At 60 FPS, even without impairment, the gated owner figure (0.44 m against a 0.65 m gate) is mostly a constant ~50 ms onset offset; a reported-only shifted residual now separates the two.
- **A first authoritative damage interaction works live** with placeholder values: the server resolved exactly the two expected hits from two accepted shots, applied each once, and all three processes agreed. The ray cannot hit the bottom ≈0.28 m, the top ≈7 cm or the outer ≈6 cm of a visible player, because scene queries hit the character controller's internal actor (scaled 0.8 by default); that and every damage rule remain open.

## Evidence classes used throughout

| Class | Meaning in this report |
| --- | --- |
| **Demonstrated** | Run in this session; the command, input and output are recorded here. |
| **Reported** | Recorded in the repositories or release archives; checksums verified where given, not re-executed. |
| **Commitment** | A settled design decision (owner direction or the design library). |
| **Assumption** | Chosen by an implementation or specimen without a settled rule, or chosen by Z4 to proceed. Reversible. |
| **Open** | Unresolved; needs a decision or evidence that is not available. |

## Build and runtime reproduction

Environment: cloud container, Linux x86-64, 4 cores, 15 GB RAM, no GPU. O3DE 26.10 Linux SDK from the `.deb` pinned in CI (SHA-256 `51c51d8c…` verified), registered at `/opt/O3DE/26.10`. Xvfb with the openbox window manager; Lua 5.4; GCC 13.3.

| Step | iris-fps (`3affdc6`) | iris-online (`ba8f488`) |
| --- | --- | --- |
| `tools/play.py --prepare` (CMake, launcher build, AssetProcessorBatch) | Demonstrated: `O3DE.GameLauncher`; 2,892 assets, 0 failed | Demonstrated: `IrisSession` gem (client, server, unified), both launchers; 2,918 assets, 0 failed |
| CI checks (`check_layout.py`, `--cache linux`, Lua tests, verifier unit tests) | Demonstrated: pass | Demonstrated: pass |
| CI on the review branches | iris-fps#1 green | iris-online#3 green |

**Rendering is unavailable here.** With Mesa's software Vulkan (lavapipe, llvmpipe 25.2) the launcher aborts on the graphics queue thread: O3DE's Vulkan RHI supplies its own host-allocation callbacks, the driver frees through them, and O3DE's allocator asserts in `HpAllocator::tree_free` (backtrace recorded). This is an engine/driver incompatibility, not an Iris defect; the SDK exposes no switch for the callbacks. Every runtime result below uses the null renderer: scripts, PhysX and networking run; nothing is drawn, so no frame-time, visibility-in-pixels or presentation claim is made.

**Environment artefact found on the way.** Under bare Xvfb without a window manager, O3DE's XCB input logs a `_NET_ACTIVE_WINDOW` warning every frame (about one million lines, 92 MB, in three minutes). The *Findings* volume already shows that synchronous log writes cause multi-hundred-millisecond stalls; any Linux CI that later measures timing should run a window manager. With openbox the warning disappears.

**A test-project pitfall.** `air_scene.py prepare` copies tracked files only. Asset processing in that copy without first configuring the project (`tools/play.py --prepare`, as the README says) silently omits gem assets, because the active-gem lists are written by CMake into the build directory. The symptom is a missing primitive mesh and a character controller that never answers. Following the README avoids it.

### Live results (null renderer)

| Run | Result |
| --- | --- |
| Weir, shipped project, 45 s | Demonstrated: level loads, `walk.lua` and `weir.lua` run, 0 script errors |
| Spillway airborne probe (`air_scene.py prepare` + `check`), six PhysX jumps | Demonstrated: passes in 14 s; launch/lateral/vertical velocities within 0.04 m/s of the kinematic stand-in |
| Weir expedition route (`--expedition`, 18 milestones) | Demonstrated: `WEIR_ROUTE_COMPLETE` in 17 s, 0 errors; empty racks at spawn, railgun stops at the deck (z 2.400) and at 45.000 m, recovery rejects a second press, all 13 suit regions hit by PhysX rays on the rack, worn and after reset, mid-air relay pulse, both restarts |
| CourtSession `--check` | Demonstrated: both clients own a player and see the other; disconnect reaches server and survivor |
| CourtSession `--clock-check --rejoin-check` | Demonstrated: 768 steps in 5.987 s idle (128.28 Hz) and 1,024 in 7.991 s with two players (128.15 Hz); about 33 server frames/s, up to 4 steps per frame; both seats replaced at their exact spawn with a continuous clock through tick 6,272 |
| CourtSession coast trial (`--motion-check --clock-check`), hardened verifier | Demonstrated: passes. Running jump 7.50 → 8.84 → 10.37 m/s; heavy lines agree on server, owner and observer; jump apexes 1.229–1.233 m in every view; west 12.233 m forward; observer/authority 0.037–0.053 m RMS; 127.8–128.1 Hz; server CPU at most 0.10 s per wall second |
| CourtSession maneuver trial (airborne brake and fresh steer) | Demonstrated: passes. West brakes in flight, 6.759 m forward (Windows record 7.037 m); east steers on a fresh press, 1.580 m (Windows 1.632 m); observer/authority 0.017 and 0.080 m RMS (0.042 and 0.213 m peak); owner/authority 0.279 and 0.270 m RMS; final positions agree exactly |

## Movement verifiers under adversarial controls

The historical false acceptance (stationary traces) is addressed in source by `029bc9d` and stays addressed: its regression tests pass (Demonstrated). The question here is residual false acceptance.

### CourtSession `check_motion` (tools/session.py)

Thirteen controls built from rows of the shipped synthetic fixture, each row individually valid, combined so the overall claim is false. Before the change in this branch:

| Control | Result before | After |
| --- | --- | --- |
| Observer: spawn → one midpoint sample → endpoint | **accepted** (112 m/s between samples) | rejected: implausible speed |
| Observer replays the path 2–3× faster than authority | **accepted** (observer RMS 3.7 m printed, never bounded) | rejected: observed path budget |
| Observer pauses 0.5 s then resumes (the same mutation is rejected for the owner) | **accepted** (3.6 m RMS, 4.7 m peak) | rejected, matching the owner |
| Observer freezes 0.15 s, then catches up smoothly | accepted (0.555 m RMS, 1.33 m peak) | rejected by the peak bound |
| Authority (west lane) single-midpoint jump | **accepted** | rejected: implausible speed |
| Observer copied from the owner (same lane); all three views one recording; copy delayed 120 ms | accepted | **still accepted** — a provenance limit, now recorded as a test |
| Same near-jump on the 0.83 m east coast lane | accepted | accepted, correctly: it is an ordinary 8 m/s step; the lane is too short to discriminate path shape |
| East observer fabricated from the west owner | rejected | rejected |
| Duplicated client log; server/client logs from different runs; client logs swapped; observer thinned to 150 ms | rejected | rejected |
| Heavy-line records identical by construction; self-reported frame rate | accepted | accepted — equality and self-report are what these lines claim |

**Observer acceptance criterion.** The same timing mutation (a 0.5 s pause, or 0.7× speed) was rejected for the owner and accepted for the observer on `master`, because the observer/authority RMS was printed without a threshold. The criterion now in this branch separates two things that were previously conflated:

- *Delivery latency* is excluded from path agreement: each track is aligned at its own 25 cm onset in its own process clock. These logs carry no shared clock, so latency cannot be measured here and needs its own qualification.
- *Path agreement* is bounded by what snapshot interpolation can produce: corner rounding of about |Δv|·T/4 (7 cm for the jump impulse at 50 ms) plus playback-rate drift after onset. Synthetic interpolation cases (±5 % drift, 150 ms constant delay, 2 cm jitter) stay within 0.30 m RMS and 0.58 m peak; invalid observer paths reach at least 1.9 m RMS and 3.3 m peak. The limits are **RMS ≤ 0.65 m** (sustained disagreement) and **peak ≤ 1.2 m** (0.1 s of travel at the 12 m/s cap). The peak bound is not redundant: a 0.15 s freeze with smooth catch-up stays at 0.555 m RMS, under the RMS budget and the speed ceiling, but reaches 1.33 m peak.
- A *speed ceiling* of 24 m/s between consecutive samples (twice the carry cap) rejects single-midpoint jumps.

**First real-log values (Demonstrated, Linux coast and maneuver trials):** observer/authority 0.017–0.080 m RMS and 0.042–0.213 m peak across four lane runs; owner/authority 0.069–0.279 m RMS and 0.188–0.633 m peak. These clients ran with the null renderer at about 5,000 frames per second, so interpolation was far gentler than on Windows at 24–60 FPS. **The limits remain Assumptions until the Windows motion audit is rerun on this branch.**

### Campaign airborne check (tools/air_scene.py) and controller test

An engine-free stand-in (`tools/air_scene_sim.lua`) runs the shipped `walk.lua` with the shipped probe appended on a kinematic floor and feeds the real checker; it passes (Demonstrated; not PhysX). Twelve plausible regressions of `walk.lua`, each confirmed to apply:

| Mutation | controller.test | air_scene check |
| --- | --- | --- |
| Air steering follows the camera while a key is held | reject | reject |
| Camera turn rotates velocity (the pre-fix law) | reject | reject |
| Releasing keys in flight zeroes velocity | reject | reject |
| Brake has no effect | reject | reject |
| Brake 10× stronger | pass | reject |
| Steer at ¼ authority | reject | reject |
| Ground speed 5 → 5.5 m/s | reject | pass |
| Ground speed 5 → 6 m/s | reject | reject |
| **Gravity 13 → 9.81 m/s²** | **pass → reject** | pass |
| Jump 5.6 → 4.0 m/s | pass → reject | reject |
| Diagonal input not normalised | reject | pass |
| Landing keeps air velocity | reject | reject |

Gravity was the one regression neither verifier saw; the controller test now asserts the exact launch speed and per-tick gravity (both repositories, files kept identical).

### CourtSession movement law (Participant:ApplyStep)

No CI step exercised the law the server runs at every 1/128 s step and the owner replays. `tools/court_step.test` now checks, on a kinematic floor, every movement number the Online README states (Demonstrated): first step 7.5 m/s; +3.5 m/s² to 10.5; running jump +1.5 to 12; gravity 13 m/s²; air steer 15 m/s² and brake 25 m/s²; look-away coasting; no speed banked against a wall; no running gain from a standing start; steer heading held under camera turns; steer reset on landing. Seven mutations of the law (gravity, steer/brake rates, wall banking, the running-jump guard, camera-driven air heading, repeated jumps, the landing steer reset) were each rejected. Raising the 12 m/s carry cap is an *equivalent* mutant: ground speed caps at 10.5, so a jump reaches at most 12 and the cap never binds in reachable states.

## Arena round-reset specimen (iris-online PR #2)

Audited at PR head `1c96be8`, blob `cf61278…` (hash matches the PR body). The PR's own claims reproduce: 212 assertions pass with GCC 13.3, `-Wall -Wextra -Wpedantic -Werror -O2`, and under AddressSanitizer and UndefinedBehaviorSanitizer (Demonstrated).

Seventeen further probes compile against the PR's exact source with its `main` renamed (`tools/audit/arena_adversarial.cpp` in this branch; sanitizers clean, no unexpected result). **No defect was found in what the specimen claims.** Observed behaviour, grouped as requested:

| Area | Observed (Demonstrated) | Standing |
| --- | --- | --- |
| Authority | Input is accepted for any participant id from any caller; sequence numbers are caller-supplied, and one input with sequence UINT64_MAX freezes that participant's inputs for the round. | Integration obligation (connection binding is listed in the PR). Sequences must come from the server's own input stream; O3DE assigns its own input ids and can substitute an older input on loss. |
| Lifecycle | A non-contiguous tick (1 → 1000) is accepted; tick 0 is rejected. Round end, `prepareNext` and the next `start` can all occur within one authoritative tick. Departure before the first start aborts; departure after a decided round aborts and keeps the recorded score. | "No next-round action in this step" is a caller convention, not enforced. Preparation period and aborted-match settlement are open rules. CourtClock steps are contiguous; the specimen would not detect a skipped step. |
| State isolation | In 3v3, every dirtied player and world field is restored by `prepareNext`; slot ids and the match score survive. Held fire is cleared on the step that ends a round. | Holds. Per-player state is rebuilt wholesale, which is correct for a round but leaves nowhere for a cross-round history. |
| Stale events | Eliminations during Prepared, from the previous epoch, or after RoundEnded are ignored; a triplicated elimination scores once. | Holds. Duplicate rejection relies on the alive flag; eliminations carry no source, weapon or event id. |
| Settlement | Same-tick mutual elimination is a draw; a trade 1/128 s apart is a win and the second death is discarded. 200 consecutive mutual draws leave the match live and scoreless. | Trade windows, projectiles in flight and a draw terminal rule are open; unbounded rounds are consistent with the settled "no forced time limit". |

Settled direction is preserved as such: Arena replaces TDM; 1v1, 2v2, 3v3; no forced round time limit; separate solo and premade pools; server authority. One life per round, draw settlement, wins required, departure and forfeit, and preparation remain specimen Assumptions.

### Arena and the match-ending ultimate

Both commitments stand: Arena (1v1, 2v2, 3v3, round-based, no forced round time limit) and a rare accomplishment that can legitimately conclude a match. The specimen's *assumptions* (one life per round, wins required, draws score nothing, abort on departure) are what make the interaction concrete. Nothing below selects a rule.

**Counting bounds under the specimen assumptions** (n = team size, W = wins required, D = drawn rounds):

| Persistence of the qualifying history | Most eliminations one player can make | Consequence for a count threshold K |
| --- | --- | --- |
| Resets each round | n per round (1 in 1v1) | K ≤ n. In 1v1 any K ≥ 2 is unattainable; K = 1 is every round win. |
| Persists across the match, draws excluded | 1v1: W. 2v2/3v3: n·W + (n−1)·(W−1) | K and W are coupled: the ultimate's threshold depends on an open Arena rule. |
| Persists across the match, draws counted | unbounded (D is unbounded with no time limit) | K becomes reachable by repeated mutual eliminations: a farming and collusion path. |

**Settlement interactions to resolve** (each observed in the specimen's current behaviour):
- The qualifying elimination can be the same event that ends the round and the match. The Online philosophy already asks for a precedence rule between ordinary victory and the ultimate; Arena makes the coincidence routine, not rare.
- A same-tick mutual elimination is a draw, and both players can qualify in that tick. A trade 1/128 s apart is instead a win and the later death is discarded. Any qualification counting eliminations inherits that ordering.
- The specimen discards all per-player state at `prepareNext` and its eliminations carry no attribution (no source, weapon or event id). A cross-round history needs attributed, idempotent events that deliberately survive the reset, and a rule for what an aborted match does to a pending or completed qualification.

**Incentive questions** (for the owner's review, not decisions):
- If the ultimate ends the match in the activator's favour, a trailing player may play for the count instead of rounds; if it never overrides the score, in 1v1 it may add nothing to winning.
- Counting draws rewards trading; excluding them makes the ultimate depend on W.
- In 2v2 and 3v3, a count rewards taking the final elimination of a round, which in this lifecycle is also the round-ending event.

Possible directions to study, none selected: a qualification defined by quality rather than count (the campaign's separate histories transfer naturally to round boundaries); an Arena-specific threshold expressed in terms of W; or a declared exclusion of Arena from the ultimate. The Online philosophy's own check (page 26) applies: test each candidate at the smallest supported population, across the round boundary, under the selected persistence rule.

## Opening-frame anomalies (281 ms, 295 ms)

**Demonstrated / reported facts**
- The take identifiers are Unix times. All opening-frame records were made after commit `2cc1693` (28 Nov 04:06 −0700), which moved `vsync_interval=0` to launch so the FPS cap would not rebuild the swapchain. The *Findings* volume's 230.5 ms swapchain frame is therefore not a sufficient explanation for any recorded value.
- Recorded longest opening frames (ms), one PC: render-ready sessions 33.3/49.4, **228.4/248.1**, 46.4/60.0, 61.7/38.8 (28 Nov 04:17–04:20); rack trial 118.1/46.9; failed rack trial west **280.9**; failed stride control east **295**. The gate is 250 ms.
- 228 and 248 passed by less than 22 ms. The failures are consistent with the upper tail of one spread straddling the gate; these few records cannot show whether all four share a cause.
- In render-ready session 2 both clients recorded >200 ms in one session, which is consistent with a machine-wide stall rather than one renderer (Inference).
- No archive contains raw session logs; `COURT_OPENING_FRAME` records only the magnitude, not when it occurred. The opening window (0.5 s after activation to the first jump at 7.75 s) contains the pacing `exec` at 2 s, the first shots from 2.35 s and the rack collect at 3.25 s.

**Not possible here**: rendering is unavailable in this container (see runtime section), so frame times cannot be reproduced.

**Instrumentation in this branch**: the driver records the three longest opening frames with the time each ended, and when pacing was applied (`COURT_OPENING_WORST`, `COURT_DRIVER_EVENT`); the 250 ms gate is unchanged. The lines were produced in the Linux coast run (values of at most 9 ms there mean nothing about rendering, which was null). The next Windows runs can place each long frame against the driver's actions. The two failures stay open findings, not discarded outliers.

## Questions raised by the external surface review

The review read only the two READMEs and the root trees (its own stated limitation). Its points are treated as questions; each answer says what evidence supports it.

**Two speed profiles (5 m/s local; 7.5–12 m/s CourtSession).** Documented, not drift. `walk.lua` (Spillway, Weir, Crosscourt) runs at 5 m/s with 10 m/s² air steer and 18 m/s² air brake; `participant.lua` (CourtSession) starts at 7.5 m/s, accelerates 3.5 m/s² to 10.5, carries up to 12 after a running jump, and uses 15 m/s² steer and 25 m/s² brake. Both use 5.6 m/s jumps and 13 m/s² gravity (Demonstrated by `controller.test` and `court_step.test`).

| Law | Speed | Air stop time | Air stop distance |
| --- | --- | --- | --- |
| Local, 18 m/s² | 4 / 5 / 6 m/s | 0.22 / 0.28 / 0.33 s | 0.44 / 0.69 / 1.00 m (README recorded medians 0.44 / 0.66 / 0.99 m) |
| CourtSession, 25 m/s² | 7.5 / 10.5 / 12 m/s | 0.30 / 0.42 / 0.48 s | 1.13 / 2.21 / 2.88 m |

The recorded Crosscourt stops agree with the local law, so they are sound for that controller (Reported, consistent with Derived). They do not transfer: braking from 12 m/s in CourtSession takes 2.88 m, 4.15× the 5 m/s figure, not the v² ratio, because the deceleration also differs. Every stop above completes within one flat-ground flight (0.86 s). Maximum-speed traversal, braking, steering and obstacle contact in the court need the live controller; the kinematic law test cannot speak to collision.

**Lua in the authoritative loop.** Lua already runs the authoritative and predicted movement (`Participant:OnCourtStep`, `ApplyStep`). See the runtime section for the measured server cost; the language is not diagnosed as a bottleneck without that measurement.

**128 Hz.** Kept distinct: configured step 7.8125 ms (enforced by `CourtClock`); measured throughput 128.15–128.28 Hz (Demonstrated, Linux, two players, no combat); execution cadence about 33 server frames/s, each running up to 4 steps back to back; loaded combat capacity not measured (no damage, projectiles, lag compensation, or populations above two).

**Duplication.** Shared files have diverged in ways that look intentional per product (`walk.lua` adds SwapEnd; `irisbody.lua` became a library in Online; product-specific input events). One shared asset has diverged without a record of which copy is canonical: `torsoblock.gltf` (Online torso's forward extent moved 8 cm aft). `controller.test` is kept identical deliberately. This argues for a recorded list of shared files and their intended relationship, not an immediate monorepo or shared-Gem migration.

**Friction for agent iteration.** Demonstrated costs on this 4-core container: an iris-fps test project from `air_scene.py prepare` builds and processes in about 6 minutes once the engine's shared assets exist; a Lua change in an existing project reprocesses one asset. The kinematic tests (`controller.test`, `court_step.test`, `air_scene_sim.lua`, the verifier unit tests) run in under a second and now gate the parts that previously needed a live session. The Windows PhysX include-directory workaround applies to the portable Windows SDK only.

## Documentation and continuity register

The current eight-volume library (identical in both repositories) is a later edition than the one the 27 November Design Review fingerprinted: no current PDF matches any S1–S7 digest, and *Findings and Worked Examples* is new. Findings are checked against the current text.

### Resolved — keep resolved

| Item | Source of the finding | Current state (Demonstrated by text search or rendering) |
| --- | --- | --- |
| Bernie-specific authored-assistance rule | Design Review §04.1 | Neutral wording in Spatial Play p.18 and Weapon Philosophy p.20. |
| "Two independent audits" | Design Review §04.2 | Online Game Philosophy p.37 now cites the volume's own adverse checks [I6, I9]. |
| Two-charge example incomplete | Design Review §04.3 | Level Design p.5 states "onward costs one more, no refill"; diagram labels both edges. |
| Hades / Tight Deadline layout collision | Design Review §04.4 | Spatial Play p.4 rendered: no overlap. |
| Legacy story and brand residue (Joe, Hillary, Harambe, Melania Coins, aviators, 2056, temples, Gavel, Filibuster) | Brand Transition Advisory pp.17–21 | Absent from all eight volumes and from both repositories' code and config. |
| Superseded engine language (Bevy, wgpu, Rust for the games) | Brand Transition Advisory p.17 | Absent. |

### Open — consolidated

| # | Issue | Evidence | Kind |
| --- | --- | --- | --- |
| D1 | Mode lineup predates Arena. TDM appears in Online Game Philosophy pp.5–8 and 30–31 (affiliation, the four modes, geography, mode balance) and O3DE and Networking p.16 (team-colour signal). | Owner decision 30 Nov: Arena replaces TDM; Arena is not to be reverted. | Mark the TDM pages superseded with the date; keep them as history. |
| D2 | Networking volume contradicts itself: p.19 "No gate has yet been executed", p.25 "No engine build, 128 Hz benchmark, playable network specimen…", against p.21's standing note and the repository's CourtSession evidence. | Text. | Date the feasibility pages as written before implementation; add a dated evidence table (Design Review's second precision item, still partly open). |
| D3 | Game Philosophy p.14: "A successful trial establishes a readable interaction" is unqualified. | Text. | Design Review's first precision item; still open. |
| D4 | No shared continuity register. None of the afrequent watch, Tune Warfare, the Prephysical hypotheses, the Iris 3–4K exclusion, the retained *Joe Biden: Apocalypse* mode, Arena, solo/premade separation, first-class dedicated servers or identified bots appears in any volume. | Text search. | Create one short register (decision, source, date, product, status). The debrief of 30 Nov is currently the only written record of several. |
| D5 | Lore source *The Book of Derek and Iris*, `books.md` lines 32–37 (Story and Lore p.3), cannot be retrieved. | Searched: every path in the full history of the seven session repositories; text of their last 400 commits; GitHub code search across the owner's accessible repositories. No match. | Unresolved source access and version. The search does not show the work does not exist; it needs a retrievable copy and revision. |
| D6 | Inspiration lists differ: the library names Half-Life, DOOM, Ratchet & Clank, Geometry Dash (and Dark Souls, Going Commando, Jump King, Getting Over It, Dead Space); the 30 Nov debrief names Source-engine movement and *I Wanna Be The Boshy*. | Text. | Reconcile in the register; not a conflict to settle here. |
| D7 | Layout-check output names only Spillway. Weir, the shipped level, is checked for deck joins, placeholders, body rig, suit hitboxes and bindings, not the full mesh/collider match. | `tools/check_layout.py`. | Report Weir coverage in the output; extend coverage if wanted. |
| D8 | Exact-name overlaps: Steam *IRIS* (Snake Shadow Studio) and GALA's 2010 *Iris Online* service. | Brand Transition Advisory p.16 (not rechecked here). | Release question, outside design. |
| D9 | *Findings and Worked Examples* has no recorded fingerprint and is not in either review's source register. | Hashes. | Add the current edition's digests to the next review's register. |

## Authoritative damage interaction (specimen)

Added after the report's first revision, as the next runtime evidence. **Placeholders, not decisions:** health 100, 25 per hit, clamped at 0; nothing happens at 0; no lag compensation (the server uses current authoritative positions); no client prediction of hits; every client receives every participant's health.

**What the server does.** On each accepted heavy-line shot it traces the nearest surface along the ray, now including another participant's capsule, and skips the shooter's own capsule (the eye is inside it). A hit is applied once, in the step that accepted the shot, attributed to that shot's serial, and replicated (`Health`, `HitsTaken`, `HitsLanded`, `LastHitShot`).

**Engine-free (Demonstrated).** `tools/court_shot.test` checks one hit per accepted shot, attribution, recovery, cover in front of the target, the shooter's own capsule, the clamp and unarmed presses; six mutations of those rules are each rejected. The `--damage-check` verifier's unit tests reject duplicated, unaccepted, misattributed and disagreeing hit records.

**Live, Linux, server and two null-renderer clients (Demonstrated).** West aims at east's chest through ordinary look input and presses three times; east fires at the floor as a control. The server resolved exactly two hits, from west's two accepted shots (serials 1 and 2, 124 steps apart, matching the 0.95 s between the accepted presses; the press inside recovery produced no shot). East ended at 50; east's two floor shots landed nothing. Server, owner and observer recorded identical line endpoints and identical final health and counters.

**What the heavy line can hit (Demonstrated; consequential for hit design).** The line stops 0.256 m from the target's axis although the prefab declares a 0.32 m radius. The compiled player spawnable does carry 0.32 m and 1.78 m; the difference is the PhysX character controller's internal kinematic actor, which scene queries hit and which O3DE scales by `m_scaleCoefficient` (default 0.8, `PhysXCharacters/API/CharacterController.h`): 0.32 × 0.8 = 0.256. A probe run aimed at four heights of a stationary target:

| Aim height above the base | Result | Line end |
| --- | --- | --- |
| 0.90 m (chest) | hit | 0.256 m from the axis |
| 1.70 m (head top) | hit | z 1.705 m, 0.039 m from the axis: the top of the cap |
| 1.55 m (upper body) | hit | 0.233 m from the axis, as a 0.256 m cap centred near 1.45 m predicts |
| 0.10 m (feet) | **miss** | passes through and ends on the floor at x 2.28 m |

Fitting these, the shot-detectable shape is a capsule of radius ≈0.256 m spanning ≈0.28–1.71 m, while the movement capsule and the visible model (checked by `check_layout.py` to fit the 0.32 m × 1.78 m capsule) span 0–1.78 m. Shots at the lower legs (below ≈0.28 m), the top ≈7 cm of the head and the outer ≈6 cm of the silhouette pass through a visible player. Options for the owner and directors, none selected: dedicated hit shapes on a query layer (as Weir's regional suit hitboxes already are), a scale coefficient of 1.0 (PhysX recommends below 1 for controller stability), or an analytic test against the movement capsule. Settle this before lag compensation. Information policy for replicated health is open.

### Server at intended populations (Demonstrated, idle participants)

Dedicated server from the damage build; 0 to 6 clients joining one at a time (Arena 3v3 is six), each `-rhi=null` capped at 30 FPS and idle; 15 s per population; server CPU from `/proc`.

| Participants | Completed steps/s | Server frames/s | Most steps in one frame | Longest server frame | Server CPU (share of one core; per step) |
| --- | --- | --- | --- | --- | --- |
| 0 | 128.08 | 32.7 | 5 | 41.0 ms | 6.0 %; 469 µs |
| 1 | 127.95 | 33.1 | 5 | 32.2 ms | 8.9 %; 693 µs |
| 2 | 127.99 | 32.9 | 5 | 37.4 ms | 8.0 %; 625 µs |
| 3 | 127.97 | 32.8 | 5 | 34.3 ms | 7.5 %; 583 µs |
| 4 | 127.88 | 33.0 | 5 | 42.8 ms | 7.5 %; 583 µs |
| 5 | 128.00 | 32.6 | 5 | 39.1 ms | 7.7 %; 599 µs |
| 6 | 128.22 | 32.7 | 5 | 39.9 ms | 7.9 %; 620 µs |

**Six active participants (Demonstrated).** A scratch project (never pushed) appended a load driver to every owner: arm, run in a circle at about 90°/s, jump every 1.3 s and fire every 0.55 s at the nearest other participant's chest through ordinary input; the rack limit was lifted there so all six could arm. Over a 29 s window with all six active: 127.99 completed steps/s, 32.7 server frames/s, at most 5 steps per frame, longest server frame 40.4 ms, server CPU 8.3 % of one core (651 µs per step), and 79 hits resolved (every participant both landed and took hits; 0 script errors). Under this load the server's cost stayed within the idle range.

Throughput holds at 128 Hz through six participants, and server CPU is dominated by fixed overhead: the difference between 0 and 6 idle participants is inside the run-to-run noise (about ±1 % of a core), so per-participant cost is below this method's resolution. **Not established:** heavier combat than one heavy line per participant every 0.55 s; fair spawning beyond two (CourtSession has two spawn points, so participants three to six shared them); separate machines; and per-step latency — steps still run up to five at a time in server frames of up to about 43 ms, so a step completes up to about 40 ms after its nominal time even while throughput is exact.

### Per-step latency and the dedicated server's frame cap (Demonstrated)

**What limits the server to ~33 frames/s.** Backtraces of the idle server show its main thread asleep in `usleep(27000)`, called from `libCrySystem` inside the launcher's main loop. 27 ms is 0.9 × 1/30 s. This is CrySystem's dedicated-server limiter (`CSystem::SleepIfNeeded`), which reads `sv_DedicatedMaxRate`, default 30.

**Pitfall (Demonstrated):** the cap accepts the setting only from the command line (`+sv_DedicatedMaxRate=128`). Set through `--console-command-file` or `--regset=/O3DE/Autoexec/ConsoleCommands/...`, the value is echoed in the log but the server stays at 32.6–33.2 frames/s; setting 10 that way changes nothing either. `sys_MaxFPS` does not affect the dedicated server.

**Step lateness.** `COURT_STEPLAG` is a new record under the existing `iris_traceClock` setting. Every 128 steps it logs the minimum, median, 95th percentile and maximum of each step's completion time minus its ideal time (k × 7.8125 ms). Steps cannot run early, so the session's minimum is the zero point; the window minimum drifted by 0.2 ms over a run.

Six active participants (load driver; 30 s window after 10 s warm-up; 40 six-player windows each):

| Server rate cap | Server frames/s | Most steps in one frame | Median step lateness | Worst 95th percentile | Worst step | Server CPU (per step) | Hits resolved in 29 s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 30 (default) | 32.7 | 6 | 17.0 ms | 31.1 ms | 45.1 ms | 8.5 % (661 µs) | 67 |
| 128 | 138.0 | 2 | 4.7 ms | 9.7 ms | 15.2 ms | 12.6 % (982 µs) | 139 |
| 256 | 281.3 | 1 | 2.5 ms | 5.9 ms | 14.6 ms | 17.1 % (1,333 µs) | 141 |

Throughput is exactly 128 Hz in all three. The default cap therefore meets the configured step and the throughput, but each step completes 17 ms late on median and up to 45 ms late. With the cap at 128 or 256, lateness falls by a factor of 3.5–7 for 1.5–2× the server CPU.

**Hit registration depends on the cap (Demonstrated with a scripted aimer; meaning for players Open).** A controlled trial used a scratch-only server log of every accepted shot. It ran six active participants, the caps interleaved (30, 128, 256) over three rounds, with a 30 s window after 10 s of warm-up. Every participant fires every 0.55 s at its own view of the nearest opponent's chest; there is no lag compensation.

| Server rate cap | Accepted shots per run | Hits per run | Hit rate |
| --- | --- | --- | --- |
| 30 (default) | 326, 328, 326 | 69, 67, 72 | 21.2 %, 20.4 %, 22.1 % |
| 128 | 327, 327, 326 | 164, 124, 106 | 50.2 %, 37.9 %, 32.5 % |
| 256 | 326, 327, 327 | 116, 114, 171 | 35.6 %, 34.9 %, 52.3 % |

- Shot counts are identical across caps, so the difference is in what the shots hit.
- At the default cap the same aim lands about a fifth of the time, and consistently so. With the cap raised it lands about a third to a half of the time, with a spread between runs that is not yet explained.
- This is consistent with server state that is 12–15 ms fresher on median. It is not a measurement of human aim: the aimer is a script, and with lag compensation (still unbuilt) the dependence would change.
- **Open:** the run-to-run spread at the higher caps, and the result with lag compensation in place.

**Movement agreement by cap (Demonstrated; two runs per cap, so modest evidence).** Coast trial, clients at 60 FPS, no impairment. The server cap was passed on the command line through a scratch-only hook in `session.py`. Measured server frames/s were 32.9–33.1, 144.4–144.7 and 275.5–276.5.

| Server rate cap | Owner corrections per lane | Owner residual after best shift, west | Observer residual after best shift, west / east |
| --- | --- | --- | --- |
| 30 (default) | 16–20 | 0.139, 0.177 m | 0.052, 0.066 / 0.029, 0.036 m |
| 128 | 14–16 | 0.152, 0.132 m | 0.039, 0.037 / 0.020, 0.019 m |
| 256 | 14–20 | 0.132, 0.117 m | 0.022, 0.036 / 0.021, 0.022 m |

- **Observers follow the server more closely when the cap is raised:** about a third to a half less residual error.
- **The owner does not change.** Corrections stay at 14–20 per lane and the onset offset at +12 to +48 ms. This fits the mechanism described under *Owner prediction on a perfect network*: corrections come from how steps are allocated to inputs, not from server timing.
- All six runs pass the unchanged verifier.

**Not established:** the same measurement on Windows and on server hardware; and what rate a deployed server should use. That last one is a product decision weighing CPU per server against latency; this branch changes no server configuration.

### Impaired network (Demonstrated, loopback with simulated impairment)

**Method.** O3DE's UDP layer already simulates loss, latency and variance per connection (`AzNetworking::ConnectionQuality`). Three test-only console settings, `iris_netLossPercent`, `iris_netLatencyMs` and `iris_netVarianceMs` (all 0 by default, which leaves connections untouched), apply one quality to every multiplayer connection of a process; `session.py --impair LOSS LATENCY VARIANCE` sets them on the server and both clients, so each direction carries the impairment (a round trip carries it twice). Each process logs `COURT_IMPAIRMENT` once. This is not `netem`: it is the engine's own simulation on loopback, and it does not reorder beyond what variance produces.

| Trial (loss, latency ± variance) | Clients | Result | Owner/authority RMS (after best shift) | Observer/authority RMS |
| --- | --- | --- | --- | --- |
| none (baseline) | ~5,000 FPS | pass | 0.069–0.237 m | 0.017–0.080 m |
| 2 %, 50 ± 15 ms | ~5,000 FPS | coast pass; damage pass (2 hits, all agree) | 0.060–0.143 m | 0.062–0.067 m |
| 5 %, 100 ± 30 ms | ~5,000 FPS | coast pass; damage pass (2 hits, all agree) | 0.060–0.180 m | 0.026–0.097 m |
| 15 %, 150 ± 50 ms | ~5,000 FPS | **rejected**: east kept correcting after rest | 0.063 m (east) | 0.085–0.176 m |
| 30 %, 250 ± 80 ms (run 1) | ~5,000 FPS | **failed to join**: one client never received its player in 100 s; the server had spawned it | — | — |
| 30 %, 250 ± 80 ms (run 2) | ~5,000 FPS | joined; **rejected**: west owner snapped 1.75 m in 50 ms (34.9 m/s) | — | — |
| none | 60 FPS | pass | 0.440 / 0.062 m (0.159 / 0.062 m) | 0.122 / 0.033 m |
| 0 %, 150 ± 50 ms | 60 FPS | pass (1 correction after rest, limit is 1) | 0.204 / 0.057 m (0.140 / 0.056 m) | 0.192 / 0.047 m |
| 15 %, no latency | 60 FPS | pass | 0.389 / 0.133 m (0.178 / 0.092 m) | 0.124 / 0.034 m |
| 2 %, 50 ± 15 ms | 60 FPS | pass | 0.515 / 0.111 m (0.139 / 0.086 m) | 0.098 / 0.072 m |
| 15 %, 150 ± 50 ms | 60 FPS | **rejected**: west 3 corrections after rest | 0.422 m (west) | 0.190 m (west) |

Pairs are west / east. The 30 % join failure did not reproduce on the second run, so it is one observation, not a threshold.

**What the trials show.**

- **Moderate and severe impairment are tolerated** by movement and by the damage specimen: the same two hits from the same accepted shots, applied once, with all processes agreeing.
- **The verifier rejects the heavy levels for reasons a player would see.** At 30 % loss the owner visibly snapped 1.75 m. At 15 % loss with 150 ± 50 ms, owners still received corrections after landing and releasing every control. Those trials are rejected; nothing was loosened.
- **Correction lag versus genuine desync is unresolved.** The "after rest" count starts at the driver's last input. With a round trip of at least 300 ms, corrections for inputs sent just before rest arrive after it. The logged input IDs (350, 355 and 358 after rest, 345 just before) cannot separate late corrections from genuine post-rest desync at one-second log resolution. **Open:** whether the post-rest rule should count corrections by input ID rather than by arrival.
- **Hash-only mismatches appear under impairment.** "The hash mismatched, but no differences were found" occurs 0–1 times per client without impairment, and up to 8 times at 15 % loss with 150 ± 50 ms. **Open.**

**Client frame rate matters more than impairment for the gated owner figure.** Unimpaired at 60 FPS, the west owner path measures 0.440 m RMS, against the 0.65 m gate; at about 5,000 FPS it was 0.069–0.237 m.

- Most of that is a constant time offset. The owner's 25 cm onset sits 46–56 ms off the rest of its path. Fitting the shift on the early and late halves separately gives +50 and +48 ms, so the offset is not growing.
- After the best shift the residual is 0.14–0.18 m.
- Observers do not show it: their offsets are +4 to +22 ms at the same sampling rate. Sample spacing alone therefore does not explain it.
- **Explained in the next section:** the owner is corrected backward during acceleration, because the authority allocates its 128 Hz steps to inputs differently from the owner's prediction.
- The checker now prints the best shift (within ±100 ms) and the residual for owner and observer paths, **reported only**: pass and fail are unchanged. Three unit tests confirm that a constant offset is absorbed while lateral and rate-of-travel errors survive the shift.
- **Consequence for the Windows audit:** owner RMS at 60 and 24 FPS may sit near 0.65 m for timing reasons, not prediction reasons. Read the shifted residual beside it.

**Test-rig artefact (Demonstrated, not a game defect).** Uncapped null-renderer clients run at about 5,000 frames/s. Under any loss they log tens of thousands of `PacketId … timeout fell outside the ack history window` errors (35,000–82,000 per client at 2 % loss; about 716,000 in the first 30 % run). The server and 60 FPS clients log none under the same impairment, and every unimpaired run logs none. The engine tracks acks for a fixed window of packet IDs (16,384 in O3DE's development branch, not checked against 26.10); at thousands of packets per second, a lost packet's timeout fires after its ID has left that window. Impairment measurements should cap client frame rate.

**Not established:** real network paths and `netem` reordering; separate machines; impaired runs with more than two participants; a Windows client.

### Owner prediction on a perfect network (Demonstrated; consequence for feel Open)

The impairment trials led here: the 60 FPS owner offset appeared without impairment. A scratch-only trace (never pushed; `owner_step_trace.lua` in Z4's notes) logged, for the west owner, every frame and every processed input. On the server it logged how many 128 Hz steps the authority ran between consecutive inputs. Loopback, no impairment, coast trial, three runs (two at 60 FPS, one uncapped):

- **The owner moves in 33 ms chunks.** `Participant:ProcessInput` applies each input's `PredictionSteps` at once, and the client produces inputs every `cl_InputRateMs` = 33 ms. The owner's position therefore changes only on input frames: at 60 FPS every second frame, and uncapped on 29 of 3,345 frames. `FollowOwner` places the first-person camera directly on that position, so the camera position updates at about 30 Hz whatever the frame rate.
- **The authority does not allocate steps per input.** It runs steps in `OnCourtStep` on its own 128 Hz clock with whatever input is held. Between consecutive inputs it ran a different number of steps than that input's `PredictionSteps` for 15 of 39 inputs at 60 FPS and 16 of 39 uncapped (−2 to +4 steps). The totals agree (163 and 167 run against 165 predicted), so the step clock is correct and only the allocation differs.
- **Corrections are routine.** O3DE compares the server's state after input N with the owner's prediction for input N. A one-step difference is about 8 cm at 10 m/s, so the owner is corrected 19–20 times per trial with no impairment; this matches the 15–20 per trial in every earlier run.
- **Each correction can move the owner backward on screen.** In the first 0.8 s of the west run the displayed position went backward between consecutive frames 1–2 times at 60 FPS (6.3–11.5 cm) and 4 times uncapped (11–30 cm).
- **These pullbacks during acceleration produce the ~50 ms owner onset offset** reported above.

The README describes the two cadences ("Replication and input processing keep their own cadences") and O3DE's replay. It does not say that per-input states differ by construction, or that corrections are therefore routine on a perfect network.

**Options (none chosen; the 128 Hz authority step is a commitment and this is a feel decision):**

1. The authority applies each input's own steps when it processes that input, which is O3DE's usual model. It still runs at 1/128 s per step, but steps are no longer tied one-for-one to the shared PhysX tick.
2. Keep the shared tick, and key prediction and correction to step indices rather than input IDs. This needs custom reconciliation.
3. Send inputs at the step rate (`cl_InputRateMs` ≈ 7.8). This shrinks the chunk and the allocation error, but does not remove the mismatch, and it costs four times the input traffic.
4. Smooth the owner's presented position and camera between corrections. This hides the visible effect but leaves the mismatch.

Options 3 and 4 can combine with 1 or 2.

**Not established:** how this looks rendered on Windows at 60 and 24 FPS; whether players notice 6–30 cm pullbacks at running speed; and the effect on hit registration, since shots use the server's own state.

### Experiment: the authority applies each input's own steps (Z4's design choice, opt-in)

The owner gave Z4 latitude to make design choices within its own experimental work. This is option 1 from *Owner prediction on a perfect network*, built as an **opt-in overlay**. The game's default behaviour is unchanged, and the overlay enters a test project only through `tools/air_scene.py prepare <dir> --session|--maneuvers|--damage --input-steps`.

**Design (`tools/experimental_input_steps.lua`):**

- On the authority, the 128 Hz `OnCourtStep` no longer moves the character. Firing, hits and collection stay on the tick.
- Each tick adds one step of credit, saved up to 32 steps (a quarter second).
- `ProcessInput` applies the input's own `PredictionSteps` (fixed 1/128 s each) with that input's controls, exactly as the owner predicted them, while credit allows. Credit may go 8 steps into debt, because inputs can be processed before the same frame's ticks.
- Credit starts full, because inputs queued during join otherwise outrun the first ticks.
- **Total movement stays bounded by the server's 128 Hz clock**, so a client cannot gain speed by claiming extra steps. The step duration stays 1/128 s; what changes is that steps are attached to inputs rather than to the shared PhysX tick.

**Engine-free test (`tools/court_credit.test`, in CI).** The real overlay runs against stubs and checks four things:

- the tick never moves the authority;
- an honest client (33 ms inputs of 4 or 5 steps, fixed or ±15 ms jittered arrival, server frames of 7.8–45 ms, inputs processed before or after ticks) is never clipped and loses no steps;
- a client claiming 2 extra steps per input never exceeds the clock plus cap and borrow;
- a client that banks credit can spend at most cap + borrow (40 steps) at once.

Mutations caught: no credit check, no borrow, and a tick that still moves the authority. The no-borrow mutation is caught only by the banking bound: honest clients never needed the borrow in the model or in live runs once credit started full, so it is a margin, not a demonstrated necessity.

**Live results (Demonstrated, null renderer, unchanged verifier, all pass):**

| Trial | Owner corrections per lane | West owner/authority RMS (after best shift) | West observer RMS (after best shift) | Clipped steps |
| --- | --- | --- | --- | --- |
| Baseline, coast, 60 FPS, no impairment | 16–20 (every earlier run) | 0.440 m (0.159) | 0.122 m (0.053) | — |
| **Option 1**, coast, 60 FPS, no impairment | **0** | **0.178 m (0.087)** | 0.070 m (0.054) | 0 |
| Baseline, 2 % / 50 ± 15 ms | 15–18 | 0.515 m (0.139) | 0.098 m (0.089) | — |
| **Option 1**, 2 % / 50 ± 15 ms | **0** | 0.174 m (0.116) | 0.139 m (0.119) | 0 |
| Baseline, 15 % / 150 ± 50 ms | 24 (**rejected**: corrections after rest) | 0.422 m | 0.190 m | — |
| **Option 1**, 15 % / 150 ± 50 ms | **0 (passes)** | 0.271 m (0.143) | 0.161 m (0.139) | 0 |
| **Option 1**, maneuver trial, 24 / 60 FPS | **0** | 0.098 m (0.086) | 0.099 m (0.090) | 0 |
| **Option 1**, damage trial | — | — | — | 0; same 2 hits, all processes agree |

**Negative control: speed hack (Demonstrated).** A scratch client claimed 2 extra steps per input, about 50 % extra speed.

- The server refused 1,818 claimed steps.
- The authority's top run-up speed stayed at 10.48 m/s (honest run: 10.39 m/s).
- The cheating owner was corrected 15–17 times per lane.
- The trial still passes, because the cheat moves nothing that other players see. Only the cheater's own view stutters.

**Six active participants (Demonstrated; two runs per cap; scratch load driver with the overlay).**

| Model, server cap | Owner corrections per client per session | Server CPU per step | Hits / accepted shots | Clipped steps |
| --- | --- | --- | --- | --- |
| Baseline, 30 | 298–341 | 695–755 µs | 20.4–22.1 % | — |
| **Option 1**, 30 | **9–30** | 661–708 µs | 23.6 %, 32.1 % | 0 |
| Baseline, 128 | 242–284 | 1,005–1,023 µs | 32.5–50.2 % | — |
| **Option 1**, 128 | **5–39** | 1,016–1,039 µs | 55.1 %, 53.4 % | 0 |

- Corrections fall by about 95 % under load, at the same server CPU.
- The remaining corrections are not yet attributed. The likely source is participants pushing into each other: CourtSession has two spawn points, so four of the six start stacked, and the server now resolves those contacts in input order rather than tick order. That is the untested case below. **Supporting, not conclusive:** with two participants on separate spawn points under the same load driver (cap 30, two runs), owner corrections were 0–5 per client per session.
- The hit-rate rise is two runs per cap with a scripted aimer and is not claimed as an effect.

**Sustained contact (Demonstrated, two runs per model).** A scratch contact driver had two participants run at each other and keep steering into each other. They met within two seconds and then pressed head-on for the rest of the 25 s window, 0.740 m apart.

| Model | Owner corrections per client |
| --- | --- |
| Baseline | 8 and 265; 7 and 3 |
| Option 1 | 0 and 0; 0 and 0 |

Head-on pushing therefore does not cause corrections under option 1, and in one baseline run it produced 265. This weakens the contact explanation for the remaining six-participant corrections, at least for this kind of contact. **Open:** moving and glancing contacts while circling.

**Where the remaining six-participant corrections happen (Demonstrated, one run, cap 30).** A scratch logger recorded each authority's distance to its nearest other participant every 0.1 s. Clients are paired with their authorities by join order, an assumption since entity IDs differ between processes.

- Across the six clients, a near-contact (nearest other closer than 0.9 m, in the same or preceding second) occurred in 22 of 51 seconds that held corrections (43 %), against 10 of 162 quiet seconds (6 %).
- Moving contacts therefore account for a good part of the remainder; about half stays unattributed.
- **Open:** the rest of the remainder. Candidates include jumps or landings near walls and timing at the credit borrow limit; no steps were clipped.

**What this costs or leaves open:**

- **Observers see the server move in input-sized chunks.** The authority now moves when an input arrives, so observer timing follows input delivery. Under impairment the west observer RMS was 0.139–0.161 m, against 0.098–0.190 m for the baseline. That is comparable, but it was not measured over many runs.
- **Banking.** A client that goes silent can later spend up to 40 steps (0.31 s of movement) at once. That bound is a tunable trade-off against jitter tolerance.
- **Each server step is no longer one shared PhysX tick.** Character moves now happen when inputs are processed, which interleaves them with other participants' moves differently. Head-on contact is tested (above); moving contacts are not.
- **The README's statement** that the server advances "one gameplay tick per completed PhysX step" would change for movement if this were adopted. Whether that is acceptable is the directors' and the owner's call; the step size, and 128 steps per second per participant, are kept.

## Recommended next evidence

1. **Rerun the Windows motion audit on this branch** (coast and maneuver at 60/24 and 24/60 FPS) to calibrate the observer RMS, observer peak and sample-speed limits against rendered clients, and to collect the first `COURT_OPENING_WORST` timings.
2. **Decide how owner prediction should line up with the 128 Hz authority.** The options are under *Owner prediction on a perfect network*. Option 1 now exists as an opt-in experiment: 0 corrections in every trial, and the 15 % loss trial passes. Then look at the chosen model rendered at 60 and 24 FPS, with participant contacts.
3. **Settle the hit shape and the damage rules** the specimen leaves as placeholders (what a shot can hit versus what is visible, health, damage, what a hit means, who may see health), then add lag compensation with the historical-query checks the networking volume lists.
4. **Measure where it can differ**: clients on separate machines, real impaired paths (`netem` delay, loss, reorder; the engine's simulated impairment is covered above), heavier combat, and spawn points for more than two participants. Decide whether post-rest corrections should be counted by input ID. Per-step latency is now measured (above): 17 ms median and up to 45 ms at the default 30 Hz server cap, and 2.5–4.7 ms median with the cap raised. Choose the deployed `sv_DedicatedMaxRate`, set on the command line, and repeat the hit-registration trial once lag compensation exists.
5. **Documentation**: a dated note on the TDM pages, dated feasibility pages in the networking volume, the continuity register, and a retrievable copy of the lore source.

## Reproducing this report

- SDK: `o3de_2610_0.deb` (SHA-256 `51c51d8c1be72dd22c6ae1c3ce273c91d4e75b03cf0494c3c2fdd60a2774d1cd`), `get_python.sh`, `o3de.sh register --engine-path`.
- Builds: `xvfb-run -a python3 tools/play.py --engine <SDK> --prepare` in each repository; then the CI checks.
- Live runs use `-rhi=null` under Xvfb with a window manager (openbox). Test projects come from `tools/air_scene.py prepare <dir> [--expedition|--session|--maneuvers]` followed by `tools/play.py --prepare` inside that directory.
- CourtSession on Linux: `python3 tools/session.py --package build/linux/bin/profile --project . --engine <SDK> --client-rhi null [--check|--clock-check|--rejoin-check|--motion-check|--damage-check] [--client-fps A B] [--impair LOSS LATENCY VARIANCE] --logs <new dir>`.
- Engine-free checks: `lua5.4 tools/controller.test`, `lua5.4 tools/court_step.test`, `lua5.4 tools/air_scene_sim.lua > sim.log && python3 tools/air_scene.py check sim.log`, `python3 -m unittest discover -s tools -p test_session_motion.py`.
- Arena probes: `g++ -std=c++17 -fsanitize=address,undefined tools/audit/arena_adversarial.cpp` with the PR #2 source beside it.
