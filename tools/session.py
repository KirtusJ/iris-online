"""Launch one dedicated server and two independent clients from a Windows playtest."""
import argparse
import ctypes
import json
from ctypes import wintypes
from pathlib import Path
import re
import math
import os
import shutil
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


def check_jump(track, name):
    # The first jump is vertical in an empty spawn lane. Match its ground
    # crossings in each process's own clock, including delayed proxy playback.
    i = next((i for i, row in enumerate(track) if row[0] > 2 and row[3] > .20), None)
    if i is None or i < 1:
        raise ValueError(f"{name}: missing takeoff")
    end = next((j for j in range(i+1, len(track)) if track[j][3] < .09), None)
    if end is None:
        raise ValueError(f"{name}: missing landing")
    arc = track[i-1:end+1]
    z = [row[3] for row in arc]
    peak = z.index(max(z))
    gap = max(b[0]-a[0] for a,b in zip(arc, arc[1:]))
    rise = sum(b-a > .08 for a,b in zip(z[:peak], z[1:peak+1]))
    fall = sum(a-b > .08 for a,b in zip(z[peak:], z[peak+1:]))
    if (max(z) < 1.10 or gap > .15 or min(rise,fall) < 2
            or any(math.hypot(row[1]-arc[0][1], row[2]-arc[0][2]) > .06 for row in arc)):
        raise ValueError(f"{name}: incomplete vertical jump ({max(z):.3f} m, {gap:.3f} s gap)")
    print(f"{name} vertical jump: {len(arc)} samples, {max(z):.3f} m apex, "
          f"{gap*1000:.0f} ms largest sample gap, landed at {z[-1]:.3f} m")


