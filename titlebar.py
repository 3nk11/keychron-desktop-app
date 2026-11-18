"""Custom title bar for the pywebview WinForms window.

The window keeps its normal resizable frame (so edge resizing, Aero Snap,
the DWM shadow and min/max animations stay native); only the caption strip
is removed by answering WM_NCCALCSIZE, the way Windows Terminal does it.
A 32px owner-drawn panel then sits above the WebView in its place.

Also here: throttled live resize. The Keychron page runs ~8 layouts per
resize step, so while the user drags a window edge we only re-fit the
WebView every RESIZE_INTERVAL_MS instead of on every mouse move.

Everything that touches WinForms must run on the UI thread; `install()` is
called via form.Invoke().
"""

import ctypes
import logging
import re
import time
from ctypes import wintypes

import System.Windows.Forms as WinForms
from System.Drawing import Color, Font, GraphicsUnit, Icon, Rectangle, Size, SolidBrush, Pen
from System.Drawing.Drawing2D import GraphicsPath, SmoothingMode
from System.Reflection import BindingFlags

log = logging.getLogger("keychron_tray.titlebar")
user32 = ctypes.windll.user32
dwmapi = ctypes.windll.dwmapi

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
user32.SetWindowLongPtrW.restype = ctypes.c_void_p
user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
user32.CallWindowProcW.restype = LRESULT
user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SendMessageW.restype = LRESULT
user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.GetSystemMenu.restype = wintypes.HMENU
user32.CreatePopupMenu.restype = wintypes.HMENU
user32.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND, ctypes.c_void_p]
user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
user32.EnableMenuItem.argtypes = [wintypes.HMENU, wintypes.UINT, wintypes.UINT]
user32.DestroyMenu.argtypes = [wintypes.HMENU]

GWLP_WNDPROC = -4
WM_NCCALCSIZE = 0x0083
WM_NCLBUTTONDOWN = 0x00A1
WM_SYSCOMMAND = 0x0112
WM_SIZE = 0x0005
WM_ENTERSIZEMOVE = 0x0231
WM_EXITSIZEMOVE = 0x0232
HTCAPTION, HTTOP, HTTOPLEFT, HTTOPRIGHT = 2, 12, 13, 14
SC_SIZE, SC_MOVE, SC_MINIMIZE, SC_MAXIMIZE, SC_CLOSE, SC_RESTORE = 0xF000, 0xF010, 0xF020, 0xF030, 0xF060, 0xF120
SWP_FRAMECHANGED = 0x0020
SWP_NOMOVE, SWP_NOSIZE, SWP_NOZORDER, SWP_NOACTIVATE = 0x2, 0x1, 0x4, 0x10
MF_STRING, MF_SEPARATOR, MF_CHECKED, MF_GRAYED = 0x0, 0x800, 0x8, 0x1
MF_BYCOMMAND, MF_ENABLED = 0x0, 0x0
TPM_RETURNCMD, TPM_RIGHTBUTTON = 0x100, 0x2
SM_CYFRAME, SM_CXPADDEDBORDER = 33, 92

HEIGHT = 32
BUTTON_W = 46
RESIZE_EDGE = 5
RESIZE_INTERVAL_MS = 66

# Segoe MDL2 Assets glyphs (ship with Windows 10/11)
G_MIN, G_MAX, G_RESTORE, G_CLOSE = "\uE921", "\uE922", "\uE923", "\uE8BB"
G_PIN, G_UNPIN, G_PALETTE = "\uE718", "\uE77A", "\uE790"
CLOSE_RED = Color.FromArgb(232, 17, 35)

DEFAULT_PALETTE = {
    "bg": "rgb(17, 17, 17)",
    "fg": "rgba(255, 255, 255, 0.6)",
    "fg_strong": "rgb(255, 255, 255)",
    "hover": "rgba(255, 255, 255, 0.06)",
    "border": "rgba(255, 255, 255, 0.1)",
    "accent": "rgb(229, 95, 46)",
}


def _rgba(css: str):
    m = re.match(r"rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:[,\s/]+([\d.]+%?))?", css or "")
    if not m:
        return None
    r, g, b = (int(float(x)) for x in m.groups()[:3])
    a = m.group(4)
    a = 1.0 if a is None else (float(a[:-1]) / 100 if a.endswith("%") else float(a))
    return r, g, b, a


