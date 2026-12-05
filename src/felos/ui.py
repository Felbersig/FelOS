"""Shared GTK widgets for FelOS Welcome and the Control Center."""
import os
import subprocess
import threading

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango  # noqa: E402

from . import colors as C  # noqa: E402
from . import settings as S  # noqa: E402
from . import wallpapers as WP  # noqa: E402

APP_CSS = b"""
.felos-hero { font-size: 26pt; font-weight: 800; }
.felos-h2 { font-size: 14pt; font-weight: 700; }
.felos-dim { opacity: 0.72; }
.felos-pagebox { padding: 26px 34px; }
.felos-choice { border-radius: 12px; padding: 10px; border: 2px solid transparent; }
.felos-choice:checked { border-color: @felos_accent; background-color: alpha(@felos_accent, 0.12); }
.felos-swatch-btn { border-radius: 10px; padding: 3px; border: 2px solid transparent; background: none; }
.felos-swatch-btn:checked { border-color: #FFFFFF; }
.felos-nav row { padding: 10px 14px; }
.felos-nav row:selected { background-color: alpha(@felos_accent, 0.20); background-image: none;
                          color: #FFFFFF; box-shadow: inset 3px 0 0 @felos_accent; }
"""

_css_done = False


def launch(cmd):
    """Start a program detached; GLib reaps it, so no zombie is left behind."""
    try:
        GLib.spawn_async(list(cmd), flags=GLib.SpawnFlags.SEARCH_PATH)
    except GLib.Error as e:
        print(f"felos: cannot start {cmd[0]}: {e.message}")


def install_css():
    global _css_done
    if _css_done:
        return
    prov = Gtk.CssProvider()
    css = APP_CSS
    # @felos_accent is defined by the FelOS GTK theme; define a fallback for other themes
    try:
        prov.load_from_data(css)
    except GLib.Error:
        css = css.replace(b"@felos_accent", b"#FA1E4E")
        prov.load_from_data(css)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    _css_done = True


def label(text, css="", xalign=0.0, wrap=True, markup=False):
    lbl = Gtk.Label()
    (lbl.set_markup if markup else lbl.set_text)(text)
    lbl.set_xalign(xalign)
    if wrap:
        lbl.set_line_wrap(True)
        lbl.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    for c in css.split():
        lbl.get_style_context().add_class(c)
    return lbl


def run_bg(func, done=None):
    """Run func() in a thread, call done(result) in the GTK main loop."""
    def worker():
        try:
            res = func()
        except Exception as e:  # noqa: BLE001
            res = e
        if done:
            GLib.idle_add(done, res)
    threading.Thread(target=worker, daemon=True).start()


def _rgba(hexcol):
    c = Gdk.RGBA()
    c.parse(hexcol)
    return c


def _hex(rgba):
    return "#{:02X}{:02X}{:02X}".format(int(rgba.red * 255), int(rgba.green * 255), int(rgba.blue * 255))


