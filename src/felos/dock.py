"""felos-dock - the FelOS floating dock (default "floating" layout).

- a rounded glass pill floating above the bottom bar, accent-colored outline
- shows only the applications that are open (hidden when nothing is open)
- hover: the icon under the cursor rises and grows (neighbours a little), eased animation
- slides away when a window covers it, comes back when the pointer approaches
- left click: activate / minimize (cycles when the app has several windows)
- middle click: new instance, scroll: cycle windows, right click: window list + close
"""
import math
import os
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Wnck", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Wnck  # noqa: E402

from . import colors as C  # noqa: E402
from . import settings as S  # noqa: E402

ICON = 40          # icon size at rest
SLOT = 54          # horizontal space per app at rest
MAG = 1.40         # hovered icon scale
NEIGH = 1.15       # direct neighbours scale
RISE = 9           # px the hovered icon rises
PAD = 9            # pill inner padding (vertical)
SIDE = 12          # pill inner padding (horizontal)
GAP = 10           # space between the bar and the dock
RADIUS = 20
HEADROOM = int(ICON * (MAG - 1) + RISE + 6)   # transparent space above the pill for the hover effect
WIN_H = HEADROOM + ICON + 2 * PAD + 6


def _hex_rgb(h):
    return tuple(c / 255 for c in C.hex_to_rgb(h))


class Group:
    def __init__(self, key):
        self.key = key
        self.windows = []
        self.icon = None
        self.app = None
        self.scale = 1.0
        self.target = 1.0


