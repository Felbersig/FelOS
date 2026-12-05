"""FelOS theme engine.

Everything visual is generated from a handful of settings (accent, secondary,
background, effects level), so the whole desktop can be recolored live:

  felos-theme apply                 # regenerate + reload for the current user
  felos-theme apply --accent '#00D1FF' --secondary '#06394A'
  felos-theme effects full|light|off|auto
  sudo felos-theme system           # login screen, GRUB and boot splash (+ /usr/share/themes/FelOS)
"""
import argparse
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

from . import colors as C
from . import settings as S
from . import wallpapers as WP

THEME_NAME = "FelOS"
ICON_THEME_NAME = "Papirus-FelOS"
HOME = os.path.expanduser("~")
USER_THEMES = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.join(HOME, ".local/share")), "themes")
USER_ICONS = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.join(HOME, ".local/share")), "icons")
CONFIG = os.environ.get("XDG_CONFIG_HOME", os.path.join(HOME, ".config"))


# ---------------------------------------------------------------- palette
def palette(s):
    acc = s["accent"] if C.valid(s["accent"]) else S.DEFAULTS["accent"]
    sec = s["secondary"] if C.valid(s["secondary"]) else S.DEFAULTS["secondary"]
    bg = s["background"] if C.valid(s.get("background", "")) else S.DEFAULTS["background"]
    eff = resolve_effects(s.get("effects", "auto"))
    # (panel, menu, tooltip, terminal) opacity
    glass = {"full": (0.62, 0.80, 0.86, 0.84), "light": (0.82, 0.92, 0.94, 0.90),
             "off": (1.0, 1.0, 1.0, 1.0)}[eff]
    base = C.mix(bg, "#000000", 0.25)
    p = {
        "accent": acc,
        "secondary": sec,
        "background": bg,
        "effects": eff,
        "radius": int(s.get("corner_radius", 12)),
        "bg": C.mix(bg, "#2A2530", 0.55),
        "bg_alt": C.mix(bg, "#211C24", 0.60),
        "base": base,
        "surface": C.mix(bg, "#3A3340", 0.62),
        "surface_hover": C.mix(bg, "#4A4150", 0.62),
        "border": C.mix(bg, "#4A4350", 0.55),
        "titlebar": C.mix(bg, "#26212A", 0.65),
        "fg": "#ECE6E9",
        "muted": "#A0959B",
        "accent_light": C.lighten(acc, 0.22),
        "accent_dark": C.darken(acc, 0.28),
        "accent_fg": C.readable_on(acc),
        "panel_alpha": glass[0],
        "menu_alpha": glass[1],
        "tooltip_alpha": glass[2],
        "term_alpha": glass[3],
    }
    p["glass_panel"] = C.rgba(C.mix(bg, sec, 0.10), p["panel_alpha"])
    p["glass_menu"] = C.rgba(C.mix(bg, "#1E1A22", 0.5), p["menu_alpha"])
    p["glass_tooltip"] = C.rgba(C.mix(bg, "#1E1A22", 0.5), p["tooltip_alpha"])
    return p


def resolve_effects(level):
    """auto = light: xfwm4's compositor (glass transparency + shadows) is safe on every
    GPU and in VMs; blur ("full", picom) is an explicit opt-in with rollback."""
    if level in ("full", "light", "off"):
        return level
    return "light"


def has_real_gpu():
    drivers = set()
    for d in glob.glob("/sys/class/drm/card*/device/driver"):
        drivers.add(os.path.basename(os.path.realpath(d)))
    return bool(drivers & {"i915", "xe", "amdgpu", "radeon", "nouveau", "nvidia"})


# ---------------------------------------------------------------- helpers
def _write(path, text, mode=0o644):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.chmod(tmp, mode)
    os.replace(tmp, path)


def _run(*cmd, check=False, quiet=True):
    try:
        return subprocess.run(cmd, check=check, stdout=subprocess.DEVNULL if quiet else None,
                              stderr=subprocess.DEVNULL if quiet else None).returncode
    except FileNotFoundError:
        return 127


def _svg_to_png(svg_text, out, w=None, h=None):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    src = out + ".svg"
    with open(src, "w", encoding="utf-8") as fh:
        fh.write(svg_text)
    cmd = ["rsvg-convert", "-o", out]
    if w:
        cmd += ["-w", str(w)]
    if h:
        cmd += ["-h", str(h)]
    subprocess.run(cmd + [src], check=True)
    os.unlink(src)


def share(*parts):
    return os.path.join(S.SHARE, *parts)


def svg_inner(svg):
    """Content of the root <svg> element (to embed one SVG into another)."""
    import re
    m = re.search(r"<svg\b[^>]*>(.*)</svg>", svg, re.S)
    return m.group(1) if m else svg


# ---------------------------------------------------------------- GTK
def gtk3_css(p):
    header = [f"/* FelOS GTK3 theme - generated {time.strftime('%Y-%m-%d %H:%M')} */",
              '@import url("resource:///org/gtk/libgtk/theme/Adwaita/gtk-contained-dark.css");', ""]
    defs = {
        "felos_accent": p["accent"], "felos_accent_light": p["accent_light"],
        "felos_accent_dark": p["accent_dark"], "felos_accent_fg": p["accent_fg"],
        "felos_secondary": p["secondary"], "felos_bg": p["bg"], "felos_bg_alt": p["bg_alt"],
        "felos_base": p["base"], "felos_surface": p["surface"], "felos_surface_hover": p["surface_hover"],
        "felos_border": p["border"], "felos_titlebar": p["titlebar"], "felos_fg": p["fg"],
        "felos_muted": p["muted"], "felos_glass_panel": p["glass_panel"],
        "felos_glass_menu": p["glass_menu"], "felos_glass_tooltip": p["glass_tooltip"],
        # standard names used by apps doing custom drawing
        "theme_bg_color": p["bg"], "theme_fg_color": p["fg"], "theme_base_color": p["base"],
        "theme_text_color": p["fg"], "theme_selected_bg_color": p["accent"],
        "theme_selected_fg_color": p["accent_fg"], "insensitive_bg_color": p["bg_alt"],
        "insensitive_fg_color": p["muted"], "borders": p["border"],
        "theme_unfocused_selected_bg_color": p["accent_dark"],
        "accent_color": p["accent"], "accent_bg_color": p["accent"],
    }
    header += [f"@define-color {k} {v};" for k, v in defs.items()]
    with open(share("theme", "gtk3-rules.css"), encoding="utf-8") as fh:
        rules = fh.read()
    return "\n".join(header) + "\n\n" + rules


