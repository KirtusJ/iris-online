"""Launch one dedicated server and two independent clients from a Windows playtest."""
import argparse
import ctypes
from ctypes import wintypes
from pathlib import Path
import re
import math
import subprocess
import tempfile
import time


def stop(process):
    if process.poll() is not None:
        return
    user = ctypes.windll.user32
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @callback
    def close_window(window, unused):
        pid = wintypes.DWORD()
        user.GetWindowThreadProcessId(window, ctypes.byref(pid))
        if pid.value == process.pid:
            user.PostMessageW(window, 0x0010, 0, 0)
        return True

    user.EnumWindows(close_window, 0)
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.terminate()
        process.wait(timeout=10)


def movement_start(track, x0):
    # Align each recording to crossing a 25 cm radius so that this comparison
    # measures path disagreement rather than network delivery latency.
    for a, b in zip(track, track[1:]):
        da, db = (math.hypot(row[1]-x0, row[2]+8) for row in (a, b))
        if da < 0.25 <= db:
            return a[0] + (b[0]-a[0]) * (0.25-da)/(db-da)
    raise ValueError("no movement onset")


def position_at(track, t):
    for a, b in zip(track, track[1:]):
        if a[0] <= t <= b[0] and b[0] > a[0]:
            weight = (t-a[0])/(b[0]-a[0])
            return tuple(a[i]+weight*(b[i]-a[i]) for i in (1, 2, 3))
    raise ValueError("incomplete movement trace")


def check_track(track, x0, label):
    """Require observed motion, not just a jump maximum and a matching endpoint."""
    if len(track) < 20 or any(not all(map(math.isfinite, row)) for row in track):
        raise ValueError(f"{label}: missing or non-finite motion samples")
    if any(b[0] <= a[0] for a, b in zip(track, track[1:])):
        raise ValueError(f"{label}: motion sample times must increase")
    try:
        onset = movement_start(track, x0)
        position_at(track, onset + 2.0)
    except ValueError as error:
        raise ValueError(f"{label}: {error}") from error
    # Each participant has its own elapsed clock. Align by observed travel,
    # rather than assuming the owner's scripted time applies to its peers.
    idle = [r for r in track if r[0] < onset and math.hypot(r[1]-x0, r[2]+8) <= 0.05]
    if not idle:
        raise ValueError(f"{label}: no observed spawn before movement")
    baseline = idle[-1]
    active = [r for r in track if baseline[0] <= r[0] <= onset + 1.5]
    if any(b[0]-a[0] > 0.25 for a, b in zip(track, track[1:])
           if a[0] < onset + 2.0 and b[0] > baseline[0]):
        raise ValueError(f"{label}: gap in active motion samples")
    # Even the short east coast trial moves at least 0.6 m. Require an
    # actual intermediate observation, not an interpolated spawn/end teleport.
    end_radius = math.hypot(track[-1][1]-x0, track[-1][2]+8)
    if not any(0.10 < math.hypot(r[1]-x0, r[2]+8) < end_radius-0.10 for r in active):
        raise ValueError(f"{label}: no observed intermediate horizontal travel")
    # Relative rise is necessary: a permanently elevated marker is not a jump.
    if max(r[3] for r in active) < 1.0 or sum(r[3]-baseline[3] >= 0.65 for r in active) < 2:
        raise ValueError(f"{label}: no observed jump above spawn during movement")
    tail = [r for r in track if r[0] >= track[-1][0]-0.5]
    if (len(tail) < 3 or tail[-1][0]-tail[0][0] < 0.35
            or tail[0][0] < onset + 1.5
            or any(math.dist(r[1:], track[-1][1:]) > 0.15 for r in tail)
            or abs(track[-1][3]-baseline[3]) > 0.15
            or math.dist(position_at(track, onset+2.0), track[-1][1:]) > 0.15):
        raise ValueError(f"{label}: no sustained settled landing")
    return onset


