#!/usr/bin/env python3
"""Check a built situation report. Exit code 1 if any check fails.

Usage:

    python3 check_report.py --html sitrep.html --workdir WORK \
        [--indicators indicators.json] [--sources sitrep_sources.json] [--max-kb 8192]

WORK is the work folder: it holds mapping.json and indicators/indicators.json, which is the
indicators file unless --indicators names another.

Each check prints one line: PASS, FAIL, or NOTE. A NOTE is something a person must look at;
it does not change the exit code. Lines indented under a check belong to it.

Checks:
  - one file, under the size limit
  - nothing loaded from outside the file, and a content security policy is present
    (a link in a written tab, which the reader may choose to follow, is counted but allowed)
  - every tagged figure in the page (<span data-ref=...>) matches the indicators file
  - every figure typed in the Situation report tab can be traced to a file the page shows or
    cites: the indicators file and every file in the sources list written by the build
  - figures from files are held in the page and described (every <img> is a data: image with alt text)
  - no unfilled placeholders, every tab has its content
  - the cut-off and the status line are in the header; each curve view of this skill's own
    that has incomplete periods carries the incomplete-period band
  - the dashboard tab, when there is one, still switches between areas and holds no list of ages
  - no person's name from the data appears in the page, a framed tab or the indicators file.
    The names are read from the columns that WORK/mapping.json maps to a role holding a
    person's name, in the files and sheets the mapping gives (needs pandas, and openpyxl for
    a workbook)
  - no record identifier from the data appears in the page or a framed tab, when the mapping
    maps an identifier column. Only an identifier that cannot be taken for a count is searched
    for: six or more characters with a letter, or nine or more characters

How a typed figure is traced is set out at "typed figures" below and in the skill's documentation.

What it cannot check: whether a sentence is true, or whether a figure is the right one for
its sentence. "Cases fell" passes if its figures are in a cited file. A person has to read the report.

Standard library only, except the names and identifiers checks.
"""
import argparse
import bisect
import csv
import html
import json
import math
import os
import re
import sys
from decimal import Decimal

sys.dont_write_bytecode = True  # leave no __pycache__ in the skill folder
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # this script's own folder, for build_report
from build_report import Refs, long_date  # noqa: E402

results = []


def record(cid, ok, detail, more=()):
    """ok is True, False or the text "NOTE". more: lines printed indented under the check."""
    state = ok if isinstance(ok, str) else ("PASS" if ok else "FAIL")
    results.append((cid, state, detail, list(more)))


# ---------------------------------------------------------------- typed figures
#
# A figure worth checking is: any number with a decimal point, any percentage, any number of
# 100 or more, any number with a magnitude suffix (104k, 1.2 million).
# Left alone: dates and bare years, numbers joined to letters (a code such as A2B1, a file
# name, a version, an ordinal), section and table numbering, an interval level (95% CI),
# the unit of a rate (per 100,000), and whole numbers under 100.
#
# A figure is traced when a source file holds a value v (signs are not compared) such that:
#   1. v rounded to the decimals the page shows is the figure; or
#   2. the figure is a percentage and v x 100, rounded the same way, is the figure; or
#   3. the figure is shown rounded (a suffix, as in 104k or 1.2 million, or a whole number of 100
#      or more that ends in zero, as in 5,830) and v rounded to the significant figures shown,
#      never fewer than two, is the figure. Zeros that end a whole number are not counted as shown.
# A value on a rounding boundary may go either way. Both ends of a range are checked.

MAX_SOURCE_BYTES = 25 * 1024 * 1024
EPS = 1e-9
T0, T1, FILL, HEAD = "", "", "", ""   # private-use marks, never in a page
GAPS = "    "                                    # thin, narrow, no-break and normal space
INLINE = ("a|abbr|b|bdi|bdo|cite|code|data|del|dfn|em|font|i|ins|kbd|label|mark|q|s|samp|small|span|strong|"
          "time|tspan|u|var|wbr")
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".tif", ".tiff", ".ico"}
TEXT_EXT = {".md", ".markdown", ".txt", ".log"}
MULT = {"k": 1e3, "thousand": 1e3, "M": 1e6, "mn": 1e6, "million": 1e6, "bn": 1e9, "billion": 1e9}

_NUM = (r"(?P<int>\d{1,3}(?P<sep>[," + GAPS + r"])\d{3}(?:(?P=sep)\d{3})*(?!\d)|\d+)"
        r"(?P<dec>\.\d+)?"
        r"(?:(?P<pct>[" + GAPS + r"]?(?:%|percent\b|per cent\b))"
        r"|(?P<suf>[kKmM]|bn)(?![A-Za-z0-9])"
        r"|[" + GAPS + r"]?(?P<word>(?i:thousand|million|billion)|mn|bn)\b)?")
NUMBER = re.compile(r"(?<![\w.])" + _NUM)
POOL_NUMBER = re.compile(r"(?<![\w.])(?<![A-Za-z]{2}-)" + _NUM)   # in a source file, ABC-123 is a label, not a value

_MONTH = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|"
          r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?")
