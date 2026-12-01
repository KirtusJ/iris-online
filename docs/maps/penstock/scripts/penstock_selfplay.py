"""PENSTOCK self-play: Search & Destroy bots on the map's own movement graph and sightlines.

    python3 penstock_selfplay.py TACTICAL.npz OUT.json [ROUNDS_PER_CELL] [TTK_SCALE] [REACTION]

A model, not play. Movement uses the checker's shortest-path travel times between lattice points; engagements need real line of sight
(eye 1.6 m to chest 0.9 m, from the collision mesh). The combat numbers are Z4's assumptions and are varied in the sensitivity runs:
time to kill = TTK_SCALE * (0.6 s + distance / 25 m/s), a reaction delay before firing (shorter for a player who is holding still), and a
pre-aim bonus after the Plunge splash. Rules are PENSTOCK's (PENSTOCK_Decisions.md): 90 s pre-plant, 4 s plant, 45 s fuse, 6 s defuse.

The attack plans and defense setups are played as a full matrix, and the zero-sum game is solved by fictitious play. Reports: win rates,
the equilibrium mix, plants per site, retakes, the Plunge and the Riser in use, round length, and closeness.
"""
import json
import math
import sys

import numpy as np

G = np.load(sys.argv[1])
OUT = sys.argv[2]
N_ROUNDS = int(sys.argv[3]) if len(sys.argv) > 3 else 120
TTK_SCALE = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0
REACT = float(sys.argv[5]) if len(sys.argv) > 5 else 0.30
pos, T, V = G["pos"], G["T"], G["V"]
inA, inB = G["inA"], G["inB"]
L = len(pos)
DT = 0.1
PRE, PLANT, FUSE, DEFUSE = 90.0, 4.0, 45.0, 6.0
VIS = V | V.T
HD = np.linalg.norm(pos[:, None, :2] - pos[None, :, :2], axis=2)
# neighbours: short walks, plus falls and hops (longer in time, short in plan): the drop into the Plunge is one step
NEAR = [np.where((T[i] > 0) & ((T[i] <= 0.75) | ((T[i] <= 3.0) & (HD[i] <= 4.5))))[0] for i in range(L)]


def node(x, y, z, tol=2.5):
    d = np.linalg.norm(pos[:, :2] - np.array([x, y]), axis=1) + 4 * np.maximum(np.abs(pos[:, 2] - z) - tol, 0)
    return int(np.argmin(d))


PLUNGE = (pos[:, 0] >= 53.3) & (pos[:, 0] <= 57.4) & (pos[:, 1] >= -22.7) & (pos[:, 1] <= -17.3)
RISER = (np.hypot(pos[:, 0] - 46, pos[:, 1] + 20) <= 7.6) & (pos[:, 2] > 8.5) & (pos[:, 2] < 15.5)
WELLZONE = (pos[:, 0] >= 33) & (pos[:, 0] <= 62) & (pos[:, 1] >= -34.5) & (pos[:, 1] <= -9.5) & (pos[:, 2] < -5)
_ok = np.isfinite(T[G["atk"]]).all(axis=0) & np.isfinite(T[G["dfn"]]).all(axis=0) & np.isfinite(T[:, G["dfn"]]).all(axis=1)
SITE = {"A": np.where(inA & _ok)[0], "B": np.where(inB & _ok)[0]}   # plant points reachable by both sides (not cover tops)
STAGE = {"hall": node(0, -6, 0), "tail": node(0, -26, -6), "sump": node(25, -28, -6), "jib": node(24, 4, 12),
         "bridge": node(31, -13, 8), "yard": node(30, -1, 0), "ramp": node(30, -7, -1), "control": node(66, 0, 8),
         "gantry": node(5, 4, 12), "forecourt": node(-33, -6, 0)}
# attack plans: per attacker, a list of waypoints ending at a site
PLANS = {
    "B_tailrace": [["tail", "sump", "B"]] * 3,
    "B_split": [["tail", "sump", "B"], ["tail", "sump", "B"], ["hall", "yard", "ramp", "B"]],
    "A_jib": [["gantry", "jib", "A"]] * 3,
    "A_spiral": [["hall", "bridge", "A"]] * 3,
    "A_split": [["gantry", "jib", "A"], ["hall", "bridge", "A"], ["hall", "bridge", "A"]],
    "mid_then_weak": [["gantry"], ["hall"], ["hall", "yard"]],
    "fake_B_hit_A": [["tail", "sump"], ["hall", "bridge"], ["hall", "bridge"]],
}