def _over(css: str, base: Color, fallback: str) -> Color:
    """CSS colour (possibly translucent) composited over `base`."""
    c = _rgba(css) or _rgba(fallback)
    r, g, b, a = c
    return Color.FromArgb(
        int(r * a + base.R * (1 - a)),
        int(g * a + base.G * (1 - a)),
        int(b * a + base.B * (1 - a)),
    )


def set_dark_menus(dark: bool) -> None:
    """Dark native popup menus (system menu, our menus, the tray menu).

    uxtheme ordinals 135/136 (SetPreferredAppMode / FlushMenuThemes) are
    undocumented but stable since Windows 10 1903; ignore failures."""
    try:
        ux = ctypes.windll.uxtheme
        ux[135](2 if dark else 3)  # ForceDark / ForceLight
        ux[136]()
    except Exception:
        pass


class TitleBar:
    def __init__(self, form, webview_control, title: str, icon_path: str, callbacks: dict):
        self.form = form
        self.web = webview_control
        self.hwnd = int(form.Handle.ToInt64())
        self.title = title
        self.cb = callbacks  # on_pin(bool), on_theme_menu(x, y), is_pinned()
        self.scale = float(getattr(form, "_scale", 1.0) or 1.0)
        self.h = int(HEIGHT * self.scale)
        self.bw = int(BUTTON_W * self.scale)
        self.hover = None
        self.pressed = None
        self.last_caption_down = 0.0
        self.sizing = False
        self.in_size_move = False
        self.palette = dict(DEFAULT_PALETTE)
        self._colors()

        self.font = Font("Segoe UI", 12.0 * self.scale, GraphicsUnit.Pixel)
        self.badge_font = Font("Segoe UI Semibold", 11.0 * self.scale, GraphicsUnit.Pixel)
        self.badges = {}  # key -> {text, tip, color (r, g, b), on_click}
        self.tip = WinForms.ToolTip()
        self._tip_for = None
        self.glyph_font = Font("Segoe MDL2 Assets", 10.0 * self.scale, GraphicsUnit.Pixel)
        self.icon = None
        self.set_icon(icon_path)

        p = WinForms.Panel()
        p.Height = self.h
        p.Dock = WinForms.DockStyle.Top
        # Panel.DoubleBuffered is protected; flip it via reflection to stop flicker
        prop = p.GetType().GetProperty("DoubleBuffered", BindingFlags.NonPublic | BindingFlags.Instance)
        prop.SetValue(p, True, None)
        p.Paint += self._on_paint
        p.MouseMove += self._on_mouse_move
        p.MouseLeave += self._on_mouse_leave
        p.MouseDown += self._on_mouse_down
        p.MouseUp += self._on_mouse_up
        p.Resize += lambda *_: p.Invalidate()
        self.panel = p
        form.Controls.Add(p)
        p.SendToBack()  # docked controls lay out back-to-front: bar first, WebView fills the rest
        self.web.BringToFront()

        self.timer = WinForms.Timer()
        self.timer.Interval = RESIZE_INTERVAL_MS
        self.timer.Tick += lambda *_: self._fit_web()

        self._install_hook()

    # ----- palette ----------------------------------------------------------
    def _colors(self):
        p = self.palette
        self.c_bg = _over(p.get("bg"), Color.Black, DEFAULT_PALETTE["bg"])
        self.c_fg = _over(p.get("fg"), self.c_bg, DEFAULT_PALETTE["fg"])
        self.c_fg_strong = _over(p.get("fg_strong"), self.c_bg, DEFAULT_PALETTE["fg_strong"])
        self.c_hover = _over(p.get("hover"), self.c_bg, DEFAULT_PALETTE["hover"])
        self.c_press = _over(p.get("hover"), self.c_hover, DEFAULT_PALETTE["hover"])
        self.c_border = _over(p.get("border"), self.c_bg, DEFAULT_PALETTE["border"])
        self.c_accent = _over(p.get("accent"), self.c_bg, DEFAULT_PALETTE["accent"])

    def set_icon(self, icon_path: str):
        icon_px = int(16 * self.scale)
        try:
            self.icon = Icon(icon_path, Size(icon_px, icon_px))
        except Exception:
            log.exception("title bar icon")
        if hasattr(self, "panel"):
            self.panel.Invalidate()

    def set_palette(self, palette: dict):
        self.palette = {**DEFAULT_PALETTE, **{k: v for k, v in palette.items() if v}}
        self._colors()
        self.form.BackColor = self.c_bg  # what shows while the WebView catches up on resize
        lum = 0.2126 * self.c_bg.R + 0.7152 * self.c_bg.G + 0.0722 * self.c_bg.B
        set_dark_menus(lum < 128)
        self.panel.Invalidate()

    # ----- badges: small labels after the title ("Offline", ...) -----------
    def set_badge(self, key, text, tip="", color=(232, 163, 61), on_click=None):
        """Show (or update) a label; text=None removes it. UI thread only."""
        if text is None:
            self.badges.pop(key, None)
        else:
            self.badges[key] = {"text": text, "tip": tip, "color": color, "on_click": on_click}
        self._tip_for = None
        self.panel.Invalidate()

    def _title_x(self):
        x = int(12 * self.scale)
        if self.icon is not None:
            x += self.icon.Width + int(8 * self.scale)
        return x

    def _badge_rects(self):
        x = self._title_x() + WinForms.TextRenderer.MeasureText(self.title, self.font).Width + int(6 * self.scale)
        bh = int(20 * self.scale)
        limit = self.panel.Width - self.bw * 5 - int(8 * self.scale)
        out = {}
        for key, b in self.badges.items():
            bw = WinForms.TextRenderer.MeasureText(b["text"], self.badge_font).Width + int(10 * self.scale)
            if x + bw > limit:
                break
            out[key] = Rectangle(x, (self.h - bh) // 2, bw, bh)
            x += bw + int(6 * self.scale)
        return out

    def _round(self, g, r, color):
        rad = int(5 * self.scale) * 2
        path = GraphicsPath()
        path.AddArc(r.X, r.Y, rad, rad, 180, 90)
        path.AddArc(r.Right - rad - 1, r.Y, rad, rad, 270, 90)
        path.AddArc(r.Right - rad - 1, r.Bottom - rad - 1, rad, rad, 0, 90)
        path.AddArc(r.X, r.Bottom - rad - 1, rad, rad, 90, 90)
        path.CloseFigure()
        g.SmoothingMode = SmoothingMode.AntiAlias
        g.FillPath(SolidBrush(color), path)
        g.SmoothingMode = getattr(SmoothingMode, "None")

    def _mix(self, rgb, a):
        c = self.c_bg
        return Color.FromArgb(*(int(v * a + base * (1 - a)) for v, base in zip(rgb, (c.R, c.G, c.B))))

    # ----- layout -----------------------------------------------------------
    def _buttons(self):
        """Right-to-left: close, max/restore, min, pin, theme."""
        w = self.panel.Width
        names = ["close", "max", "min", "pin", "theme"]
        return {n: Rectangle(w - self.bw * (i + 1), 0, self.bw, self.h) for i, n in enumerate(names)}

    def _hit(self, x, y):
        for name, r in self._buttons().items():
            if r.Contains(x, y):
                return name
        for key, r in self._badge_rects().items():
            if r.Contains(x, y) and self.badges[key]["on_click"]:
                return "badge:" + key
        return None

    def _badge_at(self, x, y):
        return next((k for k, r in self._badge_rects().items() if r.Contains(x, y)), None)

    def _zoomed(self):
        return bool(user32.IsZoomed(self.hwnd))

    def _top_edge(self, x, y):
        if self._zoomed() or y >= int(RESIZE_EDGE * self.scale):
            return None
        corner = int(12 * self.scale)
        if x < corner:
            return HTTOPLEFT
        if x > self.panel.Width - corner:
            return HTTOPRIGHT
        return HTTOP

    # ----- painting ---------------------------------------------------------
    def _on_paint(self, _sender, e):
        g = e.Graphics
        w, h = self.panel.Width, self.h
        g.Clear(self.c_bg)
        g.SmoothingMode = getattr(SmoothingMode, "None")

        x = int(12 * self.scale)
        if self.icon is not None:
            s = self.icon.Width
            g.DrawIcon(self.icon, Rectangle(x, (h - s) // 2, s, s))
        x = self._title_x()
        flags = (WinForms.TextFormatFlags.VerticalCenter | WinForms.TextFormatFlags.SingleLine
                 | WinForms.TextFormatFlags.EndEllipsis | WinForms.TextFormatFlags.NoPadding)
        title_w = max(0, w - x - self.bw * 5 - int(8 * self.scale))
        WinForms.TextRenderer.DrawText(g, self.title, self.font, Rectangle(x, 0, title_w, h), self.c_fg, flags)

        center_text = (WinForms.TextFormatFlags.HorizontalCenter | WinForms.TextFormatFlags.VerticalCenter
                       | WinForms.TextFormatFlags.SingleLine | WinForms.TextFormatFlags.NoPadding)
        for key, r in self._badge_rects().items():
            b = self.badges[key]
            active = self.hover == "badge:" + key or self.pressed == "badge:" + key
            self._round(g, r, self._mix(b["color"], 0.30 if active else 0.18))
            WinForms.TextRenderer.DrawText(g, b["text"], self.badge_font, r, self._mix(b["color"], 1.0), center_text)

        pinned = bool(self.cb["is_pinned"]())
        glyphs = {
            "close": G_CLOSE,
            "max": G_RESTORE if self._zoomed() else G_MAX,
            "min": G_MIN,
            "pin": G_UNPIN if pinned else G_PIN,
            "theme": G_PALETTE,
        }
        center = WinForms.TextFormatFlags.HorizontalCenter | WinForms.TextFormatFlags.VerticalCenter | WinForms.TextFormatFlags.SingleLine
        for name, r in self._buttons().items():
            fg = self.c_fg
            if name == "close" and name in (self.hover, self.pressed):
                g.FillRectangle(SolidBrush(CLOSE_RED if self.pressed != name else Color.FromArgb(241, 112, 122)), r)
                fg = Color.White
            elif name == self.pressed:
                g.FillRectangle(SolidBrush(self.c_press), r)
                fg = self.c_fg_strong
            elif name == self.hover:
                g.FillRectangle(SolidBrush(self.c_hover), r)
                fg = self.c_fg_strong
            if name == "pin" and pinned:
                fg = self.c_accent
            WinForms.TextRenderer.DrawText(g, glyphs[name], self.glyph_font, r, fg, center)

        g.DrawLine(Pen(self.c_border), 0, h - 1, w, h - 1)

    # ----- mouse ------------------------------------------------------------
    def _set_hover(self, name):
        if name != self.hover:
            self.hover = name
            self.panel.Invalidate()

    def _on_mouse_move(self, _sender, e):
        edge = self._top_edge(e.X, e.Y)
        cursors = {HTTOP: WinForms.Cursors.SizeNS, HTTOPLEFT: WinForms.Cursors.SizeNWSE, HTTOPRIGHT: WinForms.Cursors.SizeNESW}
        self.panel.Cursor = cursors.get(edge, WinForms.Cursors.Default)
        self._set_hover(None if edge else self._hit(e.X, e.Y))
        badge = None if edge else self._badge_at(e.X, e.Y)
        if badge != self._tip_for:
            self._tip_for = badge
            self.tip.SetToolTip(self.panel, self.badges[badge]["tip"] if badge else "")

    def _on_mouse_leave(self, *_):
        self._set_hover(None)

    def _screen_lparam(self):
        pt = WinForms.Cursor.Position
        return (pt.Y & 0xFFFF) << 16 | (pt.X & 0xFFFF)

    def _on_mouse_down(self, _sender, e):
        if self._hit(e.X, e.Y) != "theme" and self.cb.get("on_other_click"):
            self.cb["on_other_click"]()  # a click elsewhere on the bar closes the flyout
        if e.Button == WinForms.MouseButtons.Right:
            if self._hit(e.X, e.Y) is None:
                self.show_system_menu()
            return
        if e.Button != WinForms.MouseButtons.Left:
            return
        edge = self._top_edge(e.X, e.Y)
        if edge:
            user32.ReleaseCapture()
            user32.SendMessageW(self.hwnd, WM_NCLBUTTONDOWN, edge, self._screen_lparam())
            return
        hit = self._hit(e.X, e.Y)
        if hit:
            self.pressed = hit
            self.panel.Invalidate()
            return
        # caption: double-click toggles maximise, otherwise a native move
        # (Aero Snap, shake, drag-off-maximised all come with it)
        now = time.monotonic()
        if now - self.last_caption_down < user32.GetDoubleClickTime() / 1000:
            self.last_caption_down = 0.0
            self.toggle_maximize()
            return
        self.last_caption_down = now
        user32.ReleaseCapture()
        user32.SendMessageW(self.hwnd, WM_NCLBUTTONDOWN, HTCAPTION, self._screen_lparam())

    def _on_mouse_up(self, _sender, e):
        pressed, self.pressed = self.pressed, None
        self.panel.Invalidate()
        if not pressed or self._hit(e.X, e.Y) != pressed:
            return
        if pressed.startswith("badge:"):
            b = self.badges.get(pressed[6:])
            if b and b["on_click"]:
                b["on_click"]()
        elif pressed == "close":
            user32.PostMessageW(self.hwnd, WM_SYSCOMMAND, SC_CLOSE, 0)
        elif pressed == "max":
            self.toggle_maximize()
        elif pressed == "min":
            user32.PostMessageW(self.hwnd, WM_SYSCOMMAND, SC_MINIMIZE, 0)
        elif pressed == "pin":
            self.cb["on_pin"](not self.cb["is_pinned"]())
            self.panel.Invalidate()
        elif pressed == "theme":
            # the flyout is drawn in the page, right-aligned under this button
            r = self._buttons()["theme"]
            self.cb["on_theme_menu"](self.panel.Width - r.Right)

    def toggle_maximize(self):
        user32.PostMessageW(self.hwnd, WM_SYSCOMMAND, SC_RESTORE if self._zoomed() else SC_MAXIMIZE, 0)

    def show_system_menu(self):
        menu = user32.GetSystemMenu(self.hwnd, False)
        zoomed = self._zoomed()
        for cmd, enabled in ((SC_RESTORE, zoomed), (SC_MOVE, not zoomed), (SC_SIZE, not zoomed),
                             (SC_MAXIMIZE, not zoomed), (SC_MINIMIZE, True), (SC_CLOSE, True)):
            user32.EnableMenuItem(menu, cmd, MF_BYCOMMAND | (MF_ENABLED if enabled else MF_GRAYED))
        pt = WinForms.Cursor.Position
        cmd = user32.TrackPopupMenu(menu, TPM_RETURNCMD | TPM_RIGHTBUTTON, pt.X, pt.Y, 0, self.hwnd, None)
        if cmd:
            user32.PostMessageW(self.hwnd, WM_SYSCOMMAND, cmd, 0)

    # ----- frame + resize throttling -----------------------------------------
    def _fit_web(self):
        cs = self.form.ClientSize
        target = Rectangle(0, self.h, cs.Width, max(0, cs.Height - self.h))
        if self.web.Bounds != target:
            self.web.Bounds = target

    def _install_hook(self):
        self._proc = WNDPROC(self._wndproc)  # keep a reference: Windows holds a raw pointer
        self._prev = user32.SetWindowLongPtrW(self.hwnd, GWLP_WNDPROC, ctypes.cast(self._proc, ctypes.c_void_p))
        user32.SetWindowPos(self.hwnd, 0, 0, 0, 0, 0,
                            SWP_FRAMECHANGED | SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE)

    def _frame_pad(self):
        dpi = user32.GetDpiForWindow(self.hwnd) or 96
        return (user32.GetSystemMetricsForDpi(SM_CYFRAME, dpi)
                + user32.GetSystemMetricsForDpi(SM_CXPADDEDBORDER, dpi))

    def _wndproc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_NCCALCSIZE and wparam:
                # Let Windows compute the normal frame, then take back the
                # caption: keep the side/bottom resize borders, drop the top.
                rect = ctypes.cast(lparam, ctypes.POINTER(wintypes.RECT)).contents
                top = rect.top
                res = user32.CallWindowProcW(self._prev, hwnd, msg, wparam, lparam)
                # a maximised window hangs its frame off-screen; don't let the
                # bar go with it
                rect.top = top + (self._frame_pad() if user32.IsZoomed(hwnd) else 0)
                return res
            if msg == WM_ENTERSIZEMOVE:
                self.in_size_move = True
            elif msg == WM_SIZE and self.in_size_move and not self.sizing:
                # first size step of an edge drag (a plain move never sends
                # WM_SIZE): stop the WebView following every step. Done before
                # WinForms sees this WM_SIZE, so even this step is skipped.
                self.sizing = True
                self.web.Dock = getattr(WinForms.DockStyle, "None")
                self.timer.Start()
            elif msg == WM_EXITSIZEMOVE:
                self.in_size_move = False
                if self.sizing:
                    self.sizing = False
                    self.timer.Stop()
                    self.web.Dock = WinForms.DockStyle.Fill
                    self.panel.Invalidate()
        except Exception:
            log.exception("wndproc %#x", msg)
        res = user32.CallWindowProcW(self._prev, hwnd, msg, wparam, lparam)
        if msg == WM_SIZE:  # max/restore glyph may have changed
            try:
                self.panel.Invalidate()
            except Exception:
                pass
        return res


def install(form, title, icon_path, callbacks):
    return TitleBar(form, form.browser.webview, title, icon_path, callbacks)
