#!/usr/bin/env python3
"""Build a single-file interactive situation report (HTML, no external libraries).

Usage:
    python build_interactive.py --workdir WORKDIR --out report.html
        [--issued YYYY-MM-DD] [--extract-date YYYY-MM-DD] [--gaps gaps.json] [--title "..."]
        [--extras extras.html]

Reads (from the shared skills' outputs in WORKDIR):
    clean/*.csv, clean/manifest.json      outbreak-data-prep
    dq/dq_report.json                      outbreak-data-prep
    indicators/indicators.json             epi-indicators
    risk/risks.rendered.json   (optional)  risk-assessment
    actions/actions.json       (optional)  response-actions
and embeds aggregates only (no names, no ids, no row-level records; ages are held
as counts in five-year bands per area) into assets/interactive-template.html.

Sections whose data is missing are hidden (D.has flags). The report can be
filtered by area1 and area2 in the browser.

--extras names an HTML fragment of added sections: one or more top-level <section>
elements, each with an <h2>, text, and any of
    <img src="file" alt="...">                                   a figure (held in the page)
    <table data-csv="file.csv" ...></table>                      a table of aggregates
    <div data-chart="interval|bars" data-csv="file.csv" ...></div>  a chart
A table or a bars chart that also has data-area="COLUMN" (the column that holds the
area names) follows the area filter: its rows are filtered to the selection, never
added up. Everything else is marked as covering all areas when a filter is on.
Paths are read from the fragment's folder, then the current folder.
"""
import argparse
import datetime as dt
from html import escape as esc
import json
import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))

TEMPLATE = os.path.join(HERE, "..", "assets", "interactive-template.html")
SCALES = os.path.join(HERE, "..", "references", "scales.json")
DEFAULT_GAPS = os.path.join(HERE, "..", "references", "default_gaps.json")
EXTRAS_MARK = "<!--__EXTRAS__-->"   # in the template, on a line of its own, where added sections go by default
AGE_BAND, AGE_TOP = 5, 90   # ages are held as counts in bands of AGE_BAND years; AGE_TOP and over is one open band
MAX_AREA_ROWS = 500


def jload(p, default=None):
    return json.load(open(p, encoding="utf-8")) if p and os.path.exists(p) else default


def to_json(o):
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if np.isnan(o) else float(o)
    if isinstance(o, (pd.Timestamp, dt.date)):
        return str(o)[:10]
    raise TypeError(type(o))


def parse_groups(groups):
    """'0-4','5-14','65+' -> [(lo, hi)]; returns None if not parseable."""
    out = []
    for g in groups:
        m = re.fullmatch(r"\s*(\d+)\s*[-–]\s*(\d+)\s*", g) or re.fullmatch(r"\s*(\d+)\s*\+\s*", g)
        if not m:
            return None
        out.append((int(m.group(1)), int(m.group(2)) if m.lastindex == 2 else 200))
    return out


def age_group(age, groups, bounds):
    res = pd.Series(np.nan, index=age.index, dtype=object)
    for g, (lo, hi) in zip(groups, bounds):
        res[(age >= lo) & (age <= hi)] = g
    return res


def daily(df, col, areas, days, weight=None):
    out = {}
    d = df.dropna(subset=[col]) if len(df) else df
    if not len(d):
        return {a: [0] * len(days) for a in areas}
    d = d.assign(_d=pd.to_datetime(d[col]).dt.normalize())
    w = d[weight] if weight else pd.Series(1, index=d.index)
    tab = w.groupby([d.area2, d._d]).sum()
    for a in areas:
        s = tab.get(a) if a in tab.index.get_level_values(0) else None
        out[a] = [0] * len(days) if s is None else [int(x) for x in s.reindex(days, fill_value=0).values]
    return out


def simplify_geo(path, key, a1):
    if not path or not os.path.exists(path):
        return []
    g = json.load(open(path, encoding="utf-8"))
    feats = []
    rnd = lambda c: [round(c[0], 5), round(c[1], 5)] if isinstance(c[0], (int, float)) else [rnd(x) for x in c]
    for f in g["features"]:
        geom = f["geometry"]
        if not geom or geom["type"] not in ("Polygon", "MultiPolygon"):
            continue
        polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        name = str(f["properties"].get(key))
        feats.append({"name": name, "zone": a1.get(name, name), "polys": rnd(polys)})
    return feats


def nice(d):
    d = pd.Timestamp(d)
    return f"{d.day} {d.strftime('%B')} {d.year}"


