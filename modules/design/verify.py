#!/usr/bin/env python3
"""Program check of the UI design step (slot `design.verify`; forms — `results.md`).

  verify.py <project root> <key>
  verify.py --review <path to ux-review.md>   (an assessment outside {TASKS}/, e.g. a system audit's <id>/design.md)
      {TASKS}/<key>/:`ux.md` and `ui.md` have the `## ` sections of results.md (English or Russian heading
      prefixes), «Walkthrough», «Components» and «Hand-off» not empty; `ux.md` «Screens» — every row has a mockup file in `design/` and the states loading, empty,
      error (each listed, or `<state> n/a: <reason>`); `ui.md` present with a «Contrast» table when `ux.md` has screens;
      `design/tokens.json` (and `tokens.<theme>.json` overrides) — DTCG 2025.10: every token has `$value` and a known
      `$type` (own, the group's, or the referenced token's), string or object values (color `{colorSpace, components,
      alpha, hex}`, dimension `{value, unit}`), `$root`, references `{a.b}` resolve without a cycle; `design/tokens.css`
      — `var()` aliases resolved, a color token of the same name as in tokens.json has the same value; `ui.md`
      «Contrast» — every pair (in its «Theme», default — the base tokens) recounted (WCAG 2.x relative luminance, a
      translucent foreground blended over the background, a translucent background — a finding): the written ratio within
      0.1 of the computed one and not below «Need» (3, 4.5 or 7; `4.5:1` allowed); mockups `design/*.html` and
      `design/*.css` except `tokens*.css` — no raw colors in declaration values or `fill`/`stroke`/`color` attributes
      (hex, color functions, named colors; `transparent`, `currentColor`, `inherit` allowed) and no raw `px`/`rem` sizes in
      `font-size`, `margin*`, `padding*`, `gap`, `border*-radius`, `(min-|max-)width/height` (0, `1px`, percentages, `var()`
      and media query conditions allowed), images with `alt`, form
      fields with a label, buttons and links with an accessible name (text, `aria-label`, a child image's `alt`, an
      svg `title`; `aria-hidden` children do not count); a mockup rule that sets both `color` and `background(-color)` to
      one `var()` — the pair has a «Contrast» row (by token name or by both colors); a project token file (`.css`,
      `.scss`, `.less`) named in ui.md «Tokens» — every `--name` of `design/tokens.css` is defined there or written in
      ui.md (short forms `a.b.h1/h2`, `a.b.x`, `y` count); the file not found — «tokens copy: not checked», not a finding.
      `ux-review.md` (an assessment of a built product, `assess.md`) — its `## ` sections («UX» and «Scenarios» not
      empty), a `Mode: code|live` line in «UX», every finding row (`| R1 | … |`) with a tag of the design or `ui.look`
      catalogs and a screen or a file.
Output: `file:line: message` per finding, then a summary line. Exit: 0 — clean, 1 — findings, 2 — no design results
or wrong arguments. Column and section names — English or Russian.
"""
from __future__ import annotations

import json
import math
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

TYPES = {"color", "dimension", "fontFamily", "fontWeight", "duration", "cubicBezier", "number", "shadow", "typography",
         "border", "transition", "gradient", "strokeStyle"}
NEEDS = {3.0, 4.5, 7.0}
STATES = {"loading": ("loading", "загрузка"), "empty": ("empty", "пусто", "пустое"), "error": ("error", "ошибка")}
ALIAS = {"screens": "screens", "экраны": "screens", "contrast": "contrast", "контраст": "contrast",
         "screen": "screen", "экран": "screen", "file": "file", "файл": "file", "states": "states", "состояния": "states",
         "foreground": "fg", "цвет": "fg", "текст": "fg", "background": "bg", "фон": "bg", "ratio": "ratio",
         "контрастность": "ratio", "отношение": "ratio", "need": "need", "нужно": "need", "порог": "need",
         "theme": "theme", "тема": "theme"}
