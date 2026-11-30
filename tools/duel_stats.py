"""Summarize one CourtSession authority log. Counts include every accepted shot."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re


def tally():
    return dict(shots=0, hits=0, world_contacts=0, clear_misses=0, airborne_shots=0, airborne_hits=0,
                protection_spent=0, health_dealt=0, health_lost=0, eliminations=0, deaths=0)


def summarize(log, kind):
    players = defaultdict(tally)
    fixture = False
    reactive = False
    mixed = False
    count = 0
    for line in log:
        if "COURT_REACTIVE_PRACTICE" in line:
            reactive = True
        if "COURT_MIXED_PRACTICE " in line:
            mixed = True
        if "CourtSession joined authority " in line:
            players[line.partition("CourtSession joined authority ")[2].strip()]
        if any(marker in line for marker in ("COURT_TRADE_VIEW", "COURT_DUEL_VIEW", "COURT_STRAFE", "COURT_MOTION")):
            fixture = True
        if "COURT_SHOT " not in line:
            continue
        values = dict(re.findall(r"(\w+)=(.*?)(?= \w+=|$)", line.partition("COURT_SHOT ")[2].strip()))
        shooter = players[values["id"]]
        result = int(values["result"])
        shooter["shots"] += 1
        count += 1
        hit = result in (2, 3, 4)
        shooter["hits"] += hit
        shooter["clear_misses"] += result == 0
        shooter["world_contacts"] += result == 1
        airborne = int(values["airborne"])
        shooter["airborne_shots"] += airborne
        shooter["airborne_hits"] += airborne * hit
        if hit:
            victim = players[values["target"]]
            damage = int(values["lost"])
            victim["protection_spent"] += int(values["absorbed"])
            victim["health_lost"] += damage
            shooter["health_dealt"] += damage
            shooter["eliminations"] += result == 4
            victim["deaths"] += result == 4
    if not players:
        raise ValueError("No authority participants or shots in this log")
    if fixture and kind not in ("unclassified", "fixture"):
        raise ValueError("The log includes a scripted fixture")
    if reactive and kind not in ("unclassified", "reactive"):
        raise ValueError("The log includes reactive practice controllers")
    if mixed and kind not in ("unclassified", "mixed"):
        raise ValueError("The log includes a manual seat and a reactive controller")
    recorded_kind = "fixture" if fixture else "mixed" if mixed else "reactive" if reactive else kind
    return {"session_kind": recorded_kind, "accepted_shots": count, "players": dict(players)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("server_log", type=Path)
    parser.add_argument("--kind", choices=("unclassified", "fixture", "human", "reactive", "mixed"), default="unclassified")
    args = parser.parse_args()
    with args.server_log.open(encoding="utf-8", errors="replace") as source:
        print(json.dumps(summarize(source, args.kind), indent=2))
