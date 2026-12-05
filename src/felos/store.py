"""FelOS Store - install everyday desktop apps in one click (like Mint's Software Manager).

Curated categories with FelOS-style icons, plus a search over every Debian/Kali package.
Installs go through the FelOS privileged helper (pkexec), with live progress.
"""
import os
import re
import subprocess
import sys
import threading

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango  # noqa: E402

from . import settings as S, theme, ui  # noqa: E402

HELPER = "/usr/lib/felos/felos-tools-helper"

# (id, title, icon body drawn in the accent color on a 48x48 grid)
CATEGORIES = [
    ("featured", "Featured", '<path d="M24 7.5 L28.9 18.2 L40.5 19.4 L31.8 27.2 L34.3 38.6 L24 32.7 L13.7 38.6 '
                             'L16.2 27.2 L7.5 19.4 L19.1 18.2 Z"/>'),
    ("internet", "Internet", '<circle cx="24" cy="24" r="16"/><path d="M8 24 H40"/>'
                             '<path d="M24 8 C16 16 16 32 24 40 C32 32 32 16 24 8"/>'),
    ("chat", "Chat", '<path d="M9 12 H39 V31 H22 L14 38 V31 H9 Z"/>'),
    ("media", "Sound & video", '<rect x="7" y="11" width="34" height="26" rx="4"/><path d="M21 18 L30 24 L21 30 Z"/>'),
    ("graphics", "Graphics", '<path d="M10 38 L30 18 L36 24 L16 44"/><path d="M30 18 L34 10 L42 14 L36 24"/>'),
    ("office", "Office", '<path d="M13 7 H29 L37 15 V41 H13 Z"/><path d="M29 7 V15 H37"/>'
                         '<path d="M18 24 H32 M18 30 H32 M18 36 H27"/>'),
    ("dev", "Development", '<path d="M17 15 L8 24 L17 33"/><path d="M31 15 L40 24 L31 33"/><path d="M27 10 L21 38"/>'),
    ("system", "System", '<rect x="8" y="10" width="32" height="22" rx="3"/><path d="M18 38 H30 M24 32 V38"/>'),
    ("security", "Privacy & security", '<path d="M24 7 L39 13 V24 C39 32 32 38 24 41 C16 38 9 32 9 24 V13 Z"/>'
                                       '<path d="M17 24 L22 29 L31 19"/>'),
    ("games", "Games", '<path d="M12 17 H36 A6 6 0 0 1 42 23 L40 33 A4 4 0 0 1 33 35 L29 30 H19 L15 35 '
                       'A4 4 0 0 1 8 33 L6 23 A6 6 0 0 1 12 17 Z"/><path d="M15 23 V29 M12 26 H18"/>'),
]

