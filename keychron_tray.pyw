"""Keychron Launcher as a Windows tray app.

Wraps https://launcher.keychron.com in a WebView2 window (via pywebview) that
lives in the system tray. Closing the window hides it; Quit from the tray menu
exits. WebView2 supports WebHID and WebUSB, so the launcher talks to the
keyboard (and flashes firmware) exactly as it does in Chrome/Edge.

    KeychronLauncher.exe            # open window + tray icon
    KeychronLauncher.exe --hidden   # start in the tray only
    KeychronLauncher.exe --debug    # with DevTools / right-click menu

Running it a second time just brings the existing window forward.
"""

import ctypes
import json
import logging
import os
import re
import sys
import threading
import webbrowser
import winreg
from pathlib import Path
from urllib.parse import urlparse

import pystray
import webview
import win32api
import win32con
import win32event
import win32gui
import winerror
import icons
import offline
from version import APP_VERSION
from themes import BOOTSTRAP_JS, EDITOR_FONTS, Themes, editor_params, set_theme_js, swatch

APP_NAME = "Keychron Launcher"
URL = "https://launcher.keychron.com/"
# Pages allowed to load inside the window; anything else opens in the browser.
ALLOWED_HOSTS = ("keychron.com",)

FROZEN = getattr(sys, "frozen", False)
HERE = Path(sys.executable).parent if FROZEN else Path(__file__).resolve().parent
RESOURCES = Path(getattr(sys, "_MEIPASS", HERE))
ICON_PATH = RESOURCES / "assets" / "keychron.ico"

# Persistent WebView2 profile + our own settings. Keeps the launcher's settings
# (and HID permissions, for devices that report a serial number).
DATA_DIR = Path(os.environ["LOCALAPPDATA"]) / "KeychronTray"
SETTINGS_PATH = DATA_DIR / "settings.json"
THEMES_DIR = DATA_DIR / "themes"
BUILTIN_THEMES = RESOURCES / "assets" / "themes"
LAYOUTS_DIR = DATA_DIR / "layouts"
BUILTIN_LAYOUTS = RESOURCES / "assets" / "layouts"
APP_FEEL_CSS_PATH = RESOURCES / "assets" / "app-feel.css"
FLYOUT_JS_PATH = RESOURCES / "assets" / "flyout.js"
# the window/taskbar icon, re-rendered in the active theme's colours
THEMED_ICON_PATH = DATA_DIR / "icon.ico"
OFFLINE_DIR = DATA_DIR / "offline"  # saved copies of Keychron's launcher (offline.py)
# colour tokens every theme relies on; if Keychron renames them, themes can't apply
THEME_TOKENS = ["--bg_1", "--card_1", "--brand_1", "--text_4"]
# WebView2 navigation errors that mean "no internet"
NETWORK_ERRORS = {"ServerUnreachable", "Timeout", "ConnectionAborted", "ConnectionReset",
                  "Disconnected", "CannotConnect", "HostNameNotResolved"}
AMBER, GREEN, GREY = (232, 163, 61), (76, 194, 120), (160, 160, 160)

# Keychron scales its whole UI with the window width (rem = width / 120), like
# a mobile web page. A fixed size behaves like a desktop app: a bigger window
# shows more, not bigger.
UI_SIZES = [
    ("auto", "Scale with window (Keychron)", None),
    ("small", "Small", 11),
    ("medium", "Medium", 12),
    ("large", "Large", 13.5),
    ("xlarge", "Extra large", 15),
]
# Keychron's pages are laid out for a fixed width in rem (the widest, HE Mode,
# needs ~114rem with Keychron's sidebar), so at a fixed size a small window
# cuts content off. The chosen size is therefore a maximum: below the width it
# needs, the UI shrinks to fit, down to Keychron's own minimum of 10px, and
# the window can't be made narrower than that (see App.update_min_size).
# Layouts declare their needs as --kt-fit-fixed (px beside the content, e.g.
# a sidebar) and --kt-fit-rem (content width in rem).
MIN_REM_PX = 10
# Keychron hides the keyboard map ("the browser window is too small") when
# the page is under 1250 CSS px wide (document.body.offsetWidth - 250 < 1000),
# in plain px, whatever the UI size
KEYCHRON_MIN_PAGE_PX = 1250
FIT_DEFAULT = (0.0, 114.0)  # Keychron's layout: everything is in rem


def fit_css(px: float) -> str:
    return (
        f"html {{ font-size: clamp({MIN_REM_PX}px, calc((100vw - var(--kt-fit-fixed, {FIT_DEFAULT[0]:g}px))"
        f" / var(--kt-fit-rem, {FIT_DEFAULT[1]:g})), {px}px) !important; }}  /* UI size, shrinks to fit */\n"
        "html, body { min-width: 0 !important; }  /* Keychron's 1000px; the window minimum covers it */"
    )


def layout_requires(layout_css: str):
    """Selectors a layout needs, from its `/* @requires: .a, .b */` line."""
    m = re.search(r"@requires:\s*([^*]+)\*/", layout_css or "")
    return [x.strip() for x in m.group(1).split(",") if x.strip()][:20] if m else []


def fit_needs(layout_css: str):
    """(fixed px, content rem) declared by a layout."""
    fixed = re.search(r"--kt-fit-fixed\s*:\s*([\d.]+)px", layout_css or "")
    rem = re.search(r"--kt-fit-rem\s*:\s*([\d.]+)", layout_css or "")
    return (float(fixed.group(1)) if fixed else FIT_DEFAULT[0], float(rem.group(1)) if rem else FIT_DEFAULT[1])


