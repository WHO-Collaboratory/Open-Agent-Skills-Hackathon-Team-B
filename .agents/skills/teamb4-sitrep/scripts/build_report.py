#!/usr/bin/env python3
"""Build the situation report as one self-contained HTML file, plus a short text summary.

Usage:

    python3 build_report.py --workdir WORK --body report.html --out sitrep.html \\
        [--summary-out summary.md] [--root FOLDER] [--geo boundaries.geojson] \\
        [--title "..."] [--report-number N] [--issue-date YYYY-MM-DD] [--issuer "..."] \\
        [--status draft|reviewed]
    python3 build_report.py --workdir WORK --list-parts

You write the report: --body is an HTML fragment of <section> elements, composed freely.
This script only does what cannot be typed:

  - <div data-own="NAME"></div> becomes a chart or table drawn from this skill's own
    indicators (WORK/indicators/indicators.json, written by epi_indicators.py for whatever
    data the mapping described). --list-parts says which parts this dataset supports;
  - {{counts.cases}} becomes that figure from the indicators file;
  - <img src="file">, <table data-csv="file">, <div data-chart=... data-csv="file"> take the
    file into the page (embed.py), so that a figure or table made by any other analysis can
    be shown; data-source="file" cites a file;
  - the section menu, the header, the list of sources and the tabs for the other products.

Nothing here knows the names of sheets, columns, areas or interventions: they come from the
indicators file. It reads no clock and makes no network calls. The page it writes loads
nothing from outside. The same inputs give the same file.
"""
import argparse
import datetime as dt
import html
import json
import math
import os
import re
import sys
from decimal import ROUND_HALF_UP, Decimal

sys.dont_write_bytecode = True  # leave no __pycache__ in the skill folder
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import embed  # noqa: E402

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
DEFINITIONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "references", "indicator-definitions.json")
esc = html.escape


# ---------------------------------------------------------------- formatting

def half_up(x, places=0):
    q = Decimal(1).scaleb(-places)
    return Decimal(str(x)).quantize(q, rounding=ROUND_HALF_UP)


def fmt(value, kind="int"):
    """Numbers drawn by this script. Percentages: one decimal under 10, whole above."""
    if value is None:
        return "n/a"
    if kind == "int":
        return f"{int(half_up(value)):,}"
    if kind == "pct":
        return f"{half_up(value, 1)}%" if abs(value) < 10 else f"{int(half_up(value))}%"
    if kind == "dec1":
        return f"{half_up(value, 1)}"
    return str(value)


def fnum(v):
    """A placeholder's value as text, the same way in every tab: whole numbers with separators, others to one decimal."""
    if isinstance(v, bool) or v is None:
        return str(v)
    if isinstance(v, int):
        return f"{v:,}"
    if isinstance(v, float):
        return f"{v:,.0f}" if abs(v) >= 100 else f"{v:,.1f}".rstrip("0").rstrip(".")
    return str(v)


def d(s):
    return dt.date.fromisoformat(str(s)[:10])


def long_date(s):
    x = d(s)
    return f"{x.day} {MONTHS[x.month - 1]} {x.year}"


def short_date(s):
    x = d(s)
    return f"{x.day} {MONTHS[x.month - 1][:3]}"


def date_range(pair):
    a, b = d(pair[0]), d(pair[1])
    if (a.year, a.month) == (b.year, b.month):
        return f"{a.day} to {b.day} {MONTHS[b.month - 1]} {b.year}"
    if a.year == b.year:
        return f"{a.day} {MONTHS[a.month - 1]} to {b.day} {MONTHS[b.month - 1]} {b.year}"
    return f"{long_date(pair[0])} to {long_date(pair[1])}"


def join_words(items):
    items = [str(x) for x in items]
    if not items:
        return "none"
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def trend_words(change):
    if change is None:
        return "not compared (too few in the previous period)"
    if abs(change) < 0.5:
        return "no change"
    return ("up " if change > 0 else "down ") + fmt(abs(change), "pct")


# ---------------------------------------------------------------- placeholders

class Refs:
    """Resolve a placeholder to display text.

    A placeholder is a dotted path into the indicators file: counts.cases, severity.deaths,
    headline.cases.period (headline rows are addressed by their id), delays.onset_to_report.median.
    Also: cut_off, period, previous_period; date:PATH for a date in words; area:NAME.KEY for one
    area's row; and two endings, PATH.trend (direction and size of a headline row's change) and
    PATH.days (the value with its unit).
    """

    QUARTILES = {"median": 0, "q25": 1, "q75": 2, "n": 3}

    def __init__(self, data):
        self.data = data
        self.meta = data["meta"]
        self.ctx = dict(data)
        self.ctx["headline"] = {h["id"]: h for h in data.get("headline") or []}
        self.areas = {r["area2"]: r for r in data.get("areas") or []}

    def value(self, path, root=None):
        cur = self.ctx if root is None else root
        for part in path.split("."):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            elif isinstance(cur, list) and part in self.QUARTILES and len(cur) == 4:
                cur = cur[self.QUARTILES[part]]
            elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
                cur = cur[int(part)]
            else:
                raise KeyError(path)
        return cur

    def text(self, ref):
        ref = ref.strip()
        if ref == "cut_off":
            return long_date(self.meta["cutoff"])
        if ref == "period":
            return date_range(self.meta["period"])
        if ref == "previous_period":
            return date_range(self.meta["previous"])
        if ref.startswith("date:"):
            return long_date(self.value(ref[5:]))
        root = None
        if ref.startswith("area:"):
            name, _, ref = ref[5:].rpartition(".")
            root = self.areas[name]
        if ref.endswith(".trend"):
            row = self.value(ref[:-6], root)
            return trend_words(row["change_pct"] if isinstance(row, dict) else row)
        if ref.endswith(".days"):
            v = self.value(ref[:-5], root)
            return fnum(v) + (" day" if v == 1 else " days")
        v = self.value(ref, root)
        if v is None:
            raise KeyError(f"{ref} has no value in this dataset")
        if isinstance(v, list):
            return join_words(v)
        if isinstance(v, dict):
            raise KeyError(f"{ref} is a group of figures, not one figure")
        return fnum(v)

    def plain(self, ref):
        try:
            return self.text(ref)
        except Exception as err:  # noqa: BLE001
            sys.exit(f"Unknown placeholder {{{{{ref}}}}} ({err!r}). Use only placeholders listed in the data brief (data_brief.py), "
                     "or type the figure and cite the file that holds it.")

    def span(self, ref):
        return f'<span data-ref="{esc(ref)}">{esc(self.plain(ref))}</span>'


PLACEHOLDER = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")


# ---------------------------------------------------------------- SVG charts

def n(x):
    """Compact coordinate."""
    s = f"{x:.1f}"
    return s[:-2] if s.endswith(".0") else s


def nice_axis(vmax, target=4):
    if vmax <= 0:
        return 1, 1
    raw = vmax / target
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    top = math.ceil(vmax / step) * step
    return step, top