def check_track(track, x0, label, floor_landing):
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
            or (floor_landing and abs(track[-1][3]-baseline[3]) > 0.15)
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
    strides = [(int(i), float(speed), float(vertical)) for i, speed, vertical in
               re.findall(r"COURT_STRIDE (\d+) ([.\d]+) ([-.\d]+)", logs["server"])]
    if len(strides) < 20 or any(b[0] != a[0]+1 for a,b in zip(strides,strides[1:])):
        raise ValueError("missing consecutive west run-up steps")
    first, approach, takeoff = strides[0][1], strides[-2][1], strides[-1][1]
    if not (7.45 < first < 7.55 and 0.6 < approach-first < 2.1 and
            1.4 < takeoff-approach < 1.65 and strides[-1][2] > 3):
        raise ValueError(f"unexpected measured run-up or jump gain: {first}, {approach}, {takeoff}")
    print(f"West capsule speed: {first:.2f} m/s first step, {approach:.2f} m/s approach, {takeoff:.2f} m/s takeoff.")
    for lane, owner, peer in (("west", "one", "two"), ("east", "two", "one")):
        samples = traces["server", "authority", lane]
        owner_samples = traces[owner, "owner", lane]
        proxy_samples = traces[peer, "proxy", lane]
        line_pattern = r"COURT_LINE %s %s (\d+) ([-.\d ]+)"
        authoritative_lines = None
        for process,role in (("server","authority"),(owner,"owner"),(peer,"proxy")):
            records = re.findall(line_pattern % (role,lane), logs[process])
            if [serial for serial,_ in records] != ["1","2"]:
                raise ValueError(f"{lane} {role}: expected two accepted heavy lines from three presses")
            lines = [tuple(map(float,coords.split())) for _,coords in records]
            for near_x,near_y,near_z,x,y,z in lines:
                if abs(z) > .04 or abs(x-(-2 if lane=="west" else 2)) > .03 or abs(y+7.55) > .08:
                    raise ValueError(f"{lane} {role}: heavy line missed its surveyed floor position")
            if authoritative_lines is not None and lines != authoritative_lines:
                raise ValueError(f"{lane} {role}: heavy line differs from the server")
            authoritative_lines = lines
        print(f"{lane} heavy line: owner and peer drew both accepted floor hits at {lines[-1][3:]}")
        x0 = -2 if lane == "west" else 2
        start = 10 if lane == "west" else 16
        clear_lane = lane == "west" and not maneuvers and "COURT_COAST_HEADING west 4" in logs[owner]
        idle = [row for row in owner_samples if row[0] < start - 0.15]
        if not idle or idle[-1][0] < start - 0.5 or max(math.hypot(x-x0,y+8) for _,x,y,_ in idle) > 0.05:
            raise ValueError(f"{lane} moved before its first scripted input or lacks idle samples")
        if lane == "east":
            marks = re.findall(r"COURT_EXTERNAL_ACTION owner east ([.\d]+) Left (press|release)", logs[owner])
            if {edge for t,edge in marks if 5.3 <= float(t) <= 7.5} != {"press", "release"}:
                raise ValueError("second owner did not receive both off-plan control edges")
            early = re.findall(r"COURT_COMMAND owner east ([.\d]+) (.+)", logs[owner])
            if any(float(t) < start and command.strip() not in ("0 0 0 0 0.00", "0 0 1 0 0.00") for t,command in early):
                raise ValueError("off-plan input entered the second owner's command stream")
        starts = []
        for role, track in (("authority",samples), ("owner",owner_samples), ("proxy",proxy_samples)):
            # Both coast lanes end on the floor in the current course. In the
            # maneuver trial the capsule can settle on a plinth edge or tread.
            floor_landing = clear_lane or (lane == "east" and not maneuvers)
            onset = check_track(track, x0, f"{lane} {role}", floor_landing)
            starts.append(onset)
            check_jump(track, f"{lane} {role}")
            moving = [r for r in track if onset-.15 <= r[0] <= onset+1.50]
            if (len(moving) < 8 or max(r[3] for r in moving) < 1.10
                    or max(b[0]-a[0] for a,b in zip(moving, moving[1:])) > .15):
                raise ValueError(f"{lane} {role}: missing part of running jump")
            slope = math.tan(math.radians(4)) if clear_lane else 0.0
            if (not maneuvers or lane=="west") and max(abs(x - x0 + slope*(y+8)) for _,x,y,_ in track) > 0.18:
                raise ValueError(f"{lane} deviated from the launch line")
            if clear_lane and abs(track[-1][3]) > .08:
                raise ValueError(f"{lane} {role}: open-lane jump did not land on the court floor")
        travel = samples[-1][2] + 8
        lo, hi = (7.2, 11.5) if lane == "west" else (0.6, 1.1)
        if clear_lane:
            # The north baffle is 13.75 m from spawn at its near face.
            lo, hi = 10.5, 13.6
        if maneuvers:
            lo, hi = (5.0, 8.3) if lane == "west" else (0.25, 4.0)
            if lane == "east" and not 6.5 < x0 - samples[-1][1] < 11.5:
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
        final_command = "0 0 2 1 1.64" if clear_lane else "0 0 2 1 1.57"
        if maneuvers:
            final_command = "0 0 2 1 0.00" if lane == "west" else "0 0 2 2 0.00"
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


def initial_positions(log, role):
    return [tuple(map(float, values)) for values in
            re.findall(rf"COURT_FIRST {role} ([-.\d]+) ([-.\d]+) ([-.\d]+)", log)]


def check_first_pose(log, seat, name):
    # Read the activation records. Later physics ticks must never mask a bad first frame.
    for role, expected in (("owner", seat), ("eye", (seat[0], seat[1], seat[2]+1.6))):
        records = initial_positions(log, role)
        if len(records) != 1 or math.dist(records[0], expected) > 0.001:
            raise ValueError(f"{name} first {role} {records} does not match {expected}")


