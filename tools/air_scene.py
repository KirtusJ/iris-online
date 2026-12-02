"""Prepare a disposable O3DE project and verify airborne motion from its game log."""
import argparse
import math
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
TRIALS = ("straight", "look_held", "look_release", "steer", "brake", "ground_after")


def prepare(destination, session=False, maneuvers=False, strafes=False, duel=False, trade=False, practice=False, seed=17317, landing_seat=None, manual_seat=None, cover_seat=None, observe_cover=False, blacklights=False, wings=False, perch=False):
    if landing_seat and (not practice or landing_seat not in ("west", "east")):
        raise ValueError("Choose --practice and a west or east landing seat")
    if manual_seat and (not practice or manual_seat not in ("west", "east") or manual_seat == landing_seat):
        raise ValueError("Choose --practice and a manual seat without a shot timing rule")
    if cover_seat and (not practice or cover_seat not in ("west", "east") or cover_seat == manual_seat):
        raise ValueError("Choose a reactive practice seat to seek cover")
    if observe_cover and not practice:
        raise ValueError("Sightline sampling requires a practice project")
    destination = destination.resolve()
    if destination.exists():
        raise ValueError(f"choose a new directory for the test project: {destination}")
    files = subprocess.check_output(["git", "-c", "safe.directory=" + ROOT.as_posix(), "ls-files", "-z"], cwd=ROOT)
    if not files:
        raise ValueError("prepare the scene test from a Git checkout")
    destination.mkdir(parents=True)
    for name in files.decode().split("\0"):
        if name:
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)
    if blacklights or wings or perch:
        script = destination / "Scripts/blacklights.lua"
        body = script.read_text().rstrip()
        if not body.endswith("return Arcade"):
            raise ValueError("expected the Blacklights participant script")
        if wings or perch:
            from blacklights_wings import fixture as wing_fixture
            fixture=wing_fixture(perch=perch)
        else:
            fixture=(ROOT/"tools/blacklights_route.test").read_text()
        script.write_text(body.removesuffix("return Arcade")+fixture+"\nreturn Arcade\n")
        return
    if session or maneuvers or strafes or duel or trade or practice:
        script = destination / "Scripts/participant.lua"
        content = script.read_text().rstrip()
        if not content.endswith("return Participant"):
            raise ValueError("expected the session participant")
        fixture = "session_motion.test"
        if practice:
            fixture = "court_practice.test"
        elif duel:
            fixture = "court_duel.test"
        elif trade:
            fixture = "court_trade.test"
        elif strafes:
            fixture = "court_strafes.test"
        driver = (ROOT / "tools" / fixture).read_text()
        if practice:
            driver = f"Participant.practiceSeed = {seed}\n" + driver
            if manual_seat:
                driver = f'Participant.manualSeat = "{manual_seat}"\n' + driver
            if cover_seat:
                driver = f'Participant.coverSeat = "{cover_seat}"\n' + driver
            if landing_seat:
                timing = (ROOT / "tools/court_shot_timing.test").read_text()
                driver += f'\nParticipant.landingSeat = "{landing_seat}"\n' + timing
            if observe_cover:
                driver += "\n" + (ROOT / "tools/court_sightlines.test").read_text()
        if maneuvers:
            driver = "Participant.testManeuvers = true\n" + driver
        script.write_text(content.removesuffix("return Participant") + driver + "\nreturn Participant\n")
        return
    script = destination / "Scripts/walk.lua"
    source = script.read_text(encoding="utf-8")
    if not source.rstrip().endswith("return Walk"):
        raise ValueError("controller must export Walk")
    probe = (ROOT / "tools/air_scene_probe.test").read_text(encoding="utf-8")
    script.write_text(source.rstrip().removesuffix("return Walk") + probe + "\nreturn Walk\n",
                      encoding="utf-8")
    print(f"Test project ready in {destination}")


def velocity(rows, start, end, heading):
    # Fixed-step PhysX positions can repeat across render ticks. Fit displacement
    # over the whole interval instead of dividing one frame by its duration.
    points = [r for r in rows if start <= r[0] <= end]
    if len(points) < 3 or points[-1][0] - points[0][0] < 0.10:
        raise ValueError(f"too few physics samples between {start} and {end} seconds")
    center = sum(r[0] for r in points) / len(points)
    variance = sum((r[0] - center) ** 2 for r in points)
    vx, vy, vz = [sum((r[0] - center) * r[i] for r in points) / variance for i in (2, 3, 4)]
    hx, hy = heading
    return (vx * hx + vy * hy, -vx * hy + vy * hx, vz)


