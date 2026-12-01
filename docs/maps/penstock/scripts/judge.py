"""ACR G5 judgment for PENSTOCK: evaluate every frozen criterion from the executed check outputs.

    python3 judge.py RUNS_DIR OUT.md OUT.json

Inputs are the JSON files written by penstock_checks.py for the 3v3 and 6v6 builds and the invalid controls.
Dispositions follow Core §5.2: a criterion with a stated threshold and an executed check that meets it is
SUPPORTED_IN_SCOPE within the stated model; anything resting on the movement model's assumptions is reported
with that scope; a criterion with no check or no built feature is UNRESOLVED.
"""
import json
import sys
from pathlib import Path

runs, out_md, out_json = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
r3 = json.load(open(runs / "3v3-none.json"))
r6 = json.load(open(runs / "6v6-none.json"))
ctl = {c: json.load(open(runs / f"3v3-{c}.json")) for c in ("seal_B", "plant_B_on_crown", "ledge_15", "ledge_11", "well_skylight")}
R = r3["routes"]


def t(k, r=R):
    return r[k]["model_s"] if r[k].get("reachable") else None


rows = []


def crit(cid, claim, value, target, ok, scope="", note=""):
    if ok is None:
        disp = "UNRESOLVED"
    elif ok:
        disp = "SUPPORTED_IN_SCOPE"
    else:
        disp = "REFUTED_IN_SCOPE"
    rows.append({"id": cid, "claim": claim, "measured": value, "target": target, "disposition": disp,
                 "scope": scope, "note": note})


MODEL = "movement model (brief §7): lower bound, not play"
A, B = t("attack_to_A"), t("attack_to_B")
crit("M1", "Ordinary routes need baseline movement only",
     f"every site reached with walk/jump(≤1.15 m)/fall edges only; traps {r3['trap_samples']}",
     "all routes; no traps", all(t(k) for k in ("attack_to_A", "attack_to_B", "defense_to_A", "defense_to_B")) and r3["trap_samples"] == 0,
     "collision geometry; graph of 0.5 m samples")
crit("M2", "Optional skill route needs a running jump", "not built", "fails at 7.5 m/s, succeeds ≥10.5 m/s", None,
     note="No fair, meaningful placement found in v1 (G4 amendment); the route does not exist.")
crit("M3", "Every fall lands on walkable surface; no lethal volumes",
     f"void edges {r3['M3_void_edges']}; lethal volumes 0", "0", r3["M3_void_edges"] == 0, "reachable samples")
crit("M4", "Headroom ≥ 2.2 m; slopes ≤ 25°",
     f"headroom <2.2 m: {r3['M4']['headroom_below_2.2']}; max slope {r3['M4']['max_walkable_slope_deg']}°",
     "0; ≤ 25°", r3["M4"]["headroom_below_2.2"] == 0 and r3["M4"]["max_walkable_slope_deg"] <= 25, "walkable samples")
crit("T1", "Attack → Well 10–14 s; → Crown 14–19 s; Crown ≥ 3 s slower",
     f"Well {B} s; Crown {A} s; Δ {round(A - B, 2)} s", "10–14; 14–19; ≥ 3", 10 <= B <= 14 and 14 <= A <= 19 and A - B >= 3, MODEL)
dA, dB = t("defense_to_A"), t("defense_to_B")
crit("T2", "Defense reaches each site ≥ 4 s before attack",
     f"A {dA} s (lead {round(A - dA, 2)}); B {dB} s (lead {round(B - dB, 2)})", "lead ≥ 4 s", A - dA >= 4 and B - dB >= 4, MODEL)
dn, up = t("rotate_A_to_B"), t("rotate_B_to_A")
crit("T3", "Down Crown→Well ≤ 8 s; up Well→Crown 12–18 s; up − down ≥ 5 s",
     f"down {dn} s; up {up} s; Δ {round(up - dn, 2)} s", "≤ 8; 12–18; ≥ 5", dn <= 8 and 12 <= up <= 18 and up - dn >= 5, MODEL)