_YEAR = r"(?:19|20)\d{2}"
DATE = re.compile("|".join([
    r"\b\d{4}-\d{1,2}-\d{1,2}(?:[T ]\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?\b",   # 2026-04-28, with a time
    r"\b\d{4}/\d{1,2}/\d{1,2}\b",
    r"\b\d{1,2}(?P<ds>[/.\-])\d{1,2}(?P=ds)(?:\d{4}|\d{2})\b(?![.]?\d)",                               # 28/04/2026, 28.04.26
    r"\b" + _YEAR + r"-(?:W\d{1,2}(?:-\d)?|0[1-9]|1[0-2])\b(?![-/.,]?\d)",                              # 2026-04, 2026-W17
    r"\b(?<!\d[.,])\d{1,2}(?:st|nd|rd|th)?(?:\s+of)?\s+" + _MONTH + r"(?:,?\s+" + _YEAR + r")?\b",                # 28 April 2026
    r"\b" + _MONTH + r"\s+\d{1,2}(?:st|nd|rd|th)?(?![,.]?\d)(?:,?\s+" + _YEAR + r"\b)?",               # April 28, 2026
    r"\b" + _MONTH + r",?\s+" + _YEAR + r"\b",                                                         # April 2026
    r"\b\d{1,2}:\d{2}(?::\d{2})?\b",                                                                   # a time of day
]), re.I)
FILENAME = re.compile(r"(?:[\w.\-]+[\\/])*[\w.\-]*\w\.(?:csv|tsv|json|geojson|md|txt|log|png|jpe?g|gif|webp|svg|html?|xlsx?|"
                      r"docx?|pdf|py|r|rds|zip)\b", re.I)
RANGE = re.compile(r"\s?(?:[–—−-]|to)\s?")
RANGE_PCT = re.compile(r"\s?(?:[–—−-]|to|and|or)\s?")
LEVEL_AFTER = re.compile(r"[\s\-]*\(?(?:CI|CrI|UI|PI|HDI|HPD|CL|interval|(?:confidence|credib\w+|uncertainty|predict\w+|posterior)"
                         r"(?:\s+\w+)?\s+(?:interval|limit|bound|band|level)s?)\b", re.I)
LEVEL_BEFORE = re.compile(r"\b(?:CI|CrI|UI|PI|HDI|HPD|CL|intervals?|confidence|credible|level)(?:\s+(?:of|at|is))?[\s:,(=]*$", re.I)
LABEL_BEFORE = re.compile(r"(?:\b(?:table|figure|fig\.?|section|annex|appendix|box|chapter|step|panel|page|footnote|version)|[§#])\s*$", re.I)
RATE_BEFORE = re.compile(r"(?:\bper|/)\s*$", re.I)
TAGGED = r'<span data-ref="([^"]+)">([^<]*)</span>'   # as the build writes it; any other form is read as typed text


def clean(s):
    """Text for a message: marks out, white space as single spaces."""
    return " ".join(re.sub("[" + T0 + T1 + FILL + HEAD + "]", "", s).split())


def visible_text(fragment):
    """The writer's own text in a piece of the page.

    Returns (text, derived, problems). Generated blocks, scripts and styles are left out.
    Tagged and derived figures stay in the text between marks, so that messages can show
    them, and are hidden from the search for figures. derived: (figure, method) pairs.
    """
    problems = []
    t = re.sub(r"<!--\s*gen\s*-->.*?<!--\s*/gen\s*-->", "\n", fragment, flags=re.S)
    if re.search(r"<!--\s*/?gen\s*-->", t):
        problems.append("a <!--gen--> or <!--/gen--> marker has no partner: the build wrote the page wrongly, or a marker was typed by hand")
    t = re.sub(r"<(script|style)\b.*?</\1\s*>", "\n", t, flags=re.S | re.I)
    derived = []

    def keep(inner):
        return T0 + re.sub(r"<[^>]+>", "", inner) + T1

    def one_derived(m):
        method = html.unescape(m.group(2) if m.group(2) is not None else m.group(3)).strip()
        derived.append((" ".join(html.unescape(re.sub(r"<[^>]+>", "", m.group(4))).split()), " ".join(method.split())))
        return keep(m.group(4))

    t = re.sub(r"""<(span)\b[^>]*?\bdata-derived\s*=\s*(?:"([^"]*)"|'([^']*)')[^>]*>(.*?)</span\s*>""", one_derived, t, flags=re.S | re.I)
    t = re.sub(TAGGED, lambda m: keep(m.group(2)), t)
    t = re.sub(r"<!--.*?-->", "", t, flags=re.S)
    t = re.sub(r"<(sup|sub)\b[^>]*>.*?</\1\s*>", "", t, flags=re.S | re.I)          # footnote marks, exponents, the t of Rt
    t = re.sub(r"<(?:h[1-6]|summary)\b[^>]*>", "\n" + HEAD, t, flags=re.I)
    inline = r"</?(?:" + INLINE + r")\b[^>]*>"
    t = re.sub(r"(?<=\d)(?:" + inline + r")+(?=\d)", "\n", t, flags=re.I)           # two figures side by side stay two figures
    t = re.sub(inline, "", t, flags=re.I)                                           # otherwise words run on across these
    t = re.sub(r"<[^>]+>", "\n", t)                                                 # any other tag ends a run of text
    return html.unescape(t), derived, problems