def check_activation_trace(log, seat, name):
    for part in ("root", "foot", "eye"):
        rows = re.findall(rf"COURT_WITNESS (entry|active|tick) {part} ([-.\d]+) ([-.\d]+) ([-.\d]+)", log)
        # The level observer is the camera until the owner takes it during
        # activation. The capsule bus can also come online during activation.
        if part == "eye":
            rows = [row for row in rows if row[0] != "entry"]
        if not rows or not any(row[0] == "tick" for row in rows):
            raise ValueError(f"missing first {part} or initial ticks for {name}")
        if part == "root" and rows[0][0] != "entry":
            raise ValueError(f"missing raw script-entry root for {name}")
        expected = (seat[0], seat[1], seat[2]+(1.6 if part == "eye" else 0))
        first = tuple(map(float, rows[0][1:]))
        if math.dist(first, expected) > 0.001:
            raise ValueError(f"{name} raw first {part} {first} does not match {expected}")
        # Gravity may already be settling the standing capsule on later ticks.
        for _, x, y, z in rows:
            if math.dist((float(x),float(y)), seat[:2]) > 0.001 or abs(float(z)-expected[2]) > 0.16:
                raise ValueError(f"{name} {part} left its spawn during initial simulation")
        print(f"{name}: first {part} {first}, checked {len(rows)} activation and tick samples")


def check_survivor_position(server_log, replacement_log):
    # The west owner finished the movement trial before the east client left.
    # Check where the new observer actually sees that surviving actor.
    rows = re.findall(r"COURT_MOTION authority west [\d.]+ ([-.\d]+) ([-.\d]+) ([-.\d]+)", server_log)
    proxy = re.search(r"CourtSession sample proxy \[\d+\] ([-.\d]+) ([-.\d]+) ([-.\d]+)", replacement_log)
    if not rows or not proxy:
        raise ValueError("missing survivor or replacement observer sample")
    authority = tuple(map(float, rows[-1]))
    observer = tuple(map(float, proxy.groups()))
    west_seat = initial_positions(server_log, "authority")[0]
    if math.dist(authority[:2], west_seat[:2]) < 1.0 or math.dist(authority, observer) > 0.15:
        raise ValueError(f"surviving actor at {authority}, replacement observed {observer}")
    print(f"Replacement observed the moving trial's survivor at {observer} ({math.dist(authority, observer):.3f} m from authority).")


