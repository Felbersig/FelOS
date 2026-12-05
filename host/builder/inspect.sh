#!/bin/bash
# Download and unpack a few packages to inspect their default configuration files.
set -u
D=/tmp/inspect
rm -rf "$D"; mkdir -p "$D/debs" "$D/root"
cd "$D/debs"
apt-get download -q xfce4-panel xfce4-docklike-plugin xfce4-whiskermenu-plugin kali-menu \
    calamares-settings-debian calamares xfce4-genmon-plugin xfce4-settings xfwm4 \
    lightdm-gtk-greeter kali-themes-common live-config 2>&1 | tail -n 3
for f in *.deb; do dpkg-deb -x "$f" "$D/root"; done
ls "$D/debs"
