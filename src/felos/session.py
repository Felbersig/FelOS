"""felos-session: runs at every XFCE login (autostart).

- first login: generate the user's theme copy (wallpaper, icons, kitty, picom...)
- after a FelOS update (new version): regenerate it, run the per-user migrations and
  re-apply the panel layout if its generator changed
- start the compositor for the chosen effects level and FelOS Dock
"""
import json
import os
import subprocess
import sys
import time

from . import compositor, layout, migrate, settings as S, theme


STAMP = os.path.join(S.CONFIG_DIR, "session-version")


def version():
    try:
        with open(os.path.join(S.SHARE, "version"), encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return "dev"


def notify(title, body):
    subprocess.run(["notify-send", "-a", "FelOS", "-i", "felos-control", title, body],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def refresh_user(s=None, reload=False):
    """Regenerate the user's theme files with the installed FelOS version."""
    s = s or S.load()
    p = theme.palette(s)
    if reload:
        theme.apply_user(reload=True)
        wall = theme.current_wallpaper()
    else:
        wall = theme.write_user_files(s, p)
        # point the running session at the freshly generated files
        theme._xfconf("xsettings", "/Net/ThemeName", "string", theme.THEME_NAME)
        theme._xfconf("xsettings", "/Net/IconThemeName", "string", theme.ICON_THEME_NAME)
        theme._xfconf("xfwm4", "/general/theme", "string", theme.THEME_NAME)
        theme.set_wallpaper(wall)
    os.makedirs(S.CONFIG_DIR, exist_ok=True)
    with open(STAMP, "w") as fh:
        fh.write(version())
    return p, wall


def upgrade_user(reload=False):
    """Everything a user needs after a felos-desktop update. Returns a summary."""
    s = S.load()
    done = migrate.run()
    p, _wall = refresh_user(s, reload=reload)
    relayout = migrate.layout_outdated(layout.LAYOUT_REV)
    if relayout:
        layout.apply(s.get("layout", "floating"))      # also restarts the panel and the dock
        done.append("Panel layout updated")
    return done, relayout


def upgrade_running_session():
    """`felos-session --upgrade`: run by felos-update (with the new code) in the user's session."""
    done, relayout = upgrade_user(reload=True)
    s = S.load()
    if not relayout:
        from . import dock
        if s.get("layout", "floating") in layout.DOCK_LAYOUTS:
            dock.start()            # --replace: the dock restarts with the new code
        else:
            dock.stop()
    for line in done:
        print(f"  - {line}")
    notify(f"FelOS updated to {version()}", "\n".join(done) if done else "Theme regenerated")
    return 0


def main():
    if "--upgrade" in sys.argv[1:]:
        return upgrade_running_session()
    s = S.load()
    first = not os.path.exists(os.path.join(theme.USER_THEMES, theme.THEME_NAME, "gtk-3.0", "gtk.css"))
    old = open(STAMP).read().strip() if os.path.exists(STAMP) else ""
    relayout = False
    if first:
        refresh_user(s)
        migrate.mark_current(layout.LAYOUT_REV)
    elif old != version():
        done, relayout = upgrade_user()
        notify(f"FelOS updated to {version()}", "\n".join(done) if done else "Theme regenerated")
    else:
        state = {}
        try:
            with open(os.path.join(S.CONFIG_DIR, "state.json")) as fh:
                state = json.load(fh)
        except (OSError, ValueError):
            pass
        if state.get("wallpaper") and os.path.exists(state["wallpaper"]):
            theme.set_wallpaper(state["wallpaper"])
    if relayout:            # layout.apply() already did the bar, compositor stays below
        compositor.start(theme.palette(s)["effects"])
        return 0
    p = theme.palette(s)
    # frosted-glass bar for the current resolution
    theme.panel_colors(p, theme.current_wallpaper(), s)
    compositor.start(p["effects"])
    if s.get("layout", "floating") in layout.DOCK_LAYOUTS:
        time.sleep(1.5)       # let xfce4-panel map the bar first
        from . import dock
        dock.start()
    return 0


if __name__ == "__main__":
    sys.exit(main())