def gtk4_css(p):
    return f"""/* FelOS - libadwaita / GTK4 accent (generated) */
@define-color accent_color {p['accent_light']};
@define-color accent_bg_color {p['accent']};
@define-color accent_fg_color {p['accent_fg']};
@define-color window_bg_color {p['bg']};
@define-color window_fg_color {p['fg']};
@define-color view_bg_color {p['base']};
@define-color view_fg_color {p['fg']};
@define-color headerbar_bg_color {p['titlebar']};
@define-color headerbar_fg_color {p['fg']};
@define-color card_bg_color {p['surface']};
@define-color sidebar_bg_color {p['bg_alt']};
@define-color popover_bg_color {p['bg_alt']};
@define-color dialog_bg_color {p['bg']};
:root {{ --accent-bg-color: {p['accent']}; --accent-fg-color: {p['accent_fg']}; --accent-color: {p['accent_light']}; }}
"""


# ---------------------------------------------------------------- xfwm4
_XFWM_TITLE_H = 30
_XFWM_BTN_W = 34


def _xfwm_frame_svg(w, h, fill, line, top_line=True):
    s = f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}"><rect width="{w}" height="{h}" fill="{fill}"/>'
    if top_line:
        s += f'<rect width="{w}" height="2" fill="{line}"/>'
    return s + "</svg>"


def _xfwm_button_svg(kind, state, p, active):
    w, h = _XFWM_BTN_W, _XFWM_TITLE_H
    fill = p["titlebar"] if active else p["bg"]
    line = p["accent"] if active else p["border"]
    fg = p["fg"] if active else p["muted"]
    bgshape = ""
    if state in ("prelight", "pressed"):
        col = p["accent"] if kind == "close" else p["surface_hover"]
        if state == "pressed":
            col = p["accent_dark"] if kind == "close" else p["surface"]
        # angular GX-like pill (parallelogram)
        bgshape = (f'<polygon points="9,8 {w-5},8 {w-9},{h-6} 5,{h-6}" fill="{col}"/>')
        fg = "#FFFFFF" if kind == "close" else p["fg"]
    cx, cy = w / 2, h / 2 + 1
    sw = 1.6
    g = ""
    if kind == "close":
        d = 4.6
        g = (f'<path d="M{cx-d},{cy-d} L{cx+d},{cy+d} M{cx+d},{cy-d} L{cx-d},{cy+d}" '
             f'stroke="{fg}" stroke-width="{sw}" stroke-linecap="square"/>')
    elif kind == "hide":
        g = f'<path d="M{cx-5},{cy+3} L{cx+5},{cy+3}" stroke="{fg}" stroke-width="{sw}"/>'
    elif kind == "maximize":
        g = f'<rect x="{cx-5}" y="{cy-5}" width="10" height="10" fill="none" stroke="{fg}" stroke-width="{sw}"/>'
    elif kind == "maximize-toggled":
        g = (f'<rect x="{cx-5}" y="{cy-3}" width="8" height="8" fill="none" stroke="{fg}" stroke-width="{sw}"/>'
             f'<path d="M{cx-2},{cy-6} L{cx+6},{cy-6} L{cx+6},{cy+2}" fill="none" stroke="{fg}" stroke-width="{sw}"/>')
    elif kind in ("menu",):
        g = (f'<path d="M{cx-5},{cy-4} L{cx+5},{cy-4} M{cx-5},{cy} L{cx+5},{cy} M{cx-5},{cy+4} L{cx+5},{cy+4}" '
             f'stroke="{fg}" stroke-width="{sw}"/>')
    elif kind.startswith("shade"):
        flip = -1 if kind.endswith("toggled") else 1
        g = (f'<path d="M{cx-5},{cy+2*flip} L{cx},{cy-3*flip} L{cx+5},{cy+2*flip}" fill="none" '
             f'stroke="{fg}" stroke-width="{sw}"/>')
    elif kind.startswith("stick"):
        r = 3.2 if kind.endswith("toggled") else 2.2
        g = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fg}"/>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}">'
            f'<rect width="{w}" height="{h}" fill="{fill}"/><rect width="{w}" height="2" fill="{line}"/>'
            f'{bgshape}{g}</svg>')


def xfwm4_theme(p, outdir):
    os.makedirs(outdir, exist_ok=True)
    for f in glob.glob(os.path.join(outdir, "*.png")) + glob.glob(os.path.join(outdir, "*.xpm")):
        os.unlink(f)
    th, bw = _XFWM_TITLE_H, 2
    for active in (True, False):
        sfx = "active" if active else "inactive"
        fill = p["titlebar"] if active else p["bg"]
        line = p["accent"] if active else p["border"]
        side = p["border"] if not active else C.mix(p["border"], p["accent"], 0.25)
        for i in range(1, 6):
            _svg_to_png(_xfwm_frame_svg(4, th, fill, line), os.path.join(outdir, f"title-{i}-{sfx}.png"))
        _svg_to_png(_xfwm_frame_svg(bw, th, fill, line), os.path.join(outdir, f"top-left-{sfx}.png"))
        _svg_to_png(_xfwm_frame_svg(bw, th, fill, line), os.path.join(outdir, f"top-right-{sfx}.png"))
        for name, w, h in (("left", bw, 4), ("right", bw, 4), ("bottom", 4, bw),
                           ("bottom-left", bw, bw), ("bottom-right", bw, bw)):
            _svg_to_png(_xfwm_frame_svg(w, h, side, side, False), os.path.join(outdir, f"{name}-{sfx}.png"))
        for kind in ("close", "hide", "maximize", "maximize-toggled", "menu",
                     "shade", "shade-toggled", "stick", "stick-toggled"):
            for state in ("normal", "prelight", "pressed"):
                name = {"normal": sfx, "prelight": "prelight", "pressed": "pressed"}[state]
                if not active and state != "normal":
                    continue
                _svg_to_png(_xfwm_button_svg(kind, state, p, active),
                            os.path.join(outdir, f"{kind}-{name}.png"))
    themerc = f"""# FelOS xfwm4 theme (generated)
active_text_color={p['fg']}
inactive_text_color={p['muted']}
active_text_shadow_color={p['titlebar']}
inactive_text_shadow_color={p['bg']}
title_shadow_active=false
title_shadow_inactive=false
title_alignment=center
title_horizontal_offset=10
title_vertical_offset_active=1
title_vertical_offset_inactive=1
full_width_title=true
button_offset=4
button_spacing=0
maximized_offset=0
shadow_delta_height=0
shadow_delta_width=0
shadow_delta_x=0
shadow_delta_y=0
"""
    _write(os.path.join(outdir, "themerc"), themerc)


# ---------------------------------------------------------------- FelOS app icons (accent colored)
def _tile(p, inner):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">'
            f'<rect x="3" y="3" width="42" height="42" rx="11" fill="{C.mix(p["background"], "#2A2430", 0.5)}"/>'
            f'<rect x="3.75" y="3.75" width="40.5" height="40.5" rx="10.5" fill="none" stroke="{p["accent"]}" '
            f'stroke-opacity="0.55" stroke-width="1.5"/>{inner}</svg>')


