"""FelOS Welcome - first start assistant (colors, layout, effects, tool packs)."""
import argparse
import os
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from . import layout, settings as S, theme, ui  # noqa: E402
from .tools import catalog as cat  # noqa: E402

DONE = os.path.join(S.CONFIG_DIR, "welcome-done")
SUGGESTED = ["essentials", "network", "web", "passwords", "activedirectory", "wireless", "osint",
             "ctf", "forensics", "reverse", "bugbounty", "redteam", "privacy", "dev", "utilities"]


class WelcomeWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Welcome to FelOS")
        self.set_default_size(940, 640)
        self.set_icon_name("felos-welcome")
        self.set_position(Gtk.WindowPosition.CENTER)
        ui.install_css()
        hb = Gtk.HeaderBar(show_close_button=True, title="Welcome to FelOS")
        self.set_titlebar(hb)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(outer)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.SLIDE_LEFT_RIGHT,
                               transition_duration=250)
        outer.pack_start(self.stack, True, True, 0)

        self.pages = []
        self.add_page("hello", self.p_hello())
        self.add_page("colors", self.p_colors())
        self.add_page("layout", self.p_layout())
        self.add_page("effects", self.p_effects())
        self.add_page("tools", self.p_tools())
        self.add_page("done", self.p_done())

        bar = Gtk.Box(spacing=8, margin=14)
        self.dots = Gtk.Label()
        bar.pack_start(self.dots, False, False, 6)
        self.dont = Gtk.CheckButton(label="Don't show at startup")
        self.dont.set_active(os.path.exists(DONE))
        bar.pack_start(self.dont, False, False, 12)
        self.next_btn = Gtk.Button(label="Next")
        self.next_btn.get_style_context().add_class("suggested-action")
        self.next_btn.connect("clicked", self.on_next)
        self.back_btn = Gtk.Button(label="Back")
        self.back_btn.connect("clicked", self.on_back)
        bar.pack_end(self.next_btn, False, False, 0)
        bar.pack_end(self.back_btn, False, False, 0)
        outer.pack_end(bar, False, False, 0)
        outer.pack_end(Gtk.Separator(), False, False, 0)
        self.connect("destroy", self.on_close)
        self.show_all()
        self.go(0)

    def add_page(self, name, widget):
        sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        sw.add(widget)
        self.stack.add_named(sw, name)
        self.pages.append(name)

    def box(self, title, text):
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        b.get_style_context().add_class("felos-pagebox")
        b.pack_start(ui.label(title, "felos-hero"), False, False, 0)
        b.pack_start(ui.label(text, "felos-dim"), False, False, 0)
        return b

    # ------------------------------------------------------------- pages
    def p_hello(self):
        b = self.box("Welcome to FelOS",
                     "A light, recolorable workstation for cyber security, built on Kali rolling. "
                     "The system ships without hacking tools: you pick exactly the packs you need. "
                     "This assistant takes one minute; you can run it again from the Control Center.")
        if S.is_live():
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            card.get_style_context().add_class("felos-card")
            card.pack_start(ui.label("<b>You are running the live system</b>", markup=True), False, False, 0)
            card.pack_start(ui.label("Live user: felos / password: felos. Changes are lost at reboot unless "
                                     "you install FelOS.", "felos-dim"), False, False, 0)
            inst = Gtk.Button(label="Install FelOS on this computer", halign=Gtk.Align.START)
            inst.get_style_context().add_class("suggested-action")
            inst.connect("clicked", lambda *_: ui.launch(["felos-install"]))
            card.pack_start(inst, False, False, 0)
            b.pack_start(card, False, False, 10)
        else:
            from .update import installed_version
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            card.get_style_context().add_class("felos-card")
            card.pack_start(ui.label(f"<b>FelOS {GLib.markup_escape_text(installed_version())} is installed</b>",
                                     markup=True), False, False, 0)
            card.pack_start(ui.label("System packages: Control Center > Tools & updates, or the update command "
                                     "in a terminal. FelOS itself updates in place with felos-update, without "
                                     "reinstalling.", "felos-dim"), False, False, 0)
            b.pack_start(card, False, False, 10)
        b.pack_start(ui.label("Getting started", "felos-h2"), False, False, 4)
        b.pack_start(ui.shortcuts_grid(), False, False, 0)
        return b

    def p_colors(self):
        b = self.box("Your colors", "FelOS red by default. Pick another preset or your own colors; "
                                    "the desktop is recolored live.")
        self.picker = ui.ColorPicker(self.on_colors)
        b.pack_start(self.picker, False, False, 0)
        return b

    def on_colors(self, a, s):
        ui.run_bg(lambda: theme.apply_user({"accent": a, "secondary": s}))
        if hasattr(self, "layouts"):
            self.layouts.redraw()

    def p_layout(self):
        b = self.box("Layout", "Where do you want the bar and the dock?")
        self.layouts = ui.LayoutChooser(lambda k: ui.run_bg(lambda: layout.apply(k)))
        b.pack_start(self.layouts, False, False, 0)
        return b

    def p_effects(self):
        b = self.box("Glass effects", "Blur and transparency look great on a real GPU. "
                                      "Reduce them on slow machines or in a VM.")
        b.pack_start(ui.EffectsChooser(lambda k: ui.run_bg(lambda: theme.apply_user({"effects": k}))),
                     False, False, 0)
        return b

    def p_tools(self):
        b = self.box("Tool packs", "Select the packs to install (internet needed). Packs overlap; "
                                   "FelOS Tools opens with your selection so you can review it.")
        self.catalog = cat.load().refresh()
        flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=3,
                           column_spacing=10, row_spacing=10, homogeneous=True)
        self.pack_checks = {}
        for pid in SUGGESTED:
            p = self.catalog.pack(pid)
            if not p:
                continue
            n = sum(t in self.catalog.installed for t in p.tools)
            cb = Gtk.CheckButton()
            box = Gtk.Box(spacing=8)
            box.pack_start(Gtk.Image.new_from_icon_name(p.icon, Gtk.IconSize.DND), False, False, 0)
            t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            t.pack_start(ui.label(f"<b>{GLib.markup_escape_text(p.name)}</b>", markup=True, wrap=False),
                         False, False, 0)
            t.pack_start(ui.label(f"{len(p.tools)} tools" + (f" · {n} installed" if n else ""), "felos-dim",
                                  wrap=False), False, False, 0)
            box.pack_start(t, False, False, 0)
            cb.add(box)
            cb.set_tooltip_text(p.description)
            flow.add(cb)
            self.pack_checks[pid] = cb
        b.pack_start(flow, False, False, 0)
        return b

    def p_done(self):
        b = self.box("You're all set", "Everything can be changed later in the FelOS Control Center "
                                       "(Super + I). Useful shortcuts:")
        b.pack_start(ui.shortcuts_grid(), False, False, 0)
        return b

    # ------------------------------------------------------------- navigation
    def go(self, i):
        self.idx = max(0, min(i, len(self.pages) - 1))
        self.stack.set_visible_child_name(self.pages[self.idx])
        self.back_btn.set_sensitive(self.idx > 0)
        self.next_btn.set_label("Finish" if self.idx == len(self.pages) - 1 else "Next")
        self.dots.set_markup("  ".join("<b>●</b>" if j == self.idx else "○" for j in range(len(self.pages))))

    def on_back(self, *_):
        self.go(self.idx - 1)

    def on_next(self, *_):
        if self.pages[self.idx] == "tools":
            chosen = [pid for pid, cb in self.pack_checks.items() if cb.get_active()]
            if chosen:
                ui.launch(["felos-tools", "--gui", "--preselect", ",".join(chosen)])
        if self.idx == len(self.pages) - 1:
            self.dont.set_active(True)
            self.destroy()
            return
        self.go(self.idx + 1)

    def on_close(self, *_):
        if self.dont.get_active():
            os.makedirs(S.CONFIG_DIR, exist_ok=True)
            open(DONE, "w").close()
        elif os.path.exists(DONE):
            os.unlink(DONE)


class WelcomeApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.felos.Welcome")

    def do_activate(self):
        win = self.props.active_window or WelcomeWindow(self)
        win.present()


def main():
    ap = argparse.ArgumentParser(prog="felos-welcome")
    ap.add_argument("--autostart", action="store_true")
    args = ap.parse_args()
    if args.autostart and os.path.exists(DONE):
        return 0
    return WelcomeApp().run(sys.argv[:1])
