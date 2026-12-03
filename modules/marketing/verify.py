#!/usr/bin/env python3
"""Copy check against the brief (slot `verify.commands` of module marketing, form — `results/copy.md`).

  verify.py <project root> <task key>

File — `{TASKS}/<key>/copy.md`. Brief (section «## Brief»): lines «Key message:», «Benefit:», «Reason to believe:»,
«CTA:», «Ad marking:» filled; table «channel | limit, chars | CTA link»: link — `http(s)://…` with `utm_`, or
`none: <reason>`; «Ad marking:» says paid — «Labels:» not «none». For each section «## Text — <channel>»: the channel
is in the brief table, the length is within the limit (empty limit — the channel default: telegram 4096,
telegram caption 1024; telegram — UTF-16 code units, as Telegram counts); each label of «Labels:» is in the text
(case-insensitive; «none» — no labels); the CTA link is in the text; each number of the text, in digits or in words
(two…twenty, tens, hundred, thousand, million; Russian too), is in the value column (2nd) of the «## Facts» table; a
link other than the CTA link — a `warning:` line (one call to action, `#cta`).
Russian section names and line prefixes are accepted too (tools/lang/terms.py).
Exit: 0 — clean; 1 — findings as `file:line: message`; 2 — no file.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "lang"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "modules"))
from terms import en, forms, is_term, rx  # noqa: E402
import workdir  # noqa: E402 — the task folder

NUM = re.compile(r"\d+(?:[  ]\d{3})*(?:[.,]\d+)?")
DEFAULT_LIMITS = {"telegram": 4096, "telegram caption": 1024}
URL = re.compile(r"https?://\S+")
# numbers in words (one/один — too common as an article or pronoun, not counted); Russian — word forms
WORDS = {
    2: "two два две двух двум двумя", 3: "three три трёх трех тремя", 4: "four четыре четырёх четырех",
    5: "five пять пяти", 6: "six шесть шести", 7: "seven семь семи", 8: "eight восемь восьми", 9: "nine девять девяти",
    10: "ten десять десяти", 11: "eleven одиннадцать", 12: "twelve двенадцать", 13: "thirteen тринадцать",
    14: "fourteen четырнадцать", 15: "fifteen пятнадцать", 16: "sixteen шестнадцать", 17: "seventeen семнадцать",
    18: "eighteen восемнадцать", 19: "nineteen девятнадцать", 20: "twenty двадцать двадцати", 30: "thirty тридцать",
    40: "forty сорок", 50: "fifty пятьдесят", 60: "sixty шестьдесят", 70: "seventy семьдесят", 80: "eighty восемьдесят",
    90: "ninety девяносто", 100: "hundred сто сотни", 1000: "thousand тысяча тысячи тысяч",
    1000000: "million миллион миллиона миллионов", 0.5: "half половина половину вполовину",
}
WORD = {w: float(n) for n, ws in WORDS.items() for w in ws.split()}
WORD.update({"twice": 2.0, "вдвое": 2.0})
WORD_RE = re.compile(r"(?<![\w-])(" + "|".join(sorted(WORD, key=len, reverse=True)) + r")(?![\w-])", re.I)


def norm(s):
    return float(re.sub(r"[  ]", "", s).replace(",", "."))


def length(text, channel):
    """Characters as the channel counts them: Telegram — UTF-16 code units."""
    return len(text.encode("utf-16-le")) // 2 if channel.startswith("telegram") else len(text)


def line_value(rows, key):
    return next((ln[len(f):].strip() for _, ln in rows for f in forms(key) if ln.startswith(f)), None)


def sections(lines):
    """{heading: [(line no, line)]} by «## » sections."""
    out, cur = {}, None
    for i, line in enumerate(lines, 1):
        if line.startswith("## "):
            cur = line[3:].strip()
            out[cur] = [(i, line)]
        elif cur:
            out[cur].append((i, line))
    return out


