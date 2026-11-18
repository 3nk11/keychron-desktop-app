"""Theme support: CSS files that override the Keychron Launcher's design tokens.

The launcher styles everything through 100+ CSS custom properties defined on
`:root.dark-theme` / `:root.light-theme` (--bg_1, --card_1, --text_4,
--brand_1, ...). A theme is a .css file that redefines some of them with a
slightly more specific selector (`html:root.dark-theme`), so it wins no matter
when Keychron's own styles load. Any other CSS works too (hide elements,
change fonts, spacing).

Theme files live in %LOCALAPPDATA%\\KeychronTray\\themes. The built-in ones are
copied there and kept up to date until the user edits one (see
sync_builtin); the active theme reloads live whenever its file is saved.
"""

import hashlib
import json
import os
import re
import threading
from pathlib import Path

# Runs in every page before Keychron's scripts (AddScriptToExecuteOnDocumentCreated),
# and again after load as a fallback. Keeps the theme <style> in place and
# reports the resolved colours so the native title bar can match the page.
BOOTSTRAP_JS = r"""
(() => {
  if (window.top !== window || window.__kt) return;
  const KT = window.__kt = {};
  const KEY = 'kt-theme-css';
  let css = '';
  try { css = localStorage.getItem(KEY) || ''; } catch (e) {}

  const styleEl = () => {
    let s = document.getElementById('kt-theme');
    if (!s) { s = document.createElement('style'); s.id = 'kt-theme'; }
    const parent = document.head || document.documentElement;
    if (parent && s.parentNode !== parent) parent.appendChild(s);
    return s;
  };
  KT.apply = () => { const s = styleEl(); if (s.textContent !== css) s.textContent = css; };
  KT.setTheme = (c) => {
    css = c || '';
    try { css ? localStorage.setItem(KEY, css) : localStorage.removeItem(KEY); } catch (e) {}
    KT.apply(); KT.report();
  };

  KT.palette = () => {
    const root = document.documentElement;
    const cs = getComputedStyle(root);
    const v = (n) => cs.getPropertyValue(n).trim();
    const probe = document.createElement('i');
    probe.style.display = 'none';
    root.appendChild(probe);
    const resolve = (x) => {
      if (!x) return '';
      probe.style.color = '';
      probe.style.color = x;
      return probe.style.color ? getComputedStyle(probe).color : '';
    };
    const p = {
      bg: resolve(v('--kt-titlebar-bg') || v('--bg_1')),
      fg: resolve(v('--kt-titlebar-fg') || v('--text_5')),
      fg_strong: resolve(v('--kt-titlebar-fg-strong') || v('--text_4')),
      hover: resolve(v('--kt-titlebar-hover') || v('--control_8')),
      border: resolve(v('--kt-titlebar-border') || v('--gray_5')),
      accent: resolve(v('--kt-titlebar-accent') || v('--brand_1')),
    };
    probe.remove();
    return p;
  };
  let timers = [];
  KT.report = () => {
    timers.forEach(clearTimeout);
    // twice: Keychron swaps its token sheet a moment after flipping the class
    timers = [60, 400].map((ms) => setTimeout(() => {
      const api = window.pywebview && window.pywebview.api;
      if (api && api.palette) api.palette(KT.palette());
    }, ms));
  };

  if (document.documentElement) KT.apply();
  const start = () => {
    KT.apply(); KT.report();
    new MutationObserver(KT.report).observe(document.documentElement,
      { attributes: true, attributeFilter: ['class'] });
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
  window.addEventListener('pywebviewready', KT.report);

  // device pixels per CSS pixel (DPI x Ctrl+wheel zoom): the app keeps the
  // window wide enough for the page at the smallest UI size
  let dpr = 0;
  KT.dpr = () => {
    if (devicePixelRatio === dpr) return;
    const api = window.pywebview && window.pywebview.api;
    if (api && api.zoom) { dpr = devicePixelRatio; api.zoom(dpr); }
  };
  window.addEventListener('resize', KT.dpr);
  window.addEventListener('pywebviewready', KT.dpr);

  // Health check, for when Keychron changes their page: once the launcher
  // has rendered, report which of the active layout's required elements and
  // the themes' colour tokens are missing, and Keychron's version.
  let checkTimer = 0;
  KT.check = (spec) => {
    clearTimeout(checkTimer);
    let tries = 0;
    const run = () => {
      const app = document.querySelector('app-root');
      const ready = app && app.children.length && (document.body.innerText || '').trim().length > 30;
      const api = window.pywebview && window.pywebview.api;
      if (!ready || !(api && api.page_check)) {
        // not the launcher (an error page, a blank page): nothing to judge
        if (++tries < 60) checkTimer = setTimeout(run, 500);
        return;
      }
      checkTimer = setTimeout(() => {
        const has = (s) => { try { return !!document.querySelector(s); } catch (e) { return false; } };
        const cs = getComputedStyle(document.documentElement);
        const ver = (document.querySelector('.aside-container > .version, .version') || {}).textContent || '';
        const m = ver.match(/\d+(\.\d+)+/);
        if (api && api.page_check) api.page_check({
          layout: spec.layout || null,
          missing: (spec.selectors || []).filter((s) => !has(s)),
          tokens: (spec.tokens || []).filter((t) => !cs.getPropertyValue(t).trim()),
          version: m ? m[0] : null,
        });
      }, 1500);
    };
    run();
  };
  window.addEventListener('load', () => { KT.apply(); KT.report(); });
})();
"""


