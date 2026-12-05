#!/bin/bash
# Parse the generated GTK3 theme with the real GTK CSS parser and report errors.
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q python3-gi gir1.2-gtk-3.0 >/dev/null 2>&1
T=/srv/felos-test
sudo rm -rf "$T"; sudo install -d -o "$(id -u)" "$T"; cd "$T"; tar -xf /tmp/felos-src.tar
cat > /tmp/css.py <<'EOF'
import sys
sys.path.insert(0, "/srv/felos-test/src")
import os
os.environ["FELOS_SHARE"] = "/srv/felos-test/src/share"
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
from felos import theme, settings as S, ui_css_check  # noqa
EOF
cat > /tmp/css2.py <<'EOF'
import sys, os
sys.path.insert(0, "/srv/felos-test/src")
os.environ["FELOS_SHARE"] = "/srv/felos-test/src/share"
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
from felos import theme, settings as S
errors = []
def on_err(prov, section, err):
    errors.append(f"line {section.get_start_line()+1}: {err.message}")
    return True
p = theme.palette(dict(S.DEFAULTS, effects="full"))
css = theme.gtk3_css(p)
prov = Gtk.CssProvider()
prov.connect("parsing-error", on_err)
try:
    prov.load_from_data(css.encode())
except Exception as e:
    errors.append(str(e))
lines = css.splitlines()
for e in errors:
    print("CSS", e)
    try:
        n = int(e.split()[1].rstrip(":"))
        print("     >", lines[n-1].strip()[:110])
    except Exception:
        pass
print("gtk3 css errors:", len(errors))
EOF
xvfb=""
python3 /tmp/css2.py 2>&1 | grep -v "Gtk-WARNING\|cannot open display" | head -n 60