# ------------------------------------------------------------------ color picker
class ColorPicker(Gtk.Box):
    """Preset swatches + custom accent/secondary color buttons."""

    def __init__(self, on_change=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.on_change = on_change
        s = S.load()
        self.accent, self.secondary = s["accent"].upper(), s["secondary"].upper()
        flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=5,
                           column_spacing=10, row_spacing=10, homogeneous=True)
        self.buttons = []
        for name, (a, b) in S.PRESETS.items():
            btn = Gtk.ToggleButton()
            btn.get_style_context().add_class("felos-swatch-btn")
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            area = Gtk.DrawingArea()
            area.set_size_request(92, 46)
            area.connect("draw", self._draw_swatch, a, b)
            box.pack_start(area, False, False, 0)
            box.pack_start(label(name, "felos-dim", xalign=0.5, wrap=False), False, False, 0)
            btn.add(box)
            btn.preset = (a.upper(), b.upper())
            btn.connect("toggled", self._on_preset)
            flow.add(btn)
            self.buttons.append(btn)
        self.pack_start(flow, False, False, 0)

        row = Gtk.Box(spacing=12)
        row.pack_start(label("Custom accent", wrap=False), False, False, 0)
        self.acc_btn = Gtk.ColorButton(rgba=_rgba(self.accent), use_alpha=False, title="Accent color")
        self.acc_btn.connect("color-set", self._on_custom)
        row.pack_start(self.acc_btn, False, False, 0)
        row.pack_start(label("Secondary (bordeaux)", wrap=False), False, False, 12)
        self.sec_btn = Gtk.ColorButton(rgba=_rgba(self.secondary), use_alpha=False, title="Secondary color")
        self.sec_btn.connect("color-set", self._on_custom)
        row.pack_start(self.sec_btn, False, False, 0)
        self.pack_start(row, False, False, 0)
        self._sync()

    @staticmethod
    def _draw_swatch(area, cr, a, b):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        ra, rb = C.hex_to_rgb(a), C.hex_to_rgb(b)
        cr.set_source_rgb(*(x / 255 for x in C.hex_to_rgb("#120E14")))
        cr.rectangle(0, 0, w, h)
        cr.fill()
        cr.set_source_rgb(*(x / 255 for x in rb))
        cr.move_to(w * 0.35, h)
        cr.line_to(w * 0.55, 0)
        cr.line_to(w, 0)
        cr.line_to(w, h)
        cr.close_path()
        cr.fill()
        cr.set_source_rgb(*(x / 255 for x in ra))
        cr.move_to(w * 0.18, h)
        cr.line_to(w * 0.38, 0)
        cr.line_to(w * 0.55, 0)
        cr.line_to(w * 0.35, h)
        cr.close_path()
        cr.fill()

    def _sync(self):
        for b in self.buttons:
            b.handler_block_by_func(self._on_preset)
            b.set_active(b.preset == (self.accent, self.secondary))
            b.handler_unblock_by_func(self._on_preset)
        self.acc_btn.set_rgba(_rgba(self.accent))
        self.sec_btn.set_rgba(_rgba(self.secondary))

    def _on_preset(self, btn):
        if btn.get_active():
            self.accent, self.secondary = btn.preset
            self._sync()
            if self.on_change:
                self.on_change(self.accent, self.secondary)
        else:
            self._sync()

    def _on_custom(self, *_):
        self.accent, self.secondary = _hex(self.acc_btn.get_rgba()), _hex(self.sec_btn.get_rgba())
        self._sync()
        if self.on_change:
            self.on_change(self.accent, self.secondary)


# ------------------------------------------------------------------ layout cards
LAYOUTS = [
    ("floating", "Floating dock", "Bottom bar with launchers + FelOS Dock (open apps) floating above (default)"),
    ("integrated", "Integrated dock", "One bottom bar, pinned and open apps centered inside"),
    ("top", "Top bar + dock", "Bar with launchers on top, FelOS Dock (open apps) at the bottom"),
]


def _draw_layout(area, cr, kind):
    w, h = area.get_allocated_width(), area.get_allocated_height()
    s = S.load()
    acc = [x / 255 for x in C.hex_to_rgb(s["accent"])]
    sec = [x / 255 for x in C.hex_to_rgb(s["secondary"])]
    cr.set_source_rgb(0.07, 0.055, 0.08)
    cr.rectangle(0, 0, w, h)
    cr.fill()
    cr.set_source_rgba(*sec, 0.55)
    cr.move_to(w * 0.55, h)
    cr.line_to(w * 0.8, 0)
    cr.line_to(w, 0)
    cr.line_to(w, h)
    cr.fill()

    def bar(y, hh, launchers=0):
        cr.set_source_rgba(0.16, 0.12, 0.15, 0.95)
        cr.rectangle(0, y, w, hh)
        cr.fill()
        cr.set_source_rgb(*acc)
        cr.rectangle(5, y + hh * 0.25, hh * 0.5, hh * 0.5)
        cr.fill()
        for i in range(launchers):
            cr.set_source_rgba(0.85, 0.82, 0.84, 0.9)
            cr.rectangle(5 + hh * 0.9 + i * hh * 0.75, y + hh * 0.28, hh * 0.45, hh * 0.45)
            cr.fill()

    def dock(cx, y, n, size):
        dw = n * size * 1.35 + size * 0.5
        x = cx - dw / 2
        r = size * 0.35
        cr.set_source_rgba(0.2, 0.15, 0.19, 0.92)
        cr.new_sub_path()
        cr.arc(x + dw - r, y + r, r, -1.57, 0)
        cr.arc(x + dw - r, y + size * 1.3 - r, r, 0, 1.57)
        cr.arc(x + r, y + size * 1.3 - r, r, 1.57, 3.14)
        cr.arc(x + r, y + r, r, 3.14, 4.71)
        cr.close_path()
        cr.fill()
        for i in range(n):
            cr.set_source_rgba(*(acc if i == 0 else (0.85, 0.82, 0.84)), 0.95)
            cr.rectangle(x + size * 0.45 + i * size * 1.35, y + size * 0.15, size, size)
            cr.fill()

    if kind == "floating":
        bar(h - 10, 10, launchers=4)
        dock(w / 2, h - 10 - 6 - 14, 3, 10)
    elif kind == "integrated":
        bar(h - 16, 16)
        for i in range(5):
            cr.set_source_rgba(*(acc if i == 0 else (0.85, 0.82, 0.84)), 0.95)
            cr.rectangle(w / 2 - 40 + i * 17, h - 13, 11, 11)
            cr.fill()
    else:
        bar(0, 9, launchers=4)
        dock(w / 2, h - 18, 3, 10)


