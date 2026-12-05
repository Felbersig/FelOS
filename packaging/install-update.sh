#!/bin/bash
# FelOS bootstrap update - for a FelOS that has no felos-update / network update yet.
#   curl -fsSL http://<pc>:8000/install-update.sh | bash
# Downloads the newest felos-desktop_*.deb from the same web folder, installs it with apt
# (keeps your settings), then refreshes the desktop session.
set -euo pipefail
SRC=${FELOS_UPDATE_URL:-}
if [ -z "$SRC" ]; then
    # the URL this script was fetched from is unknown inside a pipe: default to the usual server
    SRC=http://192.168.1.21:8000
fi
SRC=${SRC%/}
echo ":: FelOS update from $SRC"
ver=$(curl -fsSL "$SRC/" | grep -oE 'felos-desktop_[0-9][0-9A-Za-z.+~-]*_all\.deb' | sort -uV | tail -n1)
[ -n "$ver" ] || { echo "no felos-desktop package found at $SRC"; exit 1; }
mkdir -p "$HOME/Downloads"
deb="$HOME/Downloads/$ver"
echo ":: Downloading $ver"
curl -fL --progress-bar -o "$deb" "$SRC/$ver"
echo ":: Installing (your password is needed)"
sudo apt-get install -y --reinstall --allow-downgrades "$deb"
# remember the source for the Control Center "Check & install updates" button
python3 - "$SRC" <<'EOF' || true
import sys
from felos import settings as S
S.save({"update_url": sys.argv[1]})
EOF
if [ -n "${DISPLAY:-}" ] && command -v felos-session >/dev/null; then
    echo ":: Refreshing the desktop session"
    felos-session --upgrade || true
fi
echo ":: Done: FelOS $(dpkg-query -W -f '${Version}' felos-desktop)"
echo "   Next time: Control Center > Tools & updates > Check & install updates"
