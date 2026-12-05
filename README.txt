FELOS
=====

My own Linux distro: Kali rolling base with a custom Xfce desktop (glass
theme, floating dock, recolorable from one accent color). Built with
live-build. The ISO ships without any security tools; you install only the
packs you need with FelOS Tools, straight from the official Kali repos.

Base: Kali rolling + Kali kernel. Desktop: Xfce, Kitty + Zsh. Installer:
Calamares (keeps dual-boot, optional KDE Plasma). English UI, AZERTY keyboard.


WHAT'S IN IT
------------
- Theme engine (src/felos/theme.py): generates GTK3/4, xfwm4, kitty, picom,
  LightDM, GRUB and Plymouth themes from an accent color. 10 presets or any
  color, from the Control Center or the CLI:
    felos-theme apply --accent '#00D1FF' --secondary '#06394A'
- Effects: Glass (default), Full glass + blur (picom, auto-reverts after
  15 s if you don't confirm), or Off. Ctrl+Alt+Shift+F12 resets to Glass.
- FelOS Dock: floating glass dock showing open apps, hides behind windows.
  Three layouts: bottom bar + dock, top bar + dock, single integrated bar.
- FelOS Tools: 27 packs mapped to Kali categories (Web, OSINT, Forensics,
  Reverse, CTF...), GUI or CLI:
    felos-tools packs | install <packs> | remove <packs> | search <term> | upgrade
  Custom packs: ~/.config/felos/tools-extra.json
- In-place updates: everything FelOS is in the felos-desktop package, so
  updating doesn't need a reinstall:
    python devtools\build_deb.py        (build the .deb, works on Windows)
    felos-update [file.deb]             (on the FelOS machine)
  The last 3 versions are kept in /var/cache/felos for rollback.

Live session login: felos / felos.


BUILD THE ISO
-------------
On Kali/Debian:
  sudo apt install live-build debootstrap kali-archive-keyring
  sudo ./build.sh            (--clean to start over)

On Windows, a headless Debian VM in VirtualBox does the build:
  powershell -ExecutionPolicy Bypass -File host\builder.ps1      (first time, creates the VM)
  powershell -ExecutionPolicy Bypass -File host\build-iso.ps1    (-> out\felos-YYYY.MM-amd64.iso)

Test in a VM:
  powershell -ExecutionPolicy Bypass -File host\test-vm.ps1 create
  powershell -ExecutionPolicy Bypass -File host\test-vm.ps1 start

Notes: the test VM has no 3D acceleration (black screen under Hyper-V).
Secure Boot must be off to boot the ISO (Kali kernel isn't MS-signed).


LAYOUT
------
  build.sh                  ISO build script
  felos-config/             live-build config (package lists, hooks, Calamares, bootloaders)
  packaging/felos-desktop/  the FelOS .deb (felos-* commands, autostart, polkit)
  src/felos/                apps in Python/GTK3 (theme, dock, layout, control center,
                            welcome, store, tools, update)
  src/share/                tool catalog, CSS, Plymouth script, zsh config
  host/                     Windows scripts for the builder and test VMs
  devtools/                 .deb builder, Kali index/catalog generators, smoke test

Regenerate the tool catalog:
  python devtools\kali_index.py build .builder\cache\kali-index
  python devtools\build_catalog.py .builder\cache\kali-index
  python devtools\smoke_test.py
