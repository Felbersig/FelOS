"""Catalog of packs/tools and installed-state queries (dpkg)."""
import json
import os
import re
import subprocess
from dataclasses import dataclass, field

DEFAULT_CATALOG = os.path.join(os.environ.get("FELOS_SHARE", "/usr/share/felos"), "tools", "catalog.json")
USER_CATALOG = os.path.expanduser("~/.config/felos/tools-extra.json")
PKG_RE = re.compile(r"^[a-z0-9][a-z0-9+.\-]{0,99}$")


@dataclass
class Pack:
    id: str
    name: str
    icon: str
    description: str
    tools: list
    kali_meta: str = None


@dataclass
class Catalog:
    packs: list
    tools: dict
    installed: set = field(default_factory=set)

    def pack(self, pid):
        return next((p for p in self.packs if p.id == pid), None)

    def all_tools(self):
        seen, out = set(), []
        for p in self.packs:
            if p.id.startswith("kali-") or p.id == "desktop":
                continue
            for t in p.tools:
                if t not in seen:
                    seen.add(t)
                    out.append(t)
        return sorted(out)

    def desc(self, pkg):
        return self.tools.get(pkg, {}).get("desc", "")

    def size_mb(self, pkg):
        return round(self.tools.get(pkg, {}).get("size_kb", 0) / 1024, 1)

    def packs_of(self, pkg):
        return [p for p in self.packs if pkg in p.tools]

    def search(self, term):
        term = term.lower().strip()
        if not term:
            return []
        return [t for t in sorted(self.tools)
                if term in t.lower() or term in self.desc(t).lower()]

    def resolve(self, names):
        """Pack ids and/or package names -> package list (validated)."""
        out = []
        for n in names:
            p = self.pack(n)
            pkgs = p.tools if p else [n]
            if n == "all":
                pkgs = self.all_tools()
            for x in pkgs:
                if PKG_RE.match(x) and x not in out:
                    out.append(x)
        return out

    def refresh(self):
        self.installed = installed_packages()
        return self


def load(path=None):
    path = path or DEFAULT_CATALOG
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    packs = [Pack(id=p["id"], name=p["name"], icon=p.get("icon", "applications-other"),
                  description=p.get("description", ""), tools=list(p.get("tools", [])),
                  kali_meta=p.get("kali_meta")) for p in data["packs"]]
    tools = dict(data.get("tools", {}))
    # user-defined packs: ~/.config/felos/tools-extra.json {"packs":[{"id","name","tools":[...]}]}
    try:
        with open(USER_CATALOG, encoding="utf-8") as fh:
            extra = json.load(fh)
        for p in extra.get("packs", []):
            packs.append(Pack(id=p["id"], name=p.get("name", p["id"]), icon=p.get("icon", "folder-red"),
                              description=p.get("description", "Custom pack"), tools=p.get("tools", [])))
            for t in p.get("tools", []):
                tools.setdefault(t, {"desc": "", "size_kb": 0})
    except (OSError, ValueError, KeyError):
        pass
    return Catalog(packs=packs, tools=tools)


def installed_packages():
    try:
        out = subprocess.run(["dpkg-query", "-W", "-f", "${db:Status-Status} ${binary:Package}\n"],
                             capture_output=True, text=True).stdout
    except FileNotFoundError:
        return set()
    res = set()
    for line in out.splitlines():
        st, _, name = line.partition(" ")
        if st == "installed":
            res.add(name.split(":")[0])
    return res
