"""Start/stop compositing according to the FelOS effects level.

light -> xfwm4's built-in compositor: transparency (glass panel, dock, terminal) and
         shadows. Reliable everywhere (default, also what "auto" means).
full  -> picom (glx): blur behind translucent surfaces + rounded corners. Opt-in from the
         Control Center / Welcome with an automatic rollback if not confirmed.
off   -> no compositing at all (maximum performance).

Emergency: Ctrl+Alt+Shift+F12 runs `felos-theme effects light`.
"""
import os
import subprocess
import time

CONF = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "picom", "picom.conf")


def _xfwm(prop, typ, value):
    subprocess.run(["xfconf-query", "-c", "xfwm4", "-p", prop, "-n", "-t", typ, "-s", value],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _xfwm_compositing(on):
    _xfwm("/general/use_compositing", "bool", "true" if on else "false")


def _running():
    return subprocess.run(["pgrep", "-x", "picom"], stdout=subprocess.DEVNULL).returncode == 0


def _spawn(cmd):
    """Fully detached (setsid -f): no zombie left behind if picom exits."""
    log = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "felos-picom.log")
    with open(log, "ab") as fh:
        subprocess.run(["setsid", "-f"] + cmd, stdout=fh, stderr=fh)


def stop():
    subprocess.run(["pkill", "-x", "picom"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(20):
        if not _running():
            return
        time.sleep(0.1)


def start(level):
    if level == "off":
        stop()
        _xfwm_compositing(False)
        return
    if level != "full":
        stop()
        _xfwm("/general/show_frame_shadow", "bool", "true")
        _xfwm("/general/show_popup_shadow", "bool", "true")
        _xfwm("/general/show_dock_shadow", "bool", "false")
        _xfwm_compositing(True)
        return
    # full glass: picom takes over the compositing
    _xfwm_compositing(False)
    time.sleep(0.4)
    if _running():
        return
    _spawn(["picom", "--config", CONF])
    time.sleep(1.5)
    if not _running():
        _spawn(["picom", "--config", CONF, "--backend", "xrender"])
        time.sleep(1.5)
    if not _running():
        _xfwm_compositing(True)


def restart(level):
    stop()
    start(level)