def set_theme_js(css: str) -> str:
    return BOOTSTRAP_JS + f"\nwindow.__kt && window.__kt.setTheme({json.dumps(css)});"


# Colours for a theme's preview swatch in the Appearance flyout
SWATCH_TOKENS = {"bg": "--bg_1", "card": "--card_1", "accent": "--brand_1", "text": "--text_4"}
KEYCHRON_SWATCH = {"bg": "#111111", "card": "#1F1F1F", "accent": "#E55F2E", "text": "#FFFFFF"}
_SAFE_VALUE = re.compile(r"[#\w(),.%\s/-]{1,80}")  # a colour, or var(--x); nothing that ends a style


def swatch(css: str) -> dict:
    out = dict(KEYCHRON_SWATCH)
    for key, token in SWATCH_TOKENS.items():
        m = re.search(re.escape(token) + r"\s*:\s*([^;}]+)", css or "")
        if m and _SAFE_VALUE.fullmatch(m.group(1).strip()):
            out[key] = m.group(1).strip()
    return out


# Themes made with the theme editor carry the editor's settings in a comment,
# so they can be opened in the editor again:  /* @editor: {"bg": "#101418", ...} */
EDITOR_RE = re.compile(r"/\*\s*@editor:\s*(\{.*?\})\s*\*/", re.S)
# all ship with Windows 10 and 11; "" is Keychron's own (Segoe UI on Windows)
EDITOR_FONTS = ["", "Bahnschrift", "Calibri", "Candara", "Corbel", "Trebuchet MS", "Verdana", "Georgia", "Consolas"]
# offered by the first version of the editor, but they never showed (Segoe UI
# is already the default; Segoe UI Variable is Windows 11 only)
_OLD_FONTS = {"Segoe UI": "", "Segoe UI Variable Text": "", "Arial": ""}
EDITOR_COLORS = ("bg", "surface", "accent", "text")
EDITOR_RANGES = {"contrast": (0, 100), "tint": (0, 100), "muted": (30, 90)}
_HEX6 = re.compile(r"#[0-9a-fA-F]{6}")


def editor_params(css: str):
    """The editor settings stored in a theme, or None (a hand-written theme)."""
    m = EDITOR_RE.search(css or "")
    if not m:
        return None
    try:
        return clean_params(json.loads(m.group(1)))
    except ValueError:
        return None


def clean_params(p):
    """Validated editor settings, or None. They come from the page, which
    is remote content, so nothing unexpected gets through."""
    if not isinstance(p, dict):
        return None
    out = {}
    for k in EDITOR_COLORS:
        v = p.get(k)
        if not isinstance(v, str) or not _HEX6.fullmatch(v):
            return None
        out[k] = v.lower()
    for k, (lo, hi) in EDITOR_RANGES.items():
        v = p.get(k)
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not lo <= v <= hi:
            return None
        out[k] = int(v)
    font = p.get("font", "")
    font = _OLD_FONTS.get(font, font)
    if font not in EDITOR_FONTS:
        return None
    out["font"] = font
    return out


def theme_name(path: Path) -> str:
    """`/* @name: Nord */` on the first lines, else the file name."""
    try:
        with open(path, encoding="utf-8") as f:
            head = f.read(400)
        for line in head.splitlines():
            if "@name:" in line:
                return line.split("@name:", 1)[1].replace("*/", "").strip()
    except OSError:
        pass
    return path.stem.replace("-", " ").replace("_", " ").title()


