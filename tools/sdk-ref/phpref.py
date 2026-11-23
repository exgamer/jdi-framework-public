#!/usr/bin/env python3
"""phpref — reference of a PHP package from sources: classes/interfaces/traits/enums,
public methods with signature and the first docblock line, constants and enum cases.

    python3 -I phpref.py <package-dir> [<package-dir>...] > reference.md
    python3 -I phpref.py --json <package-dir>   — one JSON line per symbol (index of tools/sdk/sdk.py): pkg, kind, name,
                                                 sig, doc, file, line; also top-level functions (helpers files)

package-dir — package directory with composer.json (e.g. vendor/laravel/framework).
"""
import json
import os
import re
import sys

DECL = re.compile(r'^\s*(?:(?:final|abstract|readonly)\s+)*(class|interface|trait|enum)\s+(\w+)([^{]*)\{', re.M)
METHOD = re.compile(r'^\s*((?:(?:public|static|final|abstract)\s+)*)function\s+&?(\w+)\s*\(', re.M)
CONST = re.compile(r'^\s*(?:final\s+)?(?:public\s+)?const\s+(?:\w+\s+)?(\w+)\s*=', re.M)
CASE = re.compile(r'^\s*case\s+(\w+)', re.M)
NS = re.compile(r'^\s*namespace\s+([\w\\]+)\s*;', re.M)
FUNC = re.compile(r'^\s*function\s+&?(\w+)\s*\(', re.M)  # a function of a helpers file (no class in it; `if (!function_exists…)` too)


def summary(doc):
    if not doc:
        return ''
    lines = []
    for raw in doc.strip('/*').splitlines():
        line = raw.strip().lstrip('*').strip()
        if line.startswith('@'):
            break
        if not line and lines:
            break
        if line:
            lines.append(line)
    text = ' '.join(lines)
    return text[:220] + ('…' if len(text) > 220 else '')


def docblock_before(src, pos):
    head = src[:pos].rstrip()
    while True:
        # skip #[...] attributes between the docblock and the declaration
        if head.endswith(']'):
            i = head.rfind('#[')
            if i < 0:
                break
            head = head[:i].rstrip()
            continue
        break
    if head.endswith('*/'):
        start = head.rfind('/**')
        if start >= 0:
            return head[start:]
    return ''


def signature(src, start):
    depth, i = 0, src.index('(', start)
    j = i
    while j < len(src):
        c = src[j]
        if c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
            if depth == 0:
                break
        j += 1
    params = ' '.join(src[i + 1:j].split())
    params = re.sub(r'#\[[^\]]*\]\s*', '', params)
    params = re.sub(r',\s*$', '', params)
    rest = src[j + 1:j + 200]
    m = re.match(r'\s*:\s*([^{;]+)', rest)
    ret = ' '.join(re.sub(r'//.*', '', m.group(1)).split()) if m else ''
    return params, ret


def class_body(src, open_brace):
    depth = 0
    for j in range(open_brace, len(src)):
        if src[j] == '{':
            depth += 1
        elif src[j] == '}':
            depth -= 1
            if depth == 0:
                return src[open_brace + 1:j]
    return src[open_brace + 1:]


def top_level(body, pattern):
    """Matches of pattern only at the top level of the class body (not inside methods)."""
    depth, out, last = 0, [], 0
    marks = []
    for j, c in enumerate(body):
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
        marks.append(depth)
    for m in pattern.finditer(body):
        if marks[m.start()] == 0 if m.start() < len(marks) else True:
            out.append(m)
    return out


def file_entries(path):
    src = open(path, encoding='utf-8', errors='replace').read()
    ns = NS.search(src)
    ns = ns.group(1) if ns else ''
    out = []
    for d in DECL.finditer(src):
        kind, name, tail = d.group(1), d.group(2), ' '.join(d.group(3).split())
        body = class_body(src, d.end() - 1)
        entry = {
            'line': src.count('\n', 0, d.start()) + 1,
            'kind': kind,
            'fqcn': (ns + '\\' + name) if ns else name,
            'tail': tail,
            'doc': summary(docblock_before(src, d.start())),
            'consts': [m.group(1) for m in top_level(body, CONST)],
            'cases': [m.group(1) for m in top_level(body, CASE)] if kind == 'enum' else [],
            'methods': [],
        }
        for m in top_level(body, METHOD):
            mods = m.group(1)
            if kind == 'class' or kind == 'trait' or kind == 'enum':
                if 'public' not in mods and not (mods.strip() == '' and kind != 'trait'):
                    continue
                if mods.strip() == '' and kind == 'class':
                    pass  # no modifier = public
            params, ret = signature(body, m.start())
            static = 'static ' if 'static' in mods else ''
            sig = f"{static}{m.group(2)}({params})" + (f": {ret}" if ret else '')
            entry['methods'].append((sig, summary(docblock_before(body, m.start()))))
            entry.setdefault('lines', []).append(src.count('\n', 0, d.end() + m.start()) + 1)
        out.append(entry)
    return out


