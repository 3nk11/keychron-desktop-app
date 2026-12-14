"""A saved copy of Keychron's launcher, for using the app without internet
and for staying on an older Keychron version after an update breaks something.

The launcher is a static web app (launcher.keychron.com): index.html, a few
scripts with content hashes in their names (main.<hash>.js), ~40 lazily
loaded chunks listed in runtime.<hash>.js, stylesheets and images. Only the
keyboard's own definition (/vapi/v2/product/<id>, /static/device/<id>/...)
is fetched when a keyboard connects.

While online, every time the launcher loads, the whole app is saved here
(hashed files once, since they never change; the rest at most daily), plus
whatever the page itself fetches, such as the connected keyboard's
definition. Each distinct index.html is a "snapshot", i.e. one Keychron
version; the last few are kept so the app can go back to one.

Files are Keychron's: they stay in this machine's app data, like a browser
cache, and are never bundled or shared.
"""

import hashlib
import json
import os
import queue
import re
import socket
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urljoin, urlsplit

HOST = "launcher.keychron.com"
ORIGIN = f"https://{HOST}/"
HASHED = re.compile(r"\.[0-9a-f]{16}\.(?:js|css)$")  # content-hashed: never changes
SKIP = re.compile(r"^/vapi/ai-")  # usage statistics
# The data the launcher loads at runtime: translations, keyboard definitions,
# key layouts and the product API. On 2026-12-12 keychron.com answered 404
# for these while the page itself loaded, which left the launcher showing raw
# translation keys and stuck on "connecting" (reported in PR #1).
FALLBACK = re.compile(r"^/(?:static/|vapi/v2/)")
FRESH_SECONDS = 24 * 3600
KEEP_SNAPSHOTS = 3
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) KeychronTray-offline-copy"
TYPES = {
    ".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".webp": "image/webp", ".gif": "image/gif", ".ico": "image/x-icon", ".woff2": "font/woff2",
    ".woff": "font/woff", ".ttf": "font/ttf", ".otf": "font/otf", ".mp4": "video/mp4",
}
ASSET_RE = re.compile(r"assets/[A-Za-z0-9_./%-]+\.(?:png|svg|jpe?g|webp|gif|ico|json|woff2?|ttf|otf|css)")
CSS_URL_RE = re.compile(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)")
TAG_URL_RE = re.compile(r"<(?:script|link)\b[^>]*?\b(?:src|href)=\"([^\"]+)\"", re.I)
CHUNK_MAP_RE = re.compile(r"[{,](\d+):\"([0-9a-f]{16})\"")
# chunks published under a name: (76===e?"common":e) or {76:"common"}[e]||e
CHUNK_NAME_RES = (re.compile(r"(\d+)===e\?\"([\w-]+)\""), re.compile(r"[{,](\d+):\"([A-Za-z_][\w-]*)\""))


def key_for(url: str):
    """'https://launcher.keychron.com/a/b.js?x=1' -> '/a/b.js?x=1'; None for other sites."""
    try:
        u = urlsplit(url)
    except ValueError:
        return None
    if u.scheme != "https" or (u.hostname or "").lower() != HOST:
        return None
    return (u.path or "/") + (f"?{u.query}" if u.query else "")


def is_hashed(key: str) -> bool:
    return bool(HASHED.search(key.split("?", 1)[0]))


def content_type(key: str, header: str = "") -> str:
    if header:
        return header
    ext = os.path.splitext(key.split("?", 1)[0])[1].lower()
    if key.startswith("/vapi/"):
        return TYPES[".json"]
    return TYPES.get(ext, "application/octet-stream")