def page_figures(text):
    """The figures worth checking in visible text, in order. Each is a dict."""
    def same_length(m):
        return FILL * len(m.group(0))

    masked = re.sub(T0 + "[^" + T1 + "]*" + T1, same_length, text)
    masked = FILENAME.sub(same_length, masked)
    masked = DATE.sub(same_length, masked)
    raw = list(NUMBER.finditer(masked))
    out = []
    for i, m in enumerate(raw):
        s, e = m.span()
        before, after = masked[max(0, s - 30):s], masked[e:e + 30]
        digits = re.sub(r"\D", "", m.group("int"))
        dec = (m.group("dec") or "")[1:]
        pct = bool(m.group("pct"))
        suffix = m.group("suf") or (m.group("word") or "")
        suffix = suffix if suffix in ("M", "m") else suffix.lower()
        mults = [] if not suffix else ([1e6, None] if suffix == "m" else [MULT[suffix]])   # 5m: million, or metres
        after_prev = i > 0 and RANGE.fullmatch(masked[raw[i - 1].end():s]) is not None
        # part of a name
        if re.match(r"\.\d", after):                                    # 1.2.3: numbering or a version
            continue
        if not pct and not suffix and (after[:1] == "_" or re.match(r"(?:st|nd|rd|th)\b|[A-Za-z]+\d", after)):
            continue
        if re.search(r"[A-Za-z]{2}-$", before) and not after_prev and not (pct or suffix or dec or m.group("sep")):   # ABC-123
            continue
        # the second half of a range gives its unit to the first: 5–14%, 80–128k
        if i + 1 < len(raw) and not pct and not suffix:
            nxt, gap = raw[i + 1], masked[e:raw[i + 1].start()]
            if nxt.group("pct") and RANGE_PCT.fullmatch(gap):
                pct = True
            elif (nxt.group("suf") or nxt.group("word")) and RANGE.fullmatch(gap):
                k = nxt.group("suf") or nxt.group("word")
                k = k if k in ("M", "m") else k.lower()
                mults = [1e6 if k == "m" else MULT[k], None]
        value = float(digits + ("." + dec if dec else ""))
        plain = not pct and not mults and not dec and not m.group("sep")
        if pct and LEVEL_AFTER.match(after):                                           # 95% CI
            continue
        word = LEVEL_BEFORE.search(before) if pct and not dec and 50 <= value < 100 else None
        if word and not re.search(r"%\s*$", before[:word.start()]):                    # CI 95%, but not the bounds in 95% CI 17%–18%
            continue
        if not pct and not mults and not dec and RATE_BEFORE.search(before) and re.fullmatch(r"10{2,}", digits):   # per 100,000
            continue
        if plain and len(digits) == 4 and 1900 <= value <= 2100:                       # a year
            continue
        numbered_heading = (before.rstrip(" ").endswith(HEAD) and len(digits) <= 2 and len(dec) <= 2
                            and re.match(r"[.:)]?[ \t\u00a0]+[^\W\d]", after))
        if not pct and not mults and not m.group("sep") and (LABEL_BEFORE.search(before) or numbered_heading):
            continue                                                                   # Table 3.2, a heading "3.2 Severity"
        if not (dec or pct or mults or value >= 100):
            continue
        out.append({"shown": " ".join(m.group(0).split()), "start": s, "end": e, "digits": digits, "dec": dec,
                    "value": value, "pct": pct, "mults": mults})
    return out


class Pool:
    """Every number held by the files a page shows or cites. Signs are dropped: -12.5 is held as 12.5."""

    def __init__(self):
        self.values = set()
        self.sorted = []

    def add(self, x):
        v = abs(float(x))
        if math.isfinite(v):
            self.values.add(v)

    def add_text(self, text):
        """Numbers written in running text, or in a table cell that is not one plain number."""
        for whole, sep, dec, _pct, suf, word in set(POOL_NUMBER.findall(DATE.sub(" ", text))):
            v = float(re.sub(r"\D", "", whole) + dec)
            k = suf or word
            k = k if k in ("M", "m") else k.lower()
            if k and k != "m":
                self.add(v * MULT[k])
            else:
                self.add(v)
                if k == "m":
                    self.add(v * 1e6)
            if sep == " ":   # "12 345" may be one number or two
                for part in whole.split(" "):
                    self.add(float(part))

    def add_strings(self, strings):
        rest = []
        for s in strings:
            try:
                self.add(float(s))
            except ValueError:
                rest.append(s)
        if rest:
            self.add_text("\n".join(rest))

    def add_json(self, obj):
        strings, stack = set(), [obj]
        while stack:
            x = stack.pop()
            if isinstance(x, bool) or x is None:
                continue
            if isinstance(x, (int, float)):
                self.add(x)
            elif isinstance(x, str):
                strings.add(x)
            elif isinstance(x, dict):
                stack.extend(x.values())
            elif isinstance(x, list):
                stack.extend(x)
        self.add_strings(strings)

    def add_table(self, path, delimiter):
        csv.field_size_limit(2 ** 31 - 1)
        cells = set()
        try:
            with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
                first = f.readline()
                f.seek(0)
                if delimiter == "," and first.count(";") > first.count(","):
                    delimiter = ";"
                for row in csv.reader(f, delimiter=delimiter):
                    cells.update(row)
        except csv.Error:   # not a table after all: read it as text
            with open(path, encoding="utf-8-sig", errors="replace") as f:
                self.add_text(f.read())
            return
        self.add_strings(cells)

    def seal(self):
        self.sorted = sorted(self.values)

    def between(self, lo, hi):
        """Pool values from lo to hi, both ends included, with a hair's width of slack for values on a rounding boundary."""
        tol = EPS * max(1.0, abs(hi))
        i = bisect.bisect_left(self.sorted, lo - tol)
        while i < len(self.sorted) and self.sorted[i] <= hi + tol:
            yield self.sorted[i]
            i += 1

    def holds(self, lo, hi):
        return next(self.between(lo, hi), None) is not None


def rounds_to(v, target, sig):
    """True when v rounded to sig significant figures is target. On a rounding boundary either direction is accepted."""
    if v <= 0:
        return False
    step = 10.0 ** (Decimal(repr(v)).adjusted() - sig + 1)
    q = v / step
    tol = EPS * max(1.0, q)
    return any(abs(r * step - target) <= EPS * max(1.0, target) for r in {math.floor(q + 0.5 - tol), math.floor(q + 0.5 + tol)})


def shown_to(pool, target, digits_shown):
    """A pool value that gives target when rounded to the significant figures shown (never fewer than two)."""
    sig = max(2, digits_shown)
    step = 10.0 ** (Decimal(repr(target)).adjusted() - sig + 1)
    return any(rounds_to(v, target, sig) for v in pool.between(target - step / 2, target + step / 2))


