"""FelOS Tools - GTK3 graphical interface."""
import os
import subprocess
import threading

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk, Pango  # noqa: E402

from . import catalog as cat  # noqa: E402

HELPER = "/usr/lib/felos/felos-tools-helper"

FALLBACK_CSS = b"""
.felos-title { font-size: 150%; font-weight: 800; }
.felos-subtitle { opacity: 0.7; }
.felos-badge { border-radius: 6px; padding: 1px 7px; font-size: 85%; font-weight: 700;
               background-color: rgba(250,30,78,0.22); color: #FB5A7D; }
.felos-badge.installed { background-color: rgba(46,189,107,0.22); color: #5BE39A; }
.felos-sidebar row { padding: 8px 10px; }
.felos-log { font-family: monospace; font-size: 9pt; }
.felos-tool-row { padding: 6px 10px; }
.felos-count { opacity: 0.6; font-size: 90%; }
"""


def _label(text="", css=None, xalign=0.0, wrap=False, ellipsize=False, markup=False):
    lbl = Gtk.Label()
    if markup:
        lbl.set_markup(text)
    else:
        lbl.set_text(text)
    lbl.set_xalign(xalign)
    if wrap:
        lbl.set_line_wrap(True)
        lbl.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    if ellipsize:
        lbl.set_ellipsize(Pango.EllipsizeMode.END)
    for c in (css or "").split():
        lbl.get_style_context().add_class(c)
    return lbl


class ToolRow(Gtk.ListBoxRow):
    def __init__(self, win, pkg):
        super().__init__()
        self.win, self.pkg = win, pkg
        self.get_style_context().add_class("felos-tool-row")
        box = Gtk.Box(spacing=12, margin_top=4, margin_bottom=4, margin_start=6, margin_end=10)
        self.check = Gtk.CheckButton()
        self.check.connect("toggled", self.on_toggled)
        box.pack_start(self.check, False, False, 0)
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        self.name = _label(f"<b>{GLib.markup_escape_text(pkg)}</b>", markup=True)
        self.desc = _label(win.catalog.desc(pkg) or "", "felos-subtitle", ellipsize=True)
        texts.pack_start(self.name, False, False, 0)
        texts.pack_start(self.desc, False, False, 0)
        box.pack_start(texts, True, True, 0)
        size = win.catalog.size_mb(pkg)
        self.size = _label(f"{size:g} MB" if size >= 0.1 else "", "felos-count", xalign=1.0)
        box.pack_start(self.size, False, False, 0)
        self.badge = _label("", "felos-badge")
        box.pack_start(self.badge, False, False, 0)
        self.add(box)
        self.sync()

    def sync(self):
        installed = self.pkg in self.win.catalog.installed
        pend = self.win.pending.get(self.pkg)
        self._lock = True
        self.check.set_active(pend if pend is not None else installed)
        self._lock = False
        ctx = self.badge.get_style_context()
        ctx.remove_class("installed")
        if pend is True:
            self.badge.set_text("to install")
        elif pend is False:
            self.badge.set_text("to remove")
        elif installed:
            self.badge.set_text("installed")
            ctx.add_class("installed")
        else:
            self.badge.set_text("")
        self.badge.set_visible(bool(self.badge.get_text()))

    def on_toggled(self, btn):
        if getattr(self, "_lock", False):
            return
        installed = self.pkg in self.win.catalog.installed
        want = btn.get_active()
        if want == installed:
            self.win.pending.pop(self.pkg, None)
        else:
            self.win.pending[self.pkg] = want
        self.sync()
        self.win.update_actionbar()


class ToolsWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="FelOS Tools")
        self.set_default_size(1120, 740)
        self.set_icon_name("felos-tools")
        self.catalog = cat.load().refresh()
        self.pending = {}
        self.current = "essentials"
        self.rows = []
        self.busy = False

        hb = Gtk.HeaderBar(show_close_button=True, title="FelOS Tools")
        self.set_titlebar(hb)
        self.search = Gtk.SearchEntry(placeholder_text="Search 270+ tools…", width_chars=28)
        self.search.connect("search-changed", self.on_search)
        hb.pack_end(self.search)
        menu_btn = Gtk.MenuButton(image=Gtk.Image.new_from_icon_name("open-menu-symbolic", Gtk.IconSize.BUTTON))
        menu = Gtk.Menu()
        for label, cb in (("Update the whole system", self.on_upgrade),
                          ("Refresh installed state", lambda *_: self.refresh()),
                          ("Open a terminal", lambda *_: GLib.spawn_async(["x-terminal-emulator"], flags=GLib.SpawnFlags.SEARCH_PATH))):
            it = Gtk.MenuItem(label=label)
            it.connect("activate", cb)
            menu.append(it)
        menu.show_all()
        menu_btn.set_popup(menu)
        hb.pack_end(menu_btn)
        self.subtitle_update(hb)
        self.hb = hb

        root = Gtk.Box()
        self.add(root)

        # ---------------------------------------------------------- sidebar
        side_sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        side_sw.set_size_request(270, -1)
        side_sw.get_style_context().add_class("felos-sidebar")
        self.sidebar = Gtk.ListBox()
        self.sidebar.get_style_context().add_class("felos-sidebar")
        self.sidebar.connect("row-selected", self.on_pack_selected)
        side_sw.add(self.sidebar)
        root.pack_start(side_sw, False, False, 0)
        self.build_sidebar()

        # ---------------------------------------------------------- main stack
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        root.pack_start(right, True, True, 0)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        right.pack_start(self.stack, True, True, 0)

        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        head = Gtk.Box(spacing=16, margin=18)
        self.p_icon = Gtk.Image()
        self.p_icon.set_pixel_size(56)
        head.pack_start(self.p_icon, False, False, 0)
        tbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.p_title = _label("", "felos-title")
        self.p_desc = _label("", "felos-subtitle", wrap=True)
        self.p_stats = _label("", "felos-count")
        for w in (self.p_title, self.p_desc, self.p_stats):
            tbox.pack_start(w, False, False, 0)
        head.pack_start(tbox, True, True, 0)
        btns = Gtk.Box(spacing=8, valign=Gtk.Align.CENTER)
        self.b_install = Gtk.Button(label="Install pack")
        self.b_install.get_style_context().add_class("suggested-action")
        self.b_install.connect("clicked", self.on_install_pack)
        self.b_meta = Gtk.Button(label="Full Kali category")
        self.b_meta.set_tooltip_text("Install the matching Kali metapackage (many more tools)")
        self.b_meta.connect("clicked", self.on_install_meta)
        self.b_remove = Gtk.Button(label="Remove pack")
        self.b_remove.connect("clicked", self.on_remove_pack)
        for b in (self.b_remove, self.b_meta, self.b_install):
            btns.pack_end(b, False, False, 0)
        head.pack_end(btns, False, False, 0)
        page.pack_start(head, False, False, 0)
        page.pack_start(Gtk.Separator(), False, False, 0)
        sw = Gtk.ScrolledWindow()
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.list.connect("row-activated", lambda lb, row: row.check.set_active(not row.check.get_active()))
        sw.add(self.list)
        page.pack_start(sw, True, True, 0)
        self.stack.add_named(page, "pack")

        # progress page
        prog = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=24)
        self.pr_title = _label("Working…", "felos-title")
        self.pr_stage = _label("", "felos-subtitle", ellipsize=True)
        self.pr_bar = Gtk.ProgressBar()
        prog.pack_start(self.pr_title, False, False, 0)
        prog.pack_start(self.pr_stage, False, False, 0)
        prog.pack_start(self.pr_bar, False, False, 0)
        lsw = Gtk.ScrolledWindow(vexpand=True)
        self.log = Gtk.TextView(editable=False, cursor_visible=False, monospace=True,
                                wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=8, top_margin=8)
        self.log.get_style_context().add_class("felos-log")
        lsw.add(self.log)
        exp = Gtk.Expander(label="Details", expanded=True)
        exp.add(lsw)
        prog.pack_start(exp, True, True, 0)
        self.pr_back = Gtk.Button(label="Back to the tools", halign=Gtk.Align.END)
        self.pr_back.get_style_context().add_class("suggested-action")
        self.pr_back.connect("clicked", lambda *_: self.stack.set_visible_child_name("pack"))
        prog.pack_start(self.pr_back, False, False, 0)
        self.stack.add_named(prog, "progress")

        # action bar
        self.revealer = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_UP)
        bar = Gtk.ActionBar()
        self.ab_label = _label("")
        bar.pack_start(self.ab_label)
        apply_btn = Gtk.Button(label="Apply changes")
        apply_btn.get_style_context().add_class("suggested-action")
        apply_btn.connect("clicked", self.on_apply)
        clear_btn = Gtk.Button(label="Clear selection")
        clear_btn.connect("clicked", self.on_clear)
        bar.pack_end(apply_btn)
        bar.pack_end(clear_btn)
        self.revealer.add(bar)
        right.pack_end(self.revealer, False, False, 0)

        self.show_all()
        self.select_pack("essentials")

    # ------------------------------------------------------------- sidebar
    def build_sidebar(self):
        for r in self.sidebar.get_children():
            self.sidebar.remove(r)
        entries = [("all", "All tools", "view-app-grid-symbolic", self.catalog.all_tools())]
        entries += [(p.id, p.name, p.icon, p.tools) for p in self.catalog.packs]
        for pid, name, icon, tools in entries:
            row = Gtk.ListBoxRow()
            row.pack_id = pid
            box = Gtk.Box(spacing=10)
            img = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.LARGE_TOOLBAR)
            box.pack_start(img, False, False, 0)
            box.pack_start(_label(name, ellipsize=True), True, True, 0)
            n = sum(t in self.catalog.installed for t in tools)
            box.pack_end(_label(f"{n}/{len(tools)}", "felos-count"), False, False, 0)
            row.add(box)
            self.sidebar.add(row)
        self.sidebar.show_all()

    def select_pack(self, pid):
        for r in self.sidebar.get_children():
            if getattr(r, "pack_id", None) == pid:
                self.sidebar.select_row(r)
                return

    def on_pack_selected(self, lb, row):
        if row is None:
            return
        self.current = row.pack_id
        if self.search.get_text():
            self.search.set_text("")
        self.show_pack(row.pack_id)

    # ------------------------------------------------------------- pages
    def fill(self, tools):
        for r in self.list.get_children():
            self.list.remove(r)
        self.rows = [ToolRow(self, t) for t in tools]
        for r in self.rows:
            self.list.add(r)
        self.list.show_all()
        for r in self.rows:
            r.sync()

    def show_pack(self, pid):
        if pid == "all":
            tools = self.catalog.all_tools()
            self.p_icon.set_from_icon_name("view-app-grid-symbolic", Gtk.IconSize.DIALOG)
            self.p_title.set_text("All tools")
            self.p_desc.set_text("Every tool of every pack. Check what you want, then apply.")
            meta = None
        else:
            p = self.catalog.pack(pid)
            tools, meta = p.tools, p.kali_meta
            self.p_icon.set_from_icon_name(p.icon, Gtk.IconSize.DIALOG)
            self.p_title.set_text(p.name)
            self.p_desc.set_text(p.description)
        n = sum(t in self.catalog.installed for t in tools)
        self.p_stats.set_text(f"{n} of {len(tools)} installed" + (f"  ·  Kali metapackage: {meta}" if meta else ""))
        self.b_meta.set_visible(bool(meta))
        self.b_install.set_sensitive(n < len(tools))
        self.b_remove.set_sensitive(n > 0)
        self.fill(tools)
        self.stack.set_visible_child_name("pack")

    def on_search(self, entry):
        term = entry.get_text().strip()
        if not term:
            self.show_pack(self.current)
            return
        res = self.catalog.search(term)
        self.p_icon.set_from_icon_name("system-search-symbolic", Gtk.IconSize.DIALOG)
        self.p_title.set_text(f"Search: {term}")
        self.p_desc.set_text(f"{len(res)} tool(s) found")
        self.p_stats.set_text("")
        self.b_meta.hide()
        self.fill(res)

    # ------------------------------------------------------------- actions
    def update_actionbar(self):
        add = sum(1 for v in self.pending.values() if v)
        rem = sum(1 for v in self.pending.values() if not v)
        parts = []
        if add:
            parts.append(f"<b>{add}</b> to install")
        if rem:
            parts.append(f"<b>{rem}</b> to remove")
        self.ab_label.set_markup("   ·   ".join(parts))
        self.revealer.set_reveal_child(bool(self.pending) and not self.busy)

    def on_clear(self, *_):
        self.pending.clear()
        for r in self.rows:
            r.sync()
        self.update_actionbar()

    def _pack_tools(self):
        return self.catalog.all_tools() if self.current == "all" else self.catalog.pack(self.current).tools

    def on_install_pack(self, *_):
        for t in self._pack_tools():
            if t not in self.catalog.installed:
                self.pending[t] = True
        for r in self.rows:
            r.sync()
        self.update_actionbar()
        self.on_apply()

    def on_remove_pack(self, *_):
        tools = [t for t in self._pack_tools() if t in self.catalog.installed]
        if not tools or not self.confirm(f"Remove {len(tools)} installed tool(s) of this pack?",
                                         "Tools shared with other packs are removed too."):
            return
        self.run("remove", tools)

    def on_install_meta(self, *_):
        p = self.catalog.pack(self.current)
        if p and p.kali_meta and self.confirm(f"Install the Kali metapackage {p.kali_meta}?",
                                              "It pulls the complete Kali category and can be large."):
            self.run("install", [p.kali_meta])

    def on_upgrade(self, *_):
        if self.confirm("Update the whole system?", "Runs apt update and apt full-upgrade."):
            self.run("upgrade", [])

    def on_apply(self, *_):
        add = [k for k, v in self.pending.items() if v]
        rem = [k for k, v in self.pending.items() if not v]
        if not add and not rem:
            return
        msg = []
        if add:
            msg.append(f"Install: {', '.join(add[:12])}{' …' if len(add) > 12 else ''}")
        if rem:
            msg.append(f"Remove: {', '.join(rem[:12])}{' …' if len(rem) > 12 else ''}")
        if not self.confirm("Apply these changes?", "\n\n".join(msg)):
            return
        jobs = []
        if rem:
            jobs.append(("remove", rem))
        if add:
            jobs.append(("install", add))
        self.run_jobs(jobs)

    def confirm(self, title, text):
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                              buttons=Gtk.ButtonsType.OK_CANCEL, text=title)
        d.format_secondary_text(text)
        r = d.run()
        d.destroy()
        return r == Gtk.ResponseType.OK

    # ------------------------------------------------------------- runner
    def run(self, action, pkgs):
        self.run_jobs([(action, pkgs)])

    def run_jobs(self, jobs):
        self.busy = True
        self.revealer.set_reveal_child(False)
        self.log.get_buffer().set_text("")
        self.pr_title.set_text("Working…")
        self.pr_stage.set_text("Waiting for authorization")
        self.pr_bar.set_fraction(0)
        self.pr_back.set_sensitive(False)
        self.stack.set_visible_child_name("progress")
        self.sidebar.set_sensitive(False)
        threading.Thread(target=self._worker, args=(jobs,), daemon=True).start()

    def _worker(self, jobs):
        rc_all = 0
        for action, pkgs in jobs:
            cmd = [HELPER, action] + pkgs
            if os.geteuid() != 0:
                cmd = ["pkexec"] + cmd
            try:
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        text=True, bufsize=1)
            except FileNotFoundError as e:
                GLib.idle_add(self._append, f"{e}\n")
                rc_all = 1
                break
            for line in proc.stdout:
                GLib.idle_add(self._line, line.rstrip("\n"))
            proc.wait()
            if proc.returncode:
                rc_all = proc.returncode
                if proc.returncode in (126, 127):
                    GLib.idle_add(self._append, "Authorization was refused or cancelled.\n")
                break
        GLib.idle_add(self._done, rc_all)

    def _line(self, line):
        if line.startswith("@@PROGRESS"):
            try:
                self.pr_bar.set_fraction(min(1.0, int(line.split()[1]) / 100))
            except (IndexError, ValueError):
                pass
        elif line.startswith("@@STAGE"):
            self.pr_stage.set_text(line[8:])
        elif line.startswith("@@DONE"):
            pass
        else:
            self._append(line + "\n")
        return False

    def _append(self, text):
        buf = self.log.get_buffer()
        buf.insert(buf.get_end_iter(), text)
        mark = buf.create_mark(None, buf.get_end_iter(), False)
        self.log.scroll_mark_onscreen(mark)
        return False

    def _done(self, rc):
        self.busy = False
        self.pending.clear()
        self.catalog.refresh()
        self.pr_bar.set_fraction(1.0)
        if rc == 0:
            self.pr_title.set_text("Done")
            self.pr_stage.set_text("Everything was applied. New tools are in the menu (Kali categories).")
        else:
            self.pr_title.set_text("Something went wrong")
            self.pr_stage.set_text(f"apt exited with code {rc} - see the details below.")
        self.pr_back.set_sensitive(True)
        self.sidebar.set_sensitive(True)
        self.build_sidebar()
        self.select_pack(self.current)
        self.stack.set_visible_child_name("progress")
        self.subtitle_update(self.hb)
        return False

    def subtitle_update(self, hb):
        n = sum(t in self.catalog.installed for t in self.catalog.tools)
        hb.set_subtitle(f"{n} tools installed")

    def refresh(self):
        self.catalog.refresh()
        self.build_sidebar()
        self.select_pack(self.current)
        self.subtitle_update(self.hb)


class ToolsApp(Gtk.Application):
    def __init__(self, preselect=None):
        super().__init__(application_id="org.felos.Tools")
        self.preselect = preselect or []

    def do_activate(self):
        win = self.props.active_window
        if not win:
            from gi.repository import Gdk
            prov = Gtk.CssProvider()
            prov.load_from_data(FALLBACK_CSS)
            Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                                     Gtk.STYLE_PROVIDER_PRIORITY_FALLBACK)
            win = ToolsWindow(self)
            if self.preselect:
                for pid in self.preselect:
                    p = win.catalog.pack(pid)
                    for t in (p.tools if p else []):
                        if t not in win.catalog.installed:
                            win.pending[t] = True
                win.select_pack(self.preselect[0])
                for r in win.rows:
                    r.sync()
                win.update_actionbar()
        win.present()


def main(preselect=None):
    return ToolsApp(preselect).run([])
