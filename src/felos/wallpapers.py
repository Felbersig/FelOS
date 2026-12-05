"""Procedural, recolorable FelOS wallpapers (SVG). No logo on purpose."""
import random
from string import Template

from . import colors as C

W, H = 2560, 1440

NAMES = {
    "slash": "GX Slash",
    "shards": "Shards",
    "grid": "Horizon Grid",
    "minimal": "Minimal",
    "circuit": "Circuit",
}


def _base(p):
    bg = p["background"]
    return {
        "W": W, "H": H,
        "BG": bg,
        "BG_DARK": C.darken(bg, 0.45),
        "BG_LIGHT": C.mix(bg, p["secondary"], 0.18),
        "ACC": p["accent"],
        "ACC_LIGHT": C.lighten(p["accent"], 0.25),
        "SEC": p["secondary"],
        "SEC_DARK": C.darken(p["secondary"], 0.35),
    }


_SLASH = Template("""<svg xmlns="http://www.w3.org/2000/svg" width="$W" height="$H" viewBox="0 0 $W $H">
<defs>
 <radialGradient id="glow" cx="0.78" cy="0.92" r="0.95">
  <stop offset="0" stop-color="$SEC" stop-opacity="0.95"/>
  <stop offset="0.45" stop-color="$SEC_DARK" stop-opacity="0.55"/>
  <stop offset="1" stop-color="$BG_DARK" stop-opacity="0"/>
 </radialGradient>
 <linearGradient id="band" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0" stop-color="$ACC" stop-opacity="0"/>
  <stop offset="0.6" stop-color="$ACC" stop-opacity="0.85"/>
  <stop offset="1" stop-color="$ACC_LIGHT" stop-opacity="1"/>
 </linearGradient>
 <linearGradient id="band2" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0" stop-color="$SEC" stop-opacity="0"/>
  <stop offset="1" stop-color="$SEC" stop-opacity="0.9"/>
 </linearGradient>
 <linearGradient id="vign" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#000" stop-opacity="0.35"/>
  <stop offset="0.5" stop-color="#000" stop-opacity="0"/>
  <stop offset="1" stop-color="#000" stop-opacity="0.25"/>
 </linearGradient>
</defs>
<rect width="$W" height="$H" fill="$BG_DARK"/>
<rect width="$W" height="$H" fill="$BG" opacity="0.55"/>
<rect width="$W" height="$H" fill="url(#glow)"/>
<g transform="skewX(-38)">
 <rect x="2050" y="1010" width="900" height="34" fill="url(#band)"/>
 <rect x="2260" y="1075" width="760" height="16" fill="url(#band)" opacity="0.7"/>
 <rect x="1880" y="1130" width="1100" height="90" fill="url(#band2)"/>
 <rect x="2380" y="1245" width="640" height="10" fill="url(#band)" opacity="0.55"/>
 <rect x="1720" y="1280" width="1300" height="160" fill="url(#band2)" opacity="0.65"/>
 <rect x="1020" y="300" width="1400" height="3" fill="url(#band)" opacity="0.35"/>
 <rect x="1300" y="340" width="900" height="2" fill="url(#band)" opacity="0.22"/>
</g>
<g stroke="$ACC" stroke-opacity="0.06" stroke-width="1">
 $GRIDLINES
</g>
<rect width="$W" height="$H" fill="url(#vign)"/>
</svg>
""")