def traced(fig, pool):
    """True when a file holds the figure. The three ways a figure may match are in the skill's documentation."""
    whole, dec = fig["digits"].lstrip("0") or "0", fig["dec"]
    for mult in fig["mults"] or [None]:
        if mult is not None:                        # 104k, 15.5k, 1.2 million: significant figures of the number before the suffix
            shown = len((whole + dec).lstrip("0")) if dec else len(whole.rstrip("0"))
            if shown_to(pool, fig["value"] * mult, shown):
                return True
            continue
        if fig["mults"] and not (dec or fig["pct"] or fig["value"] >= 100):
            return True                             # 5m read as five metres: a small whole number, not checked
        half = 0.5 * 10 ** -len(dec)
        if pool.holds(fig["value"] - half, fig["value"] + half):                    # the value, rounded to the decimals shown
            return True
        if fig["pct"] and pool.holds((fig["value"] - half) / 100, (fig["value"] + half) / 100):   # a proportion shown as a percentage
            return True
        if not fig["pct"] and not dec and fig["value"] >= 100 and whole.endswith("0"):   # 5,830: shown rounded
            if shown_to(pool, fig["value"], len(whole.rstrip("0"))):
                return True
    return False


def load_sources(sources_path, indicators_path, data, page_path=None):
    """The pool, and what could not be read. Returns (pool, read, missing, too_big, unread)."""
    side = json.load(open(sources_path, encoding="utf-8"))
    if not isinstance(side, dict) or not isinstance(side.get("files", []), list):
        raise ValueError('expected {"indicators": ..., "body": ..., "files": [...]}')
    base = os.path.dirname(os.path.abspath(sources_path))

    def full(p):
        return os.path.normcase(os.path.abspath(p if os.path.isabs(p) else os.path.join(base, p)))

    pool = Pool()
    pool.add_json(data)
    skip = {os.path.normcase(os.path.abspath(p)) for p in (indicators_path, page_path) if p} | ({full(side["body"])} if isinstance(side.get("body"), str) else set())
    read, missing, too_big, unread = 1, [], [], []
    for entry in side.get("files", []):
        path = full(str(entry))
        if path in skip:   # the indicators file is already in; the writer's own text and the page are never a source
            continue
        skip.add(path)
        name, ext = os.path.basename(str(entry)), os.path.splitext(path)[1].lower()
        if not os.path.isfile(path):
            missing.append(str(entry))
        elif ext in IMAGE_EXT:
            continue
        elif ext not in TEXT_EXT and ext not in (".csv", ".tsv", ".json"):
            unread.append(name)
        elif os.path.getsize(path) > MAX_SOURCE_BYTES:
            too_big.append(f"{name} ({os.path.getsize(path) / 1048576:.0f} MB)")
        else:
            if ext in (".csv", ".tsv"):
                pool.add_table(path, "\t" if ext == ".tsv" else ",")
            else:
                with open(path, encoding="utf-8-sig", errors="replace") as f:
                    text = f.read()
                try:
                    pool.add_json(json.loads(text)) if ext == ".json" else pool.add_text(text)
                except ValueError:
                    pool.add_text(text)
            read += 1
    pool.seal()
    return pool, read, missing, too_big, unread


def check_typed_figures(page, page_path, sources_path, indicators_path, data):
    cid = "Every typed figure can be traced"
    start = page.find("<main")
    if start < 0:
        record(cid, False, "not run: the page has no <main> element, so the Situation report text cannot be found")
        return
    nxt = page.find('<div class="tabpanel', start)
    end = page.rfind("</main>", start, nxt if nxt > 0 else len(page))
    text, derived, problems = visible_text(page[start:end if end > 0 else len(page)])
    figures = page_figures(text)

    unstated = [fig for fig, method in derived if not method]
    stated = [(fig, method) for fig, method in derived if method]
    notes = []
    if stated:
        n = len(stated)
        notes.append(("Figures worked out by the writer", "NOTE", f"{n} figure{'s' if n != 1 else ''} marked as worked out by the writer: a person must check each",
                      [f"{fig}  <-  {method}" for fig, method in stated]))
    try:
        trace_typed_figures(cid, text, figures, unstated, problems, notes, sources_path, indicators_path, data, page_path)
    finally:
        for note in notes:
            record(*note)


def trace_typed_figures(cid, text, figures, unstated, problems, notes, sources_path, indicators_path, data, page_path):
    if unstated:
        problems.append(f"{len(unstated)} figure(s) marked data-derived without saying how they were worked out: {', '.join(unstated[:10])}")

    if not os.path.isfile(sources_path):
        record(cid, False, f"not run: no sources file at {sources_path}. The build writes it beside the page; build the page again, or pass --sources")
        return
    try:
        pool, read, missing, too_big, unread = load_sources(sources_path, indicators_path, data, page_path)
    except (ValueError, OSError) as err:
        record(cid, False, f"not run: the sources file could not be read ({err})")
        return
    if too_big:
        notes.append(("Source files too large to read", "NOTE", f"over 25 MB, not searched for figures: {'; '.join(too_big)}. A figure held only there shows as not traced"))
    if unread:
        notes.append(("Source files not read", "NOTE", f"not CSV, TSV, JSON, Markdown, text or log, so not searched for figures: {'; '.join(unread[:20])}"
                      + (f" and {len(unread) - 20} more" if len(unread) > 20 else "")))
    if missing:
        problems.append(f"{len(missing)} file(s) in the sources list are not on disk: {'; '.join(missing[:10])}" + (" ..." if len(missing) > 10 else ""))

    lost, order = {}, []
    for fig in figures:
        if not traced(fig, pool):
            if fig["shown"] not in lost:
                order.append(fig["shown"])
                lost[fig["shown"]] = [0, "..." + clean(text[max(0, fig["start"] - 40):fig["end"] + 40]) + "..."]
            lost[fig["shown"]][0] += 1
    summary = f"{len(figures)} typed figures, {len(pool.sorted):,} values from {read} file{'s' if read != 1 else ''}"
    if not order and not problems:
        record(cid, True, f"{summary}: all traced" if figures else f"no typed figures in the Situation report ({len(pool.sorted):,} values from {read} file{'s' if read != 1 else ''} read)")
        return
    more = [f"{shown}{'  (x' + str(lost[shown][0]) + ')' if lost[shown][0] > 1 else ''}   {lost[shown][1]}" for shown in order[:40]]
    if len(order) > 40:
        more.append(f"and {len(order) - 40} more figures not traced")
    detail = "; ".join(problems)
    if order:
        detail = (f"{summary}: {len(order)} not found in any file the page shows or cites. For each: correct the figure; or name the file that "
                  "holds it in a data-source attribute on its element, so that the file is cited, and build again; or remove the figure. "
                  "Never keep a figure that no file holds. A figure worked out from cited figures goes in <span data-derived=\"how\">"
                  + ("; " + detail if detail else ""))
    record(cid, False, detail, more)


