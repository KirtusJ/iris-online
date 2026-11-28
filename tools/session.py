"""Launch one dedicated server and two independent clients from a Windows playtest."""
import argparse
import ctypes
from ctypes import wintypes
from pathlib import Path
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--port", type=int, default=33450)
    parser.add_argument("--logs", type=Path, help="new directory for this run")
    parser.add_argument("--check", action="store_true", help="verify both peers and a disconnect, then exit")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    package = args.package.resolve()
    prefix = "IrisOnline" if (package / "IrisOnline.GameLauncher.exe").exists() else "O3DE"
    for kind in ("Server", "Game"):
        if not (package / f"{prefix}.{kind}Launcher.exe").exists():
            parser.error(f"missing {kind} launcher under {package}")
    if args.logs:
        logs = args.logs.resolve()
        logs.mkdir(parents=True, exist_ok=False)
    else:
        logs = Path(tempfile.mkdtemp(prefix="court-session-"))
    print(f"Session logs at {logs}", flush=True)
    processes = {}

    def launch(name, kind, commands):
        folder = logs / name
        folder.mkdir()
        cfg = folder / "launch.cfg"
        cfg.write_text(commands + "\n")
        cmd = [package / f"{prefix}.{kind}Launcher.exe", "--project-user-path=" + str(folder),
               "--console-command-file=" + str(cfg), "-r_width=640", "-r_height=360", "-r_fullscreen=0"]
        if kind == "Game":
            cmd.append("-rhi=vulkan")
        else:
            cmd.append("-rhi=null")
            cmd.append(f"--regset=/O3DE/Autoexec/ConsoleCommands/sv_port={args.port}")
        with (folder / "stdout.log").open("wb") as out:
            proc = subprocess.Popen(cmd, cwd=package, stdout=out, stderr=subprocess.STDOUT)
        processes[name] = proc
        print(f"{name} PID {proc.pid}", flush=True)

    def read(name):
        folder = logs / name / "log"
        return "\n".join(p.read_text(errors="replace") for p in folder.glob("*.log") if "backup" not in p.name.lower())

    def wait(name, predicate, description):
        deadline = time.monotonic() + 100
        while time.monotonic() < deadline:
            if predicate(read(name)):
                return
            if processes[name].poll() is not None:
                raise RuntimeError(f"{name} exited before {description}. See {logs / name}")
            time.sleep(.4)
        raise RuntimeError(f"{name} timed out waiting for {description}. See {logs / name}")

    try:
        launch("server", "Server", f"sv_port {args.port}\nsv_portRange 0\nsv_terminateOnPlayerExit false\nLoadLevel levels/courtsession/courtsession.spawnable")
        wait("server", lambda s: any("level load complete:" in line and "courtsession" in line for line in s.lower().splitlines()), "the court to load")
        for name in ("one", "two"):
            launch(name, "Game", f"connect 127.0.0.1:{args.port}")
            wait(name, lambda s: "CourtSession joined owner" in s, "autonomous player")
        for name in ("one", "two"):
            wait(name, lambda s: "CourtSession joined proxy" in s, "remote participant")
        wait("server", lambda s: s.count("CourtSession joined authority") >= 2, "two authoritative participants")
        print("Both clients own a player and see the other participant.", flush=True)
        if args.check:
            wait("two", lambda s: s.count("CourtSession sample") >= 4, "independent transform samples")
            stop(processes["two"])
            wait("one", lambda s: "CourtSession left proxy" in s, "remote player removal")
            wait("server", lambda s: "CourtSession left authority" in s, "authority removal")
            print("Disconnect propagated to the server and surviving client.", flush=True)
        else:
            print("Close a client or press Ctrl+C here to end the playtest.", flush=True)
            while all(p.poll() is None for p in processes.values()):
                time.sleep(.5)
    finally:
        for proc in reversed(processes.values()):
            stop(proc)


if __name__ == "__main__":
    main()