def check(log):
    text = log.read_text(encoding="utf-8", errors="replace")
    if "IRIS_MOTION_DONE" not in text or "root spawnable" not in text:
        raise ValueError("the game log contains no completed scene test")
    trials = {name: {"flight": [], "land": []} for name in TRIALS}
    for line in text.splitlines():
        if "IRIS_SAMPLE," in line:
            name, phase, *fields = line.split("IRIS_SAMPLE,", 1)[1].split(",")
            if phase in ("flight", "land"):
                trials[name][phase].append(tuple(float(v) for v in fields))

    for name, phases in trials.items():
        flight = phases["flight"]
        air = [r for r in flight if r[5] == 0]
        land = [r for r in phases["land"] if r[5] == 1]
        if not air or not land or max(r[4] for r in air) - flight[0][4] < 0.65:
            raise ValueError(f"{name}: a jump and landing were not observed")
        hx, hy = flight[0][6:8]
        length = math.hypot(hx, hy)
        heading = hx / length, hy / length
        cx, cy = air[-1][6:8]
        if name != "straight" and abs((cx * heading[0] + cy * heading[1]) / math.hypot(cx, cy)) > 0.13:
            raise ValueError(f"{name}: the camera did not turn through a quarter turn")
        late = velocity(air, 0.62, 0.82, heading)
        if name == "steer":
            mid = velocity(air, 0.35, 0.56, heading)
            passed = 0.15 < mid[1] < 2 and 2.5 < mid[0] < 4.9 and late[1] > mid[1] + 0.8 and late[0] < mid[0] - 0.8
        elif name == "brake":
            mid = velocity(air, 0.35, 0.56, heading)
            passed = 0.5 < mid[0] < 4.3 and math.hypot(*late[:2]) < 0.08 and late[2] < -0.5
        else:
            passed = 4.4 < late[0] < 5.6 and abs(late[1]) < 0.35
        if name == "ground_after":
            ground = velocity(land, 0.04, 0.22, heading)
            passed = passed and 4.2 < ground[1] < 5.8 and abs(ground[0]) < 0.4
        if not passed:
            raise ValueError(f"{name}: unexpected trajectory, late velocity {late}")
        print(f"{name:12s}  launch {late[0]:6.2f}  left {late[1]:6.2f}  vertical {late[2]:6.2f} m/s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("prepare")
    prep.add_argument("destination", type=Path)
    trial = prep.add_mutually_exclusive_group()
    prep.add_argument("--landing-seat", choices=("west", "east"), help="defer this practice seat's airborne shots until landing")
    prep.add_argument("--manual-seat", choices=("west", "east"), help="give this practice seat ordinary manual control")
    prep.add_argument("--cover-seat", choices=("west", "east"), help="let this reactive seat seek the south baffle after damage")
    prep.add_argument("--observe-cover", action="store_true", help="log server eye-to-torso sightlines eight times per second")
    prep.add_argument("--seed", type=int, default=17317, help="random stream for the reactive practice controllers")
    trial.add_argument("--practice", action="store_true", help="prepare an independent two-seat practice round")
    trial.add_argument("--trade", action="store_true", help="prepare the simultaneous elimination trial")
    trial.add_argument("--duel", action="store_true", help="prepare the two-client combat contact trial")
    trial.add_argument("--session", action="store_true")
    trial.add_argument("--blacklights-route", action="store_true", help="prepare the two-floor bridge and court route test")
    trial.add_argument("--blacklights-wings", action="store_true", help="prepare the gallery and tower circuit")
    trial.add_argument("--blacklights-perch", action="store_true", help="prepare the two-player sightline and jump onto the north foothold")
    trial.add_argument("--maneuvers", action="store_true", help="prepare the two-player brake and steer trial")
    trial.add_argument("--strafes", action="store_true", help="prepare the two-player linked air-strafe trial")
    commands.add_parser("check").add_argument("log", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.destination, args.session, args.maneuvers, args.strafes, args.duel, args.trade, args.practice, args.seed, args.landing_seat, args.manual_seat, args.cover_seat, args.observe_cover, args.blacklights_route, args.blacklights_wings, args.blacklights_perch)
    else:
        check(args.log)
