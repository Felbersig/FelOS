"""FelOS panel layouts (xfce4-panel), switchable live.

  felos-layout apply floating|integrated|top
  felos-layout export floating <xml>    # used at build time for /etc/skel
  felos-layout dock-watch               # keeps the floating dock above the bar

Snap positions (xfce4-panel 4.20 panel-window.c): 0 free (x;y = center of the panel),
6 top-left, 8 bottom-left, 10 bottom-center, 11 top, 12 bottom.
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
from xml.sax.saxutils import escape

from . import colors as C
from . import settings as S

BAR_SIZE = {"floating": 36, "integrated": 46, "top": 32}
DOCK_LAYOUTS = ("floating", "top")      # layouts that use FelOS Dock (open apps)
# Bump when the generated panel changes: users get their layout re-applied after an update
LAYOUT_REV = 2
DOCK_SIZE = 50
DOCK_GAP = 10

PINNED = ["kitty.desktop", "thunar.desktop", "firefox-esr.desktop",
          "felos-tools.desktop", "felos-control.desktop", "org.xfce.mousepad.desktop"]

CONF_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "xfce4")


def T(t, v):
    return (t, v)


def _desktop_path(name):
    for d in (os.path.expanduser("~/.local/share/applications"), "/usr/share/applications"):
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    return os.path.join("/usr/share/applications", name)


def _rgba_list(hexcol, a):
    r, g, b = C.hex_to_rgb(hexcol)
    return [T("double", round(r / 255, 4)), T("double", round(g / 255, 4)),
            T("double", round(b / 255, 4)), T("double", a)]


# ---------------------------------------------------------------- plugins
def _whisker(pid):
    props = {
        "button-icon": T("string", "felos-menu"),
        "button-title": T("string", "FelOS"),
        "show-button-title": T("bool", False),
        "show-button-icon": T("bool", True),
        "button-single-row": T("bool", False),
        "launcher-show-name": T("bool", True),
        "launcher-show-description": T("bool", False),
        "launcher-show-tooltip": T("bool", True),
        "launcher-icon-size": T("int", 3),
        "category-show-name": T("bool", True),
        "category-icon-size": T("int", 1),
        "hover-switch-category": T("bool", True),
        "view-mode": T("int", 1),
        "default-category": T("int", 0),
        "recent-items-max": T("int", 10),
        # search on top, session buttons top-right next to the profile, categories on the left
        "position-search-alternate": T("bool", False),
        "position-commands-alternate": T("bool", False),
        "position-categories-alternate": T("bool", True),
        "stay-on-focus-out": T("bool", False),
        "confirm-session-command": T("bool", True),
        "menu-width": T("int", 600),
        "menu-height": T("int", 640),
        # < 100 makes whisker use an RGBA window: rounded glass corners
        "menu-opacity": T("int", 94),
        "profile-shape": T("int", 0),
        "show-command-settings": T("bool", True),
        "show-command-lockscreen": T("bool", True),
        "show-command-switchuser": T("bool", False),
        "show-command-logoutuser": T("bool", False),
        "show-command-restart": T("bool", True),
        "show-command-shutdown": T("bool", True),
        "show-command-suspend": T("bool", False),
        "show-command-hibernate": T("bool", False),
        "show-command-logout": T("bool", True),
        "show-command-menueditor": T("bool", True),
        "show-command-profile": T("bool", True),
        "command-settings": T("string", "felos-control"),
        "command-lockscreen": T("string", "xflock4"),
        "favorites": [T("string", f) for f in PINNED],
    }
    return ("whiskermenu", props, None)


def _docklike(pid, p, size, pinned=True):
    """pinned=False: the dock only shows the applications that are open."""
    acc = C.hex_to_rgb(p["accent"])
    pins = ";".join(_desktop_path(x) for x in PINNED) + ";" if pinned else ""
    rc = "[user]\n" + \
        f"pinned={pins}\n" + \
        "indicatorOrientation=0\nindicatorStyle=1\ninactiveIndicatorStyle=1\n" + \
        "indicatorColorFromTheme=false\n" + \
        f"indicatorColor=rgb({acc[0]},{acc[1]},{acc[2]})\n" + \
        "inactiveColor=rgba(236,230,233,0.55)\n" + \
        "onlyDisplayVisible=false\nonlyDisplayScreen=false\nshowPreviews=true\nshowWindowCount=false\n" + \
        "noWindowsListIfSingle=true\nmiddleButtonBehavior=1\n" + \
        f"forceIconSize=true\niconSize={max(16, size - 16)}\n"
    return ("docklike", {}, rc)


def _launcher(desktop):
    """One-click launcher (bar of the floating layout)."""
    return ("launcher", {"items": [T("string", _desktop_path(desktop))],
                         "show-tooltips": T("bool", True), "move-first": T("bool", False),
                         "disable-tooltips": T("bool", False)}, None)


def _genmon(pid):
    rc = ("Command=/usr/lib/felos/felos-netinfo\nUseLabel=0\nText=\nUpdatePeriod=5000\n"
          "Font=Inter Semi-Bold 9\nEnableSingleRow=true\n")
    props = {"command": T("string", "/usr/lib/felos/felos-netinfo"), "use-label": T("bool", False),
             "update-period": T("int", 5000), "font": T("string", "Inter Semi-Bold 9"),
             "enable-single-row": T("bool", True), "text": T("string", "")}
    return ("genmon", props, rc)


def _clock(pid, two_lines=False):
    props = {"mode": T("uint", 2), "digital-layout": T("uint", 3),
             "digital-time-format": T("string", "%H:%M" if two_lines else "%a %d %b   %H:%M"),
             "tooltip-format": T("string", "%A %d %B %Y"),
             "digital-time-font": T("string", "Inter Semi-Bold 10")}
    return ("clock", props, None)


def _actions(pid):
    props = {"appearance": T("uint", 0),
             "items": [T("string", x) for x in (
                 "+lock-screen", "-switch-user", "-separator", "-suspend", "-hibernate",
                 "-hybrid-sleep", "-separator", "-shutdown", "-restart", "-separator",
                 "-logout", "+logout-dialog")]}
    return ("actions", props, None)


def _sep(expand=False):
    return ("separator", {"style": T("uint", 0), "expand": T("bool", expand)}, None)


def _systray():
    return ("systray", {"square-icons": T("bool", True), "icon-size": T("int", 18),
                        "single-row": T("bool", True), "hide-new-items": T("bool", False)}, None)


def _pager():
    return ("pager", {"rows": T("uint", 1), "miniature-view": T("bool", False),
                      "workspace-scrolling": T("bool", True)}, None)


def _pulse():
    return ("pulseaudio", {"enable-keyboard-shortcuts": T("bool", True),
                           "show-notifications": T("bool", True)}, None)


def _power():
    return ("power-manager-plugin", {}, None)


# ---------------------------------------------------------------- presets
def build(name, p, screen=None):
    """Return (panels, plugins) where panels = [(id, props, [plugin ids])]."""
    plugins = {}
    nid = [0]

    def add(spec):
        nid[0] += 1
        plugins[nid[0]] = spec
        return nid[0]

    bar = BAR_SIZE[name]
    panels = []
    right = lambda: [add(_genmon(0)), add(_sep()), add(_systray()), add(_pulse()), add(_power()),
                     add(_sep()), add(_clock(0)), add(_sep()), add(_actions(0))]

    if name == "integrated":
        ids = [add(_whisker(0)), add(_pager()), add(_sep(True)), add(_docklike(0, p, bar)),
               add(_sep(True))] + right()
        panels.append((1, {"position": T("string", "p=8;x=0;y=0"), "length": T("uint", 100),
                           "position-locked": T("bool", True), "size": T("uint", bar),
                           "icon-size": T("uint", 20), "dark-mode": T("bool", True),
                           "background-style": T("uint", 1),
                           "background-rgba": _rgba_list(C.mix(p["background"], p["secondary"], 0.1), p["panel_alpha"])},
                       ids))
    elif name == "top":
        # same composition as the default, bar on top; FelOS Dock floats at the bottom edge
        ids = [add(_whisker(0)), add(_sep())] + \
              [add(_launcher(d)) for d in PINNED if d != "org.xfce.mousepad.desktop"] + \
              [add(_sep()), add(_pager()), add(_sep(True))] + right()
        panels.append((1, {"position": T("string", "p=6;x=0;y=0"), "length": T("uint", 100),
                           "position-locked": T("bool", True), "size": T("uint", bar),
                           "icon-size": T("uint", 18), "dark-mode": T("bool", True),
                           "background-style": T("uint", 1),
                           "background-rgba": _rgba_list(C.mix(p["background"], p["secondary"], 0.1), p["panel_alpha"])},
                       ids))
    else:  # floating (default): bar with menu + launchers, floating dock = open apps only
        ids = [add(_whisker(0)), add(_sep())] + \
              [add(_launcher(d)) for d in PINNED if d != "org.xfce.mousepad.desktop"] + \
              [add(_sep()), add(_pager()), add(_sep(True))] + right()
        panels.append((1, {"position": T("string", "p=8;x=0;y=0"), "length": T("uint", 100),
                           "position-locked": T("bool", True), "size": T("uint", bar),
                           "icon-size": T("uint", 20), "dark-mode": T("bool", True),
                           "background-style": T("uint", 1),
                           "background-rgba": _rgba_list(C.mix(p["background"], p["secondary"], 0.1), p["panel_alpha"])},
                       ids))
        # the floating dock itself is felos-dock (open apps only, hover animation)
    return panels, plugins


def dock_center(w, h):
    return w // 2, h - BAR_SIZE["floating"] - DOCK_GAP - DOCK_SIZE // 2


# ---------------------------------------------------------------- xfconf XML
def _xml_prop(name, val, indent):
    pad = "  " * indent
    if isinstance(val, list):
        inner = "".join(f'{pad}  <value type="{t}" value="{escape(_fmt(v), {chr(34): "&quot;"})}"/>\n' for t, v in val)
        return f'{pad}<property name="{name}" type="array">\n{inner}{pad}</property>\n'
    t, v = val
    return f'{pad}<property name="{name}" type="{t}" value="{escape(_fmt(v), {chr(34): "&quot;"})}"/>\n'


def _fmt(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def to_xml(panels, plugins):
    out = ['<?xml version="1.0" encoding="UTF-8"?>\n\n<channel name="xfce4-panel" version="1.0">\n',
           '  <property name="configver" type="int" value="2"/>\n',
           '  <property name="panels" type="array">\n']
    out += [f'    <value type="int" value="{pid}"/>\n' for pid, _, _ in panels]
    out.append('    <property name="dark-mode" type="bool" value="true"/>\n')
    for pid, props, ids in panels:
        out.append(f'    <property name="panel-{pid}" type="empty">\n')
        for k, v in props.items():
            out.append(_xml_prop(k, v, 3))
        out.append(_xml_prop("plugin-ids", [("int", i) for i in ids], 3))
        out.append("    </property>\n")
    out.append("  </property>\n  <property name=\"plugins\" type=\"empty\">\n")
    for i, (ptype, props, _rc) in sorted(plugins.items()):
        if props:
            out.append(f'    <property name="plugin-{i}" type="string" value="{ptype}">\n')
            for k, v in props.items():
                out.append(_xml_prop(k, v, 3))
            out.append("    </property>\n")
        else:
            out.append(f'    <property name="plugin-{i}" type="string" value="{ptype}"/>\n')
    out.append("  </property>\n</channel>\n")
    return "".join(out)


def write_config(conf_dir, panels, plugins):
    xml_dir = os.path.join(conf_dir, "xfconf", "xfce-perchannel-xml")
    pdir = os.path.join(conf_dir, "panel")
    os.makedirs(xml_dir, exist_ok=True)
    if os.path.isdir(pdir):
        shutil.rmtree(pdir)
    os.makedirs(pdir)
    with open(os.path.join(xml_dir, "xfce4-panel.xml"), "w", encoding="utf-8") as fh:
        fh.write(to_xml(panels, plugins))
    for i, (ptype, _props, rc) in plugins.items():
        if rc:
            with open(os.path.join(pdir, f"{ptype}-{i}.rc"), "w", encoding="utf-8") as fh:
                fh.write(rc)


# ---------------------------------------------------------------- live apply
def screen_size():
    try:
        import gi
        gi.require_version("Gdk", "3.0")
        from gi.repository import Gdk
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        g = mon.get_geometry()
        return g.width, g.height
    except Exception:
        pass
    try:
        out = subprocess.run(["xrandr", "--current"], capture_output=True, text=True).stdout
        for ln in out.splitlines():
            if " connected" in ln and "x" in ln and "+" in ln:
                geo = [t for t in ln.split() if "x" in t and "+" in t][0]
                w, rest = geo.split("x", 1)
                return int(w), int(rest.split("+")[0])
    except Exception:
        pass
    return 1920, 1080


def apply(name):
    from . import theme
    s = S.save({"layout": name})
    p = theme.palette(s)
    panels, plugins = build(name, p, screen_size())
    subprocess.run(["xfce4-panel", "--quit"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.6)
    subprocess.run(["pkill", "-x", "xfconfd"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(20):
        if subprocess.run(["pgrep", "-x", "xfconfd"], stdout=subprocess.DEVNULL).returncode:
            break
        time.sleep(0.15)
    write_config(CONF_DIR, panels, plugins)
    # setsid -f: the panel is re-parented to init, so a long-running caller (Control Center)
    # never keeps a zombie around after the next restart
    subprocess.run(["setsid", "-f", "xfce4-panel"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    from . import dock
    time.sleep(1.5)
    theme.panel_colors(p, theme.current_wallpaper(), s)   # frosted bar for this layout
    from . import migrate
    migrate.mark_layout(LAYOUT_REV)
    if name in DOCK_LAYOUTS:
        dock.start()
    else:
        dock.stop()
    return name


def _query(prop):
    r = subprocess.run(["xfconf-query", "-c", "xfce4-panel", "-p", prop], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def reposition_dock():
    if S.load().get("layout") != "floating":
        return
    pos = _query("/panels/panel-2/position")
    if pos is None or not pos.startswith("p=0"):
        return
    x, y = dock_center(*screen_size())
    want = f"p=0;x={x};y={y}"
    if pos != want:
        subprocess.run(["xfconf-query", "-c", "xfce4-panel", "-p", "/panels/panel-2/position", "-s", want])


def dock_watch():
    """Keep the floating dock centered above the bar when the resolution changes (VM resize...)."""
    import gi
    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, GLib, Gtk
    scr = Gdk.Screen.get_default()
    pending = [None]

    def later(*_):
        if pending[0]:
            GLib.source_remove(pending[0])
        pending[0] = GLib.timeout_add(800, lambda: (reposition_dock(), pending.__setitem__(0, None), False)[2])

    scr.connect("size-changed", later)
    scr.connect("monitors-changed", later)
    GLib.timeout_add(1500, lambda: (reposition_dock(), False)[1])
    Gtk.main()


def main(argv=None):
    ap = argparse.ArgumentParser(prog="felos-layout")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("apply")
    a.add_argument("name", choices=list(BAR_SIZE))
    e = sub.add_parser("export")
    e.add_argument("name", choices=list(BAR_SIZE))
    e.add_argument("conf_dir", help="target .config/xfce4 directory")
    sub.add_parser("dock-watch")
    sub.add_parser("reposition")
    args = ap.parse_args(argv)
    if args.cmd == "apply":
        print("layout:", apply(args.name))
    elif args.cmd == "export":
        from . import theme
        p = theme.palette(dict(S.load(), effects="full"))
        write_config(args.conf_dir, *build(args.name, p, (1920, 1080)))
    elif args.cmd == "dock-watch":
        dock_watch()
    elif args.cmd == "reposition":
        reposition_dock()


if __name__ == "__main__":
    sys.exit(main())
