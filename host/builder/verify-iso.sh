#!/bin/bash
# Check the content of the newest FelOS ISO (mounts the ISO and its squashfs read-only).
set -u
ISO=$(ls -1t /srv/felos/out/felos-*-amd64.iso 2>/dev/null | head -n1)
[ -n "$ISO" ] || { echo "no ISO"; exit 1; }
I=$(mktemp -d); R=$(mktemp -d)
sudo mount -o loop,ro "$ISO" "$I" || exit 1
sudo mount -o loop,ro "$I/live/filesystem.squashfs" "$R" || { sudo umount "$I"; exit 1; }
fail=0
ok()  { printf '  ok   %s\n' "$1"; }
bad() { printf '  FAIL %s\n' "$1"; fail=1; }
chk() { if eval "$2"; then ok "$1"; else bad "$1"; fi; }

echo "ISO: $ISO ($(du -h "$ISO" | cut -f1))"
echo "kernel/initrd: $(ls "$I/live" | tr '\n' ' ')"
pkg=$(dpkg-query --admindir="$R/var/lib/dpkg" -W -f '${Status} ${Version}' felos-desktop 2>/dev/null)
echo "felos-desktop: $pkg"
chk "felos-desktop installed" '[[ "$pkg" == "install ok installed"* ]]'
chk "version file = package version" '[ "$(cat $R/usr/share/felos/version)" = "${pkg##* }" ]'
grep -E '^(PRETTY_NAME|VERSION)=' "$R/usr/lib/os-release" | sed 's/^/  /'
for f in usr/bin/felos-update usr/bin/felos-dock usr/bin/felos-install usr/lib/felos/felos-tools-helper \
         usr/lib/python3/dist-packages/felos/update.py usr/lib/python3/dist-packages/felos/migrate.py \
         usr/share/felos/shell/felos.zsh usr/share/felos/tools/catalog.json usr/share/felos/theme/gtk3-rules.css \
         usr/share/felos/artwork/logo/felos-logo.svg usr/share/themes/FelOS/gtk-3.0/gtk.css \
         usr/share/icons/Papirus-FelOS/index.theme usr/share/icons/Papirus-FelOS/scalable/apps/xfsm-logout.svg \
         usr/share/icons/Papirus-FelOS/scalable/apps/avatar-default.svg \
         usr/share/plymouth/themes/felos/felos.plymouth usr/share/plymouth/themes/felos/logo.png \
         boot/grub/themes/felos/theme.txt etc/default/grub.d/90-felos.cfg etc/lightdm/lightdm-gtk-greeter.conf \
         usr/share/felos/wallpapers/login.png etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml \
         etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml \
         usr/share/polkit-1/actions/org.felos.tools.policy etc/xdg/autostart/felos-session.desktop \
         usr/lib/calamares/modules/felos-desktop/main.py usr/lib/live/config/0031-felos-user-setup; do
    chk "$f" "[ -s '$R/$f' ]"
done
chk "felos-update executable" "[ -x '$R/usr/bin/felos-update' ]"
chk "helper has install-deb" "grep -q install-deb '$R/usr/lib/felos/felos-tools-helper'"
chk "skel .zshrc sources felos.zsh" "grep -q felos/shell/felos.zsh '$R/etc/skel/.zshrc'"
chk "screensaver: no user switching" "grep -q user-switching '$R/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-screensaver.xml'"
chk "dpkg owns felos-update" "grep -qx /usr/bin/felos-update '$R/var/lib/dpkg/info/felos-desktop.list'"
chk "no local repo left in apt sources" "! grep -rqs 'file:/\|packages.chroot' '$R/etc/apt/sources.list' '$R/etc/apt/sources.list.d'"
grep -rhs '^deb ' "$R/etc/apt/sources.list" "$R/etc/apt/sources.list.d" | sed 's/^/  apt: /'
chk "no Debian Calamares launcher" "[ ! -e '$R/usr/share/applications/calamares-install-debian.desktop' ]"
chk "plymouth default = felos" "grep -qs felos '$R/etc/plymouth/plymouthd.conf' || readlink '$R/usr/share/plymouth/themes/default.plymouth' | grep -q felos"
chk "boot menu has FelOS entries" "grep -rqs FelOS '$I/boot/grub/grub.cfg' '$I/isolinux/'"
for p in kitty firefox-esr calamares lightdm xfce4-panel picom papirus-icon-theme python3-pil gir1.2-wnck-3.0 zsh fastfetch; do
    chk "package $p" "dpkg-query --admindir='$R/var/lib/dpkg' -W -f '\${Status}' $p 2>/dev/null | grep -q 'ok installed'"
done
n=$(dpkg-query --admindir="$R/var/lib/dpkg" -W -f '${Package}\n' 2>/dev/null | grep -cE '^(nmap|metasploit-framework|sqlmap|hydra|john|aircrack-ng|burpsuite)$')
chk "no cyber tools in the ISO" "[ '$n' = 0 ]"
sudo umount "$R"; sudo umount "$I"; rmdir "$R" "$I"
[ $fail = 0 ] && echo "ALL CHECKS PASSED" || echo "SOME CHECKS FAILED"
exit $fail
