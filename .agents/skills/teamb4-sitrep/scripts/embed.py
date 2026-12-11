#!/usr/bin/env python3
"""Take the files an HTML fragment points at and hold them inside the page.

The writer composes a report as ordinary HTML and points at the files to show:

    <img src="path/figure.png" alt="...">                      a figure made by any skill
    <table data-csv="path/table.csv" ...></table>              a table, from a CSV of aggregates
    <div data-chart="interval" data-csv="path/x.csv" ...></div> a line with an interval band
    <div data-chart="bars" data-csv="path/x.csv" ...></div>     bars or points, optional interval
    <p data-source="path/a.csv; path/b.md">...</p>              where the figures in a passage come from

Nothing here knows which skill wrote a file or what its columns mean: the writer names
the file and the columns. Attributes are listed in references/composing.md.

Standard library only. Pillow is used to shrink images when it is installed.
"""
import base64
import csv
import datetime as dt
import html
import io
import math
import os
import re
import sys

esc = html.escape

# Columns that mark a file as one row per person or per record. Such a file is never shown.
RECORD_COLUMNS = {
    "name", "first_name", "last_name", "surname", "full_name", "patient_name", "case_name", "contact_name",
    "id", "record_id", "case_id", "patient_id", "participant_id", "contact_id", "record_uid", "pii_key",
    "raw_record_id", "record_token", "source_excel_rows", "excel_row", "excel_rows", "row_id",
    "phone", "telephone", "address", "date_of_birth", "dob",
}
MAX_TABLE_ROWS = 500
MAX_CHART_ROWS = 6000
MISSING = {"", "NA", "NAN", "NULL", "NONE", "INF", "-INF", "N/A"}
ATTR = re.compile(r"""([\w:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?""")


def attrs(tag):
    """Attributes of one opening tag, as a dict. Names are lower-cased."""
    inner = re.sub(r"^<\s*[\w-]+|/?>$", "", tag.strip())
    out = {}
    for m in ATTR.finditer(inner):
        value = next((g for g in m.groups()[1:] if g is not None), "")
        out[m.group(1).lower()] = html.unescape(value)
    return out


def num(s):
    if s is None:
        return None
    t = str(s).strip().strip('"')
    if t.upper() in MISSING:
        return None
    try:
        v = float(t.replace(",", ""))
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def show(v, decimals=None):
    """A number as text. Whole numbers get thousands separators; others keep a sensible precision."""
    if v is None:
        return "–"
    if decimals is not None:
        return f"{v:,.{decimals}f}"
    if abs(v - round(v)) < 1e-9:
        return f"{int(round(v)):,}"
    a = abs(v)
    if a >= 1000:
        return f"{v:,.0f}"
    if a >= 100:
        return f"{v:,.1f}"
    if a >= 1:
        return f"{v:,.2f}".rstrip("0").rstrip(".")
    return f"{v:.3g}"


def as_date(s):
    try:
        return dt.date.fromisoformat(str(s).strip().strip('"')[:10])
    except ValueError:
        return None


def pretty(col):
    return col.replace("_", " ").strip().capitalize()


def split_list(s):
    return [x.strip() for x in (s or "").split(",") if x.strip()]


def c(x):
    t = f"{x:.1f}"
    return t[:-2] if t.endswith(".0") else t


def nice_axis(lo, hi, target=4):
    """Step and (bottom, top) for a value axis that holds lo..hi."""
    if hi <= lo:
        hi = lo + 1
    raw = (hi - lo) / target
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    return step, math.floor(lo / step) * step, math.ceil(hi / step) * step