# ---------------------------------------------------------------- the dashboard tab

def arrays_under(text, key):
    """Every JSON array held as "key":[...] in text."""
    out, decoder = [], json.JSONDecoder()
    for m in re.finditer(r'"%s"\s*:\s*(?=\[)' % re.escape(key), text):
        try:
            out.append(decoder.raw_decode(text, m.end())[0])
        except ValueError:
            continue
    return out


# The names below are the dashboard template's own. They are the same whatever the areas are called
# in the data in hand: an "area" is a unit of the finest level the data has, a "group" a unit of the
# level above it, when the data has one. What the data calls its levels is in meta.labels of the
# indicators file, and that is what the messages use.
DASH_AREA_SELECT, DASH_GROUP_SELECT = "fWard", "fZone"   # id of each selector in the dashboard page
DASH_AREAS, DASH_GROUPS = "wards", "zones"               # lists in the dashboard's data: one row for each area, one name for each group
DASH_ROW_AREA, DASH_ROW_GROUP = "ward", "zone"           # in a row for an area: its name, and the group it belongs to


def check_dashboard(dash, labels=None):
    """labels: meta.labels of the indicators file, {"area1": name of the group level, "area2": name of the area level}."""
    cid = "The dashboard still switches between areas"
    if dash is None:
        record(cid, "NOTE", "no Dashboard tab in this page")
        return
    labels = labels if isinstance(labels, dict) else {}

    def level(key):
        name = " ".join(str(labels.get(key) or "").split())
        return f" ({name})" if name else ""

    def count(n, word):
        return f"{n} {word}{'s' if n != 1 else ''}"

    def has_selector(sid):
        return re.search(r"""\bid\s*=\s*["']%s["']""" % re.escape(sid), dash) is not None

    # the rows for the areas, not the outlines for the map, which the dashboard holds under the same name
    rows = max((a for a in arrays_under(dash, DASH_AREAS) if a and all(isinstance(x, dict) and DASH_ROW_AREA in x for x in a)), key=len, default=[])
    areas = {str(x[DASH_ROW_AREA]) for x in rows if x[DASH_ROW_AREA] not in (None, "")}
    groups = {str(x) for x in max(arrays_under(dash, DASH_GROUPS), key=len, default=[]) if x not in (None, "")}
    if not groups:
        groups = {str(x[DASH_ROW_GROUP]) for x in rows if x.get(DASH_ROW_GROUP) not in (None, "")}
    age_lists = len(re.findall(r'"ages"\s*:\s*\[\s*-?\d', dash))
    wrong = []
    if not has_selector(DASH_AREA_SELECT):
        wrong.append(f'no selector for the area{level("area2")} (id="{DASH_AREA_SELECT}")')
    if len(groups) > 1 and not has_selector(DASH_GROUP_SELECT):   # with one group, or one level of areas, there is nothing to choose
        wrong.append(f'no selector for the group of areas{level("area1")} (id="{DASH_GROUP_SELECT}")')
    if len(areas) < 2:
        wrong.append(f'its data holds {count(len(areas), "area")}{level("area2")}: at least two are needed for the reader to switch between them')
    if age_lists:
        wrong.append(f'its data holds {age_lists} list{"s" if age_lists != 1 else ""} of single ages ("ages":[...]), one value per person: '
                     "a page that is shared holds counts by age group only")
    ok = (f'selector for the area present; {count(len(areas), "area")}{level("area2")} in its data'
          + (f', in {count(len(groups), "group")}{level("area1")}' if groups else ", at one level")
          + "; no list of single ages")
    record(cid, not wrong, "; ".join(wrong) if wrong else ok)


# ---------------------------------------------------------------- names and identifiers
#
# Which columns hold personal data is read from the mapping file, never from fixed sheet or column
# names. A role is the canonical name on the left of a table's "columns" in the mapping
# (references/mapping-format.md); the name on the right is the column in the source file.
NAME_ROLES = ("name", "contact_name", "named_by")   # a person's name: the columns prepare_data.py leaves out of every table it writes
ID_ROLES = ("id",)                                  # the identifier of a record
MIN_NAME, MIN_ID = 5, 6                             # a shorter value is not searched for: it would match ordinary words and numbers
MIN_ID_PLAIN = 9                                    # an identifier with no letter in it is searched for only from this length: a shorter one can equal a count


def id_forms(v):
    """An identifier as the source holds it, and as prepare_data.py writes it after cleaning."""
    if isinstance(v, bool):
        return set()
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = str(v).strip()
    forms = {s, re.sub(r"\.0+$", "", s)}
    digits = re.sub(r"\D", "", s).lstrip("0")
    if digits:
        forms.add(digits)
    return forms


