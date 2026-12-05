#!/usr/bin/env python3
"""Render the live ISO boot splashes (GRUB EFI 1920x1080, ISOLINUX 640x480).
The boot menu is the one place (with Plymouth) where the FelOS logo is shown.

  make_boot_splash.py <repo_root> <live-build config dir>
"""
import os
import subprocess
import sys

root, cfg = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(root, "src"))
os.environ.setdefault("FELOS_SHARE", os.path.join(root, "src", "share"))
from felos import settings as S, theme, wallpapers as WP  # noqa: E402

p = theme.palette(dict(S.DEFAULTS, effects="full"))
with open(os.path.join(root, "artwork", "logo", "felos-logo.svg"), encoding="utf-8") as fh:
    logo = theme.svg_inner(fh.read())
bg = theme.svg_inner(WP.svg("minimal", p))


def render(svg, out, w, h):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = out + ".svg"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(svg)
    subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(h), "-o", out, tmp], check=True)
    os.unlink(tmp)


def splash(logo_scale, logo_y):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WP.W}" height="{WP.H}" viewBox="0 0 {WP.W} {WP.H}">'
            f'{bg}<g transform="translate({WP.W / 2 - 100 * logo_scale},{logo_y}) scale({logo_scale})">{logo}</g>'
            f'</svg>')


render(splash(1.9, 150), os.path.join(cfg, "bootloaders", "grub-pc", "splash.png"), 1920, 1080)
render(splash(1.5, 120), os.path.join(cfg, "bootloaders", "syslinux_common", "splash.png"), 640, 480)
sel = (f'<svg xmlns="http://www.w3.org/2000/svg" width="8" height="44">'
       f'<rect width="8" height="44" fill="{p["accent"]}" fill-opacity="0.9"/></svg>')
for part in ("c", "w", "e"):
    render(sel, os.path.join(cfg, "bootloaders", "grub-pc", "live-theme", f"select_{part}.png"), 8, 44)
print("boot splashes rendered")
