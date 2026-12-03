#!/usr/bin/env python3
"""Visual check of screens — slot `ui.look` of the ui-look module (`look.md`).

  look.py <project> [--url URL] [--path /a --path /b] [--widths 375,768,1280] [--scenario steps.json]
          [--task KEY] [--out DIR] [--no-start] [--timeout S] [--dark]
  look.py <project> --task KEY --last   — the task's last run: when, exit, counts, taken on the current content or not
  look.py need   — Chromium for Playwright is here: exit 0; else 1 and one line with the reason. The `chromium` row of the
                   machine registry (`tools/data/jdi_machine.py`, section «tools») is checked first, the probe writes it.

The app: `--url`, else `url` of `.jdi/settings.json` `ui_app`, else of slot `ui.app` (the project modules' command, stdout —
one JSON line `{"start", "cwd", "url", "ready", "timeout"}`, or `{"reason"}` when it cannot tell; settings override it
field by field). The URL answers (any status below 500, redirects not followed) — used as is; else (not `--no-start`) the
`start` command runs in `cwd` in its own process group, the check waits for `ready` (a URL or a path; default — the URL) up
to `timeout` seconds (default 120), then stops the whole group (SIGTERM, the group gone in 5 s or SIGKILL) and says when
the URL's port still answers (a daemon outside the group). Hosts — only `localhost`, `127.0.0.1`, `::1`, `*.localhost`,
the host of `ui_app.stand`, or `file://` inside the project — for the URL, `ready`, every `open` and every navigation of
the page: a navigation elsewhere (a redirect, a link) is blocked and is a `step-failed` finding; a page found on another
host — no screenshot, the scenario stops.

One headless Chromium per run (Python Playwright, a fresh profile — no stored sign-in, cookies or extensions), a
new context per width, widths one after another; `--dark` — contexts with `prefers-color-scheme: dark`, screenshots
`…-dark.png`, `"dark": true` in `run.json`. Pages — each `--path` (default `/`); or a scenario — a JSON list of
steps (or `{"steps": [...]}`): `{"open": "/path"}`, `{"click": L}`, `{"fill": L, "value": "text"}`,
`{"press": "Enter"}` (with `"on": L` — on that element), `{"wait": L}` (`"state"`: `hidden` — until gone, `attached`, `detached`), `{"shot": "name"}`
— a screenshot and the checks at that point (none — one at the end); no `open` first — the URL is opened. A locator L —
`{"role": "button", "name": "Save"}`, `{"label": …}`, `{"placeholder": …}`, `{"testid": …}`, `{"text": …}`, `{"css": …}`
or a CSS string; the order of preference — slot `test.ui`, «Locators». A name, label, placeholder or text matches a part,
any case (`"exact": true` — whole); several matches — the one exact match, for `fill` the one editable. No fixed sleeps:
a step waits for its element; a page settles when no request is in flight for 500 ms (SSE and WebSocket not counted).

Screenshots — `<project>/.jdi/tmp/look/<run>/<page>-<width>.png` (`<run>` — `[<KEY>-]<date>-<time>`; the newest 10 runs
kept per key; `<page>` — the path, with a short hash of the full path and query when the name would lose them), with
`look.txt` (this output) and `run.json`; the role opens each PNG with its file reading tool.
Mechanical findings, no model (line `<page>:<widths>: <finding> (<tag>)`, one line for the same finding at several
widths): `console-error` (console.error, an uncaught page error; «Failed to load resource» — counted as the request),
`failed-request` (a response 4xx/5xx, a network failure; a navigation abort — not; number and UUID segments of the path
folded to `{id}`, repeats — `×N`), `duplicate-request` (the same
fetch/XHR method and URL answered 2xx/3xx twice within DUP_MS for one page load or between two actions; a retry of a
failed one, a refetch after an action, polling — not), `horizontal-scroll` (the page wider than the window; `html`/`body`
with `overflow-x: hidden|clip` — not), `broken-image` (a loaded `img` with natural width 0), `off-screen` (a visible
element partly past the right edge, not inside a clipping or scrolling box, not on a page clipping x; the outermost one
only; an element wholly past the edge — an off-canvas panel — not), `clipped-text` (own visible text cut by
`overflow: hidden`/`clip`, no ellipsis; visually hidden text — `clip`, `clip-path`, 1px boxes — not), `step-failed` (a
scenario step did not run — the rest of the scenario at that width skipped; a blocked navigation).
Accessibility, in the page (no network): `contrast-below-aa` (visible own text vs the nearest opaque background, alpha
composited, below 4.5:1, large text — 24px or 18.66px bold — 3:1; a background image or gradient on the way, transparent
text, a disabled control — not), `control-name-missing` (a visible link, button, field, summary or interactive ARIA role
with no name from aria-labelledby, aria-label, title, a label, its text or an image alt; a placeholder is not a name —
said), `img-alt-missing` (a visible `img` without `alt`, not role presentation/none, not aria-labelled; `alt=""` —
decorative, fine), `target-too-small` (a visible target under 24×24 px whose 24px circle touches another target or an
undersized one's circle, WCAG 2.5.8; an inline link in text and a browser checkbox/radio — not), `html-lang-missing`.
axe-core — `<project>/node_modules/axe-core/axe.min.js` or the file of env `DF_AXE`: run with the WCAG 2.x A/AA tags,
each violation — `axe-violation` `rule-id: n nodes (impact)`; the rules checked above are off in axe; injected through the
devtools protocol — the page's CSP stays on; none — «axe: not installed» in the total line.
At most 5 lines per tag, then a counter; a total line at the end.

`--last`: the newest run of exactly that key and whether the content it saw is the current one — the client folder
(`cwd` of the app) and `{TASKS}/<KEY>/design/`: tracked files by blob, changed and untracked ones by content (a commit
without a content change keeps it current).

Under the machine slot of `tools/selfcheck/selfcheck.py` (the project's run lock and one of `DF_MACHINE_SLOTS`).
Exit: 0 — no findings; 1 — findings; 2 — not run (no Playwright or Chromium, host not allowed, no app at the URL and
no start command, the app did not start in time, a bad scenario) with the reason.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import signal
import socket
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.parse import unquote, urljoin, urlsplit

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "modules"))

SLOT = "ui.app"
SETTINGS = "ui_app"
WIDTHS = "375,768,1280"
HEIGHTS = {375: 812, 768: 1024, 1280: 800}
LOCAL = {"localhost", "127.0.0.1", "::1"}
KEEP_RUNS = 10  # per task key (and for runs without one)
PER_TAG = 5
SHOT_MAX = 4000  # px of a full-page screenshot: a taller page is cut (the checks still see all of it)
STEP_TIMEOUT = 10_000  # ms per scenario step
OPEN_TIMEOUT = 30_000  # ms per page load
IDLE_TIMEOUT = 5_000  # ms of waiting for the network to settle after load; a page that never settles is checked as is
DUP_MS = 1500  # two same successful requests closer than this, with no action between — a duplicate; farther — polling
STOP_WAIT = 5  # s for the started group to end after SIGTERM, then SIGKILL
TAGS = ("console-error", "failed-request", "duplicate-request", "horizontal-scroll", "broken-image", "off-screen",
        "clipped-text", "contrast-below-aa", "control-name-missing", "img-alt-missing", "target-too-small",
        "html-lang-missing", "axe-violation", "step-failed")
AXE = "node_modules/axe-core/axe.min.js"  # in the project, or the file of env DF_AXE
LOCATORS = ("role", "label", "placeholder", "testid", "text", "css")
ACTIONS = ("open", "click", "fill", "press", "wait", "shot")
WAIT_STATES = ("visible", "hidden", "attached", "detached")
RUN_DIR = re.compile(r"^(?:(?P<key>.+)-)?(?P<stamp>\d{8}-\d{6})(?:-\d+)?$")
SKIP_DIRS = {"node_modules", ".git", ".jdi", "dist", "build", ".next", ".nuxt", ".svelte-kit", "coverage", "vendor"}

HELPERS = r"""
  const de = document.documentElement, body = document.body, vw = de.clientWidth;
  const name = (el) => {
    let s = el.tagName.toLowerCase();
    if (el.id) s += '#' + el.id;
    else if (el.classList && el.classList.length) s += '.' + Array.from(el.classList).slice(0, 2).join('.');
    const t = ((el.innerText || el.getAttribute('aria-label') || el.getAttribute('alt') || '') + '').trim().replace(/\s+/g, ' ').slice(0, 40);
    return t ? s + ' "' + t + '"' : s;
  };
  const visible = (el) => el.checkVisibility
    ? el.checkVisibility({opacityProperty: true, visibilityProperty: true, checkOpacity: true, checkVisibilityCSS: true})
    : getComputedStyle(el).visibility !== 'hidden';
  const hiddenText = (el) => {  // visually hidden (sr-only): clip, clip-path, a 1px box — on it or an ancestor
    for (let p = el; p && p !== de; p = p.parentElement) {
      const cs = getComputedStyle(p), r = p.getBoundingClientRect();
      if ((cs.clip && cs.clip !== 'auto') || (cs.clipPath && cs.clipPath !== 'none')) return true;
      if (r.width <= 1 || r.height <= 1) return true;
    }
    return false;
  };
