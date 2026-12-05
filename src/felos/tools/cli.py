"""felos-tools command line / terminal UI.

  felos-tools                    GUI when a display is available, TUI otherwise
  felos-tools packs              list packs with installed counts
  felos-tools list <pack>        tools of a pack
  felos-tools install <pack|tool>...   (use 'all' for every tool)
  felos-tools remove <pack|tool>...
  felos-tools search <term>
  felos-tools info <tool>
  felos-tools tui                checklist interface (whiptail)
  felos-tools upgrade            update the whole system
"""
import argparse
import os
import shutil
import subprocess
import sys

from . import catalog as cat

HELPER = "/usr/lib/felos/felos-tools-helper"
R, B, D, G, N = "\033[1;31m", "\033[1m", "\033[2m", "\033[1;32m", "\033[0m"
if not sys.stdout.isatty():
    R = B = D = G = N = ""


def run_helper(action, pkgs):
    cmd = [HELPER, action] + pkgs
    if os.geteuid() != 0:
        cmd = ["sudo"] + cmd
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    rc = 1
    for line in proc.stdout:
        line = line.rstrip("\n")
        if line.startswith("@@STAGE"):
            print(f"{R}==>{N} {B}{line[8:]}{N}")
        elif line.startswith("@@PROGRESS"):
            continue
        elif line.startswith("@@DONE"):
            rc = int(line.split()[1])
        else:
            print(line)
    proc.wait()
    return rc if proc.returncode == 0 else (proc.returncode or rc)


def cmd_packs(c):
    for p in c.packs:
        n = sum(t in c.installed for t in p.tools)
        bar = f"{G}{n}{N}/{len(p.tools)}"
        print(f"  {R}{p.id:16}{N} {B}{p.name:28}{N} {bar:>14}  {D}{p.description}{N}")


def cmd_list(c, pid):
    p = c.pack(pid)
    tools = c.all_tools() if pid == "all" else (p.tools if p else None)
    if tools is None:
        sys.exit(f"unknown pack: {pid} (see 'felos-tools packs')")
    for t in tools:
        mark = f"{G}[installed]{N}" if t in c.installed else "           "
        print(f"  {mark} {B}{t:28}{N} {D}{c.desc(t)[:70]}{N}")


def tui(c):
    if not shutil.which("whiptail"):
        sys.exit("whiptail is not installed; use the GUI or the sub-commands")
    while True:
        items = []
        for p in c.packs:
            n = sum(t in c.installed for t in p.tools)
            items += [p.id, f"{p.name} ({n}/{len(p.tools)})"]
        items += ["upgrade", "Update the whole system", "quit", "Quit"]
        r = subprocess.run(["whiptail", "--title", "FelOS Tools", "--menu", "Choose a pack", "24", "78", "16"]
                           + items, stderr=subprocess.PIPE, text=True)
        choice = r.stderr.strip()
        if r.returncode != 0 or choice in ("", "quit"):
            return 0
        if choice == "upgrade":
            run_helper("upgrade", [])
            input("Press Enter to continue")
            c.refresh()
            continue
        p = c.pack(choice)
        rows = []
        for t in p.tools:
            rows += [t, c.desc(t)[:50], "ON" if t in c.installed else "OFF"]
        r = subprocess.run(["whiptail", "--title", p.name, "--checklist",
                            "Space toggles, Enter applies (unchecking removes)", "24", "90", "16"] + rows,
                           stderr=subprocess.PIPE, text=True)
        if r.returncode != 0:
            continue
        wanted = {x.strip('"') for x in r.stderr.split()}
        add = [t for t in p.tools if t in wanted and t not in c.installed]
        rem = [t for t in p.tools if t not in wanted and t in c.installed]
        if rem:
            run_helper("remove", rem)
        if add:
            run_helper("install", add)
        if add or rem:
            input("Press Enter to continue")
        c.refresh()


def main(argv=None):
    ap = argparse.ArgumentParser(prog="felos-tools", description="FelOS Tools: security tools by packs")
    ap.add_argument("--gui", action="store_true", help="force the graphical interface")
    ap.add_argument("--preselect", default="", help="GUI: comma separated packs to pre-select")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("packs")
    l = sub.add_parser("list"); l.add_argument("pack")
    i = sub.add_parser("install"); i.add_argument("names", nargs="+")
    i.add_argument("--meta", action="store_true", help="use the Kali metapackage of the pack(s)")
    r = sub.add_parser("remove"); r.add_argument("names", nargs="+")
    s = sub.add_parser("search"); s.add_argument("term")
    f = sub.add_parser("info"); f.add_argument("tool")
    sub.add_parser("tui")
    sub.add_parser("upgrade")
    args = ap.parse_args(argv)

    if args.gui or (args.cmd is None and os.environ.get("DISPLAY")):
        from . import gui
        return gui.main([p for p in args.preselect.split(",") if p])
    c = cat.load().refresh()
    if args.cmd in (None, "tui"):
        return tui(c)
    if args.cmd == "packs":
        cmd_packs(c)
    elif args.cmd == "list":
        cmd_list(c, args.pack)
    elif args.cmd == "search":
        for t in c.search(args.term):
            mark = f"{G}*{N}" if t in c.installed else " "
            packs = ",".join(p.id for p in c.packs_of(t))
            print(f" {mark} {B}{t:28}{N} {D}{c.desc(t)[:60]}{N}  [{packs}]")
    elif args.cmd == "info":
        t = args.tool
        print(f"{B}{t}{N}  {'(installed)' if t in c.installed else ''}\n  {c.desc(t)}\n"
              f"  packs: {', '.join(p.name for p in c.packs_of(t)) or '-'}\n  package size: {c.size_mb(t)} MB")
    elif args.cmd == "install":
        if args.meta:
            pkgs = [c.pack(n).kali_meta for n in args.names if c.pack(n) and c.pack(n).kali_meta]
        else:
            pkgs = [p for p in c.resolve(args.names) if p not in c.installed]
        if not pkgs:
            print("nothing to install")
            return 0
        print(f"{R}==>{N} {len(pkgs)} package(s): {' '.join(pkgs)}")
        return run_helper("install", pkgs)
    elif args.cmd == "remove":
        pkgs = [p for p in c.resolve(args.names) if p in c.installed]
        if not pkgs:
            print("nothing to remove")
            return 0
        return run_helper("remove", pkgs)
    elif args.cmd == "upgrade":
        return run_helper("upgrade", [])
    return 0


if __name__ == "__main__":
    sys.exit(main())