_GRID = Template("""<svg xmlns="http://www.w3.org/2000/svg" width="$W" height="$H" viewBox="0 0 $W $H">
<defs>
 <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="$BG_DARK"/>
  <stop offset="0.62" stop-color="$SEC_DARK"/>
  <stop offset="0.66" stop-color="$SEC"/>
  <stop offset="0.6601" stop-color="$BG_DARK"/>
  <stop offset="1" stop-color="$BG_DARK"/>
 </linearGradient>
 <radialGradient id="hglow" cx="0.5" cy="0.66" r="0.55">
  <stop offset="0" stop-color="$ACC" stop-opacity="0.45"/>
  <stop offset="1" stop-color="$ACC" stop-opacity="0"/>
 </radialGradient>
 <linearGradient id="fade" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#fff" stop-opacity="0"/>
  <stop offset="1" stop-color="#fff" stop-opacity="1"/>
 </linearGradient>
 <mask id="m"><rect x="0" y="950" width="$W" height="490" fill="url(#fade)"/></mask>
</defs>
<rect width="$W" height="$H" fill="url(#sky)"/>
<rect width="$W" height="$H" fill="url(#hglow)"/>
<rect x="0" y="948" width="$W" height="3" fill="$ACC" opacity="0.9"/>
<g stroke="$ACC" stroke-width="2" mask="url(#m)" opacity="0.75">
 $GRID
</g>
</svg>
""")

_MINIMAL = Template("""<svg xmlns="http://www.w3.org/2000/svg" width="$W" height="$H" viewBox="0 0 $W $H">
<defs>
 <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="$BG_DARK"/>
  <stop offset="0.7" stop-color="$BG"/>
  <stop offset="1" stop-color="$SEC_DARK"/>
 </linearGradient>
 <linearGradient id="line" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0" stop-color="$ACC" stop-opacity="0"/>
  <stop offset="0.5" stop-color="$ACC" stop-opacity="1"/>
  <stop offset="1" stop-color="$ACC" stop-opacity="0"/>
 </linearGradient>
</defs>
<rect width="$W" height="$H" fill="url(#bg)"/>
<g transform="rotate(-28 1280 720)">
 <rect x="-200" y="900" width="3000" height="2" fill="url(#line)" opacity="0.9"/>
 <rect x="200" y="930" width="2400" height="1" fill="url(#line)" opacity="0.45"/>
 <rect x="600" y="960" width="1600" height="1" fill="url(#line)" opacity="0.25"/>
</g>
</svg>
""")


def _gridlines():
    out = []
    for x in range(0, W + 1, 80):
        out.append(f'<line x1="{x}" y1="0" x2="{x}" y2="{H}"/>')
    for y in range(0, H + 1, 80):
        out.append(f'<line x1="0" y1="{y}" x2="{W}" y2="{y}"/>')
    return "\n ".join(out)


def _perspective_grid():
    out = []
    hy, cx = 950, W / 2
    for i in range(-24, 25):
        x2 = cx + i * 260
        out.append(f'<line x1="{cx + i * 14:.0f}" y1="{hy}" x2="{x2:.0f}" y2="{H}"/>')
    y, step = hy + 8, 8
    while y < H:
        out.append(f'<line x1="0" y1="{y:.0f}" x2="{W}" y2="{y:.0f}"/>')
        step *= 1.32
        y += step
    return "\n ".join(out)


def _shards(p):
    rnd = random.Random(1337)
    cols, rows = 22, 13
    cw, ch = W / (cols - 1), H / (rows - 1)
    pts = [[(c * cw + (rnd.uniform(-0.38, 0.38) * cw if 0 < c < cols - 1 else 0),
             r * ch + (rnd.uniform(-0.38, 0.38) * ch if 0 < r < rows - 1 else 0))
            for c in range(cols)] for r in range(rows)]
    bg, sec, acc = p["background"], p["secondary"], p["accent"]
    dark = C.darken(bg, 0.4)
    polys = []
    for r in range(rows - 1):
        for c in range(cols - 1):
            a, b = pts[r][c], pts[r][c + 1]
            d, e = pts[r + 1][c], pts[r + 1][c + 1]
            for tri in ((a, b, e), (a, e, d)):
                mx = sum(t[0] for t in tri) / 3 / W
                my = sum(t[1] for t in tri) / 3 / H
                k = max(0.0, min(1.0, (mx * 0.9 + my * 0.55) - 0.35))
                k = k ** 1.6
                col = C.mix(dark, sec, k * rnd.uniform(0.75, 1.0))
                if k > 0.45 and rnd.random() < 0.035:
                    col = C.mix(sec, acc, rnd.uniform(0.5, 0.9))
                pts_s = " ".join(f"{x:.0f},{y:.0f}" for x, y in tri)
                polys.append(f'<polygon points="{pts_s}" fill="{col}" stroke="{col}" stroke-width="1"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            f'<rect width="{W}" height="{H}" fill="{dark}"/>' + "".join(polys) +
            f'<rect width="{W}" height="{H}" fill="#000" opacity="0.18"/></svg>')