def app_icons(p):
    a, al, ad = p["accent"], p["accent_light"], p["accent_dark"]
    fg = p["fg"]
    return {
        "felos-menu": (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">'
            f'<g transform="skewX(-14) translate(6,0)">'
            f'<rect x="8" y="8" width="14" height="14" rx="2" fill="{a}"/>'
            f'<rect x="26" y="8" width="14" height="14" rx="2" fill="{al}"/>'
            f'<rect x="8" y="26" width="14" height="14" rx="2" fill="{al}"/>'
            f'<rect x="26" y="26" width="14" height="14" rx="2" fill="{a}"/></g></svg>'),
        "felos-store": _tile(p,
            f'<path d="M13 18 H35 L33 37 H15 Z" fill="{a}"/>'
            f'<path d="M19 21 V15 A5 5 0 0 1 29 15 V21" fill="none" stroke="{al}" stroke-width="2.6" '
            f'stroke-linecap="round"/>'
            f'<path d="M20 27 L24 31 L29 25" fill="none" stroke="{fg}" stroke-width="2.4" '
            f'stroke-linecap="round" stroke-linejoin="round" opacity="0.9"/>'),
        "felos-tools": _tile(p,
            f'<g transform="skewX(-14) translate(5,0)">'
            f'<rect x="11" y="13" width="24" height="5" rx="1.5" fill="{a}"/>'
            f'<rect x="11" y="21.5" width="24" height="5" rx="1.5" fill="{al}"/>'
            f'<rect x="11" y="30" width="24" height="5" rx="1.5" fill="{ad}"/></g>'),
        "felos-control": _tile(p,
            f'<g stroke="{fg}" stroke-width="2" stroke-linecap="round" opacity="0.85">'
            f'<line x1="13" y1="16" x2="35" y2="16"/><line x1="13" y1="24" x2="35" y2="24"/>'
            f'<line x1="13" y1="32" x2="35" y2="32"/></g>'
            f'<circle cx="19" cy="16" r="3.6" fill="{a}"/><circle cx="29" cy="24" r="3.6" fill="{al}"/>'
            f'<circle cx="22" cy="32" r="3.6" fill="{a}"/>'),
        "felos-welcome": _tile(p,
            f'<path d="M24 11 L27.2 20.8 L37 24 L27.2 27.2 L24 37 L20.8 27.2 L11 24 L20.8 20.8 Z" fill="{a}"/>'
            f'<circle cx="34" cy="14" r="2.2" fill="{al}"/>'),
        "felos-install": _tile(p,
            f'<path d="M24 11 V28 M17 21.5 L24 28.5 L31 21.5" fill="none" stroke="{a}" stroke-width="3.2" '
            f'stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="M13 30 V35 H35 V30" fill="none" stroke="{fg}" stroke-width="2.4" stroke-linecap="round" '
            f'stroke-linejoin="round" opacity="0.85"/>'),
    }


def system_icons(p):
    """Line icons in the accent color for session actions (menu, bar, logout dialog),
    replacing the multicolor ones so everything follows the theme."""
    a = p["accent_light"]
    st = (f'fill="none" stroke="{a}" stroke-width="3.6" stroke-linecap="round" '
          f'stroke-linejoin="round"')

    def svg(body):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">'
                f'<g {st}>{body}</g></svg>')
    power = svg('<path d="M16.2 13.5 A14 14 0 1 0 31.8 13.5"/><path d="M24 7 V23"/>')
    reboot = svg('<path d="M36.5 18 A14 14 0 1 0 38 26"/><path d="M37.5 8.5 V18 H28"/>')
    logout = svg('<path d="M21 9 H12 A3 3 0 0 0 9 12 V36 A3 3 0 0 0 12 39 H21"/>'
                 '<path d="M20 24 H39"/><path d="M31 16 L39 24 L31 32"/>')
    suspend = svg('<path d="M30 8.5 A15.5 15.5 0 1 0 39.5 30 A12.5 12.5 0 0 1 30 8.5 Z"/>')
    hibernate = svg('<path d="M24 7 V41"/><path d="M9.3 15.5 L38.7 32.5"/><path d="M9.3 32.5 L38.7 15.5"/>'
                    '<path d="M19 10 L24 14 L29 10"/><path d="M19 38 L24 34 L29 38"/>')
    lock = svg('<rect x="11" y="21" width="26" height="19" rx="4"/><path d="M16.5 21 V15.5 A7.5 7.5 0 0 1 31.5 15.5 V21"/>'
               '<path d="M24 28.5 V32.5"/>')
    users = svg('<circle cx="19" cy="16" r="6.5"/><path d="M7 39 V36 A9 9 0 0 1 16 27 H22 A9 9 0 0 1 31 36 V39"/>'
                '<path d="M31 9.8 A6.5 6.5 0 0 1 31 22.2"/><path d="M36 27.5 A9 9 0 0 1 41 35.5 V39"/>')
    settings = svg('<path d="M9 14 H39"/><path d="M9 24 H39"/><path d="M9 34 H39"/>'
                   f'</g><g fill="{p["accent"]}" stroke="{a}" stroke-width="2.4">'
                   '<circle cx="17" cy="14" r="4.2"/><circle cx="31" cy="24" r="4.2"/><circle cx="21" cy="34" r="4.2"/>')
    avatar = (f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">'
              f'<circle cx="24" cy="24" r="22" fill="{p["secondary"]}"/>'
              f'<circle cx="24" cy="24" r="21" fill="none" stroke="{a}" stroke-width="2"/>'
              f'<circle cx="24" cy="19" r="7.5" fill="{a}"/>'
              f'<path d="M10.5 38.5 A15 13 0 0 1 37.5 38.5 A20.5 20.5 0 0 1 10.5 38.5 Z" fill="{a}"/></svg>')
    star = svg('<path d="M24 7.5 L28.9 18.2 L40.5 19.4 L31.8 27.2 L34.3 38.6 L24 32.7 L13.7 38.6 '
               'L16.2 27.2 L7.5 19.4 L19.1 18.2 Z"/>')
    grid = (f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">'
            f'<g fill="{a}">' + "".join(f'<rect x="{x}" y="{y}" width="9" height="9" rx="2.5"/>'
                                        for x in (8, 19.5, 31) for y in (8, 19.5, 31)) + '</g></svg>')
    palette_i = svg('<path d="M24 8 A16 16 0 1 0 24 40 C27 40 28 37.5 26.5 35.5 C25 33.5 26 31 29 31 H33 '
                    'A7 7 0 0 0 40 24 C40 15 32.8 8 24 8 Z"/>'
                    f'</g><g fill="{a}"><circle cx="16" cy="21" r="2.6"/><circle cx="22" cy="15" r="2.6"/>'
                    '<circle cx="30" cy="16" r="2.6"/><circle cx="16" cy="29" r="2.6"/>')
    wallpaper_i = svg('<rect x="7" y="10" width="34" height="28" rx="4"/>'
                      '<path d="M9 34 L19 23 L27 31 L32 26 L39 33"/><circle cx="31" cy="18" r="3"/>')
    effects_i = svg('<path d="M20 8 L22.6 17.4 L32 20 L22.6 22.6 L20 32 L17.4 22.6 L8 20 L17.4 17.4 Z"/>'
                    '<path d="M35 28 L36.3 32.7 L41 34 L36.3 35.3 L35 40 L33.7 35.3 L29 34 L33.7 32.7 Z"/>')
    login_i = svg('<path d="M27 9 H36 A3 3 0 0 1 39 12 V36 A3 3 0 0 1 36 39 H27"/>'
                  '<path d="M9 24 H28"/><path d="M20 16 L28 24 L20 32"/>')
    about_i = svg('<circle cx="24" cy="24" r="16"/><path d="M24 22 V33"/>'
                  f'</g><g fill="{a}"><circle cx="24" cy="15.5" r="2.4"/>')
    icons = {"user-bookmarks": star, "applications-other": grid,
             "preferences-color": palette_i, "preferences-desktop-wallpaper": wallpaper_i,
             "preferences-desktop-effects": effects_i, "preferences-system-login": login_i,
             "help-about": about_i,
             "system-shutdown": power, "system-reboot": reboot, "system-log-out": logout,
             "system-suspend": suspend, "system-hibernate": hibernate, "system-suspend-hibernate": hibernate,
             "system-lock-screen": lock, "system-users": users, "system-switch-user": users,
             "preferences-desktop": settings, "preferences-system": settings,
             "org.xfce.settings.manager": settings, "xfce4-settings-manager": settings,
             "avatar-default": avatar}
    # Xfce (whisker menu, action buttons, logout dialog) asks for the xfsm-* names
    for xfsm, base in (("xfsm-shutdown", power), ("xfsm-reboot", reboot), ("xfsm-logout", logout),
                       ("xfsm-suspend", suspend), ("xfsm-hibernate", hibernate),
                       ("xfsm-hybrid-sleep", hibernate), ("xfsm-lock", lock),
                       ("xfsm-switch-user", users)):
        icons[xfsm] = base
    return icons


