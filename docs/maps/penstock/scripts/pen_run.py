"""Z4 EXPERIMENTAL: walk PENSTOCK's routes in O3DE (scratch court-penstock project, null renderer).

usage: pen_run.py PROJECT ENGINE OUTDIR [LIMIT_S]
One dedicated server and one client. The route driver appended to Scripts/participant.lua does the rest; this collects
PEN_* lines from the server (authority) and the client (owner) and prints a summary.
"""
import re
import subprocess
import sys
import time
from pathlib import Path

project, engine, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
limit = float(sys.argv[4]) if len(sys.argv) > 4 else 600
out.mkdir(parents=True, exist_ok=False)
binary, procs, PORT = project / "build/linux/bin/profile", [], 33490


def launch(name, kind, commands, extra):
    folder = out / name
    folder.mkdir()
    (folder / "launch.cfg").write_text(commands + "\n")
    procs.append(subprocess.Popen([str(binary / f"IrisOnline.{kind}Launcher"), f"--project-path={project}",
                                   f"--engine-path={engine}", f"--project-user-path={folder}",
                                   f"--console-command-file={folder / 'launch.cfg'}", *extra],
                                  stdout=open(folder / "stdout.log", "wb"), stderr=subprocess.STDOUT))


def log(name):
    d = out / name / "log"
    return "\n".join(f.read_text(errors="replace") for f in d.glob("*.log") if "backup" not in f.name.lower()) if d.exists() else ""


def wait(name, pred, lim):
    end = time.monotonic() + lim
    while time.monotonic() < end:
        if pred(log(name)):
            return True
        time.sleep(1.0)
    return False


try:
    launch("server", "Server", "sv_portRange 0\nsv_terminateOnPlayerExit false\nLoadLevel levels/courtsession/courtsession.spawnable",
           ["-rhi=null", f"--regset=/O3DE/Autoexec/ConsoleCommands/sv_port={PORT}"])
    if not wait("server", lambda s: "level load complete" in s.lower(), 180):
        raise SystemExit("server did not load the level")
    launch("client", "Game", f"sys_MaxFPS 60\ncl_serveraddr 127.0.0.1\ncl_serverport {PORT}", ["-rhi=null", "+connect"])
    if not wait("client", lambda s: "CourtSession joined owner" in s, 180):
        raise SystemExit("client did not join")
    print("joined; walking routes", flush=True)
    wait("server", lambda s: "PEN_DONE" in s, limit)
finally:
    for p in reversed(procs):
        p.terminate()
    for p in procs:
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()
srv, cli = log("server"), log("client")
for line in srv.splitlines():
    if re.search(r"PEN_(ARRIVE|TIMEOUT|TELEPORT|DONE)", line):
        print("SERVER", line[line.index("PEN_"):])
print("client runs:", cli.count("PEN_OWNER_RUN"), "| script errors server/client:", srv.count("[Error] (Script)"), cli.count("[Error] (Script)"))
