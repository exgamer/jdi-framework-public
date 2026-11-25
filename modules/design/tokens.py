#!/usr/bin/env python3
"""Design-tool tokens → the project's tokens (slot `design.import`, `ui.md#import`): offline, standard library.

  tokens.py css <export.json> [--map <token-map.json>] [--theme NAME=<file> …] [--selector '[data-theme="{name}"]'] [--out <file>]
      A W3C design tokens export (DTCG `$value`/`$type`: a Figma Variables export, Tokens Studio, Style Dictionary; the
      older Tokens Studio `value`/`type` too) → CSS variables `:root { --name: value; }`. A token name — its path:
      without `--map` the export's own names (`Colors/Gray 900` → `--colors-gray-900`); with `--map` — the project name
      the map gives (`{"Colors/Gray/900": "color.gray.900"}` → `--color-gray-900`; a key — the path joined by `/` or `.`).
      A reference `{a.b}` (whole value or inside one: `1px solid {a.b}`) → `var(--…)` of the referenced token's name. Values: strings, numbers, color objects
      `{colorSpace, components, alpha, hex}`, dimension and duration `{value, unit}`, `fontFamily` lists, `cubicBezier`.
      `--theme dark=<file>` — a mode export: a block under the selector with the tokens whose value differs from the base.
      `--out` of an existing file — merged: a variable of the same name in the same top-level selector block gets the
      new value (in a theme block — every variable it already has), a new one is added to the block, other lines and
      comments stay (a variable inside a comment is not one).
      Not written, listed for the user: a token not in the map (`no project name`), a composite value (shadow,
      typography, border, transition, gradient), a reference that does not resolve or reaches a token not written, two
      tokens with one CSS name. A name is never made up for an unmapped token.
  tokens.py names <names.txt | export.json> --map <token-map.json> --tokens <project token file>
      Names of a mockup (one per line, `#` — a comment; or every token path of an export) → the project token by the
      map. Listed: a name the map lacks, a map target the project token file (`.css`/`.scss`/`.less` — `--name:`
      definitions; `.json` — DTCG) does not define.
Output: `css` — the file (`--out`) or stdout, then on stderr one line per listed token (at most 40) and a summary;
`names` — `name → --token` per line (at most 40), the listed ones, a summary. Exit: 0 — every token converted or
mapped, 1 — something listed (the converted rest is still written), 2 — wrong arguments or an unreadable file.
Proof — `maintain/tools/check/lint-proof/design_tokens.py`.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import value_text  # noqa: E402  — DTCG color objects as CSS text

REF = re.compile(r"\{([^{}]+)\}")
COMPOSITE = {"shadow", "typography", "border", "transition", "gradient", "strokeStyle"}
LIMIT = 40


def flatten(node, path=(), gtype=None, out=None) -> dict:
    """Export groups → {path tuple: (value, type)}; `$root` — the group's own token; `$extensions` and other `$` keys
    skipped; a legacy Tokens Studio token — `value` with `type`."""
    out = {} if out is None else out
    if not isinstance(node, dict):
        return out
    gtype = node.get("$type", gtype)
    if "$value" in node:
        out[path] = (node["$value"], node.get("$type", gtype))
        return out
    if "value" in node and isinstance(node.get("type"), str) and not any(isinstance(v, dict) and k != "value"
                                                                        for k, v in node.items()):
        out[path] = (node["value"], node["type"])
        return out
    for k, v in node.items():
        if k == "$root":
            flatten(v, path, gtype, out)
        elif not k.startswith("$"):
            flatten(v, path + (k,), gtype, out)
    return out


def css_name(text: str) -> str:
    """A CSS custom property name from a token path or a project token name: lower case, words joined by `-`."""
    text = text.strip().removeprefix("--")
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", text).lower()).strip("-")


def by_ref(tokens: dict) -> dict:
    """Reference text `a.b` (or `a/b`) → path tuple."""
    out = {}
    for p in tokens:
        out[".".join(p)] = p
        out["/".join(p)] = p
    return out


def literal(value, ttype) -> str | None:
    """A DTCG value as CSS text; None — a composite or an unknown form."""
    if ttype in COMPOSITE:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        if ttype == "cubicBezier" and len(value) == 4 and all(isinstance(x, (int, float)) for x in value):
            return "cubic-bezier(" + ", ".join(str(x) for x in value) + ")"
        if ttype == "fontFamily" and all(isinstance(x, str) for x in value):
            return ", ".join(f'"{x}"' if " " in x else x for x in value)
        return None
    if isinstance(value, dict):
        if "unit" in value and isinstance(value.get("value"), (int, float)):
            return f"{value['value']}{value['unit']}"
        return value_text(value)
    return None


def load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        sys.exit(f"tokens.py: cannot read {path}: {e}")


def map_name(mapping: dict, path: tuple) -> str | None:
    for key in ("/".join(path), ".".join(path)):
        if key in mapping:
            return css_name(mapping[key])
    return None


def convert(tokens: dict, mapping: dict | None) -> tuple[dict, list]:
    """{css name: css value} and the listed tokens [(design name, reason)]."""
    names, listed = {}, []
    for p in tokens:
        n = map_name(mapping, p) if mapping is not None else css_name("-".join(p))
        if n is None:
            listed.append(("/".join(p), "no project name in the map — ask the user: an existing token or a new one"))
        names[p] = n
    seen = {}
    for p, n in names.items():
        if n and n in seen:
            listed.append(("/".join(p), f"--{n} is also the name of {'/'.join(seen[n])}"))
            names[p] = None
        elif n:
            seen[n] = p
    refs, texts = by_ref(tokens), {}
    pending = {}  # path → value with references, resolved once their targets are written
    for p, (value, ttype) in tokens.items():
        if not names[p]:
            continue
        if isinstance(value, str) and REF.search(value):
            bad = [m.group(0) for m in REF.finditer(value) if refs.get(m.group(1)) is None]
            unnamed = [m.group(0) for m in REF.finditer(value) if refs.get(m.group(1)) and not names.get(refs[m.group(1)])]
            if bad:
                listed.append(("/".join(p), f"reference {bad[0]} does not resolve"))
            elif unnamed:
                listed.append(("/".join(p), f"reference {unnamed[0]} reaches a token without a project name"))
            else:
                pending[p] = value
            continue
        text = literal(value, ttype)
        if text is None:
            listed.append(("/".join(p), f"value of type «{ttype}» is not one CSS value — map it by hand"))
            continue
        texts[p] = text
    changed = True
    while changed:  # a reference to a reference: written once its target is
        changed = False
        for p, value in list(pending.items()):
            if all(refs[m.group(1)] in texts for m in REF.finditer(value)):
                texts[p] = REF.sub(lambda m: f"var(--{names[refs[m.group(1)]]})", value).strip()
                del pending[p]
                changed = True
    for p, value in pending.items():
        miss = next(m.group(0) for m in REF.finditer(value) if refs[m.group(1)] not in texts)
        listed.append(("/".join(p), f"reference {miss} reaches a token that is not written (listed)"))
    out = {names[p]: texts[p] for p in tokens if p in texts}
    return out, listed


def block(selector: str, values: dict) -> str:
    return selector + " {\n" + "".join(f"  --{n}: {v};\n" for n, v in values.items()) + "}\n"


def masked(text: str) -> str:
    """`/* … */` comments blanked to spaces of the same length: found positions stay valid in the original text."""
    return re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)


def top_block(text: str, selector: str):
    """The `selector { … }` block at brace depth 0 (not one nested in `@media`), comments ignored; None — none."""
    plain = masked(text)
    for m in re.finditer(re.escape(selector) + r"\s*\{([^{}]*)\}", plain):
        if plain[:m.start()].count("{") == plain[:m.start()].count("}"):
            return m
    return None


def merge(old: str, blocks: list) -> str:
    """An existing token file with the new values: in the top-level block of the same selector a variable of the same
    name gets the new value (a theme block — every variable it already has, even one now equal to the base), a new one
    goes before the block's `}`, other lines and comments stay; a selector the file lacks — a new block at the end."""
    for selector, values, full in blocks:
        m = top_block(old, selector)
        if not m:
            old = old.rstrip("\n") + "\n\n" + block(selector, values)
            continue
        body = old[m.start(1):m.end(1)]
        for n, v in {**values, **{n: full[n] for n in full if n not in values}}.items():
            plain = masked(body)
            # the value ends at `;`, or — the block's last declaration without one — at the block end
            hit = re.search(r"(?<![\w-])(--" + re.escape(n) + r"\s*:\s*)[^;]*?(?:;|(?=\s*$))", plain)
            if hit:
                body = body[:hit.end(1)] + v + ";" + body[hit.end():]
            elif n in values:
                end = len(plain.rstrip())
                tail = "" if not plain[:end] or plain[:end].endswith(";") else ";"
                body = body[:end] + tail + f"\n  --{n}: {v};\n"
        old = old[:m.start(1)] + body + old[m.end(1):]
    return old