"""

DOM = "() => {" + HELPERS + r"""
  const out = {scroll: null, images: [], off: [], clipped: []};
  const clipsX = (el) => el && ['hidden', 'clip'].includes(getComputedStyle(el).overflowX);
  const pageClips = clipsX(de) || clipsX(body);
  const sw = Math.max(de.scrollWidth, body ? body.scrollWidth : 0);
  if (sw > vw + 1 && !pageClips) out.scroll = [sw, vw];
  for (const img of Array.from(document.images)) {
    const src = img.currentSrc || img.getAttribute('src');
    if (src && img.complete && img.naturalWidth === 0) out.images.push([name(img), src]);
  }
  const inBox = (el) => {
    for (let p = el.parentElement; p && p !== body && p !== de; p = p.parentElement) {
      if (getComputedStyle(p).overflowX !== 'visible') return true;
    }
    return false;
  };
  const off = new Set();
  const skip = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'BR']);
  for (const el of Array.from(body ? body.querySelectorAll('*') : [])) {
    if (skip.has(el.tagName) || (el instanceof SVGElement && el.tagName.toLowerCase() !== 'svg')) continue;
    const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
    if (!pageClips && r.right > vw + 1 && r.left < vw && r.width > 0 && r.height > 0 && visible(el) && !inBox(el)) {
      if (!off.has(el.parentElement)) out.off.push([name(el), Math.round(r.right), vw]);
      off.add(el);
    }
    const hides = cs.overflowX === 'hidden' || cs.overflowX === 'clip';
    if (hides && cs.textOverflow !== 'ellipsis' && el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 1
        && Array.from(el.childNodes).some((n) => n.nodeType === 3 && n.textContent.trim())
        && visible(el) && !hiddenText(el)) {
      out.clipped.push([name(el), el.scrollWidth, el.clientWidth]);
    }
  }
  return out;
}"""

A11Y = "() => {" + HELPERS + r"""
  const out = {lang: !!(de.getAttribute('lang') || '').trim(), alt: [], names: [], small: [], contrast: []};
  const ROLES = ['button', 'link', 'checkbox', 'radio', 'switch', 'tab', 'menuitem', 'menuitemcheckbox', 'menuitemradio',
                 'option', 'combobox', 'textbox', 'searchbox', 'slider', 'spinbutton', 'treeitem'];
  const CONTROLS = 'a[href], button, input:not([type=hidden]), select, textarea, summary, '
                   + ROLES.map((r) => '[role=' + r + ']').join(', ');
  const shown = (el) => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && visible(el); };
  const text = (s) => (s || '').trim().replace(/\s+/g, ' ');
  const muted = (el) => el.closest('[aria-hidden=true], [inert]');
  const label = (el) => {  // the accessible name, simplified; placeholder — not a name
    const by = (el.getAttribute('aria-labelledby') || '').split(/\s+/).map((id) => document.getElementById(id))
      .filter(Boolean).map((n) => n.textContent).join(' ');
    if (text(by) || text(el.getAttribute('aria-label')) || text(el.getAttribute('title'))) return true;
    const tag = el.tagName, type = (el.getAttribute('type') || '').toLowerCase();
    if (tag === 'INPUT' && ['submit', 'reset'].includes(type)) return true;
    if (tag === 'INPUT' && type === 'button') return !!text(el.value);
    if (tag === 'INPUT' && type === 'image') return !!text(el.getAttribute('alt'));
    if (['INPUT', 'SELECT', 'TEXTAREA'].includes(tag)) return Array.from(el.labels || []).some((l) => text(l.textContent));
    return !!text(el.textContent) || !!el.querySelector('img[alt]:not([alt=""]), [aria-label]:not([aria-label=""]), svg title');
  };
  const targets = [];
  for (const el of Array.from(document.querySelectorAll(CONTROLS))) {
    if (!shown(el) || muted(el)) continue;
    if (!label(el)) {
      const ph = text(el.getAttribute('placeholder'));
      out.names.push([name(el), ph ? ph.slice(0, 40) : '']);
    }
    const type = (el.getAttribute('type') || '').toLowerCase(), cs = getComputedStyle(el);
    if (el.tagName === 'INPUT' && ['checkbox', 'radio'].includes(type) && cs.appearance !== 'none') continue;  // a browser control
    if (hiddenText(el)) continue;
    const inline = el.tagName === 'A' && cs.display === 'inline'
      && Array.from(el.parentElement.childNodes).some((n) => n !== el && n.nodeType === 3 && n.textContent.trim());
    if (!inline) targets.push([el, el.getBoundingClientRect()]);
  }
  // 2.5.8: an undersized target passes when a 24px circle on its centre touches no other target or undersized circle
  const small = ([, r]) => r.width < 23.5 || r.height < 23.5;
  const centre = (r) => [r.left + r.width / 2, r.top + r.height / 2];
  const gap = ([x, y], r) => Math.hypot(Math.max(r.left - x, 0, x - r.right), Math.max(r.top - y, 0, y - r.bottom));
  for (const t of targets.slice(0, 2000)) {
    if (!small(t)) continue;
    const c = centre(t[1]);
    const near = targets.some((u) => u !== t && !u[0].contains(t[0]) && !t[0].contains(u[0])
      && (gap(c, u[1]) < 12 || (small(u) && Math.hypot(c[0] - centre(u[1])[0], c[1] - centre(u[1])[1]) < 24)));
    if (near) out.small.push([name(t[0]), Math.round(t[1].width), Math.round(t[1].height)]);
  }
  for (const img of Array.from(document.images)) {
    const role = img.getAttribute('role');
    if (!img.hasAttribute('alt') && !['presentation', 'none'].includes(role) && !img.getAttribute('aria-label')
        && !img.getAttribute('aria-labelledby') && shown(img) && !muted(img)) {
      out.alt.push([name(img), (img.getAttribute('src') || '').split('/').pop().slice(0, 60)]);
    }
  }
  const pad = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
  const rgba = (c) => {  // [r, g, b, a]; a colour the regex cannot read — drawn on a 1px canvas
    const m = c.match(/^rgba?\(([\d.]+),\s*([\d.]+),\s*([\d.]+)(?:,\s*([\d.]+))?\)$/);
    if (m) return [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : +m[4]];
    pad.clearRect(0, 0, 1, 1);
    pad.fillStyle = c;
    pad.fillRect(0, 0, 1, 1);
    const d = pad.getImageData(0, 0, 1, 1).data;
    return [d[0], d[1], d[2], d[3] / 255];
  };
  const over = (top, under) => [0, 1, 2].map((i) => top[i] * top[3] + under[i] * (1 - top[3])).concat(1);
  const dark = /dark/.test(getComputedStyle(de).colorScheme)
    && (!/light/.test(getComputedStyle(de).colorScheme) || matchMedia('(prefers-color-scheme: dark)').matches);
  const canvas = dark ? [18, 18, 18, 1] : [255, 255, 255, 1];
  const backdrop = (el) => {  // null — an image or gradient behind the text: not computed
    const layers = [];
    for (let p = el; p; p = p.parentElement) {
      const cs = getComputedStyle(p);
      if (cs.backgroundImage !== 'none') return null;
      const c = rgba(cs.backgroundColor);
      if (c[3] > 0) layers.push(c);
      if (c[3] >= 1) break;
    }
    return layers.reverse().reduce((under, top) => over(top, under), canvas);
  };
  const lum = (c) => {
    const [r, g, b] = c.slice(0, 3).map((v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const hex = (c) => '#' + c.slice(0, 3).map((v) => Math.round(v).toString(16).padStart(2, '0')).join('');
  for (const el of Array.from(body ? body.querySelectorAll('*') : [])) {
    if (['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'OPTION'].includes(el.tagName)) continue;
    if (!Array.from(el.childNodes).some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
    if (!shown(el) || hiddenText(el) || el.closest(':disabled, [aria-disabled=true]')) continue;
    const cs = getComputedStyle(el), fg = rgba(cs.color);
    if (fg[3] === 0) continue;
    const bg = backdrop(el);
    if (!bg) continue;
    const ink = over(fg, bg), [hi, lo] = [lum(ink), lum(bg)].sort((x, y) => y - x);
    const ratio = (hi + 0.05) / (lo + 0.05), size = parseFloat(cs.fontSize);
    const need = size >= 24 || (size >= 18.66 && parseInt(cs.fontWeight, 10) >= 700) ? 3 : 4.5;
    if (ratio < need) out.contrast.push([name(el), Math.floor(ratio * 100) / 100, need, hex(ink), hex(bg)]);
  }
  return out;
}"""

# the rules look.py checks itself are off in axe: one defect — one finding
AXE_RUN = """() => axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']},
                                     rules: {'color-contrast': {enabled: false}, 'image-alt': {enabled: false},
                                             'html-has-lang': {enabled: false}, 'button-name': {enabled: false},
                                             'link-name': {enabled: false}, 'target-size': {enabled: false},
                                             'label': {enabled: false}, 'select-name': {enabled: false},
                                             'aria-input-field-name': {enabled: false}},
                                     resultTypes: ['violations']})
  .then((r) => r.violations.map((v) => [v.id, v.impact || '', v.nodes.length, v.help || '']))"""


def say(text: str, log: list) -> None:
    print(text, flush=True)
    log.append(text)


def not_run(why: str) -> int:
    print(f"look: not run — {why}", flush=True)
    return 2


def fill(cmd: str, project: Path) -> str:
    q = "'" + str(project).replace("'", "'\\''") + "'"
    return cmd.replace("{DF}", str(DF)).replace("<project root>", q)


def app_config(project: Path) -> dict:
    """`ui_app` of `.jdi/settings.json` over the first `ui.app` command answering a JSON object."""
    import settings  # noqa: PLC0415 — the settings file's owner
    from manifest import project_slot  # noqa: PLC0415
    base = {}
    for cmd in project_slot(project, SLOT):
        try:
            r = subprocess.run(fill(cmd, project), shell=True, cwd=project, capture_output=True, text=True, timeout=60)
            v = json.loads((r.stdout.strip().splitlines() or ["{}"])[-1])
        except (subprocess.TimeoutExpired, ValueError, OSError):
            continue
        if isinstance(v, dict) and v:
            base = v
            break
    own = {k: v for k, v in settings.section(project, SETTINGS).items() if v not in (None, "")}
    if "url" in own and "ready" not in own:
        base.pop("ready", None)  # the slot's readiness belongs to the slot's URL
    if own:
        base.pop("reason", None)
    return {**base, **own}


def allowed(url: str, project: Path, stand: str | None) -> str | None:
    """None — the URL may be opened; else why not."""
    u = urlsplit(url)
    if u.scheme == "about" and url in ("about:blank", "about:srcdoc"):
        return None
    if u.scheme == "file":
        p = Path(unquote(u.path)).resolve()
        return None if p == project or project in p.parents else f"{url} — a file outside the project"
    if u.scheme not in ("http", "https"):
        return f"{url[:80]} — only http(s) on localhost or the project's stand, or file:// inside the project"
    host = (u.hostname or "").lower()
    if host in LOCAL or host.endswith(".localhost"):
        return None
    if stand and host == (urlsplit(stand).hostname or "").lower():
        return None
    return f"{url[:80]} — host {host} is not localhost and not the stand (`{SETTINGS}.stand` of .jdi/settings.json)"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **kw):  # a 3xx answer means the server is up; never follow it to another host
        return None


def answers(url: str) -> bool:
    """The server answers (any status below 500, a redirect not followed); no proxy, a local self-signed certificate
    accepted."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=ctx),
                                         _NoRedirect())
    try:
        with opener.open(url, timeout=2) as r:
            return r.status < 500
    except urllib.error.HTTPError as e:
        return e.code < 500
    except (urllib.error.URLError, OSError, ValueError):
        return False


def port_open(url: str) -> bool:
    u = urlsplit(url)
    try:
        port = u.port or (443 if u.scheme == "https" else 80)
    except ValueError:
        return False
    try:
        with socket.create_connection((u.hostname or "localhost", port), timeout=1):
            return True
    except OSError:
        return False


class App:
    """The app the check started: its whole process group stopped on exit, the leader gone or not."""

    def __init__(self):
        self.proc = None
        self.log = None

    def start(self, cmd: str, cwd: Path, log: Path) -> None:
        self.log = log.open("w", encoding="utf-8")
        env = dict(os.environ, BROWSER="none", CI="1")  # no browser window from the dev server, no interactive prompts
        self.proc = subprocess.Popen(cmd, shell=True, cwd=cwd, stdout=self.log, stderr=subprocess.STDOUT,
                                     stdin=subprocess.DEVNULL, start_new_session=True, env=env)

    def group_alive(self) -> bool:
        self.proc.poll()  # reap the leader: a zombie keeps the group
        try:
            os.killpg(self.proc.pid, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return True

    def stop(self) -> None:
        if self.proc:
            for sig, wait in ((signal.SIGTERM, STOP_WAIT), (signal.SIGKILL, 2)):
                if not self.group_alive():
                    break
                try:
                    os.killpg(self.proc.pid, sig)
                except (ProcessLookupError, PermissionError):
                    break
                end = time.monotonic() + wait
                while self.group_alive() and time.monotonic() < end:
                    time.sleep(0.1)
        if self.log:
            self.log.close()


def masked(line: str) -> str:
    """A log line fit to print: the framework's mask (`tools/parallel/parallel.py`), then any line still naming a secret
    — hidden whole."""
    try:
        sys.path.insert(0, str(DF / "tools" / "parallel"))
        from parallel import mask  # noqa: PLC0415
        line = mask(line)
    except Exception:  # noqa: BLE001 — no mask available: the line test below still hides it
        pass
    rest = re.sub(r"(?i)\w*(?:password|passwd|token|secret|api[_-]?key|key)\w*=\*\*\*", "", line)
    if re.search(r"(?i)(password|passwd|token|secret|api[_-]?key|\bkey=)", rest):
        return "<line hidden: may hold a secret>"
    return line


def tail(path: Path, n: int = 8) -> str:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    return "\n".join("  " + masked(x)[:200] for x in lines[-n:])


def page_name(path: str) -> str:
    """The screenshot name of a path: readable, plus a short hash of the full path and query when the name loses them
    (`/orders?tab=1` and `?tab=2`, `/a/b` and `/a-b`)."""
    u = urlsplit(path)
    raw = u.path.strip("/")
    if u.scheme == "file":
        raw = Path(unquote(u.path)).name
    name = re.sub(r"[^\w.-]+", "-", raw).strip("-")[:60] or "home"
    if u.query or u.fragment or (raw and name != raw):
        name += "-" + hashlib.sha1(path.encode()).hexdigest()[:6]
    return name


def check_steps(steps) -> str | None:
    if not isinstance(steps, list) or not steps:
        return "the scenario is not a list of steps"
    for i, s in enumerate(steps, 1):
        acts = [a for a in ACTIONS if isinstance(s, dict) and a in s]
        if len(acts) != 1:
            return f"step {i}: one of {', '.join(ACTIONS)} needed"
        a = acts[0]
        if a in ("click", "fill", "wait") and not locator_ok(s[a]):
            return f"step {i}: {a} — a locator ({', '.join(LOCATORS)} or a CSS string) needed"
        if a == "press" and "on" in s and not locator_ok(s["on"]):
            return f"step {i}: press on — a locator needed"
        if a == "wait" and s.get("state", "visible") not in WAIT_STATES:
            return f"step {i}: wait state — one of {', '.join(WAIT_STATES)}"
        if a == "fill" and not isinstance(s.get("value"), str):
            return f"step {i}: fill — \"value\" needed"
        if a in ("open", "shot", "press") and not isinstance(s[a], str):
            return f"step {i}: {a} — a string needed"
    return None


def locator_ok(spec) -> bool:
    return (isinstance(spec, str) and bool(spec)) or (isinstance(spec, dict) and sum(k in spec for k in LOCATORS) == 1)


def locate(page, spec, exact: bool | None = None):
    if isinstance(spec, str):
        return page.locator(spec)
    ex = bool(spec.get("exact")) if exact is None else exact
    if "role" in spec:
        return page.get_by_role(spec["role"], name=spec.get("name"), exact=ex)
    if "label" in spec:
        return page.get_by_label(spec["label"], exact=ex)
    if "placeholder" in spec:
        return page.get_by_placeholder(spec["placeholder"], exact=ex)
    if "testid" in spec:
        return page.get_by_test_id(spec["testid"])
    if "text" in spec:
        return page.get_by_text(spec["text"], exact=ex)
    return page.locator(spec["css"])


EDITABLE = "input:not([type=button]):not([type=submit]):not([type=reset]), textarea, select, [contenteditable]:not([contenteditable=false])"


def element(page, spec, editable: bool = False):
    """The element of a step. A text match is loose (a part, any case); several loose — the one exact match, or for `fill`
    the one editable among them: the label «Password *» also matches the button «Show or hide password»."""
    loc = locate(page, spec)
    if isinstance(spec, dict) and not spec.get("exact") and any(spec.get(k) for k in ("name", "label", "placeholder", "text")):
        loc.first.wait_for(state="attached")
        if loc.count() > 1:
            for narrow in (locate(page, spec, exact=True), loc.and_(page.locator(EDITABLE)) if editable else None):
                if narrow is not None and narrow.count() == 1:
                    return narrow
    return loc


def describe(step: dict) -> str:
    a = next(x for x in ACTIONS if x in step)
    v = step[a]
    return f"{a} {v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)}"[:80]


class Watch:
    """Console and network events of one context, collected until `take`; duplicates — per window between actions."""

    def __init__(self, base: str):
        self.base = base
        self.console, self.failed, self.blocked, self.dups = [], [], [], []
        self.requests = {}
        self.open = set()  # requests in flight, without long-lived streams (SSE, WebSocket)

    def short(self, url: str) -> str:
        b = urlsplit(self.base)
        u = urlsplit(url)
        s = url[len(f"{b.scheme}://{b.netloc}"):] if (u.scheme, u.netloc) == (b.scheme, b.netloc) else url
        return s[:120]

    def attach(self, page):
        page.on("console", lambda m: m.type == "error" and not m.text.startswith("Failed to load resource")
                and self.console.append(m.text.strip().splitlines()[0][:160] if m.text.strip() else "(empty)"))
        page.on("pageerror", lambda e: self.console.append(("uncaught: " + (str(e).strip().splitlines() or [""])[0])[:160]))
        page.on("response", self.answered)
        page.on("request", lambda r: self.started(r, page))
        page.on("requestfinished", lambda r: self.open.discard(r))  # an answered one — also on `response` (below)
        page.on("requestfailed", lambda r: self.open.discard(r))
        page.on("requestfailed", lambda r: (r.failure or "") not in ("net::ERR_ABORTED", "net::ERR_BLOCKED_BY_CLIENT")
                and self.failed.append(f"{r.method} {fold(self.short(r.url))} — {r.failure or 'failed'}"))

    def started(self, r, page):
        """In flight — every request but a live stream (SSE, WebSocket). Requests of a page left get no end event: a new
        document of the main frame (its navigation request; not pushState/replaceState) starts the count again."""
        if r.is_navigation_request() and r.frame == page.main_frame:
            self.open.clear()
        if r.resource_type not in ("eventsource", "websocket"):
            self.open.add(r)

    def answered(self, r):
        """A failed response — `failed-request`; a successful fetch/XHR — its time, for `duplicate-request` (a retry of
        a failed one is not a duplicate)."""
        self.open.discard(r.request)
        if r.status >= 400:
            self.failed.append(f"{r.request.method} {fold(self.short(r.url))} → {r.status}")
        elif r.request.resource_type in ("fetch", "xhr"):
            self.requests.setdefault(f"{r.request.method} {self.short(r.url)}", []).append(time.monotonic())

    def action(self):
        """An action (open, click, fill, press) starts a new window: a refetch after it is not a duplicate."""
        for k, ts in self.requests.items():
            n = 1 + sum(1 for a, b in zip(ts, ts[1:]) if (b - a) * 1000 < DUP_MS)
            if n > 1:
                self.dups.append(f"{k} ×{n}")
        self.requests = {}

    def take(self) -> list[tuple[str, str]]:
        self.action()
        out = [("console-error", c) for c in dict.fromkeys(self.console)]
        n = {f: self.failed.count(f) for f in self.failed}
        out += [("failed-request", f + (f" ×{k}" if k > 1 else "")) for f, k in n.items()]
        out += [("step-failed", f"navigation blocked: {b}") for b in dict.fromkeys(self.blocked)]
        out += [("duplicate-request", d) for d in dict.fromkeys(self.dups)]
        self.console, self.failed, self.blocked, self.dups = [], [], [], []
        return out

    def reset(self):
        self.take()  # events of the previous page are dropped


ID = re.compile(r"/(?:[0-9]+|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})(?=/|$)")


def fold(url: str) -> str:
    """Number and UUID segments of the path → `{id}` (the query kept): /users/1/avatar … /users/8/avatar — one line ×8."""
    path, q, query = url.partition("?")
    return ID.sub("/{id}", path) + q + query


def dom_findings(page, axe: str | None = None) -> list[tuple[str, str]]:
    try:
        d, a = page.evaluate(DOM), page.evaluate(A11Y)
    except Exception as e:  # noqa: BLE001 — a page that closed or navigated mid-check: say so, not crash
        return [("step-failed", f"page checks did not run: {str(e).splitlines()[0][:120]}")]
    out = []
    if d["scroll"]:
        out.append(("horizontal-scroll", f"page {d['scroll'][0]}px wide in a {d['scroll'][1]}px window"))
    out += [("broken-image", f"{n} — {src[:100]}") for n, src in d["images"]]
    out += [("off-screen", f"{n} — right edge {r}px, window {w}px") for n, r, w in d["off"]]
    out += [("clipped-text", f"{n} — text {s}px in {c}px") for n, s, c in d["clipped"]]
    return out + a11y_findings(a) + (axe_findings(page, axe) if axe else [])


def a11y_findings(a: dict) -> list[tuple[str, str]]:
    out = [] if a["lang"] else [("html-lang-missing", "<html> without lang")]
    out += [("img-alt-missing", f"{n} {src} — no alt (alt=\"\" — decorative)") for n, src in a["alt"]]
    out += [("control-name-missing", f"{n} — no accessible name" + (f" (placeholder «{ph}» is not a name)" if ph else ""))
            for n, ph in a["names"]]
    out += [("target-too-small", f"{n} — {w}×{h}px, under 24×24 and its 24px circle touches another target") for n, w, h in a["small"]]
    out += [("contrast-below-aa", f"{n} — {r}:1, needs {need}:1 ({fg} on {bg})") for n, r, need, fg, bg in a["contrast"]]
    return out


def axe_source(project: Path) -> str | None:
    p = Path(os.environ.get("DF_AXE") or project / AXE)
    try:
        return p.read_text(encoding="utf-8") if p.is_file() else None
    except OSError:
        return None


def axe_findings(page, src: str) -> list[tuple[str, str]]:
    try:
        if not page.evaluate("() => typeof axe !== 'undefined'"):
            page.evaluate(src)  # through the devtools protocol: the page's CSP stays on, its violations still reported
        rows = page.evaluate(AXE_RUN)
    except Exception as e:  # noqa: BLE001 — a page that blocks the script: say so, not crash
        return [("step-failed", f"axe did not run: {str(e).splitlines()[0][:120]}")]
    return [("axe-violation", f"{rule}: {n} node{'s' if n != 1 else ''} ({impact}) — {about[:80]}")
            for rule, impact, n, about in rows]


def settle(page, watch: Watch) -> str | None:
    """Wait until no request is in flight for 500 ms (a live stream — SSE, WebSocket — not counted), at most
    IDLE_TIMEOUT: a page that never settles is checked as is. A page closed or crashed — its error."""
    end, quiet = time.monotonic() + IDLE_TIMEOUT / 1000, None
    try:
        while time.monotonic() < end:
            if watch.open:
                quiet = None
            elif quiet is None:
                quiet = time.monotonic()
            elif time.monotonic() - quiet >= 0.5:
                return None
            page.wait_for_timeout(100)
    except Exception as e:  # noqa: BLE001 — Playwright raises its own Error for a closed page
        return f"page gone: {(str(e).strip().splitlines() or [type(e).__name__])[0][:120]}"
    return None


def shoot(page, path: Path) -> None:
    h = page.evaluate("() => Math.max(document.documentElement.scrollHeight, document.body ? document.body.scrollHeight : 0)")
    w = page.viewport_size["width"]
    page.screenshot(path=str(path), full_page=True, clip={"x": 0, "y": 0, "width": w, "height": min(max(h, 1), SHOT_MAX)})


def guard_routes(ctx, watch: Watch, project: Path, stand) -> None:
    """Every navigation of the context (a redirect, a link, a popup) to a host not allowed — aborted and noted."""
    def handle(route, request):
        if request.is_navigation_request() and allowed(request.url, project, stand):
            watch.blocked.append(request.url[:100])
            route.abort("blockedbyclient")
        else:
            route.continue_()
    ctx.route("**/*", handle)


def browse(base: str, pages: list[str], steps, widths: list[int], out: Path, project: Path, stand,
           dark: bool = False, axe: str | None = None) -> tuple[dict, list[str]]:
    """{(page, tag, text): [widths]} and the screenshot files; raises RuntimeError — not run."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise RuntimeError("no Python Playwright: python3 -m pip install playwright && python3 -m playwright install chromium")
    found, shots = {}, []
    is_file = base.startswith("file:")

    def add(name, width, items):
        for tag, text in items:
            ws = found.setdefault((name, tag, text), [])
            if width not in ws:
                ws.append(width)

    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(headless=True)
        except Exception as e:  # noqa: BLE001 — Playwright raises its own Error for a missing browser
            first = str(e).strip().splitlines()[0][:160] if str(e).strip() else type(e).__name__
            raise RuntimeError(f"Chromium did not start ({first}): python3 -m playwright install chromium")
        try:
            for width in widths:
                ctx = browser.new_context(viewport={"width": width, "height": HEIGHTS.get(width, 900)}, ignore_https_errors=True,
                                          color_scheme="dark" if dark else "light")
                watch = Watch(base)
                guard_routes(ctx, watch, project, stand)
                page = ctx.new_page()
                page.set_default_timeout(STEP_TIMEOUT)
                watch.attach(page)

                def away():  # the page is on a host not allowed: no screenshot of it
                    why = allowed(page.url, project, stand)
                    return f"the page is at {page.url[:100]} — not checked" if why else None

                def snap(name):
                    try:
                        gone = settle(page, watch) or away()
                    except Exception as e:  # noqa: BLE001 — a page gone mid-check: a finding, not a crash of the run
                        gone = f"page gone: {(str(e).strip().splitlines() or [type(e).__name__])[0][:120]}"
                    if gone:
                        add(name, width, [("step-failed", gone)] + watch.take())
                        return False
                    p = out / f"{name}-{width}{'-dark' if dark else ''}.png"
                    try:
                        shoot(page, p)
                        shots.append(p.name)
                    except Exception as e:  # noqa: BLE001
                        add(name, width, [("step-failed", f"screenshot: {str(e).splitlines()[0][:120]}")])
                    add(name, width, dom_findings(page, axe) + watch.take())
                    return True

                if steps is None:
                    for path in pages:
                        target = base if is_file else urljoin(base, path)
                        name = page_name(target if is_file else path)
                        watch.reset()
                        try:
                            page.goto(target, wait_until="load", timeout=OPEN_TIMEOUT)
                        except Exception as e:  # noqa: BLE001
                            add(name, width, [("failed-request", f"open {path}: {str(e).splitlines()[0][:120]}")] + watch.take())
                            continue
                        snap(name)
                else:
                    run = steps if "open" in steps[0] else [{"open": base}] + steps
                    name, shot_taken = "home", False
                    for i, s in enumerate(run, 1):
                        try:
                            if "shot" not in s and "wait" not in s:
                                if "open" not in s:
                                    gone = settle(page, watch)  # a user acts on a settled page: its load requests stay in their window
                                    if gone:
                                        raise RuntimeError(gone)
                                watch.action()
                            if "open" in s:
                                target = urljoin(base, s["open"])
                                why = allowed(target, project, stand)
                                if why:
                                    raise RuntimeError(why)
                                name = page_name(target if target.startswith("file:") else s["open"])
                                page.goto(target, wait_until="load", timeout=OPEN_TIMEOUT)
                            elif "click" in s:
                                element(page, s["click"]).click()
                            elif "fill" in s:
                                element(page, s["fill"], editable=True).fill(s["value"])
                            elif "press" in s:
                                (element(page, s["on"]).press if "on" in s else page.keyboard.press)(s["press"])
                            elif "wait" in s:
                                state = s.get("state", "visible")
                                (element(page, s["wait"]) if state == "visible" else locate(page, s["wait"])).wait_for(state=state)
                            elif "shot" in s:
                                name = re.sub(r"[^\w.-]+", "-", s["shot"]).strip("-") or f"step{i}"
                                if not snap(name):
                                    break
                                shot_taken = True
                            gone = away()
                            if gone:
                                raise RuntimeError(gone)
                        except Exception as e:  # noqa: BLE001 — a step that did not run: a finding, the rest skipped
                            add(name, width, [("step-failed", f"step {i} ({describe(s)}): {str(e).strip().splitlines()[0][:120]}")])
                            break
                    else:
                        if not shot_taken:
                            snap("end")
                    left = watch.take()
                    if left:
                        add(name, width, left)
                ctx.close()
        finally:
            browser.close()
    return found, shots


def blob(p: Path) -> str:
    """The git blob id of a file's content (`git hash-object`): a tracked file and the same content untracked — one key."""
    try:
        data = p.read_bytes()
    except OSError:
        return "gone"
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def scope_files(project: Path, scope: Path, task: str | None) -> dict[str, str]:
    """path → blob id of the files the check sees: the client folder — tracked ones from the index, changed and
    untracked ones from their content (outside git — all from content); the task's mockups `{TASKS}/<KEY>/design/`;
    task folders (both layouts) are not the client's files."""
    import workdir  # noqa: PLC0415 — the task folders' owner
    out, tasks = {}, workdir.task_prefixes()
    git = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=scope, capture_output=True, text=True)
    if git.returncode == 0:
        spec = ["--", ".", ":!.jdi"] + [":!" + t.rstrip("/") for t in tasks]
        staged = subprocess.run(["git", "ls-files", "-s"] + spec, cwd=scope, capture_output=True, text=True).stdout
        for line in staged.splitlines():
            meta, _, f = line.partition("\t")
            out[f] = (meta.split() + ["", ""])[1]
        changed = subprocess.run(["git", "diff", "--name-only", "--relative"] + spec, cwd=scope, capture_output=True, text=True).stdout
        new = subprocess.run(["git", "ls-files", "-o", "--exclude-standard"] + spec, cwd=scope, capture_output=True, text=True).stdout
        for f in changed.splitlines() + new.splitlines():
            out[f] = blob(scope / f)
    else:
        for p in sorted(scope.rglob("*")):
            rel = p.relative_to(scope)
            if p.is_file() and not SKIP_DIRS & set(rel.parts) and not rel.as_posix().startswith(tasks):
                out[rel.as_posix()] = blob(p)
    if task:
        design = workdir.task_dir(project, task) / "design"
        for p in sorted(design.rglob("*")) if design.is_dir() else []:
            if p.is_file():
                out[":design/" + p.relative_to(design).as_posix()] = blob(p)
    return out


def tree_state(project: Path, scope: Path, task: str | None) -> str:
    h = hashlib.sha1()
    for f, key in sorted(scope_files(project, scope, task).items()):
        h.update(f"{f}\0{key}\n".encode())
    return h.hexdigest()[:16]


def client_scope(project: Path, app: dict) -> Path:
    cwd = (project / str(app.get("cwd") or ".")).resolve()
    return cwd if (cwd == project or project in cwd.parents) and cwd.is_dir() else project


def runs(root: Path) -> list[tuple[str, str, Path]]:
    """(key — "" without one, stamp, folder) of the run folders, oldest first."""
    out = []
    for p in root.iterdir() if root.is_dir() else []:
        m = RUN_DIR.match(p.name)
        if p.is_dir() and m:
            out.append((m.group("key") or "", p.name[len(m.group("key") or "") + bool(m.group("key")):], p))
    return sorted(out, key=lambda r: (r[1], r[2].stat().st_mtime))


def last_run(project: Path, task: str) -> int:
    mine = [p for k, _, p in runs(project / ".jdi" / "tmp" / "look") if k == task and (p / "run.json").is_file()]
    if not mine:
        print(f"look: no run for {task} in .jdi/tmp/look/ — the screens of the task are not visually checked")
        return 2
    d = mine[-1]
    meta = json.loads((d / "run.json").read_text(encoding="utf-8"))
    scope = project / meta.get("scope", ".")
    same = meta.get("tree") == tree_state(project, scope if scope.is_dir() else project, task)
    counts = ", ".join(f"{k} {v}" for k, v in meta.get("counts", {}).items()) or "no findings"
    print(f"look: last run for {task} — {d.relative_to(project)}/ at {meta.get('time')}, exit {meta.get('code')}, {counts}; "
          f"content: {'the current one' if same else 'changed since — run again'}")
    print(f"pages: {', '.join(meta.get('pages', []))}; widths: {', '.join(map(str, meta.get('widths', [])))}; "
          f"screenshots: {len(meta.get('shots', []))}")
    return 0 if same else 1


def prune(root: Path) -> None:
    by_key = {}
    for k, _, p in runs(root):
        by_key.setdefault(k, []).append(p)
    for folders in by_key.values():
        for old in folders[:-KEEP_RUNS]:
            for f in old.iterdir():
                f.unlink()
            old.rmdir()


def run_folder(root: Path, task: str | None) -> Path:
    base = (f"{task}-" if task else "") + datetime.now().strftime("%Y%m%d-%H%M%S")
    out, n = root / base, 1
    while out.exists():
        out, n = root / f"{base}-{n}", n + 1
    return out


def need() -> int:
    """`look.py need` — is Chromium for Playwright here: 0 — the machine registry's `chromium` row (section «tools») is ok and
    its file exists, or the probe found `chromium.executable_path` (the row is written); 1 — not, one line with the reason
    (`ModuleNotFoundError: …` without Playwright, `no Chromium (playwright install chromium)` without the browser)."""
    sys.path.insert(0, str(DF / "tools" / "data"))
    try:
        import jdi_machine  # noqa: PLC0415 — the machine registry
    except ImportError:
        jdi_machine = None
    row = None
    try:
        row = jdi_machine.tool("chromium") if jdi_machine else None
    except OSError:
        pass
    if row and row.get("ok") and row.get("path") and Path(row["path"]).exists():
        return 0

    def put(ok: bool, path: Optional[str] = None) -> None:
        """The probe's verdict into the row (ok or not, a fresh `checked`); a registry that cannot be written does not fail it."""
        try:
            from importlib.metadata import version  # noqa: PLC0415
            try:
                ver = version("playwright")
            except Exception:  # noqa: BLE001 — no Playwright package: no version
                ver = None
            if jdi_machine:
                jdi_machine.put_tool("chromium", ok, ver, path)
        except Exception:  # noqa: BLE001
            pass

    try:
        from playwright.sync_api import sync_playwright  # noqa: PLC0415
    except ImportError:
        print("ModuleNotFoundError: No module named 'playwright'")
        put(False)
        return 1
    try:
        with sync_playwright() as pw:
            path = pw.chromium.executable_path
    except Exception as e:  # noqa: BLE001 — Playwright raises its own Error
        print(f"no Chromium ({(str(e).strip().splitlines() or [type(e).__name__])[0][:120]})")
        put(False)
        return 1
    if not path or not Path(path).exists():
        print("no Chromium (playwright install chromium)")
        put(False, path or None)
        return 1
    put(True, path)
    return 0


def main() -> int:
    if sys.argv[1:2] == ["need"]:
        return need()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--url")
    ap.add_argument("--path", action="append", default=[])
    ap.add_argument("--widths", default=WIDTHS)
    ap.add_argument("--scenario")
    ap.add_argument("--task")
    ap.add_argument("--out")
    ap.add_argument("--no-start", action="store_true")
    ap.add_argument("--timeout", type=int)
    ap.add_argument("--last", action="store_true")
    ap.add_argument("--dark", action="store_true")
    a = ap.parse_args()
    project = Path(a.project).resolve()
    if not project.is_dir():
        return not_run(f"{project} is not a folder")
    if a.task:
        import workdir  # noqa: PLC0415 — the task key rule's owner
        try:
            workdir.check_key(a.task)
        except ValueError:
            return not_run(f"--task {a.task} — letters, digits, «.», «_», «-» (not «.» or «..»)")
    if a.last:
        return last_run(project, a.task) if a.task else not_run("--last needs --task")
    try:
        widths = [int(w) for w in a.widths.split(",") if w.strip()]
    except ValueError:
        return not_run(f"--widths {a.widths} — numbers separated by commas")
    if not widths or any(w < 200 or w > 4000 for w in widths):
        return not_run("--widths — from 200 to 4000 px")
    steps = None
    if a.scenario:
        if a.path:
            return not_run("--path and --scenario — one of them")
        try:
            data = json.loads(Path(a.scenario).read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            return not_run(f"scenario {a.scenario}: {e}")
        steps = data.get("steps") if isinstance(data, dict) else data
        why = check_steps(steps)
        if why:
            return not_run(f"scenario {a.scenario}: {why}")
    app = app_config(project)
    url = a.url or app.get("url")
    if not url:
        extra = f" ({app['reason']})" if app.get("reason") else ""
        return not_run(f"no app URL: pass --url, or set `{SETTINGS}.url` in .jdi/settings.json (slot {SLOT} gave none{extra})")
    if "://" not in url:
        url = "http://" + url  # `localhost:5173` — http
    stand = app.get("stand")
    why = allowed(url, project, stand)
    if why:
        return not_run(why)
    for p in a.path:
        why = allowed(urljoin(url, p), project, stand)
        if why:
            return not_run(why)
    ready = urljoin(url, (app.get("ready") if app.get("url") == url else None) or url)
    why = None if url.startswith("file:") else allowed(ready, project, stand)
    if why:
        return not_run(f"ready: {why}")
    pages = a.path or ["/"]
    root = project / ".jdi" / "tmp" / "look"
    out = Path(a.out).resolve() if a.out else run_folder(root, a.task)
    out.mkdir(parents=True, exist_ok=True)
    scope = client_scope(project, app)

    sys.path.insert(0, str(DF / "tools" / "selfcheck"))
    import selfcheck  # noqa: PLC0415 — the machine slot's owner
    started = App()
    log: list[str] = []
    try:
        with selfcheck.lock(project, "look"):
            if not url.startswith("file:") and not answers(url):
                cmd = app.get("start")
                if a.no_start or not cmd:
                    return not_run(f"nothing answers at {url}" + ("" if a.no_start else
                                   f" and no start command (`{SETTINGS}.start` of .jdi/settings.json or slot {SLOT})"))
                cwd = (project / str(app.get("cwd") or ".")).resolve()
                if not (cwd == project or project in cwd.parents) or not cwd.is_dir():
                    return not_run(f"start folder {app.get('cwd')} — not a folder inside the project")
                limit = a.timeout or int(app.get("timeout") or 120)
                print(f"look: starting `{masked(cmd)}` in {cwd.relative_to(project).as_posix() or '.'}, waiting for {ready} "
                      f"up to {limit} s", flush=True)
                started.start(cmd, cwd, out / "app.log")
                end = time.monotonic() + limit
                while not answers(ready):
                    if not started.group_alive() and not port_open(url):
                        return not_run(f"`{masked(cmd)}` ended with exit {started.proc.returncode} before {ready} answered:\n"
                                       f"{tail(out / 'app.log')}")
                    if time.monotonic() > end:
                        return not_run(f"{ready} did not answer in {limit} s after `{masked(cmd)}`:\n{tail(out / 'app.log')}")
                    time.sleep(0.5)
            t0 = time.monotonic()
            try:
                axe = axe_source(project)
                found, shots = browse(url, pages, steps, widths, out, project, stand, dark=a.dark, axe=axe)
            except RuntimeError as e:
                return not_run(str(e))
    finally:
        started.stop()
    where = out.relative_to(project).as_posix() if project in out.parents else str(out)
    names = sorted({k[0] for k in found} | {re.sub(r"-\d+(?:-dark)?\.png$", "", s) for s in shots})
    say(f"look: {url} — {len(names)} page(s) × widths {','.join(map(str, widths))}{', dark' if a.dark else ''}, "
        f"{time.monotonic() - t0:.0f} s; "
        f"screenshots: {where}/ ({len(shots)})", log)
    if started.proc:
        end = time.monotonic() + 3
        while port_open(url) and time.monotonic() < end:
            time.sleep(0.2)
        if port_open(url):
            say(f"warning: {url} still answers after the started command was stopped — a process outside its group "
                f"(a daemon: `docker compose up -d`, `nohup … &` with setsid); stop it yourself; the start command must "
                f"stay in the foreground", log)
    counts = {}
    for tag in TAGS:
        rows = [(k, w) for k, w in found.items() if k[1] == tag]
        if not rows:
            continue
        counts[tag] = len(rows)
        for (name, _, text), ws in rows[:PER_TAG]:
            say(f"{name}:{','.join(map(str, ws))}: {text} ({tag})", log)
        if len(rows) > PER_TAG:
            say(f"… {tag}: {len(rows) - PER_TAG} more — {where}/look.txt has the list", log)
            log.extend(f"{n}:{','.join(map(str, ws))}: {t} ({tag})" for (n, _, t), ws in rows[PER_TAG:])
    code = 1 if counts else 0
    if len(shots) <= 12:
        say(f"files: {', '.join(shots)}", log)
    say((("findings: " + ", ".join(f"{k} {v}" for k, v in counts.items())) if counts else "findings: none")
        + ("" if axe else "; axe: not installed"), log)
    say("next: open each screenshot (file reading) — layout, states and copy are judged by eye", log)
    (out / "look.txt").write_text("\n".join(log) + "\n", encoding="utf-8")
    (out / "run.json").write_text(json.dumps({"task": a.task, "time": datetime.now().isoformat(timespec="seconds"),
                                              "scope": scope.relative_to(project).as_posix() or ".",
                                              "tree": tree_state(project, scope, a.task), "url": url, "pages": names,
                                              "widths": widths, "dark": a.dark, "shots": shots, "code": code,
                                              "counts": counts},
                                             ensure_ascii=False) + "\n", encoding="utf-8")
    if not a.out:
        prune(root)
    return code


if __name__ == "__main__":
    sys.exit(main())
