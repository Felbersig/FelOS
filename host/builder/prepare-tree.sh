#!/bin/bash
# Unpack the FelOS tree sent from Windows into /srv/felos and normalise it.
set -euo pipefail
sudo install -d -o builder -g builder /srv/felos /srv/felos-work
cd /srv/felos
sudo rm -rf felos-config packaging src artwork devtools build.sh
tar -xf /tmp/felos-src.tar
# Strip CR from every text file (files authored on Windows)
{ grep -rIl $'\r' felos-config packaging src artwork devtools build.sh 2>/dev/null || true; } | while IFS= read -r f; do sed -i $'s/\r$//' "$f"; done
chmod +x build.sh
echo "tree ready: $(find . -type f | wc -l) files"
