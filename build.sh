#!/bin/bash
# FelOS ISO builder - run as root on a Debian/Kali host with Kali's live-build.
#
#   sudo ./build.sh                 # full build -> out/felos-<date>-amd64.iso
#   sudo ./build.sh --clean         # wipe live-build state first (keeps the package cache)
#   sudo ./build.sh --mirror URL    # use another Kali mirror
#
# FelOS itself (apps, theme engine, dock...) goes in as the felos-desktop package, the same
# .deb that updates an installed system in place (felos-update); a copy lands in out/.
#
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
ROOT=$PWD

MIRROR=http://http.kali.org/kali
PUBLIC_MIRROR=http://http.kali.org/kali
DIST=kali-rolling
VERSION=$(date +%Y.%m)
CLEAN=0
WORK=${FELOS_WORKDIR:-$ROOT/work}

while [ $# -gt 0 ]; do
    case "$1" in
        --clean) CLEAN=1 ;;
        --mirror) MIRROR=$2; shift ;;
        --version) VERSION=$2; shift ;;
        -h|--help) sed -n 2,8p "$0"; exit 0 ;;
        *) echo "unknown option $1" >&2; exit 2 ;;
    esac
    shift
done

log() { printf '\033[1;31m[felos]\033[0m %s\n' "$*"; }
die() { printf '\033[1;31m[felos] ERROR:\033[0m %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" = 0 ] || die "run as root (sudo ./build.sh)"
command -v lb >/dev/null || die "live-build missing (apt install live-build from Kali)"
[ -e /usr/share/debootstrap/scripts/$DIST ] || die "debootstrap does not know $DIST (install Kali's debootstrap)"
[ -e /usr/share/keyrings/kali-archive-keyring.gpg ] || die "kali-archive-keyring missing"
LB_VER=$(dpkg-query -W -f '${Version}' live-build)
dpkg --compare-versions "$LB_VER" ge "1:20250814" || die "live-build $LB_VER too old"

# Files coming from Windows: refuse CRLF in anything that will be executed/parsed.
if grep -rIl $'\r' felos-config packaging src artwork devtools 2>/dev/null | grep -v '\.png$' | head -n1 | grep -q .; then
    log "converting CRLF line endings"
    grep -rIl $'\r' felos-config packaging src artwork devtools | grep -v '\.png$' | xargs sed -i 's/\r$//'
fi

# live-build only knows Debian code names for debian-cd data: treat Kali like sid.
LBDATA=/usr/share/live/build/data/debian-cd
[ -e "$LBDATA/$DIST" ] || ln -sf sid "$LBDATA/$DIST"

mkdir -p "$WORK" "$ROOT/out"
cd "$WORK"

if [ "$CLEAN" = 1 ]; then
    log "lb clean --purge (package + bootstrap caches dropped)"
    lb clean --purge 2>/dev/null || true
fi
# Always rebuild chroot + binary; the package cache and the bootstrap stage cache are kept,
# so an incremental build only re-installs packages from the local cache.
lb clean 2>/dev/null || true
rm -rf config

log "lb config ($DIST, live-build $LB_VER)"
lb config noauto \
    --mode debian \
    --architecture amd64 \
    --distribution "$DIST" \
    --parent-distribution "$DIST" \
    --archive-areas "main contrib non-free non-free-firmware" \
    --parent-archive-areas "main contrib non-free non-free-firmware" \
    --debootstrap-options "--keyring=/usr/share/keyrings/kali-archive-keyring.gpg" \
    --keyring-packages kali-archive-keyring \
    --mirror-bootstrap "$MIRROR" --parent-mirror-bootstrap "$MIRROR" \
    --mirror-chroot "$MIRROR" --parent-mirror-chroot "$MIRROR" \
    --mirror-binary "$PUBLIC_MIRROR" --parent-mirror-binary "$PUBLIC_MIRROR" \
    --updates false --backports false --security false --source false \
    --apt-recommends false \
    --apt-indices false \
    --cache-packages true \
    --firmware-binary false --firmware-chroot false \
    --linux-packages linux-image --linux-flavours amd64 \
    --debian-installer none \
    --bootloaders "grub-efi,syslinux" \
    --uefi-secure-boot disable \
    --memtest none \
    --win32-loader false \
    --chroot-squashfs-compression-type zstd \
    --checksums sha256 \
    --zsync false \
    --image-name felos \
    --iso-application "FelOS" --iso-publisher "FelOS" --iso-volume "FelOS $VERSION" \
    --bootappend-live "boot=live components quiet splash noeject username=felos hostname=felos user-fullname=FelOS locales=en_US.UTF-8 keyboard-layouts=fr timezone=Europe/Paris" \
    --bootappend-live-failsafe "boot=live components noeject username=felos hostname=felos locales=en_US.UTF-8 keyboard-layouts=fr memtest noapic noapm nodma nomce nolapic nomodeset nosmp nosplash vga=normal"

log "staging FelOS configuration"
# start from live-build's bootloader templates, then overlay the FelOS ones
for d in grub-pc syslinux_common; do
    mkdir -p "config/bootloaders/$d"
    cp -rT "/usr/share/live/build/bootloaders/$d" "config/bootloaders/$d"
done
cp -rT "$ROOT/felos-config" config
PYTHONDONTWRITEBYTECODE=1 python3 "$ROOT/devtools/make_boot_splash.py" "$ROOT" "$PWD/config"

# FelOS applications and artwork: the felos-desktop package (installed from the local
# packages.chroot repository, dependencies come from the mirror)
PKGVER=${FELOS_PKG_VERSION:-$(date +%Y.%m.%d.%H%M)}
install -d config/packages.chroot
rm -f config/packages.chroot/felos-desktop_*.deb
PYTHONDONTWRITEBYTECODE=1 python3 "$ROOT/devtools/build_deb.py" --version "$PKGVER" --out config/packages.chroot
rm -f "$ROOT"/out/felos-desktop_*_all.deb
cp config/packages.chroot/felos-desktop_"$PKGVER"_all.deb "$ROOT/out/"
INC=config/includes.chroot

# Executable bits are lost when the tree is copied from Windows
chmod 0755 config/hooks/*/*.chroot config/hooks/*/*.binary 2>/dev/null || true
find "$INC/usr/bin" "$INC/usr/sbin" "$INC/usr/lib/felos" "$INC/usr/lib/live/config" \
     "$INC/etc/calamares/scripts" -type f -exec chmod 0755 {} + 2>/dev/null || true
chmod 0440 "$INC"/etc/sudoers.d/* 2>/dev/null || true

log "lb build (this takes a while)"
lb build 2>&1 | tee "$ROOT/out/build.log"
[ "${PIPESTATUS[0]}" = 0 ] || die "lb build failed, see out/build.log"

ISO=$(ls -1t live-image-amd64.hybrid.iso felos-amd64.hybrid.iso felos*.iso 2>/dev/null | head -n1 || true)
[ -n "$ISO" ] && [ -s "$ISO" ] || die "no ISO produced, see out/build.log"
DEST="$ROOT/out/felos-$VERSION-amd64.iso"
mv -f "$ISO" "$DEST"
(cd "$ROOT/out" && sha256sum "$(basename "$DEST")" > "$(basename "$DEST").sha256")
log "done: $DEST ($(du -h "$DEST" | cut -f1))"
