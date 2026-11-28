# Iris Online

**CourtSession** runs a dedicated O3DE Multiplayer server and two clients. Each connection gets its own player and sees a primitive marker for its peer. The server owns the two characters. The client predicts input using O3DE's local prediction component.

From a Windows checkout, start the packaged session with:

```sh
python tools/session.py --package "path/to/extracted/package"
```

Click a client window to control its character with WASD, mouse, Space and Left Shift. Use `--check` for the join and disconnect check. Each process writes its own log. The court uses stock O3DE network timing.

**Crosscourt** is the playable O3DE 26.10 grey room for Iris Online. Start behind the south portal. Go around the central plinth, pass outside a baffle, or climb to the side gallery. Press **F** to try the same route from the opposite end. This grey room runs locally and tests traversal in the arena layout.

## Controls

Walk with WASD, look with the mouse or arrow keys, and jump with Space. R returns you to spawn.

Jump while moving and turn your view. Holding or releasing the takeoff direction carries you along the original line. Press a new WASD direction, or release and press the same key again, to steer toward the heading you are looking at when you press it. Let go of all directions to coast. Hold **Left Shift** in the air to slow down. Releasing the brake preserves the speed you have left. On landing, WASD follows the camera again.

The default movement speed is **5 m/s**. In three airborne stops per speed, median travel from brake press to rest was 0.44 m at 4 m/s, 0.66 m at 5 m/s and 0.99 m at 6 m/s. At 5 m/s, steering after a quarter-turn carried Iris 1.34 m sideways and 1.75 m farther down the launch line before landing. These measurements come from local arena traversal.

## Run from source

Install the O3DE 26.10 prebuilt SDK for Windows x64 or Linux x86-64, register the engine and install its Python dependencies. With Python 3, CMake 3.24 or newer, Ninja and a Vulkan-capable graphics driver available, run the following from this checkout.

```sh
python tools/play.py --engine "/path/to/O3DE"
```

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
