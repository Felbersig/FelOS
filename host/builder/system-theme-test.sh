#!/bin/bash
# Run the full system theme generation (as in the build hook) on the builder.
set -e
T=/srv/felos-test
rm -rf "$T"; mkdir -p "$T"; cd "$T"
tar -xf /tmp/felos-src.tar
SH=/usr/share/felos
rm -rf "$SH"; mkdir -p "$SH"
cp -rT src/share "$SH"; cp -rT artwork "$SH/artwork"; echo test > "$SH/version"
mkdir -p /etc/calamares/branding/felos
cp felos-config/includes.chroot/etc/calamares/branding/felos/* /etc/calamares/branding/felos/
export FELOS_SHARE=$SH PYTHONPATH=$T/src
python3 -m felos.theme system --no-boot-update
HOME=/root python3 -m felos.layout export floating $T/skel-xfce4
python3 felos-config/includes.chroot/usr/lib/felos/build/merge-shortcuts.py \
    felos-config/includes.chroot/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml /dev/null 2>/dev/null || true
echo "--- grub theme"; ls /boot/grub/themes/felos; head -n 6 /boot/grub/themes/felos/theme.txt
echo "--- plymouth"; ls /usr/share/plymouth/themes/felos
echo "--- calamares"; ls /etc/calamares/branding/felos
echo "--- skel panel"; ls $T/skel-xfce4/panel; grep -c property $T/skel-xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml
mkdir -p $T/shots
cp /boot/grub/themes/felos/background.png $T/shots/grub-installed.png
cp /etc/calamares/branding/felos/welcome.png /etc/calamares/branding/felos/wordmark.png $T/shots/
cp /usr/share/felos/wallpapers/login.png $T/shots/
cp /usr/share/plymouth/themes/felos/logo.png $T/shots/plymouth-logo.png
# leave the builder clean
rm -rf /etc/default/grub.d/90-felos.cfg /boot/grub/themes/felos /etc/calamares /usr/share/plymouth/themes/felos \
       /usr/share/themes/FelOS /etc/lightdm "$SH"
echo OK