def age_bands(ages):
    """Counts of ages in bands of AGE_BAND years; the last band is AGE_TOP and over."""
    out = [0] * (AGE_TOP // AGE_BAND + 1)
    for x in ages:
        out[min(max(int(x), 0) // AGE_BAND, len(out) - 1)] += 1
    return out


def iso_date(s, flag):
    try:
        return dt.date.fromisoformat(s).isoformat()
    except ValueError:
        sys.exit(f"{flag} must be a date written YYYY-MM-DD. Got: {s}")


# ---------------------------------------------------------------- added sections (--extras)

def _norm(s):
    return " ".join(str(s).split()).casefold()


def _cell(v):
    """A number for the page: whole numbers as int, others kept to seven significant figures."""
    if v is None:
        return None
    if abs(v) < 1e15 and v == int(v):
        return int(v)
    return float(f"{v:.7g}") if abs(v) < 1e6 else round(v, 1)


RESERVED_ATTRS = ("data-t", "data-tip", "data-ward", "data-xid", "data-extra", "data-generated")   # the dashboard's own code acts on these


def check_fragment(frag, template_ids, embed):
    """Stop on anything in the fragment that would run code, load from outside or take over a built-in element."""
    for tag in re.findall(r"<[^/!][^>]*>", frag):
        low = tag.lower()
        m = re.match(r"<\s*(script|iframe|frame|object|embed|link|base|meta|form)\b", low)
        if m:
            sys.exit(f"--extras: <{m.group(1)}> is not allowed in added sections. Write HTML, text, tables, charts and images only.")
        a = embed.attrs(tag)
        if any(k.startswith("on") for k in a) or any("javascript:" in re.sub(r"[\s\x00-\x1f]", "", v).lower() for v in a.values()):
            sys.exit(f"--extras: script in an attribute is not allowed: {tag[:80]}")
        used = [k for k in a if k in RESERVED_ATTRS]
        if used:
            sys.exit(f"--extras: the attribute {used[0]} is used by the dashboard itself and cannot be set in an added section: {tag[:80]}")
        if re.match(r"<\s*(img|source|video|audio|track|input|use|image)\b", low) and any(
                re.match(r"\s*(https?:)?//", a.get(k, ""), flags=re.I) for k in ("src", "srcset", "href", "xlink:href")):
            sys.exit(f"--extras: the page loads nothing from outside, so this must point at a file: {tag[:80]}")
    if re.search(r"@import|url\(\s*[\"']?\s*(https?:)?//", frag, flags=re.I):
        sys.exit("--extras: styles that load from an address are not allowed. The page loads nothing from outside.")
    seen = set()
    for m in re.finditer(r"""<[^>]*?\sid\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", frag):
        i = next(g for g in m.groups() if g is not None)
        if i in template_ids:
            sys.exit(f'--extras: id="{i}" is already used by the dashboard. Choose another id, or leave the id out.')
        if i in seen:
            sys.exit(f'--extras: id="{i}" is used twice.')
        seen.add(i)


def mark_sections(frag, embed, template_ids):
    """Tag each top-level <section> as an added section and give it an id. Everything must sit inside one."""
    depth, start, last, spans, outside = 0, None, 0, [], []
    for m in re.finditer(r"<(/?)section\b[^>]*>", frag, flags=re.I):
        if not m.group(1):
            if depth == 0:
                outside.append(frag[last:m.start()])
                start = m
            depth += 1
        else:
            depth -= 1
            if depth < 0:
                sys.exit("--extras: a </section> has no opening <section>.")
            if depth == 0:
                spans.append((start, m.end()))
                last = m.end()
    if depth:
        sys.exit("--extras: a <section> is not closed.")
    outside.append(frag[last:])
    if not spans:
        sys.exit("--extras: the file holds no <section>. Write each added panel as <section><h2>Heading</h2>...</section>.")
    stray = re.sub(r"<!--.*?-->", "", "".join(outside), flags=re.S).strip()
    if stray:
        sys.exit(f"--extras: everything must sit inside a top-level <section>. Found outside: {stray[:80]}")
    out, last, used, info = [], 0, set(re.findall(r"""\sid\s*=\s*["']?([^"'\s>]+)""", frag)), []
    for n, (open_m, end) in enumerate(spans, 1):
        tag, body = open_m.group(0), frag[open_m.end():end]
        a = embed.attrs(tag)
        if not re.search(r"<h2\b", body, flags=re.I):
            sys.exit(f"--extras: section {n} has no <h2> heading. Every added section needs one.")
        sid, add = a.get("id"), ""
        if not sid:
            k = n
            while f"x{k}" in used or f"x{k}" in template_ids:
                k += 1
            sid = f"x{k}"
            used.add(sid)
            add = f' id="{sid}"'
        for key in ("data-after", "data-replaces"):
            if a.get(key) and a[key] not in template_ids and a[key] not in used:
                print(f"  note: section {n} has {key}=\"{a[key]}\", which the dashboard does not have. " + ("The section stays in the default place." if key == "data-after" else "Nothing is hidden."))
        out.append(frag[last:open_m.start()] + re.sub(r"^<section\b", "<section data-extra" + add, tag, flags=re.I))
        last = open_m.end()
        info.append(sid)
    out.append(frag[last:])
    return "".join(out), info


def area_levels(values, wards, zones, forced, what, col, a1, a2):
    """Match each row's area name to a ward (area2) or a zone (area1). Returns the names as the dashboard spells them and a level per row: w, z or a (all areas)."""
    nw, nz = {_norm(w): w for w in wards}, {_norm(z): z for z in zones}
    both = set(nw) & set(nz)
    norm = [_norm(v) for v in values]
    words = {"ward": "w", "area2": "w", "2": "w", a2: "w", "zone": "z", "area1": "z", "1": "z", a1: "z"}
    prefer = None
    if forced:
        prefer = words.get(_norm(forced))
        if not prefer:
            sys.exit(f'{what}: data-area-level must be "{a2}" or "{a1}" (or area2, area1). Got: {forced}')
    else:
        hit = [v for v in norm if v in both]
        if hit:
            only_w, only_z = sum(v in nw and v not in both for v in norm), sum(v in nz and v not in both for v in norm)
            prefer = "w" if only_w > only_z else "z" if only_z > only_w else None
            if prefer is None or len(set(hit)) < len(hit):
                ex = ", ".join(sorted({values[i] for i, v in enumerate(norm) if v in both})[:3])
                sys.exit(f'{what}: column {col} holds names that are both a {a2} and a {a1} ({ex}). Say which the rows are with '
                         f'data-area-level="{a2}" or data-area-level="{a1}". For a file that mixes the two, use one element for each, picking the rows with data-where.')
    keys, lv = [], []
    for raw, v in zip(values, norm):
        if forced:
            level = prefer if v in (nw if prefer == "w" else nz) else "a"
        elif v in both:
            level = prefer
        else:
            level = "w" if v in nw else "z" if v in nz else "a"
        keys.append(nw[v] if level == "w" else nz[v] if level == "z" else str(raw).strip())
        lv.append(level)
    return keys, lv


def area_panel(embed, emb, a, kind, n, wards, zones, a1, a2):
    """One table or bars chart that follows the area filter: its rows, ready for the page."""
    what = f"Added {'table' if kind == 'table' else 'chart'} {n + 1}"
    path = emb.find(a.get("data-csv"), what)
    base = os.path.basename(path)
    cols, _ = emb.read_csv(path)
    area = (a.get("data-area") or "").strip()
    named = {"data-area": area}
    if kind == "bars":
        if not a.get("data-y"):
            sys.exit(f"{what} from {base}: name the column to draw with data-y.")
        named.update({k: a[k].strip() for k in ("data-x", "data-y", "data-lo", "data-hi") if a.get(k)})
    for k, v in named.items():
        if v not in cols:
            sys.exit(f"{what} from {base}: {k} names a column the file does not have: {v or '(empty)'}. Its columns: {', '.join(cols)}")
    b = dict(a)
    x = named.get("data-x", area)
    if kind == "bars":  # table_data reads data-sort as a column; for bars it is asc or desc, applied in the page
        b["data-columns"] = ",".join(dict.fromkeys([x] + [named[k] for k in ("data-y", "data-lo", "data-hi") if k in named]))
        b.pop("data-labels", None)
        b.pop("data-sort", None)
    _, want, labels, rows = emb.table_data(b, what)
    if kind == "bars":
        rows = [r for r in rows if embed.num(r.get(named["data-y"])) is not None]
    if not rows:
        sys.exit(f"{what} from {base}: no rows are left" + (f" after data-where=\"{a['data-where']}\"" if a.get("data-where") else "") + (f" with a number in {named['data-y']}." if kind == "bars" else "."))
    if len(rows) > MAX_AREA_ROWS:
        sys.exit(f"{what} from {base}: {len(rows):,} rows are too many (limit {MAX_AREA_ROWS}). Narrow it with data-where.")
    values = [(r.get(area) or "").strip() for r in rows]
    keys, lv = area_levels(values, wards, zones, a.get("data-area-level"), what, area, a1, a2)
    n_w, n_z = lv.count("w"), lv.count("z")
    other = list(dict.fromkeys(k for k, level in zip(keys, lv) if level == "a"))
    if not n_w and not n_z:
        sys.exit(f"{what} from {base}: no value in column {area} is the name of a {a2} or a {a1} in the dashboard, so it cannot follow the area filter.\n"
                 f"  column {area}: {', '.join(list(dict.fromkeys(values))[:3])}\n  {a2} names: {', '.join(wards[:3])}\n  {a1} names: {', '.join(zones[:3])}\n"
                 "Name the column that holds the area names in data-area, or leave data-area out to show it for all areas.")
    print(f"  {what.lower()} ({base}, column {area}): {n_w} row{'s' if n_w != 1 else ''} match a {a2}, {n_z} match a {a1}; "
          + (f"{len(other)} name{'s match' if len(other) != 1 else ' matches'} neither and {'are' if len(other) != 1 else 'is'} shown as all areas: {', '.join(other[:8])}{', ...' if len(other) > 8 else ''}" if other else "no other names"))
    fixed = {area, x} if kind == "bars" else {area}
    numeric = [k not in fixed and any(embed.num(r.get(k)) is not None for r in rows)
               and all(embed.num(r.get(k)) is not None or (r.get(k) or "").strip().upper() in embed.MISSING for r in rows) for k in want]
    if kind == "bars":
        for k in ("data-y", "data-lo", "data-hi"):
            if k in named and not numeric[want.index(named[k])]:
                sys.exit(f"{what} from {base}: {k}={named[k]} must be a column of numbers.")
    out = {"id": n, "kind": kind, "file": base, "area": area, "columns": want, "labels": labels, "num": numeric,
           "rows": [[_cell(embed.num(r.get(k))) if q else (r.get(k) or "").strip() for k, q in zip(want, numeric)] for r in rows],
           "keys": keys, "lv": lv, "label": a.get("data-label") or a.get("aria-label") or "",
           "decimals": int(a["data-decimals"]) if a.get("data-decimals", "").isdigit() else None}
    if kind == "bars":
        order = (a.get("data-sort") or "").strip().lower()
        out.update(x=x, y=named["data-y"], lo=named.get("data-lo"), hi=named.get("data-hi"), unit=a.get("data-unit", ""),
                   sort="desc" if order.startswith("desc") else "asc" if order.startswith("asc") else "",
                   ref=_cell(embed.num(a.get("data-ref"))), refLabel=a.get("data-ref-label", ""))
    else:
        out["limit"] = int(a["data-rows"]) if a.get("data-rows", "").isdigit() else None
    return out


def build_extras(path, wards, zones, a1, a2, template):
    """Read the fragment of added sections. Returns (HTML to put in the page, panels that follow the area filter, files used)."""
    sys.path.insert(0, HERE)
    import embed
    if not os.path.isfile(path):
        sys.exit(f"--extras: file not found: {path}")
    frag = open(path, encoding="utf-8-sig").read()
    frag = re.sub(r"<!--.*?-->", "", frag, flags=re.S)
    if "__DATA__" in frag or "__EXTRAS__" in frag:
        sys.exit("--extras: the fragment must not contain the template's own markers.")
    print(f"added sections from {path}:")
    template_ids = set(re.findall(r"""\sid\s*=\s*["']([^"']+)["']""", template))
    check_fragment(frag, template_ids, embed)
    frag, section_ids = mark_sections(frag, embed, template_ids)
    emb = embed.Embedder([os.path.dirname(os.path.abspath(path)), os.getcwd()])
    panels = []

    def keyed(m):
        tag = m.group(1) or m.group(2)
        a = embed.attrs(tag)
        if "data-area" not in a:
            return m.group(0)   # no area column: shown as it is, for all areas
        kind = "table" if m.group(1) else a.get("data-chart", "").lower()
        if kind not in ("table", "bars"):
            sys.exit(f"--extras: only a table or a data-chart=\"bars\" chart can follow the area filter. A data-chart=\"{kind}\" chart cannot: "
                     "leave data-area out to show it for all areas.")
        panels.append(area_panel(embed, emb, a, kind, len(panels), wards, zones, a1, a2))
        return f'<div class="xa" data-xid="{len(panels) - 1}"></div>'

    frag = re.sub(r"(<table\b[^>]*\bdata-csv\b[^>]*>)\s*</table>|(<div\b[^>]*\bdata-chart\b[^>]*>)\s*</div>", keyed, frag, flags=re.I | re.S)
    frag = emb.citations(emb.charts(emb.tables(emb.images(frag))))
    left = re.search(r"<[^>]*\sdata-(?:csv|chart|area)\b[^>]*>", frag, flags=re.I)
    if left:
        sys.exit(f"--extras: this element could not be read: {left.group(0)[:120]}\nWrite a table as <table data-csv=\"...\"></table> and a chart as "
                 "<div data-chart=\"bars\" data-csv=\"...\" data-x=\"...\" data-y=\"...\"></div>, each with nothing between its tags.")
    static = len(re.findall(r"<img\b", frag, flags=re.I)) + len(re.findall(r"\sdata-generated\b", frag))
    print(f"  {len(section_ids)} section{'s' if len(section_ids) != 1 else ''} ({', '.join(section_ids)}); {len(panels)} follow the area filter; {static} figure{'s' if static != 1 else ''}, table{'s' if static != 1 else ''} or chart{'s' if static != 1 else ''} shown for all areas")
    return frag, panels, [os.path.basename(p) for p in emb.sources], emb.image_bytes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--issued", help="issue date, YYYY-MM-DD, if the user gave one (none is shown otherwise)")
    ap.add_argument("--title")
    ap.add_argument("--gaps", help="JSON list of [missing information, why it matters, possible source]")
    ap.add_argument("--extract-date", help="date the data was extracted, YYYY-MM-DD, if the user gave one (none is shown otherwise)")
    ap.add_argument("--extras", help="HTML fragment of added sections (tables, charts and figures from other analyses)")
    a = ap.parse_args()
    if a.extract_date:
        a.extract_date = iso_date(a.extract_date, "--extract-date")
    W = a.workdir
    man = jload(os.path.join(W, "clean", "manifest.json"))
    I = jload(os.path.join(W, "indicators", "indicators.json"))
    dq = jload(os.path.join(W, "dq", "dq_report.json"), {})
    risk = jload(os.path.join(W, "risk", "risks.rendered.json"))
    acts = jload(os.path.join(W, "actions", "actions.json"))
    m = I["meta"]
    rd = lambda t: pd.read_csv(os.path.join(W, "clean", f"{t}.csv"), low_memory=False) if os.path.exists(os.path.join(W, "clean", f"{t}.csv")) else None
    ll, pop, al, vac, ct, fac, sero = (rd(t) for t in ["linelist", "population", "alerts", "vaccinations", "contacts", "facilities", "serosurvey"])
    for c in [c for c in ll.columns if c.startswith("date_")]:
        ll[c] = pd.to_datetime(ll[c], errors="coerce")
    ll["age"] = pd.to_numeric(ll.age, errors="coerce")
    cut = pd.Timestamp(m["cutoff"]); start = pd.Timestamp(m["start"])
    days = pd.date_range(start, cut)

    # ---- areas
    areas = [x["area2"] for x in man["areas"]] if isinstance(man.get("areas"), list) and man["areas"] and isinstance(man["areas"][0], dict) else list(man.get("areas") or sorted(ll.area2.dropna().unique()))
    a1 = {}
    for t in (pop, al, ll):
        if t is not None and "area1" in t:
            for k, v in t[["area2", "area1"]].dropna().drop_duplicates("area2").values:
                a1.setdefault(k, v)
    place = m.get("place") or "Whole area"
    a1 = {k: a1.get(k, place) for k in areas}
    zones = sorted(set(a1.values()))
    areas = sorted(areas, key=lambda w: (a1[w], w))

    # ---- age groups (from the population table if it has parseable groups)
    groups = None
    if pop is not None and "age_group" in pop:
        g = [str(x).replace(" ", "") for x in pop.age_group.dropna().unique()]
        b = parse_groups(g)
        if b:
            order = sorted(range(len(g)), key=lambda i: b[i][0]); groups, bounds = [g[i] for i in order], [b[i] for i in order]
            pop["age_group"] = pop.age_group.astype(str).str.replace(" ", "")
    if not groups:
        groups, bounds = ["0-4", "5-14", "15-64", "65+"], [(0, 4), (5, 14), (15, 64), (65, 200)]
    ll["ag"] = age_group(ll.age, groups, bounds)
    if pop is not None:
        area_pop = pop.groupby("area2").population.sum()
        pop_age = {w: {g: int(pop[(pop.area2 == w) & (pop.age_group == g)].population.sum()) if "age_group" in pop else 0 for g in groups} for w in areas}
    else:
        area_pop = pd.Series(0, index=areas); pop_age = {w: {g: 0 for g in groups} for w in areas}

    cls = ll.classification
    conf = ll[cls.isin(m.get("case_classes") or ["confirmed"])]
    susp = ll[cls == "suspected"]
    notruled = ll[cls != "not_a_case"]
    deaths = notruled[notruled.outcome == "died"]
    adm = notruled[notruled.hospital.notna()] if "hospital" in ll else notruled.iloc[0:0]
    tested = ll[cls != "suspected"]

    has = {"alerts": al is not None, "vaccination": vac is not None, "contacts": ct is not None,
           "serosurvey": sero is not None, "facilities": fac is not None, "population": pop is not None,
           "map": bool(m.get("boundaries")), "risk": risk is not None, "actions": acts is not None,
           "raw_stage": len(dq.get("stages", [])) >= 3, "test_dates": ll.date_test.notna().any() if "date_test" in ll else False,
           "admissions": len(adm) > 0, "outcomes": ll.outcome.notna().any()}

    z = lambda: {w: [0] * len(days) for w in areas}
    series = {
        "conf_onset": daily(conf, "date_onset", areas, days),
        "susp_onset": daily(susp, "date_onset", areas, days),
        "rec_onset": daily(ll, "date_onset", areas, days),
        "conf_report": daily(conf, "date_report", areas, days),
        "conf_test": daily(conf, "date_test", areas, days) if has["test_dates"] else z(),
        "neg_test": daily(tested[tested.classification == "not_a_case"], "date_test", areas, days) if has["test_dates"] else z(),
        "alerts": daily(al, "date", areas, days, "alerts") if has["alerts"] else z(),
        "investigated": daily(al, "date", areas, days, "investigated") if has["alerts"] and "investigated" in al else z(),
        "validated": daily(al, "date", areas, days, "validated") if has["alerts"] and "validated" in al else z(),
        "doses": daily(vac, "date", areas, days, "doses") if has["vaccination"] else z(),
        "deaths": daily(deaths, "date_outcome", areas, days),
        "admissions": daily(adm, "date_admission", areas, days),
    }

    # ---- contacts
    fu = (I.get("contacts") or {}).get("followup_days", 14)
    if has["contacts"]:
        for c in ["date_first_contact", "date_last_contact"]:
            ct[c] = pd.to_datetime(ct[c], errors="coerce")
        ct["active"] = (ct.status == "under_followup") & ((cut - ct.date_last_contact.fillna(ct.date_first_contact)).dt.days <= fu)
        ct["became_case"] = ct.became_case.astype(str).str.lower().isin(["true", "1", "yes"]) | (ct.status == "case")

    # ---- per-area rows
    rows_in = dq.get("dedup", {}).get("rows_in") or len(ll)
    stage0 = (dq.get("stages") or [{}])[0]
    ages_conf = conf.age.dropna()

    def dqa(r, cf):
        return {"rowsIn": None, "records": len(r),
                "noOnset": int(r.date_onset.isna().sum()), "noReport": int(r.date_report.isna().sum()),
                "noAge": int(r.age.isna().sum()), "noSex": int(r.sex.isna().sum()),
                "noVaxStatus": int(r.vaccination_status.isna().sum()) if "vaccination_status" in r else 0,
                "outcomeBlankDated": int((r.outcome.isna() & r.date_outcome.notna()).sum()),
                "outcomeUndated": int((r.outcome.notna() & r.date_outcome.isna()).sum()),
                "hospNoAdmDate": int((r.hospital.notna() & r.date_admission.isna()).sum()) if "hospital" in r else 0,
                "confNoOutcome": int(cf.outcome.isna().sum()),
                "vaxAfterOnset": int(((r.vaccination_status == "vaccinated") & (r.date_vaccination > r.date_onset)).sum()) if "date_vaccination" in r else 0,
                "vaxBothDates": int(((r.vaccination_status == "vaccinated") & r.date_vaccination.notna() & r.date_onset.notna()).sum()) if "date_vaccination" in r else 0}

    def cnt(df, mask_sx, mask_ag):
        return int((mask_sx & mask_ag).sum())

    rows = []
    for w in areas:
        r = ll[ll.area2 == w]; cw = conf[conf.area2 == w]; nw = notruled[notruled.area2 == w]
        cc = ct[ct.area2 == w] if has["contacts"] else None
        sx_m = lambda df, sx: (df.sex == sx) if sx != "unknown" else df.sex.isna()
        ag_m = lambda df, ag: (df.ag == ag) if ag != "unknown" else df.ag.isna()
        rows.append({
            "ward": w, "zone": a1[w], "pop": int(area_pop.get(w, 0)), "popAge": pop_age[w],
            "confCum": len(cw), "suspected": int((susp.area2 == w).sum()),
            "confNoReportDate": int(cw.date_report.isna().sum()),
            "deathsCum": int((deaths.area2 == w).sum()), "deathsNoDate": int(deaths[deaths.area2 == w].date_outcome.isna().sum()),
            "admCum": int((adm.area2 == w).sum()), "admNoDate": int(adm[adm.area2 == w].date_admission.isna().sum()),
            "confAdmitted": int(cw.hospital.notna().sum()) if "hospital" in cw else 0,
            "confDied": int((cw.outcome == "died").sum()), "confOutcomeKnown": int(cw.outcome.notna().sum()),
            "ageSex": {sx: {ag: cnt(cw, sx_m(cw, sx), ag_m(cw, ag)) for ag in groups + ["unknown"]} for sx in ["f", "m", "unknown"]},
            "admAge": {ag: int((nw.hospital.notna() & ag_m(nw, ag)).sum()) if "hospital" in nw else 0 for ag in groups + ["unknown"]},
            "deathAge": {ag: int(((nw.outcome == "died") & ag_m(nw, ag)).sum()) for ag in groups + ["unknown"]},
            "ageBands": age_bands(cw.age.dropna()),
            "contacts": len(cc) if cc is not None else 0, "contactsActive": int(cc.active.sum()) if cc is not None else 0,
            "contactsRegisterUnder": int((cc.status == "under_followup").sum()) if cc is not None else 0,
            "contactsLost": int((cc.status == "lost_to_followup").sum()) if cc is not None else 0,
            "contactsCase": int(cc.became_case.sum()) if cc is not None else 0,
            "dq": dqa(r, cw),
        })
    # rows received per area are not kept after cleaning; spread the removed rows by share of records
    for x in rows:
        x["dq"]["rowsIn"] = round(x["dq"]["records"] * rows_in / max(1, len(ll)))

    # ---- hospitals
    inh = ll[ll.hospital.notna() & ll.outcome.isna() & ll.date_outcome.isna()] if "hospital" in ll else ll.iloc[0:0]
    hosp = []
    if has["facilities"]:
        for _, r in fac.iterrows():
            hosp.append({"hospital": r.hospital, "ward": r.get("area2"), "zone": a1.get(r.get("area2")),
                         "type": "referral" if "refer" in str(r.get("type", "")).lower() else str(r.get("type", "")),
                         "beds": int(r.beds) if pd.notna(r.get("beds")) else 0, "est": int((inh.hospital == r.hospital).sum()),
                         "estNotCase": int(((inh.hospital == r.hospital) & (inh.classification == "not_a_case")).sum()),
                         "lon": float(r.longitude) if pd.notna(r.get("longitude")) else None,
                         "lat": float(r.latitude) if pd.notna(r.get("latitude")) else None})

    # ---- serosurvey
    S = I.get("serosurvey") or {}
    sero_d = {"n": S.get("tested", 0), "pos": S.get("positive", 0), "posNeverNotified": S.get("positive_never_notified") or 0,
              "first": (S.get("sampling") or [None, None])[0], "last": (S.get("sampling") or [None, None])[1]} if has["serosurvey"] else None

    # ---- data quality stages, generic
    names = {"received": "Received file", "standardised": "Standardised", "deduplicated": "Cleaned (de-duplicated)"}
    st = dq.get("stages", [])

    def flat(s):
        f = {k: v for k, v in s.items() if isinstance(v, (int, float)) and k != "stage"}
        for k, v in (s.get("by_classification") or {}).items():
            f[f"class_{k}"] = v
        for k, v in (s.get("missing_pct") or {}).items():
            f[f"missing_{k}"] = v
        f["report_date_heaps"] = "; ".join(f"{h['date']}: {h['count']:,} vs about {h['typical']:,}" for h in s.get("report_date_heaps", [])) or 0
        return f
    dq_stages = {"names": [names.get(s["stage"], s["stage"]) for s in st], "values": [flat(s) for s in st],
                 "changes": dq.get("changes", []), "flags": dq.get("flags", []), "dedup": dq.get("dedup", {})}

    # ---- actions (from data)
    first = lambda k: next((str(days[i].date()) for i in range(len(days)) if sum(v[i] for v in series[k].values()) > 0), None)
    fc = conf.dropna(subset=["date_onset"]).sort_values("date_onset")
    act = {"contactsFirst": str(ct.date_first_contact.min().date()) if has["contacts"] and ct.date_first_contact.notna().any() else None,
           "firstOnset": str(fc.date_onset.iloc[0].date()) if len(fc) else None,
           "firstOnsetWard": str(fc.area2.iloc[0]) if len(fc) else None,
           "firstAdmission": first("admissions"), "hospitalsUsed": int(adm.hospital.nunique()) if len(adm) else 0,
           "outbreakBeds": int(fac.beds.sum()) if has["facilities"] else 0,
           "dailySupply": (I.get("vaccination") or {}).get("mean_daily_doses"),
           "log": [x for v in (acts or {}).get("pillars", {}).values() for x in
                   [dict(y, pillar=v["pillar"]) for y in v.get("from_log", [])]],
           "noInfo": (acts or {}).get("pillars_without_information", [])}

    # ---- suspected awaiting test: report dates
    sr = susp.date_report.dropna()
    sr = sr[sr >= cut - pd.Timedelta(days=13)]
    await_rng = [str(sr.quantile(.05).normalize().date()), str(sr.max().date())] if len(sr) else None

    sc = jload(SCALES)
    issued = pd.Timestamp(a.issued) if a.issued else cut + pd.Timedelta(days=1)
    refs = m.get("reference_totals") or None
    dl = I["delays"]
    D = {
        "meta": {"title": a.title or f"{m.get('disease') or 'Outbreak'}, {place}", "place": place, "disease": m.get("disease"),
                 "issuer": m.get("issuer") or "", "cutoff": m["cutoff"], "extract": a.extract_date or "",
                 "issued": str(issued.date()) if a.issued else "", "issuedLong": nice(issued) if a.issued else "", "cutoffLong": nice(cut),
                 "period": m["period"], "prev": m["previous"], "periodDays": m["period_days"], "incompleteDays": m["incomplete_days"],
                 "start": m["start"], "vacStart": (I.get("vaccination") or {}).get("start") or m["start"],
                 "sourceFile": ", ".join(os.path.basename(s) for s in man.get("sources", [])),
                 "rowsIn": rows_in, "records": len(ll), "rowsRemoved": rows_in - len(ll),
                 "exactDup": stage0.get("exact_duplicate_rows", 0), "ruledOut": int((cls == "not_a_case").sum()),
                 "testsDone": int(ll.date_test.notna().sum()) if "date_test" in ll else 0,
                 "deathsNotCase": int(((ll.outcome == "died") & (cls == "not_a_case")).sum()),
                 "labels": m["labels"], "caseLabel": m.get("case_label", "confirmed"), "smallPop": m.get("small_pop", 10000),
                 "followupDays": fu, "awaitRange": await_rng, "ageGroups": groups,
                 "ageBand": {"width": AGE_BAND, "top": AGE_TOP}},
        "has": has, "zones": zones, "wards": rows, "series": series, "hospitals": hosp,
        "delays": {"onsetReport": (dl.get("onset_to_report") or [None] * 3)[:3], "reportTest": (dl.get("report_to_test") or [None] * 3)[:3]},
        "doubling": (I.get("growth") or {}).get("doubling_days"), "doublingWindow": (I.get("growth") or {}).get("window"),
        "sero": sero_d, "actions": act, "completeness": (I.get("completeness") or {}),
        "confOutcomeKnownPct": round(100 * conf.outcome.notna().mean(), 1) if len(conf) else None,
        "dqStages": dq_stages,
        "dqCity": {"inHospNotCase": int((inh.classification == "not_a_case").sum()),
                   "registerStale": int(((ct.status == "under_followup") & ~ct.active).sum()) if has["contacts"] else 0,
                   "contactsNoLast": int(ct.date_last_contact.isna().sum()) if has["contacts"] else 0,
                   "popTotal": int(area_pop.sum())},
        "brief": refs,
        "scales": {"likelihood": sc["likelihood"], "consequences": sc["consequences"], "matrix": sc["matrix"]} if sc else None,
        "riskAssessment": {"questions": risk.get("risk_questions"), "overall": risk.get("overall"), "confidence": risk.get("confidence"), "status": risk.get("status")} if risk else None,
        "gaps": jload(a.gaps) or jload(DEFAULT_GAPS, []),
        "geo": {"wards": simplify_geo(os.path.join(W, "clean", m["boundaries"]["file"]) if isinstance(m.get("boundaries"), dict) else (os.path.join(W, "clean", m["boundaries"]) if m.get("boundaries") else None),
                                      (m.get("boundaries") or {}).get("area2_field", "area2") if isinstance(m.get("boundaries"), dict) else "area2", a1)},
    }
    if not D["geo"]["wards"]:
        has["map"] = False
    tpl = open(TEMPLATE, encoding="utf-8").read()
    if EXTRAS_MARK not in tpl:
        sys.exit(f"The template has no {EXTRAS_MARK} line: {TEMPLATE}")
    extras_html, image_bytes = "", 0
    if a.extras:
        extras_html, D["extras"], D["extrasFiles"], image_bytes = build_extras(a.extras, areas, zones, m["labels"]["area1"].lower(), m["labels"]["area2"].lower(), tpl)

    def fill(part, data):  # "<" is written as an escape so that no text in the data can close the script element
        part = part.replace("/*__DATA__*/null", json.dumps(data, separators=(",", ":"), default=to_json).replace("<", "\\u003c"))
        return part.replace("__TITLE__", esc(f"Situation report: {D['meta']['title']} (data to {D['meta']['cutoffLong']})", quote=False))

    head, _, tail = tpl.partition(EXTRAS_MARK)
    tail = re.sub(r"^\r?\n", "", tail, count=1)
    html = fill(head, D) + (extras_html.strip() + "\n" if extras_html else "") + fill(tail, D)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, "w", encoding="utf-8").write(html)
    print(f"{len(ll):,} records, {len(conf):,} {D['meta']['caseLabel']}, {len(deaths):,} deaths, {len(areas)} {m['labels']['area2'].lower()} areas in {len(zones)} {m['labels']['area1'].lower()} areas")
    print("sections hidden for missing data:", ", ".join(k for k, v in has.items() if not v) or "none")
    if a.extras:
        plain = fill(head, D) + fill(tail, {k: v for k, v in D.items() if k not in ("extras", "extrasFiles")})
        print(f"  added sections make the page {(len(html) - len(plain)) / 1024:,.0f} KB larger (figures {image_bytes * 4 / 3 / 1024:,.0f} KB)")
    print(f"wrote {a.out} ({len(html) // 1024} KB)")


if __name__ == "__main__":
    main()