class Embedder:
    """Resolves the files a fragment points at, keeps a list of them, and writes them into the page."""

    def __init__(self, bases, log=print, max_image_px=1400):
        self.bases = [os.path.abspath(b) for b in bases if b]
        self.log = log
        self.max_image_px = max_image_px
        self.sources = []     # every file shown or cited, in order of first use
        self.image_bytes = 0

    # ------------------------------------------------------------ files

    def find(self, ref, what):
        ref = (ref or "").strip()
        if not ref:
            sys.exit(f"{what}: no file was named.")
        for cand in [os.path.join(b, ref) for b in self.bases] + [ref]:
            if os.path.isfile(cand):
                path = os.path.abspath(cand)
                if path not in self.sources:
                    self.sources.append(path)
                return path
        sys.exit(f"{what}: file not found: {ref}\nGive the path from the report file's folder, from the project folder, or in full. "
                 "Do not point at a file that does not exist: use only outputs that are really there.")

    def read_csv(self, path, where=None):
        with open(path, encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            cols = [x for x in (reader.fieldnames or []) if x is not None]
            rows = list(reader)
        hit = sorted(x for x in cols if x.strip().lower() in RECORD_COLUMNS)
        if hit:
            sys.exit(f"{os.path.basename(path)} looks like a file with one row per person or record (column{'s' if len(hit) > 1 else ''} "
                     f"{', '.join(hit)}). A report shows aggregates only. Use a summary table instead, or count the rows into one first.")
        for cond in [x.strip() for x in (where or "").split(";") if x.strip()]:
            if "=" not in cond:
                sys.exit(f"data-where must read column=value (several joined with ';'). Got: {cond}")
            k, v = (x.strip() for x in cond.split("=", 1))
            if k not in cols:
                sys.exit(f"data-where names a column that {os.path.basename(path)} does not have: {k}. Its columns: {', '.join(cols)}")
            wanted = {x.strip() for x in v.split("|")}
            rows = [r for r in rows if (r.get(k) or "").strip() in wanted]
        return cols, rows

    def need(self, cols, names, path):
        missing = [x for x in names if x and x not in cols]
        if missing:
            sys.exit(f"{os.path.basename(path)} has no column {', '.join(missing)}. Its columns: {', '.join(cols)}")

    # ------------------------------------------------------------ images

    def image_uri(self, path):
        ext = os.path.splitext(path)[1].lower()
        mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp"}.get(ext)
        if ext == ".svg":
            sys.exit(f"{os.path.basename(path)}: paste an SVG into the page as markup; it is not embedded as an image.")
        if not mime:
            sys.exit(f"{os.path.basename(path)} is not an image this page can hold (PNG, JPEG, GIF or WebP).")
        raw = open(path, "rb").read()
        try:
            from PIL import Image
            im = Image.open(io.BytesIO(raw))
            if im.width > self.max_image_px:
                im = im.resize((self.max_image_px, round(im.height * self.max_image_px / im.width)), Image.LANCZOS)
            if mime == "image/png":
                buf = io.BytesIO()
                im.convert("RGB").quantize(colors=256, dither=Image.Dither.NONE).save(buf, format="PNG", optimize=True)
                if len(buf.getvalue()) < len(raw):
                    raw = buf.getvalue()
        except ImportError:
            pass
        except Exception as err:  # noqa: BLE001  an image Pillow cannot read is embedded as it is
            self.log(f"note: {os.path.basename(path)} embedded at its original size ({err})")
        self.image_bytes += len(raw)
        return f"data:{mime};base64," + base64.b64encode(raw).decode("ascii")

    def images(self, text):
        def one(m):
            a = attrs(m.group(0))
            src = a.get("src", "")
            if src.startswith("data:"):
                return m.group(0)
            if re.match(r"^[a-z][a-z0-9+.-]*:", src, flags=re.I) and not re.match(r"^[a-zA-Z]:[\\/]", src):
                sys.exit(f"An image points at an address ({src[:60]}). The page loads nothing from outside: use a file.")
            if not a.get("alt"):
                sys.exit(f"The image {src} has no alt text. Say in one sentence what the figure shows.")
            path = self.find(src, "Image")
            keep = " ".join(f'{k}="{esc(v)}"' for k, v in a.items() if k not in ("src", "class"))
            cls = (a.get("class", "") + " zoom").strip()
            return f'<img class="{esc(cls)}" src="{self.image_uri(path)}" data-file="{esc(os.path.basename(path))}" {keep}>'
        return re.sub(r"<img\b[^>]*>", one, text, flags=re.I)

    # ------------------------------------------------------------ tables

    def table_data(self, a, what="Table"):
        """Columns, labels and rows of a data-csv element, after data-where, data-sort and the row limits."""
        path = self.find(a.get("data-csv"), what)
        cols, rows = self.read_csv(path, a.get("data-where"))
        want = split_list(a.get("data-columns")) or cols
        self.need(cols, want, path)
        labels = split_list(a.get("data-labels"))
        if labels and len(labels) != len(want):
            sys.exit(f"{what} from {os.path.basename(path)}: data-labels has {len(labels)} names for {len(want)} columns.")
        labels = labels or [pretty(x) for x in want]
        if a.get("data-sort"):
            parts = a["data-sort"].split()
            key, desc = parts[0], len(parts) > 1 and parts[1].lower().startswith("desc")
            self.need(cols, [key], path)
            numeric = all(num(r.get(key)) is not None for r in rows if (r.get(key) or "").strip().upper() not in MISSING)
            rows.sort(key=lambda r: (num(r.get(key)) is None, num(r.get(key)) or 0) if numeric else (False, r.get(key) or ""), reverse=desc)
            if desc and numeric:  # keep rows with no value at the end
                rows.sort(key=lambda r: num(r.get(key)) is None)
        return path, want, labels, rows

    def tables(self, text):
        def one(m):
            a = attrs(m.group(1))
            path, want, labels, rows = self.table_data(a)
            if len(rows) > MAX_TABLE_ROWS:
                sys.exit(f"{os.path.basename(path)} gives {len(rows):,} rows, too many for a table in a report (limit {MAX_TABLE_ROWS}). "
                         "Narrow it with data-where, or show a summary table instead.")
            decimals = int(a["data-decimals"]) if a.get("data-decimals", "").isdigit() else None
            limit = int(a["data-rows"]) if a.get("data-rows", "").isdigit() else None
            numeric = [all(num(r.get(k)) is not None or (r.get(k) or "").strip().upper() in MISSING for r in rows) and any(num(r.get(k)) is not None for r in rows) for k in want]
            th = "".join(f'<th data-type="{"num" if q else "text"}"{" class=n" if q else ""}><button type="button">{esc(lab)}</button></th>' for lab, q in zip(labels, numeric))
            trs = []
            for i, r in enumerate(rows):
                tds = []
                for k, q in zip(want, numeric):
                    raw = (r.get(k) or "").strip()
                    v = num(raw)
                    if q:
                        tds.append(f'<td class="n" data-v="{"" if v is None else v}">{esc(show(v, decimals))}</td>')
                    else:
                        tds.append(f'<td data-v="{esc(raw)}">{esc(raw)}</td>')
                trs.append(f'<tr{" class=more hidden" if limit and i >= limit else ""}>{"".join(tds)}</tr>')
            more = (f'<button type="button" class="showall js-only">Show all {len(rows)} rows</button>' if limit and len(rows) > limit else "")
            cls = ("sortable " + a.get("class", "")).strip()
            return (f'<!--gen--><div class="scroll gen" data-generated data-file="{esc(os.path.basename(path))}"><table class="{esc(cls)}"><thead><tr>{th}</tr></thead>'
                    f'<tbody>{"".join(trs)}</tbody></table>{more}</div><!--/gen-->')
        return re.sub(r"(<table\b[^>]*\bdata-csv\b[^>]*>)\s*</table>", one, text, flags=re.I | re.S)

    # ------------------------------------------------------------ charts

    def charts(self, text):
        def one(m):
            a = attrs(m.group(1))
            kind = a.get("data-chart", "").lower()
            if kind not in ("interval", "bars"):
                sys.exit(f"data-chart must be 'interval' or 'bars'. Got: {kind or '(empty)'}. For any other chart, write the SVG yourself or show the skill's own figure.")
            path = self.find(a.get("data-csv"), "Chart")
            cols, rows = self.read_csv(path, a.get("data-where"))
            if len(rows) > MAX_CHART_ROWS:
                sys.exit(f"{os.path.basename(path)} gives {len(rows):,} rows, too many for one chart. Narrow it with data-where.")
            if not rows:
                sys.exit(f"Chart from {os.path.basename(path)}: no rows are left after data-where=\"{a.get('data-where', '')}\".")
            self.need(cols, [a.get(k) for k in ("data-x", "data-y", "data-lo", "data-hi", "data-series", "data-obs")], path)
            if not a.get("data-x") or not a.get("data-y"):
                sys.exit(f"Chart from {os.path.basename(path)}: name the columns with data-x and data-y.")
            svg = interval_chart(a, rows) if kind == "interval" else bars_chart(a, rows)
            return f'<!--gen--><div class="plot gen" data-generated data-file="{esc(os.path.basename(path))}">{svg}</div><!--/gen-->'
        return re.sub(r"(<div\b[^>]*\bdata-chart\b[^>]*>)\s*</div>", one, text, flags=re.I | re.S)

    # ------------------------------------------------------------ citations

    def citations(self, text):
        """Register every file named in a data-source attribute. A file that is not there stops the build."""
        for m in re.finditer(r"""\bdata-source\s*=\s*(?:"([^"]*)"|'([^']*)')""", text):
            for ref in re.split(r"[;\n]", html.unescape(m.group(1) or m.group(2) or "")):
                if ref.strip():
                    self.find(ref, "data-source")
        return text

    def all(self, text):
        return self.citations(self.charts(self.tables(self.images(text))))


# ---------------------------------------------------------------- chart drawing

SERIES = 6


def _marks(a, key):
    """'value=label; value=label' as a list of (value text, label)."""
    out = []
    for part in (a.get(key) or "").split(";"):
        if part.strip():
            v, _, lab = part.partition("=")
            out.append((v.strip(), lab.strip()))
    return out


def interval_chart(a, rows):
    """One line per series over dates, numbers or categories, each with an optional band from data-lo to data-hi."""
    xk, yk, lok, hik, sk, ok = (a.get(k) for k in ("data-x", "data-y", "data-lo", "data-hi", "data-series", "data-obs"))
    xs_raw = [r.get(xk, "") for r in rows]
    if all(as_date(x) for x in xs_raw):
        mode, xv = "date", [as_date(x).toordinal() for x in xs_raw]
    elif all(num(x) is not None for x in xs_raw):
        mode, xv = "num", [num(x) for x in xs_raw]
    else:
        mode, cats = "cat", list(dict.fromkeys(xs_raw))
        xv = [cats.index(x) for x in xs_raw]
    groups = {}
    for r, x in zip(rows, xv):
        groups.setdefault((r.get(sk) or "").strip() if sk else "", []).append((x, num(r.get(yk)), num(r.get(lok)) if lok else None, num(r.get(hik)) if hik else None, num(r.get(ok)) if ok else None, r))
    if len(groups) > SERIES:
        sys.exit(f"data-series={sk} gives {len(groups)} lines, more than a chart can show clearly (limit {SERIES}). Narrow it with data-where.")
    for g in groups.values():
        g.sort(key=lambda t: t[0])
    ref = num(a.get("data-ref"))
    vals = [v for g in groups.values() for t in g for v in t[1:5] if v is not None] + ([ref] if ref is not None else [])
    if not vals:
        sys.exit(f"Chart: column {yk} holds no numbers in the rows chosen.")
    lo_v, hi_v = min(vals), max(vals)
    if lo_v >= 0 and a.get("data-zero", "true").lower() != "false":
        lo_v = 0
    step, bottom, top = nice_axis(lo_v, hi_v)
    W, H, ml, mr, mt, mb = 760, 300, 52, 14, 30, 28
    pw, ph = W - ml - mr, H - mt - mb
    x0, x1 = min(xv), max(xv)
    span = (x1 - x0) or 1
    pad = 0.5 if mode == "cat" else 0

    def X(x):
        return ml + pw * (x - x0 + pad) / (span + 2 * pad)

    def Y(v):
        return mt + ph * (top - v) / (top - bottom)

    def xlabel(x):
        if mode == "date":
            d = dt.date.fromordinal(int(x))
            return f"{d.day} {d.strftime('%b')}"
        return cats[int(x)] if mode == "cat" else show(x)

    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(a.get("aria-label") or a.get("data-label") or yk)}">']
    for v, lab in _marks(a, "data-band"):  # shaded from this x to the right edge: an incomplete or projected period
        bx = as_date(v).toordinal() if mode == "date" and as_date(v) else num(v)
        if bx is not None and bx <= x1:
            o.append(f'<rect class="band" x="{c(X(max(bx, x0)))}" y="{mt}" width="{c(ml + pw - X(max(bx, x0)))}" height="{ph}"/>')
            o.append(f'<text x="{W - mr}" y="{mt - 12}" text-anchor="end">{esc(lab)}</text>')
    k = int(round((top - bottom) / step))
    for i in range(k + 1):
        v = bottom + i * step
        o.append(f'<line class="{"base" if abs(v) < 1e-12 or i == 0 else "grid"}" x1="{ml}" x2="{W - mr}" y1="{c(Y(v))}" y2="{c(Y(v))}"/>')
        o.append(f'<text class="tick" x="{ml - 7}" y="{c(Y(v) + 4)}" text-anchor="end">{esc(show(round(v, 10)))}</text>')
    if ref is not None:
        o.append(f'<line class="refline" x1="{ml}" x2="{W - mr}" y1="{c(Y(ref))}" y2="{c(Y(ref))}"/>')
        if a.get("data-ref-label"):
            o.append(f'<text x="{ml + 6}" y="{c(Y(ref) - 5)}">{esc(a["data-ref-label"])}</text>')
    for v, lab in _marks(a, "data-mark"):
        mx = as_date(v).toordinal() if mode == "date" and as_date(v) else num(v)
        if mx is not None and x0 <= mx <= x1:
            o.append(f'<line class="mark" x1="{c(X(mx))}" x2="{c(X(mx))}" y1="{mt - 6}" y2="{mt + ph}"/><text x="{c(X(mx) + 5)}" y="{mt - 12}">{esc(lab)}</text>')
    distinct = sorted(set(xv))
    slot = pw / max(len(distinct), 1)
    if ok:  # observed counts behind the line, as light columns
        seen = {}
        for g in groups.values():
            for x, _, _, _, obs, _ in g:
                if obs is not None:
                    seen[x] = obs
        bw = max(1.0, min(18.0, slot - 1.5))
        for x, obs in seen.items():
            o.append(f'<rect class="obs" x="{c(X(x) - bw / 2)}" y="{c(Y(max(obs, bottom)))}" width="{c(bw)}" height="{c(max(Y(bottom) - Y(max(obs, bottom)), 0))}"/>')
    for i, (name, g) in enumerate(groups.items()):
        band = [(x, lo, hi) for x, _, lo, hi, _, _ in g if lo is not None and hi is not None]
        if len(band) > 1:
            o.append(f'<path class="ribbon c{i}" d="M' + "L".join(f"{c(X(x))},{c(Y(hi))}" for x, _, hi in band) + "L" + "L".join(f"{c(X(x))},{c(Y(lo))}" for x, lo, _ in reversed(band)) + 'Z"/>')
        elif len(band) == 1 or mode == "cat":
            for x, lo, hi in band:
                o.append(f'<line class="whisker c{i}" x1="{c(X(x))}" x2="{c(X(x))}" y1="{c(Y(lo))}" y2="{c(Y(hi))}"/>')
        pts, seg = [], []
        for x, y, *_ in g:
            if y is None:
                if seg:
                    pts.append(seg)
                seg = []
            else:
                seg.append((x, y))
        if seg:
            pts.append(seg)
        for seg in pts:
            if len(seg) > 1 and mode != "cat":
                o.append(f'<path class="line c{i}" d="M' + "L".join(f"{c(X(x))},{c(Y(y))}" for x, y in seg) + '"/>')
            if len(seg) == 1 or mode == "cat" or len(distinct) <= 12:
                o.extend(f'<circle class="dot c{i}" cx="{c(X(x))}" cy="{c(Y(y))}" r="3"/>' for x, y in seg)
    want = 8 if mode != "cat" else len(distinct)
    every = max(1, math.ceil(len(distinct) / want))
    if mode == "date" and len(distinct) > 14:
        ticks = [x for x in distinct if dt.date.fromordinal(int(x)).weekday() == 0]
        ticks = ticks[::max(1, math.ceil(len(ticks) / 9))]
    else:
        ticks = distinct[::every]
    for x in ticks:
        o.append(f'<text class="tick" x="{c(X(x))}" y="{mt + ph + 17}" text-anchor="middle">{esc(xlabel(x))}</text>')
    unit = a.get("data-unit", "")
    for x in distinct:
        head = dt.date.fromordinal(int(x)).strftime("%a %d %B %Y").replace(" 0", " ") if mode == "date" else f"{pretty(xk)}: {xlabel(x)}"
        lines = [head]
        for name, g in groups.items():
            for gx, y, lo, hi, obs, _ in g:
                if gx == x and y is not None:
                    rng = f" ({show(lo)} to {show(hi)})" if lo is not None and hi is not None else ""
                    lines.append(f"{name or a.get('data-label') or pretty(yk)}: {show(y)}{unit}{rng}")
                if gx == x and obs is not None:
                    lines.append(f"{a.get('data-obs-label') or pretty(ok)}: {show(obs)}")
        if len(lines) > 1:
            o.append(f'<rect class="hit" x="{c(X(x) - slot / 2)}" y="{mt}" width="{c(slot)}" height="{ph}"><title>{esc(chr(10).join(lines))}</title></rect>')
    o.append("</svg>")
    legend = ""
    if len(groups) > 1 or ok or lok:
        items = [f'<span><i class="c{i}"></i>{esc(name or a.get("data-label") or pretty(yk))}</span>' for i, name in enumerate(groups)]
        if lok and hik:
            items.append(f'<span><i class="k-ribbon"></i>{esc(a.get("data-band-label") or "Interval, " + pretty(lok) + " to " + pretty(hik))}</span>')
        if ok:
            items.append(f'<span><i class="k-obs"></i>{esc(a.get("data-obs-label") or pretty(ok))}</span>')
        legend = f'<div class="legend">{"".join(items)}</div>'
    return "".join(o) + legend