def write_app_icons(p, theme_dir):
    d = os.path.join(theme_dir, "scalable", "apps")
    os.makedirs(d, exist_ok=True)
    for name, svg in app_icons(p).items():
        _write(os.path.join(d, f"{name}.svg"), svg)
    if os.path.basename(theme_dir.rstrip("/")) == ICON_THEME_NAME:   # not in hicolor
        for name, svg in system_icons(p).items():
            _write(os.path.join(d, f"{name}.svg"), svg)
            _write(os.path.join(d, f"{name}-symbolic.svg"), svg)
    return "scalable/apps"


# ---------------------------------------------------------------- icons (Papirus folder color)
def icon_theme(s, p, root):
    color = s.get("folders", "auto")
    if color in ("auto", "", None):
        color = C.nearest_folder_color(p["accent"])
    base = "/usr/share/icons/Papirus"
    dest = os.path.join(root, ICON_THEME_NAME)
    if os.path.isdir(dest):
        shutil.rmtree(dest)
    dirs = []
    for sizedir in sorted(glob.glob(os.path.join(base, "*x*"))):
        places = os.path.join(sizedir, "places")
        if not os.path.isdir(places):
            continue
        size = os.path.basename(sizedir)
        outp = os.path.join(dest, size, "places")
        os.makedirs(outp, exist_ok=True)
        made = 0
        for f in os.listdir(places):
            for prefix in (f"folder-{color}", f"user-{color}"):
                if f.startswith(prefix) and f.endswith(".svg"):
                    target = f.replace(f"-{color}", "", 1)
                    try:
                        os.symlink(os.path.join(places, f), os.path.join(outp, target))
                        made += 1
                    except FileExistsError:
                        pass
        # aliases used by xdg-user-dirs / Thunar that papirus-folders also creates
        for alias, target in (("folder-publicshare.svg", f"folder-{color}-public.svg"),
                              ("folder-publicshare-open.svg", f"folder-{color}-publicshare-open.svg"),
                              ("folder-download.svg", f"folder-{color}-download.svg"),
                              ("folder-image.svg", f"folder-{color}-pictures.svg")):
            src = os.path.join(places, target)
            dst = os.path.join(outp, alias)
            if os.path.exists(src) and not os.path.lexists(dst):
                os.symlink(src, dst)
                made += 1
        if made:
            px = size.split("x")[0].split("@")[0]
            dirs.append((f"{size}/places", px, "@2x" in size))
    apps_dir = write_app_icons(p, dest)
    inherits = s.get("icon_theme", "Papirus-Dark")
    lines = ["[Icon Theme]", f"Name={ICON_THEME_NAME}", f"Comment=Papirus with {color} folders (FelOS)",
             f"Inherits={inherits},Papirus,breeze-dark,Adwaita,hicolor",
             "Directories=" + ",".join([d[0] for d in dirs] + [apps_dir]), ""]
    for d, px, hidpi in dirs:
        lines += [f"[{d}]", "Context=Places", f"Size={px}", "Type=Fixed"]
        if hidpi:
            lines.append("Scale=2")
        lines.append("")
    lines += [f"[{apps_dir}]", "Context=Applications", "Size=48", "MinSize=16", "MaxSize=512",
              "Type=Scalable", ""]
    _write(os.path.join(dest, "index.theme"), "\n".join(lines))
    return color


# ---------------------------------------------------------------- kitty / picom / prompt
def kitty_conf(p):
    bg = C.mix(p["background"], "#000000", 0.15)
    return f"""# FelOS kitty colors (generated by felos-theme - edit ~/.config/kitty/kitty.conf instead)
background            {bg}
foreground            {p['fg']}
background_opacity    {p['term_alpha'] if p['effects'] != 'off' else 1.0}
selection_background  {p['accent']}
selection_foreground  {p['accent_fg']}
cursor                {p['accent']}
cursor_text_color     {bg}
url_color             {p['accent_light']}
active_border_color   {p['accent']}
inactive_border_color {p['border']}
bell_border_color     {p['accent_light']}
active_tab_background   {p['accent']}
active_tab_foreground   {p['accent_fg']}
inactive_tab_background {p['bg_alt']}
inactive_tab_foreground {p['muted']}
tab_bar_background      {bg}
mark1_background {p['accent']}
color0  #1B171D
color8  #5C5458
color1  {p['accent']}
color9  {p['accent_light']}
color2  #3FD18C
color10 #6FE8AE
color3  #F2C230
color11 #F7D86A
color4  #5AA2FF
color12 #8DC0FF
color5  #C46BFF
color13 #DCA0FF
color6  #2ED3D3
color14 #7FE9E9
color7  #D9D2D6
color15 #FFFFFF
"""