def check_strafes(logs):
    """Compare both landings and both apexes on all three copies of each actor."""
    for lane, owner, observer, sign in (("west","one","two",1), ("east","two","one",-1)):
        pattern = lane + r" (\d+) ([-.\d]+) ([-.\d]+)"
        inputs = re.findall("COURT_LINK_INPUT " + pattern,logs["server"])
        launches = re.findall("COURT_LINK_TAKEOFF " + pattern,logs["server"])
        if len(inputs)!=2 or len(launches)!=2:
            raise ValueError(f"{lane}: expected two authoritative presses and two launches")
        delay = int(launches[1][0])-int(inputs[1][0])
        if not (1<=delay<=14 and float(inputs[1][2])<0):
            raise ValueError(f"{lane}: second press was not buffered through touchdown ({delay} ticks)")
        print(f"{lane}: server buffered the second press for {delay*1000/128:.2f} ms, "
              f"relaunched at {math.hypot(*map(float,launches[1][1:])):.2f} m/s")
        press = re.search(r"COURT_BUFFER_PRESS " + lane + r" ([-.\d]+) ([-.\d]+)", logs[owner])
        if not press or not .025 < float(press[1]) < .54 or float(press[2]) >= 0:
            raise ValueError(f"{lane} did not press the second jump while descending")
        pacing = re.search(r"COURT_STRAFE_FRAMES " + lane + r" (\d+) ([.\d]+) ([.\d]+)",logs[owner])
        if not pacing or float(pacing[2])<=0 or float(pacing[3])>.16:
            raise ValueError(f"{lane} missed frames during the linked jumps")
        print(f"{lane}: {int(pacing[1])/float(pacing[2]):.1f} rendered FPS, "
              f"longest frame {float(pacing[3])*1000:.1f} ms")
        reference = None
        server_path = None
        for process,role in (("server","authority"),(owner,"owner"),(observer,"proxy")):
            marker = f"COURT_STRAFE {role} {lane} "
            rows = [tuple(map(float,line.split(marker,1)[1].split()))
                    for line in logs[process].splitlines() if marker in line]
            arcs = []
            flight = []
            for row in rows:
                if row[3] > .24:
                    flight.append(row)
                elif flight:
                    arcs.append(flight)
                    flight = []
            if len(arcs) != 2:
                raise ValueError(f"{process}/{lane} saw {len(arcs)} complete jumps")
            landmarks = []
            for index,arc in enumerate(arcs):
                peak = max(arc,key=lambda row:row[3])
                duration = arc[-1][0]-arc[0][0]
                if (len(arc)<8 or not .62<duration<.93 or not 1.05<peak[3]<1.45
                        or max(b[0]-a[0] for a,b in zip(arc,arc[1:]))>.16):
                    raise ValueError(f"{process}/{lane} incomplete arc {index+1}, duration {duration:.3f}, apex {peak[3]:.3f}")
                landmarks.extend((peak[1:4],arc[-1][1:4]))
            first, second = arcs
            start_time = next(a[0]+(.24-a[3])*(b[0]-a[0])/(b[3]-a[3])
                              for a,b in zip(rows,rows[1:]) if a[3]<=.24<b[3])
            path = [position_at(rows,start_time+i*.05) for i in range(34)]
            if role=="authority":
                coast = [row for row in first if .55<=row[0]-start_time<=.75]
                if len(coast)<3:
                    raise ValueError(f"{lane} has too few authoritative coast samples")
                gain = math.hypot(*coast[-1][4:6])-math.hypot(*map(float,launches[0][1:]))
                turn = math.degrees(max(row[7] for row in coast)-min(row[7] for row in coast))
                drift = max(math.dist(row[4:6],coast[-1][4:6]) for row in coast)
                if gain<.35 or turn<8 or drift>.25:
                    raise ValueError(f"{lane}: gain {gain:.2f} m/s, free look {turn:.1f} deg, velocity drift {drift:.2f} m/s")
                print(f"{lane}: air-strafe gain {gain:.2f} m/s, coast view sweep {turn:.1f} deg, velocity drift {drift:.3f} m/s")
            if not .03 < second[0][0]-first[-1][0] < .28:
                raise ValueError(f"{process}/{lane} missed the landing link")
            start, finish = first[0],second[-1]
            if sign*(finish[1]-start[1]) < 10:
                raise ValueError(f"{process}/{lane} lost the cross-court line")
            # Compare the horizontal direction through the first bend with its
            # approach, using rendered positions independently of replicated velocity.
            early = position_at(first,first[0][0]+.14)
            late = position_at(first,first[-1][0]-.14)
            if (first[-1][2]-late[1])/.14 - (early[1]-start[2])/.14 < 1.5:
                raise ValueError(f"{process}/{lane} did not turn north during the first flight")
            if reference:
                error = max(math.dist(a,b) for a,b in zip(landmarks,reference))
                if error>.95:
                    raise ValueError(f"{process}/{lane} disagrees with server landmarks by {error:.2f} m")
                errors = sorted(math.dist(a,b) for a,b in zip(path,server_path))
                print(f"{lane} {role}: aligned path p95 {errors[-2]:.3f} m, peak {errors[-1]:.3f} m")
                if errors[-1]>1.0:
                    raise ValueError(f"{process}/{lane} exceeded 1 m of aligned trajectory disagreement")
            else:
                reference = landmarks
                server_path = path
            print(f"{lane} {role}: apexes {max(a[3] for a in first):.2f}/{max(a[3] for a in second):.2f} m, "
                  f"horizontal span {sign*(finish[1]-start[1]):.2f} m")


