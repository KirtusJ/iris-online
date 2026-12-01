"""Engine-independent regression tests for the multiplayer log verifier.

These synthetic fixtures exercise the checker, not O3DE or network physics.
Run with python -m unittest discover -s tools -p test_session_motion.py.
"""
import contextlib
import io
import math
import unittest

from session import check_damage, check_motion, shifted_agreement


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
        vertical = max(0, t-7.75)
        z = 0.05 + max(0, 5.6*flight-6.5*flight**2, 5.6*vertical-6.5*vertical**2)
        if maneuvers and lane == "east":
            x = x0-min(8.4, 9*age)
            y = -8+min(1.7, 3*max(0, age-0.55))
        else:
            x = x0
            y = -8+min(6.4 if maneuvers else (11.2 if lane == "west" else 0.83), 9*age)
        if lane == "west" and not maneuvers:
            x = x0 - math.tan(math.radians(4)) * (y+8)
        if maneuvers and age >= 0.85:
            z = max(z, 1.226 if lane == "west" else 0.48)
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
    for i in range(25):
        logs["server"].append(f"COURT_STRIDE {i} {7.5 + i / 20:.3f} 0.00")
    logs["server"].append("COURT_STRIDE 25 10.20 5.60")
    if not maneuvers:
        logs["one"].append("COURT_COAST_HEADING west 4")
    for process, role, lane in TRACKS:
        x = -2 if lane == "west" else 2
        for serial in (1, 2):
            logs[process].append(f"COURT_LINE {role} {lane} {serial} {x} -8 1 {x} -7.55 0")
    for lane, owner in (("west", "one"), ("east", "two")):
        logs["server"].extend(f"COURT_PLAYER_STEP {lane} {128*i} 0.0078125 {30*i}" for i in range(1, 7))
        command = ("0 0 2 1 0.00" if lane == "west" else "0 0 2 2 0.00") if maneuvers else ("0 0 2 1 1.64" if lane == "west" else "0 0 2 1 1.57")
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


def near_teleport(track):
    """Stay at spawn until onset, show one midpoint sample, then the endpoint."""
    _, x0, y0, _ = track[0]
    _, xf, yf, _ = track[-1]
    onset = next(t for t, x, y, _ in track if math.hypot(x-x0, y-y0) > 0.3)
    return [(t, x0, y0, z) if t < onset else
            (t, (x0+xf)/2, (y0+yf)/2, z) if t < onset + 0.05 else (t, xf, yf, z)
            for t, x, y, z in track]


def warp(track, clock):
    """Replay the path after onset on a remapped clock: position(onset + clock(s))."""
    _, x0, y0, _ = track[0]
    onset = next(t for t, x, y, _ in track if math.hypot(x-x0, y-y0) > 0.01)
    def at(t):
        if t > track[-1][0]:
            return track[-1][1:]
        for a, b in zip(track, track[1:]):
            if a[0] <= t <= b[0]:
                w = (t-a[0])/(b[0]-a[0])
                return tuple(a[i]+w*(b[i]-a[i]) for i in (1, 2, 3))
        return track[0][1:]
    return [(t, *at(onset + clock(t-onset))) if t >= onset else (t, x, y, z) for t, x, y, z in track]


def faster(track, factor=3.0):
    """Replay the same path after onset at a multiple of its speed."""
    _, x0, y0, _ = track[0]
    onset = next(t for t, x, y, _ in track if math.hypot(x-x0, y-y0) > 0.01)
    def at(t):
        for a, b in zip(track, track[1:]):
            if a[0] <= t <= b[0]:
                w = (t-a[0])/(b[0]-a[0])
                return tuple(a[i]+w*(b[i]-a[i]) for i in (1, 2, 3))
        return track[-1][1:]
    return [(t, *at(onset + (t-onset)*factor)) if t >= onset else (t, x, y, z) for t, x, y, z in track]


class CombinedObservationTests(unittest.TestCase):
    """Each fixture row is individually plausible; the combination is not."""

    def check(self, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()):
            check_motion(fixture(**kwargs), kwargs.get("maneuvers", False), (60, 60))

    def test_observer_single_midpoint_teleport_rejected(self):
        # Previously accepted: one intermediate sample satisfied the travel check.
        with self.assertRaisesRegex(ValueError, "implausible horizontal speed"):
            self.check(mutate=replace_track(("two", "proxy", "west"), near_teleport))

    def test_authority_single_midpoint_teleport_rejected(self):
        # The west lane travels 11 m, so a jump between two samples is far beyond
        # any running speed. (The 0.83 m east coast lane is too short for this
        # test: its "teleport" is an ordinary 8 m/s step.)
        with self.assertRaisesRegex(ValueError, "implausible horizontal speed"):
            self.check(mutate=replace_track(("server", "authority", "west"), near_teleport))

    def test_observer_path_diverging_from_authority_rejected(self):
        # Previously accepted: the observer RMS was printed (3.7 m) but never bounded.
        with self.assertRaisesRegex(ValueError, "observed path exceeded"):
            self.check(mutate=replace_track(("two", "proxy", "west"), lambda t: faster(t, 2.0)))

    def test_observer_timing_mutation_rejected_like_owner(self):
        # The same mutation was rejected for the owner and accepted for the
        # observer before the observer budget existed.
        pause = lambda t: warp(t, lambda s: s if s < 0.05 else 0.05 if s < 0.55 else s - 0.5)
        for target in (("one", "owner", "west"), ("two", "proxy", "west")):
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, "path exceeded"):
                self.check(mutate=replace_track(target, pause))

    def test_brief_observer_freeze_rejected_by_peak(self):
        # A 0.15 s freeze with a smooth catch-up stays under the RMS budget and
        # the speed limit; only the peak bound sees it.
        freeze = lambda s: s if s < 0.5 else 0.5 if s < 0.65 else 0.5 + (s-0.65)*1.25 if s < 1.25 else s
        with self.assertRaisesRegex(ValueError, "peak 1.3"):
            self.check(mutate=replace_track(("two", "proxy", "west"), lambda t: warp(t, freeze)))

    def test_interpolation_like_observer_accepted(self):
        # Constant delivery delay and modest playback drift are not path errors.
        for change in (lambda t: [(a + 0.15, *rest) for a, *rest in t],
                       lambda t: warp(t, lambda s: s * 0.95),
                       lambda t: warp(t, lambda s: s * 1.05)):
            with self.subTest(change=change):
                self.check(mutate=replace_track(("two", "proxy", "west"), change))

    def test_copied_observation_is_a_documented_limit(self):
        # The checker validates what each log reports, not where it came from.
        # A proxy track copied from the owner remains acceptable to it; provenance
        # needs process-level evidence (separate clocks, ids), not this checker.
        tracks = fixture()
        owner = [l for l in tracks["one"].splitlines() if l.startswith("COURT_MOTION owner west ")]
        copied = [l.replace("owner west", "proxy west") for l in owner]
        two = [l for l in tracks["two"].splitlines() if not l.startswith("COURT_MOTION proxy west ")]
        tracks["two"] = "\n".join(two + copied)
        with contextlib.redirect_stdout(io.StringIO()):
            check_motion(tracks, False, (60, 60))


