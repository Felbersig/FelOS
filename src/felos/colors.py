"""Small color toolkit used by the theme engine (no third-party deps)."""
import colorsys


def hex_to_rgb(h):
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        raise ValueError(f"bad color {h!r}")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb):
    return "#{:02X}{:02X}{:02X}".format(*(max(0, min(255, round(c))) for c in rgb))


def valid(h):
    try:
        hex_to_rgb(h)
        return True
    except (ValueError, AttributeError):
        return False


def mix(a, b, t):
    """Mix color a toward b by t (0 -> a, 1 -> b)."""
    ra, rb = hex_to_rgb(a), hex_to_rgb(b)
    return rgb_to_hex(tuple(x + (y - x) * t for x, y in zip(ra, rb)))


def lighten(h, t):
    return mix(h, "#FFFFFF", t)


def darken(h, t):
    return mix(h, "#000000", t)


def rgba(h, a):
    r, g, b = hex_to_rgb(h)
    return f"rgba({r},{g},{b},{a:.2f})"


def rgba_floats(h, a):
    r, g, b = hex_to_rgb(h)
    return f"{r/255:.4f};{g/255:.4f};{b/255:.4f};{a:.2f}"


def luminance(h):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = hex_to_rgb(h)
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def readable_on(bg):
    """Black or white text, whichever reads better on bg."""
    return "#0B0A0D" if luminance(bg) > 0.42 else "#FFFFFF"


def hue(h):
    r, g, b = (c / 255 for c in hex_to_rgb(h))
    return colorsys.rgb_to_hls(r, g, b)[0] * 360


def with_lightness(h, light, sat=None):
    r, g, b = (c / 255 for c in hex_to_rgb(h))
    hh, _, s = colorsys.rgb_to_hls(r, g, b)
    if sat is not None:
        s = sat
    return rgb_to_hex(tuple(c * 255 for c in colorsys.hls_to_rgb(hh, light, s)))


# Papirus folder colors with an approximate representative hue, used to pick a
# folder color that matches any accent automatically.
PAPIRUS_FOLDERS = {
    "red": 0, "carmine": 350, "magenta": 300, "pink": 330, "violet": 270,
    "indigo": 235, "blue": 210, "cyan": 190, "teal": 170, "green": 120,
    "yellow": 50, "orange": 30, "deeporange": 15, "brown": 25, "grey": None,
}


def nearest_folder_color(accent):
    r, g, b = (c / 255 for c in hex_to_rgb(accent))
    _, l, s = colorsys.rgb_to_hls(r, g, b)
    if s < 0.18:
        return "grey"
    h = hue(accent)
    # reds (FelOS red, crimson, bordeaux...) -> "red" folders; only very dark reds -> carmine
    if h >= 335 or h < 12:
        return "carmine" if l < 0.30 else "red"
    best, dist = "red", 999
    for name, fh in PAPIRUS_FOLDERS.items():
        if fh is None or name in ("brown", "carmine"):
            continue
        d = min(abs(h - fh), 360 - abs(h - fh))
        if d < dist:
            best, dist = name, d
    return best