SIZE_SHORT = {"auto": "Auto", "small": "S", "medium": "M", "large": "L", "xlarge": "XL"}
# thumbnails the flyout draws for the built-in layouts (others get a generic one)
LAYOUT_PICS = {"native": "native", "compact-rail": "compact-rail", "top-tabs": "top-tabs"}
DEFAULTS = {"app_feel": True, "ui_size": "medium", "layout": None, "theme": None}


class Entry:
    """One tray-menu entry (the title bar uses the flyout instead).
    children=list makes a submenu; checked=None means the entry isn't a
    choice."""

    def __init__(self, label, action=None, checked=None, children=None, radio=True):
        self.label, self.action, self.checked = label, action, checked
        self.children, self.radio = children, radio


LOG_PATH = DATA_DIR / "app.log"

log = logging.getLogger("keychron_tray")

MUTEX_NAME = "Local\\KeychronTray.SingleInstance"
SHOW_EVENT_NAME = "Local\\KeychronTray.Show"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "KeychronTray"


# --- icon ------------------------------------------------------------------
def ensure_ico() -> None:
    """The exe's own icon (Keychron's default colours); see icons.py."""
    if not FROZEN and not ICON_PATH.exists():
        icons.save_ico(ICON_PATH)


# --- settings ----------------------------------------------------------------
def load_settings() -> dict:
    try:
        return json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_settings(settings: dict) -> None:
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        tmp = SETTINGS_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(settings, indent=2), encoding="utf-8")
        os.replace(tmp, SETTINGS_PATH)
    except OSError:
        log.exception("save_settings")


# --- start with Windows ------------------------------------------------------
def autostart_command() -> str:
    if FROZEN:
        return f'"{sys.executable}" --hidden'
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    return f'"{pythonw}" "{Path(__file__).resolve()}" --hidden'


def autostart_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, RUN_VALUE)
            return True
    except OSError:
        return False


def set_autostart(enabled: bool) -> None:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if enabled:
            winreg.SetValueEx(k, RUN_VALUE, 0, winreg.REG_SZ, autostart_command())
        else:
            try:
                winreg.DeleteValue(k, RUN_VALUE)
            except FileNotFoundError:
                pass


def is_allowed_url(url: str) -> bool:
    try:
        u = urlparse(url)
    except ValueError:
        return False
    if u.scheme in ("about", "data", "blob"):
        return True
    host = (u.hostname or "").lower()
    return u.scheme == "https" and any(host == h or host.endswith("." + h) for h in ALLOWED_HOSTS)


class JsApi:
    """What the page may call (window.pywebview.api.*). Deliberately tiny."""

    def __init__(self, app):
        self._app = app

    def palette(self, colors):
        self._app.on_palette(colors)

    def zoom(self, ratio):
        """The page's device pixel ratio changed (DPI or Ctrl+wheel zoom)."""
        if isinstance(ratio, (int, float)) and not isinstance(ratio, bool) and 0.2 <= ratio <= 6:
            self._app.page_ratio = float(ratio)
            self._app.update_min_size()

    def appearance(self, key, value):
        """A choice in the Appearance flyout. Validated: the page is remote."""
        self._app.set_appearance(key, value)

    def open_folder(self, kind):
        store = {"themes": self._app.themes, "layouts": self._app.layouts}.get(kind)
        if store:
            store.open_folder()

    def save_theme(self, name, params, css, file=None):
        """From the theme editor. Returns the theme's file name, or None."""
        return self._app.save_theme(name, params, css, file)

    def delete_theme(self, file):
        return self._app.delete_theme(file)

    def page_check(self, info):
        """The page's health report after it renders (see KT.check)."""
        if isinstance(info, dict):
            self._app.on_page_check(info)

    def keychron_version(self, snapshot_id):
        """Which saved Keychron version to use: an id, or None for the latest."""
        self._app.set_keychron_pin(snapshot_id)