def picom_conf(p):
    eff = p["effects"]
    r = p["radius"]
    blur = ""
    backend = "glx"
    if eff == "full":
        blur = """blur: {
  method = "dual_kawase";
  strength = 6;
};
blur-background-frame = false;
blur-background-exclude = [
  "window_type = 'desktop'",
  "_GTK_FRAME_EXTENTS@",
  "class_g = 'firefox-esr' && argb",
  "class_g = 'Firefox' && argb",
  "class_g = 'Xfce4-screenshooter'",
  "class_g = 'slop'"
];
"""
    else:
        backend = "xrender"
    return f"""# FelOS picom config (generated by felos-theme, effects = {eff})
backend = "{backend}";
vsync = true;
use-damage = true;
detect-rounded-corners = true;
detect-client-opacity = true;
detect-transient = true;
unredir-if-possible = false;

shadow = true;
shadow-radius = 18;
shadow-opacity = {0.55 if eff == 'full' else 0.4};
shadow-offset-x = -16;
shadow-offset-y = -12;
shadow-exclude = [
  "window_type = 'desktop'",
  "window_type = 'dock'",
  "window_type = 'dnd'",
  "_GTK_FRAME_EXTENTS@",
  "class_g = 'Xfce4-screenshooter'",
  "class_g = 'slop'"
];

fading = true;
fade-in-step = 0.07;
fade-out-step = 0.08;
fade-delta = 6;
no-fading-openclose = false;

corner-radius = {r};
rounded-corners-exclude = [
  "window_type = 'desktop'",
  "window_type = 'tooltip'",
  "window_type = 'menu'",
  "window_type = 'dropdown_menu'",
  "window_type = 'popup_menu'",
  "window_type = 'dock' && width >= 1000",
  "class_g = 'Xfce4-screenshooter'",
  "_NET_WM_STATE@[0]:a = '_NET_WM_STATE_FULLSCREEN'",
  "_NET_WM_STATE@[1]:a = '_NET_WM_STATE_FULLSCREEN'"
];

{blur}
wintypes:
{{
  tooltip = {{ fade = true; shadow = false; full-shadow = false; }};
  dock = {{ shadow = false; clip-shadow-above = true; }};
  dnd = {{ shadow = false; }};
  popup_menu = {{ shadow = true; }};
  dropdown_menu = {{ shadow = true; }};
}};
"""


def prompt_colors(p):
    return (f"# FelOS prompt colors (generated)\n"
            f"FELOS_ACCENT='{p['accent']}'\nFELOS_ACCENT_LIGHT='{p['accent_light']}'\n"
            f"FELOS_SECONDARY='{p['secondary']}'\nFELOS_MUTED='{p['muted']}'\n")


# ---------------------------------------------------------------- user apply
def _xfconf(channel, prop, typ, value):
    if isinstance(value, (list, tuple)):
        args = ["xfconf-query", "-c", channel, "-p", prop, "-n", "-a"]
        for t, v in value:
            args += ["-t", t, "-s", str(v)]
        _run(*args)
        return
    _run("xfconf-query", "-c", channel, "-p", prop, "-n", "-t", typ, "-s", str(value))


def _xfconf_list(channel):
    try:
        out = subprocess.run(["xfconf-query", "-c", channel, "-l"], capture_output=True, text=True).stdout
        return out.split()
    except FileNotFoundError:
        return []


def _monitors():
    try:
        out = subprocess.run(["xrandr", "--listactivemonitors"], capture_output=True, text=True).stdout
        return [ln.split()[-1] for ln in out.splitlines()[1:] if ln.strip()] or ["monitor0"]
    except FileNotFoundError:
        return ["monitor0"]


def render_wallpaper(s, p, outdir):
    name = s.get("wallpaper", "slash")
    if name == "custom" and os.path.isfile(s.get("custom_wallpaper", "")):
        return s["custom_wallpaper"]
    if name not in WP.NAMES:
        name = "slash"
    key = hashlib.sha1(f"{name}{p['accent']}{p['secondary']}{p['background']}".encode()).hexdigest()[:10]
    out = os.path.join(outdir, f"{name}-{key}.png")
    if not os.path.exists(out):
        for old in glob.glob(os.path.join(outdir, "*.png")):
            if not old.endswith(f"-{key}.png"):
                os.unlink(old)
        _svg_to_png(WP.svg(name, p), out)
    return out


def set_wallpaper(path):
    props = [x for x in _xfconf_list("xfce4-desktop") if x.endswith("/last-image")]
    for mon in _monitors():
        for ws in range(4):
            base = f"/backdrop/screen0/monitor{mon}/workspace{ws}"
            if f"{base}/last-image" not in props:
                props.append(f"{base}/last-image")
    for prop in props:
        _xfconf("xfce4-desktop", prop, "string", path)
        _xfconf("xfce4-desktop", prop.replace("last-image", "image-style"), "int", 5)
        _xfconf("xfce4-desktop", prop.replace("last-image", "color-style"), "int", 0)


def screen_size():
    try:
        out = subprocess.run(["xrandr", "--current"], capture_output=True, text=True).stdout
        for ln in out.splitlines():
            if "current" in ln:
                part = ln.split("current", 1)[1].split(",")[0]
                w, h = part.replace(" ", "").split("x")
                return int(w), int(h)
    except (OSError, ValueError):
        pass
    return 1920, 1080


def frosted(wall, screen, rect, tint_hex, tint_alpha, blur=22, line=None, sheen=0.05):
    """Frosted-glass crop of the wallpaper behind `rect` (screen coords), as a PIL image.

    The wallpaper is mapped like xfdesktop's "zoomed" style (cover + center), blurred
    with real gaussian blur, slightly saturated and tinted. `line` = 'top' / 'bottom'
    adds a 1 px light edge (the glass highlight)."""
    from PIL import Image, ImageEnhance, ImageFilter
    sw, sh = screen
    x, y, w, h = rect
    im = Image.open(wall).convert("RGB")
    s = max(sw / im.width, sh / im.height)
    im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
    ox, oy = (im.width - sw) // 2, (im.height - sh) // 2
    m = blur * 2
    box = (max(0, ox + x - m), max(0, oy + y - m), min(im.width, ox + x + w + m), min(im.height, oy + y + h + m))
    crop = im.crop(box).filter(ImageFilter.GaussianBlur(blur))
    crop = ImageEnhance.Color(crop).enhance(1.25)
    crop = crop.crop((ox + x - box[0], oy + y - box[1], ox + x - box[0] + w, oy + y - box[1] + h))
    crop = Image.blend(crop, Image.new("RGB", crop.size, C.hex_to_rgb(tint_hex)), tint_alpha)
    if sheen:
        crop = Image.blend(crop, Image.new("RGB", crop.size, (255, 255, 255)), sheen)
    if line and h > 2:
        from PIL import ImageDraw
        d = ImageDraw.Draw(crop, "RGBA")
        yy = 0 if line == "top" else h - 1
        d.line([(0, yy), (w, yy)], fill=(255, 255, 255, 34))
    return crop


