"""Join practice opportunities to accepted authority shots in one two-client run."""
import argparse
import json
import re
from pathlib import Path


def events(log, marker):
    for line in log.splitlines():
        if marker in line:
            yield dict(re.findall(r"(\w+)=(.*?)(?= \w+=|$)", line.partition(marker)[2].strip()))


def unique(rows, keys):
    result = {}
    for row in rows:
        index = tuple(row[key] for key in keys)
        if index in result:
            raise ValueError(f"Repeated event identifier {index}")
        result[index] = row
    return result


def analyze(directory, landing_seat):
    server = (directory / "server/log/Server.log").read_text(encoding="utf-8", errors="replace")
    joined = re.findall(r"CourtSession joined authority (\[\d+\])", server)
    if len(set(joined)) != 2 or len(joined) != 2 or "[Error] (Script)" in server:
        raise ValueError("Expected two authority participants throughout a clean round")
    clocks = unique(events(server, "COURT_SHOT_CLOCK "), ("id", "life", "shot"))
    shots = unique(events(server, "COURT_SHOT "), ("id", "life", "shot"))
    if shots.keys() != clocks.keys():
        raise ValueError("Accepted shots and authority clock samples differ")
    by_input = {}
    for key, shot in shots.items():
        clock = clocks[key]
        edge = (shot["id"], shot["life"], clock["sequence"])
        if edge in by_input:
            raise ValueError(f"Trigger sequence reused during this round: {edge}")
        by_input[edge] = dict(tick=int(shot["tick"]), shot=int(shot["shot"]), airborne=bool(int(shot["airborne"])),
                              since_landing_ticks=int(clock["since_landing"]), first_after_landing=bool(int(clock["first"])),
                              hit=int(shot["result"]) in (2, 3, 4), contact=shot["contact"],
                              speed_m_s=float(shot["speed"]), absorbed=int(shot["absorbed"]),
                              health_lost=int(shot["lost"]), lethal=int(shot["result"])==4)
    records = []
    for name, seat, player in zip(("one", "two"), ("west", "east"), joined):
        owner = (directory / name / "log/Game.log").read_text(encoding="utf-8", errors="replace")
        if f"COURT_PRACTICE_DONE {seat}" not in owner or "[Error] (Script)" in owner:
            raise ValueError(f"Incomplete {seat} practice round")
        rule = "landing" if seat == landing_seat else "immediate"
        for config in events(owner, "COURT_TIMING_RULE "):
            if config["seat"] != seat or config["rule"] != rule:
                raise ValueError(f"Declared rule differs from the {seat} owner log")
        first = re.search(rf"CourtSession sample authority {re.escape(player)} ([-.\d]+)", server)
        if first is None or (float(first[1]) < 0) != (seat == "west"):
            raise ValueError(f"Authority and owner seats disagree for {player}")
        keys = ("seat", "life", "opportunity")
        due = unique(events(owner, "COURT_SHOT_DUE "), keys)
        pressed = unique(events(owner, "COURT_SHOT_PRESS "), keys)
        cancelled = unique(events(owner, "COURT_SHOT_CANCEL "), keys)
        if not due or pressed.keys() & cancelled.keys() or due.keys() != pressed.keys() | cancelled.keys():
            raise ValueError(f"Unaccounted opportunity in {seat} log")
        for key, row in due.items():
            if row["seat"] != seat:
                raise ValueError(f"Unexpected local trigger from {row['seat']}")
            item = dict(seat=seat, rule=rule,
                        life=int(row["life"]), opportunity=int(row["opportunity"]), due_phase=row["phase"])
            if key in cancelled:
                item["outcome"] = "cancelled"
            else:
                trigger = pressed[key]
                item["wait_ms"] = float(trigger["wait_ms"])
                if seat != landing_seat and item["wait_ms"] != 0:
                    raise ValueError(f"Immediate seat {seat} reported a deferred trigger")
                accepted = by_input.pop((player, row["life"], trigger["sequence"]), None)
                item["outcome"] = "accepted" if accepted else "unaccepted"
                if accepted:
                    item.update(accepted)
            records.append(item)
    if by_input:
        raise ValueError("Authority accepted a shot without a matching owner trigger")
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=Path)
    parser.add_argument("landing_seat", choices=("west", "east"))
    args = parser.parse_args()
    for item in analyze(args.session, args.landing_seat):
        print(json.dumps(item, separators=(",", ":")))
