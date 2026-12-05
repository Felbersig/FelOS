#!/usr/bin/env python3
"""FelOS Calamares job: install the optional desktop chosen on the netinstall page
(KDE Plasma) - never fails the installation: without internet it is skipped and the
system keeps the Xfce glass desktop.

The netinstall selection is consumed here (removed from globalstorage) so that the
regular 'packages' module only removes the live-session packages.
"""
import libcalamares
from libcalamares.utils import debug, target_env_call, warning

import gettext
_ = gettext.translation("calamares-python", localedir=libcalamares.utils.gettext_path(),
                        languages=libcalamares.utils.gettext_languages(), fallback=True).gettext


def pretty_name():
    return _("Installing the optional desktop")


def _collect(ops):
    pkgs = []
    for op in ops or []:
        if not isinstance(op, dict):
            continue
        for key in ("install", "try_install"):
            for item in op.get(key, []) or []:
                name = item.get("package") if isinstance(item, dict) else item
                if name and name not in pkgs:
                    pkgs.append(str(name))
    return pkgs


def run():
    gs = libcalamares.globalstorage
    pkgs = _collect(gs.value("packageOperations"))
    gs.insert("packageOperations", [])
    if not pkgs:
        debug("felos-desktop: nothing selected, keeping Xfce")
        return None
    root = gs.value("rootMountPoint")
    debug(f"felos-desktop: installing {pkgs}")
    libcalamares.job.setprogress(0.05)
    target_env_call(["sh", "-c", "apt-get -q update || true"])
    libcalamares.job.setprogress(0.25)
    have = target_env_call(["sh", "-c", f"apt-cache policy {pkgs[0]} | grep -q 'Candidate: [0-9]'"])
    if have != 0:
        warning("felos-desktop: package lists unavailable (offline?) - skipping, Xfce stays default")
        target_env_call(["sh", "-c", "mkdir -p /var/lib/felos && echo offline > /var/lib/felos/optional-desktop"])
        return None
    rc = target_env_call(["sh", "-c",
                          "DEBIAN_FRONTEND=noninteractive apt-get install -y -q "
                          "-o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold "
                          + " ".join(pkgs)])
    libcalamares.job.setprogress(0.95)
    state = "installed" if rc == 0 else "failed"
    target_env_call(["sh", "-c", f"mkdir -p /var/lib/felos && echo {state} > /var/lib/felos/optional-desktop"])
    if rc != 0:
        warning(f"felos-desktop: apt-get failed ({rc}) - Xfce stays the default session")
    debug(f"felos-desktop: done ({state}) in {root}")
    return None