def fetch(origin: str, key: str, timeout=15.0):
    """(status, body, content type) of one file. Raises OSError when the
    server can't be reached at all."""
    req = urllib.request.Request(origin + key.lstrip("/"), headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(), r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        return e.code, b"", ""


def internet_up(timeout=3.0) -> bool:
    try:
        socket.create_connection((HOST, 443), timeout).close()
        return True
    except OSError:
        return False


class OfflineCopy:
    def __init__(self, root: Path, log, get_pinned=lambda: None, on_new_version=None):
        self.root = root
        self.files = root / "files"
        self.meta_path = root / "index.json"
        self.log = log
        self.get_pinned = get_pinned
        self.on_new_version = on_new_version  # (new snapshot, previous snapshot)
        self.on_crawled = None
        self.lock = threading.RLock()
        self.jobs = queue.Queue()
        self.meta = self._load()
        self._dirty = False
        threading.Thread(target=self._worker, daemon=True, name="offline-copy").start()

    # ---- metadata -----------------------------------------------------------
    def _load(self):
        try:
            m = json.loads(self.meta_path.read_text(encoding="utf-8"))
            if isinstance(m.get("files"), dict) and isinstance(m.get("snapshots"), list):
                return m
        except (OSError, ValueError, AttributeError):
            pass
        return {"files": {}, "snapshots": []}

    def _save(self):
        with self.lock:
            if not self._dirty:
                return
            data = json.dumps(self.meta, indent=1)
            self._dirty = False
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            tmp = self.meta_path.with_suffix(".tmp")
            tmp.write_text(data, encoding="utf-8")
            os.replace(tmp, self.meta_path)
        except OSError:
            self.log.exception("offline: save index")

    # ---- reading (UI thread) --------------------------------------------------
    def lookup(self, key):
        """(path, content type) of a saved file, or None."""
        with self.lock:
            e = self.meta["files"].get(key)
        if not e:
            return None
        p = self.files / e["f"]
        return (p, e["type"]) if p.is_file() else None

    def snapshots(self):
        """Saved Keychron versions, newest first."""
        with self.lock:
            return [dict(s) for s in self.meta["snapshots"]]

    def snapshot(self, sid=None):
        snaps = self.snapshots()
        if sid is None:
            return snaps[0] if snaps else None
        return next((s for s in snaps if s["id"] == sid), None)

    def index_path(self, sid=None):
        s = self.snapshot(sid)
        if not s:
            return None
        p = self.files / f"index-{s['id']}.html"
        return p if p.is_file() else None

    def put(self, key, body: bytes, ctype: str):
        """Save a file the app fetched itself (see App._fetch_with_fallback)."""
        if key and not SKIP.match(key):
            try:
                self._store(key, body, ctype)
                self._save()
            except OSError:
                self.log.exception("offline: put %s", key)

    def has_copy(self) -> bool:
        return self.index_path() is not None

    def set_version(self, sid, version):
        with self.lock:
            for s in self.meta["snapshots"]:
                if s["id"] == sid and s.get("version") != version:
                    s["version"] = version
                    self._dirty = True
        self._save()

    # ---- saving (worker thread) ----------------------------------------------
    def refresh(self):
        """Save the current Keychron version (call when it loaded online)."""
        self.jobs.put(("crawl", None))

    def want(self, key):
        """The page fetched this file; keep a copy."""
        if key and not SKIP.match(key):
            self.jobs.put(("file", key))

    def _worker(self):
        busy = set()
        while True:
            kind, key = self.jobs.get()
            try:
                if kind == "crawl":
                    self._crawl()
                elif key not in busy:
                    busy.add(key)
                    self._get(key)
            except Exception:
                self.log.exception("offline: %s %s", kind, key)
            if self.jobs.empty():
                busy.clear()
                self._save()

    def _http(self, key):
        req = urllib.request.Request(ORIGIN + key.lstrip("/"), headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=20) as r:
            if r.status != 200:
                return None, ""
            return r.read(), r.headers.get("Content-Type", "")

    def _store(self, key, body: bytes, ctype: str, name=None):
        ext = os.path.splitext(key.split("?", 1)[0])[1].lower()
        name = name or hashlib.sha1(key.encode()).hexdigest()[:24] + (ext if len(ext) <= 6 else "")
        self.files.mkdir(parents=True, exist_ok=True)
        tmp = self.files / (name + ".tmp")
        tmp.write_bytes(body)
        os.replace(tmp, self.files / name)
        with self.lock:
            self.meta["files"][key] = {"f": name, "type": content_type(key, ctype), "t": time.time()}
            self._dirty = True

    def _get(self, key, force=False):
        """The file's bytes: from the copy if it can't have changed, else downloaded."""
        hit = self.lookup(key)
        with self.lock:
            e = self.meta["files"].get(key)
        if hit and not force and (is_hashed(key) or time.time() - e.get("t", 0) < FRESH_SECONDS):
            return hit[0].read_bytes()
        body, ctype = self._http(key)
        if body is None or (not body and not key.startswith("/vapi/")):
            return None
        self._store(key, body, ctype)
        return body

    def _crawl(self):
        try:
            html, _ = self._http("/")
        except OSError:
            return  # offline
        if not html:
            return
        sid = hashlib.sha256(html).hexdigest()[:16]

        def norm(u, base=ORIGIN):
            if u.startswith("data:"):
                return None
            k = key_for(urljoin(base, u))
            return k if k and not SKIP.match(k) else None

        def scan(k):
            """Save one file; return the files it refers to."""
            try:
                body = self._get(k)
            except OSError as e:
                # some files Keychron's code mentions are gone from their server (404)
                (self.log.debug if getattr(e, "code", None) == 404 else self.log.info)(
                    "offline: couldn't save %s (%s)", k, e)
                return []
            if not body:
                return []
            text = body.decode("utf-8", "replace")
            found = []
            if k.endswith(".css"):
                found += [norm(u, ORIGIN + k.lstrip("/")) for u in CSS_URL_RE.findall(text)]
            elif k.split("?", 1)[0].endswith(".js"):
                if "/runtime." in k:
                    names = {}
                    for rx in CHUNK_NAME_RES:
                        names.update((cid, n) for cid, n in rx.findall(text)
                                     if not re.fullmatch(r"[0-9a-f]{16}", n))
                    found += [f"/{names.get(cid, cid)}.{h}.js" for cid, h in CHUNK_MAP_RE.findall(text)]
                found += ["/" + a for a in set(ASSET_RE.findall(text))]
            return found

        start = [norm(u) for u in TAG_URL_RE.findall(html.decode("utf-8", "replace"))] + ["/favicon.ico"]
        refs, level = set(), {k for k in start if k}
        # Keychron's server is slow per request; fetch in parallel, level by level
        with ThreadPoolExecutor(8) as pool:
            while level:
                refs |= level
                found = set()
                for more in pool.map(scan, sorted(level)):
                    found.update(k for k in more if k)
                level = found - refs

        with self.lock:
            snaps = self.meta["snapshots"]
            prev = snaps[0] if snaps else None
            is_new = not any(s["id"] == sid for s in snaps)
        self._store("/", html, TYPES[".html"], name=f"index-{sid}.html")
        with self.lock:
            snaps = self.meta["snapshots"]
            cur = next((s for s in snaps if s["id"] == sid), None)
            if cur is None:
                cur = {"id": sid, "t": time.time(), "version": None}
                snaps.insert(0, cur)
            else:  # seen before (e.g. after going back): make it the latest again
                snaps.remove(cur)
                snaps.insert(0, cur)
            cur["files"] = sorted(refs)
            cur["saved"] = time.time()
            self._prune()
            self._dirty = True
        self._save()
        self.log.info("offline: saved Keychron snapshot %s (%d files)", sid, len(refs))
        if is_new and prev and self.on_new_version:
            self.on_new_version(dict(cur), dict(prev))
        if self.on_crawled:
            self.on_crawled(dict(cur))

    def _prune(self):
        """Keep the newest few snapshots and the pinned one; drop hashed files
        no kept snapshot uses. Caller holds the lock."""
        pinned = self.get_pinned()
        snaps = self.meta["snapshots"]
        keep = [s for i, s in enumerate(snaps) if i < KEEP_SNAPSHOTS or s["id"] == pinned]
        for s in snaps:
            if s not in keep:
                try:
                    (self.files / f"index-{s['id']}.html").unlink()
                except OSError:
                    pass
        self.meta["snapshots"] = keep
        used = set().union(*(set(s.get("files", [])) for s in keep)) if keep else set()
        for key, e in list(self.meta["files"].items()):
            if is_hashed(key) and key not in used:
                try:
                    (self.files / e["f"]).unlink()
                except OSError:
                    pass
                del self.meta["files"][key]