class LayoutChooser(Gtk.Box):
    def __init__(self, on_change=None):
        super().__init__(spacing=14, homogeneous=True)
        self.on_change = on_change
        cur = S.load().get("layout", "floating")
        group = None
        self.buttons = {}
        for key, title, desc in LAYOUTS:
            btn = Gtk.RadioButton.new_from_widget(group)
            btn.set_mode(False)
            group = group or btn
            btn.get_style_context().add_class("felos-choice")
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            area = Gtk.DrawingArea()
            area.set_size_request(200, 120)
            area.connect("draw", _draw_layout, key)
            box.pack_start(area, False, False, 0)
            box.pack_start(label(f"<b>{title}</b>", markup=True, xalign=0.5), False, False, 0)
            box.pack_start(label(desc, "felos-dim", xalign=0.5), False, False, 0)
            btn.add(box)
            btn.set_active(key == cur)
            btn.connect("toggled", self._toggled, key)
            self.buttons[key] = btn
            self.pack_start(btn, True, True, 0)

    def _toggled(self, btn, key):
        if btn.get_active() and self.on_change:
            self.on_change(key)

    def redraw(self):
        for b in self.buttons.values():
            b.queue_draw()


# ------------------------------------------------------------------ effects
EFFECTS = [
    ("light", "Glass (default)", "Translucent panel, dock, menus and terminal with shadows. Fast and safe everywhere."),
    ("full", "Full glass + blur", "Adds blur behind translucent surfaces and rounded window corners (picom). "
                                  "Best on a real GPU; you confirm it works, otherwise it reverts after 15 s."),
    ("off", "Off", "No transparency or shadows at all (maximum performance)."),
]