def bar_glass(s, p, wall):
    """Frosted wallpaper background for the main bar (xfce4-panel background image)."""
    if not wall or not os.path.exists(wall):
        return None
    from . import layout
    name = s.get("layout", "floating")
    bar = layout.BAR_SIZE.get(name, 36)
    sw, sh = screen_size()
    y0 = 0 if name == "top" else sh - bar
    key = hashlib.sha1(f"{wall}{os.path.getmtime(wall)}{sw}x{sh}{bar}{y0}{p['background']}{p['effects']}".encode()).hexdigest()[:10]
    gdir = os.path.join(S.DATA_DIR, "glass")
    out = os.path.join(gdir, f"bar-{key}.png")
    if not os.path.exists(out):
        os.makedirs(gdir, exist_ok=True)
        for old in glob.glob(os.path.join(gdir, "bar-*.png")):
            os.unlink(old)
        tint = C.mix(p["background"], "#000000", 0.35)
        img = frosted(wall, (sw, sh), (0, y0, sw, bar), tint, 0.55 if p["effects"] != "off" else 0.80,
                      blur=24, line="bottom" if name == "top" else "top", sheen=0.0)
        img.save(out)
    return out


def panel_colors(p, wall=None, s=None):
    """Main bar: frosted wallpaper image. Other panels (docks of the other layouts): rgba glass."""
    glass = None
    try:
        glass = bar_glass(s or S.load(), p, wall) if wall else None
    except Exception:  # noqa: BLE001  (PIL missing, odd image...): fall back to a color
        glass = None
    acc_r, acc_g, acc_b = C.hex_to_rgb(C.mix(p["background"], p["secondary"], 0.10))
    ids = [x.split("/")[2] for x in _xfconf_list("xfce4-panel") if x.startswith("/panels/panel-") and x.endswith("/size")]
    for pid in sorted(set(ids)):
        if pid == "panel-1" and glass:
            _xfconf("xfce4-panel", f"/panels/{pid}/background-style", "uint", 2)
            _xfconf("xfce4-panel", f"/panels/{pid}/background-image", "string", glass)
        else:
            _xfconf("xfce4-panel", f"/panels/{pid}/background-style", "uint", 1)
            _xfconf("xfce4-panel", f"/panels/{pid}/background-rgba",
                    None, [("double", acc_r / 255), ("double", acc_g / 255), ("double", acc_b / 255),
                           ("double", p["panel_alpha"])])
        _xfconf("xfce4-panel", f"/panels/{pid}/enter-opacity", "uint", 100)
        _xfconf("xfce4-panel", f"/panels/{pid}/leave-opacity", "uint", 100)


def write_user_files(s, p):
    tdir = os.path.join(USER_THEMES, THEME_NAME)
    _write(os.path.join(tdir, "index.theme"),
           f"[Desktop Entry]\nType=X-GNOME-Metatheme\nName={THEME_NAME}\nComment=FelOS glass theme\n"
           f"Encoding=UTF-8\n\n[X-GNOME-Metatheme]\nGtkTheme={THEME_NAME}\nMetacityTheme={THEME_NAME}\n"
           f"IconTheme={ICON_THEME_NAME}\nCursorTheme=Adwaita\nButtonLayout=:minimize,maximize,close\n")
    _write(os.path.join(tdir, "gtk-3.0", "gtk.css"), gtk3_css(p))
    _write(os.path.join(tdir, "gtk-4.0", "gtk.css"), gtk4_css(p))
    _write(os.path.join(tdir, "gtk-2.0", "gtkrc"),
           'include "/usr/share/themes/Adwaita-dark/gtk-2.0/gtkrc"\n')
    xfwm4_theme(p, os.path.join(tdir, "xfwm4"))
    _write(os.path.join(CONFIG, "gtk-4.0", "gtk.css"), gtk4_css(p))
    _write(os.path.join(CONFIG, "kitty", "felos-theme.conf"), kitty_conf(p))
    _write(os.path.join(CONFIG, "picom", "picom.conf"), picom_conf(p))
    _write(os.path.join(CONFIG, "felos", "prompt-colors.zsh"), prompt_colors(p))
    folder = icon_theme(s, p, USER_ICONS)
    wall = render_wallpaper(s, p, os.path.join(S.DATA_DIR, "wallpapers"))
    _write(os.path.join(CONFIG, "felos", "state.json"),
           json.dumps({"accent": p["accent"], "secondary": p["secondary"], "effects": p["effects"],
                       "folders": folder, "wallpaper": wall}, indent=2))
    return wall


def current_wallpaper():
    try:
        with open(os.path.join(CONFIG, "felos", "state.json"), encoding="utf-8") as fh:
            w = json.load(fh).get("wallpaper")
        return w if w and os.path.exists(w) else None
    except (OSError, ValueError):
        return None


def reload_desktop(p, wall):
    """Make the running session pick the regenerated files up."""
    if not os.environ.get("DISPLAY"):
        return
    _xfconf("xsettings", "/Net/ThemeName", "string", "Adwaita-dark")
    _xfconf("xsettings", "/Net/IconThemeName", "string", "Papirus-Dark")
    _xfconf("xfwm4", "/general/theme", "string", "Default")
    time.sleep(0.4)
    _xfconf("xsettings", "/Net/ThemeName", "string", THEME_NAME)
    _xfconf("xsettings", "/Net/IconThemeName", "string", ICON_THEME_NAME)
    _xfconf("xfwm4", "/general/theme", "string", THEME_NAME)
    panel_colors(p, wall)
    set_wallpaper(wall)
    _run("pkill", "-USR1", "-x", "kitty")
    from . import compositor
    compositor.restart(p["effects"])


def apply_user(overrides=None, reload=True):
    s = S.save(overrides) if overrides else S.load()
    p = palette(s)
    wall = write_user_files(s, p)
    if reload:
        reload_desktop(p, wall)
    return p


# ---------------------------------------------------------------- system (root)
def system_theme(s, p):
    """/usr/share/themes/FelOS - used by the login screen and as the default for new users."""
    tdir = f"/usr/share/themes/{THEME_NAME}"
    _write(os.path.join(tdir, "index.theme"),
           f"[Desktop Entry]\nType=X-GNOME-Metatheme\nName={THEME_NAME}\nComment=FelOS glass theme\n\n"
           f"[X-GNOME-Metatheme]\nGtkTheme={THEME_NAME}\nMetacityTheme={THEME_NAME}\nIconTheme=Papirus-Dark\n")
    _write(os.path.join(tdir, "gtk-3.0", "gtk.css"), gtk3_css(p))
    _write(os.path.join(tdir, "gtk-4.0", "gtk.css"), gtk4_css(p))
    _write(os.path.join(tdir, "gtk-2.0", "gtkrc"), 'include "/usr/share/themes/Adwaita-dark/gtk-2.0/gtkrc"\n')
    xfwm4_theme(p, os.path.join(tdir, "xfwm4"))
    icon_theme(s, p, "/usr/share/icons")