class Dock(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL, title="felos-dock")
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.set_accept_focus(False)
        self.set_app_paintable(True)
        self.stick()
        scr = self.get_screen()
        self.composited = scr.is_composited()
        vis = scr.get_rgba_visual()
        if vis is not None:
            self.set_visual(vis)
        scr.connect("composited-changed", self._composited_changed)
        scr.connect("size-changed", lambda *_: self.relayout())
        scr.connect("monitors-changed", lambda *_: self.relayout())

        self.area = Gtk.DrawingArea()
        self.area.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK |
                             Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.SCROLL_MASK |
                             Gdk.EventMask.SMOOTH_SCROLL_MASK)
        self.area.connect("draw", self.on_draw)
        self.area.connect("motion-notify-event", self.on_motion)
        self.area.connect("leave-notify-event", self.on_leave)
        self.area.connect("button-press-event", self.on_button)
        self.area.connect("scroll-event", self.on_scroll)
        self.area.set_has_tooltip(True)
        self.area.connect("query-tooltip", self.on_tooltip)
        self.add(self.area)

        self.groups = []
        self.hover = -1
        self.visible_frac = 0.0     # 0 hidden .. 1 shown (slide/fade animation)
        self.want_visible = False
        self.anim_id = 0
        self.bar_h = self._bar_height()
        self.load_colors()
        # settings.json (colors) and state.json (new wallpaper rendered by felos-theme)
        self._mons = []
        for path in (S.SETTINGS_FILE, os.path.join(S.CONFIG_DIR, "state.json")):
            mon = Gio.File.new_for_path(path).monitor_file(Gio.FileMonitorFlags.NONE, None)
            mon.connect("changed", lambda *_: GLib.timeout_add(400, self._reload_colors))
            self._mons.append(mon)
        self.icon_theme = Gtk.IconTheme.get_default()
        self.icon_theme.connect("changed", lambda *_: self.rebuild())

        Wnck.set_client_type(Wnck.ClientType.PAGER)
        self.wnck = Wnck.Screen.get_default()
        self.wnck.force_update()
        for sig in ("window-opened", "window-closed", "active-window-changed", "active-workspace-changed",
                    "class-group-opened", "class-group-closed"):
            self.wnck.connect(sig, lambda *_: GLib.idle_add(self.rebuild))
        GLib.timeout_add(250, self.poll)
        self.rebuild()

    # ------------------------------------------------------------------ colors / geometry
    def load_colors(self):
        from . import theme
        s = S.load()
        p = theme.palette(s)
        self.p = p
        self.accent = _hex_rgb(p["accent"])
        self.glass = _hex_rgb(C.mix(p["background"], p["secondary"], 0.12))
        self.alpha = 0.72 if p["effects"] != "off" else 1.0
        self.fg = _hex_rgb("#ECE6E9")
        self.wall = theme.current_wallpaper()
        self.glass_pb = None
        self.glass_key = None

    def _reload_colors(self):
        self.load_colors()
        self._make_glass()
        self.area.queue_draw()
        return False

    def _make_glass(self):
        """Frosted crop of the wallpaper behind the pill (real gaussian blur, no gradient)."""
        if not self.wall or not getattr(self, "glass_rect", None):
            self.glass_pb = None
            return
        key = (self.wall, self.glass_rect, self.p["accent"], self.p["background"])
        if key == self.glass_key:
            return
        try:
            import io
            from . import theme
            disp = Gdk.Display.get_default()
            mon = disp.get_primary_monitor() or disp.get_monitor(0)
            g = mon.get_geometry()
            tint = C.mix(self.p["background"], "#000000", 0.30)
            # dark frosted glass (a light glass looks washed out on the dark FelOS desktop)
            img = theme.frosted(self.wall, (g.width, g.height), self.glass_rect, tint, 0.50, blur=16, sheen=0.0)
            buf = io.BytesIO()
            img.save(buf, "PNG")
            loader = GdkPixbuf.PixbufLoader.new_with_type("png")
            loader.write(buf.getvalue())
            loader.close()
            self.glass_pb = loader.get_pixbuf()
            self.glass_key = key
        except Exception:  # noqa: BLE001 - fall back to a flat tint
            self.glass_pb = None

    def _composited_changed(self, scr):
        self.composited = scr.is_composited()
        self.relayout()

    @staticmethod
    def _bar_height():
        """Height of the bar below the dock (0 when the bar is on top)."""
        if S.load().get("layout", "floating") == "top":
            return 0
        try:
            out = subprocess.run(["xfconf-query", "-c", "xfce4-panel", "-p", "/panels/panel-1/size"],
                                 capture_output=True, text=True, timeout=3).stdout.strip()
            return int(out) if out else 36
        except (OSError, ValueError, subprocess.SubprocessError):
            return 36

    def width(self):
        # room for the magnified icon + both magnified neighbours, so the outline is never cut
        grow = SLOT * ((MAG - 1) + 2 * (NEIGH - 1))
        return max(1, len(self.groups)) * SLOT + 2 * SIDE + int(math.ceil(grow)) + 8

    def pill_rect(self):
        w = self.get_allocated_width()
        content = sum(SLOT * g.scale for g in self.groups) + 2 * SIDE
        x = (w - content) / 2
        y = HEADROOM
        return x, y, content, ICON + 2 * PAD

    def relayout(self):
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        g = mon.get_geometry()
        w = self.width()
        self.set_size_request(w, WIN_H)
        self.resize(w, WIN_H)
        slide = int((1 - self.visible_frac) * 24)
        x = g.x + (g.width - w) // 2
        y0 = g.y + g.height - self.bar_h - GAP - WIN_H
        self.move(x, y0 + slide)
        self.dock_rect = (x, g.y + g.height - self.bar_h - GAP - (ICON + 2 * PAD + 6), w, ICON + 2 * PAD + 6)
        # wallpaper area behind the pill row (monitor coords), for the frosted glass
        self.glass_rect = (x - g.x, y0 - g.y + HEADROOM, w, ICON + 2 * PAD)
        self._make_glass()
        self._update_shape()

    def _update_shape(self):
        """Without a compositor: cut the window to the pill shape (no black corners)."""
        gdkwin = self.get_window()
        if gdkwin is None:
            return
        if self.composited:
            gdkwin.shape_combine_region(None, 0, 0)
            return
        import cairo
        x, y, w, h = self.pill_rect()
        surf = cairo.ImageSurface(cairo.FORMAT_A1, max(1, self.get_allocated_width()), WIN_H)
        cr = cairo.Context(surf)
        self._rounded(cr, x, y, w, h, RADIUS)
        cr.fill()
        region = Gdk.cairo_region_create_from_surface(surf)
        gdkwin.shape_combine_region(region, 0, 0)

    # ------------------------------------------------------------------ windows -> groups
    def _app_info(self, win):
        names = [win.get_class_instance_name() or "", win.get_class_group_name() or ""]
        for n in names:
            n = n.lower()
            if not n:
                continue
            for cand in (f"{n}.desktop", f"org.xfce.{n}.desktop"):
                try:
                    info = Gio.DesktopAppInfo.new(cand)
                except TypeError:
                    info = None
                if info:
                    return info
            hits = Gio.DesktopAppInfo.search(n)
            if hits and hits[0]:
                info = Gio.DesktopAppInfo.new(hits[0][0])
                if info:
                    return info
        return None

    def _icon_for(self, grp, win):
        size = int(ICON * MAG * self.get_scale_factor())
        info = grp.app
        if info and info.get_icon():
            try:
                ii = self.icon_theme.lookup_by_gicon(info.get_icon(), size, Gtk.IconLookupFlags.FORCE_SIZE)
                if ii:
                    return ii.load_icon()
            except GLib.Error:
                pass
        for n in (win.get_class_instance_name(), win.get_class_group_name()):
            if n and self.icon_theme.has_icon(n.lower()):
                try:
                    return self.icon_theme.load_icon(n.lower(), size, Gtk.IconLookupFlags.FORCE_SIZE)
                except GLib.Error:
                    pass
        pb = win.get_icon()
        return pb.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR) if pb else None

    def rebuild(self):
        old = {g.key: g for g in self.groups}
        new = []
        for win in self.wnck.get_windows():
            if win.is_skip_tasklist() or win.get_window_type() not in (Wnck.WindowType.NORMAL,
                                                                       Wnck.WindowType.DIALOG):
                continue
            if win.get_name() == "felos-dock":
                continue
            key = (win.get_class_group_name() or win.get_name() or "?").lower()
            grp = next((g for g in new if g.key == key), None)
            if grp is None:
                grp = old.get(key) or Group(key)
                grp.windows = []
                new.append(grp)
            grp.windows.append(win)
        for grp in new:
            if grp.icon is None:
                grp.app = self._app_info(grp.windows[0])
                grp.icon = self._icon_for(grp, grp.windows[0])
        self.groups = new
        self.want_visible = bool(new) and not self._covered()
        if new and not self.get_visible() and self.want_visible:
            self.show_all()
        self.relayout()
        self._animate()
        return False

    # ------------------------------------------------------------------ auto-hide
    def _pointer(self):
        seat = Gdk.Display.get_default().get_default_seat()
        _, x, y = seat.get_pointer().get_position()
        return x, y

    def _covered(self):
        if not getattr(self, "dock_rect", None):
            return False
        dx, dy, dw, dh = self.dock_rect
        ws = self.wnck.get_active_workspace()
        # a fullscreen window (F11, video, game) owns the screen: never reveal, even on hover
        for win in self.wnck.get_windows():
            if (win.is_fullscreen() and not win.is_minimized()
                    and (ws is None or win.is_on_workspace(ws))):
                return True
        px, py = self._pointer()
        # hidden: a low, wide strip along the bottom edge (dock width + 160 px each side) reveals it
        strip = (dx - 160 <= px <= dx + dw + 160 and dy + dh - 10 <= py <= dy + dh + self.bar_h + GAP)
        # shown: it stays while the pointer is on the dock OR still in the strip (no ping-pong)
        on_dock = dx - 8 <= px <= dx + dw + 8 and dy - 8 <= py <= dy + dh
        if strip or (self.get_visible() and self.want_visible and on_dock):
            return False
        ws = self.wnck.get_active_workspace()
        for win in self.wnck.get_windows():
            if win.is_skip_tasklist() or win.is_minimized() or win.get_name() == "felos-dock":
                continue
            if ws is not None and not win.is_on_workspace(ws):
                continue
            x, y, w, h = win.get_geometry()
            if x < dx + dw and x + w > dx and y < dy + dh and y + h > dy:
                return True
        return False

    def poll(self):
        want = bool(self.groups) and not self._covered()
        # hide only after the reason to hide has lasted 0.6 s (no flicker); show at once
        now = GLib.get_monotonic_time()
        if want:
            self._hide_since = None
        elif self.want_visible and self.groups:
            if getattr(self, "_hide_since", None) is None:
                self._hide_since = now
            if now - self._hide_since < 600_000:
                return True
        if want != self.want_visible:
            self.want_visible = want
            if want and not self.get_visible():
                self.show_all()
                self.relayout()
            self._animate()
        return True

    # ------------------------------------------------------------------ animation
    def _animate(self):
        if not self.anim_id:
            self.anim_id = GLib.timeout_add(16, self._tick)

    def _tick(self):
        moving = False
        for i, g in enumerate(self.groups):
            if self.hover < 0:
                g.target = 1.0
            elif i == self.hover:
                g.target = MAG
            elif abs(i - self.hover) == 1:
                g.target = NEIGH
            else:
                g.target = 1.0
            d = g.target - g.scale
            if abs(d) > 0.004:
                g.scale += d * 0.28
                moving = True
            else:
                g.scale = g.target
        goal = 1.0 if self.want_visible else 0.0
        d = goal - self.visible_frac
        if abs(d) > 0.01:
            self.visible_frac += d * 0.25
            moving = True
            self.relayout()
        else:
            self.visible_frac = goal
            if goal == 0.0 and self.get_visible():
                self.hide()
        if self.composited:
            self.set_opacity(max(0.0, min(1.0, self.visible_frac)))
        self.area.queue_draw()
        if not moving:
            self.anim_id = 0
            self._update_shape()
            return False
        return True

    # ------------------------------------------------------------------ drawing
    @staticmethod
    def _rounded(cr, x, y, w, h, r):
        r = min(r, h / 2, w / 2)
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
        cr.close_path()

    def on_draw(self, area, cr):
        import cairo
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        if not self.groups:
            return
        x, y, w, h = self.pill_rect()
        # soft shadow under the pill (inside our transparent margin)
        if self.composited:
            for i in range(4, 0, -1):
                self._rounded(cr, x - i + 1, y - i + 3, w + 2 * i - 2, h + 2 * i - 2, RADIUS + i)
                cr.set_source_rgba(0, 0, 0, 0.045)
                cr.fill()
        # frosted glass: blurred wallpaper behind the pill (no gradient)
        cr.save()
        self._rounded(cr, x + 1, y + 1, w - 2, h - 2, RADIUS)
        cr.clip()
        if self.glass_pb is not None:
            Gdk.cairo_set_source_pixbuf(cr, self.glass_pb, 0, HEADROOM)
            cr.paint()
            cr.set_source_rgba(*self.glass, 0.08)
            cr.paint()
        else:
            cr.set_source_rgba(*self.glass, self.alpha)
            cr.paint()
        # glass highlight: thin light line along the top inner edge
        self._rounded(cr, x + 1.5, y + 1.5, w - 3, h - 3, RADIUS - 1)
        cr.set_line_width(1.0)
        hl = cairo.LinearGradient(0, y, 0, y + h)
        hl.add_color_stop_rgba(0, 1, 1, 1, 0.12)
        hl.add_color_stop_rgba(0.35, 1, 1, 1, 0.0)
        cr.set_source(hl)
        cr.stroke()
        cr.restore()
        # accent outline
        self._rounded(cr, x + 0.75, y + 0.75, w - 1.5, h - 1.5, RADIUS)
        cr.set_line_width(1.3)
        cr.set_source_rgba(*self.accent, 0.60)
        cr.stroke()
        # icons
        active = self.wnck.get_active_window()
        sf = self.get_scale_factor()
        cx = x + SIDE
        for i, g in enumerate(self.groups):
            slot = SLOT * g.scale
            size = ICON * g.scale
            ix = cx + (slot - size) / 2
            lift = RISE * (g.scale - 1) / (MAG - 1) if MAG > 1 else 0
            iy = y + PAD + ICON - size - lift
            if g.icon is not None:
                pb = g.icon
                cr.save()
                cr.translate(ix, iy)
                k = size / (pb.get_width() / sf) / sf
                cr.scale(k, k)
                Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
                cr.get_source().set_filter(cairo.FILTER_GOOD)
                cr.paint()
                cr.restore()
            # indicators: one dot per window (max 3), accent when the app is active
            n = min(3, len(g.windows))
            is_active = active is not None and active in g.windows
            dot_y = y + h - 4.5
            for k_ in range(n):
                dx = cx + slot / 2 + (k_ - (n - 1) / 2) * 7
                if is_active and k_ == 0 and n == 1:
                    self._rounded(cr, dx - 7, dot_y - 1.5, 14, 3, 1.5)
                    cr.set_source_rgba(*self.accent, 1)
                    cr.fill()
                else:
                    cr.arc(dx, dot_y, 1.8, 0, 2 * math.pi)
                    cr.set_source_rgba(*(self.accent if is_active else self.fg), 0.95 if is_active else 0.55)
                    cr.fill()
            cx += slot

    # ------------------------------------------------------------------ input
    def _index_at(self, px):
        x, _, _, _ = self.pill_rect()
        cx = x + SIDE
        for i, g in enumerate(self.groups):
            slot = SLOT * g.scale
            if cx <= px < cx + slot:
                return i
            cx += slot
        return -1

    def on_motion(self, area, ev):
        idx = self._index_at(ev.x)
        if idx != self.hover:
            self.hover = idx
            self._animate()
        return False

    def on_leave(self, area, ev):
        self.hover = -1
        self._animate()
        return False

    def on_tooltip(self, area, x, y, kb, tip):
        i = self._index_at(x)
        if i < 0:
            return False
        g = self.groups[i]
        name = g.app.get_name() if g.app else (g.windows[0].get_class_group_name() or g.key)
        tip.set_text(name if len(g.windows) == 1 else f"{name} ({len(g.windows)} windows)")
        # anchor the tooltip on the whole slot so GTK puts it above the (magnified) icon
        px, _, _, _ = self.pill_rect()
        cx = px + SIDE + sum(SLOT * gg.scale for gg in self.groups[:i])
        rect = Gdk.Rectangle()
        rect.x, rect.y, rect.width, rect.height = int(cx), 0, int(SLOT * g.scale), WIN_H
        tip.set_tip_area(rect)
        return True

    def _cycle(self, g, ts, step=1):
        active = self.wnck.get_active_window()
        wins = g.windows
        if active in wins:
            nxt = wins[(wins.index(active) + step) % len(wins)]
        else:
            nxt = wins[0]
        ws = nxt.get_workspace()
        if ws is not None and ws != self.wnck.get_active_workspace():
            ws.activate(ts)
        nxt.activate(ts)

    def on_button(self, area, ev):
        i = self._index_at(ev.x)
        if i < 0:
            return False
        g = self.groups[i]
        ts = ev.time or Gtk.get_current_event_time()
        if ev.button == 1:
            active = self.wnck.get_active_window()
            if len(g.windows) == 1 and active in g.windows and not active.is_minimized():
                active.minimize()
            else:
                self._cycle(g, ts)
        elif ev.button == 2 and g.app:
            g.app.launch([], None)
        elif ev.button == 3:
            self._menu(g, ev)
        return True

    def on_scroll(self, area, ev):
        i = self._index_at(ev.x)
        if i < 0:
            return False
        step = 1 if ev.direction in (Gdk.ScrollDirection.DOWN, Gdk.ScrollDirection.RIGHT) else -1
        if ev.direction == Gdk.ScrollDirection.SMOOTH:
            step = 1 if ev.delta_y > 0 else -1
        self._cycle(self.groups[i], ev.time, step)
        return True

    def _menu(self, g, ev):
        menu = Gtk.Menu()
        for win in g.windows:
            it = Gtk.MenuItem(label=(win.get_name() or "?")[:60])
            it.connect("activate", lambda _i, w=win: w.activate(Gtk.get_current_event_time()))
            menu.append(it)
        menu.append(Gtk.SeparatorMenuItem())
        if g.app:
            new = Gtk.MenuItem(label="New window")
            new.connect("activate", lambda *_: g.app.launch([], None))
            menu.append(new)
        close = Gtk.MenuItem(label="Close" if len(g.windows) == 1 else "Close all")
        close.connect("activate", lambda *_: [w.close(Gtk.get_current_event_time()) for w in list(g.windows)])
        menu.append(close)
        menu.show_all()
        menu.attach_to_widget(self.area, None)
        menu.popup_at_pointer(ev)


def _other_instances():
    out = subprocess.run(["pgrep", "-f", "bin/felos-dock"], capture_output=True, text=True).stdout.split()
    return [int(p) for p in out if p.isdigit() and int(p) != os.getpid()]


def stop():
    for pid in _other_instances():
        try:
            os.kill(pid, 15)
        except OSError:
            pass


def start():
    """Start the dock detached (replacing a running one)."""
    subprocess.run(["setsid", "-f", "felos-dock", "--replace"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    if "--replace" in sys.argv:
        stop()
    elif _other_instances():
        return 0
    Dock()
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
