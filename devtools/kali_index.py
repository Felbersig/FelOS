#!/usr/bin/env python3
"""Dev helper: query a local copy of the Kali rolling Packages indexes.

  kali_index.py build  <index_dir>                 -> writes <index_dir>/index.json
  kali_index.py info   <index_dir> pkg [pkg...]    -> version, size, short description
  kali_index.py check  <index_dir> file [file...]  -> report unknown package names in
                                                     live-build lists / catalog json
  kali_index.py grep   <index_dir> regex           -> package names matching regex
"""
import gzip
import json
import os
import re
import sys


def parse(path):
    pkgs = {}
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as fh:
        cur = {}
        key = None
        for line in fh:
            line = line.rstrip("\n")
            if not line:
                if "Package" in cur:
                    pkgs[cur["Package"]] = cur
                cur, key = {}, None
                continue
            if line[0] in " \t":
                continue  # skip long descriptions
            k, _, v = line.partition(":")
            key = k
            cur[k] = v.strip()
        if "Package" in cur:
            pkgs[cur["Package"]] = cur
    return pkgs


def build(d):
    out = {}
    provides = {}
    for comp in ("main", "contrib", "non-free", "non-free-firmware"):
        p = os.path.join(d, f"Packages-{comp}.gz")
        if not os.path.exists(p):
            continue
        for name, f in parse(p).items():
            out[name] = {
                "v": f.get("Version", ""),
                "s": int(f.get("Installed-Size", "0") or 0),
                "d": f.get("Description", ""),
                "c": comp,
                "sec": f.get("Section", ""),
                "dep": f.get("Depends", ""),
                "rec": f.get("Recommends", ""),
            }
            for prov in f.get("Provides", "").split(","):
                prov = prov.strip().split(" ")[0]
                if prov:
                    provides.setdefault(prov, []).append(name)
    with open(os.path.join(d, "index.json"), "w", encoding="utf-8") as fh:
        json.dump({"pkgs": out, "provides": provides}, fh)
    print(f"{len(out)} packages indexed")


def load(d):
    with open(os.path.join(d, "index.json"), encoding="utf-8") as fh:
        return json.load(fh)


def names_from_file(path):
    if path.endswith(".json"):
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        names = set()
        for pack in data.get("packs", []):
            for t in pack.get("tools", []):
                names.add(t if isinstance(t, str) else t["pkg"])
        for t in data.get("tools", {}):
            names.add(t)
        return sorted(names)
    names = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.split("#", 1)[0].strip()
            if not line or line.startswith("!"):
                continue
            names.extend(line.split())
    return names


def main():
    cmd, d = sys.argv[1], sys.argv[2]
    if cmd == "build":
        build(d)
        return
    idx = load(d)
    pkgs, prov = idx["pkgs"], idx["provides"]
    if cmd == "info":
        for n in sys.argv[3:]:
            p = pkgs.get(n)
            if p:
                print(f"{n:32} {p['v']:28} {p['s']//1024:6d}MB {p['c']:8} {p['d'][:70]}")
            elif n in prov:
                print(f"{n:32} (virtual, provided by {', '.join(prov[n][:5])})")
            else:
                print(f"{n:32} !!! NOT FOUND")
    elif cmd == "check":
        bad = 0
        for f in sys.argv[3:]:
            for n in names_from_file(f):
                if n not in pkgs and n not in prov:
                    print(f"MISSING {n}  ({os.path.basename(f)})")
                    bad += 1
        print("all packages found" if not bad else f"{bad} missing")
        sys.exit(1 if bad else 0)
    elif cmd == "grep":
        rx = re.compile(sys.argv[3])
        for n in sorted(pkgs):
            if rx.search(n):
                print(f"{n:40} {pkgs[n]['v']:24} {pkgs[n]['d'][:60]}")
    elif cmd == "deps":
        for n in sys.argv[3:]:
            p = pkgs.get(n, {})
            print(f"{n}\n  Depends: {p.get('dep')}\n  Recommends: {p.get('rec')}")


if __name__ == "__main__":
    main()