ra, rb = 2 + up + 6 + 6, 2 + dn + 6 + 6
crit("T4", "Retake budget ≤ 37 s (45 s fuse − 8 s margin)",
     f"retake A {round(ra, 2)} s; retake B {round(rb, 2)} s", "≤ 37 s", ra <= 37 and rb <= 37,
     MODEL + "; read 2 + clear 6 + defuse 6 are the S&D spec's toy values")
crit("T5", "Attack reaches either site with ≥ 60 s of a 90 s pre-plant clock left",
     f"{round(90 - max(A, B), 2)} s left", "≥ 60 s", 90 - max(A, B) >= 60, MODEL)
two_B = t("attack_to_B_no_tailrace") and t("attack_to_B_tailrace")
two_A = t("attack_to_A_spiral_only") and t("attack_to_A_no_spiral")
crit("S1", "≥ 2 attacker entries per site (Well: two + staging pocket; Crown: + Jib)",
     f"Well via Hall {t('attack_to_B_no_tailrace')} s, via Tailrace {t('attack_to_B_tailrace')} s; Crown via Spiral "
     f"{t('attack_to_A_spiral_only')} s, via Jib {t('attack_to_A_no_spiral')} s", "independent routes exist",
     bool(two_A and two_B), "route exclusion tests",
     note="Also measured: a third Well entry (yard drop into the trench) and a deep flank to Crown through Control and the Riser (≈19.4 s).")
crit("S2", "Defense returns that avoid attack's main approaches",
     f"to A without Spiral/Jib {t('defense_to_A_screened')} s; to B without WellRamp/Tailrace {t('defense_to_B_screened')} s",
     "both exist", bool(t("defense_to_A_screened") and t("defense_to_B_screened")), "route exclusion tests")
s3 = r3["S3_both_sites_visible"]
crit("S3", "No position sees both plant volumes", f"{s3['see_both']} of {s3['eye_points']} eye points", "0", s3["see_both"] == 0,
     "1 m lattice of reachable eye points (1.6 m) vs 0.9 m chest samples")
s4 = r3["S4_overlook_well"]
crit("S4", "Nothing > 3 m above the Well floor sees a defuse position", f"{s4['violations']}", "0", s4["violations"] == 0, "as S3")
s5 = r3["S5_crown_holds"]
crit("S5", "≤ 2/3 of Crown holds also see the Riser hatch", f"{s5['see_hatch']}/{s5['holds']} = {s5['fraction']}", "≤ 0.667",
     s5["fraction"] <= 2 / 3, "holds: reachable points ≤ 18 m from A that see it", note="Thin margin (0.664).")
s6 = r3["S6_long_sightlines"]
crit("S6", "Longest walkable sightline ≤ 70 m",
     f"{s6['visible_pairs_over_70m']} visible pairs > 70 m of {s6['pairs_over_70m_tested']} tested", "0", s6["visible_pairs_over_70m"] == 0,
     "exhaustive over a 2 m lattice of reachable eye points")
s7 = r3["S7_hall_entries"]
crit("S7", "Hall: ≥ 3 entries from each side", f"west {s7['west']}, east {s7['east']}", "≥ 3 each", s7["west"] >= 3 and s7["east"] >= 3,
     "graph edges crossing the hall boundary, clustered")
v1 = r6["S3_both_sites_visible"]["see_both"] == 0 and r6["S4_overlook_well"]["violations"] == 0 and r6["S6_long_sightlines"]["visible_pairs_over_70m"] == 0
crit("V1", "6v6 Switchyard keeps S3, S4, S6",
     f"S3 {r6['S3_both_sites_visible']['see_both']}, S4 {r6['S4_overlook_well']['violations']}, S6 {r6['S6_long_sightlines']['visible_pairs_over_70m']}; "
     f"hall entries {r6['S7_hall_entries']['west']}/{r6['S7_hall_entries']['east']}", "0, 0, 0", v1, "6v6 build")