def holds(site, k, rng):
    pts = SITE[site]
    cand = np.where(VIS[:, pts].any(axis=1) & (np.abs(pos[:, 2] - pos[pts[0], 2]) < 3) &
                    (np.linalg.norm(pos[:, :2] - pos[pts].mean(axis=0)[:2], axis=1) < 16))[0]
    return list(rng.choice(cand, size=k, replace=len(cand) < k))


DEFENSES = {"2B_1A": ["B", "B", "A"], "1B_2A": ["B", "A", "A"], "3B": ["B", "B", "B"], "1B_1A_1control": ["B", "A", "control"]}


def step_toward(i, goal):
    """Advance along a true shortest path: the farthest lattice point (<= 1.2 s away) whose times add up to the direct time."""
    if i == goal:
        return i, 0.0
    row = T[i]
    if 0 < row[goal] <= 1.2:
        return int(goal), float(row[goal])
    on_path = (row > 0) & (row <= 1.2) & (row + T[:, goal] <= T[i, goal] + 0.15)
    cand = np.where(on_path)[0]
    if len(cand) == 0:
        cand = np.where((row > 0) & (row <= 3.0) & (T[:, goal] < T[i, goal]))[0]
        if len(cand) == 0:
            return i, DT
        j = cand[int(np.argmin(row[cand] + T[cand, goal]))]
    else:
        j = cand[int(np.argmax(row[cand]))]
    return int(j), float(row[j])


class Agent:
    def __init__(s, team, at):
        s.team, s.at, s.hp, s.alive, s.wait, s.seen, s.still = team, at, 1.0, True, 0.0, {}, 0.0
        s.plan, s.goal, s.prev = [], at, at
        s.used_plunge = s.used_riser = False


def ttk(d):
    return TTK_SCALE * (0.6 + d / 25.0)