class EffectsChooser(Gtk.Box):
    """Effects radio list. Choosing 'full' asks for a confirmation with an automatic
    rollback (if the screen goes black the dialog is invisible -> it reverts by itself)."""

    def __init__(self, on_change=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.on_change = on_change
        cur = S.load().get("effects", "light")
        cur = "light" if cur == "auto" else cur
        self.current = cur
        self.buttons = {}
        group = None
        for key, title, desc in EFFECTS:
            btn = Gtk.RadioButton.new_from_widget(group)
            group = group or btn
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            box.pack_start(label(f"<b>{title}</b>", markup=True), False, False, 0)
            box.pack_start(label(desc, "felos-dim"), False, False, 0)
            btn.add(box)
            btn.set_active(key == cur)
            btn.connect("toggled", self._toggled, key)
            self.buttons[key] = btn
            self.pack_start(btn, False, False, 4)
        self.pack_start(label("Emergency: Ctrl+Alt+Shift+F12 switches back to the default glass.",
                              "felos-dim"), False, False, 6)

    def _toggled(self, btn, key):
        if not btn.get_active():
            return
        prev, self.current = self.current, key
        if self.on_change:
            self.on_change(key)
        if key == "full" and prev != "full":
            GLib.timeout_add(2500, self._confirm, prev)

    def _confirm(self, prev):
        dlg = Gtk.MessageDialog(transient_for=self.get_toplevel(), modal=True,
                                message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
                                text="Keep full glass effects?")
        dlg.add_buttons("Revert", Gtk.ResponseType.CANCEL, "Keep", Gtk.ResponseType.OK)
        left = [15]
        dlg.format_secondary_text(f"Reverting in {left[0]} s if you don't confirm.")

        def tick():
            left[0] -= 1
            if left[0] <= 0:
                dlg.response(Gtk.ResponseType.CANCEL)
                return False
            dlg.format_secondary_text(f"Reverting in {left[0]} s if you don't confirm.")
            return True
        GLib.timeout_add_seconds(1, tick)
        resp = dlg.run()
        dlg.destroy()
        if resp != Gtk.ResponseType.OK:
            self.buttons.get(prev, self.buttons["light"]).set_active(True)
        return False


# ------------------------------------------------------------------ wallpapers
class WallpaperChooser(Gtk.Box):
    def __init__(self, on_change=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.on_change = on_change
        self.flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=4,
                                column_spacing=10, row_spacing=10, homogeneous=True)
        self.pack_start(self.flow, False, False, 0)
        pick = Gtk.Button(label="Use my own image…", halign=Gtk.Align.START)
        pick.connect("clicked", self._pick)
        self.pack_start(pick, False, False, 0)
        self.reload()

    def reload(self):
        for c in self.flow.get_children():
            self.flow.remove(c)
        cur = S.load().get("wallpaper", "slash")
        group = None
        for key, title in WP.NAMES.items():
            btn = Gtk.RadioButton.new_from_widget(group)
            btn.set_mode(False)
            group = group or btn
            btn.get_style_context().add_class("felos-choice")
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            img = Gtk.Image()
            img.set_size_request(192, 108)
            box.pack_start(img, False, False, 0)
            box.pack_start(label(title, xalign=0.5, wrap=False), False, False, 0)
            btn.add(box)
            btn.set_active(key == cur)
            btn.connect("toggled", self._toggled, key)
            self.flow.add(btn)
            run_bg(lambda k=key: thumb(k), lambda path, im=img: (
                im.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 192, 108, True))
                if isinstance(path, str) and os.path.exists(path) else None))
        self.flow.show_all()

    def _toggled(self, btn, key):
        if btn.get_active() and self.on_change:
            self.on_change(key, "")

    def _pick(self, *_):
        dlg = Gtk.FileChooserDialog(title="Choose a wallpaper", action=Gtk.FileChooserAction.OPEN,
                                    transient_for=self.get_toplevel())
        dlg.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Use", Gtk.ResponseType.OK)
        f = Gtk.FileFilter()
        f.set_name("Images")
        for m in ("image/png", "image/jpeg", "image/webp", "image/svg+xml"):
            f.add_mime_type(m)
        dlg.add_filter(f)
        if dlg.run() == Gtk.ResponseType.OK and self.on_change:
            self.on_change("custom", dlg.get_filename())
        dlg.destroy()


def thumb(name):
    """Small PNG preview of a generated wallpaper in the current colors."""
    from . import theme
    s = S.load()
    p = theme.palette(s)
    d = os.path.join(os.path.expanduser("~/.cache/felos/thumbs"))
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, f"{name}-{p['accent'][1:]}-{p['secondary'][1:]}.png")
    if not os.path.exists(out):
        svg = os.path.join(d, f"{name}.svg")
        with open(svg, "w", encoding="utf-8") as fh:
            fh.write(WP.svg(name, p))
        subprocess.run(["rsvg-convert", "-w", "384", "-h", "216", "-o", out, svg], check=False)
    return out


# ------------------------------------------------------------------ misc
def shortcuts_grid():
    grid = Gtk.Grid(column_spacing=24, row_spacing=6)
    rows = [("Super", "Open the menu"), ("Super + T  /  Ctrl+Alt+T", "Terminal (kitty)"),
            ("Super + E", "Files"), ("Super + B", "Firefox"), ("Super + P", "FelOS Tools"),
            ("Super + I", "FelOS Control Center"), ("Super + L", "Lock the screen"),
            ("Print / Super+Shift+S", "Screenshot"), ("Ctrl+Shift+Enter (kitty)", "Split the terminal"),
            ("Ctrl+Alt+Shift+F12", "Back to the safe Glass effects (black screen)")]
    for i, (k, v) in enumerate(rows):
        kl = label(f"<b>{GLib.markup_escape_text(k)}</b>", markup=True, wrap=False)
        grid.attach(kl, 0, i, 1, 1)
        grid.attach(label(v, "felos-dim", wrap=False), 1, i, 1, 1)
    return grid