def read_personal_columns(mapping_path):
    """The names and identifiers in the source tables of a mapping file.

    Files are found as prepare_data.py finds them: a path in the mapping is relative to the folder
    of the mapping file, a .csv is read as a CSV file and anything else as a workbook, from the
    sheet the mapping names (the first sheet when it names none).

    Returns (names, ids, seen, problems). seen counts the tables and columns read for each kind.
    problems lists what could not be read. No value from the data is put in a message.
    """
    import pandas as pd

    with open(mapping_path, encoding="utf-8") as f:
        mapping = json.load(f)
    tables = mapping.get("tables") if isinstance(mapping, dict) else None
    if not isinstance(tables, dict):
        raise ValueError('it has no "tables"')
    base = os.path.dirname(os.path.abspath(mapping_path))
    names, ids, problems = set(), set(), []
    seen = {"name_tables": 0, "name_columns": 0, "id_tables": 0, "id_columns": 0}
    books, frames = {}, {}
    try:
        for table, spec in tables.items():
            if not isinstance(spec, dict) or not spec.get("file") or not isinstance(spec.get("columns"), dict):
                continue
            cols = {role: src for role, src in spec["columns"].items() if src and role in NAME_ROLES + ID_ROLES}
            if not cols:
                continue
            path = os.path.join(base, spec["file"])
            is_csv = os.path.splitext(path)[1].lower() == ".csv"
            sheet = None if is_csv else (spec.get("sheet") or 0)
            where = f'table "{table}": {spec["file"]}' + (f', sheet "{sheet}"' if isinstance(sheet, str) else "")
            if not os.path.isfile(path):
                problems.append(f"{where}: no file at {os.path.normpath(path)}")
                continue
            try:
                if (path, sheet) not in frames:
                    if is_csv:
                        frames[path, sheet] = pd.read_csv(path, dtype=object)
                    else:
                        if path not in books:
                            books[path] = pd.ExcelFile(path)
                        if isinstance(sheet, str) and sheet not in books[path].sheet_names:
                            problems.append(f"{where}: the file has no sheet of that name")
                            continue
                        frames[path, sheet] = pd.read_excel(books[path], sheet_name=sheet, dtype=object)
                df = frames[path, sheet]
            except Exception as err:  # noqa: BLE001  the text of the error is not shown: it could quote the data
                problems.append(f"{where}: could not be read ({type(err).__name__})")
                continue
            absent = [str(src) for src in cols.values() if src not in df.columns]
            if absent:
                problems.append(f"{where}: no column named {', '.join(absent)}")
                continue
            for kind, roles, into in (("name", NAME_ROLES, names), ("id", ID_ROLES, ids)):
                mine = [src for role, src in cols.items() if role in roles]
                seen[kind + "_tables"] += bool(mine)
                seen[kind + "_columns"] += len(mine)
                for src in mine:
                    for v in df[src].dropna():
                        if kind == "name":
                            into.add(str(v).strip())
                        else:
                            into.update(id_forms(v))
    finally:
        for book in books.values():
            book.close()
    return names, ids, seen, problems


def stands_alone(text, start, end):
    """True when text[start:end] is not part of a longer word or number."""
    before, after = text[max(0, start - 2):start], text[end:end + 2]
    if before[-1:].isalnum() or after[:1].isalnum():
        return False
    if text[start].isdigit() and re.fullmatch(r"\d\.", before):        # the decimals of 12.345678
        return False
    if text[end - 1].isdigit() and re.fullmatch(r"\.\d", after):       # the whole part of 345678.9
        return False
    return True


def find_values(values, parts, alone=False):
    """Where any of values is held in parts, which are (label, text, numbered) triples.

    A value can only be in a text if its first five characters are, which keeps this fast for
    many thousands of values. The text is searched as written and with its HTML entities decoded.
    alone: count a value only where it stands alone, not inside a longer word or number.
    Returns one place for each value found in each part: the label, with the line of that part
    when numbered is true. The value itself is never returned.
    """
    places = []
    for label, text, numbered in parts:
        decoded = html.unescape(text)
        texts = [text] if decoded == text else [text, decoded]
        starts = {t[i:i + 5] for t in texts for i in range(len(t) - 4)}
        for x in values:
            if x[:5] not in starts:
                continue
            for t in texts:
                at = t.find(x)
                while at >= 0 and alone and not stands_alone(t, at, at + len(x)):
                    at = t.find(x, at + 1)
                if at >= 0:
                    places.append(f"{label}, line {t.count(chr(10), 0, at) + 1}" if numbered else label)
                    break
    return places