def check_motion(logs, maneuvers=False, client_fps=None):
    """Require observed movement on the server, owner and remote observer."""
    traces = {}
    for process, log in logs.items():
        if "[Error] (Script)" in log:
            raise ValueError(f"Lua reported an error in {process}")
        for line in log.splitlines():
            if "COURT_MOTION " not in line:
                continue
            fields = line.split("COURT_MOTION ", 1)[1].split()
            if len(fields) != 6 or fields[0] not in ("authority", "owner", "proxy") or fields[1] not in ("west", "east"):
                raise ValueError(f"{process}: malformed motion sample")
            role, lane, *values = fields
            traces.setdefault((process, role, lane), []).append(tuple(map(float, values)))
    expected = {("server", "authority", "west"), ("server", "authority", "east"),
                ("one", "owner", "west"), ("one", "proxy", "east"),
                ("two", "owner", "east"), ("two", "proxy", "west")}
    if traces.keys() != expected:
        raise ValueError(f"unexpected motion tracks: missing {expected-traces.keys()}, extra {traces.keys()-expected}")
    for lane, owner, peer in (("west", "one", "two"), ("east", "two", "one")):
        samples = traces["server", "authority", lane]
        owner_samples = traces[owner, "owner", lane]
        proxy_samples = traces[peer, "proxy", lane]
        x0 = -2 if lane == "west" else 2
        start = 10 if lane == "west" else 16
        idle = [row for row in owner_samples if row[0] < start - 0.15]
        if not idle or idle[-1][0] < start - 0.5 or max(math.hypot(x-x0,y+8) for _,x,y,_ in idle) > 0.05:
            raise ValueError(f"{lane} moved before its first scripted input or lacks idle samples")
        if lane == "east":
            marks = re.findall(r"COURT_EXTERNAL_ACTION owner east ([.\d]+) Left (press|release)", logs[owner])
            if {edge for t,edge in marks if 5.3 <= float(t) <= 7.5} != {"press", "release"}:
                raise ValueError("second owner did not receive both off-plan control edges")
            early = re.findall(r"COURT_COMMAND owner east ([.\d]+) (.+)", logs[owner])
            if any(float(t) < start and command.strip() != "0 0 0 0 0.00" for t,command in early):
                raise ValueError("off-plan input entered the second owner's command stream")
        starts = []
        for role, track in (("authority", samples), ("owner", owner_samples), ("proxy", proxy_samples)):
            starts.append(check_track(track, x0, f"{lane} {role}"))
            if (not maneuvers or lane=="west") and max(abs(row[1] - x0) for row in track) > 0.18:
                raise ValueError(f"{lane} {role} deviated from the launch line")
        travel = samples[-1][2] + 8
        lo, hi = (5.4, 7.0) if lane == "west" else (0.6, 1.1)
        if maneuvers:
            lo, hi = (2.5, 4.6) if lane == "west" else (0.25, 3.4)
            if lane == "east" and not 3.0 < x0 - samples[-1][1] < 6.8:
                raise ValueError("fresh airborne steer did not change the east player's heading")
        if not lo < travel < hi:
            raise ValueError(f"{lane} displacement {travel:.3f} m outside its court geometry")
        error = max(math.dist(samples[-1][1:], track[-1][1:]) for track in (owner_samples, proxy_samples))
        if error > 0.15:
            raise ValueError(f"{lane} did not settle on a common position")
        distances = [math.dist(position_at(samples, starts[0]+i/20), position_at(owner_samples, starts[1]+i/20))
                     for i in range(31)]
        rms = math.sqrt(sum(d*d for d in distances)/len(distances))
        print(f"{lane} owner/authority path: RMS {rms:.3f} m, peak {max(distances):.3f} m; "
              f"jump apex {max(r[3] for r in samples):.3f} m")
        if rms > 0.65:
            raise ValueError(f"{lane} predicted path exceeded the grey-room budget")
        proxy_distances = [math.dist(position_at(samples, starts[0]+i/20), position_at(proxy_samples, starts[2]+i/20))
                           for i in range(31)]
        proxy_rms = math.sqrt(sum(d*d for d in proxy_distances)/len(proxy_distances))
        print(f"{lane} observer/authority path: RMS {proxy_rms:.3f} m, peak {max(proxy_distances):.3f} m")
        step_rows = re.findall(rf"COURT_PLAYER_STEP {lane} (\d+) ([.\d]+) (\d+)", logs["server"])
        if len(step_rows) < 5 or any(abs(float(dt)-1/128) > 1e-7 for _,dt,_ in step_rows):
            raise ValueError(f"missing fixed-step character updates for {lane}")
        first_step, last_step = step_rows[0], step_rows[-1]
        steps = int(last_step[0])-int(first_step[0])
        inputs = int(last_step[2])-int(first_step[2])
        if not 0 < inputs < steps:
            raise ValueError(f"{lane} input and physics clocks could not be distinguished")
        print(f"{lane}: {steps} character steps across {inputs} processed inputs")
        frames = re.findall(rf"COURT_RENDER {lane} (\d+) ([.\d]+)", logs[owner])
        if not frames:
            raise ValueError(f"no client frame samples for {lane}")
        fps = sum(int(n) for n,_ in frames)/sum(float(t) for _,t in frames)
        print(f"{lane}: {fps:.1f} owner application frames/s")
        if client_fps:
            target = client_fps[0 if owner == "one" else 1]
            if abs(fps-target) > max(3, target*0.15):
                raise ValueError(f"{lane} recorded {fps:.1f} application frames/s for a {target} FPS request")
        marker = "COURT_DRIVER_DONE " + lane
        if marker not in logs[owner]:
            raise ValueError(f"{lane} did not finish its input trace")
        after_rest = logs[owner].split(marker, 1)[1]
        correction = "** Autonomous Desync - Correcting clientInputId="
        settled_corrections = after_rest.count(correction)
        print(f"{lane}: {logs[owner].count(correction)} owner corrections, {settled_corrections} after rest")
        if settled_corrections > 1:
            raise ValueError(f"{lane} kept correcting after landing and releasing all controls")
        commands = set(re.findall(rf"COURT_COMMAND authority {lane} [\d.]+ (.+)", logs["server"]))
        final_command = "0 0 1 1 1.57"
        if maneuvers:
            final_command = "0 0 1 1 0.00" if lane == "west" else "0 0 1 2 0.00"
        if not any(command.startswith(final_command) for command in commands):
            raise ValueError(f"server did not receive the expected final input for {lane}")
        print(f"{lane}: {travel:.3f} m forward, final positions agree within {error:.3f} m")


