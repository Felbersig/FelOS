#!/bin/bash
# Exercise the FelOS theme engine on the builder (user-level files + boot splashes).
set -e
T=/srv/felos-test
rm -rf "$T"; mkdir -p "$T"; cd "$T"
tar -xf /tmp/felos-src.tar
export FELOS_SHARE=$T/src/share
export HOME=$T/home XDG_CONFIG_HOME=$T/home/.config XDG_DATA_HOME=$T/home/.local/share
mkdir -p "$HOME" "$T/src/share/artwork"; cp -r artwork/logo "$T/src/share/artwork/"
cd src
python3 - <<'EOF'
import time, os
from felos import theme, settings as S, layout
t = time.time()
for preset in ("FelOS Red", "Cyan"):
    a, b = S.PRESETS[preset]
    p = theme.palette(dict(S.load(), accent=a, secondary=b, effects="full"))
    wall = theme.write_user_files(dict(S.load(), accent=a, secondary=b), p)
    print(preset, "->", wall, f"{time.time()-t:.1f}s")
xf = os.path.join(theme.USER_THEMES, "FelOS", "xfwm4")
print("xfwm4 files:", len(os.listdir(xf)))
EOF
mkdir -p $T/lbconfig
python3 $T/devtools/make_boot_splash.py $T $T/lbconfig
mkdir -p /srv/felos-test/shots
cp $T/home/.local/share/felos/wallpapers/*.png /srv/felos-test/shots/ 2>/dev/null || true
cp $T/lbconfig/bootloaders/grub-pc/splash.png /srv/felos-test/shots/grub-splash.png
cp $T/lbconfig/bootloaders/syslinux_common/splash.png /srv/felos-test/shots/isolinux-splash.png
cp $T/home/.local/share/themes/FelOS/xfwm4/close-prelight.png $T/home/.local/share/themes/FelOS/xfwm4/title-1-active.png /srv/felos-test/shots/
for n in slash shards grid minimal; do
  python3 -c "
import sys; sys.path.insert(0,'$T/src')
from felos import theme, wallpapers as WP, settings as S
p=theme.palette(dict(S.DEFAULTS,effects='full'))
open('/tmp/w.svg','w').write(WP.svg('$n',p))"
  rsvg-convert -w 960 -h 540 -o /srv/felos-test/shots/wall-$n.png /tmp/w.svg
done
ls -la /srv/felos-test/shots
