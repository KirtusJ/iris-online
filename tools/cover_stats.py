"""Summarize a two-client practice round prepared with --observe-cover."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from duel_stats import summarize
from shot_timing import events


def analyze(directory):
    files = {"server": directory / "server/log/Server.log",
             "west": directory / "one/log/Game.log", "east": directory / "two/log/Game.log"}
    data = {key: path.read_bytes() for key, path in files.items()}
    logs = {key: blob.decode(errors="replace") for key, blob in data.items()}
    if any("[Error] (Script)" in value for value in logs.values()):
        raise ValueError("A game script reported an error")
    server = logs["server"]
    rules = list(events(server, "COURT_PRACTICE_RULES "))
    if rules and any(row != rules[0] for row in rules):
        raise ValueError("Conflicting practice assignments in the authority log")
    roster = re.findall(r"CourtSession joined authority (\[\d+\])", server)
    if len(roster) != 2 or len(set(roster)) != 2:
        raise ValueError("Expected the two original participants")
    combat = summarize(server.splitlines(), "unclassified")
    shots = list(events(server, "COURT_SHOT "))
    if not shots:
        raise ValueError("The round had no accepted shots")
    first, last = int(shots[0]["tick"]), int(shots[-1]["tick"])
    sights = list(events(server, "COURT_SIGHT "))
    seats = {}
    for seat, participant in zip(("west", "east"), roster):
        owner = logs[seat]
        if f"COURT_PRACTICE_DONE {seat}" not in owner or "COURT_SIGHT " in owner:
            raise ValueError(f"Invalid or incomplete owner log for {seat}")
        rows = [r for r in sights if r["seat"] == seat and first <= int(r["tick"]) <= last]
        if not rows or len({int(r["tick"]) for r in rows}) != len(rows):
            raise ValueError(f"Missing or duplicate sightline samples for {seat}")
        pocket = [r for r in rows if 3.25 <= float(r["x"]) <= 4.5 and -5.75 <= float(r["y"]) <= -4.75]
        moves = list(events(owner, "COURT_COVER "))
        seats[seat] = {"combat": combat["players"][participant],
                       "first_contacts": dict(Counter(r["first"] for r in rows)),
                       "pocket_first_contacts": dict(Counter(r["first"] for r in pocket)),
                       "decisions": [{k: r[k] for k in ("life", "t", "x", "y", "state")} for r in moves]}
    return {"session": directory.name, "kind": combat["session_kind"], "rules": rules[0] if rules else None, "shot_ticks": [first, last],
            "seats": seats, "log_sha256": {key: hashlib.sha256(blob).hexdigest() for key, blob in data.items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=Path)
    print(json.dumps(analyze(parser.parse_args().session), indent=2))