def check_duel(logs):
    traces = [("server", "authority"), ("one", "proxy"), ("two", "owner")]
    expected = [(1,100,0,0), (1,75,0,0), (1,75,40,2), (1,75,15,2),
                (1,65,0,2), (1,40,0,2), (1,15,0,2), (1,0,0,2), (2,100,0,0)]
    for name, role in traces:
        observed = re.findall(rf"COURT_DUEL_VIEW {role} east (\d+) (\d+) (\d+) (\d+) ", logs[name])
        states = [tuple(map(int, row)) for row in observed]
        if states != expected:
            raise ValueError(f"{name} saw unexpected east life, HP, protection or suit: {states}")
    shots = re.findall(r"COURT_SHOT [^\n]+ result=(\d+)", logs["server"])
    if shots != list("013233341"):
        raise ValueError(f"Unexpected authority contact outcomes: {shots}")
    reference = None
    for name, role in (("server", "authority"), ("one", "owner"), ("two", "proxy")):
        rows = re.findall(rf"COURT_DUEL_LINE {role} west (\d+) (\d+) ([-.\d]+) ([-.\d]+) ([-.\d]+)", logs[name])
        if [row[1] for row in rows] != shots or [int(row[0]) for row in rows] != list(range(1, len(shots)+1)):
            raise ValueError(f"{name} shot sequence and outcomes: {rows}")
        endpoints = [tuple(map(float, row[2:])) for row in rows]
        if reference is None:
            reference = endpoints
        elif any(math.dist(a, b) > .01 for a, b in zip(reference, endpoints)):
            raise ValueError(f"{name} reported a shot endpoint more than one centimetre from authority")
    if not re.search(r"COURT_SHOT [^\n]+contact=South approach baffle absorbed=0 lost=0", logs["server"]):
        raise ValueError("The collinear cover shot did not stop on the south baffle")
    print("Authority, shooter and target agreed on every HP and suit transition through respawn.", flush=True)