# package, name, summary, icon name (Papirus), categories
APPS = [
    ("chromium", "Chromium", "Open-source web browser from Google", "chromium", "internet featured"),
    ("thunderbird", "Thunderbird", "Email, calendar and news client", "thunderbird", "internet"),
    ("filezilla", "FileZilla", "FTP / SFTP client", "filezilla", "internet"),
    ("transmission-gtk", "Transmission", "Simple BitTorrent client", "transmission", "internet"),
    ("qbittorrent", "qBittorrent", "Feature-rich BitTorrent client", "qbittorrent", "internet"),
    ("remmina", "Remmina", "Remote desktop (RDP, VNC, SSH)", "org.remmina.Remmina", "internet system"),
    ("telegram-desktop", "Telegram", "Fast and secure messaging", "telegram", "chat featured"),
    ("hexchat", "HexChat", "IRC client", "hexchat", "chat"),
    ("pidgin", "Pidgin", "Multi-protocol instant messaging", "pidgin", "chat"),
    ("mumble", "Mumble", "Low-latency voice chat", "mumble", "chat"),
    ("vlc", "VLC", "Plays every video and audio format", "vlc", "media featured"),
    ("mpv", "mpv", "Minimal, powerful video player", "mpv", "media"),
    ("audacity", "Audacity", "Audio recording and editing", "audacity", "media"),
    ("obs-studio", "OBS Studio", "Screen recording and live streaming", "com.obsproject.Studio", "media featured"),
    ("kdenlive", "Kdenlive", "Video editor", "kdenlive", "media"),
    ("rhythmbox", "Rhythmbox", "Music player and library", "rhythmbox", "media"),
    ("simplescreenrecorder", "SimpleScreenRecorder", "Record your screen", "simplescreenrecorder", "media"),
    ("gimp", "GIMP", "Photo retouching and image editing", "gimp", "graphics featured"),
    ("inkscape", "Inkscape", "Vector graphics editor", "inkscape", "graphics"),
    ("krita", "Krita", "Digital painting", "krita", "graphics"),
    ("blender", "Blender", "3D modeling, animation and rendering", "blender", "graphics"),
    ("flameshot", "Flameshot", "Screenshots with annotations", "flameshot", "graphics featured"),
    ("drawio", "draw.io", "Diagrams and flowcharts", "drawio", "graphics office"),
    ("libreoffice", "LibreOffice", "Office suite: documents, spreadsheets, slides", "libreoffice-main",
     "office featured"),
    ("okular", "Okular", "Universal document viewer and PDF annotation", "okular", "office"),
    ("xournalpp", "Xournal++", "Handwritten notes and PDF annotation", "com.github.xournalpp.xournalpp", "office"),
    ("obsidian", "Obsidian", "Markdown knowledge base", "obsidian", "office"),
    ("calibre", "Calibre", "E-book library and reader", "calibre", "office"),
    ("code-oss", "Code - OSS", "Visual Studio Code (open-source build)", "code-oss", "dev featured"),
    ("geany", "Geany", "Lightweight IDE", "geany", "dev"),
    ("neovim", "Neovim", "Modern Vim text editor", "nvim", "dev"),
    ("git-cola", "Git Cola", "Graphical Git client", "git-cola", "dev"),
    ("meld", "Meld", "Compare files and folders", "org.gnome.meld", "dev"),
    ("docker.io", "Docker", "Containers engine", "docker", "dev"),
    ("podman", "Podman", "Rootless containers", "podman", "dev"),
    ("golang-go", "Go", "Go programming language", "text-x-go", "dev"),
    ("nodejs", "Node.js", "JavaScript runtime (with npm)", "nodejs", "dev"),
    ("default-jdk", "Java JDK", "Java development kit", "java", "dev"),
    ("virt-manager", "Virtual Machine Manager", "Run virtual machines (KVM)", "virt-manager", "system featured"),
    ("gnome-disk-utility", "Disks", "Manage disks and create USB images", "org.gnome.DiskUtility", "system"),
    ("baobab", "Disk Usage Analyzer", "See what fills your disk", "org.gnome.baobab", "system"),
    ("bleachbit", "BleachBit", "Free disk space and clean traces", "bleachbit", "system security"),
    ("timeshift", "Timeshift", "System snapshots and restore", "timeshift", "system featured"),
    ("htop", "htop", "Interactive process viewer", "htop", "system"),
    ("galculator", "Galculator", "Scientific calculator", "galculator", "system office"),
    ("keepassxc", "KeePassXC", "Password manager", "keepassxc", "security featured"),
    ("veracrypt", "VeraCrypt", "Encrypted volumes", "veracrypt", "security"),
    ("torbrowser-launcher", "Tor Browser", "Browse anonymously with Tor", "torbrowser", "security internet"),
    ("gufw", "Gufw", "Simple firewall", "gufw", "security"),
    ("kleopatra", "Kleopatra", "GPG keys and encryption", "kleopatra", "security"),
    ("supertuxkart", "SuperTuxKart", "Kart racing", "supertuxkart", "games featured"),
    ("0ad", "0 A.D.", "Historical real-time strategy", "0ad", "games"),
    ("minetest", "Luanti (Minetest)", "Voxel sandbox game", "minetest", "games"),
    ("aisleriot", "AisleRiot", "Solitaire card games", "gnome-aisleriot", "games"),
    ("gnome-mines", "Mines", "Classic minesweeper", "org.gnome.Mines", "games"),
]

