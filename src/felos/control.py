"""FelOS Control Center - appearance, layout, effects, boot/login colors."""
import os
import platform
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from . import layout, settings as S, theme, ui  # noqa: E402


class ControlWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="FelOS Control Center")
        self.set_default_size(1000, 700)
        self.set_icon_name("felos-control")
        ui.install_css()
        hb = Gtk.HeaderBar(show_close_button=True, title="FelOS Control Center")
        self.spinner = Gtk.Spinner()
        hb.pack_end(self.spinner)
        self.status = Gtk.Label()
        self.status.get_style_context().add_class("felos-dim")
        hb.pack_end(self.status)
        self.set_titlebar(hb)

        root = Gtk.Box()
        self.add(root)
        nav = Gtk.ListBox()
        nav.get_style_context().add_class("felos-sidebar")
        nav.get_style_context().add_class("felos-nav")
        nav.set_size_request(230, -1)
        root.pack_start(nav, False, False, 0)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.SLIDE_UP_DOWN)
        root.pack_start(self.stack, True, True, 0)

        pages = [("appearance", "Colors", "preferences-color", self.page_colors()),
                 ("wallpaper", "Wallpaper", "preferences-desktop-wallpaper", self.page_wallpaper()),
                 ("layout", "Layout", "preferences-desktop", self.page_layout()),
                 ("effects", "Glass effects", "preferences-desktop-effects", self.page_effects()),
                 ("system", "Login & boot", "preferences-system-login", self.page_system()),
                 ("tools", "Tools & updates", "felos-tools", self.page_tools()),
                 ("about", "About", "help-about", self.page_about())]
        for key, title, icon, widget in pages:
            row = Gtk.ListBoxRow()
            row.key = key
            box = Gtk.Box(spacing=10)
            box.pack_start(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.LARGE_TOOLBAR), False, False, 0)
            box.pack_start(ui.label(title, wrap=False), False, False, 0)
            row.add(box)
            nav.add(row)
            sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
            sw.add(widget)
            self.stack.add_named(sw, key)
        nav.connect("row-selected", lambda lb, r: r and self.stack.set_visible_child_name(r.key))
        self.show_all()
        nav.select_row(nav.get_row_at_index(0))

    # ------------------------------------------------------------- helpers
    def page(self, title, subtitle):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        box.get_style_context().add_class("felos-pagebox")
        box.pack_start(ui.label(title, "felos-hero"), False, False, 0)
        box.pack_start(ui.label(subtitle, "felos-dim"), False, False, 0)
        return box

    def busy(self, text):
        self.spinner.start()
        self.status.set_text(text)

    def idle(self, text=""):
        self.spinner.stop()
        self.status.set_text(text)
        return False

    def apply_theme(self, **ov):
        self.busy("Applying…")
        ui.run_bg(lambda: theme.apply_user(ov), lambda res: self.idle(
            f"Error: {res}" if isinstance(res, Exception) else "Applied"))

    # ------------------------------------------------------------- pages
    def page_colors(self):
        box = self.page("Colors", "Pick a preset or your own accent and secondary colors. "
                                  "Everything is recolored live: windows, panel, dock, terminal, wallpaper, folders.")
        self.picker = ui.ColorPicker(lambda a, b: (self.apply_theme(accent=a, secondary=b),
                                                   self.layouts.redraw(), self.walls.reload()))
        box.pack_start(self.picker, False, False, 0)
        row = Gtk.Box(spacing=12)
        row.pack_start(ui.label("Folder color", wrap=False), False, False, 0)
        combo = Gtk.ComboBoxText()
        cur = S.load().get("folders", "red")
        opts = ["auto", "red", "carmine", "magenta", "pink", "violet", "indigo", "blue", "cyan",
                "teal", "green", "yellow", "orange", "deeporange", "brown", "grey", "black"]
        for o in opts:
            combo.append(o, "Match the accent" if o == "auto" else o.capitalize())
        combo.set_active_id(cur if cur in opts else "red")
        combo.connect("changed", lambda c: self.apply_theme(folders=c.get_active_id()))
        row.pack_start(combo, False, False, 0)
        box.pack_start(row, False, False, 0)
        return box

    def page_wallpaper(self):
        box = self.page("Wallpaper", "Generated wallpapers follow your colors. No logo, just style.")
        self.walls = ui.WallpaperChooser(lambda key, path: self.apply_theme(
            wallpaper=key, **({"custom_wallpaper": path} if path else {})))
        box.pack_start(self.walls, False, False, 0)
        return box

    def page_layout(self):
        box = self.page("Layout", "Choose how the bar and the dock are arranged. Applied instantly.")

        def change(key):
            self.busy("Switching layout…")
            ui.run_bg(lambda: layout.apply(key), lambda r: self.idle(
                f"Error: {r}" if isinstance(r, Exception) else f"Layout: {key}"))
        self.layouts = ui.LayoutChooser(change)
        box.pack_start(self.layouts, False, False, 0)
        box.pack_start(ui.label("Tip: right-click the panel > Panel preferences to fine-tune "
                                "(size, autohide, items).", "felos-dim"), False, False, 0)
        return box

    def page_effects(self):
        box = self.page("Glass effects", "Glass uses the Xfce compositor (transparency and shadows); "
                                         "Full glass adds real blur with picom. Reduce it on slow machines.")
        box.pack_start(ui.EffectsChooser(lambda key: self.apply_theme(effects=key)), False, False, 0)
        row = Gtk.Box(spacing=12)
        row.pack_start(ui.label("Window corner radius", wrap=False), False, False, 0)
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 20, 1)
        scale.set_value(S.load().get("corner_radius", 12))
        scale.set_size_request(260, -1)
        scale.connect("value-changed", lambda s: GLib.timeout_add(
            400, lambda v=int(s.get_value()): (v == int(s.get_value()) and self.apply_theme(corner_radius=v), False)[1]))
        row.pack_start(scale, False, False, 0)
        box.pack_start(row, False, False, 0)
        return box

    def page_system(self):
        box = self.page("Login screen & boot", "Apply your current colors to the login screen, the GRUB "
                                               "menu and the boot splash (needs your password).")
        btn = Gtk.Button(label="Apply my colors to login & boot")
        btn.get_style_context().add_class("suggested-action")
        btn.set_halign(Gtk.Align.START)

        def go(*_):
            s = S.load()
            self.busy("Updating login screen, GRUB and boot splash…")
            ui.run_bg(lambda: subprocess.run(["pkexec", "/usr/bin/felos-theme", "system", "--accent", s["accent"],
                                              "--secondary", s["secondary"]]).returncode,
                      lambda rc: self.idle("Done" if rc == 0 else f"Failed (code {rc})"))
        btn.connect("clicked", go)
        box.pack_start(btn, False, False, 0)
        box.pack_start(ui.label("The boot splash is the only place where the FelOS logo appears.",
                                "felos-dim"), False, False, 0)
        return box

    def page_tools(self):
        box = self.page("Tools & updates", "Security tools are installed by packs with FelOS Tools. "
                                           "FelOS itself updates in place, without reinstalling.")
        for text, cmd in (("Open FelOS Store (apps)", ["felos-store"]),
                          ("Open FelOS Tools", ["felos-tools", "--gui"]),
                          ("Update the system packages (terminal)", ["x-terminal-emulator", "-e", "sh", "-c",
                                                                     "sudo apt update && sudo apt full-upgrade; "
                                                                     "echo; read -p 'Press Enter to close' x"]),
                          ("Run the welcome assistant again", ["felos-welcome"])):
            b = Gtk.Button(label=text, halign=Gtk.Align.START)
            b.connect("clicked", lambda _b, c=cmd: ui.launch(c))
            box.pack_start(b, False, False, 0)

        box.pack_start(ui.label("FelOS update", "felos-h2"), False, False, 10)
        self.ver_label = ui.label("", "felos-dim")
        box.pack_start(self.ver_label, False, False, 0)
        box.pack_start(ui.label("Pick a felos-desktop_<version>_all.deb built with devtools/build_deb.py "
                                "(USB key, download...). Your colors, layout and files are kept; the login "
                                "screen, GRUB theme and boot splash are regenerated.", "felos-dim"), False, False, 0)
        row = Gtk.Box(spacing=10)
        row.pack_start(ui.label("Update source", wrap=False), False, False, 0)
        self.url_entry = Gtk.Entry(placeholder_text="http://192.168.1.21:8000", width_chars=34)
        self.url_entry.set_text(S.load().get("update_url", ""))
        row.pack_start(self.url_entry, False, False, 0)
        chk = Gtk.Button(label="Check & install updates")
        chk.get_style_context().add_class("suggested-action")
        chk.connect("clicked", self.net_update)
        row.pack_start(chk, False, False, 0)
        box.pack_start(row, False, False, 0)
        upd = Gtk.Button(label="Install a package file…", halign=Gtk.Align.START)
        upd.connect("clicked", self.pick_update)
        box.pack_start(upd, False, False, 0)
        self.upd_log = Gtk.Label(xalign=0, selectable=True, wrap=True)
        self.upd_log.get_style_context().add_class("felos-dim")
        box.pack_start(self.upd_log, False, False, 0)
        self.show_version()
        return box

    def show_version(self):
        from . import update
        self.ver_label.set_text(f"Installed: felos-desktop {update.installed_version()}")

    def net_update(self, *_):
        url = self.url_entry.get_text().strip()
        if not url:
            self.idle("Enter the update source first")
            return
        if "://" not in url:
            url = "http://" + url
        self.run_update(["felos-update", "--yes", "--url", url], "Checking for FelOS updates…")

    def run_update(self, cmd, text):
        self.busy(text)
        self.upd_log.set_text("")

        def work():
            r = subprocess.run(cmd, capture_output=True, text=True)
            return r.returncode, (r.stdout + r.stderr).strip().splitlines()[-8:]

        def done(res):
            if isinstance(res, Exception):
                self.idle(f"Error: {res}")
                return
            rc, tail = res
            self.upd_log.set_text("\n".join(tail))
            self.show_version()
            self.idle("Done" if rc == 0 else f"Update failed (code {rc})")
        ui.run_bg(work, done)

    def pick_update(self, *_):
        dlg = Gtk.FileChooserNative.new("FelOS update package", self, Gtk.FileChooserAction.OPEN,
                                        "Install", "Cancel")
        flt = Gtk.FileFilter()
        flt.set_name("FelOS package (felos-desktop_*.deb)")
        flt.add_pattern("felos-desktop_*.deb")
        dlg.add_filter(flt)
        dl = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD)
        if dl and os.path.isdir(dl):
            dlg.set_current_folder(dl)
        if dlg.run() != Gtk.ResponseType.ACCEPT:
            return
        deb = dlg.get_filename()
        self.busy("Installing the FelOS update…")
        self.upd_log.set_text("")

        def work():
            r = subprocess.run(["felos-update", "--yes", deb], capture_output=True, text=True)
            return r.returncode, (r.stdout + r.stderr).strip().splitlines()[-8:]

        def done(res):
            if isinstance(res, Exception):
                self.idle(f"Error: {res}")
                return
            rc, tail = res
            self.upd_log.set_text("\n".join(tail))
            self.show_version()
            self.idle("FelOS updated" if rc == 0 else f"Update failed (code {rc})")
        ui.run_bg(work, done)

    def page_about(self):
        box = self.page("FelOS", "A light, recolorable cyber security workstation built on Kali rolling.")
        try:
            ver = open(os.path.join(S.SHARE, "version")).read().strip()
        except OSError:
            ver = "dev"
        info = [("Version", ver), ("Kernel", platform.release()), ("Base", "Kali rolling (Debian testing)"),
                ("Desktop", "Xfce glass (xfwm4, picom for blur)"), ("Live session", "yes" if S.is_live() else "no")]
        grid = Gtk.Grid(column_spacing=24, row_spacing=6)
        for i, (k, v) in enumerate(info):
            grid.attach(ui.label(f"<b>{k}</b>", markup=True, wrap=False), 0, i, 1, 1)
            grid.attach(ui.label(v, "felos-dim", wrap=False), 1, i, 1, 1)
        box.pack_start(grid, False, False, 0)
        box.pack_start(ui.label("Keyboard shortcuts", "felos-h2"), False, False, 8)
        box.pack_start(ui.shortcuts_grid(), False, False, 0)
        return box


class ControlApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.felos.Control")

    def do_activate(self):
        win = self.props.active_window or ControlWindow(self)
        win.present()


def main():
    return ControlApp().run(sys.argv[:1])