NAMED = set("""aliceblue antiquewhite aqua aquamarine azure beige bisque black blanchedalmond blue blueviolet brown
burlywood cadetblue chartreuse chocolate coral cornflowerblue cornsilk crimson cyan darkblue darkcyan darkgoldenrod
darkgray darkgreen darkgrey darkkhaki darkmagenta darkolivegreen darkorange darkorchid darkred darksalmon darkseagreen
darkslateblue darkslategray darkslategrey darkturquoise darkviolet deeppink deepskyblue dimgray dimgrey dodgerblue
firebrick floralwhite forestgreen fuchsia gainsboro ghostwhite gold goldenrod gray green greenyellow grey honeydew
hotpink indianred indigo ivory khaki lavender lavenderblush lawngreen lemonchiffon lightblue lightcoral lightcyan
lightgoldenrodyellow lightgray lightgreen lightgrey lightpink lightsalmon lightseagreen lightskyblue lightslategray
lightslategrey lightsteelblue lightyellow lime limegreen linen magenta maroon mediumaquamarine mediumblue mediumorchid
mediumpurple mediumseagreen mediumslateblue mediumspringgreen mediumturquoise mediumvioletred midnightblue mintcream
mistyrose moccasin navajowhite navy oldlace olive olivedrab orange orangered orchid palegoldenrod palegreen
paleturquoise palevioletred papayawhip peachpuff peru pink plum powderblue purple rebeccapurple red rosybrown royalblue
saddlebrown salmon sandybrown seagreen seashell sienna silver skyblue slateblue slategray slategrey snow springgreen
steelblue tan teal thistle tomato turquoise violet wheat white whitesmoke yellow yellowgreen""".split())
RAW_FUNC = re.compile(r"\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(", re.I)
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
DECL = re.compile(r"(?<![\w-])([a-zA-Z-]+)\s*:\s*([^;{}]+)")
REF = re.compile(r"^\{([^{}]+)\}$")
COLOR_ATTRS = ("fill", "stroke", "color", "stop-color", "flood-color", "lighting-color")
# required `## ` sections of ux.md / ui.md (results.md «Sections:»): key → (printed name, heading prefixes EN/RU);
# keys in FILLED must hold text before the next `## ` (checklist.md#walkthrough, #handoff, ui.md#components)
SECTIONS = {
    "ux.md": {"users": ("Users and jobs", ("users", "пользователи")), "flows": ("Flows", ("flows", "потоки", "сценарии")),
              "screens": ("Screens", ("screens", "экраны")), "content": ("Content", ("content", "контент", "тексты")),
              "a11y": ("Accessibility", ("accessibility", "доступность")),
              "walkthrough": ("Walkthrough", ("walkthrough", "проверка без пользователей", "проход", "разбор")),
              "questions": ("Open questions", ("open questions", "открытые вопросы", "вопросы"))},
    "ui.md": {"direction": ("Direction", ("direction", "направление")), "tokens": ("Tokens", ("tokens", "токены")),
              "components": ("Components", ("components", "компоненты")), "contrast": ("Contrast", ("contrast", "контраст")),
              "breakpoints": ("Breakpoints", ("breakpoints", "брейкпоинты", "точки перелома", "адаптив")),
              "motion": ("Motion", ("motion", "анимация", "движение")),
              "handoff": ("Hand-off", ("hand-off", "handoff", "передача"))},
    "ux-review.md": {"ux": ("UX", ("ux",)), "context": ("Context", ("context", "контекст")),
                     "scenarios": ("Scenarios", ("scenarios", "сценарии")), "opinion": ("Opinion", ("opinion", "мнение")),
                     "research": ("Research plan", ("research", "план исследований", "исследования")),
                     "notchecked": ("Not checked", ("not checked", "не проверено"))},
}
FILLED = {"walkthrough": "checklist.md#walkthrough", "components": "ui.md#components", "handoff": "checklist.md#handoff",
          "ux": "assess.md", "scenarios": "assess.md#scenarios"}
DF = Path(__file__).resolve().parents[2]
FINDING_ROW = re.compile(r"^\|\s*[A-Z]{1,2}\d+\s*\|")
MODE = re.compile(r"(?i)\b(?:mode|режим)\s*:\s*`?(code|live)\b")
COL = {"tag": ("tag", "category", "vulnerability", "тег", "категория", "уязвимость"), "screen": ("screen", "экран"),
       "file": ("file", "файл")}