CSS = b"""
.store-card { border-radius: 14px; padding: 14px; background-color: alpha(@felos_accent, 0.06);
              border: 1px solid alpha(#FFFFFF, 0.06); }
.store-card:hover { background-color: alpha(@felos_accent, 0.12); border-color: alpha(@felos_accent, 0.45); }
.store-name { font-weight: 700; font-size: 11.5pt; }
.store-installed { color: @felos_accent; font-weight: 700; font-size: 9pt; }
.store-hero { font-size: 22pt; font-weight: 800; }
"""


def installed_set():
    r = subprocess.run(["dpkg-query", "-W", "-f", "${Package} ${db:Status-Status}\n"],
                       capture_output=True, text=True)
    return {l.split()[0] for l in r.stdout.splitlines() if l.endswith(" installed")}


def apt_search(term):
    r = subprocess.run(["apt-cache", "search", "--names-only", term], capture_output=True, text=True)
    out = []
    for line in r.stdout.splitlines()[:80]:
        if " - " in line:
            pkg, desc = line.split(" - ", 1)
            out.append((pkg, pkg, desc, pkg, ""))
    return out


def cat_pixbuf(body, p, size=22):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">'
           f'<g fill="none" stroke="{p["accent_light"]}" stroke-width="3.6" stroke-linecap="round" '
           f'stroke-linejoin="round">{body}</g></svg>').encode()
    loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
    loader.set_size(size, size)
    loader.write(svg)
    loader.close()
    return loader.get_pixbuf()


def cat_icon(body, p, size=22):
    return Gtk.Image.new_from_pixbuf(cat_pixbuf(body, p, size))


def _rgba(hexcol):
    c = Gdk.RGBA()
    c.parse(hexcol)
    return c


def app_glyph(icon, cats, p, size=40):
    """The app's original icon (Papirus), else its accent category glyph."""
    it = Gtk.IconTheme.get_default()
    if icon and it.has_icon(icon):
        try:
            return it.load_icon(icon, size, Gtk.IconLookupFlags.FORCE_SIZE)
        except GLib.Error:
            pass
    first = (cats.split() or ["system"])[0]
    body = dict((c[0], c[2]) for c in CATEGORIES).get(first, CATEGORIES[0][2])
    return cat_pixbuf(body, p, size)


def tile(pixbuf, p, size=58):
    """FelOS tile: rounded glass square with an accent outline, glyph centered."""
    da = Gtk.DrawingArea()
    da.set_size_request(size, size)
    sec, acc = _rgba(p["secondary"]), _rgba(p["accent"])

    def draw(_w, cr):
        r, s = 14, size - 2
        cr.new_sub_path()
        for x, y, a0 in ((1 + s - r, 1 + r, -1.5708), (1 + s - r, 1 + s - r, 0),
                         (1 + r, 1 + s - r, 1.5708), (1 + r, 1 + r, 3.1416)):
            cr.arc(x, y, r, a0, a0 + 1.5708)
        cr.close_path()
        cr.set_source_rgba(sec.red, sec.green, sec.blue, 0.55)
        cr.fill_preserve()
        cr.set_source_rgba(acc.red, acc.green, acc.blue, 0.7)
        cr.set_line_width(1.5)
        cr.stroke()
        Gdk.cairo_set_source_pixbuf(cr, pixbuf, (size - pixbuf.get_width()) / 2,
                                    (size - pixbuf.get_height()) / 2)
        cr.paint()
    da.connect("draw", draw)
    return da