def bar_chart(stacks, tips, xticks, *, band_from=None, band_text="", marks=(), cap_labels=False, label=""):
    """Stacked columns. stacks: per category, a list of (series class, value), bottom first."""
    W, H, ml, mr, mt, mb = 760, 290, 48, 10, 32, 26
    pw, ph = W - ml - mr, H - mt - mb
    base = mt + ph
    count = len(stacks)
    slot = pw / count
    bw = min(24.0, slot - 2) if slot >= 5 else max(1.0, slot - 1)
    step, top = nice_axis(max(sum(v for _, v in s) for s in stacks))
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}">']
    if band_from is not None and band_from < count:
        bx = ml + max(band_from, 0) * slot
        o.append(f'<rect class="band" x="{n(bx)}" y="{mt}" width="{n(ml + pw - bx)}" height="{ph}"/>')
        o.append(f'<text x="{W - mr}" y="{mt - 21}" text-anchor="end">{esc(band_text)}</text>')
    ticks = int(round(top / step))
    for i in range(ticks + 1):
        v = i * step
        y = base - ph * v / top
        o.append(f'<line class="{"base" if i == 0 else "grid"}" x1="{ml}" x2="{W - mr}" y1="{n(y)}" y2="{n(y)}"/>')
        o.append(f'<text class="tick" x="{ml - 7}" y="{n(y + 4)}" text-anchor="end">{fmt(v, "int") if step >= 1 else fnum(float(v))}</text>')
    for pos, text in marks:
        x = ml + pos * slot
        o.append(f'<line class="mark" x1="{n(x)}" x2="{n(x)}" y1="{mt - 6}" y2="{base}"/>')
        left = x > ml + pw * 0.6  # near the right edge the label goes to the left of its line, clear of the band's label above
        o.append(f'<text x="{n(x - 5 if left else x + 5)}" y="{mt - 8}"{" text-anchor=end" if left else ""}>{esc(text)}</text>')
    for i, stack in enumerate(stacks):
        x = ml + i * slot + (slot - bw) / 2
        live = [(c, v) for c, v in stack if v > 0]
        y = base
        for j, (cls, v) in enumerate(live):
            h = ph * v / top
            gap = 2 if j > 0 and h > 3 else 0
            y_bot, y_top = y - gap, y - h
            y = y_top
            hh = max(y_bot - y_top, 0.6)
            if j == len(live) - 1:
                r = min(4.0, bw / 2, hh)
                o.append(f'<path class="s-{cls}" d="M{n(x)},{n(y_bot)}V{n(y_top + r)}Q{n(x)},{n(y_top)} {n(x + r)},{n(y_top)}H{n(x + bw - r)}Q{n(x + bw)},{n(y_top)} {n(x + bw)},{n(y_top + r)}V{n(y_bot)}Z"/>')
            else:
                o.append(f'<rect class="s-{cls}" x="{n(x)}" y="{n(y_top)}" width="{n(bw)}" height="{n(hh)}"/>')
        if cap_labels:
            total = sum(v for _, v in stack)
            o.append(f'<text class="val" x="{n(x + bw / 2)}" y="{n(y - 5)}" text-anchor="middle">{fmt(total, "int")}</text>')
    for pos, text in xticks:
        o.append(f'<text class="tick" x="{n(ml + (pos + 0.5) * slot)}" y="{base + 17}" text-anchor="middle">{esc(text)}</text>')
    for i, tip in enumerate(tips):
        o.append(f'<rect class="hit" x="{n(ml + i * slot)}" y="{mt}" width="{n(slot)}" height="{ph}"><title>{esc(tip)}</title></rect>')
    o.append("</svg>")
    return "".join(o)


def thin(ticks, keep=12):
    """At most `keep` tick labels, evenly spaced."""
    ticks = list(ticks)
    return ticks[::max(1, math.ceil(len(ticks) / keep))]