def accelerating(offset=0.0, lateral=0.0, rate=1.0, step=0.055):
    """A capsule accelerating from rest along +y at 9 m/s^2 to 12 m/s, sampled every step s."""
    def y(t):
        t = max(0.0, (t - offset) * rate)
        return 4.5*t*t if t < 12/9 else 8.0 + 12*(t - 12/9)
    return [(i*step, lateral, y(i*step) - 8, 0.0) for i in range(int(3.0/step))]


class ShiftedAgreementTests(unittest.TestCase):
    """The reported-only shift separates a constant time offset from path error."""

    def test_constant_offset_is_absorbed(self):
        ref, late = accelerating(), accelerating(offset=0.04)
        shift, rms, _ = shifted_agreement(ref, 0.3, late, 0.3)
        self.assertAlmostEqual(shift, 0.04, delta=0.003)
        self.assertLess(rms, 0.01)

    def test_lateral_error_survives_the_shift(self):
        shift, rms, peak = shifted_agreement(accelerating(), 0.3, accelerating(lateral=0.3), 0.3)
        self.assertAlmostEqual(rms, 0.3, delta=0.005)
        self.assertAlmostEqual(peak, 0.3, delta=0.005)

    def test_rate_error_is_not_absorbed(self):
        _, rms, peak = shifted_agreement(accelerating(), 0.3, accelerating(rate=1.1), 0.3)
        self.assertGreater(peak, 0.5)
        self.assertGreater(rms, 0.25)


def damage_fixture(hits=((1, 75.0), (2, 50.0)), shooter="[11]", target="[22]",
                   finals=None, accepted=(1, 2)):
    final = {"west": "100.0 0 2 2", "east": "50.0 2 0 0"}
    final.update(finals or {})
    server = ["COURT_ID authority west [11]", "COURT_ID authority east [22]"]
    server += [f"COURT_LINE authority west {s} -2 -8 1.6 2 -8 0.9" for s in accepted]
    server += [f"COURT_LINE authority east {s} 2 -8 1.6 2 -7.55 0" for s in (1, 2)]
    server += [f"COURT_HIT {shooter} {s} {target} {h:.1f} {600 + 100*i}" for i, (s, h) in enumerate(hits)]
    server += [f"COURT_HEALTH authority west 9.0 {final['west']}", f"COURT_HEALTH authority east 9.0 {final['east']}"]
    one = [f"COURT_HEALTH owner west 9.0 {final.get('one west', final['west'])}",
           f"COURT_HEALTH proxy east 9.0 {final.get('one east', final['east'])}"]
    two = [f"COURT_HEALTH proxy west 9.0 {final.get('two west', final['west'])}",
           f"COURT_HEALTH owner east 9.0 {final.get('two east', final['east'])}"]
    return {"server": "\n".join(server), "one": "\n".join(one), "two": "\n".join(two)}


class DamageVerifierTests(unittest.TestCase):
    """The hit checker must reject records that are individually plausible."""

    def check(self, logs):
        with contextlib.redirect_stdout(io.StringIO()):
            check_damage(logs)

    def test_valid_trial(self):
        self.check(damage_fixture())

    def test_rejections(self):
        cases = {
            "applied more than once": damage_fixture(hits=((1, 75.0), (1, 50.0))),
            "never accepted": damage_fixture(hits=((1, 75.0), (3, 50.0))),
            "server recorded 1 hits": damage_fixture(hits=((1, 75.0),)),
            "unexpected hit": damage_fixture(target="[11]"),
            "left 60.0 health": damage_fixture(hits=((1, 75.0), (2, 60.0))),
            "one proxy east ended": damage_fixture(finals={"one east": "75.0 1 0 0"}),
            "two proxy west ended": damage_fixture(finals={"two west": "100.0 0 1 1"}),
        }
        for message, logs in cases.items():
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                self.check(logs)

    def test_east_shooter_rejected(self):
        with self.assertRaisesRegex(ValueError, "unexpected hit"):
            self.check(damage_fixture(shooter="[22]", target="[11]"))


if __name__ == "__main__":
    unittest.main()
