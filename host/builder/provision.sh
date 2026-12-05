#!/bin/bash
# FelOS builder provisioning (runs as root inside the Debian 13 builder VM).
# Installs Kali's live-build + debootstrap + archive keyring so that a
# kali-rolling based live image can be built from a plain Debian host.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

echo "[provision] waiting for cloud-init"
cloud-init status --wait >/dev/null 2>&1 || true

apt-get update -q
apt-get install -y -q --no-install-recommends \
    ca-certificates curl gnupg rsync xz-utils zstd git python3 python3-pil \
    librsvg2-bin fonts-dejavu-core fonts-inter grub-common \
    squashfs-tools xorriso mtools dosfstools cpio \
    qemu-utils apt-utils debian-archive-keyring

# Kali archive key + repository, pinned so that ONLY the build tooling comes from Kali.
install -d -m 0755 /usr/share/keyrings
curl -fsSL https://archive.kali.org/archive-keyring.gpg -o /usr/share/keyrings/kali-archive-keyring.gpg
cat > /etc/apt/sources.list.d/kali.sources <<'EOF'
Types: deb
URIs: http://http.kali.org/kali
Suites: kali-rolling
Components: main
Signed-By: /usr/share/keyrings/kali-archive-keyring.gpg
EOF
cat > /etc/apt/preferences.d/kali-tooling <<'EOF'
Package: *
Pin: release o=Kali
Pin-Priority: 50

Package: live-build debootstrap kali-archive-keyring
Pin: release o=Kali
Pin-Priority: 990
EOF
apt-get update -q
apt-get install -y -q live-build debootstrap kali-archive-keyring

# cloud-init's job is done: keep host keys/users stable across reboots without the seed server
touch /etc/cloud/cloud-init.disabled

# Disposable build VM: when VirtualBox runs on top of Hyper-V (NEM), the PTI entry
# trampoline path caused kernel panics under heavy I/O. Mitigations are useless here.
if ! grep -q mitigations=off /etc/default/grub; then
    sed -i 's/^GRUB_CMDLINE_LINUX_DEFAULT="\(.*\)"/GRUB_CMDLINE_LINUX_DEFAULT="\1 mitigations=off nopti"/' /etc/default/grub
    update-grub >/dev/null 2>&1 || true
fi

echo "[provision] live-build: $(dpkg-query -W -f '${Version}' live-build)"
echo "[provision] debootstrap: $(dpkg-query -W -f '${Version}' debootstrap)"
test -e /usr/share/debootstrap/scripts/kali-rolling
echo "[provision] OK"