def report(listed: list, stream) -> None:
    for name, why in listed[:LIMIT]:
        print(f"{name}: {why}", file=stream)
    if len(listed) > LIMIT:
        print(f"… {len(listed) - LIMIT} more", file=stream)


def cmd_css(a) -> int:
    mapping = load(Path(a.map)) if a.map else None
    if mapping is not None and not isinstance(mapping, dict):
        sys.exit("tokens.py: the map is a JSON object «design-tool name → project token»")
    base, listed = convert(flatten(load(Path(a.export))), mapping)
    text = block(":root", base)
    blocks = [(":root", base, base)]
    for theme in a.theme:
        name, _, file = theme.partition("=")
        if not file:
            sys.exit(f"tokens.py: --theme NAME=<file>, got «{theme}»")
        values, more = convert(flatten(load(Path(file))), mapping)
        listed += [(f"{name}: {n}", why) for n, why in more]
        diff = {n: v for n, v in values.items() if base.get(n) != v}
        text += "\n" + block(a.selector.format(name=name), diff)
        blocks.append((a.selector.format(name=name), diff, values))
    if a.out:
        out = Path(a.out)
        Path(a.out).write_text(merge(out.read_text(encoding="utf-8"), blocks) if out.is_file() else text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    report(listed, sys.stderr)
    print(f"tokens: converted {len(base)}; listed {len(listed)}", file=sys.stderr)
    return 1 if listed else 0


def project_names(path: Path) -> set:
    if path.suffix == ".json":
        return {css_name("-".join(p)) for p in flatten(load(path))}
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        sys.exit(f"tokens.py: cannot read {path}: {e}")
    return {css_name(m) for m in re.findall(r"(?<![\w-])--([\w-]+)\s*:", text)}


def cmd_names(a) -> int:
    mapping = load(Path(a.map))
    src = Path(a.source)
    if src.suffix == ".json":
        names = ["/".join(p) for p in flatten(load(src))]
    else:
        try:
            names = [s.strip() for s in src.read_text(encoding="utf-8").splitlines()]
        except OSError as e:
            sys.exit(f"tokens.py: cannot read {src}: {e}")
        names = [s for s in names if s and not s.startswith("#")]
    have = project_names(Path(a.tokens))
    shown, listed = [], []
    for name in names:
        target = mapping.get(name)
        if target is None:
            listed.append((name, "no project token in the map — ask the user: an existing token or a new one"))
        elif css_name(target) not in have:
            listed.append((name, f"map target --{css_name(target)} is not in {a.tokens}"))
        else:
            shown.append(f"{name} → --{css_name(target)}")
    for line in shown[:LIMIT]:
        print(line)
    if len(shown) > LIMIT:
        print(f"… {len(shown) - LIMIT} more")
    report(listed, sys.stdout)
    print(f"tokens: mapped {len(shown)}; listed {len(listed)}")
    return 1 if listed else 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Design-tool tokens → the project's tokens (ui.md#import)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("css", help="a DTCG export → CSS variables")
    c.add_argument("export")
    c.add_argument("--map")
    c.add_argument("--theme", action="append", default=[])
    c.add_argument("--selector", default='[data-theme="{name}"]')
    c.add_argument("--out")
    n = sub.add_parser("names", help="design-tool names → project tokens by the map")
    n.add_argument("source")
    n.add_argument("--map", required=True)
    n.add_argument("--tokens", required=True)
    a = ap.parse_args()
    try:
        return cmd_css(a) if a.cmd == "css" else cmd_names(a)
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            return 2
        raise


if __name__ == "__main__":
    sys.exit(main())