class AppCard(Gtk.FlowBoxChild):
    def __init__(self, win, app):
        super().__init__()
        self.win, self.app = win, app
        pkg, name, summary, icon, _cats = app
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.get_style_context().add_class("store-card")
        box.set_size_request(250, -1)
        top = Gtk.Box(spacing=12)
        top.pack_start(tile(app_glyph(icon, _cats, win.p), win.p), False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        n = Gtk.Label(label=name, xalign=0, ellipsize=Pango.EllipsizeMode.END)
        n.get_style_context().add_class("store-name")
        col.pack_start(n, False, False, 0)
        self.state = Gtk.Label(xalign=0)
        self.state.get_style_context().add_class("store-installed")
        col.pack_start(self.state, False, False, 0)
        top.pack_start(col, True, True, 0)
        box.pack_start(top, False, False, 0)
        d = Gtk.Label(label=summary, xalign=0, wrap=True, lines=2, ellipsize=Pango.EllipsizeMode.END,
                      max_width_chars=30)
        d.get_style_context().add_class("felos-dim")
        box.pack_start(d, True, True, 0)
        self.btn = Gtk.Button(halign=Gtk.Align.END)
        self.btn.connect("clicked", self.on_click)
        box.pack_start(self.btn, False, False, 0)
        self.add(box)
        self.sync()

    def sync(self):
        inst = self.app[0] in self.win.installed
        self.state.set_text("Installed" if inst else "")
        self.btn.set_label("Remove" if inst else "Install")
        ctx = self.btn.get_style_context()
        ctx.remove_class("suggested-action")
        ctx.remove_class("destructive-action")
        ctx.add_class("destructive-action" if inst else "suggested-action")
        self.btn.set_sensitive(not self.win.busy)

    def on_click(self, *_):
        pkg, name = self.app[0], self.app[1]
        if pkg in self.win.installed:
            if self.win.confirm(f"Remove {name}?", "The application is uninstalled; your files are kept."):
                self.win.run("remove", pkg, name)
        else:
            self.win.run("install", pkg, name)


class StoreWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="FelOS Store")
        self.set_default_size(1120, 740)
        self.set_icon_name("felos-store")
        ui.install_css()
        prov = Gtk.CssProvider()
        try:
            prov.load_from_data(CSS)
            Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                                     Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        except GLib.Error:
            pass
        self.p = theme.palette(S.load())
        self.busy = False
        self.installed = installed_set()
        self.current = "featured"

        hb = Gtk.HeaderBar(show_close_button=True, title="FelOS Store")
        self.search = Gtk.SearchEntry(placeholder_text="Search apps (Enter: all packages)", width_chars=34)
        self.search.connect("search-changed", lambda *_: self.show_list())
        self.search.connect("activate", self.on_search_all)
        hb.pack_end(self.search)
        self.set_titlebar(hb)

        root = Gtk.Box()
        self.add(root)
        nav = Gtk.ListBox()
        nav.get_style_context().add_class("felos-sidebar")
        nav.get_style_context().add_class("felos-nav")
        nav.set_size_request(220, -1)
        for cid, title, body in CATEGORIES + [("installed", "Installed", '<path d="M11 25 L20 34 L37 15"/>')]:
            row = Gtk.ListBoxRow()
            row.cid = cid
            b = Gtk.Box(spacing=10)
            b.pack_start(cat_icon(body, self.p), False, False, 0)
            b.pack_start(Gtk.Label(label=title, xalign=0), False, False, 0)
            row.add(b)
            nav.add(row)
        nav.connect("row-selected", self.on_nav)
        root.pack_start(nav, False, False, 0)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        root.pack_start(right, True, True, 0)
        self.title = Gtk.Label(xalign=0, margin_start=26, margin_top=20, margin_bottom=8)
        self.title.get_style_context().add_class("store-hero")
        right.pack_start(self.title, False, False, 0)
        sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                                column_spacing=14, row_spacing=14, margin=22, max_children_per_line=6,
                                valign=Gtk.Align.START)
        sw.add(self.flow)
        right.pack_start(sw, True, True, 0)

        self.revealer = Gtk.Revealer()
        bar = Gtk.Box(spacing=12, margin=12)
        self.pr_label = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END)
        self.pr_bar = Gtk.ProgressBar(valign=Gtk.Align.CENTER)
        self.pr_bar.set_size_request(280, -1)
        bar.pack_start(self.pr_label, True, True, 0)
        bar.pack_end(self.pr_bar, False, False, 0)
        self.revealer.add(bar)
        right.pack_end(self.revealer, False, False, 0)

        self.show_all()
        nav.select_row(nav.get_row_at_index(0))

    # ------------------------------------------------------------- listing
    def on_nav(self, _lb, row):
        if row:
            self.current = row.cid
            self.search.set_text("")
            self.show_list()

    def show_list(self, extra=None):
        q = self.search.get_text().strip().lower()
        if extra is not None:
            apps, title = extra, f"All packages: {q}"
        elif q:
            apps = [a for a in APPS if q in a[0] or q in a[1].lower() or q in a[2].lower()]
            title = f"Search: {q}"
        elif self.current == "installed":
            apps = [a for a in APPS if a[0] in self.installed]
            title = "Installed"
        else:
            apps = [a for a in APPS if self.current in a[4].split()]
            title = dict((c[0], c[1]) for c in CATEGORIES)[self.current]
        self.title.set_text(title)
        for ch in self.flow.get_children():
            self.flow.remove(ch)
        for a in apps:
            self.flow.add(AppCard(self, a))
        if not apps:
            self.flow.add(Gtk.Label(label="Nothing here. Press Enter in the search box to look in all packages."))
        self.flow.show_all()

    def on_search_all(self, *_):
        q = self.search.get_text().strip()
        if len(q) < 2 or not re.fullmatch(r"[A-Za-z0-9+.-]+", q):
            return
        known = {a[0] for a in APPS}
        res = [a for a in APPS if q.lower() in a[0]] + [a for a in apt_search(q) if a[0] not in known]
        self.show_list(extra=res)

    def refresh_cards(self):
        for ch in self.flow.get_children():
            if isinstance(ch, AppCard):
                ch.sync()

    # ------------------------------------------------------------- install
    def confirm(self, title, text):
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                              buttons=Gtk.ButtonsType.OK_CANCEL, text=title)
        d.format_secondary_text(text)
        r = d.run()
        d.destroy()
        return r == Gtk.ResponseType.OK

    def run(self, action, pkg, name):
        self.busy = True
        self.refresh_cards()
        self.pr_bar.set_fraction(0)
        self.pr_label.set_text(f"{'Installing' if action == 'install' else 'Removing'} {name}… "
                               "(waiting for your password)")
        self.revealer.set_reveal_child(True)
        threading.Thread(target=self._worker, args=(action, pkg, name), daemon=True).start()

    def _worker(self, action, pkg, name):
        cmd = [HELPER, action, pkg]
        if os.geteuid() != 0:
            cmd = ["pkexec"] + cmd
        rc = 1
        try:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
            for line in proc.stdout:
                GLib.idle_add(self._line, line.rstrip("\n"), name)
            rc = proc.wait()
        except OSError:
            pass
        GLib.idle_add(self._done, rc, action, name)

    def _line(self, line, name):
        if line.startswith("@@PROGRESS"):
            try:
                self.pr_bar.set_fraction(min(1.0, int(line.split()[1]) / 100))
            except (IndexError, ValueError):
                pass
        elif line.startswith("@@STAGE"):
            self.pr_label.set_text(f"{name}: {line[8:]}")
        return False

    def _done(self, rc, action, name):
        self.busy = False
        self.installed = installed_set()
        self.refresh_cards()
        self.pr_bar.set_fraction(1.0)
        if rc == 0:
            self.pr_label.set_text(f"{name} {'installed: it is in the menu' if action == 'install' else 'removed'}")
        elif rc in (126, 127):
            self.pr_label.set_text("Cancelled (authorization refused)")
        else:
            self.pr_label.set_text(f"{name}: failed (apt code {rc}) - is the package available?")
        GLib.timeout_add_seconds(8, lambda: (self.revealer.set_reveal_child(self.busy), False)[1])
        return False


class StoreApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.felos.Store")

    def do_activate(self):
        (self.props.active_window or StoreWindow(self)).present()


def main():
    return StoreApp().run(sys.argv[:1])
