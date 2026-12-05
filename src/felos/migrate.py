"""Per-user upgrades after a FelOS update.

/etc/skel only reaches users created after the install, so every change of a default that
lives in the user's home is a numbered step here. felos-session runs the pending steps at
login and felos-update runs them right after installing a new felos-desktop package.
Steps must be idempotent and must not destroy user data (back files up instead).
"""
import json
import os
import shutil
import time

from . import settings as S

STATE_FILE = os.path.join(S.CONFIG_DIR, "migrations.json")


def _state():
    try:
        with open(STATE_FILE, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def _save(st):
    os.makedirs(S.CONFIG_DIR, exist_ok=True)
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(st, fh, indent=2, sort_keys=True)
    os.replace(tmp, STATE_FILE)


# ---------------------------------------------------------------- steps
def _logout_dialog():
    """Logout dialog: no Switch user / Hibernate / Hybrid sleep / screenshot"""
    from .theme import _xfconf
    for prop in ("/shutdown/ShowSwitchUser", "/shutdown/ShowHibernate", "/shutdown/ShowHybridSleep"):
        _xfconf("xfce4-session", prop, "bool", "false")
    _xfconf("xfce4-session", "/general/ShowScreenshots", "bool", "false")
    _xfconf("xfce4-screensaver", "/lock/user-switching/enabled", "bool", "false")


ZSHRC_STUB = """# ~/.zshrc - FelOS
# The FelOS shell setup (prompt, completion, aliases, plugins) lives in
# /usr/share/felos/shell/felos.zsh and is updated with FelOS (felos-update).
# Put your own settings below, or in ~/.config/felos/zsh-local.zsh.
[ -r /usr/share/felos/shell/felos.zsh ] && source /usr/share/felos/shell/felos.zsh
"""


def _zshrc():
    """Shell setup now comes from the system (old ~/.zshrc kept as ~/.zshrc.felos-old)"""
    rc = os.path.expanduser("~/.zshrc")
    try:
        with open(rc, encoding="utf-8") as fh:
            cur = fh.read()
    except OSError:
        cur = None
    if cur is not None and ("felos/shell/felos.zsh" in cur or not cur.startswith("# ~/.zshrc - FelOS")):
        return      # already migrated, or not the FelOS file: leave it alone
    if cur is not None:
        shutil.copy2(rc, rc + ".felos-old")
    with open(rc, "w", encoding="utf-8") as fh:
        fh.write(ZSHRC_STUB)


STEPS = [_logout_dialog, _zshrc]


# ---------------------------------------------------------------- API
def mark_current(layout_rev):
    """New user: the files from /etc/skel are already up to date."""
    st = _state()
    st.update(step=len(STEPS), layout_rev=layout_rev, stamp=time.time())
    _save(st)


def mark_layout(layout_rev):
    st = _state()
    st["layout_rev"] = layout_rev
    _save(st)


def layout_outdated(layout_rev):
    return _state().get("layout_rev", 0) < layout_rev


def run():
    """Run the pending steps; returns the descriptions of what was done."""
    st = _state()
    done = []
    for i in range(st.get("step", 0), len(STEPS)):
        fn = STEPS[i]
        try:
            fn()
            done.append(fn.__doc__ or fn.__name__)
        except Exception as e:      # never block the session on a migration
            print(f"felos-migrate: step {i + 1} failed: {e}")
        st["step"] = i + 1
        _save(st)
    return done
