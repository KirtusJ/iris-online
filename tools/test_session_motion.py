"""Engine-independent regression tests for the multiplayer log verifier.

These synthetic fixtures exercise the checker, not O3DE or network physics.
Run with python -m unittest discover -s tools -p test_session_motion.py.
"""
import contextlib
import io
import math
import unittest

from session import check_motion


TRACKS = (("server", "authority", "west"), ("server", "authority", "east"),
          ("one", "owner", "west"), ("one", "proxy", "east"),
          ("two", "owner", "east"), ("two", "proxy", "west"))


def rows(role, lane, maneuvers=False):
    start = (10 if lane == "west" else 16) + {"owner": 0, "authority": 0.1, "proxy": -0.2}[role]
    x0 = -2 if lane == "west" else 2
    result = []
    for i in range(5, 441):
        t = i/20
        age = max(0, t-start)
        flight = max(0, age-0.4)
        z = 0.05 + max(0, 5.6*flight-6.5*flight**2)
        if maneuvers and lane == "east":
            x = x0-min(4.45, 5*age)
            y = -8+min(1.7, 3*max(0, age-0.55))
        else:
            x = x0
            y = -8+min(3.5 if maneuvers else (6.0 if lane == "west" else 0.83), 5*age)
        result.append((t, x, y, z))
    return result


def fixture(maneuvers=False, mutate=None):
    logs = {process: [] for process in ("server", "one", "two")}
    for process, role, lane in TRACKS:
        track = rows(role, lane, maneuvers)
        if mutate:
            track = mutate(process, role, lane, track)
        logs[process].extend(
            f"COURT_MOTION {role} {lane} " + " ".join(f"{v:.3f}" for v in row)
            for row in track)
    for lane, owner in (("west", "one"), ("east", "two")):
        logs["server"].extend(f"COURT_PLAYER_STEP {lane} {128*i} 0.0078125 {30*i}" for i in range(1, 7))
        command = ("0 0 1 1 0.00" if lane == "west" else "0 0 1 2 0.00") if maneuvers else "0 0 1 1 1.57"
        logs["server"].append(f"COURT_COMMAND authority {lane} 20.0 {command}")
        logs[owner].extend((f"COURT_RENDER {lane} 60 1.0000", f"COURT_DRIVER_DONE {lane}"))
    logs["two"].extend(("COURT_EXTERNAL_ACTION owner east 5.400 Left press",
                        "COURT_EXTERNAL_ACTION owner east 7.150 Left release",
                        "COURT_COMMAND owner east 1.000 0 0 0 0 0.00"))
    return {process: "\n".join(lines) for process, lines in logs.items()}


def replace_track(target, change):
    return lambda process, role, lane, track: change(track) if (process, role, lane) == target else track


class MotionVerifierTests(unittest.TestCase):
    def check(self, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()):
            check_motion(fixture(**kwargs), kwargs.get("maneuvers", False), (60, 60))

    def test_valid_coast_and_maneuver(self):
        self.check()
        self.check(maneuvers=True)

    def test_stationary_trace_rejected_for_every_role(self):
        for target in TRACKS:
            with self.subTest(target=target), self.assertRaises(ValueError):
                self.check(mutate=replace_track(target, lambda track: [(t, *track[0][1:]) for t, *_ in track]))

    def test_proxy_jump_then_endpoint_teleport_rejected(self):
        # Previously accepted: correct height, lane and final pose, but the
        # observer never displayed horizontal travel between spawn and finish.
        def freeze(track):
            _, x0, y0, _ = track[0]
            return [(t, x0, y0, z) if i < len(track)-1 else (t, x, y, z)
                    for i, (t, x, y, z) in enumerate(track)]
        for target in (("two", "proxy", "west"), ("one", "proxy", "east")):
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, "proxy:"):
                self.check(mutate=replace_track(target, freeze))

    def test_endpoint_teleport_at_movement_onset_rejected(self):
        def teleport(track):
            _, x0, y0, _ = track[0]
            _, xf, yf, _ = track[-1]
            return [(t, xf, yf, z) if math.hypot(x-x0, y-y0) > 0 else (t, x, y, z)
                    for t, x, y, z in track]
        with self.assertRaisesRegex(ValueError, "intermediate horizontal travel"):
            self.check(mutate=replace_track(("one", "proxy", "east"), teleport))

    def test_elevated_stationary_height_is_not_a_jump(self):
        with self.assertRaisesRegex(ValueError, "jump above spawn"):
            self.check(mutate=replace_track(("two", "proxy", "west"),
                       lambda track: [(t, x, y, 1.5) for t, x, y, _ in track]))

    def test_missing_or_disordered_samples_rejected(self):
        target = ("two", "proxy", "west")
        for change in (lambda track: [], lambda track: track[:200]+[track[199]]+track[200:],
                       lambda track: [r for r in track if not 9.9 < r[0] < 10.4]):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.check(mutate=replace_track(target, change))

    def test_nonfinite_sample_rejected(self):
        target = ("two", "proxy", "west")
        with self.assertRaisesRegex(ValueError, "non-finite"):
            self.check(mutate=replace_track(target,
                       lambda track: track[:10]+[(track[10][0], float("nan"), -8, 0.05)]+track[11:]))

    def test_single_matching_endpoint_is_not_settling(self):
        target = ("two", "proxy", "west")
        with self.assertRaisesRegex(ValueError, "settled landing"):
            self.check(mutate=replace_track(target,
                       lambda track: track[:-10]+[(r[0], r[1], r[2]-0.5, r[3]) for r in track[-10:-1]]+[track[-1]]))


if __name__ == "__main__":
    unittest.main()