def sections(lines: list[str], name: str) -> list[tuple[int, str]]:
    """Findings of the required sections of `name` (ux.md, ui.md or ux-review.md): (line, message) — a missing section at line 1,
    an empty one (no text before the next `## `) at its heading."""
    found: dict[str, tuple[int, bool]] = {}
    cur = None
    for i, ln in enumerate(lines, 1):
        if ln.startswith("## "):
            h = re.sub(r"<[^>]+>", "", ln[3:]).strip().lower()
            cur = next((k for k, (_, pre) in SECTIONS[name].items() if h.startswith(pre)), None)
            if cur and cur not in found:
                found[cur] = (i, False)
            elif cur:
                cur = None
        elif cur and ln.strip() and not ln.startswith("#"):
            found[cur] = (found[cur][0], True)
    out = []
    for k, (title, _) in SECTIONS[name].items():
        if k not in found:
            out.append((1, f"no section «{title}» (results.md, `{name}` «Sections»)"))
        elif k in FILLED and not found[k][1]:
            out.append((found[k][0], f"section «{title}» is empty ({FILLED[k]})"))
    return out


def catalog_tags() -> set[str]:
    """Tags of the catalogs an assessment uses (results.md, `ux-review.md`): the design module's and `ui.look`'s."""
    files = [Path(__file__).resolve().parent / "review-tags.md"]
    sys.path.insert(0, str(DF / "tools" / "modules"))
    import manifest as mf  # noqa: PLC0415 — the one manifest reader
    for _, m, _v in mf.fillers(mf.manifests(tolerant=True, root=DF), "ui.look"):  # its `review.tags`
        if isinstance(m["slots"].get("review.tags"), str):
            files.append(m["_dir"] / m["slots"]["review.tags"])
    tags: set[str] = set()
    for f in files:
        if f.is_file():
            tags |= set(re.findall(r"^\|\s*`([a-z0-9-]+)`\s*\|\s*\[", f.read_text(encoding="utf-8"), re.M))
    return tags


def review_findings(lines: list[str]) -> list[tuple[int, str]]:
    """`ux-review.md` (results.md): a `Mode: code|live` line in «UX»; every finding row (`| R1 | … |`) — a catalog tag
    and a screen or a file."""
    out, head, in_ux, mode = [], None, False, False
    tags = catalog_tags()
    for i, ln in enumerate(lines, 1):
        if ln.startswith("## "):
            in_ux = re.sub(r"<[^>]+>", "", ln[3:]).strip().lower().startswith("ux")
            head = None
            continue
        if in_ux and MODE.search(ln):
            mode = True
        if not ln.lstrip().startswith("|"):
            head = None if not ln.strip() else head
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if head is None:
            head = [next((k for k, v in COL.items() if c.lower() in v), c.lower()) for c in cells]
            continue
        if not FINDING_ROW.match(ln.strip()) or "tag" not in head:
            continue
        row = dict(zip(head, cells))
        tag = row.get("tag", "").strip("` ")
        if tag not in tags:
            out.append((i, f"finding {cells[0]}: tag «{tag}» is not in the design or ui.look catalog (results.md, ux-review.md)"))
        if not (row.get("screen", "").strip("`— -") or row.get("file", "").strip("`— -")):
            out.append((i, f"finding {cells[0]}: no screen and no file — the evidence (assess.md#findings)"))
    if not mode:
        out.append((1, "«UX» has no `Mode: code` or `Mode: live` line (approaches/process/ui-view.md)"))
    return out


def table(lines: list[str], section: str) -> list[tuple[int, dict]] | None:
    """Rows of the first table under the `## <section>` heading: (line, {column alias: cell}); None — no such heading."""
    rows, head, inside, found = [], None, False, False
    for i, ln in enumerate(lines, 1):
        if ln.startswith("## "):
            inside = ALIAS.get(ln[3:].strip().lower()) == section
            found |= inside
            head = None
            continue
        if not inside or not ln.lstrip().startswith("|"):
            if inside and head and rows and not ln.strip():
                break
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if head is None:
            head = [ALIAS.get(c.lower(), c.lower()) for c in cells]
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        rows.append((i, dict(zip(head, cells))))
    return rows if found else None


def flatten(node, path=(), gtype=None, out=None):
    """DTCG groups → {name: {"$value", "$type"}}; `$root` is the group's own token."""
    out = {} if out is None else out
    if isinstance(node, dict):
        gtype = node.get("$type", gtype)
        if "$value" in node:
            out[".".join(path)] = {"$value": node["$value"], "$type": node.get("$type", gtype)}
            return out
        for k, v in node.items():
            if k == "$root":
                flatten(v, path, gtype, out)
            elif not k.startswith("$"):
                flatten(v, path + (k,), gtype, out)
    return out