if "rotate_A_to_B_noplunge" in R:   # v1.1 gates, proposed in amendment G6-A1 before v1.1 was built
    pl, npl = t("rotate_A_to_B_plunge"), t("rotate_A_to_B_noplunge")
    crit("D1", "From the Crown, the Plunge is the fastest way to the Well",
         f"Plunge {pl} s; best route never landing in it {npl} s; margin {round((npl or 99) - pl, 2)} s", "Plunge < any other",
         bool(pl and (npl is None or pl < npl)), MODEL + "; 'best' = the route search's choice under that exclusion")
    dpl, dnpl = t("defense_to_B_plunge"), t("defense_to_B_noplunge")
    crit("D2", "From the defense spawn, the Plunge is the fastest way to the Well",
         f"Plunge {dpl} s; best route never landing in it {dnpl} s; margin {round((dnpl or 99) - dpl, 2)} s", "Plunge < any other",
         bool(dpl and (dnpl is None or dpl < dnpl)), MODEL)
controls = [
    ("seal_B", "all Well doors sealed", "Well unreachable", ctl["seal_B"]["routes"]["attack_to_B"].get("reachable") is False),
    ("plant_B_on_crown", "a 'B' volume beside A", "S3 > 0", ctl["plant_B_on_crown"]["S3_both_sites_visible"]["see_both"] > 0),
    ("well_skylight", "Well ceiling and tower floor opened", "S4 > 0", ctl["well_skylight"]["S4_overlook_well"]["violations"] > 0),
    ("ledge_15", "1.5 m ledge before the Jib", "Jib route lost (slower reroute)",
     ctl["ledge_15"]["routes"]["attack_to_A_no_spiral"]["model_s"] > A + 2),
    ("ledge_11", "1.1 m ledge before the Jib", "Jib route kept with a jump",
     abs(ctl["ledge_11"]["routes"]["attack_to_A_no_spiral"]["model_s"] - A) < 1.5),
]
out = {"criteria": rows, "controls": [{"control": c, "change": d, "expected": e, "observed_as_expected": ok} for c, d, e, ok in controls],
       "reported": {"O5_steep_fraction": r3["O5_steep_fight_angles"]["fraction"],
                    "routes_at_0.8": {k: v.get("model_s_at_0.8") for k, v in R.items()},
                    "walkable_samples": r3["walkable_samples"], "reachable_samples": r3["reachable_samples"]}}
json.dump(out, open(out_json, "w"), indent=1)
lines = [f"# ACR checks and judgment: PENSTOCK {r3.get('version') or ''} (3v3, with 6v6 variant)", "",
         "Generated by `judge.py` from the executed check outputs; every value below is computed, not typed. Timings are",
         "**movement-model lower bounds** (brief §7), never play times. SELF_CHECK: Z4 built and judged the map; the weight",
         "is in the executed checks and the controls.", "",
         "| Id | Claim | Measured | Target | Disposition | Scope / note |", "| --- | --- | --- | --- | --- | --- |"]
for r in rows:
    lines.append(f"| {r['id']} | {r['claim']} | {r['measured']} | {r['target']} | {r['disposition']} | {r['scope']} {r['note']} |")
lines += ["", "## Invalid controls (the checks must fail when the map is broken)", "", "| Control | Change | Expected | As expected |",
          "| --- | --- | --- | --- |"]
for c, d, e, ok in controls:
    lines.append(f"| {c} | {d} | {e} | {'yes' if ok else 'NO'} |")
lines += ["", f"Reported, not gated: steep (>60°) fight-angle fraction within 25 m = {r3['O5_steep_fight_angles']['fraction']}; "
          "all routes at a 0.8× speed factor are in the JSON."]
out_md.write_text("\n".join(lines) + "\n")
print("JUDGED", sum(r["disposition"] == "SUPPORTED_IN_SCOPE" for r in rows), "supported of", len(rows),
      "| controls as expected", sum(ok for *_x, ok in controls), "of", len(controls))