def check_trade(logs):
    authority = logs["server"]
    lethal_ticks = re.findall(r"COURT_SHOT tick=(\d+) [^\n]+ result=4", authority)
    if len(lethal_ticks) != 2 or lethal_ticks[0] != lethal_ticks[1]:
        raise ValueError(f"Expected two lethal contacts on one physics tick, saw {lethal_ticks}")
    if len(re.findall(r"COURT_SHOT tick=", authority)) != 8:
        raise ValueError("A trigger disappeared or fired again in the next life")
    for name, log in logs.items():
        for seat in ("west", "east"):
            role = "authority" if name=="server" else "owner" if (name=="one")==(seat=="west") else "proxy"
            states = re.findall(rf"COURT_TRADE_VIEW {role} {seat} (\d+) (\d+) (\d+)", log)
            slot = "1" if seat=="west" else "2"
            expected = [("1","100","0")] + [("1",str(hp),slot) for hp in (100,75,50,25,0)] + [("2","100","0")]
            if states != expected:
                raise ValueError(f"{name} {seat} trade states: {states}")
    print(f"Both players were eliminated at tick {lethal_ticks[0]}. Both clients saw each next life.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--level", choices=("CourtSession","Blacklights"), default="CourtSession")
    parser.add_argument("--blacklights-route", action="store_true", help="verify the instrumented Blacklights bridge, drop and shuttle trial")
    parser.add_argument("--blacklights-wings", action="store_true", help="verify the upper galleries and all six tower doorways in the wing trial")
    parser.add_argument("--blacklights-perch", action="store_true", help="verify a normal-input jump onto the north viewing foothold")
    parser.add_argument("--port", type=int, default=33450)
    parser.add_argument("--logs", type=Path, help="new evidence directory (removable and network destinations receive logs after exit)")
    parser.add_argument("--check", action="store_true", help="verify both peers and a disconnect, then exit")
    parser.add_argument("--practice-round", action="store_true", help="run the prepared 45-second reactive practice round")
    parser.add_argument("--trade-check", action="store_true", help="verify simultaneous lethal contacts in the trade fixture")
    parser.add_argument("--duel-check", action="store_true", help="verify both clients in the prepared court combat trial")
    parser.add_argument("--motion-check", action="store_true", help="verify a package prepared with the movement driver")
    parser.add_argument("--maneuver-check", action="store_true", help="verify the two-player brake and steer variant")
    parser.add_argument("--strafe-check", action="store_true", help="verify two linked airborne turns from both seats")
    parser.add_argument("--rejoin-check", action="store_true", help="replace the second connection and check its spawn and the surviving world clock")
    parser.add_argument("--clock-check", action="store_true", help="measure the idle and two-player server against a monotonic clock")
    parser.add_argument("--stall-check", action="store_true", help="pause this test server twice to measure catch-up and discarded time (requires psutil)")
    parser.add_argument("--client-fps", nargs=2, type=int, metavar=("ONE", "TWO"), help="set independent FPS limits in the scripted trial after connection")
    args = parser.parse_args()
    if args.blacklights_route or args.blacklights_wings or args.blacklights_perch:
        args.level = "Blacklights"
        args.check = True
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
    if args.strafe_check and (args.motion_check or args.rejoin_check):
        parser.error("the linked-strafe fixture runs separately from the coast and rejoin fixtures")
    if args.client_fps and not (args.motion_check or args.strafe_check):
        parser.error("--client-fps applies to the scripted motion, maneuver or strafe check")
    if args.client_fps and any(fps < 1 for fps in args.client_fps):
        parser.error("client FPS limits must be positive")
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    package = args.package.resolve()
    metadata = package / "project.json"
    staged_start = metadata.is_file() and json.loads(metadata.read_text()).get("iris_local_render_ready", False)
    prefix = "IrisOnline" if (package / "IrisOnline.GameLauncher.exe").exists() else "O3DE"
    for kind in ("Server", "Game"):
        if not (package / f"{prefix}.{kind}Launcher.exe").exists():
            parser.error(f"missing {kind} launcher under {package}")
    # CrySystem writes game-thread diagnostics synchronously. Keep the live
    # user directories on a fixed disk even when archiving a run to USB.
    fixed = lambda path: ctypes.windll.kernel32.GetDriveTypeW(str(path.anchor)) == 3
    scratch = Path(tempfile.gettempdir()).resolve()
    archive = args.logs.resolve() if args.logs else None
    if archive:
        archive.mkdir(parents=True, exist_ok=False)
    if archive and fixed(archive):
        logs, archive = archive, None
    else:
        if not fixed(scratch):
            scratch = Path(os.environ["LOCALAPPDATA"]).resolve()
        if not fixed(scratch):
            parser.error("select a fixed local disk for TEMP or --logs")
        logs = Path(tempfile.mkdtemp(prefix="court-session-", dir=scratch))
    if archive:
        print(f"Evidence destination after exit: {archive}", flush=True)
    print(f"Session logs at {logs}", flush=True)
    processes = {}

    def launch(name, kind, commands):
        folder = logs / name
        folder.mkdir()
        cfg = folder / "launch.cfg"
        if kind == "Game" and (args.motion_check or args.strafe_check):
            pace = folder / "court-pacing.cfg"
            if args.client_fps:
                fps = args.client_fps[0 if name == "one" else 1]
                pace.write_text(f"sys_MaxFPS {fps}\n")
            else:
                pace.write_text("; Use normal client pacing.\n")
        cfg.write_text(commands + "\n")
        width,height=(1600,900) if args.blacklights_perch else (640,360)
        cmd = [package / f"{prefix}.{kind}Launcher.exe", "--project-user-path=" + str(folder),
               "--console-command-file=" + str(cfg), f"-r_width={width}", f"-r_height={height}", "-r_fullscreen=0"]
        if args.client_fps:
            # The server synchronizes this value at join. Set it before either
            # client renders so applying the FPS cap never rebuilds its swapchain.
            cmd.append("--regset=/O3DE/Autoexec/ConsoleCommands/vsync_interval=0")
        if kind == "Game":
            cmd.append("-rhi=vulkan")
            if staged_start and name in ("one", "two"):
                cmd.append("--regset=/Iris/Court/WaitForLocalStart=true")
            else:
                cmd.append("+connect")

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

    last_frame = None
    def collect_perch_frame(snapshot):
        nonlocal last_frame
        labels = re.findall(r"BL_PERCH_FRAME (standing|perched)",snapshot)
        if not labels: return
        source = logs/"one"/"court.png"
        try:
            stamp = source.stat().st_mtime_ns
            if stamp == last_frame: return
            data = source.read_bytes()
        except (FileNotFoundError, PermissionError):
            return
        if data.startswith(b"\x89PNG\r\n\x1a\n") and data.endswith(bytes.fromhex("49454e44ae426082")):
            (logs/f"north-{labels[-1]}.png").write_bytes(data)
            last_frame=stamp

    def wait(name, predicate, description):
        deadline = time.monotonic() + 100
        while time.monotonic() < deadline:
            snapshot = read(name)
            if args.blacklights_perch and name=="one":
                collect_perch_frame(snapshot)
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
        level = args.level.lower()
        launch("server", "Server", f"sv_port {args.port}\nsv_portRange 0\nsv_terminateOnPlayerExit false\nLoadLevel levels/{level}/{level}.spawnable")
        wait("server", lambda s: any("level load complete:" in line and level in line for line in s.lower().splitlines()), f"{args.level} to load")
        if args.clock_check:
            wait("server", lambda s: len(clock_rows(s, 0)) >= 7, "seven idle clock samples")
        for name in ("one", "two"):
            launch(name, "Game", f"cl_serveraddr 127.0.0.1\ncl_serverport {args.port}")
            if not staged_start:
                wait(name, lambda s: "CourtSession joined owner" in s, "autonomous player")
        if staged_start:
            for name in ("one", "two"):
                wait(name, lambda s: "COURT_RENDER_READY" in s, "the first completed render frame")
            print("Both local renderers completed a frame before player admission.", flush=True)
            for name in ("one", "two"):
                (logs / name / "court-connect.ready").touch()
                wait(name, lambda s: "CourtSession joined owner" in s, "autonomous player")
        for name in ("one", "two"):
            wait(name, lambda s: "CourtSession joined proxy" in s, "remote participant")
        wait("server", lambda s: s.count("CourtSession joined authority") >= 2, "two authoritative participants")
        print("Both clients own a player and see the other participant.", flush=True)
        if args.blacklights_route:
            from blacklights_routes import check
            for name, seat in (("one", "upper"), ("two", "lower")):
                wait(name, lambda s: f"BL_ROUTE_DONE {seat}" in s, f"{seat} route")
            for report in check({name: read(name) for name in processes}):
                print(report, flush=True)
        if args.blacklights_wings:
            from blacklights_wings import check
            for name, seat in (("one","upper"),("two","lower")):
                wait(name, lambda s: f"BL_WINGS_DONE {seat}" in s, f"{seat} wing circuit")
            for report in check({name: read(name) for name in processes}):
                print(report, flush=True)
        if args.blacklights_perch:
            from blacklights_wings import check_perch
            for name,seat in (("one","upper"),("two","lower")):
                wait(name,lambda s:f"BL_PERCH_DONE {seat}" in s,f"{seat} perch trial")
            for report in check_perch({name:read(name) for name in processes}):
                print(report,flush=True)
            if (logs/"north-standing.png").read_bytes()==(logs/"north-perched.png").read_bytes():
                raise ValueError("The two eye heights produced identical capture files")
        if args.practice_round:
            for name, seat in (("one", "west"), ("two", "east")):
                wait(name, lambda s: f"COURT_PRACTICE_DONE {seat}" in s, "the end of independent play")
            print("Both practice seats finished the round.", flush=True)
        if args.duel_check:
            for name, seat in (("one", "west"), ("two", "east")):
                wait(name, lambda s: f"COURT_DUEL_DONE {seat}" in s, f"{seat} duel and respawn")
            check_duel({name: read(name) for name in processes})
        if args.trade_check:
            for name, seat in (("one", "west"), ("two", "east")):
                wait(name, lambda s: f"COURT_TRADE_DONE {seat}" in s, "two eliminations and both next lives")
            check_trade({name: read(name) for name in processes})
        if args.strafe_check:
            for name in ("one","two"):
                wait(name, lambda s: "COURT_STRAFE_DONE" in s, "two linked air strafes")
            time.sleep(.5)
            check_strafes({name: read(name) for name in processes})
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
        if args.check or args.motion_check or args.clock_check or args.strafe_check or args.duel_check or args.trade_check or args.practice_round:
            wait("two", lambda s: s.count("CourtSession sample") >= 4, "independent transform samples")

            def disconnect(departing, survivor):
                left = read(survivor).count("CourtSession left proxy")
                removed = read("server").count("CourtSession left authority")
                stop(processes[departing])
                wait(survivor, lambda s: s.count("CourtSession left proxy") > left, "remote player removal")
                wait("server", lambda s: s.count("CourtSession left authority") > removed, "authority removal")

            disconnect("two", "one")
            print("Disconnect propagated to the server and surviving client.", flush=True)
            if args.rejoin_check:
                for departed, survivor, replacement in (("two", "one", "replacement"), ("one", "replacement", "replacement_west")):
                    if departed == "one":
                        disconnect(departed, survivor)
                    prior = clock_rows(read("server"), 2)[-1][0]
                    joined = read(survivor).count("CourtSession joined proxy")
                    prior_spawns = initial_positions(read("server"), "authority")
                    launch(replacement, "Game", f"cl_serveraddr 127.0.0.1\ncl_serverport {args.port}")
                    wait(replacement, lambda s: "CourtSession sample proxy" in s and "CourtSession sample owner" in s, "owner and peer observations")
                    wait(survivor, lambda s: s.count("CourtSession joined proxy") > joined, "replacement peer")
                    wait("server", lambda s: len([row for row in clock_rows(s, 2) if row[0] > prior]) >= 5, "five more seconds with two players")
                    fresh = initial_positions(read("server"), "authority")[len(prior_spawns):]
                    if len(fresh) != 1:
                        raise ValueError(f"{replacement} expected one new authoritative spawn, received {fresh}")
                    seat = fresh[0]
                    check_first_pose(read(departed), seat, departed)
                    check_first_pose(read(replacement), seat, replacement)
                    if args.motion_check:
                        check_activation_trace(read(replacement), seat, replacement)
                    ticks = [int(m[1]) for m in CLOCK.finditer(read("server"))]
                    if clock_rows(read("server"), 3) or any(b-a != 128 for a,b in zip(ticks,ticks[1:])):
                        raise ValueError("world clock or registration gap during reconnect")
                    print(f"{replacement}: first owner position {seat}, camera at eye height, continuous through tick {ticks[-1]}.", flush=True)
                    if args.motion_check and departed == "two":
                        check_survivor_position(read("server"), read(replacement))
        else:
            print("Close a client or press Ctrl+C here to end the playtest.", flush=True)
            while all(p.poll() is None for p in processes.values()):
                time.sleep(.5)
    finally:
        for proc in reversed(processes.values()):
            stop(proc)
        if archive:
            shutil.copytree(logs, archive, dirs_exist_ok=True)
            shutil.rmtree(logs)
            print(f"Archived session at {archive}", flush=True)


if __name__ == "__main__":
    main()