CLOCK = re.compile(r"COURT_CLOCK tick=(\d+) wall_us=(\d+) frames=(\d+) host_frame=(\d+) players=(\d+) max_batch=(\d+) max_frame_us=(\d+)")


def clock_rows(log, players):
    return [tuple(map(int, m.groups())) for m in CLOCK.finditer(log) if int(m[5]) == players]


def clock_report(log, players):
    rows = clock_rows(log, players)
    # Use a fixed contiguous window. A saved stall test also contains the
    # later deliberate pauses; including them would change the baseline on replay.
    count = 7 if players == 0 else 9
    for index in range(len(rows)-count+1):
        window = rows[index:index+count]
        if all(b[0]-a[0] == 128 for a,b in zip(window,window[1:])):
            break
    else:
        raise ValueError(f"too few consecutive physics samples at {players} players")
    first, last = window[0], window[-1]
    wall = (last[1] - first[1]) / 1e6
    hz = (last[0] - first[0]) / wall
    if abs(hz - 128) > 2.56:
        raise ValueError(f"{players} players: physics completed {hz:.3f} Hz over {wall:.2f} s")
    return (f"{players} players: {last[0]-first[0]} completed steps in {wall:.3f} s ({hz:.3f} Hz), "
            f"{last[2]-first[2]} application frames, {last[3]-first[3]} host frames, "
            f"largest batch {max(row[5] for row in window[1:])} steps")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--port", type=int, default=33450)
    parser.add_argument("--logs", type=Path, help="new directory for this run")
    parser.add_argument("--check", action="store_true", help="verify both peers and a disconnect, then exit")
    parser.add_argument("--motion-check", action="store_true", help="verify a package prepared with the movement driver")
    parser.add_argument("--maneuver-check", action="store_true", help="verify the two-player brake and steer variant")
    parser.add_argument("--rejoin-check", action="store_true", help="replace the second connection and check its spawn and the surviving world clock")
    parser.add_argument("--clock-check", action="store_true", help="measure the idle and two-player server against a monotonic clock")
    parser.add_argument("--stall-check", action="store_true", help="pause this test server twice to measure catch-up and discarded time (requires psutil)")
    parser.add_argument("--client-fps", nargs=2, type=int, metavar=("ONE", "TWO"), help="set independent FPS limits in the scripted trial after connection")
    args = parser.parse_args()
    if args.rejoin_check:
        args.check = True
    if args.stall_check:
        try:
            import psutil
        except ImportError:
            parser.error("--stall-check requires the psutil package")
        args.clock_check = True
    if args.maneuver_check:
        args.motion_check = True
    if args.client_fps and not args.motion_check:
        parser.error("--client-fps applies to the scripted motion or maneuver check")
    if args.client_fps and any(fps < 1 for fps in args.client_fps):
        parser.error("client FPS limits must be positive")
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    package = args.package.resolve()
    prefix = "IrisOnline" if (package / "IrisOnline.GameLauncher.exe").exists() else "O3DE"
    for kind in ("Server", "Game"):
        if not (package / f"{prefix}.{kind}Launcher.exe").exists():
            parser.error(f"missing {kind} launcher under {package}")
    if args.logs:
        logs = args.logs.resolve()
        logs.mkdir(parents=True, exist_ok=False)
    else:
        logs = Path(tempfile.mkdtemp(prefix="court-session-"))
    print(f"Session logs at {logs}", flush=True)
    processes = {}

    def launch(name, kind, commands):
        folder = logs / name
        folder.mkdir()
        cfg = folder / "launch.cfg"
        if kind == "Game" and args.motion_check:
            pace = folder / "court-pacing.cfg"
            if args.client_fps:
                fps = args.client_fps[0 if name == "one" else 1]
                pace.write_text(f"vsync_interval 0\nsys_MaxFPS {fps}\n")
            else:
                pace.write_text("; Use normal client pacing.\n")
        cfg.write_text(commands + "\n")
        cmd = [package / f"{prefix}.{kind}Launcher.exe", "--project-user-path=" + str(folder),
               "--console-command-file=" + str(cfg), "-r_width=640", "-r_height=360", "-r_fullscreen=0"]
        if kind == "Game":
            cmd.extend(["-rhi=vulkan", "+connect"])

        else:
            cmd.append("-rhi=null")
            if args.clock_check or args.motion_check or args.rejoin_check:
                cmd.append("--regset=/O3DE/Autoexec/ConsoleCommands/iris_traceClock=true")
            cmd.append(f"--regset=/O3DE/Autoexec/ConsoleCommands/sv_port={args.port}")
        with (folder / "stdout.log").open("wb") as out:
            proc = subprocess.Popen(cmd, cwd=package, stdout=out, stderr=subprocess.STDOUT)
        processes[name] = proc
        print(f"{name} PID {proc.pid}", flush=True)

    def read(name):
        folder = logs / name / "log"
        return "\n".join(p.read_text(errors="replace") for p in folder.glob("*.log") if "backup" not in p.name.lower())

    def wait(name, predicate, description):
        deadline = time.monotonic() + 100
        while time.monotonic() < deadline:
            snapshot = read(name)
            if "[Error] (Script)" in snapshot:
                raise RuntimeError(f"{name} reported a script error. See {logs / name}")
            if predicate(snapshot):
                return
            if "CourtSession requires a 1/128 s PhysX step" in snapshot:
                raise RuntimeError(f"{name} loaded the wrong PhysX settings; see {logs / name}")
            if processes[name].poll() is not None:
                raise RuntimeError(f"{name} exited before {description}. See {logs / name}")
            time.sleep(.4)
        raise RuntimeError(f"{name} timed out waiting for {description}. See {logs / name}")

    try:
        launch("server", "Server", f"sv_port {args.port}\nsv_portRange 0\nsv_terminateOnPlayerExit false\nLoadLevel levels/courtsession/courtsession.spawnable")
        wait("server", lambda s: any("level load complete:" in line and "courtsession" in line for line in s.lower().splitlines()), "the court to load")
        if args.clock_check:
            wait("server", lambda s: len(clock_rows(s, 0)) >= 7, "seven idle clock samples")
        for name in ("one", "two"):
            launch(name, "Game", f"cl_serveraddr 127.0.0.1\ncl_serverport {args.port}")
            wait(name, lambda s: "CourtSession joined owner" in s, "autonomous player")
        for name in ("one", "two"):
            wait(name, lambda s: "CourtSession joined proxy" in s, "remote participant")
        wait("server", lambda s: s.count("CourtSession joined authority") >= 2, "two authoritative participants")
        print("Both clients own a player and see the other participant.", flush=True)
        if args.motion_check:
            for name in ("one", "two"):
                wait(name, lambda s: "COURT_DRIVER_DONE" in s, "owner look-away jump")
            time.sleep(2)
            check_motion({name: read(name) for name in processes}, args.maneuver_check, args.client_fps)
        if args.clock_check:
            wait("server", lambda s: len(clock_rows(s, 2)) >= 9, "nine two-player clock samples")
            for players in (0, 2):
                print(clock_report(read("server"), players), flush=True)
        if args.stall_check:
            server = psutil.Process(processes["server"].pid)
            for pause in (0.09, 0.60):
                before = clock_rows(read("server"), 2)[-1]
                server.suspend()
                try:
                    time.sleep(pause)
                finally:
                    server.resume()
                wait("server", lambda s: clock_rows(s, 2)[-1][0] >= before[0] + 384, "clock recovery after stall")
                rows = [row for row in clock_rows(read("server"), 2) if row[0] > before[0]]
                last = rows[-1]
                slip = (last[1]-before[1])*1e-6 - (last[0]-before[0])/128
                batch = max(r[5] for r in rows)
                print(f"{pause:.2f} s server pause: peak {batch} steps/frame, excess wall time {slip:.3f} s", flush=True)
                if batch < 6 or (pause < 0.25 and abs(slip) > 0.065) or (pause > 0.25 and slip < 0.15):
                    raise ValueError("observed clock recovery differs from the configured catch-up limit")
        if args.check or args.motion_check or args.clock_check:
            wait("two", lambda s: s.count("CourtSession sample") >= 4, "independent transform samples")
            stop(processes["two"])
            wait("one", lambda s: "CourtSession left proxy" in s, "remote player removal")
            wait("server", lambda s: "CourtSession left authority" in s, "authority removal")
            print("Disconnect propagated to the server and surviving client.", flush=True)
            if args.rejoin_check:
                before = clock_rows(read("server"), 2)[-1][0]
                launch("replacement", "Game", f"cl_serveraddr 127.0.0.1\ncl_serverport {args.port}")
                wait("replacement", lambda s: "CourtSession sample owner" in s and "CourtSession sample proxy" in s, "replacement spawn samples")
                wait("one", lambda s: s.count("CourtSession joined proxy") >= 2, "replacement peer")
                wait("server", lambda s: len([r for r in clock_rows(s, 2) if r[0] > before]) >= 5, "five further seconds with two players")
                all_ticks = [int(m[1]) for m in CLOCK.finditer(read("server"))]
                if clock_rows(read("server"), 3) or any(b-a != 128 for a,b in zip(all_ticks, all_ticks[1:])):
                    raise ValueError("world clock or character registration changed unexpectedly across reconnect")
                def spawn(name, role):
                    match = re.search(rf"CourtSession sample {role} \[\d+\] ([-\d.]+) ([-\d.]+)", read(name))
                    return tuple(map(float, match.groups()))
                seat = spawn("replacement", "owner")
                if math.dist(seat, spawn("two", "owner")) > 0.05 or math.dist(seat, spawn("replacement", "proxy")) < 0.5:
                    raise ValueError("the new owner failed to reclaim the departed player's spawn")
                print(f"Replacement reclaimed {seat}, observed its peer, and the clock continued through tick {all_ticks[-1]}.", flush=True)
        else:
            print("Close a client or press Ctrl+C here to end the playtest.", flush=True)
            while all(p.poll() is None for p in processes.values()):
                time.sleep(.5)
    finally:
        for proc in reversed(processes.values()):
            stop(proc)


if __name__ == "__main__":
    main()