def _never_modified(path: Path) -> bool:
    """For copies made before .builtin.json existed: those were made with
    shutil.copy2, which keeps the source's (older) modified time, so a copy
    nobody has saved since has mtime <= its creation time."""
    st = path.stat()
    created = getattr(st, "st_birthtime", st.st_ctime)  # creation time on Windows
    return st.st_mtime <= created + 0.05


class Themes:
    def __init__(self, user_dir: Path, builtin_dir: Path, log):
        self.dir = user_dir
        self.builtin = builtin_dir
        self.log = log
        self._watch_file = None
        self._watch_mtime = None

    def sync_builtin(self):
        """Copy the built-in files into the user folder, and update copies
        the user hasn't edited when a new version of the app changes them.
        Edited copies are left alone; delete one to get the current built-in.

        .builtin.json remembers the hash of what was last copied, which is
        how an edit is told apart from an old version."""
        self.dir.mkdir(parents=True, exist_ok=True)
        if not self.builtin.is_dir():
            return
        manifest_path = self.dir / ".builtin.json"
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            manifest = {}
        changed = False
        for src in self.builtin.iterdir():
            if not src.is_file():
                continue
            dst = self.dir / src.name
            try:
                new = src.read_bytes()
                new_hash = hashlib.sha256(new).hexdigest()
                if dst.exists():
                    cur_hash = hashlib.sha256(dst.read_bytes()).hexdigest()
                    if cur_hash != new_hash:
                        known = manifest.get(src.name)
                        untouched = cur_hash == known if known else _never_modified(dst)
                        if not untouched:
                            continue  # the user's edits win
                        dst.write_bytes(new)
                else:
                    dst.write_bytes(new)
                if manifest.get(src.name) != new_hash:
                    manifest[src.name] = new_hash
                    changed = True
            except OSError:
                self.log.exception("sync built-in %s", src.name)
        if changed:
            try:
                manifest_path.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
            except OSError:
                self.log.exception("write %s", manifest_path)

    def list(self):
        try:
            files = [p for p in self.dir.glob("*.css") if p.is_file()]
        except OSError:
            files = []
        return sorted(((p.name, theme_name(p)) for p in files), key=lambda t: t[1].lower())

    def read(self, filename):
        if not filename:
            return ""
        path = (self.dir / filename).resolve()
        if path.parent != self.dir.resolve() or not path.is_file():
            return ""
        try:
            return path.read_text(encoding="utf-8")
        except OSError:
            self.log.exception("read theme %s", filename)
            return ""

    def save_editor_theme(self, name: str, params: dict, css: str, file=None):
        """Write a theme from the editor; returns its file name, or None.

        `file` (an existing editor-made theme) is overwritten; otherwise a new
        file named after the theme is created, never replacing another one."""
        params = clean_params(params)
        name = re.sub(r"[\r\n]|\*/", "", str(name or "")).strip()[:40] or "My theme"
        if (params is None or not isinstance(css, str) or len(css) > 20000
                or "@import" in css or "url(" in css.lower()):
            return None
        target = None
        if file and editor_params(self.read(file)) is not None:
            target = (self.dir / file).resolve()
        if target is None:
            slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "theme"
            n = 1
            while (self.dir / (f"{slug}.css" if n == 1 else f"{slug}-{n}.css")).exists():
                n += 1
            target = self.dir / (f"{slug}.css" if n == 1 else f"{slug}-{n}.css")
        header = (f"/* @name: {name} */\n"
                  f"/* Made with the theme editor (palette button > Theme > +). Open it there\n"
                  f"   to keep editing; hand edits below are lost when it is saved again. */\n"
                  f"/* @editor: {json.dumps(params)} */\n\n")
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            target.write_text(header + css, encoding="utf-8")
        except OSError:
            self.log.exception("save theme %s", target)
            return None
        return target.name

    def delete_editor_theme(self, file) -> bool:
        """Only themes made with the editor can be deleted from the app."""
        if not file or editor_params(self.read(file)) is None:
            return False
        try:
            (self.dir / file).unlink()
            return True
        except OSError:
            self.log.exception("delete theme %s", file)
            return False

    def open_folder(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        os.startfile(self.dir)

    def watch(self, get_current, on_change, stop: threading.Event):
        """Poll the active theme file; call on_change() when it's saved."""
        while not stop.wait(1.0):
            name = get_current()
            path = self.dir / name if name else None
            try:
                mtime = path.stat().st_mtime if path else None
            except OSError:
                mtime = None
            if name != self._watch_file:
                self._watch_file, self._watch_mtime = name, mtime
            elif mtime != self._watch_mtime:
                self._watch_mtime = mtime
                on_change()
