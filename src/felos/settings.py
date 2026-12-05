"""FelOS user settings (~/.config/felos/settings.json) layered over system defaults."""
import json
import os

SHARE = os.environ.get("FELOS_SHARE", "/usr/share/felos")
CONFIG_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "felos")
DATA_DIR = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")), "felos")
SETTINGS_FILE = os.path.join(CONFIG_DIR, "settings.json")
# System-wide choices (login/boot colors) written by `felos-theme system`: kept in /etc so that
# package updates, which own /usr/share/felos, never reset them.
SYSTEM_FILE = "/etc/felos/defaults.json"

DEFAULTS = {
    "accent": "#FA1E4E",       # FelOS red
    "secondary": "#7A0F2A",    # bordeaux
    "background": "#0E0B10",   # near-black, slightly warm
    "effects": "light",        # light (glass, xfwm4) | full (blur, picom) | off
    "layout": "floating",      # floating | integrated | top
    "wallpaper": "slash",      # slash | shards | grid | minimal | custom
    "custom_wallpaper": "",
    "folders": "auto",         # auto (follows the accent: red, blue, cyan...) | papirus color name
    "icon_theme": "Papirus-Dark",
    "corner_radius": 12,
    "font": "Inter 10",
    "mono_font": "JetBrains Mono 11",
}

PRESETS = {
    "FelOS Red": ("#FA1E4E", "#7A0F2A"),
    "Bordeaux": ("#B3123F", "#4A0716"),
    "Crimson": ("#E0262B", "#5C0D0F"),
    "Neon Pink": ("#FF2E88", "#5E0B3A"),
    "Purple": ("#A259FF", "#3A1466"),
    "Cyan": ("#00D1FF", "#06394A"),
    "Fel Green": ("#2EE59D", "#0B4A33"),
    "Orange": ("#FF7A1A", "#5C2A06"),
    "Gold": ("#F2C230", "#5A4507"),
    "Ice": ("#9AB4C8", "#25313C"),
}


def _read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def load_system():
    s = dict(DEFAULTS)
    s.update(_read(os.path.join(SHARE, "defaults.json")))   # older images kept it here
    s.update(_read(SYSTEM_FILE))
    return s


def save_system(values):
    s = _read(SYSTEM_FILE)
    s.update(values)
    os.makedirs(os.path.dirname(SYSTEM_FILE), exist_ok=True)
    with open(SYSTEM_FILE, "w", encoding="utf-8") as fh:
        json.dump(s, fh, indent=2, sort_keys=True)


def load():
    s = load_system()
    s.update(_read(SETTINGS_FILE))
    return s


def save(values):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    cur = _read(SETTINGS_FILE)
    cur.update(values)
    tmp = SETTINGS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(cur, fh, indent=2, sort_keys=True)
    os.replace(tmp, SETTINGS_FILE)
    return load()


def is_live():
    try:
        with open("/proc/cmdline", encoding="utf-8") as fh:
            return "boot=live" in fh.read()
    except OSError:
        return False
