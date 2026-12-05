#!/usr/bin/env python3
"""Offline smoke test of the FelOS python package (no GTK / rsvg needed).

  python devtools/smoke_test.py            (from the repo root)
"""
import os
import sys
import tempfile
import xml.dom.minidom

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ["FELOS_SHARE"] = os.path.join(ROOT, "src", "share")
tmp = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = os.path.join(tmp, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(tmp, "data")

import importlib  # noqa: E402
os.makedirs(os.path.join(ROOT, "src", "share", "artwork", "logo"), exist_ok=True)

from felos import colors as C, settings as S  # noqa: E402
from felos import theme, layout, wallpapers  # noqa: E402

ok = 0
for name, (a, b) in S.PRESETS.items():
    p = theme.palette(dict(S.DEFAULTS, accent=a, secondary=b, effects="full"))
    css = theme.gtk3_css(p)
    assert "@define-color felos_accent" in css and css.count("{") == css.count("}"), name
    theme.picom_conf(p)
    theme.kitty_conf(p)
    for w in wallpapers.NAMES:
        xml.dom.minidom.parseString(wallpapers.svg(w, p))
    for k, svg in theme.app_icons(p).items():
        xml.dom.minidom.parseString(svg)
    for kind in ("close", "hide", "maximize", "maximize-toggled", "menu", "shade", "stick-toggled"):
        for st in ("normal", "prelight", "pressed"):
            xml.dom.minidom.parseString(theme._xfwm_button_svg(kind, st, p, True))
    xml.dom.minidom.parseString(wallpapers.blurred(wallpapers.svg("slash", p)))
    ok += 1
print(f"palettes/css/wallpapers/icons OK for {ok} presets")

p = theme.palette(dict(S.DEFAULTS, effects="light"))
for preset in layout.BAR_SIZE:
    panels, plugins = layout.build(preset, p, (1920, 1080))
    x = layout.to_xml(panels, plugins)
    xml.dom.minidom.parseString(x)
    d = os.path.join(tmp, preset)
    layout.write_config(d, panels, plugins)
print("layouts OK:", ", ".join(layout.BAR_SIZE), "| dock center 1920x1080 =", layout.dock_center(1920, 1080))
print("folder color for FelOS red:", C.nearest_folder_color("#FA1E4E"), "| cyan:", C.nearest_folder_color("#00D1FF"))

try:
    from felos.tools import catalog
    cat = catalog.load(os.path.join(ROOT, "src", "share", "tools", "catalog.json"))
    print(f"catalog OK: {len(cat.packs)} packs, {len(cat.tools)} tools")
except ImportError:
    print("catalog: not yet")
