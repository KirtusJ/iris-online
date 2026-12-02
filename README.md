# ![Iris Online](.github/brand/iris-online.svg)

Iris Online is a multiplayer first-person movement prototype with a 128 Hz dedicated server. Blacklights is the current Arcade greyroom. CourtSession remains available as the earlier movement and equipment test.

[Download CourtSession for Windows x64](https://github.com/KirtusJ/iris-online/releases/tag/playtest-courtsession-2026-11-30) · [Playtest films and measurements](docs/playtests/README.md) · [Design library](#design-library) · [Iris](https://github.com/KirtusJ/iris-fps)

## Blacklights

Blacklights surrounds a 54 × 42 m courtyard inside a 96 × 68 m arena. The Overgrid follows a mostly single hallway around one central opening. Seven and a half metres below, the Labyrinth divides into four enclosed cross sections. Each offers a main passage, bypass halls, and two designated doors into the courtyard. The three corner towers and the northeast Spiral join adjacent cross sections. The Spiral climbs on 44 treads around a 4.8 m centreline radius. Each tread supplies 3.8 m of radial width. The north–south bridge crosses the open court and the enclosed east–west bridge passes above it.

In a Windows package built from this branch, run **Play Blacklights.cmd**. WASD moves, Space jumps, and the mouse turns the view. F8 toggles the speed-responsive lens. In midair, Iris can turn her head while her legs keep their takeoff heading. A developing route earns a short window to aim and flick with the primary mouse button. The dedicated server judges the capsule's travel, exposed targets, solid cover and the five-second recovery. The first trials use two seats.

The upper courtyard rim has 2.85 m screens. Two short viewing bays have 1.93 m sills and a 0.62 m foothold. Bridge entries, the launch and landing, and the climbing routes have narrow mouths with side walls.

The native level is `Levels/Blacklights/Blacklights.prefab`. The plan in `tools/blacklights_architecture.py` uses metres east and south of the northwest corner. Run `python tools/build_blacklights.py --check` to verify the generated assets and `python tools/check_blacklights_plan.py` to check floor connectivity.

## CourtSession

Each connection controls its own character. The server owns both characters, and each client predicts its player’s movement through O3DE Multiplayer.

Look down while running or jumping to see your own placeholder legs. The hips and knees follow the distance you cover and tuck in flight. Across the court, the other player keeps the outlined silhouette.

Each player starts unarmed. Face the railgun rack beside either spawn and press **F** within reach. The server awards the railgun to the first player to claim that rack. Both clients see the empty shelf, and the weapon returns when its owner leaves. Click the left mouse button to fire with unlimited playtest ammunition. The railgun has a half-second recovery. A held button produces one shot. Both players see the endpoint chosen by the server.

On the duel branch, Iris starts with **100 HP**. The two complete field suits stand outboard of the launch positions, slightly behind the weapon racks. Approach a suit, face it and press **F** to equip it. Each suit supplies **40 protection**. A rail hit deals **25 damage**, spending protection first. A suit stays fitted at zero protection. Watch the HP and suit readout for incoming damage and the short contact message when you shoot.

The server checks the 45 m shot against the current physics scene after both players move. A wall can stop a shot meant for a player. An elimination leaves Iris down for two seconds, then returns her to her assigned spawn with full health and empty hands. Her suit and railgun return to their stations. Two players can trade eliminations if their lethal shots arrive on the same simulation tick. The Windows release linked above is the earlier rack-pickup build.

The local launcher opens both Vulkan clients and waits for each to finish its first render frame. It then admits the west player followed by the east player. The motion trial records the longest owner frame from half a second after activation through the first jump.

In the coast trial the west player launches four degrees left of north to clear the central plinth, turns the camera through a quarter turn in the air, and lands on the floor. The server, owner and observing client all check the travel direction and landing.

The session runner keeps live logs on a fixed local disk. When you select a removable or network folder with `--logs`, the runner prints the live folder at startup and archives the complete session to your selected folder after the game processes exit.

In the extracted Windows package, double-click **Play CourtSession.cmd**. With Python 3 installed, you can also launch from a checkout.

```sh
python tools/session.py --package "path/to/extracted/package"
```

Click a client window to control its character with WASD, mouse, Space and Left Shift. Use `--check` to verify that both players join and that a departing player disappears from the other client. Use `--rejoin-check` to replace the east owner, then the west owner, while the dedicated server keeps running. Each new owner receives the assigned spawn before entity activation. The check compares its first root and camera positions to the serverâ€™s spawn in all three dimensions, within 1 mm. Combine `--motion-check --rejoin-check` in the scripted coast build to sample the capsule as well and verify that the new client sees the surviving player where they finished moving.

### Play a practice opponent

Prepare a scratch project with `python tools/air_scene.py prepare ../court-mixed --practice --manual-seat east`. Package it and launch with `python tools/session.py --package "path/to/package" --practice-round`. Focus the EAST window. You control its movement, aim, pickups and trigger for the 45-second round. West takes its own actions. Choose `--manual-seat west` to exchange roles. The authority log identifies these as mixed-control sessions even when the manual seat is idle.

Add `--cover-seat west` to let the west opponent break off after its own health or suit HUD reports a hit. It tries to round the south baffle, waits briefly behind it, then returns to the bay to fire again. You can follow it around the end or take a different angle. With two reactive seats, select either one for this behavior. For measurements, add `--observe-cover` when preparing and run `python tools/cover_stats.py path/to/session` after the round. The server records the first surface on the line from the opposing eye to the player's torso. [Baffle playtests](docs/playtests/duels/baffle-practice.md)

### Verify duel contact

From a checkout, prepare a scratch project with `python tools/air_scene.py prepare ../court-duel --duel`, then build and package it with the Windows package workflow. Run `python tools/session.py --package "path/to/package" --duel-check`. The driver exercises clear air, court geometry, player contact, protection depletion, defeat, respawn and a shot at an opponent behind the south baffle. To test a trade, prepare a second scratch project with `--trade` and run its package with `--trade-check`. The trade driver synchronizes the last two trigger edges.

For a free round, launch the ordinary package. After the session, `python tools/duel_stats.py path/to/server/log/Server.log` summarizes accepted shots, airborne hits, damage and eliminations. Pass `--kind human`, `reactive` or `mixed` when the participants are known. The authority log retains tick, life and horizontal speed for each shot. A world contact includes shots that miss a player and hit the wall beyond. Only a test with a known line through an opponent establishes that cover blocked a hit.

For an independent practice round, prepare a scratch project with `--practice --seed 17317`, package it and run `tools/session.py` with `--practice-round`. Each seat gets 45 seconds and a separate random stream. It can read its own HUD, including a half-metre bay-position readout, and choose when to seek a suit, move, jump, brake or fire. Each chooses bearings across the bay. Neither receives opponent coordinates or steers its aim toward a detected target. The summary identifies these reactive sessions and the two scripted duel fixtures automatically.

To compare shot timing, add `--landing-seat west` or `--landing-seat east` when preparing a practice project. The named seat holds a due shot while airborne and releases it on its first grounded input sample. Use the same seed for the return round and swap the landing seat. After each round, run `python tools/shot_timing.py path/to/session west` (or `east`) to join both owners’ trigger decisions to the server’s accepted shots. [Timing experiment](docs/playtests/duels/landing-timing.md)

### Running the court

The linked-jump branch adds a moving turn. After takeoff, release W, press D and sweep the mouse right. A and a leftward sweep mirror it. Release the side key to coast and aim freely. A quick tap of Space as you touch down carries the line into a second jump. The straight launch tops out at 12 m/s. Active air strafing can reach 14.4 m/s. The download above is the earlier rack-pickup build.

WASD starts at **7.5 m/s**. Hold a direction on open ground to build speed at **3.5 m/sÂ²** up to **10.5 m/s**. Press Space on a moving stride to add **1.5 m/s**, up to **12 m/s**. Look around or release the keys in flight to carry that velocity. A fresh direction steers the trajectory. Hold Left Shift to brake. A blocked ground step contributes only the distance the capsule actually covered.

Read the two ends by the broad gate silhouettes. The north gate is violet and the south gate is cobalt. The end walls are a lighter blue-grey than the side walls and baffles. Both stand out against the black floor and distant skyline. Pale lips mark the baffles, central plinth and steps. The floor rails and interval bars show distance changing underfoot. The other player has a narrow crown, a pale shoulder band and a pale outer edge. When the player occupies less than 6% of the view height, the slate centre narrows to give the pale rim more room. Both meshes have the same outer shape, so solid cover hides the parts behind it. Run `iris_captureCourt` in a client console to save the current rendered frame as `court.png` in that client's session directory.

### CourtSession timing

The dedicated server advances one gameplay tick per completed PhysX step of **1/128 second (7.8125 ms)**. Every registered authoritative character uses the same tick and step duration. Incoming commands update held controls and sequence numbers. Looking away in flight preserves the launch direction until the player steers or brakes. The owner predicts with the same fixed-duration sweeps, and O3DE replays captured inputs after a correction. Replication and input processing keep their own cadences. [O3DE PhysX step loop](https://github.com/o3de/o3de/blob/b6122815be0e5cd2a76d91d58773e744229f1e81/Gems/PhysX/Core/Code/Source/System/PhysXSystem.cpp#L221-L240) Â· [O3DE input correction and replay](https://github.com/o3de/o3de/blob/b6122815be0e5cd2a76d91d58773e744229f1e81/Gems/Multiplayer/Code/Source/Components/LocalPredictionPlayerInputComponent.cpp#L479-L548)

Run the following against the ordinary Windows package to measure the server at idle and with two connected players. Each process records a separate log under the printed directory. The clock check compares completed physics steps against a monotonic wall clock over fixed six- and eight-second simulation windows. It also reports application and Multiplayer host frames.

```sh
python tools/session.py --package "path/to/package" --clock-check
```

For a local overload test, install Pythonâ€™s `psutil` package and use `--stall-check`. The runner briefly suspends only the dedicated server it starts. PhysX can catch up at most 32 steps per application frame. A longer stall discards wall time beyond 250 ms. The checker reports that excess alongside the largest observed batch.

### Compare movement across two clients

Prepare each test project in a new directory, then build and package it with the same SDK and the Windows package workflow. The test drivers exercise ordinary owner input, native capsule collision, prediction and remote presentation. They log and filter outside actions, and deliberately send an off-plan action to the second client while it should be idle.

```sh
python tools/air_scene.py prepare ../court-coast --session
python tools/air_scene.py prepare ../court-maneuvers --maneuvers
python tools/air_scene.py prepare ../court-strafes --strafes
python tools/session.py --package "path/to/coast-package" --motion-check --client-fps 60 24
python tools/session.py --package "path/to/maneuver-package" --maneuver-check --client-fps 24 60
python tools/session.py --package "path/to/strafe-package" --strafe-check --client-fps 60 24
```

In the coast trial both players turn 90 degrees and release forward in flight. The west lane is open and the east lane ends at the south baffle. In the second trial the west player brakes and the east player presses a new steering direction in the air. The checks report achieved client frame rates, authoritative jump height, input and character-step counts, corrections, and the final separation across server, owner and observer. For the moving-path comparison, each recording is aligned at 25 cm of travel and sampled every 50 ms for 1.5 seconds. This measures trajectory disagreement independently of delivery latency.

The west run-up check measures the actual capsule displacement on consecutive server physics steps, including the first step, the final grounded step and takeoff. A blocked east approach exercises collision at the higher pace. The braking and steering checks use the same course with separate input sequences. [5 m/s clock and movement measurements](https://github.com/KirtusJ/iris-online/blob/0b7d02fec76dd464c3b9da6d688e3194139f7ba5/README.md#compare-movement-across-two-clients)

**Crosscourt** is the playable O3DE 26.10 grey room for Iris Online. Start behind the south portal. Go around the central plinth, pass outside a baffle, or climb to the side gallery. Press **F** to try the same route from the opposite end. This grey room runs locally and tests traversal in the arena layout.

## Crosscourt controls

Walk with WASD, look with the mouse or arrow keys, and jump with Space. R returns you to spawn.

Jump while moving and turn your view. Holding or releasing the takeoff direction carries you along the original line. Press a new WASD direction, or release and press the same key again, to steer toward the heading you are looking at when you press it. Let go of all directions to coast. Hold **Left Shift** in the air to slow down. Releasing the brake preserves the speed you have left. On landing, WASD follows the camera again.

The standalone Crosscourt comparison course uses **5 m/s**. In three airborne stops per speed, median travel from brake press to rest was 0.44 m at 4 m/s, 0.66 m at 5 m/s and 0.99 m at 6 m/s. At 5 m/s, steering after a quarter-turn carried Iris 1.34 m sideways and 1.75 m farther down the launch line before landing. These measurements come from local arena traversal.

## Run from source

Install the O3DE 26.10 prebuilt SDK for Windows x64 or Linux x86-64, register the engine and install its Python dependencies. With Python 3, CMake 3.24 or newer, Ninja and a Vulkan-capable graphics driver available, run the following from this checkout.

```sh
python tools/play.py --engine "/path/to/O3DE"
```

For native Windows builds, use an x64 Visual Studio C++ developer shell. The portable 26.10 SDK omits the empty `Gems/PhysX/Core/PhysX5/Source/Platform/Windows` include directory declared in its CMake exports. Create that directory in the extracted SDK before configuring. Linux builds also need the Wayland and xkbcommon development packages.

The first run prepares the launcher and processes the assets. Use `--launch-only` for subsequent runs with the same build and assets. Open `Levels/Crosscourt/Crosscourt.prefab` in the O3DE Editor to edit the scene.

## Validation

Run `python tools/check_layout.py` to check the scene, colliders and input bindings. Run `lua tools/controller.test` from the project root to check the controller, including steering, braking and reset. The Windows package workflow produces a standalone playtest. Run `IrisOnline.GameLauncher.exe +LoadLevel crosscourt` from the extracted package for offline traversal.

### Repeat the live physics test

Create a separate test project from this checkout, then launch it with the SDK. Use a new directory in the first command.

```sh
python tools/air_scene.py prepare ../momentum-test
python ../momentum-test/tools/play.py --engine "/path/to/O3DE"
```

Keep the game window free of player input while the six jumps run. When `IRIS_MOTION_DONE` appears in the test project's `user/log/Game.log`, close the launcher and check the recorded capsule positions.

```sh
python tools/air_scene.py check ../momentum-test/user/log/Game.log
```

The test sends actions through the engine input bus and samples the PhysX capsule, ground contact and camera direction. It checks a straight jump, a camera turn with forward held, release to coast, steering on a fresh press, airborne braking and movement after landing. The playable build uses the regular controller.

## Playtest archive

The [CourtSession playtest archive](docs/playtests/README.md) contains the original practice baseline, two-client footage, and measurements from both gallery approaches.

## Design library

Start with [Iris Online Game Philosophy](docs/design/Iris%20Online%20-%20Game%20Philosophy.pdf) for the competitive game, then read [O3DE and Networking](docs/design/Iris%20Online%20-%20O3DE%20and%20Networking.pdf) for the multiplayer implementation. The [design library](docs/design) keeps the volumes together so their relative PDF links resolve in a local checkout. The [findings companion](docs/design/Iris%20-%20Findings%20and%20Worked%20Examples.pdf) holds worked examples and playtest measurements.