def login_bg(src, out):
    """Blurred + darkened copy of a wallpaper (glass login screen background)."""
    try:
        from PIL import Image, ImageEnhance, ImageFilter
        im = Image.open(src).convert("RGB").resize((1920, 1080), Image.LANCZOS)
        im = im.filter(ImageFilter.GaussianBlur(28))
        im = ImageEnhance.Brightness(im).enhance(0.78)
        im.save(out, optimize=True)
    except ImportError:
        shutil.copy(src, out)


def login_screen(s, p):
    wdir = "/usr/share/felos/wallpapers"
    os.makedirs(wdir, exist_ok=True)
    for name in WP.NAMES:
        _svg_to_png(WP.svg(name, p), os.path.join(wdir, f"{name}.png"))
    login_bg(os.path.join(wdir, s.get("wallpaper", "slash") + ".png")
             if s.get("wallpaper") in WP.NAMES else os.path.join(wdir, "slash.png"),
             os.path.join(wdir, "login.png"))
    conf = f"""# FelOS LightDM GTK greeter (generated by felos-theme system)
[greeter]
background=/usr/share/felos/wallpapers/login.png
user-background=false
theme-name={THEME_NAME}
icon-theme-name={ICON_THEME_NAME}
cursor-theme-name=Adwaita
font-name=Inter 11
xft-antialias=true
xft-hintstyle=hintslight
xft-rgba=rgb
indicators=~host;~spacer;~clock;~spacer;~layout;~session;~a11y;~power
clock-format=%a %d %b  %H:%M
position=50%,center 50%,center
screensaver-timeout=60
hide-user-image=true
round-user-image=false
"""
    _write("/etc/lightdm/lightdm-gtk-greeter.conf", conf)


def _find_font(patterns):
    for pat in patterns:
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[0]
    return None