def src_files(root):
    src_root = os.path.join(root, 'src') if os.path.isdir(os.path.join(root, 'src')) else root
    for dirpath, dirnames, filenames in os.walk(src_root):
        dirnames[:] = sorted(d for d in dirnames if d not in ('vendor', 'tests', 'Tests', '.git'))
        for f in sorted(filenames):
            if f.endswith('.php'):
                yield src_root, dirpath, os.path.join(dirpath, f)


def records(root):
    """Index lines: classes, their public methods (`Class::method`), constants and enum cases, top-level functions."""
    for _, _, path in src_files(root):
        for e in file_entries(path):
            short = e['fqcn'].rsplit('\\', 1)[-1]
            yield {'pkg': e['fqcn'], 'kind': e['kind'], 'name': short,
                   'sig': f"{e['kind']} {e['fqcn']}" + (f" {e['tail']}" if e['tail'] else ''), 'doc': e['doc'], 'file': path, 'line': e['line']}
            for (sig, doc), line in zip(e['methods'], e.get('lines', [])):
                yield {'pkg': e['fqcn'], 'kind': 'method', 'name': f"{short}::{sig.removeprefix('static ').split('(')[0]}",
                       'sig': sig, 'doc': doc, 'file': path, 'line': line}
            for c in e['consts'] + e['cases']:
                yield {'pkg': e['fqcn'], 'kind': 'value', 'name': f"{short}::{c}", 'sig': c, 'doc': '', 'file': path, 'line': e['line']}
        src = open(path, encoding='utf-8', errors='replace').read()
        ns = NS.search(src)
        for m in ([] if DECL.search(src) else FUNC.finditer(src)):
            params, ret = signature(src, m.start())
            yield {'pkg': ns.group(1) if ns else '', 'kind': 'func', 'name': m.group(1),
                   'sig': f"function {m.group(1)}({params})" + (f": {ret}" if ret else ''),
                   'doc': summary(docblock_before(src, m.start())), 'file': path, 'line': src.count('\n', 0, m.start()) + 1}


def package(root):
    meta = {}
    try:
        meta = json.load(open(os.path.join(root, 'composer.json')))
    except Exception:
        pass
    name = meta.get('name', os.path.basename(root))
    version = os.environ.get('PHPREF_VERSION') or meta.get('version', '')
    print(f'# {name} {version}'.rstrip() + '\n')
    groups = {}
    for src_root, dirpath, path in src_files(root):
        groups.setdefault(os.path.relpath(dirpath, src_root), []).extend(file_entries(path))
    for rel in sorted(groups):
        entries = groups[rel]
        if not entries:
            continue
        print(f"## {'src' if rel == '.' else 'src/' + rel}\n")
        for e in entries:
            line = f"- {e['kind']} `{e['fqcn']}`"
            if e['tail']:
                line += f" _{e['tail']}_"
            if e['doc']:
                line += f" — {e['doc']}"
            print(line)
            if e['cases']:
                print(f"  - cases: `{'`, `'.join(e['cases'][:15])}`" + (' …' if len(e['cases']) > 15 else ''))
            if e['consts']:
                print(f"  - constants: `{'`, `'.join(e['consts'][:15])}`" + (' …' if len(e['consts']) > 15 else ''))
            for sig, doc in e['methods']:
                print(f"  - `{sig}`" + (f" — {doc}" if doc else ''))
        print()


if __name__ == '__main__':
    as_json = sys.argv[1:2] == ['--json']
    roots = sys.argv[2:] if as_json else sys.argv[1:]
    if not roots:
        sys.exit(__doc__)
    for root in roots:
        if as_json:
            for r in records(root):
                print(json.dumps(r, ensure_ascii=False))
        else:
            package(root)