def check_personal_data(mapping_path, page, framed, data):
    """No name, and no record identifier, from the source data is in what the reader is given.

    page: the page without the framed tabs that were decoded. framed: those tabs, each as its own page.
    """
    names_cid, ids_cid = "No names from the data", "No record identifiers from the data"
    try:
        import pandas  # noqa: F401
    except ImportError:
        record(names_cid, False, "not run: pandas is needed, and openpyxl to read a workbook")
        return
    if not os.path.isfile(mapping_path):
        record(names_cid, False, f"not run: no mapping file at {mapping_path}. It says which columns of the data hold names")
        return
    try:
        names, ids, seen, problems = read_personal_columns(mapping_path)
    except (ValueError, OSError) as err:
        record(names_cid, False, f"not run: the mapping file {mapping_path} could not be read ({err})")
        return
    if problems:
        record(names_cid, False, f"not run: {len(problems)} source table{'s' if len(problems) != 1 else ''} named in {mapping_path} could not be read. "
               "Correct the mapping or put the file back, then check again", problems)
        return

    def places_lines(places):
        shown = sorted(set(places))
        return shown[:20] + ([f"and {len(shown) - 20} more places"] if len(shown) > 20 else [])

    def tabs_cols(kind):
        t, c = seen[kind + "_tables"], seen[kind + "_columns"]
        return f"{c} column{'s' if c != 1 else ''} in {t} table{'s' if t != 1 else ''} of the mapping"

    tab_parts = [(f"the page held in the {key} tab", text, True) for key, text in framed.items()]
    page_parts = [("the page", page, True)] + tab_parts
    # names
    if not seen["name_columns"]:
        record(names_cid, True, "the mapping maps no column that holds a person's name, so there was no name to search for")
        record("Names in the data", "NOTE", "a person must confirm that the data holds no names. If a column does hold them, give it its role in the mapping "
               f"({', '.join(NAME_ROLES)}) and check again")
    else:
        search = {form for x in names for form in (x, " ".join(x.split())) if len(form) >= MIN_NAME}
        n = sum(len(x) >= MIN_NAME for x in names)
        short = len(names) - n
        read = (f"{n:,} names read from {tabs_cols('name')}"
                + (f" ({short:,} more of under {MIN_NAME} characters not searched for)" if short else ""))
        if not search:
            record(names_cid, "NOTE", f"no name of {MIN_NAME} or more characters in {tabs_cols('name')}, so nothing could be searched for: "
                   "a person must read the page for names")
        else:
            places = find_values(search, page_parts + [("the indicators file", json.dumps(data, ensure_ascii=False), False)])
            record(names_cid, not places, f"{read}, searched for in the page, its framed tabs and the indicators file; found {len(places)}"
                   + (". Each place is listed below without the name: remove it there" if places else ""), places_lines(places))
    # record identifiers
    if seen["id_columns"]:
        rule = f"{MIN_ID} or more characters with a letter, or {MIN_ID_PLAIN} or more characters"
        search = {x for x in ids if len(x) >= MIN_ID_PLAIN or (len(x) >= MIN_ID and any(ch.isalpha() for ch in x))}
        if not search:
            record(ids_cid, "NOTE", f"not searched for: the identifiers in {tabs_cols('id')} are short or plain numbers, which cannot be told from a count in the page "
                   f"(only an identifier of {rule} is searched for). A person must check that the page lists no record identifiers")
        else:
            places = find_values(search, page_parts, alone=True)
            record(ids_cid, not places, f"{len(search):,} identifiers of {rule} read from {tabs_cols('id')}, searched for in the page and its framed tabs; found {len(places)}"
                   + (". Each place is listed below without the identifier: remove it there" if places else ""), places_lines(places))


# ---------------------------------------------------------------- main