def grub_theme(s, p):
    tdir = "/boot/grub/themes/felos"
    os.makedirs(tdir, exist_ok=True)
    logo_inner = svg_inner(_logo_svg(p))
    inner_bg = svg_inner(WP.svg("minimal", p))
    composed = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WP.W}" height="{WP.H}" viewBox="0 0 {WP.W} {WP.H}">'
                f'{inner_bg}<g transform="translate({WP.W/2 - 130},{WP.H*0.08}) scale(1.3)">{logo_inner}</g></svg>')
    _svg_to_png(composed, os.path.join(tdir, "background.png"), 1920, 1080)
    sel = (f'<svg xmlns="http://www.w3.org/2000/svg" width="8" height="40">'
           f'<rect width="8" height="40" fill="{p["accent"]}" fill-opacity="0.85"/></svg>')
    for part in ("c", "w", "e"):
        _svg_to_png(sel, os.path.join(tdir, f"select_{part}.png"), 8, 40)
    font = _find_font(["/usr/share/fonts/opentype/inter/Inter-Regular.otf",
                       "/usr/share/fonts/truetype/inter/Inter-Regular.ttf",
                       "/usr/share/fonts/*/inter/Inter*Regular*",
                       "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"])
    fontname = "Unifont Regular"
    if font and shutil.which("grub-mkfont"):
        for size in (14, 18, 24):
            subprocess.run(["grub-mkfont", "-s", str(size), "-o", os.path.join(tdir, f"felos-{size}.pf2"), font],
                           check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        fam = subprocess.run(["fc-scan", "--format", "%{family[0]} %{style[0]}", font],
                             capture_output=True, text=True).stdout.strip() if shutil.which("fc-scan") else ""
        if fam:
            fontname = fam
    theme = f"""# FelOS GRUB theme (generated)
title-text: ""
desktop-image: "background.png"
desktop-color: "{p['background']}"
terminal-font: "{fontname} 14"
terminal-left: "10%"
terminal-top: "20%"
terminal-width: "80%"
terminal-height: "60%"
terminal-border: "0"

+ boot_menu {{
  left = 30%
  top = 45%
  width = 40%
  height = 40%
  item_font = "{fontname} 18"
  selected_item_font = "{fontname} 18"
  item_color = "#CFC6CB"
  selected_item_color = "{p['accent_fg']}"
  item_height = 40
  item_padding = 12
  item_spacing = 6
  icon_width = 0
  icon_height = 0
  selected_item_pixmap_style = "select_*.png"
  scrollbar = false
}}

+ label {{
  top = 92%
  left = 0
  width = 100%
  height = 20
  align = "center"
  color = "#8A7F85"
  font = "{fontname} 14"
  text = "Enter: boot    E: edit    C: console"
}}
"""
    _write(os.path.join(tdir, "theme.txt"), theme)
    _write("/etc/default/grub.d/90-felos.cfg",
           f'# FelOS (generated by felos-theme)\nGRUB_THEME="{tdir}/theme.txt"\nGRUB_GFXMODE=auto\n'
           f'GRUB_DISABLE_OS_PROBER=false\nGRUB_DISTRIBUTOR="FelOS"\n'
           f'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"\n')


def _logo_svg(p):
    with open(share("artwork", "logo", "felos-logo.svg"), encoding="utf-8") as fh:
        svg = fh.read()
    return (svg.replace("#FA1E4E", p["accent"]).replace("#5E0B20", C.darken(p["secondary"], 0.2)))


def plymouth_theme(s, p):
    tdir = "/usr/share/plymouth/themes/felos"
    os.makedirs(tdir, exist_ok=True)
    _svg_to_png(_logo_svg(p), os.path.join(tdir, "logo.png"), 220, 220)
    bar = f'<svg xmlns="http://www.w3.org/2000/svg" width="8" height="4"><rect width="8" height="4" fill="{p["accent"]}"/></svg>'
    track = f'<svg xmlns="http://www.w3.org/2000/svg" width="8" height="4"><rect width="8" height="4" fill="{p["border"]}"/></svg>'
    _svg_to_png(bar, os.path.join(tdir, "bar.png"))
    _svg_to_png(track, os.path.join(tdir, "track.png"))
    entry = (f'<svg xmlns="http://www.w3.org/2000/svg" width="320" height="40"><rect x="1" y="1" width="318" height="38" '
             f'rx="8" fill="{p["base"]}" stroke="{p["accent"]}" stroke-width="2"/></svg>')
    _svg_to_png(entry, os.path.join(tdir, "entry.png"))
    dot = f'<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12"><circle cx="6" cy="6" r="5" fill="{p["fg"]}"/></svg>'
    _svg_to_png(dot, os.path.join(tdir, "bullet.png"))
    r, g, b = (c / 255 for c in C.hex_to_rgb(C.darken(p["background"], 0.3)))
    with open(share("theme", "plymouth", "felos.script"), encoding="utf-8") as fh:
        script = fh.read().replace("bg_r = 0.04; bg_g = 0.03; bg_b = 0.05;",
                                   f"bg_r = {r:.4f}; bg_g = {g:.4f}; bg_b = {b:.4f};")
    _write(os.path.join(tdir, "felos.script"), script)
    _write(os.path.join(tdir, "felos.plymouth"),
           "[Plymouth Theme]\nName=FelOS\nDescription=FelOS boot splash\nModuleName=script\n\n"
           f"[script]\nImageDir={tdir}\nScriptFile={tdir}/felos.script\n")


def calamares_branding(p):
    bdir = "/etc/calamares/branding/felos"
    if not os.path.isdir(bdir):
        return
    word = (f'<svg xmlns="http://www.w3.org/2000/svg" width="360" height="110">'
            f'<text x="10" y="80" font-family="Inter" font-weight="800" font-size="76" fill="{p["accent"]}">Fel'
            f'<tspan fill="#ECE6E9">OS</tspan></text></svg>')
    _svg_to_png(word, os.path.join(bdir, "wordmark.png"))
    _svg_to_png(app_icons(p)["felos-install"], os.path.join(bdir, "icon.png"), 128, 128)
    inner = svg_inner(WP.svg("slash", p))
    welcome = (f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="300" viewBox="1100 900 1460 487">'
               f'{inner}<text x="1180" y="1150" font-family="Inter" font-weight="800" font-size="110" '
               f'fill="#ECE6E9">Fel<tspan fill="{p["accent"]}">OS</tspan></text>'
               f'<text x="1186" y="1230" font-family="Inter" font-size="40" fill="#BFB5BA">'
               f'cyber security workstation</text></svg>')
    _svg_to_png(welcome, os.path.join(bdir, "welcome.png"), 900, 300)
    desc = os.path.join(bdir, "branding.desc")
    if os.path.exists(desc):
        with open(desc, encoding="utf-8") as fh:
            txt = fh.read()
        import re
        txt = re.sub(r'(SidebarBackgroundCurrent:\s*)"#[0-9A-Fa-f]{6}"', rf'\1"{p["accent"]}"', txt)
        _write(desc, txt)
    qml = os.path.join(bdir, "show.qml")
    if os.path.exists(qml):
        with open(qml, encoding="utf-8") as fh:
            txt = fh.read()
        import re
        txt = re.sub(r"#FA1E4E|#[0-9A-F]{6}(?=' ?>)", p["accent"], txt)
        txt = txt.replace('color: "#FA1E4E"', f'color: "{p["accent"]}"')
        _write(qml, txt)


def _digest(*paths):
    """Content hash of files/directories, to only rebuild GRUB/initramfs when they changed."""
    h = hashlib.sha256()
    for top in paths:
        files = [top] if os.path.isfile(top) else sorted(
            os.path.join(d, f) for d, _s, fs in os.walk(top) for f in fs)
        for f in files:
            h.update(f.encode())
            try:
                with open(f, "rb") as fh:
                    h.update(fh.read())
            except OSError:
                pass
    return h.hexdigest()


PLYMOUTH_DIR = "/usr/share/plymouth/themes/felos"
GRUB_CFG_D = "/etc/default/grub.d/90-felos.cfg"


def apply_system(overrides=None, update_boot=True, force_boot=False):
    if os.geteuid() != 0:
        sys.exit("felos-theme system must run as root (pkexec felos-theme system)")
    ov = {k: v for k, v in (overrides or {}).items() if v}
    if ov:
        S.save_system(ov)
    s = S.load_system()
    p = palette(dict(s, effects="full"))
    before = (_digest(PLYMOUTH_DIR), _digest(GRUB_CFG_D))
    system_theme(s, p)
    write_app_icons(p, "/usr/share/icons/hicolor")
    login_screen(s, p)
    plymouth_theme(s, p)
    grub_theme(s, p)
    calamares_branding(p)
    for d in (f"/usr/share/icons/{ICON_THEME_NAME}", "/usr/share/icons/hicolor"):
        if shutil.which("gtk-update-icon-cache") and os.path.isdir(d):
            _run("gtk-update-icon-cache", "-f", "-q", d)
    if update_boot:
        splash_changed = force_boot or before[0] != _digest(PLYMOUTH_DIR)
        grub_changed = force_boot or before[1] != _digest(GRUB_CFG_D)
        if shutil.which("plymouth-set-default-theme"):
            _run("plymouth-set-default-theme", "felos")
        # the GRUB theme images are read at boot: grub.cfg only needs regenerating
        # when the GRUB settings themselves changed
        if grub_changed and os.path.exists("/boot/grub/grub.cfg") and shutil.which("update-grub"):
            _run("update-grub", quiet=False)
        # the splash is copied into the initramfs
        if splash_changed and shutil.which("update-initramfs") and not S.is_live():
            _run("update-initramfs", "-u", quiet=False)
    return p


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(prog="felos-theme", description="FelOS theme engine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("apply", help="regenerate and reload the user theme")
    a.add_argument("--accent")
    a.add_argument("--secondary")
    a.add_argument("--background")
    a.add_argument("--wallpaper", choices=list(WP.NAMES) + ["custom"])
    a.add_argument("--folders")
    a.add_argument("--no-reload", action="store_true")
    e = sub.add_parser("effects", help="glass effects level")
    e.add_argument("level", choices=["auto", "full", "light", "off"])
    sy = sub.add_parser("system", help="(root) login screen, GRUB, boot splash, default theme")
    sy.add_argument("--accent")
    sy.add_argument("--secondary")
    sy.add_argument("--no-boot-update", action="store_true")
    sy.add_argument("--force-boot-update", action="store_true",
                    help="always run update-grub and update-initramfs")
    sub.add_parser("show", help="print current settings and palette")
    sub.add_parser("presets", help="list color presets")
    args = ap.parse_args(argv)

    if args.cmd == "apply":
        ov = {k: v for k, v in (("accent", args.accent), ("secondary", args.secondary),
                                ("background", args.background), ("wallpaper", args.wallpaper),
                                ("folders", args.folders)) if v}
        for k in ("accent", "secondary", "background"):
            if k in ov and not C.valid(ov[k]):
                sys.exit(f"invalid color for {k}: {ov[k]}")
        p = apply_user(ov or None, reload=not args.no_reload)
        print(f"FelOS theme applied: accent {p['accent']}, effects {p['effects']}")
    elif args.cmd == "effects":
        p = apply_user({"effects": args.level})
        print(f"effects: {p['effects']}")
    elif args.cmd == "system":
        ov = {"accent": args.accent, "secondary": args.secondary}
        for k, v in ov.items():
            if v and not C.valid(v):
                sys.exit(f"invalid color for {k}: {v}")
        p = apply_system(ov, update_boot=not args.no_boot_update, force_boot=args.force_boot_update)
        print(f"system theme generated (accent {p['accent']})")
    elif args.cmd == "show":
        s = S.load()
        print(json.dumps({"settings": s, "palette": palette(s)}, indent=2))
    elif args.cmd == "presets":
        for name, (a1, a2) in S.PRESETS.items():
            print(f"{name:12} {a1} {a2}")


if __name__ == "__main__":
    main()