def _circuit(p):
    """PCB traces in the accent color, fading from the bottom-right corner."""
    rnd = random.Random(4242)
    v = _base(p)
    acc, light = v["ACC"], v["ACC_LIGHT"]
    traces, nodes = [], []
    step = 40
    for _ in range(150):
        x = rnd.randrange(0, W, step)
        y = rnd.randrange(0, H, step)
        # density and brightness grow towards the bottom-right
        k = (x / W) * 0.6 + (y / H) * 0.6 - 0.35
        if k <= 0 or rnd.random() > k * 1.4:
            continue
        pts = [(x, y)]
        for _seg in range(rnd.randint(2, 5)):
            dx, dy = rnd.choice(((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1)))
            n = rnd.randint(2, 7) * step
            x = max(0, min(W, x + dx * n))
            y = max(0, min(H, y + dy * n))
            pts.append((x, y))
        op = min(0.85, 0.15 + k * 0.9)
        traces.append(f'<polyline points="{" ".join(f"{a},{b}" for a, b in pts)}" '
                      f'stroke-opacity="{op:.2f}"/>')
        for (a, b), r in ((pts[0], 5), (pts[-1], 7)):
            nodes.append(f'<circle cx="{a}" cy="{b}" r="{r}" fill="{v["BG_DARK"]}" '
                         f'stroke="{light}" stroke-width="3" opacity="{op:.2f}"/>')
            if rnd.random() < 0.25:
                nodes.append(f'<circle cx="{a}" cy="{b}" r="22" fill="url(#node)" opacity="{op:.2f}"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            f'<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="{v["BG_DARK"]}"/><stop offset="0.65" stop-color="{v["BG"]}"/>'
            f'<stop offset="1" stop-color="{v["SEC_DARK"]}"/></linearGradient>'
            f'<radialGradient id="node"><stop offset="0" stop-color="{acc}" stop-opacity="0.8"/>'
            f'<stop offset="1" stop-color="{acc}" stop-opacity="0"/></radialGradient>'
            f'<radialGradient id="glow" cx="0.85" cy="0.9" r="0.7"><stop offset="0" stop-color="{v["SEC"]}" '
            f'stop-opacity="0.7"/><stop offset="1" stop-color="{v["SEC"]}" stop-opacity="0"/></radialGradient>'
            f'</defs><rect width="{W}" height="{H}" fill="url(#bg)"/>'
            f'<rect width="{W}" height="{H}" fill="url(#glow)"/>'
            f'<g fill="none" stroke="{acc}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round">'
            + "".join(traces) + "</g>" + "".join(nodes) + "</svg>")


def svg(name, p):
    v = _base(p)
    if name == "circuit":
        return _circuit(p)
    if name == "shards":
        return _shards(p)
    if name == "grid":
        return _GRID.substitute(v, GRID=_perspective_grid())
    if name == "minimal":
        return _MINIMAL.substitute(v)
    return _SLASH.substitute(v, GRIDLINES=_gridlines())


def blurred(svg_text, std=26):
    """Wrap a wallpaper in a gaussian blur (login screen background)."""
    import re
    m = re.search(r"<svg\b[^>]*>(.*)</svg>", svg_text, re.S)
    inner = m.group(1) if m else svg_text
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            f'<defs><filter id="b" x="-5%" y="-5%" width="110%" height="110%">'
            f'<feGaussianBlur stdDeviation="{std}"/></filter></defs>'
            f'<g filter="url(#b)">{inner}</g>'
            f'<rect width="{W}" height="{H}" fill="#000" opacity="0.25"/></svg>')
