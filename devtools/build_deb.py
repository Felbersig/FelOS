#!/usr/bin/env python3
"""Build felos-desktop_<version>_all.deb: every FelOS piece that can be updated in place.

  python devtools/build_deb.py                    # -> out/felos-desktop_<YYYY.MM.DD.HHMM>_all.deb
  python devtools/build_deb.py --out DIR --version 2026.11.14.1

Contents: the felos Python package (theme engine, dock, layouts, Control Center, Welcome,
Tools), /usr/share/felos (theme rules, catalog, zsh setup, artwork), the felos-* commands,
helpers, menu entries, autostart entries and the polkit policy (packaging/felos-desktop/root).

Pure Python (ar + tar.xz), so it runs on Windows as well as on Linux; no dpkg-deb needed.
Install on FelOS with `felos-update <file.deb>`.
"""
import argparse
import hashlib
import io
import os
import sys
import tarfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = "felos-desktop"
PKGDIR = os.path.join(ROOT, "packaging", PKG)

DEPENDS = ["python3", "python3-gi", "python3-gi-cairo", "python3-pil", "gir1.2-gtk-3.0",
           "gir1.2-wnck-3.0", "gir1.2-notify-0.7", "librsvg2-bin", "papirus-icon-theme",
           "fonts-inter", "xfconf", "xdotool", "pkexec", "libnotify-bin"]
RECOMMENDS = ["picom", "kitty", "fastfetch", "zsh", "zsh-autosuggestions", "zsh-syntax-highlighting",
              "xfce4-whiskermenu-plugin", "xfce4-docklike-plugin", "xfce4-genmon-plugin", "xcape"]

BINARY_EXT = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".pf2", ".otf", ".ttf", ".woff", ".woff2",
              ".gz", ".xz", ".zst", ".deb", ".pyc"}
SKIP_DIRS = {"__pycache__", ".git", ".mypy_cache", ".pytest_cache"}


def default_version():
    return time.strftime("%Y.%m.%d.%H%M")


def _mode(arc):
    if arc.startswith(("usr/bin/", "usr/lib/felos/")):
        return 0o755
    return 0o644


def _read(path):
    with open(path, "rb") as fh:
        data = fh.read()
    ext = os.path.splitext(path)[1].lower()
    if ext not in BINARY_EXT and b"\0" not in data[:8192]:
        data = data.replace(b"\r\n", b"\n")     # sources edited on Windows
    return data


def _walk(src, dest):
    """(archive path, source file) for every file under src, mapped under dest."""
    out = []
    for d, dirs, files in os.walk(src):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
        for f in sorted(files):
            if f.endswith((".pyc", ".pyo", "~")) or f == "README" and d == src and dest == "usr/share/felos":
                continue
            rel = os.path.relpath(os.path.join(d, f), src).replace(os.sep, "/")
            out.append((f"{dest}/{rel}" if dest else rel, os.path.join(d, f)))
    return out


def collect(version):
    entries = {}
    for arc, path in _walk(os.path.join(PKGDIR, "root"), ""):
        entries[arc] = _read(path)
    for arc, path in _walk(os.path.join(ROOT, "src", "felos"), "usr/lib/python3/dist-packages/felos"):
        entries[arc] = _read(path)
    for arc, path in _walk(os.path.join(ROOT, "src", "share"), "usr/share/felos"):
        entries[arc] = _read(path)
    for arc, path in _walk(os.path.join(ROOT, "artwork"), "usr/share/felos/artwork"):
        entries[arc] = _read(path)
    entries["usr/share/felos/version"] = (version + "\n").encode()
    return entries


def _tar(members, mtime):
    """members: list of (name, bytes|None for a directory, mode)."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:xz", format=tarfile.GNU_FORMAT) as tf:
        for name, data, mode in members:
            ti = tarfile.TarInfo(name)
            ti.uid = ti.gid = 0
            ti.uname = ti.gname = "root"
            ti.mtime = mtime
            ti.mode = mode
            if data is None:
                ti.type = tarfile.DIRTYPE
                tf.addfile(ti)
            else:
                ti.size = len(data)
                tf.addfile(ti, io.BytesIO(data))
    return buf.getvalue()


def _ar(members, mtime):
    out = [b"!<arch>\n"]
    for name, data in members:
        hdr = (f"{name:<16}{mtime:<12}{0:<6}{0:<6}{'100644':<8}{len(data):<10}`\n").encode()
        assert len(hdr) == 60
        out.append(hdr)
        out.append(data)
        if len(data) % 2:
            out.append(b"\n")
    return b"".join(out)


def build(version, outdir):
    mtime = int(os.environ.get("SOURCE_DATE_EPOCH", time.time()))
    entries = collect(version)

    dirs = set()
    for arc in entries:
        parts = arc.split("/")[:-1]
        for i in range(1, len(parts) + 1):
            dirs.add("/".join(parts[:i]))
    data_members = [("./", None, 0o755)]
    data_members += [(f"./{d}/", None, 0o755) for d in sorted(dirs)]
    data_members += [(f"./{arc}", entries[arc], _mode(arc)) for arc in sorted(entries)]

    size_kb = sum((len(b) + 1023) // 1024 for b in entries.values()) + len(dirs)
    control = "\n".join([
        f"Package: {PKG}",
        f"Version: {version}",
        "Architecture: all",
        "Maintainer: FelOS <felos@localhost>",
        f"Installed-Size: {size_kb}",
        f"Depends: {', '.join(DEPENDS)}",
        f"Recommends: {', '.join(RECOMMENDS)}",
        "Section: x11",
        "Priority: optional",
        "Description: FelOS desktop (theme engine, dock, Control Center, Tools)",
        " Everything that makes FelOS on top of Kali rolling: the glass theme generator,",
        " FelOS Dock, the panel layouts, FelOS Tools (security tool packs), the Control",
        " Center, the Welcome assistant and the zsh setup. Installing a newer version",
        " updates FelOS in place, without reinstalling the system (felos-update).",
        ""])
    md5 = "".join(f"{hashlib.md5(entries[a]).hexdigest()}  {a}\n" for a in sorted(entries))
    ctrl_members = [("./", None, 0o755), ("./control", control.encode(), 0o644),
                    ("./md5sums", md5.encode(), 0o644)]
    for script in ("postinst", "prerm", "postrm"):
        p = os.path.join(PKGDIR, "DEBIAN", script)
        if os.path.exists(p):
            ctrl_members.append((f"./{script}", _read(p), 0o755))

    deb = _ar([("debian-binary", b"2.0\n"),
               ("control.tar.xz", _tar(ctrl_members, mtime)),
               ("data.tar.xz", _tar(data_members, mtime))], mtime)
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, f"{PKG}_{version}_all.deb")
    with open(path, "wb") as fh:
        fh.write(deb)
    # bootstrap script served next to the package (systems without felos-update)
    boot = os.path.join(ROOT, "packaging", "install-update.sh")
    if os.path.exists(boot):
        with open(os.path.join(outdir, "install-update.sh"), "wb") as fh:
            fh.write(_read(boot))
    return path, len(entries)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--version", default=default_version())
    ap.add_argument("--out", default=os.path.join(ROOT, "out"))
    a = ap.parse_args()
    if not a.version[0].isdigit() or any(c not in "0123456789.+~-abcdefghijklmnopqrstuvwxyz" for c in a.version):
        sys.exit(f"invalid version: {a.version}")
    path, n = build(a.version, a.out)
    print(f"{path} ({n} files, {os.path.getsize(path) // 1024} KiB)")


if __name__ == "__main__":
    main()