def bars_chart(a, rows):
    """One horizontal bar per row (data-style="points" draws a point with its interval instead)."""
    xk, yk, lok, hik = (a.get(k) for k in ("data-x", "data-y", "data-lo", "data-hi"))
    items = [(str(r.get(xk, "")).strip(), num(r.get(yk)), num(r.get(lok)) if lok else None, num(r.get(hik)) if hik else None) for r in rows]
    items = [t for t in items if t[1] is not None]
    if not items:
        sys.exit(f"Chart: column {yk} holds no numbers in the rows chosen.")
    order = (a.get("data-sort") or "").lower()
    if order.startswith("desc"):
        items.sort(key=lambda t: -t[1])
    elif order.startswith("asc"):
        items.sort(key=lambda t: t[1])
    if len(items) > 60:
        sys.exit(f"Chart: {len(items)} bars are too many to read (limit 60). Narrow it with data-where.")
    points = a.get("data-style", "").lower() == "points"
    ref = num(a.get("data-ref"))
    vals = [v for t in items for v in t[1:] if v is not None] + ([ref] if ref is not None else [])
    lo_v, hi_v = min(vals), max(vals)
    if lo_v >= 0 and not points:
        lo_v = 0
    step, left, right = nice_axis(lo_v, hi_v, 5)
    short = lambda t: t if len(t) <= 46 else t[:45].rstrip() + "\u2026"  # noqa: E731  the full name stays in the hover text
    lab_w = min(330, 20 + max(len(short(t[0])) for t in items) * 6.4)
    W, row_h, mt, mb, mr = 760, 22, 26, 8, 70
    H = mt + mb + row_h * len(items)
    pw = W - lab_w - mr

    def X(v):
        return lab_w + pw * (v - left) / (right - left)

    unit = a.get("data-unit", "")
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(a.get("aria-label") or a.get("data-label") or yk)}">']
    for i in range(int(round((right - left) / step)) + 1):
        v = left + i * step
        o.append(f'<line class="grid" x1="{c(X(v))}" x2="{c(X(v))}" y1="{mt - 4}" y2="{H - mb}"/><text class="tick" x="{c(X(v))}" y="{mt - 10}" text-anchor="middle">{esc(show(round(v, 10)))}</text>')
    if ref is not None:
        o.append(f'<line class="refline" x1="{c(X(ref))}" x2="{c(X(ref))}" y1="{mt - 4}" y2="{H - mb}"/>')
    zero = X(max(left, min(0, right)))
    for i, (name, y, lo, hi) in enumerate(items):
        cy = mt + row_h * i + row_h / 2
        rng = f" ({show(lo)} to {show(hi)})" if lo is not None and hi is not None else ""
        o.append(f'<text x="{c(lab_w - 8)}" y="{c(cy + 4)}" text-anchor="end">{esc(short(name))}</text>')
        if points:
            o.append(f'<circle class="dot c0" cx="{c(X(y))}" cy="{c(cy)}" r="4"/>')
        else:
            x_a, x_b = sorted((zero, X(y)))
            o.append(f'<rect class="bar c0" x="{c(x_a)}" y="{c(cy - 7)}" width="{c(max(x_b - x_a, 1))}" height="14" rx="2"/>')
        if lo is not None and hi is not None:
            o.append(f'<line class="whisker{" c0" if points else ""}" x1="{c(X(lo))}" x2="{c(X(hi))}" y1="{c(cy)}" y2="{c(cy)}"/>')
        end = X(max(v for v in (y, hi) if v is not None))
        o.append(f'<text class="val" x="{c(end + 6)}" y="{c(cy + 4)}">{esc(show(y))}{esc(unit)}</text>')
        o.append(f'<rect class="hit" x="0" y="{c(cy - row_h / 2)}" width="{W}" height="{row_h}"><title>{esc(name)}\n{esc(a.get("data-label") or pretty(yk))}: {esc(show(y))}{esc(unit)}{esc(rng)}</title></rect>')
    o.append("</svg>")
    return "".join(o)