class App:
    def __init__(self, start_hidden: bool):
        self.settings = load_settings()
        self.start_hidden = start_hidden
        self.quitting = False
        self.visible = False
        self.minimized = False
        self.hwnd = None
        self.pending_maximize = False
        self._save_timer = None
        self.titlebar = None
        self.page_ratio = None  # device px per CSS px, reported by the page
        self.offline_mode = False  # serving Keychron's launcher from the saved copy
        self.layout_paused = None  # a layout turned off this session (page changed)
        self.page_version = None  # Keychron's version, as the page shows it
        self._saved_id = None  # the copy of the live page saved this session
        self._server_trouble = False  # keychron.com failing for runtime data
        self._wanted = set()  # files the page fetched online, to save once they arrive
        self.copy = offline.OfflineCopy(OFFLINE_DIR, log, get_pinned=lambda: self.settings.get("keychron_pin"),
                                        on_new_version=self.on_keychron_updated)
        self.copy.on_crawled = self.on_copy_saved
        self.stop = threading.Event()
        self.themes = Themes(THEMES_DIR, BUILTIN_THEMES, log)
        self.layouts = Themes(LAYOUTS_DIR, BUILTIN_LAYOUTS, log)
        for store in (self.themes, self.layouts):
            store.sync_builtin()
        self._listings = (self.themes.list(), self.layouts.list())
        self.app_feel_css = self._read_asset(APP_FEEL_CSS_PATH)
        self.flyout_js = self._read_asset(FLYOUT_JS_PATH)

        # last theme's icon colours, so the icon is right from the first frame
        self.icon_colors = self._saved_icon_colors()
        try:
            icons.save_ico(THEMED_ICON_PATH, self.icon_colors)
            window_icon = THEMED_ICON_PATH
        except OSError:
            log.exception("themed icon")
            window_icon = ICON_PATH
        self.window_icon = str(window_icon)

        self.window = webview.create_window(
            APP_NAME,
            # a blank page first: the launcher is opened in _setup_core once
            # the offline handlers are attached, so even a failed first load
            # (no internet) is seen and served from the saved copy
            html="<html><body style='background:#111111'></body></html>",
            width=1400,
            height=900,
            min_size=(900, 600),
            hidden=True,  # placement is restored first, then shown in on_started
            background_color="#111111",  # Keychron's --bg_1
            zoomable=True,  # Ctrl + wheel / Ctrl +/- / Ctrl 0
            shadow=False,  # pywebview's shadow extends the frame into the client
                           # area, which fights the custom title bar; the
                           # resizable frame has a DWM shadow anyway
            on_top=bool(self.settings.get("pinned")),
            js_api=JsApi(self),
        )
        ev = self.window.events
        ev.closing += self.on_closing
        ev.minimized += lambda: setattr(self, "minimized", True)
        ev.restored += lambda: setattr(self, "minimized", False)
        ev.maximized += lambda: setattr(self, "minimized", False)
        ev.moved += lambda *_: self.schedule_save()
        ev.resized += lambda *_: self.schedule_save()
        ev.loaded += self.apply_theme

        self.tray = pystray.Icon(
            "keychron_tray",
            icons.render(64, self.icon_colors),
            f"{APP_NAME} {APP_VERSION}",
            menu=pystray.Menu(self.tray_menu_items),  # rebuilt on update_menu()
        )

    @staticmethod
    def _read_asset(path: Path) -> str:
        try:
            return path.read_text(encoding="utf-8")
        except OSError:
            log.exception("asset %s", path.name)
            return ""

    def _saved_icon_colors(self):
        try:
            return {k: tuple(int(x) for x in self.settings["icon_colors"][k]) for k in ("bg", "fg", "accent")}
        except (KeyError, TypeError, ValueError):
            return dict(icons.DEFAULT_COLORS)

    # native WebView2 bits -------------------------------------------------
    def on_started(self):
        """pywebview's start() callback; runs in a thread as the GUI comes up."""
        self.window.events.before_show.wait(30)  # set right after the form exists
        form = self.window.native
        self.hwnd = int(form.Handle.ToInt64())
        self.restore_placement()
        form.browser.webview.NavigationStarting += self.on_navigation_starting
        from System import Action

        form.Invoke(Action(self.setup_ui_thread))
        for store, key in ((self.themes, "theme"), (self.layouts, "layout")):
            threading.Thread(
                target=store.watch,
                args=((lambda k=key: self.opt(k)), self.on_style_file_changed, self.stop),
                daemon=True,
            ).start()
        if not self.start_hidden:
            self.show()

    def setup_ui_thread(self):
        """WinForms / WebView2 work that must happen on the UI thread."""
        form = self.window.native
        try:
            import titlebar

            self.titlebar = titlebar.install(
                form,
                APP_NAME,
                self.window_icon,
                {
                    "is_pinned": lambda: bool(self.settings.get("pinned")),
                    "on_pin": self.set_pinned,
                    "on_theme_menu": self.toggle_flyout,
                    "on_other_click": self.close_flyout,
                },
            )
        except Exception:
            log.exception("titlebar")
        # the flyout closes when the window loses focus (Alt+Tab, another app)
        form.Deactivate += lambda *_: self.close_flyout()
        self.update_min_size()
        try:
            form.DpiChanged += lambda *_: self.update_min_size()
        except Exception:
            log.exception("min size hooks")
        web = form.browser.webview
        web.NavigationCompleted += self.on_navigation_completed
        if web.CoreWebView2 is not None:
            self._setup_core(web.CoreWebView2)
        else:
            def ready(sender, args):
                if args.IsSuccess:
                    self._setup_core(sender.CoreWebView2)
            web.CoreWebView2InitializationCompleted += ready
        self.update_pin_badge()

    def _setup_core(self, core):
        try:
            # the theme bootstrap, in every document before it renders
            core.AddScriptToExecuteOnDocumentCreatedAsync(BOOTSTRAP_JS)
        except Exception:
            log.exception("bootstrap")
        try:
            from Microsoft.Web.WebView2.Core import CoreWebView2WebResourceContext as Ctx

            self._doc_context = Ctx.Document
            core.AddWebResourceRequestedFilter(offline.ORIGIN + "*", Ctx.All)
            core.WebResourceRequested += self.on_resource_requested
            core.WebResourceResponseReceived += self.on_resource_received
        except Exception:
            log.exception("offline hooks")
        # Check the connection before the first load: offline, WebView2 may
        # still show a stale launcher from its browser cache, which half works
        # (no keyboard data); the saved copy is complete.
        def first_load():
            up = offline.internet_up(2.5)

            def go():
                if not up and self.copy.has_copy():
                    self.offline_mode = True
                    self.set_offline_badge()
                    threading.Thread(target=self._watch_network, daemon=True).start()
                    log.info("starting offline, from the saved copy")
                core.Navigate(URL)
            self.on_ui(go)
        threading.Thread(target=first_load, daemon=True).start()

    # offline copy / Keychron versions ----------------------------------------
    def pinned_snapshot(self):
        sid = self.settings.get("keychron_pin")
        return sid if sid and self.copy.index_path(sid) else None

    def _response(self, core, path=None, ctype=None, status=200, body=None):
        from System import Array, Byte
        from System.IO import File, MemoryStream

        if path is None and body is None:
            return core.Environment.CreateWebResourceResponse(None, status, "Not available", "")
        data = File.ReadAllBytes(str(path)) if body is None else Array[Byte](body)
        return core.Environment.CreateWebResourceResponse(
            MemoryStream(data), 200, "OK", f"Content-Type: {ctype or 'application/octet-stream'}\r\nCache-Control: no-store")

    def _fetch_with_fallback(self, core, args, deferral, key):
        """Worker thread: a runtime data file (offline.FALLBACK) from
        keychron.com, or from the saved copy if that fails. The page waits on
        the deferral meanwhile. No other server is ever asked."""
        result, source, first_status = None, None, None
        try:
            status, body, ctype = offline.fetch(offline.ORIGIN, key)
        except OSError as e:
            status, body, ctype = None, b"", str(e)
        first_status = status
        if status == 200:
            result, source = (body, ctype), offline.ORIGIN
        else:
            log.warning("fallback: %s%s answered %s", offline.ORIGIN, key.lstrip("/"), status or ctype)
        if result is None:
            hit = self.copy.lookup(key)
            if hit:
                result, source = (hit[0].read_bytes(), hit[1]), "saved copy"
        if result and source != "saved copy":
            self.copy.put(key, *result)
        if source and source != offline.ORIGIN:
            log.warning("fallback: %s served from %s", key, source)

        def respond():
            try:
                if result:
                    args.Response = self._response(core, body=result[0], ctype=result[1])
                else:  # not saved either: let the page see keychron.com's error
                    args.Response = self._response(core, status=first_status or 502)
                self.set_server_badge(source not in (None, offline.ORIGIN))
            except Exception:
                log.exception("fallback respond")
            finally:
                deferral.Complete()
        self.on_ui(respond)

    def set_server_badge(self, on):
        if not self.titlebar or on == self._server_trouble:
            return
        self._server_trouble = on
        if on:
            self.titlebar.set_badge(
                "server", "Keychron server issue",
                "Some of the launcher's data isn't loading from launcher.keychron.com,\n"
                "so the app is using its saved copy instead. Keyboards you've connected\n"
                "before work as usual; a model never connected online can't be set up\n"
                "until Keychron's server is back.", AMBER)
        else:
            self.titlebar.set_badge("server", None)

    def on_resource_requested(self, core, args):
        """Every request to launcher.keychron.com (UI thread). Online, files
        that can't change come from the saved copy and the rest from the
        network; offline, everything comes from the copy. A kept (pinned)
        Keychron version always gets its own index.html."""
        try:
            key = offline.key_for(str(args.Request.Uri))
            if key is None:
                return
            if str(args.Request.Method).upper() != "GET":
                if self.offline_mode:
                    args.Response = self._response(core, status=503)
                return
            if args.ResourceContext == self._doc_context:
                pin = self.pinned_snapshot()
                path = self.copy.index_path(pin) if pin else (self.copy.index_path() if self.offline_mode else None)
                if path:
                    args.Response = self._response(core, path, "text/html; charset=utf-8")
                return
            hit = self.copy.lookup(key)
            if hit and (self.offline_mode or offline.is_hashed(key)):
                args.Response = self._response(core, *hit)
            elif self.offline_mode:
                args.Response = self._response(core, status=404)
            elif offline.FALLBACK.match(key) and not offline.SKIP.match(key):
                # fetched by the app, so a keychron.com failure can fall back
                deferral = args.GetDeferral()
                threading.Thread(target=self._fetch_with_fallback, args=(core, args, deferral, key),
                                 daemon=True).start()
            else:
                self._wanted.add(key)
        except Exception:
            log.exception("resource request")

    def on_resource_received(self, _core, args):
        try:
            key = offline.key_for(str(args.Request.Uri))
            if key in self._wanted:
                self._wanted.discard(key)
                if args.Response.StatusCode == 200:
                    self.copy.want(key)  # e.g. the connected keyboard's definition
        except Exception:
            log.exception("resource received")

    def on_navigation_completed(self, sender, args):
        try:
            if offline.key_for(str(sender.Source)) is None:
                return
            if args.IsSuccess:
                if not self.offline_mode:
                    self.copy.refresh()  # keep the saved copy current
                return
            if self.offline_mode:
                return
            status = str(args.WebErrorStatus)
            if status in NETWORK_ERRORS:
                self.go_offline()
            else:  # unclear error: ask the network
                def probe():
                    if not offline.internet_up():
                        self.on_ui(self.go_offline)
                threading.Thread(target=probe, daemon=True).start()
        except Exception:
            log.exception("navigation completed")

    def on_ui(self, fn):
        from System import Action

        def run():
            try:
                fn()
            except Exception:
                log.exception("ui call")
        self.window.native.BeginInvoke(Action(run))

    def reload_page(self):
        self.on_ui(lambda: self.window.native.browser.webview.CoreWebView2.Navigate(URL))

    def go_offline(self):
        """No internet: switch to the saved copy (UI thread)."""
        if self.offline_mode:
            return
        has = self.copy.has_copy()
        log.info("offline mode (saved copy: %s)", has)
        self.offline_mode = True
        self.set_offline_badge()
        if has:
            self.reload_page()
        threading.Thread(target=self._watch_network, daemon=True).start()

    def set_offline_badge(self, back_online=False, still=False):
        if not self.titlebar:
            return
        snap = self.copy.snapshot()
        if back_online:
            self.titlebar.set_badge("offline", "Back online \u00b7 reload",
                                    "The internet is back. Click to load the online launcher\n"
                                    "(you'll need to click Connect again).", GREEN, self.try_online)
        elif snap:
            self.titlebar.set_badge(
                "offline", "Offline \u00b7 still no internet" if still else "Offline",
                f"No internet: this is the saved copy of Keychron's launcher"
                f" ({self.snapshot_label(snap)}, saved {self._date(snap.get('saved') or snap['t'], True)}).\n"
                "Everything that talks to the keyboard works. Firmware updates need internet.\n"
                "Click to try going online.", AMBER, self.try_online)
        else:
            self.titlebar.set_badge("offline", "Offline", "No internet, and no saved copy yet: the launcher is\n"
                                    "saved the first time it loads online. Click to retry.", AMBER, self.try_online)

    def try_online(self):
        def check():
            if offline.internet_up():
                self.offline_mode = False
                self.on_ui(lambda: self.titlebar.set_badge("offline", None))
                self.reload_page()
            else:
                self.on_ui(lambda: self.set_offline_badge(still=True))
                threading.Timer(3, lambda: self.offline_mode and self.on_ui(self.set_offline_badge)).start()
        threading.Thread(target=check, daemon=True).start()

    def _watch_network(self):
        while self.offline_mode and not self.stop.wait(15):
            if offline.internet_up():
                if self.offline_mode:
                    if not self.copy.has_copy():  # nothing to lose: just reload
                        self.try_online()
                    else:
                        self.on_ui(lambda: self.set_offline_badge(back_online=True))
                return

    @staticmethod
    def _date(t, with_time=False):
        import time as _t

        lt = _t.localtime(t)
        return _t.strftime("%d %b, %H:%M" if with_time else "%d %b", lt).lstrip("0")

    def snapshot_label(self, snap):
        return f"Keychron {snap['version']}" if snap.get("version") else f"Keychron version of {self._date(snap['t'])}"

    def set_keychron_pin(self, sid):
        if sid is not None and not (isinstance(sid, str) and self.copy.index_path(sid)):
            return
        if sid == self.settings.get("keychron_pin"):
            return
        self.settings["keychron_pin"] = sid
        save_settings(self.settings)
        self.update_pin_badge()
        self.close_flyout(hard=True)
        self.reload_page()

    def update_pin_badge(self):
        if not self.titlebar:
            return
        pin = self.pinned_snapshot()
        if not pin:
            self.on_ui(lambda: self.titlebar.set_badge("pinned", None))
            return
        snap, latest = self.copy.snapshot(pin), self.copy.snapshot()
        newer = latest and latest["id"] != pin
        text = snap.get("version") and f"Keychron {snap['version']}" or "Older Keychron"
        tip = (f"You're keeping {self.snapshot_label(snap)} instead of Keychron's latest"
               + (f" ({self.snapshot_label(latest).replace('Keychron ', '')})" if newer else "")
               + ".\nClick to change it.")
        self.on_ui(lambda: self.titlebar.set_badge("pinned", text, tip, GREY, self.open_flyout))

    def on_copy_saved(self, snap):
        """The saved copy was refreshed (worker thread)."""
        if not self.offline_mode and not self.pinned_snapshot():
            self._saved_id = snap["id"]
            if self.page_version and not snap.get("version"):
                self.copy.set_version(snap["id"], self.page_version)
        self.update_flyout()

    def on_keychron_updated(self, new, prev):
        log.info("Keychron published a new version (%s -> %s)", prev.get("version"), new["id"])
        self.tray.notify("Keychron updated their launcher. If something looks wrong, you can go back to "
                         "the previous version: palette button > Keychron version.", APP_NAME)

    def on_page_check(self, info):
        """After each load: Keychron's version, and whether the active layout
        and theme still fit Keychron's page."""
        v = info.get("version")
        if isinstance(v, str) and re.fullmatch(r"\d+(\.\d+){1,3}", v):
            self.page_version = v
            if self.pinned_snapshot():
                sid = self.pinned_snapshot()
            elif self.offline_mode:
                sid = (self.copy.snapshot() or {}).get("id")
            else:  # live page: the copy saved this session (if done yet; else on_copy_saved)
                sid = self._saved_id
            if sid:
                self.copy.set_version(sid, v)
                self.update_pin_badge()
        missing = [str(x)[:80] for x in (info.get("missing") or [])][:10]
        layout = info.get("layout")
        if layout and layout == self.opt("layout") and missing and self.layout_paused != layout:
            log.warning("layout %s turned off: the page has no %s", layout, missing)
            self.layout_paused = layout
            self.apply_theme()
            self.update_min_size()
            name = dict(self.layouts.list()).get(layout, layout)
            self.on_ui(lambda: self.titlebar and self.titlebar.set_badge(
                "layout", "Layout off",
                f"Keychron changed their page, so the {name} layout was turned off to\n"
                f"keep things usable (missing: {', '.join(missing[:3])}).\n"
                "Keychron's own layout is shown. Pick a layout again to retry,\n"
                "or go back to an older Keychron version. Click for options.", AMBER, self.open_flyout))
        tokens = info.get("tokens") or []
        if tokens and self.opt("theme"):
            log.warning("theme tokens missing: %s", tokens)
            self.on_ui(lambda: self.titlebar and self.titlebar.set_badge(
                "theme", "Theme off",
                "Keychron renamed the colour settings themes use, so the theme can't\n"
                "recolour the page. Going back to an older Keychron version fixes it.", AMBER, self.open_flyout))

    def open_flyout(self):
        tb = self.titlebar
        if tb:
            self.toggle_flyout(tb.panel.Width - tb._buttons()["theme"].Right)

    def keychron_state(self):
        snaps = self.copy.snapshots()
        latest = snaps[0]["id"] if snaps else None
        return {
            "pin": self.pinned_snapshot(),
            "offline": self.offline_mode,
            "saved": self._date(snaps[0].get("saved") or snaps[0]["t"], True) if snaps else None,
            "versions": [{"id": x["id"], "label": x.get("version") or "", "date": self._date(x["t"]),
                          "latest": x["id"] == latest} for x in snaps],
        }

    # appearance: theme + layout + UI size + app feel -----------------------
    def opt(self, key):
        return self.settings.get(key, DEFAULTS.get(key))

    def page_css(self) -> str:
        """Everything injected into the page, in cascade order."""
        parts = []
        if self.opt("app_feel"):
            parts.append(self.app_feel_css)
        parts.append(self.active_layout_css())
        px = {k: v for k, _, v in UI_SIZES}.get(self.opt("ui_size"))
        if px:
            parts.append(fit_css(px))
        parts.append(self.themes.read(self.opt("theme")))
        return "\n\n".join(p for p in parts if p)

    def active_layout_css(self):
        layout = self.opt("layout")
        return "" if not layout or layout == self.layout_paused else self.layouts.read(layout)

    def apply_theme(self, *_):
        layout = self.opt("layout") if self.opt("layout") != self.layout_paused else None
        spec = {"layout": layout, "selectors": layout_requires(self.active_layout_css()),
                "tokens": THEME_TOKENS if self.opt("theme") else []}
        self.run_js_async(set_theme_js(self.page_css())
                          + f"\n;window.__kt && __kt.check && __kt.check({json.dumps(spec)});")

    def run_js_async(self, js: str):
        """Fire-and-forget script; safe from any thread, including the UI thread.

        Don't use pywebview's evaluate_js()/run_js() for this: they block until
        the result comes back, and the result is delivered on the UI thread, so
        calling them from the UI thread (e.g. the title-bar theme menu) hangs
        the window forever."""
        try:
            from System import Action

            form = self.window.native

            def run():
                core = form.browser.webview.CoreWebView2
                if core is not None:
                    core.ExecuteScriptAsync(js)

            form.BeginInvoke(Action(run))
        except Exception:
            log.exception("run_js_async")

    def set_option(self, key, value):
        self.settings[key] = value
        save_settings(self.settings)
        self.apply_theme()
        if key == "layout":
            if self.layout_paused:  # picking a layout again retries it
                self.layout_paused = None
                self.on_ui(lambda: self.titlebar and self.titlebar.set_badge("layout", None))
                self.apply_theme()
            self.update_min_size()
        if key == "theme" and self.titlebar:
            self.on_ui(lambda: self.titlebar.set_badge("theme", None))
        self.tray.update_menu()
        self.update_flyout()

    def set_appearance(self, key, value):
        """From the flyout (i.e. the page): only known keys and values."""
        if key == "theme":
            ok = value is None or value in {f for f, _ in self.themes.list()}
        elif key == "layout":
            ok = value is None or value in {f for f, _ in self.layouts.list()}
        elif key == "ui_size":
            ok = value in SIZE_SHORT
        elif key == "app_feel":
            ok, value = True, bool(value)
        else:
            ok = False
        if ok:
            self.set_option(key, value)

    def on_style_file_changed(self):
        self.apply_theme()
        self.update_min_size()  # a layout file may declare different needs
        listings = (self.themes.list(), self.layouts.list())
        if listings != self._listings:
            self._listings = listings
            self.tray.update_menu()
            self.update_flyout()

    # the Appearance flyout (title-bar palette button) ----------------------
    def flyout_state(self) -> dict:
        themes = [{"id": None, "name": "Keychron", "colors": swatch(""), "params": None}]
        for f, name in self.themes.list():
            css = self.themes.read(f)
            themes.append({"id": f, "name": name, "colors": swatch(css), "params": editor_params(css)})
        layouts = [{"id": None, "name": "Keychron", "pic": "default"}]
        layouts += [{"id": f, "name": name, "pic": LAYOUT_PICS.get(Path(f).stem, "custom")}
                    for f, name in self.layouts.list()]
        return {
            "theme": self.opt("theme"),
            "layout": self.opt("layout"),
            "ui_size": self.opt("ui_size"),
            "app_feel": bool(self.opt("app_feel")),
            "themes": themes,
            "layouts": layouts,
            "sizes": [{"id": k, "short": SIZE_SHORT[k], "title": label} for k, label, _ in UI_SIZES],
            "fonts": EDITOR_FONTS,
            "version": APP_VERSION,
            "keychron": self.keychron_state(),
        }

    def save_theme(self, name, params, css, file=None):
        fn = self.themes.save_editor_theme(name, params, css, file if isinstance(file, str) else None)
        if fn:
            self._listings = (self.themes.list(), self.layouts.list())
            self.set_option("theme", fn)  # applies it, refreshes the menus
        return fn

    def delete_theme(self, file):
        if not (isinstance(file, str) and self.themes.delete_editor_theme(file)):
            return False
        self._listings = (self.themes.list(), self.layouts.list())
        if self.opt("theme") == file:
            self.set_option("theme", None)
        else:
            self.tray.update_menu()
            self.update_flyout()
        return True

    def toggle_flyout(self, right_px: int):
        """right_px: the palette button's right edge, in device pixels from
        the window's right edge. Runs on the UI thread."""
        try:
            self.window.native.browser.webview.Focus()  # so Esc reaches the page
        except Exception:
            pass
        self.run_js_async(f"{self.flyout_js}\n;window.__kt.flyout.toggle({json.dumps(self.flyout_state())}, {int(right_px)});")

    def update_flyout(self):
        self.run_js_async(f"window.__kt && __kt.flyout && __kt.flyout.isOpen() && __kt.flyout.update({json.dumps(self.flyout_state())});")

    def close_flyout(self, hard=False):
        """Soft (title-bar clicks, switching apps) leaves an open theme editor
        alone; hard (hiding to the tray) closes it and drops its preview."""
        self.run_js_async(f"window.__kt && __kt.flyout && __kt.flyout.close({'true' if hard else 'false'});")

    def appearance_entries(self):
        def choices(store, key, folder):
            current = self.opt(key)
            out = [Entry("Keychron (default)", lambda: self.set_option(key, None), not current)]
            out += [Entry(name, (lambda f=f: self.set_option(key, f)), current == f) for f, name in store.list()]
            return out + [None, Entry(f"Open {folder} folder", store.open_folder)]

        size = self.opt("ui_size")
        return [
            Entry("Theme", children=choices(self.themes, "theme", "themes")),
            Entry("Layout", children=choices(self.layouts, "layout", "layouts")),
            Entry("UI size", children=[
                Entry(label, (lambda k=k: self.set_option("ui_size", k)), size == k) for k, label, _ in UI_SIZES
            ]),
            None,
            Entry("App feel (arrow cursor, no text selection, no tours)",
                  lambda: self.set_option("app_feel", not self.opt("app_feel")),
                  bool(self.opt("app_feel")), radio=False),
        ]

    def _to_pystray(self, entries):
        for e in entries:
            if e is None:
                yield pystray.Menu.SEPARATOR
            elif e.children is not None:
                yield pystray.MenuItem(e.label, pystray.Menu(*self._to_pystray(e.children)))
            else:
                yield pystray.MenuItem(
                    e.label,
                    (lambda a: lambda *_: a())(e.action),
                    checked=None if e.checked is None else (lambda c: lambda _: c)(e.checked),
                    radio=e.radio and e.checked is not None,
                )

    def tray_menu_items(self):
        yield pystray.MenuItem("Show / hide", self.toggle, default=True)
        yield pystray.MenuItem("Reload", self.reload)
        yield pystray.Menu.SEPARATOR
        yield from self._to_pystray(self.appearance_entries())
        yield pystray.Menu.SEPARATOR
        yield pystray.MenuItem("Start with Windows", self.toggle_autostart, checked=lambda _: autostart_enabled())
        yield pystray.Menu.SEPARATOR
        yield pystray.MenuItem(f"Version {APP_VERSION}", None, enabled=False)
        yield pystray.MenuItem("Quit", self.quit)

    def on_palette(self, colors):
        """The page's resolved colours (after any theme or light/dark change)."""
        if not isinstance(colors, dict):
            return
        from System import Action

        if self.titlebar:
            self.window.native.BeginInvoke(Action(lambda: self.titlebar.set_palette(colors)))
        icon_colors = icons.colors_from_palette(colors)
        if icon_colors != self.icon_colors:
            self.icon_colors = icon_colors
            self.settings["icon_colors"] = {k: list(v) for k, v in icon_colors.items()}
            save_settings(self.settings)
            self.update_icons()

    def update_icons(self):
        """Tray, taskbar/Alt+Tab and title-bar icons in the current colours."""
        try:
            self.tray.icon = icons.render(64, self.icon_colors)
            icons.save_ico(THEMED_ICON_PATH, self.icon_colors)
        except Exception:
            log.exception("update_icons")
            return
        from System import Action
        from System.Drawing import Icon

        def apply():
            try:
                self.window.native.Icon = Icon(str(THEMED_ICON_PATH))  # loads into memory
                if self.titlebar:
                    self.titlebar.set_icon(str(THEMED_ICON_PATH))
            except Exception:
                log.exception("window icon")

        self.window.native.BeginInvoke(Action(apply))

    def update_min_size(self):
        """The window can't get narrower than the page needs at the smallest
        UI size (MIN_REM_PX), so content is never cut off."""
        try:
            from System import Action
            from System.Drawing import Size
            import System.Windows.Forms as WinForms

            form = self.window.native
        except Exception:
            log.exception("update_min_size")
            return

        def apply():
            try:
                fixed, rem = fit_needs(self.active_layout_css())
                # the page's own ratio covers DPI and zoom; until it reports, DPI only
                ratio = self.page_ratio or (ctypes.windll.user32.GetDpiForWindow(self.hwnd) or 96) / 96
                frame_w = form.Width - form.ClientSize.Width
                frame_h = form.Height - form.ClientSize.Height
                bar = self.titlebar.h if self.titlebar else 0
                w = int(max(fixed + rem * MIN_REM_PX, KEYCHRON_MIN_PAGE_PX) * ratio) + frame_w + 2
                h = int(600 * ratio) + bar + frame_h
                area = WinForms.Screen.FromHandle(form.Handle).WorkingArea
                form.MinimumSize = Size(min(w, area.Width), min(h, area.Height))
            except Exception:
                log.exception("update_min_size")

        form.BeginInvoke(Action(apply))

    def set_pinned(self, pinned: bool):
        self.settings["pinned"] = bool(pinned)
        save_settings(self.settings)
        self.window.on_top = bool(pinned)

    def on_navigation_starting(self, _sender, args):
        url = str(args.Uri)
        if not is_allowed_url(url):
            args.Cancel = True
            webbrowser.open(url)

    def set_memory_level(self, low: bool):
        """Ask WebView2 to trim memory while we're in the tray."""
        try:
            from Microsoft.Web.WebView2.Core import CoreWebView2MemoryUsageTargetLevel as Level
            from System import Action

            form = self.window.native
            level = Level.Low if low else Level.Normal

            def apply():  # WebView2 objects may only be touched on the UI thread
                core = form.browser.webview.CoreWebView2
                if core is not None:
                    core.MemoryUsageTargetLevel = level

            form.BeginInvoke(Action(apply))
        except Exception:
            log.exception("set_memory_level")

    # window placement -------------------------------------------------------
    def restore_placement(self):
        p = self.settings.get("placement")
        if not p:
            return
        try:
            flags, _show, minpos, maxpos, rect = win32gui.GetWindowPlacement(self.hwnd)
            # SW_HIDE: set the normal rect without showing. Windows moves it
            # back on-screen if the monitor it was on is gone.
            win32gui.SetWindowPlacement(self.hwnd, (0, win32con.SW_HIDE, minpos, maxpos, tuple(p["rect"])))
            self.pending_maximize = bool(p.get("maximized"))
        except Exception:
            log.exception("restore_placement")

    def save_placement(self):
        if not self.hwnd:
            return
        try:
            _flags, _show, _minpos, _maxpos, rect = win32gui.GetWindowPlacement(self.hwnd)
            self.settings["placement"] = {
                "rect": list(rect),
                "maximized": bool(ctypes.windll.user32.IsZoomed(self.hwnd)),
            }
            save_settings(self.settings)
        except Exception:
            log.exception("save_placement")

    def schedule_save(self):
        if self._save_timer:
            self._save_timer.cancel()
        self._save_timer = threading.Timer(0.5, self.save_placement)
        self._save_timer.daemon = True
        self._save_timer.start()

    # window ---------------------------------------------------------------
    def on_closing(self):
        if self.quitting:
            return True
        self.hide()
        if not self.settings.get("tray_hint_shown"):
            self.settings["tray_hint_shown"] = True
            save_settings(self.settings)
            self.tray.notify("Still running in the tray. Right-click the icon to quit.", APP_NAME)
        return False  # cancel the close; we only hid it

    def show(self):
        self.window.show()  # Show() + Activate(): brings it to the front
        if self.pending_maximize:
            self.pending_maximize = False
            self.window.maximize()
        elif self.minimized:
            self.window.restore()
        self.visible = True
        self.set_memory_level(low=False)

    def hide(self):
        self.close_flyout(hard=True)
        self.save_placement()
        self.window.hide()
        self.visible = False
        self.set_memory_level(low=True)

    # tray -----------------------------------------------------------------
    def toggle(self, *_):
        # a minimised window counts as "away": clicking the tray brings it back
        self.hide() if self.visible and not self.minimized else self.show()

    def reload(self, *_):
        self.window.load_url(URL)
        self.show()

    def toggle_autostart(self, *_):
        set_autostart(not autostart_enabled())

    def quit(self, *_):
        self.save_placement()
        self.quitting = True
        self.stop.set()
        self.tray.stop()
        self.window.destroy()

    # second-instance signal ----------------------------------------------
    def listen_for_show(self, event_handle):
        while not self.quitting:
            if win32event.WaitForSingleObject(event_handle, 500) == win32event.WAIT_OBJECT_0:
                self.show()

    def run(self, show_event, debug: bool):
        threading.Thread(target=self.tray.run, daemon=True).start()
        threading.Thread(target=self.listen_for_show, args=(show_event,), daemon=True).start()
        webview.settings["ALLOW_DOWNLOADS"] = True  # Save As dialog for exports / driver.exe
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        webview.start(
            self.on_started,
            gui="edgechromium",
            private_mode=False,
            storage_path=str(DATA_DIR),
            icon=self.window_icon,
            debug=debug,
        )
        self.quitting = True
        self.tray.stop()


def main():
    args = sys.argv[1:]

    # auto-reset event that a second launch sets to wake the first one
    show_event = win32event.CreateEvent(None, False, False, SHOW_EVENT_NAME)
    mutex = win32event.CreateMutex(None, False, MUTEX_NAME)
    if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
        # we were launched by the user, so we hold the foreground right;
        # hand it to the running instance or Windows only flashes its taskbar
        ctypes.windll.user32.AllowSetForegroundWindow(-1)  # ASFW_ANY
        win32event.SetEvent(show_event)
        return

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        handlers=[logging.FileHandler(LOG_PATH, encoding="utf-8")],
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    ensure_ico()
    App(start_hidden="--hidden" in args).run(show_event, debug="--debug" in args)
    del mutex


if __name__ == "__main__":
    main()