def table(rows):
    out = []
    for i, line in rows:
        if line.startswith("|") and not re.fullmatch(r"[\s|:-]+", line):
            out.append((i, [c.strip() for c in line.strip().strip("|").split("|")]))
    return out[1:]  # without the header


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    root = Path(sys.argv[1])
    try:
        path = workdir.task_dir(root, sys.argv[2]) / "copy.md"
    except ValueError as e:
        print(f"verify.py: {e}")
        return 2
    rel = path.relative_to(root).as_posix()
    if not path.is_file():
        print(f"no {rel} — nothing to check")
        return 2
    sec, errors = sections(path.read_text(encoding="utf-8").split("\n")), []
    warnings = []
    def section(key):
        return next((rows for t, rows in sec.items() if is_term(t, key)), [])

    brief = section("marketing.section.brief")
    limits = {c[0].lower(): (i, c[1], c[2] if len(c) > 2 else "") for i, c in table(brief) if len(c) >= 2}
    labels = [x.strip() for x in (line_value(brief, "marketing.labels") or "").split(",") if x.strip()]
    labels = [] if len(labels) == 1 and is_term(labels[0], "marketing.none") else labels
    facts = {norm(n) for _, c in table(section("marketing.section.facts")) if len(c) >= 2 for n in NUM.findall(c[1])}
    texts = [(t, rows) for t, rows in sec.items() if re.match(rx("marketing.section.text") + r"\s+—\s+\S", t)]
    start = brief[0][0] if brief else 1
    for key in ("marketing.key_message", "marketing.benefit", "marketing.rtb", "marketing.cta", "marketing.ad_marking"):
        if not line_value(brief, key):
            errors.append(f"{rel}:{start}: brief without a filled line «{en(key)}»")
    marking = line_value(brief, "marketing.ad_marking") or ""
    if re.search(r"(?<!\w)" + rx("marketing.paid"), marking, re.I) and not labels:
        errors.append(f"{rel}:{start}: paid placement («{en('marketing.ad_marking')} {marking}») — «{en('marketing.labels')}» "
                      f"must name the ad label")
    if not limits:
        errors.append(f"{rel}:1: no brief table «channel | limit, chars | {en('marketing.col.link')}» in section "
                      f"«{en('marketing.section.brief')}»")
    for place, (i, _, link) in limits.items():
        if not (URL.fullmatch(link) and "utm_" in link) and not is_term(link.split(":")[0], "marketing.none"):
            errors.append(f"{rel}:{i}: {place}: {en('marketing.col.link')} «{link}» — URL with utm_ or «none: <reason>»")
    if not texts:
        errors.append(f"{rel}:1: no sections «## {en('marketing.section.text')} — <channel>»")
    for title, rows in texts:
        start, place = rows[0][0], title.split("—", 1)[1].strip().lower()
        body = "\n".join(ln for _, ln in rows[1:]).strip()
        if place not in limits:
            errors.append(f"{rel}:{start}: channel «{place}» is not in the brief")
        else:
            li, lim, link = limits[place]
            lim = lim or str(DEFAULT_LIMITS.get(place, ""))
            if not lim.isdigit():
                errors.append(f"{rel}:{li}: limit «{lim}» — not a number (no default for {place})")
            elif length(body, place) > int(lim):
                errors.append(f"{rel}:{start}: text for {place} — {length(body, place)} chars, limit {lim}")
            if URL.fullmatch(link) and link not in body:
                errors.append(f"{rel}:{start}: text for {place} lacks the CTA link {link}")
            other = sorted({u.rstrip(".,;:)»") for u in URL.findall(body)} - {link})
            if other:
                warnings.append(f"warning: {rel}:{start}: text for {place} has links besides the CTA ({', '.join(other[:3])}) — one call to action")
        for lab in labels:
            if lab.lower() not in body.lower():
                errors.append(f"{rel}:{start}: text for {place} lacks label «{lab}»")
        for i, line in rows[1:]:
            line = URL.sub("", line)
            for n in NUM.findall(line):
                if norm(n) not in facts:
                    errors.append(f"{rel}:{i}: number {n} — not in the facts table")
            for w in WORD_RE.findall(line):
                if WORD[w.lower()] not in facts:
                    errors.append(f"{rel}:{i}: number «{w}» ({WORD[w.lower()]:g}) — not in the facts table")
    for e in errors + warnings:
        print(e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