def target(name: str, tokens: dict, seen=()) -> str | None:
    """The token a name ends at after references; None — missing or a cycle."""
    if name in seen or name not in tokens:
        return None
    v = tokens[name]["$value"]
    m = REF.match(v) if isinstance(v, str) else None
    return target(m.group(1), tokens, seen + (name,)) if m else name


def value_text(v) -> str | None:
    """A DTCG color value as CSS text: string, or object {colorSpace, components, alpha, hex}."""
    if isinstance(v, str):
        return v
    if isinstance(v, dict):
        a = v.get("alpha", 1)
        if v.get("hex") and a in (1, 1.0, None):
            return v["hex"]
        cs, c = v.get("colorSpace"), v.get("components")
        if cs == "srgb" and isinstance(c, list) and len(c) == 3:
            return f"rgb({c[0] * 255} {c[1] * 255} {c[2] * 255} / {a})"
        if cs == "oklch" and isinstance(c, list) and len(c) == 3:
            return f"oklch({c[0]} {c[1]} {c[2]} / {a})"
        if v.get("hex"):
            return v["hex"]
    return None


def rgba(text: str) -> tuple[float, float, float, float] | None:
    """A CSS color → gamma-encoded sRGB 0..1 and alpha (hex, rgb(), oklch()); None — not understood."""
    t = text.strip().lower()
    m = re.fullmatch(r"#([0-9a-f]{3,8})", t)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) not in (6, 8):
            return None
        a = int(h[6:8], 16) / 255 if len(h) == 8 else 1.0
        return (*[int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], a)
    m = re.fullmatch(r"rgba?\(\s*([\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)\s*(?:[,/]\s*([\d.]+)(%?))?\s*\)", t)
    if m:
        a = 1.0 if m.group(4) is None else float(m.group(4)) / (100 if m.group(5) else 1)
        return (*[min(255.0, float(x)) / 255 for x in m.groups()[:3]], a)
    m = re.fullmatch(r"oklch\(\s*([\d.]+)(%?)\s+([\d.]+)\s+([\d.]+)(?:deg)?\s*(?:/\s*([\d.]+)(%?))?\s*\)", t)
    if m:
        lum = float(m.group(1)) / (100 if m.group(2) else 1)
        c, h = float(m.group(3)), math.radians(float(m.group(4)))
        a_ = 1.0 if m.group(5) is None else float(m.group(5)) / (100 if m.group(6) else 1)
        a, b = c * math.cos(h), c * math.sin(h)
        l_ = (lum + 0.3963377774 * a + 0.2158037573 * b) ** 3
        m_ = (lum - 0.1055613458 * a - 0.0638541728 * b) ** 3
        s_ = (lum - 0.0894841775 * a - 1.2914855480 * b) ** 3
        lin = (4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
               -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
               -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_)
        enc = [min(1.0, max(0.0, x)) for x in lin]
        return (*[12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055 for x in enc], a_)
    return None