def finish():
    """Print every check and leave: exit code 1 if any failed."""
    width = max(len(c) for c, _, _, _ in results)
    for cid, state, detail, more in results:
        print(f"{state}  {cid.ljust(width)}  {detail}")
        for line in more:
            print(f"        {line}")
    sys.exit(1 if any(state == "FAIL" for _, state, _, _ in results) else 0)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", required=True)
    ap.add_argument("--workdir", help="the work folder: it holds mapping.json and indicators/indicators.json")
    ap.add_argument("--indicators", help="the indicators file the page was built from (default: indicators/indicators.json in the work folder)")
    ap.add_argument("--sources", help="the list of files the page shows or cites, written by the build (default: the page path with _sources.json in place of .html)")
    ap.add_argument("--narrative", help=argparse.SUPPRESS)   # no longer used
    ap.add_argument("--workbook", help=argparse.SUPPRESS)    # no longer used
    ap.add_argument("--max-kb", type=int, default=8192)
    a = ap.parse_args()
    if a.narrative:
        record("Narrative file", "NOTE", "--narrative is no longer needed and was ignored: the report text is checked in the page itself")
    if a.workbook:
        record("Workbook", "NOTE", "--workbook is no longer needed and was ignored: the names check reads the files named in mapping.json in the work folder")
    if not a.workdir:
        record("Command line", False, "not run: --workdir is needed. Give the work folder, which holds mapping.json and indicators/indicators.json: "
               "check_report.py --html PAGE --workdir WORK")
        finish()
    indicators_path = a.indicators or os.path.join(a.workdir, "indicators", "indicators.json")
    for what, path in (("page", a.html), ("indicators file", indicators_path)):
        if not os.path.isfile(path):
            record("Command line", False, f"not run: no {what} at {path}")
            finish()
    raw_page = open(a.html, encoding="utf-8").read()
    data = json.load(open(indicators_path, encoding="utf-8"))
    meta = data.get("meta") if isinstance(data, dict) else None
    if not isinstance(meta, dict) or not meta.get("cutoff"):
        record("Indicators file", False, f"{indicators_path} is not an indicators file of the work folder: it has no meta.cutoff. "
               "Leave --indicators out to use indicators/indicators.json in the work folder")
        meta = meta if isinstance(meta, dict) else {}
    try:
        refs, refs_error = Refs(data), None
    except Exception as err:  # noqa: BLE001
        refs, refs_error = None, err
    sources_path = a.sources or (os.path.splitext(a.html)[0] + "_sources.json")

    kb = len(raw_page.encode("utf-8")) / 1024
    record("One file under the size limit", kb <= a.max_kb, f"{kb:.0f} KB (limit {a.max_kb} KB)")

    # An image or font held in the page is a long run of letters and digits. It is cut to its first
    # few characters here, so that no check reads it as text.
    def lean(s):
        return re.sub(r"(data:(?:image|font)/[\w.+-]+;base64,)[A-Za-z0-9+/=]+", r"\1", s)

    page = lean(raw_page)
    # a product that keeps its own page (the Dashboard tab) is held as escaped text: decode it, so that it is checked as well
    framed, unreadable = {}, []
    for key, src in re.findall(r'<script type="application/json" id="tabsrc-([^"]*)">(.*?)</script>', page, flags=re.S):
        try:
            framed[key] = lean(str(json.loads(src)))
        except ValueError:
            unreadable.append(key)

    # anything that could load from outside
    patterns = {
        "address with a scheme or //": r"""(?:src|href|action|poster|data|xlink:href)\s*=\s*["']?\s*(?:[a-z][a-z0-9+.-]*:)?//""",
        "css url() or @import": r"url\(|@import",
        "script network call": r"\bfetch\s*\(|XMLHttpRequest|WebSocket|EventSource|sendBeacon|importScripts|\bimport\s*\(",
        "external element": r"<(?:link|iframe|object|embed|base|audio|video|source)\b|<script[^>]*\bsrc\b",
        "any http(s) address": r"https?://",
    }
    # a link the reader may follow loads nothing; it is allowed in the written tabs only, and counted
    docs = "".join(re.findall(r'<article class="doc">.*?</article>', page, flags=re.S))
    links = re.findall(r'<a href="https?://[^"]*">', docs)
    scan = page
    for link in set(links):
        scan = scan.replace(link, "<a>")
    scan += "\n".join(framed.values()).replace("http://www.w3.org/", "")  # XML namespace names in drawing code are labels, not addresses
    hits = {k: len(re.findall(p, scan, flags=re.I)) for k, p in patterns.items()}
    record("Nothing loaded from outside", not any(hits.values()) and not unreadable,
           ("; ".join(f"{k}: {v}" for k, v in hits.items() if v) or "no external references")
           + (f"; framed tab that cannot be decoded: {', '.join(unreadable)}" if unreadable else "")
           + (f"; {len(links)} links for the reader to follow in the written tabs (a person must check each address)" if links else ""))
    record("Content security policy", "Content-Security-Policy" in page and "default-src 'none'" in page, "meta policy with default-src 'none'")

    # tagged figures
    tagged = re.findall(TAGGED, page)
    wrong = [f"the indicators file could not be read as the build reads it ({refs_error!r})"] if tagged and refs is None else []
    for ref, shown in tagged if refs is not None else []:
        ref, shown = html.unescape(ref), html.unescape(shown)
        try:
            expect = refs.text(ref)
        except Exception as err:  # noqa: BLE001
            wrong.append(f"{ref}: cannot resolve ({err!r})")
            continue
        if shown != expect:
            wrong.append(f"{ref}: page shows {shown!r}, indicators file gives {expect!r}")
    record("Figures match the indicators file", not wrong,
           (f"{len(tagged)} tagged figure{'s' if len(tagged) != 1 else ''} checked" if tagged else "no tagged figures were used in this page") + ("; " + "; ".join(wrong[:5]) if wrong else ""))

    check_typed_figures(page, a.html, sources_path, indicators_path, data)

    # images
    images = re.findall(r"<img\b[^>]*>", page + "\n" + "\n".join(framed.values()), flags=re.I)
    not_held, no_alt = 0, 0
    for tag in images:
        src = re.search(r"""\bsrc\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", tag, flags=re.I)
        alt = re.search(r"""\balt\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", tag, flags=re.I)
        not_held += not (src and next(g for g in src.groups() if g is not None).strip().lower().startswith("data:"))
        no_alt += not (alt and html.unescape(next(g for g in alt.groups() if g is not None)).strip())
    record("Figures from files are held in the page and described", not not_held and not no_alt,
           (f"{len(images)} image{'s' if len(images) != 1 else ''}, each held in the page with alt text" if images else "no images in this page") if not not_held and not no_alt
           else f"{len(images)} images; {not_held} not held in the page as a data: image; {no_alt} without alt text")

    body_text = re.sub(r"<(script|style)\b.*?</\1>", "", page, flags=re.S)
    record("No unfilled placeholders in the page", "{{" not in body_text and "}}" not in body_text, "no stray {{ or }}")
    tabs = re.findall(r'<button type="button" role="tab"[^>]*>([^<]*)</button>', page)
    if tabs:
        unfinished = len(re.findall(r'<div class="doc-todo">', page))
        panels = len(re.findall(r'<div class="tabpanel', page))
        record("Every tab has its content", panels == len(tabs), f"{len(tabs)} tabs: {', '.join(html.unescape(t) for t in tabs)}"
               + (f". {unfinished} marked as incomplete previews: say so in your reply" if unfinished else ""))

    # required content
    head = page[: page.find("<main")] if "<main" in page else page
    try:
        cutoff = long_date(meta["cutoff"])
        record("Cut-off date in the header", cutoff in re.sub(r"<[^>]+>", "", head), cutoff)
    except (KeyError, TypeError, ValueError, IndexError):
        record("Cut-off date in the header", False, "not run: the indicators file gives no cut-off date (meta.cutoff)")
    record("Review status in the header", "DRAFT FOR REVIEW" in head or "REVIEWED" in head, "status present in header")
    # a view says how many of its periods are incomplete (data-incomplete): with none, it needs no band; a view that does not say needs one
    views = re.findall(r'<figure data-b="(\w+)" data-g="(\w+)"([^>]*)>(.*?)</figure>', page, flags=re.S)
    unmarked = [f"{b}-{g}" for b, g, attrs, body in views
                if not re.search(r"""\bdata-incomplete\s*=\s*["']?0+["']?(?![\w.])""", attrs) and ('class="band"' not in body or "Shaded: incomplete" not in body)]
    record("Incomplete period marked in every curve view", not unmarked,
           f"{len(views)} views; unmarked: {unmarked or 'none'}" if views else "no curve of this skill's own in the report")

    check_dashboard(framed.get("dashboard"), meta.get("labels"))

    # a framed tab that was decoded is searched as its own page, so its escaped text is left out of the page here: one place, reported once
    own = re.sub(r'(<script type="application/json" id="tabsrc-([^"]*)">)(.*?)(</script>)',
                 lambda m: m.group(0) if m.group(2) not in framed else m.group(1) + m.group(4), page, flags=re.S)
    check_personal_data(os.path.join(a.workdir, "mapping.json"), own, framed, data)

    finish()


if __name__ == "__main__":
    main()