def play(plan, defense, rng):
    atk = [Agent("atk", int(rng.choice(G["atk"]))) for _ in range(3)]
    dfn = [Agent("dfn", int(rng.choice(G["dfn"]))) for _ in range(3)]
    for a, path in zip(atk, PLANS[plan]):
        a.plan = list(path)
    for d, where in zip(dfn, DEFENSES[defense]):
        d.goal = holds(where, 1, rng)[0] if where in ("A", "B") else STAGE["control"]
        d.home = where
    carrier, device_at = atk[0], None
    t, planted, plant_t, plant_site, plant_node, progress, defuse = 0.0, False, None, None, None, 0.0, 0.0
    retake, splash_until, contact_site, kills = False, {}, None, []
    decided_site = None
    while True:
        t += DT
        alive_a = [a for a in atk if a.alive]
        alive_d = [d for d in dfn if d.alive]
        if not alive_a and not (planted):
            return "dfn", t, dict(planted=planted, site=plant_site, retake=retake, kills=kills)
        if not alive_d:
            return "atk", t, dict(planted=planted, site=plant_site, retake=retake, kills=kills)
        if not planted and t > PRE:
            return "dfn", t, dict(planted=False, site=None, retake=False, timeout=True)
        if planted and t - plant_t > FUSE:
            return "atk", t, dict(planted=True, site=plant_site, retake=retake, kills=kills)
        # ---- attack decisions
        if plan == "mid_then_weak" and decided_site is None and t > 25:
            seen_at = {"A": 0, "B": 0}
            for d in alive_d:
                if any(d in a.seen for a in alive_a):
                    seen_at["A" if pos[d.at, 2] > 10 else "B"] += 1
            decided_site = "A" if seen_at["A"] <= seen_at["B"] and rng.random() < 0.6 else "B"
            for a in alive_a:
                a.plan = ["B"] if decided_site == "B" else ["bridge", "A"]
        if plan == "fake_B_hit_A" and decided_site is None and t > 22:
            decided_site = "A"
            for a in alive_a:
                a.plan = ["bridge", "A"] if pos[a.at, 2] > -3 else ["sump", "hall", "bridge", "A"]
        for a in alive_a:
            if planted:
                a.goal = a.post if hasattr(a, "post") else a.at
                continue
            if a.wait > 0:
                continue
            if a.plan:
                tgt = a.plan[0]
                if tgt in ("A", "B"):
                    if a is carrier or device_at is None:
                        a.goal = int(SITE[tgt][len(SITE[tgt]) // 2]) if a is carrier else holds(tgt, 1, rng)[0] if a.goal == a.at else a.goal
                    if a is not carrier and device_at is not None:
                        a.goal = device_at
                else:
                    a.goal = STAGE[tgt]
                if a.at == a.goal and tgt not in ("A", "B"):
                    a.plan.pop(0)
        # pick up a dropped device
        if device_at is not None:
            for a in alive_a:
                if a.at == device_at:
                    carrier, device_at = a, None
                    break
        # ---- plant / defuse
        if not planted and carrier.alive and (inA[carrier.at] or inB[carrier.at]) and device_at is None:
            progress += DT
            carrier.goal = carrier.at
            if progress >= PLANT:
                planted, plant_t, plant_site, plant_node = True, t, "A" if inA[carrier.at] else "B", carrier.at
                for a in alive_a:
                    cand = np.where(VIS[:, plant_node] & (T[a.at] < 6) & (np.abs(pos[:, 2] - pos[plant_node, 2]) < 4))[0]
                    a.post = int(rng.choice(cand)) if len(cand) else a.at
        elif not planted:
            progress = 0.0
        # ---- defense decisions: hold, rotate on contact, retake after plant
        for a in alive_a:
            for site in ("A", "B"):
                if (pos[a.at, 2] > 10 and site == "A" and np.linalg.norm(pos[a.at, :2] - pos[SITE["A"]].mean(0)[:2]) < 22) or \
                   (pos[a.at, 2] < -4 and site == "B"):
                    if any(a in d.seen for d in alive_d) and contact_site is None:
                        contact_site = site
        if planted and not getattr(play, "_retake_init", None) == id(dfn):
            play._retake_init = id(dfn)
            alts = {"A": ["bridge", "jib"], "B": ["ramp"]}[plant_site]      # besides the direct way (Riser / Plunge or stair)
            for d in alive_d:
                d.via = STAGE[alts[int(rng.integers(len(alts)))]] if rng.random() < (0.5 if plant_site == "A" else 0.4) else None
            gather_until = plant_t + 12.0
            play._gather = gather_until
        for d in alive_d:
            if planted:
                retake = True
                # regroup: wait until every living defender is within 3 s of the closest one's arrival time, or 12 s pass
                eta = [float(T[x.at, plant_node]) for x in alive_d]
                go = t >= play._gather or max(eta) - min(eta) <= 3.0 or len(alive_d) == 1
                if getattr(d, "via", None) is not None and d.at != d.via and T[d.at, d.via] < T[d.at, plant_node] + 8:
                    d.goal = d.via
                elif go:
                    d.via = None
                    d.goal = plant_node
                else:
                    d.goal = d.at if float(T[d.at, plant_node]) <= min(eta) + 3.0 else plant_node
            elif contact_site and d.home != contact_site and t > 0:
                d.goal = holds(contact_site, 1, rng)[0] if d.goal not in SITE[contact_site] and not hasattr(d, "rot") else d.goal
                d.rot = True
        if planted:
            defusers = [d for d in alive_d if d.at == plant_node]
            if defusers and not any(VIS[a.at, plant_node] and a.alive for a in alive_a if T[a.at, plant_node] < 3):
                defuse += DT
            else:
                defuse = max(0.0, defuse - DT) if not defusers else 0.0
            if defuse >= DEFUSE:
                return "dfn", t, dict(planted=True, site=plant_site, retake=True, defused=True)
        # ---- movement
        for g in alive_a + alive_d:
            if g.wait > 0:
                g.wait -= DT
                if g.wait <= 0:
                    g.at = g.nxt
                    if PLUNGE[g.at] and pos[g.prev, 2] - pos[g.at, 2] > 4:
                        g.used_plunge = True
                        if g.team == "dfn":
                            for a in alive_a:
                                if WELLZONE[a.at]:
                                    splash_until[id(g)] = t + 3.0
                    if RISER[g.at]:
                        g.used_riser = True
                continue
            if g.at != g.goal:
                j, dtm = step_toward(g.at, g.goal)
                if j != g.at:
                    g.prev, g.nxt, g.wait, g.still = g.at, j, max(dtm, DT), 0.0
            else:
                g.still += DT
        # ---- combat: line of sight, reaction, distance-scaled kill hazard
        for s, foes in ((alive_a, alive_d), (alive_d, alive_a)):
            for x in s:
                for y in foes:
                    if VIS[x.at, y.at]:
                        x.seen[y] = x.seen.get(y, 0.0) + DT
                    else:
                        x.seen.pop(y, None)
        shots = []
        for s, foes in ((alive_a, alive_d), (alive_d, alive_a)):
            for x in s:
                tgts = [y for y in foes if y in x.seen]
                if not tgts:
                    continue
                y = min(tgts, key=lambda y: float(np.linalg.norm(pos[x.at] - pos[y.at])))
                react = REACT * (0.5 if x.still > 1.0 else 1.0)
                if x.team == "atk" and splash_until.get(id(y), -1) > t:
                    react = 0.0
                if x.seen[y] >= react:
                    d = float(np.linalg.norm(pos[x.at] - pos[y.at]))
                    if rng.random() < DT / ttk(d):
                        shots.append((x, y))
        for x, y in shots:
            if y.alive:
                y.alive = False
                kills.append((round(t, 1), x.team, tuple(np.round(pos[x.at], 1)), tuple(np.round(pos[y.at], 1))))
                if y is carrier and not planted:
                    device_at = y.at
        if planted and not [a for a in atk if a.alive] and not [d for d in dfn if d.alive]:
            return "atk", t, dict(planted=True, site=plant_site, retake=retake)


def solve(M, iters=20000):
    """Zero-sum game value and mixed strategies by fictitious play (rows maximise the attack win rate)."""
    r, c = M.shape
    rc, cc = np.zeros(r), np.zeros(c)
    i, j = 0, 0
    for _ in range(iters):
        rc[i] += 1
        cc[j] += 1
        i = int(np.argmax(M @ (cc / cc.sum())))
        j = int(np.argmin((rc / rc.sum()) @ M))
    p, q = rc / rc.sum(), cc / cc.sum()
    return float(p @ M @ q), p, q


rng = np.random.default_rng(7)
plans, defs = list(PLANS), list(DEFENSES)
M = np.zeros((len(plans), len(defs)))
stats = {}
for i, pl in enumerate(plans):
    for j, df in enumerate(defs):
        res = [play(pl, df, rng) for _ in range(N_ROUNDS)]
        M[i, j] = np.mean([w == "atk" for w, _, _ in res])
        stats[f"{pl}|{df}"] = {
            "atk_win": round(M[i, j], 3), "mean_round_s": round(float(np.mean([tt for _, tt, _ in res])), 1),
            "planted": round(float(np.mean([m.get("planted", False) for _, _, m in res])), 3),
            "plant_A": int(sum(m.get("site") == "A" for _, _, m in res)), "plant_B": int(sum(m.get("site") == "B" for _, _, m in res)),
            "defused": int(sum(m.get("defused", False) for _, _, m in res)), "timeouts": int(sum(m.get("timeout", False) for _, _, m in res))}
value, p, q = solve(M)
out = {"model": {"rounds_per_cell": N_ROUNDS, "ttk_scale": TTK_SCALE, "reaction_s": REACT, "lattice": int(L)},
       "plans": plans, "defenses": defs, "matrix_atk_win": M.round(3).tolist(),
       "equilibrium": {"value_atk_win": round(value, 3), "attack_mix": dict(zip(plans, p.round(3).tolist())),
                       "defense_mix": dict(zip(defs, q.round(3).tolist()))}, "cells": stats}
json.dump(out, open(OUT, "w"), indent=1)
print("SELFPLAY value", round(value, 3))
print("attack mix", {k: v for k, v in zip(plans, p.round(2)) if v > 0.01})
print("defense mix", {k: v for k, v in zip(defs, q.round(2)) if v > 0.01})
print("matrix (attack win %)")
print("              " + " ".join(f"{d[:12]:>12s}" for d in defs))
for pl, row in zip(plans, M):
    print(f"{pl:14s}" + " ".join(f"{v * 100:12.0f}" for v in row))