def classify(values, k=5):
    """Quantile classes; equal values always share a class. Returns class per value and (lo, hi) per class."""
    order = sorted(values)
    breaks = [order[len(order) * i // k] for i in range(1, k)]
    classes = [sum(1 for b in breaks if v >= b) for v in values]
    spans = {}
    for v, c in zip(values, classes):
        lo, hi = spans.get(c, (v, v))
        spans[c] = (min(lo, v), max(hi, v))
    return classes, spans


def ring_centroid(ring):
    a = cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        cross = x1 * y2 - x2 * y1
        a += cross
        cx += (x1 + x2) * cross
        cy += (y1 + y2) * cross
    if abs(a) < 1e-12:
        xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        return sum(xs) / len(xs), sum(ys) / len(ys), 0.0
    return cx / (3 * a), cy / (3 * a), abs(a) / 2


def build_map(geo, field, rows, measures, tip_for, label):
    """A map of the areas, one path per boundary feature, with a class per measure for the colour scale."""
    feats = sorted(geo["features"], key=lambda f: str(f["properties"].get(field)))
    names = [str(f["properties"].get(field)) for f in feats]
    missing = [x for x in names if x not in rows]
    if missing or len(set(names)) != len(rows):
        raise ValueError(f"the boundaries and the data do not list the same areas ({', '.join(missing[:5]) or 'different counts'})")

    def polys(f):
        g = f["geometry"]
        return g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]

    pts = [p for f in feats for poly in polys(f) for ring in poly for p in ring]
    minx, maxx = min(p[0] for p in pts), max(p[0] for p in pts)
    miny, maxy = min(p[1] for p in pts), max(p[1] for p in pts)
    size, pad = 500.0, 4.0
    s = (size - 2 * pad) / max(maxx - minx, maxy - miny)
    W, H = (maxx - minx) * s + 2 * pad, (maxy - miny) * s + 2 * pad

    def proj(p):
        return (p[0] - minx) * s + pad, (maxy - p[1]) * s + pad

    cls, scales = {}, []
    for key, col, kind, title in measures:
        classes, spans = classify([rows[w][col] for w in names], k=min(5, len(set(rows[w][col] for w in names))) or 1)
        top = max(spans) or 1
        shade = {c: round(4 * c / top) if top else 0 for c in spans}  # spread the classes over the five colours
        cls[key] = {w: shade[c] for w, c in zip(names, classes)}
        items = "".join(
            f'<span><i style="background:var(--seq-{shade[c]})"></i>{fmt(lo, kind) if lo == hi else fmt(lo, kind).rstrip("%") + " to " + fmt(hi, kind)}</span>'
            for c, (lo, hi) in sorted(spans.items()))
        scales.append(f'<div class="legend scale" data-m="{key}"><span>{esc(title)}:</span>{items}</div>')

    paths, labels = [], []
    for f, w in zip(feats, names):
        dpath, best = [], None
        for poly in polys(f):
            for ring in poly:
                dpath.append("M" + "L".join(f"{n(x)},{n(y)}" for x, y in (proj(p) for p in ring)) + "Z")
            outer = [proj(p) for p in poly[0]]
            cx, cy, area = ring_centroid(outer)
            xs, ys = [p[0] for p in outer], [p[1] for p in outer]
            if best is None or area > best[2]:
                best = (cx, cy, area, max(xs) - min(xs), max(ys) - min(ys))
        attrs = " ".join(f'data-{key}="{cls[key][w]}"' for key, *_ in measures)
        paths.append(f'<path data-ward="{esc(w)}" {attrs} tabindex="0" role="button" aria-label="{esc(w)}" d="{"".join(dpath)}"><title>{esc(tip_for(w))}</title></path>')
        if best[3] > len(w) * 6.1 + 6 and best[4] > 15:
            labels.append(f'<text x="{n(best[0])}" y="{n(best[1] + 3)}" {attrs}>{esc(w)}</text>')
    svg = f'<svg viewBox="0 0 {n(W)} {n(H)}" role="group" aria-label="{esc(label)}"><g>{"".join(paths)}</g><g>{"".join(labels)}</g></svg>'
    return svg, "".join(scales)


# ---------------------------------------------------------------- page parts

def simple_table(head, rows, numeric_from=1):
    th = "".join(f'<th{" class=n" if i >= numeric_from else ""}>{esc(h)}</th>' for i, h in enumerate(head))
    body = "".join("<tr>" + "".join(f'<td{" class=n" if i >= numeric_from else ""}>{c}</td>' for i, c in enumerate(r)) + "</tr>" for r in rows)
    return f'<div class="scroll"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def table_view(summary, table):
    return f'<details class="tv"><summary>{esc(summary)}</summary>{table}</details>'


def change_cell(row):
    c = row.get("change_pct")
    if c is None:
        return "" if row.get("period") is None else "n/a"
    if abs(c) < 0.5:
        return "&#9644; no change"
    arrow, word = ("&#9650;", "up") if c > 0 else ("&#9660;", "down")
    return f'{arrow} {word} {fmt(abs(c), "pct")}'


class Unavailable(Exception):
    """A part this dataset cannot support. The message says what is missing."""


class Own:
    """What this skill draws from its own indicators file, for whatever data the mapping described.

    The writer places a part with <div data-own="NAME"></div>. Nothing is placed unless the
    writer asks for it, and each part can be placed once. A part needs certain data: where the
    dataset does not have it, the part is not offered (--list-parts says why) and, if asked for,
    is left out with a note.
    """

    PARTS = {
        "headline": "table of headline figures: cumulative, this period, previous period, change; an indicator opens its definition",
        "epicurve": 'epidemic curve of cases and of records awaiting a test, by each date the data has (onset, reporting), daily and weekly; incomplete days shaded; with the numbers as a table. Add data-marks="YYYY-MM-DD=label; ..." for dated events such as the start of an intervention',
        "alerts-curve": 'validated alerts per day, with the numbers as a table (takes data-marks too)',
        "place": "map of the areas (if boundaries were mapped), coloured by a measure the reader chooses, beside a sortable table of the areas",
        "area-groups": "table by the larger area level (only when the data has two area levels)",
        "age": "cases by age group, as rates where the population by age is known, with the table",
        "severity-table": "deaths and hospital admissions: cumulative, this period, previous period; and both fatality ratios with their denominators",
        "hospital-capacity": "estimated patients in hospital against beds, by hospital or by hospital type",
        "surveillance": "from alert to case as a funnel, tests and positivity by week, and areas investigating fewer than 90% of alerts",
        "vaccination-table": "doses and coverage by area, beside the case rate",
        "contacts-table": "contacts listed, under follow-up, lost to follow-up and became cases",
        "serosurvey-table": "serosurvey: tested, positive, and positive but never notified as a case",
        "data-notes": "source files, de-duplication, completeness of key fields, and which days are incomplete",
    }

    def __init__(self, data, geo, refs, defs):
        self.I, self.geo, self.refs, self.defs = data, geo, refs, defs
        self.m = m = data["meta"]
        self.days = data.get("days") or []
        self.N = len(self.days)
        ser = data.get("series") or {}
        self.tot = {k: [sum(v[w][i] for w in v) for i in range(self.N)] for k, v in ser.items()}
        self.areas = data.get("areas") or []
        labels = m.get("labels") or {}
        self.l2 = labels.get("area2") or "Area"
        self.l1 = labels.get("area1") or "Area group"
        self.groups = sorted({str(r.get("area1")) for r in self.areas if r.get("area1") is not None})
        self.multi = len(self.groups) > 1
        self.case = (m.get("case_label") or "confirmed").capitalize()
        self.P = int(m.get("period_days") or 7)
        self.mondays = [(i, short_date(x)) for i, x in enumerate(self.days) if d(x).weekday() == 0]
        self.weeks = self._weeks()

    # ------------------------------------------------------------ helpers

    def _weeks(self):
        """Weeks starting on Monday, as (start date, first day index, last day index + 1, days in the extract)."""
        out, i = [], 0
        while i < self.N:
            day = d(self.days[i])
            start = day - dt.timedelta(days=day.weekday())
            j = i
            while j < self.N and d(self.days[j]) - start < dt.timedelta(days=7):
                j += 1
            out.append((start.isoformat(), i, j, j - i))
            i = j
        return out

    def _weekly(self, key):
        return [sum(self.tot[key][a:b]) for _, a, b, _ in self.weeks]

    def _marks(self, attrs, weekly=False):
        """Dated events to mark on a time chart: given by the writer, plus the first day of vaccination if the data has one."""
        events = []
        for part in (attrs.get("data-marks") or "").split(";"):
            if "=" in part:
                when, _, text = part.partition("=")
                events.append((when.strip(), text.strip()))
        vac = (self.I.get("vaccination") or {}).get("start")
        if vac and not any(w == vac for w, _ in events):
            events.append((vac, "Vaccination starts"))
        out = []
        for when, text in events:
            try:
                day = d(when)
            except ValueError:
                sys.exit(f'data-marks: "{when}" is not a date. Write YYYY-MM-DD=label.')
            if self.days and d(self.days[0]) <= day <= d(self.days[-1]):
                idx = (day - d(self.days[0])).days
                if weekly:
                    for wi, (_, a, b, _) in enumerate(self.weeks):
                        if a <= idx < b:
                            out.append((wi + (idx - a + 0.5) / 7, text))
                else:
                    out.append((idx + 0.5, text))
        return out

    def _def(self, hid, label):
        e = self.defs.get(hid)
        if not e:
            return esc(label)
        text = lambda t: esc(t.replace("{case_label}", (self.m.get("case_label") or "confirmed")))  # noqa: E731
        body = f"<p>{text(e['definition'])}</p>" + "".join(f"<p>{text(c)}</p>" for c in e.get("caveats", []))
        return f'<details class="def"><summary>{esc(label)}</summary><div>{body}</div></details>'

    def available(self, name):
        """None if the part can be drawn, else the reason it cannot."""
        I, tot = self.I, self.tot
        need = {
            "headline": (bool(I.get("headline")), "no headline indicators"),
            "epicurve": ("cases_onset" in tot or "cases_report" in tot, "no onset or reporting dates"),
            "alerts-curve": ("validated" in tot or "alerts" in tot, "no alerts table"),
            "place": (len(self.areas) > 1, "fewer than two areas"),
            "area-groups": (self.multi, "the data has one area level"),
            "age": (any(r.get("age_sex") for r in self.areas), "no age recorded"),
            "severity-table": (any(h["id"] in ("deaths", "admissions") for h in I.get("headline") or []), "no outcomes or admissions recorded"),
            "hospital-capacity": (bool(I.get("hospitals")), "no table of hospitals with beds, or no outcome dates"),
            "surveillance": ("alerts" in tot or "cases_test" in tot, "no alerts table and no test dates"),
            "vaccination-table": (bool(I.get("vaccination")), "no vaccination data"),
            "contacts-table": (bool(I.get("contacts")), "no contacts table"),
            "serosurvey-table": (bool(I.get("serosurvey")), "no serosurvey table"),
            "data-notes": (True, ""),
        }[name]
        return None if need[0] else need[1]

    def render(self, name, attrs):
        why = self.available(name)
        if why:
            raise Unavailable(why)
        return getattr(self, name.replace("-", "_"))(attrs)

    # ------------------------------------------------------------ parts

    def headline(self, attrs):
        refs = self.refs
        out = ['<div class="scroll"><table class="headline"><thead><tr><th>Indicator</th><th class="n">Cumulative</th><th class="n">This period</th><th class="n">Previous period</th><th>Change</th></tr></thead><tbody>']
        for h in self.I["headline"]:
            hid = h["id"]
            cells = [refs.span(f"headline.{hid}.{k}") if h.get(k) is not None else "" for k in ("cumulative", "period", "previous")]
            out.append(f'<tr><td>{self._def(hid, h["label"])}</td><td class="n">{cells[0]}</td><td class="n">{cells[1]}</td><td class="n">{cells[2]}</td><td class="chg">{change_cell(h)}</td></tr>')
        out.append("</tbody></table></div>")
        out.append(f'<p class="note">This period: {refs.span("period")}. Previous period: {refs.span("previous_period")}.'
                   + (" Select an indicator to see its definition." if self.defs else "") + "</p>")
        return "".join(out)

    def epicurve(self, attrs):
        m, tot, N = self.m, self.tot, self.N
        place = m.get("place")
        where = f"{esc(place)}, to" if place else "Data to"
        inc, pend = int(m.get("incomplete_days") or 0), int(m.get("pending_test_days") or 0)
        bases = []
        if "cases_onset" in tot:
            bases.append(("onset", "date of symptom onset", "cases_onset", "susp_onset", inc, "Shaded: incomplete, reports still arriving", "Incomplete: reports still arriving"))
        if "cases_report" in tot:
            bases.append(("reporting", "date of reporting", "cases_report", "susp_report", pend, "Shaded: incomplete, tests still pending", "Incomplete: tests still pending"))
        awaiting = any(b[3] in tot and sum(tot[b[3]]) for b in bases)
        wk_ticks = thin([(i, short_date(w[0])) for i, w in enumerate(self.weeks)])
        day_ticks = thin(self.mondays)
        o = [f'<div class="curve viz" id="curve" data-basis="{bases[0][0]}" data-grain="daily">', '<div class="controls js-only">']
        if len(bases) > 1:
            o.append('<fieldset><legend>Date</legend><span class="seg">' + "".join(
                f'<label><input type="radio" name="basis" value="{b[0]}" data-target="curve" data-attr="basis"{" checked" if i == 0 else ""}>{b[0].capitalize()}</label>'
                for i, b in enumerate(bases)) + "</span></fieldset>")
        o.append('<fieldset><legend>Show</legend><span class="seg">'
                 '<label><input type="radio" name="grain" value="daily" data-target="curve" data-attr="grain" checked>Daily</label>'
                 '<label><input type="radio" name="grain" value="weekly" data-target="curve" data-attr="grain">Weekly</label></span></fieldset></div>')
        for key, words, ck, sk, window, band_text, tip_note in bases:
            cases, susp = tot[ck], tot.get(sk) or [0] * N
            band = N - window if window else None
            tips = []
            for i, day in enumerate(self.days):
                x = d(day)
                lines = [f"{DAYS[x.weekday()]} {long_date(day)}", f"{self.case}: {fmt(cases[i])}"] + ([f"Awaiting test: {fmt(susp[i])}"] if awaiting else [])
                tips.append("\n".join(lines + ([tip_note] if band is not None and i >= band else [])))
            svg = bar_chart([[("confirmed", cases[i]), ("awaiting", susp[i])] for i in range(N)], tips, day_ticks, band_from=band, band_text=band_text,
                            marks=self._marks(attrs), label=f"Epidemic curve by {words}, daily")
            title = f"{self.case} cases" + (" and records awaiting a test" if awaiting else "") + f" by {words}"
            sub = f'<div class="sub">{where} {self.refs.span("cut_off")}. Weeks start on Monday.</div>'
            o.append(f'<figure data-b="{key}" data-g="daily" data-incomplete="{window}"><figcaption>{esc(title)}, per day</figcaption>{sub}<div class="plot">{svg}</div></figure>')
            wc, ws = self._weekly(ck), (self._weekly(sk) if sk in tot else [0] * len(self.weeks))
            wband = next((i for i, (_, a, b, _) in enumerate(self.weeks) if band is not None and b > band), None)
            wtips = []
            for i, (start, a, b, nd) in enumerate(self.weeks):
                lines = [f"Week of {date_range([self.days[a], self.days[b - 1]])}", f"{self.case}: {fmt(wc[i])}"] + ([f"Awaiting test: {fmt(ws[i])}"] if awaiting else [])
                if nd < 7:
                    lines.append(f"Part week: {nd} days of data")
                wtips.append("\n".join(lines + ([tip_note] if wband is not None and i >= wband else [])))
            wsvg = bar_chart([[("confirmed", wc[i]), ("awaiting", ws[i])] for i in range(len(self.weeks))], wtips, wk_ticks, band_from=wband, band_text=band_text,
                             marks=self._marks(attrs, weekly=True), cap_labels=len(self.weeks) <= 18, label=f"Epidemic curve by {words}, weekly")
            o.append(f'<figure data-b="{key}" data-g="weekly" data-incomplete="{window}"><figcaption>{esc(title)}, per week</figcaption>{sub}<div class="plot">{wsvg}</div></figure>')
        o.append(f'<div class="legend"><span><i class="k-confirmed"></i>{esc(self.case)}</span>'
                 + ('<span><i class="k-awaiting"></i>Suspected, awaiting test</span>' if awaiting else "")
                 + ('<span><i class="k-band"></i>Incomplete period</span>' if inc or pend else "") + "</div>")
        notes = []
        if inc and "cases_onset" in tot:
            notes.append(f"By onset date, cases from {long_date(self.days[max(N - inc, 0)])} onwards have not all been reported yet.")
        if pend and "cases_report" in tot:
            notes.append("By reporting date, the last days still include records awaiting a test.")
        if notes:
            o.append(f'<p class="caveat">Counts for the shaded days are incomplete and will rise. {" ".join(notes)} The shaded days do not show a decline.</p>')
        cols = [(f"{self.case}, by {b[0]}", tot[b[2]]) for b in bases] + [(f"Awaiting test, by {b[0]}", tot[b[3]]) for b in bases if awaiting and b[3] in tot]
        o.append(table_view("Show the numbers: cases per day", simple_table(["Date"] + [c[0] for c in cols],
                 [[esc(long_date(day))] + [fmt(c[1][i]) for c in cols] for i, day in enumerate(self.days)])))
        o.append("</div>")
        return "".join(o)

    def alerts_curve(self, attrs):
        tot = self.tot
        key = "validated" if "validated" in tot else "alerts"
        pairs = [(lab, k) for lab, k in (("Validated alerts", "validated"), ("Alerts raised", "alerts"), ("Investigated", "investigated")) if k in tot]
        tips = ["\n".join([f"{DAYS[d(day).weekday()]} {long_date(day)}"] + [f"{lab}: {fmt(tot[k][i])}" for lab, k in pairs]) for i, day in enumerate(self.days)]
        svg = bar_chart([[("alerts", v)] for v in tot[key]], tips, thin(self.mondays), marks=self._marks(attrs), label=f"{pairs[0][0]} per day")
        return (f'<figure class="viz"><figcaption>{esc(pairs[0][0])} per day</figcaption>'
                '<div class="sub">A different measure from cases: it includes illnesses later ruled out by a test. '
                'Counted on the day the alert was raised, so the most recent days are complete.</div>'
                f'<div class="plot">{svg}</div></figure>'
                + table_view("Show the numbers: alerts per day", simple_table(["Date"] + [p[0] for p in pairs],
                             [[esc(long_date(day))] + [fmt(tot[k][i]) for _, k in pairs] for i, day in enumerate(self.days)])))

    def place(self, attrs):
        refs, rows = self.refs, {r["area2"]: r for r in self.areas}
        have = lambda k: all(r.get(k) is not None for r in self.areas)  # noqa: E731
        measures = [x for x in [
            ("rate", "rate", "int", f"{self.case} cases per 100,000, cumulative"),
            ("period", "cases_period", "int", f"{self.case} cases reported this period"),
            ("coverage", "coverage", "pct", "Vaccine coverage"),
            ("investigation", "investigation_rate", "pct", "Alerts investigated"),
        ] if have(x[1])]
        cols = [(self.l2, "text", None, None)] + ([(self.l1, "text", "area1", None)] if self.multi else []) + [x for x in [
            (self.case, "num", "cases", "int"), ("Per 100,000", "num", "rate", "int"), ("This period", "num", "cases_period", "int"),
            ("Deaths", "num", "deaths", "int"), ("Alerts investigated", "num", "investigation_rate", "pct"), ("Vaccine coverage", "num", "coverage", "pct"),
        ] if have(x[2]) and (x[2] != "deaths" or "deaths" in self.tot)]
        th = "".join(f'<th data-type="{t}"{" class=n" if t == "num" else ""}{" aria-sort=descending" if key == "cases" else ""}><button type="button">{esc(h)}</button></th>' for h, t, key, _ in cols)
        trs, small = [], False
        for r in sorted(self.areas, key=lambda r: (-r["cases"], r["area2"])):
            w = r["area2"]
            dagger = ""
            if r.get("small_population"):
                dagger, small = " &dagger;", True
            tds = [f'<td data-v="{esc(w)}">{esc(w)}{dagger}</td>']
            for _, t, key, kind in cols[1:]:
                if t == "text":
                    tds.append(f'<td data-v="{esc(str(r.get(key)))}">{esc(str(r.get(key)))}</td>')
                elif kind == "pct":
                    tds.append(f'<td class="n" data-v="{r[key]}">{fmt(r[key], "pct")}</td>')
                else:
                    tds.append(f'<td class="n" data-v="{r[key]}">{refs.span(f"area:{w}.{key}")}</td>')
            trs.append(f'<tr data-ward="{esc(w)}" data-zone="{esc(str(r.get("area1")))}">{"".join(tds)}</tr>')
        o, map_note = [], ""
        if self.geo and measures:
            def tip(w):
                r = rows[w]
                lines = [w + (f", {r['area1']}" if self.multi else "")] + ([f"Population: {fmt(r['pop'])}"] if r.get("pop") else [])
                lines += [f"{h}: {fmt(r[key], kind)}" for h, t, key, kind in cols[1:] if t == "num"]
                return "\n".join(lines)
            try:
                svg, scales = build_map(self.geo["data"], self.geo["field"], rows, measures, tip, f"Map of {self.l2.lower()} areas")
                opts = "".join(f'<option value="{k}">{esc(t)}</option>' for k, _, _, t in measures)
                place = self.m.get("place")
                o.append('<div class="place">'
                         f'<div class="map viz" id="map" data-measure="{measures[0][0]}"><figure><figcaption>{esc(place) if place else esc(self.l2) + " areas"}</figcaption>'
                         f'<div class="controls js-only"><label>Colour by <select data-target="map" data-attr="measure">{opts}</select></label></div>'
                         f'{svg}{scales}<p class="note">Darker means higher. Select an area to highlight it in the table.</p></figure></div>')
            except ValueError as err:
                map_note = f'<p class="note">No map is shown: {esc(str(err))}. The table holds the figures.</p>'
        elif not self.geo:
            map_note = '<p class="note">No boundaries were supplied, so there is no map. The table holds the figures.</p>'
        if not o:
            o.append("<div>" + map_note)
        group_filter = ""
        if self.multi:
            opts = "".join(f'<option value="{esc(z)}">{esc(z)}</option>' for z in self.groups)
            group_filter = f'<div class="controls js-only"><label>{esc(self.l1)} <select id="zone-filter"><option value="">All</option>{opts}</select></label></div>'
        o.append(f'<div id="annex"><figure><figcaption>By {esc(self.l2.lower())}</figcaption>{group_filter}'
                 f'<div class="wardbox"><table id="ward-table"><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table></div>'
                 + (f'<p class="note">&dagger; Population under {fmt(self.m.get("small_pop") or 10000)}: rates move a long way on a few cases.</p>' if small else "")
                 + ('<p class="note">Deaths are among cases and records awaiting a test.</p>' if any(c[2] == "deaths" for c in cols) else "")
                 + "</figure></div></div>")
        return "".join(o)

    def area_groups(self, attrs):
        keys = [("cases", self.case), ("cases_period", "This period"), ("deaths", "Deaths"), ("alerts", "Alerts"), ("investigated", "Investigated"), ("doses", "Doses given")]
        keys = [(k, lab) for k, lab in keys if all(r.get(k) is not None for r in self.areas) and (k != "deaths" or "deaths" in self.tot)]
        pop = all(r.get("pop") for r in self.areas)
        head = [self.l1] + (["Population"] if pop else []) + [lab for _, lab in keys] + (["Per 100,000"] if pop else [])
        out = []
        for g in self.groups:
            rs = [r for r in self.areas if str(r.get("area1")) == g]
            p = sum(r["pop"] for r in rs) if pop else None
            row = [esc(g)] + ([fmt(p)] if pop else []) + [fmt(sum(r[k] for r in rs)) for k, _ in keys]
            out.append(row + ([fmt(1e5 * sum(r["cases"] for r in rs) / p)] if pop else []))
        return simple_table(head, out)

    def age(self, attrs):
        groups = list(self.I["person"]["age_groups"]) + ["unknown"]
        cases = {g: sum(sum((r["age_sex"] or {}).get(sx, {}).get(g, 0) for sx in ("f", "m", "unknown")) for r in self.areas if r.get("age_sex")) for g in groups}
        pop = {g: sum((r.get("pop_age") or {}).get(g, 0) for r in self.areas) for g in groups[:-1]} if all(r.get("pop_age") for r in self.areas) else None
        adm = {g: sum((r.get("adm_age") or {}).get(g, 0) for r in self.areas) for g in groups} if all(r.get("adm_age") for r in self.areas) else None
        dea = {g: sum((r.get("death_age") or {}).get(g, 0) for r in self.areas) for g in groups} if all(r.get("death_age") for r in self.areas) and "deaths" in self.tot else None
        rate = {g: 1e5 * cases[g] / pop[g] for g in groups[:-1] if pop and pop.get(g)} if pop else {}
        measure = rate or {g: cases[g] for g in groups[:-1]}
        top = max(measure.values() or [0]) or 1
        bars = []
        for g in groups[:-1]:
            if g not in measure:
                continue
            tip = f"Age {g}\n{self.case} cases: {fmt(cases[g])}" + (f"\nPopulation: {fmt(pop[g])}\nPer 100,000: {fmt(rate[g])}" if rate else "")
            bars.append(f'<div>{esc(g)}</div><div title="{esc(tip)}"><div class="bar" style="width:{n(100 * measure[g] / top)}%"></div></div><div class="v">{fmt(measure[g])}</div>')
        head = ["Age group", self.case] + (["Population", "Per 100,000"] if rate else []) + (["Admitted"] if adm else []) + (["Deaths"] if dea else [])
        body = []
        for g in groups:
            if g == "unknown" and not cases[g]:
                continue
            row = ["Not recorded" if g == "unknown" else esc(g), fmt(cases[g])]
            if rate:
                row += [fmt(pop[g]) if g in pop and pop[g] else "n/a", fmt(rate[g]) if g in rate else "n/a"]
            body.append(row + ([fmt(adm[g])] if adm else []) + ([fmt(dea[g])] if dea else []))
        caption = f"{self.case} cases per 100,000 population, by age group" if rate else f"{self.case} cases by age group"
        return (f'<figure class="viz"><figcaption>{esc(caption)}</figcaption>'
                f'<div class="sub">Cumulative to {self.refs.span("cut_off")}.{" Cases with no age recorded are left out of rates." if rate else ""}</div><div class="rows">{"".join(bars)}</div></figure>'
                + simple_table(head, body)
                + ('<p class="note">Admissions and deaths here are among cases and records awaiting a test.</p>' if adm or dea else ""))

    def severity_table(self, attrs):
        refs, sev = self.refs, self.I.get("severity") or {}
        rows = [[esc(h["label"]) + (f' <span class="note">({esc(h["note"])})</span>' if h.get("note") else "")]
                + [refs.span(f"headline.{h['id']}.{k}") if h.get(k) is not None else "" for k in ("cumulative", "period", "previous")]
                for h in self.I["headline"] if h["id"] in ("deaths", "admissions")]
        out = simple_table(["", "Cumulative", "This period", "Previous period"], rows)
        if sev.get("cfr_all_cases") is not None and sev.get("cfr_resolved") is not None:
            known = sev.get("cases_outcome_known")
            out += ('<p class="caveat">Fatality among cases depends on the denominator, and neither figure is reliable alone: '
                    f'{fmt(sev["cfr_all_cases"], "pct")} of all {esc(self.case.lower())} cases have died so far (too low while outcomes are pending), and '
                    f'{fmt(sev["cfr_resolved"], "pct")} of the {fmt(known)} with a recorded outcome (too high if deaths are recorded sooner than recoveries).'
                    + (f' {fmt(sev["outcome_pending_pct"], "pct")} of cases have no outcome recorded.' if sev.get("outcome_pending_pct") is not None else "") + "</p>")
        return out

    def hospital_capacity(self, attrs):
        hs = [h for h in self.I["hospitals"] if h.get("beds")]
        if not hs:
            raise Unavailable("no hospital has a number of beds")
        if len(hs) > 8:  # too many to list: group by the type the data gives
            groups = {}
            for h in hs:
                groups.setdefault(str(h.get("type") or "Hospitals").capitalize(), []).append(h)
            items = [(f"{t} ({len(v)})", sum(h["estimated_in_hospital"] for h in v), sum(h["beds"] for h in v)) for t, v in sorted(groups.items())]
        else:
            items = [(h["hospital"], h["estimated_in_hospital"], h["beds"]) for h in sorted(hs, key=lambda h: -h["estimated_in_hospital"])]
        if len(items) > 1:
            items.append(("All hospitals", sum(h["estimated_in_hospital"] for h in hs), sum(h["beds"] for h in hs)))
        rows = []
        for name, est, beds in items:
            use = 100 * est / beds
            over = " &#9650; over capacity" if use > 100 else ""
            tip = f"{name}\nEstimated patients: {fmt(est)}\nBeds: {fmt(beds)}\nEstimated use: {fmt(use, 'pct')}"
            rows.append(f'<div>{esc(name)}</div><div class="track" title="{esc(tip)}"><div style="width:{n(min(100, use))}%"></div></div>'
                        f'<div class="v">{fmt(est)} of {fmt(beds)} beds, {fmt(use, "pct")}{over}</div>')
        return ('<figure class="viz"><figcaption>Estimated patients in hospital against beds</figcaption>'
                '<div class="sub">Estimated from the line list, not measured: records naming a hospital with no outcome recorded yet. '
                f'Check against bed returns before acting on it.</div><div class="rows">{"".join(rows)}</div></figure>')

    def surveillance(self, attrs):
        I, tot, P, sv = self.I, self.tot, self.P, self.I.get("surveillance") or {}
        stages = [(lab, k) for lab, k in (("Alerts raised", "alerts"), ("Alerts investigated", "investigated"), ("Alerts validated", "validated")) if k in tot]
        frows = [[esc(lab), fmt(sum(tot[k])), fmt(sum(tot[k][-P:]))] for lab, k in stages]
        frows.append(["Records in the line list", fmt(self.m["records"]), ""])
        if "cases_test" in tot:
            frows.append(["Tested", fmt(sum(tot["cases_test"]) + sum(tot["neg_test"])), fmt(sum(tot["cases_test"][-P:]) + sum(tot["neg_test"][-P:]))])
        frows.append([f"{esc(self.case)} cases", fmt(I["counts"]["cases"]), fmt(I["counts"].get("cases_period")) if I["counts"].get("cases_period") is not None else ""])
        parts = ['<figure><figcaption>From alert to case</figcaption>' + simple_table(["Stage", "Cumulative", "This period"], frows) + "</figure>"]
        if "cases_test" in tot:
            pos, neg = self._weekly("cases_test"), self._weekly("neg_test")
            prow = [[esc(short_date(start)) + (" (part week)" if nd < 7 else ""), fmt(pos[i] + neg[i]), fmt(pos[i]),
                     fmt(100 * pos[i] / (pos[i] + neg[i]), "pct") if pos[i] + neg[i] else "n/a"] for i, (start, _, _, nd) in enumerate(self.weeks)][-12:]
            parts.append('<figure><figcaption>Tests and positivity by week of test</figcaption>' + simple_table(["Week starting", "Tested", "Positive", "Share positive"], prow) + "</figure>")
        below = sorted((r for r in self.areas if r.get("investigation_rate") is not None and r["investigation_rate"] < 90), key=lambda r: r["investigation_rate"])
        note = ""
        if below:
            note = (f'<p class="note" style="margin-top:10px">{esc(self.l2)} areas investigating under 90% of alerts, lowest first: '
                    + ", ".join(f'{esc(r["area2"])} ({fmt(r["investigation_rate"], "pct")})' for r in below) + ".</p>")
        cls = "two" if len(parts) > 1 else ""
        return f'<div class="{cls}" style="margin-top:0;border-top:0;padding-top:0">{"".join(parts)}</div>{note}'

    def vaccination_table(self, attrs):
        v = self.I["vaccination"]
        if self.multi:
            rows = []
            for g in self.groups:
                rs = [r for r in self.areas if str(r.get("area1")) == g]
                p, dz, cs = sum(r.get("pop") or 0 for r in rs), sum(r.get("doses") or 0 for r in rs), sum(r["cases"] for r in rs)
                rows.append([esc(g), fmt(p) if p else "n/a", fmt(dz), fmt(100 * dz / p, "pct") if p else "n/a", fmt(1e5 * cs / p) if p else "n/a"])
            head = self.l1
        else:
            rows = [[esc(r["area2"]), fmt(r.get("pop")), fmt(r.get("doses") or 0), fmt(r.get("coverage"), "pct"), fmt(r.get("rate"))] for r in self.areas]
            head = self.l2
        return (simple_table([head, "Population", "Doses given", "Coverage", f"{self.case} cases per 100,000"], rows)
                + (f'<p class="note">{esc(v["note"].capitalize())}.</p>' if v.get("note") else ""))

    def contacts_table(self, attrs):
        c = self.I["contacts"]
        rows = [[lab, fmt(c[k])] for lab, k in (("Contacts listed", "listed"), ("Under follow-up in the register", "register_under_followup"),
                                                ("Of those, in active follow-up", "active"), ("Lost to follow-up", "lost"), ("Became a case", "became_cases")) if c.get(k) is not None]
        return (simple_table(["Status", "Contacts"], rows)
                + (f'<p class="note">Active follow-up: {esc(c["definition"])}.</p>' if c.get("definition") else ""))

    def serosurvey_table(self, attrs):
        s = self.I["serosurvey"]
        rows = [[lab, fmt(s[k])] for lab, k in (("People tested", "tested"), ("Positive", "positive"), ("Positive and never notified as a case", "positive_never_notified")) if s.get(k) is not None]
        when = f" Samples taken {date_range(s['sampling'])}." if s.get("sampling") else ""
        return simple_table(["Serosurvey", "People"], rows) + f'<p class="note">The people surveyed are not a sample of the whole population.{when}</p>'

    def data_notes(self, attrs):
        m, refs = self.m, self.refs
        notes = []
        src = [os.path.basename(str(s)) for s in (m.get("sources") or [])]
        notes.append((f"Source of this report's own counts: {esc(join_words(src))}. " if src else "") + f'Data to the end of {refs.span("cut_off")}.')
        dd = m.get("dedup") or {}
        if dd.get("rows_in") is not None and dd.get("records_out") is not None:
            notes.append(f'{fmt(dd["rows_in"])} line-list rows were read. {fmt(dd["rows_in"] - dd["records_out"])} duplicate rows were merged, leaving {fmt(dd["records_out"])} records.'
                         + (f' {esc(str(dd["rule"]))}' if dd.get("rule") else ""))
        comp = self.I.get("completeness") or {}
        if comp:
            names = {"date_onset": "onset date", "date_report": "reporting date", "age": "age", "sex": "sex", "outcome": "outcome", "vaccination_status": "vaccination status"}
            notes.append("Fields recorded: " + ", ".join(f"{names.get(k, k)} {fmt(v, 'pct')}" for k, v in comp.items() if v is not None) + " of records.")
        inc, pend = int(m.get("incomplete_days") or 0), int(m.get("pending_test_days") or 0)
        if inc or pend:
            bits = ([f"onset-date counts for the last {inc} days"] if inc else []) + ([f"reporting-date counts for the last {pend} days, while tests are pending"] if pend else [])
            notes.append("Incomplete: " + "; ".join(bits) + ".")
        notes.append("No names, record identifiers or individual records are included in this file.")
        return "<ul>" + "".join(f"<li>{x}</li>" for x in notes) + "</ul>"


# ---------------------------------------------------------------- putting the writer's page together

OWN_TAG = re.compile(r"""(<div\b[^>]*\bdata-own\s*=\s*["']?([\w-]+)["']?[^>]*>)\s*</div>""", re.I)
SOURCES_TAG = "\u0000sources\u0000"


def place_own(body, own, log):
    """Replace each <div data-own="NAME"></div> with the part this skill draws."""
    seen = set()

    def one(m):
        name = m.group(2).lower()
        if name == "sources":
            return SOURCES_TAG
        if name not in Own.PARTS:
            sys.exit(f'Unknown data-own="{name}". The parts are: {", ".join(Own.PARTS)}, and "sources" for the list of files used. '
                     "Run build_report.py --workdir WORK --list-parts to see which of them this dataset supports.")
        if name in seen:
            sys.exit(f'data-own="{name}" is placed twice. Each part can be placed once.')
        seen.add(name)
        try:
            return f'<!--gen--><div class="own" data-own="{name}">{own.render(name, embed.attrs(m.group(1)))}</div><!--/gen-->'
        except Unavailable as why:
            log(f"note: the part '{name}' is left out: {why}. Remove it from the report, or say in the text why it is absent.")
            return f'<p class="note">Not shown: {esc(str(why))}.</p>'
        except (KeyError, IndexError, TypeError, ValueError, ZeroDivisionError) as err:
            log(f"note: the part '{name}' could not be drawn from this dataset ({err!r}) and is left out. Tell the user: it is a gap in the skill, not in the data.")
            return '<p class="note">Not shown: this view could not be drawn from the data supplied.</p>'
    return OWN_TAG.sub(one, body), seen


def fill_placeholders(text, refs):
    """{{counts.cases}} in the writer's text becomes the figure from the indicators file. Scripts and styles are left alone."""
    parts = re.split(r"(<script\b.*?</script>|<style\b.*?</style>|<[^>]+>)", text, flags=re.S | re.I)
    for i, p in enumerate(parts):
        if i % 2 == 0:
            parts[i] = PLACEHOLDER.sub(lambda m: refs.span(m.group(1)), p)
        elif not p[:7].lower().startswith(("<script", "<style")):
            parts[i] = PLACEHOLDER.sub(lambda m: esc(refs.plain(m.group(1))), p)
    return "".join(parts)


def plain_text(markup):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<(br|/p|/li|/div|/h\d)\b[^>]*>", " ", markup, flags=re.I))).split())


def menu_and_ids(body):
    """Give every section an id and return the body with the section menu: one link per section that has a heading."""
    used, links = set(re.findall(r'\bid\s*=\s*"([^"]+)"', body)), []

    def one(m):
        tag = m.group(0)
        a = embed.attrs(tag)
        rest = body[m.end(): m.end() + 4000]
        h = re.search(r"<h2\b[^>]*>(.*?)</h2>", rest, flags=re.S | re.I)
        nxt = re.search(r"<section\b", rest, flags=re.I)
        if h and nxt and nxt.start() < h.start():
            h = None  # the heading belongs to a section inside this one
        label = a.get("data-nav") or (plain_text(h.group(1)) if h else "")
        sid = a.get("id")
        if not sid:
            base = re.sub(r"[^a-z0-9]+", "-", (label or "section").lower()).strip("-") or "section"
            sid, k = base, 2
            while sid in used:
                sid, k = f"{base}-{k}", k + 1
            used.add(sid)
            tag = tag[:-1] + f' id="{sid}">'
        if label:
            links.append(f'<a href="#{esc(sid)}">{esc(label)}</a>')
        return tag
    body = re.sub(r"<section\b[^>]*>", one, body, flags=re.I)
    return body, "".join(links)


def sources_block(emb, own_files):
    """The files the report shows or cites, as a list for the reader."""
    skip = {os.path.abspath(p) for p in own_files}
    files = [p for p in emb.sources if os.path.abspath(p) not in skip]
    if not files:
        return ""
    root = os.path.commonpath(files) if len(files) > 1 else os.path.dirname(files[0])
    if os.path.isfile(root):
        root = os.path.dirname(root)
    groups = {}
    for p in sorted(files):
        rel = os.path.relpath(p, root).replace(os.sep, "/")
        head, _, tail = rel.rpartition("/")
        groups.setdefault(head or ".", []).append(tail)
    items = "".join(f'<li><span class="folder">{esc(g)}/</span> {esc(", ".join(names))}</li>' for g, names in groups.items())
    return (f'<!--gen--><details class="tv sources"><summary>Files this report shows or cites ({len(files)})</summary>'
            f'<p class="note">Folders are given from the common folder of these files. Each figure and table from another analysis keeps the limits of the analysis that made it.</p><ul>{items}</ul></details><!--/gen-->')


def build(data, body_text, geo, template, opts, emb, defs, log=print):
    refs = Refs(data)
    body = re.sub(r"<!--.*?-->", "", body_text, flags=re.S)
    if not re.search(r"<section\b", body, flags=re.I):
        sys.exit("The report body has no <section>. Write each part of the report as a <section> with an <h2> heading.")
    for marker in ("<body", "</body>", "<html", "</head>", '<div id="tip"'):
        if marker in body.lower():
            sys.exit(f"The report body is a fragment: leave out {marker}. The page around it comes from the template.")
    body = fill_placeholders(body, refs)
    body, placed = place_own(body, Own(data, geo, refs, defs), log)
    body = emb.all(body)
    block = sources_block(emb, [opts.indicators])
    if SOURCES_TAG in body:
        body = body.replace(SOURCES_TAG, block or '<p class="note">No other files are shown or cited.</p>')
    elif block:
        body += f'\n<section id="sources" data-nav="Sources"><h2>Sources</h2>{block}</section>'
    body, menu = menu_and_ids(body)
    m = data["meta"]
    meta_line = [f'<span>Data to <strong>{refs.span("cut_off")}</strong></span>',
                 f'<span>Reporting period <strong>{refs.span("period")}</strong>, compared with {refs.span("previous_period")}</span>']
    issue = []
    if opts.report_number:
        issue.append(f"Report No. {esc(str(opts.report_number))}")
    if opts.issue_date:
        issue.append(f"issued {esc(long_date(opts.issue_date))}")
    if issue:
        meta_line.append(f"<span>{', '.join(issue)}</span>")
    issuer = opts.issuer or m.get("issuer")
    if issuer:
        meta_line.append(f"<span>{esc(issuer)}</span>")
    if opts.status == "draft":
        status = "<strong>DRAFT FOR REVIEW</strong> &middot; Generated with AI assistance. Not yet checked by a person."
    else:
        status = "<strong>REVIEWED</strong> &middot; Generated with AI assistance and checked by a person."
    others = len([p for p in emb.sources if os.path.abspath(p) != os.path.abspath(opts.indicators)])
    src = [os.path.basename(str(s)) for s in (m.get("sources") or [])]
    footer = ((f"This report's own counts: {esc(join_words(src))} &middot; " if src else "") + f'data to {esc(long_date(m["cutoff"]))} &middot; period {m.get("period_days", 7)} days.'
              + (f' {others} other file{"s" if others != 1 else ""} shown or cited, listed under Sources.' if others else "")
              + ' This file is self-contained and loads nothing from the internet.')
    slots = {"title": esc(opts.title), "header_meta": "".join(meta_line), "status": status, "body": body, "footer": footer, "menu": menu}
    page = re.sub(r"<!--@(\w+)-->", lambda mm: slots[mm.group(1)], template)
    visible = re.sub(r"<(script|style)\b.*?</\1>", "", page, flags=re.S)
    stray = re.search(r"\{\{|\}\}", visible)
    if stray:
        near = re.sub(r"<[^>]+>", " ", visible[max(0, stray.start() - 80): stray.start() + 40])
        sys.exit("A placeholder is not closed properly. Found a stray '{{' or '}}' near: ..." + " ".join(near.split()) + "...")
    log("Own parts placed: " + (", ".join(sorted(placed)) or "none"))
    return page, summary_md(data, body, refs, opts)


def summary_md(data, body, refs, opts):
    """Highlights and headline figures as text. The highlights are taken from the section with id="highlights"."""
    lines = [f"# {opts.title}", "", f"Data to {refs.text('cut_off')}. Period {refs.text('period')}, compared with {refs.text('previous_period')}.",
             "DRAFT FOR REVIEW. Generated with AI assistance." if opts.status == "draft" else "Reviewed.", ""]
    sec = re.search(r'<section\b[^>]*\bid="highlights"[^>]*>(.*?)</section>', body, flags=re.S | re.I)
    if sec:
        lines += ["## Highlights", ""]
        inner = re.sub(r"<h2\b.*?</h2>", "", sec.group(1), flags=re.S | re.I)
        inner = re.sub(r"</?strong>", "**", inner, flags=re.I)
        for kind, text in re.findall(r"<(li|p)\b[^>]*>(.*?)</\1>", inner, flags=re.S | re.I):
            text = plain_text(text)
            if text:
                lines.append(("- " if kind.lower() == "li" else "") + text)
        lines.append("")
    lines += ["## Headline figures", "", "| Indicator | Cumulative | This period | Previous period |", "|---|---|---|---|"]
    for h in data.get("headline") or []:
        cells = [fnum(h[k]) if h.get(k) is not None else "" for k in ("cumulative", "period", "previous")]
        lines.append(f"| {h['label']} | {cells[0]} | {cells[1]} | {cells[2]} |")
    lines += ["", "The most recent figures are incomplete and do not show a decline. Full report: the HTML file alongside this summary.", ""]
    return "\n".join(lines)


def load_geo(path, data, workdir, log):
    """The boundaries for the map: the file given, or the one the mapping named. Returns {"data", "field"} or None."""
    b = data["meta"].get("boundaries") or {}
    if isinstance(b, str):
        b = {"file": b}
    file = path or (os.path.join(workdir, "clean", b["file"]) if b.get("file") else None)
    if not file:
        return None
    if not os.path.isfile(file):
        if path:
            sys.exit(f"Boundary file not found: {path}")
        log(f"note: the boundary file named in the mapping is not there ({file}); the report is built without a map")
        return None
    geo = json.load(open(file, encoding="utf-8"))
    names = {r["area2"] for r in data.get("areas") or []}
    feats = geo.get("features") or []
    field = b.get("area2_field")
    if not field or any(field not in (f.get("properties") or {}) for f in feats):
        # find the property whose values are the area names of the data
        keys = set.intersection(*[set((f.get("properties") or {}).keys()) for f in feats]) if feats else set()
        field = next((k for k in sorted(keys) if {str(f["properties"][k]) for f in feats} == names), None)
    if not field:
        if path:
            sys.exit(f"{file}: no property of its features holds the area names of the data ({', '.join(sorted(names)[:5])}...). "
                     "Pass the boundary file for the same areas, or leave --geo out to build without a map.")
        log("note: the boundary file's areas are not the areas of the data; the report is built without a map")
        return None
    return {"data": geo, "field": field}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workdir", required=True, help="the work folder: its indicators/indicators.json holds this skill's own figures, and each product in its report/ folder becomes a tab")
    ap.add_argument("--indicators", help="the indicators file, if not WORK/indicators/indicators.json")
    ap.add_argument("--body", help="the report as you wrote it: an HTML fragment of <section> elements (references/composing.md)")
    ap.add_argument("--list-parts", action="store_true", help="list the parts this skill can draw for this dataset (data-own) and stop")
    ap.add_argument("--geo", help="boundaries for the map (GeoJSON), if not the file named in the mapping")
    ap.add_argument("--out")
    ap.add_argument("--template", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "assets", "report-template.html"))
    ap.add_argument("--summary-out")
    ap.add_argument("--sources-out", help="where to write the list of files used, for check_report.py (default: next to --out)")
    ap.add_argument("--root", action="append", default=[], help="a folder that paths in the body may start from, as well as the body's own folder and the current folder; may be given more than once")
    ap.add_argument("--max-image-px", type=int, default=1400, help="figures wider than this are made smaller (needs Pillow)")
    ap.add_argument("--title", default="Situation Report")
    ap.add_argument("--place", help=argparse.SUPPRESS)  # the place now comes from the mapping; accepted so that older commands still run
    ap.add_argument("--report-number")
    ap.add_argument("--issue-date")
    ap.add_argument("--issuer")
    ap.add_argument("--status", choices=["draft", "reviewed"], default="draft")
    ap.add_argument("--no-tabs", action="store_true", help="build the Situation report alone, without the products in WORK/report/")
    a = ap.parse_args()

    def read(path):
        with open(path, encoding="utf-8") as f:
            return f.read()
    a.indicators = a.indicators or os.path.join(a.workdir, "indicators", "indicators.json")
    if not os.path.isfile(a.indicators):
        sys.exit(f"No indicators file at {a.indicators}. Run inspect_data.py, prepare_data.py and epi_indicators.py first (SKILL.md steps 1 and 2).")
    data = json.loads(read(a.indicators))
    if "meta" not in data or "cutoff" not in data["meta"]:
        sys.exit(f"{a.indicators} is not an indicators file written by epi_indicators.py.")
    defs = json.loads(read(DEFINITIONS)) if os.path.isfile(DEFINITIONS) else {}
    geo = load_geo(a.geo, data, a.workdir, print)
    if a.list_parts:
        own = Own(data, geo, Refs(data), defs)
        print("Parts this dataset supports:")
        for name, what in Own.PARTS.items():
            if not own.available(name):
                print(f'  <div data-own="{name}"></div>\n      {what}')
        print('  <div data-own="sources"></div>\n      the list of files the report shows or cites (added at the end if you do not place it)')
        missing = [(name, own.available(name)) for name in Own.PARTS if own.available(name)]
        if missing:
            print("Not available for this dataset:")
            for name, why in missing:
                print(f"  {name}: {why}")
        return
    if not a.body or not a.out:
        ap.error("--body and --out are required")
    if a.issue_date:
        try:
            d(a.issue_date)
        except ValueError:
            sys.exit(f"--issue-date must be YYYY-MM-DD, got {a.issue_date!r}")
    emb = embed.Embedder([os.path.dirname(os.path.abspath(a.body)), os.getcwd()] + a.root, max_image_px=a.max_image_px)
    emb.sources.append(os.path.abspath(a.indicators))
    page, summary = build(data, read(a.body), geo, read(a.template), a, emb, defs)
    if not a.no_tabs:
        from unified import add_tabs  # the other products, as tabs of the same page
        page = add_tabs(page, a.workdir, data)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    kb = len(page.encode("utf-8")) / 1024
    print(f"Wrote {a.out} ({kb:.0f} KB, of which figures from files {emb.image_bytes * 4 / 3 / 1024:.0f} KB)")
    src_out = a.sources_out or os.path.splitext(a.out)[0] + "_sources.json"
    with open(src_out, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"indicators": os.path.abspath(a.indicators), "body": os.path.abspath(a.body), "files": emb.sources}, f, indent=1)
    print(f"Wrote {src_out} ({len(emb.sources)} files shown or cited)")
    if a.summary_out:
        with open(a.summary_out, "w", encoding="utf-8", newline="\n") as f:
            f.write(summary)
        print(f"Wrote {a.summary_out}")


if __name__ == "__main__":
    main()