def luminance(rgb) -> float:
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb[:3]]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def ratio(fg, bg) -> float:
    """WCAG contrast; a translucent foreground is composited over the (opaque) background first."""
    a = fg[3] if len(fg) > 3 else 1.0
    mixed = [f * a + b * (1 - a) for f, b in zip(fg[:3], bg[:3])]
    hi, lo = sorted((luminance(mixed), luminance(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


SIZE_PROPS = re.compile(r"(?:font-size|margin(?:-[a-z-]+)?|padding(?:-[a-z-]+)?|(?:row-|column-)?gap|border(?:-[a-z]+)*-radius|"
                        r"(?:min-|max-)?(?:width|height))", re.I)
RAW_SIZE = re.compile(r"(?<![\w.#])-?(\d*\.?\d+)(px|rem)\b", re.I)  # a negative margin too


def raw_size(prop: str, value: str) -> bool:
    """A `px`/`rem` length in a size property outside `var()`: not 0, not a 1px hairline; percentages and keywords pass."""
    if not SIZE_PROPS.fullmatch(prop):
        return False
    v = re.sub(r"var\([^()]*(?:\([^()]*\))?[^()]*\)", "", value)
    return any(float(n) not in (0.0,) and not (float(n) == 1.0 and u.lower() == "px") for n, u in RAW_SIZE.findall(v))


def raw_color(value: str) -> bool:
    v = re.sub(r"var\([^()]*(?:\([^()]*\))?[^()]*\)", "", value)
    v = re.sub(r"url\([^)]*\)", "", v)
    return bool(HEX.search(v) or RAW_FUNC.search(v) or NAMED & set(re.findall(r"[a-z]+", v.lower())))


VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Html(HTMLParser):
    """Labels, alt texts, accessible names, raw colors in attributes; inline styles collected for the CSS check."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.styles, self.labels, self.fields = [], [], set(), []
        self.controls: list[list] = []  # [tag, line, named, text]
        self.hidden: list[str] = []  # tags opened with aria-hidden="true", innermost last
        self.in_style, self.label_depth = False, 0

    def name_text(self, text: str):
        if not self.hidden:
            for c in self.controls:
                c[3] += " " + text

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        line = self.getpos()[0]
        if a.get("style"):
            self.styles.append((line, a["style"]))
        for k in COLOR_ATTRS:
            if k in a and raw_color(a[k]):
                self.out.append((line, f"a raw color in {k}=\"{a[k]}\" — only var(--token) (ui.md#tokens)"))
        if tag == "style":
            self.in_style = True
        if tag == "label":
            self.label_depth += 1
            if a.get("for"):
                self.labels.add(a["for"])
        if tag == "img":
            if "alt" not in a:
                self.out.append((line, "image without alt (decorative — alt=\"\")"))
            elif a["alt"].strip():
                self.name_text(a["alt"])
        if tag in ("input", "select", "textarea") and a.get("type", "").lower() not in (
                "hidden", "submit", "button", "reset", "image"):
            if not (a.get("aria-label") or a.get("aria-labelledby") or self.label_depth):
                self.fields.append((line, tag, a.get("id")))
        label = a.get("aria-label") or a.get("aria-labelledby") or a.get("title")
        if tag in ("button", "a"):
            self.controls.append([tag, line, bool(label), ""])
        elif label:
            self.name_text(label)
        if a.get("aria-hidden", "").lower() == "true" and tag not in VOID:
            self.hidden.append(tag)

    def handle_endtag(self, tag):
        if tag == "style":
            self.in_style = False
        if tag == "label":
            self.label_depth = max(0, self.label_depth - 1)
        if self.hidden and self.hidden[-1] == tag:
            self.hidden.pop()
            return
        if tag in ("button", "a") and self.controls and self.controls[-1][0] == tag:
            t, line, named, text = self.controls.pop()
            if not named and not text.strip():
                self.out.append((line, f"<{t}> without an accessible name (text, aria-label, a child image's alt)"))

    def handle_data(self, data):
        if self.in_style:
            self.styles.append((self.getpos()[0], data))
        else:
            self.name_text(data)


def css_findings(text: str) -> list[tuple[int, str]]:
    """(line offset, 0-based; `color` or `size`) of declarations with a raw color or a raw size; a media query condition
    (`@media (max-width: 600px)`) is not a declaration."""
    out = []
    for m in DECL.finditer(text):
        if m.group(1).startswith("--") or text[:m.start()].rstrip().endswith("("):
            continue
        line = text[:m.start()].count("\n")
        if raw_color(m.group(2)):
            out.append((line, "color"))
        if raw_size(m.group(1), m.group(2)):
            out.append((line, "size"))
    return sorted(set(out))


VAR = r"var\(\s*--([\w-]+)\s*(?:,[^()]*)?\)"
FG = re.compile(r"(?<![\w-])color\s*:\s*" + VAR + r"\s*(?:!important\s*)?(?:;|$)")
BG = re.compile(r"(?<![\w-])background(?:-color)?\s*:\s*" + VAR + r"\s*(?:!important\s*)?(?:;|$)")


def css_pairs(text: str) -> list[tuple[int, str, str]]:
    """(line offset, 0-based; fg var; bg var) of rules that set both `color` and `background(-color)` to one `var()`."""
    out = []
    for m in re.finditer(r"[^{}]*\{([^{}]*)\}", text):
        body = m.group(1)
        fg, bg = FG.search(body), BG.search(body)
        if fg and bg:
            out.append((text[:m.start(1)].count("\n"), fg.group(1).lower(), bg.group(1).lower()))
    return out


def norm(name: str) -> str:
    """A token name of a table cell or a CSS variable → the CSS variable form without `--`."""
    return name.strip().strip("`").lstrip("-").replace(".", "-").lower()


def section_text(lines: list[str], key: str) -> str:
    """Text of the ui.md `## ` section `key` (SECTIONS prefixes), empty when absent."""
    out, inside = [], False
    for ln in lines:
        if ln.startswith("## "):
            inside = re.sub(r"<[^>]+>", "", ln[3:]).strip().lower().startswith(SECTIONS["ui.md"][key][1])
            continue
        if inside:
            out.append(ln)
    return "\n".join(out)


def listed_names(lines: list[str]) -> set[str]:
    """Token names written in short form in ui.md, in CSS variable form: in a table cell or a line, backticked names in
    order — `a.b.h1/h2/h3` → a.b.h1, a.b.h2, a.b.h3; a name without a dot after a full one (`a.b.x`, `y`) → a.b.y."""
    out = set()
    for ln in lines:
        for cell in ln.split("|"):
            prefix = ""
            for span in re.findall(r"`([^`]+)`", cell):
                for name in re.split(r"[,\s]+", span.strip()):
                    parts = [x for x in name.split("/") if x]
                    if not parts:
                        continue
                    first = parts[0] if "." in parts[0] or not prefix else f"{prefix}.{parts[0]}"
                    prefix = first.rsplit(".", 1)[0] if "." in first else prefix
                    out |= {norm(first)} | {norm(f"{prefix}.{x}") for x in parts[1:]}
    return out


RAW_MSG = {"color": "a raw color — only var(--token) (ui.md#tokens)",
           "size": "a raw size (px/rem) — only var(--token) (ui.md#tokens)"}


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__.strip().splitlines()[2].strip())
        return 2
    if sys.argv[1] == "--review":
        rv = Path(sys.argv[2])
        if not rv.is_file():
            print(f"no assessment at {rv}")
            return 2
        lines = rv.read_text(encoding="utf-8").splitlines()
        out = [f"{rv}:{ln}: {msg}" for ln, msg in sections(lines, "ux-review.md") + review_findings(lines)]
        print("\n".join(out + [f"design: findings {len(out)}"]))
        return 1 if out else 0
    root = Path(sys.argv[1]).resolve()
    sys.path.insert(0, str(DF / "tools" / "modules"))
    import workdir  # noqa: PLC0415 — the task folder
    try:
        task = workdir.task_dir(root, sys.argv[2])
    except ValueError as e:
        print(f"verify.py: {e}")
        return 2
    design =task / "design"
    ux, ui, rv = task / "ux.md", task / "ui.md", task / "ux-review.md"
    if not (ux.is_file() or ui.is_file() or design.is_dir() or rv.is_file()):
        print(f"no design results in {task} (ux.md, ui.md, design/, ux-review.md)")
        return 2
    out: list[str] = []
    rel = lambda p: p.relative_to(root).as_posix()  # noqa: E731
    if rv.is_file():
        rv_lines = rv.read_text(encoding="utf-8").splitlines()
        out += [f"{rel(rv)}:{ln}: {msg}" for ln, msg in sections(rv_lines, rv.name) + review_findings(rv_lines)]

    for f in (ux, ui):
        if f.is_file():
            out += [f"{rel(f)}:{ln}: {msg}" for ln, msg in sections(f.read_text(encoding="utf-8").splitlines(), f.name)]
    screens = []
    if ux.is_file():
        screens = table(ux.read_text(encoding="utf-8").splitlines(), "screens")
        if not screens:
            out.append(f"{rel(ux)}:1: no «Screens» table (results.md)")
        for ln, r in screens or []:
            f = r.get("file", "").strip("` ")
            f = f[len("design/"):] if f.startswith("design/") else f
            if not f:
                out.append(f"{rel(ux)}:{ln}: screen «{r.get('screen', '?')}» without a mockup file")
            elif not (design / f).is_file():
                out.append(f"{rel(ux)}:{ln}: mockup design/{f} of «{r.get('screen', '?')}» not found")
            items = [x.strip().lower() for x in r.get("states", "").split(",")]
            for need, words in STATES.items():
                listed = [x for x in items if x in words]
                na = [x for x in items if any(x.startswith(w + " n/a") for w in words)]
                if not listed and not na:
                    out.append(f"{rel(ux)}:{ln}: screen «{r.get('screen', '?')}» without the {need} state "
                               f"(or «{need} n/a: <reason>»)")
                elif not listed and not all(x.partition(":")[2].strip() for x in na):
                    out.append(f"{rel(ux)}:{ln}: screen «{r.get('screen', '?')}»: «{need} n/a» without a reason")
    if screens and not ui.is_file():
        out.append(f"{rel(ux)}:1: screens without ui.md (the UI designer's result)")

    def load_tokens(path: Path) -> dict:
        try:
            tok = flatten(json.loads(path.read_text(encoding="utf-8")))
        except ValueError as e:
            out.append(f"{rel(path)}:1: not JSON: {e}")
            return {}
        return tok

    def check_tokens(path: Path, tok: dict):
        for name, t in tok.items():
            end = target(name, tok)
            v = t["$value"]
            if isinstance(v, str) and REF.match(v) and end is None:
                out.append(f"{rel(path)}:1: token {name}: reference {v} does not resolve (missing or a cycle)")
                continue
            typ = t["$type"] or (tok[end]["$type"] if end else None)
            if typ not in TYPES:
                out.append(f"{rel(path)}:1: token {name}: $type «{typ}» — not a DTCG type")

    base_json = design / "tokens.json"
    themes: dict[str, dict] = {"": {}}
    if base_json.is_file():
        themes[""] = load_tokens(base_json)
        check_tokens(base_json, themes[""])
    for f in sorted(design.glob("tokens.*.json")) if design.is_dir() else []:
        over = load_tokens(f)
        themes[f.name[len("tokens."):-len(".json")]] = {**themes[""], **over}
        check_tokens(f, themes[f.name[len("tokens."):-len(".json")]])

    css_vars: dict[str, str] = {}
    tc = design / "tokens.css"
    if tc.is_file():
        css_vars = dict((k, v.strip()) for k, v in re.findall(r"--([\w-]+)\s*:\s*([^;]+);", tc.read_text(encoding="utf-8")))

    def css_value(var: str, seen=()) -> str | None:
        if var in seen or var not in css_vars:
            return None
        v = css_vars[var]
        m = re.fullmatch(r"var\(\s*--([\w-]+)\s*\)", v)
        return css_value(m.group(1), seen + (var,)) if m else v

    def color(ref: str, theme: str = ""):
        ref = ref.strip().strip("`")
        tok = themes.get(theme) or themes[""]
        if ref in tok:
            end = target(ref, tok)
            txt = value_text(tok[end]["$value"]) if end else None
            return rgba(txt) if txt else None
        var = ref.lstrip("-").replace(".", "-")
        if var in css_vars and not theme:
            v = css_value(var)
            return rgba(v) if v else None
        return rgba(ref)

    for name in themes[""]:
        var = name.replace(".", "-")
        if var in css_vars and (themes[""][name]["$type"] or "") == "color":
            a, b = color(name), (rgba(css_value(var) or "") if css_value(var) else None)
            if a and b and any(abs(x - y) > 0.01 for x, y in zip(a, b)):
                out.append(f"{rel(tc)}:1: --{var} differs from token {name} of tokens.json")

    ui_lines = ui.read_text(encoding="utf-8").splitlines() if ui.is_file() else []
    notes: list[str] = []  # printed, not findings
    if tc.is_file() and ui_lines:  # a copy of the project's tokens: every name exists there or is listed in ui.md
        tok_text = section_text(ui_lines, "tokens")
        own: set[str] = set()
        named = [root / p for p in re.findall(r"`([^`\s]+\.(?:css|scss|less))`", tok_text)
                 if not p.startswith("design/")]
        for p in named:
            if p.is_file():
                own |= set(re.findall(r"--([\w-]+)\s*:", p.read_text(encoding="utf-8", errors="replace")))
            else:  # not a finding: the copy is not checked, the run says so
                notes.append(f"tokens copy: not checked — {rel(p) if p.is_relative_to(root) else p} not found")
        if own:
            listed = "\n".join(ui_lines).lower().replace(".", "-")
            short = listed_names(ui_lines)
            tc_text = tc.read_text(encoding="utf-8")
            for m in re.finditer(r"--([\w-]+)\s*:", tc_text):
                v = m.group(1)
                if v not in own and v.lower() not in short \
                        and not re.search(r"(?<![\w-])-*" + re.escape(v.lower()) + r"(?![\w-])", listed):
                    out.append(f"{rel(tc)}:{tc_text[:m.start()].count(chr(10)) + 1}: --{v} is not in the project's token "
                               f"file named in ui.md «Tokens» and not listed in ui.md (new or mockup-only) "
                               f"(ui.md#tokens)")

    rows = None
    if ui.is_file():
        rows = table(ui_lines, "contrast")
        if not rows:
            out.append(f"{rel(ui)}:1: no «Contrast» table (results.md)")
        for ln, r in rows or []:
            theme = r.get("theme", "").strip().lower()
            theme = "" if theme in ("", "base", "light", "—", "-") and theme not in themes else theme
            if theme and theme not in themes:
                out.append(f"{rel(ui)}:{ln}: theme «{theme}» — no design/tokens.{theme}.json")
                continue
            fg, bg = color(r.get("fg", ""), theme), color(r.get("bg", ""), theme)
            if fg is None or bg is None:
                miss = r.get("fg") if fg is None else r.get("bg")
                out.append(f"{rel(ui)}:{ln}: color «{miss}» — not a token of design/tokens*.json or tokens.css, not a color")
                continue
            if bg[3] < 1:
                out.append(f"{rel(ui)}:{ln}: background «{r.get('bg')}» is translucent — give the opaque surface it sits on")
                continue
            real = ratio(fg, bg)
            try:
                need = float(r.get("need", "").split(":")[0].replace(",", "."))
            except ValueError:
                need = None
            if need not in NEEDS:
                out.append(f"{rel(ui)}:{ln}: Need «{r.get('need')}» — 3, 4.5 or 7")
            elif real + 1e-9 < need:
                out.append(f"{rel(ui)}:{ln}: {r.get('fg')} on {r.get('bg')}: {real:.2f}:1 below {need:g}:1")
            try:
                written = float(r.get("ratio", "").split(":")[0].replace(",", "."))
                if abs(written - real) > 0.1:
                    out.append(f"{rel(ui)}:{ln}: ratio written {written:g}, computed {real:.1f}")
            except ValueError:
                out.append(f"{rel(ui)}:{ln}: Ratio «{r.get('ratio')}» — a number")

    pair_names = {(norm(r.get("fg", "")), norm(r.get("bg", ""))) for _, r in rows or []}
    pair_colors = {(color(r.get("fg", "")), color(r.get("bg", ""))) for _, r in rows or []}

    def unlisted(f: Path, line: int, text: str):
        """A mockup pair (one rule sets both colors) without a «Contrast» row by name or by color."""
        if not rows:
            return
        for i, fg, bg in css_pairs(text):
            if (fg, bg) in pair_names or ((color("--" + fg), color("--" + bg)) in pair_colors and color("--" + fg)):
                continue
            out.append(f"{rel(f)}:{line + i}: pair --{fg} on --{bg} has no row in the ui.md «Contrast» table "
                       f"(checklist.md#a11y)")

    if design.is_dir():
        for f in sorted(design.glob("*.css")):
            if f.name.startswith("tokens"):
                continue
            text = f.read_text(encoding="utf-8")
            for i, what in css_findings(text):
                out.append(f"{rel(f)}:{i + 1}: {RAW_MSG[what]}")
            unlisted(f, 1, text)
        for f in sorted(design.glob("*.html")):
            h = Html()
            h.feed(f.read_text(encoding="utf-8"))
            for line, text in h.styles:
                body = text if "{" in text else "x{" + text + "}"  # a style attribute — declarations only
                for i, what in css_findings(body):
                    out.append(f"{rel(f)}:{line + i}: {RAW_MSG[what]}")
                unlisted(f, line, body)
            for line, tag, fid in h.fields:
                if not (fid and fid in h.labels):
                    out.append(f"{rel(f)}:{line}: <{tag}> without a label (label for, wrapping label, aria-label)")
            for line, msg in h.out:
                out.append(f"{rel(f)}:{line}: {msg}")

    for x in out + notes:
        print(x)
    print(f"design: findings {len(out)}")
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main())
