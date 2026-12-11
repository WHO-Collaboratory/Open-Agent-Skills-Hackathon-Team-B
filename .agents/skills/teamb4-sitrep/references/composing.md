# Composing the Situation report tab

You write the Situation report tab yourself, as an HTML fragment. There is no fixed list of sections. `build_report.py` puts your fragment into the page, and takes into the page every file you point at, so the result is one file that opens offline.

Start from `assets/report-starter.html`: copy it to `outputs/sitrep/report.html` and change it freely. Add, remove, reorder and rename sections to fit this outbreak and what the analyses in this session produced.

## What you write

- A fragment only: no `<html>`, `<head>` or `<body>`.
- Each part of the report is a `<section>` with an `<h2>`. The section menu at the top is built from your sections. `data-nav="Short name"` on a section gives the menu a shorter label. A section with `id="highlights"` is copied into the text summary.
- Inside a section, ordinary HTML: `<h3>`, `<p>`, `<ul>`, `<table>`, `<figure>`, `<details>`. Comments (`<!-- -->`) are removed.
- You may write your own inline `<svg>` or a small `<script>` when no part below does what you need. Nothing may load from outside the file: no addresses, no `fetch`.

Classes the page already styles:

| Class | Use |
|---|---|
| `first` (a `<div>` around two sections) | The first screen: highlights beside headline figures |
| `highlights` (on a section) | The highlights list |
| `two` (a `<div>` with two `<div>`s) | Two columns of text, for example "What the data shows" and "What it may mean" |
| `cols2`, `cols3` | Two or three columns of anything |
| `cards` holding `card` | A row of key estimates. Inside a card: `<div class="l">` label, `<div class="v">` value, `<div class="ci">` interval and date |
| `figure class="ext"` | A figure from a file, with `<figcaption>` and a `<div class="sub">` line under it |
| `credit` (a `<span>`) | Which analysis made a figure, table or estimate. Shows as "Source: …" |
| `badge`, with `ok`, `warn` or `stop` | A review or check status beside an estimate |
| `note` | Small grey text |
| `caveat` | A limit the reader must see, in a marked box |
| `lead` | A slightly larger opening paragraph |

## Bringing content into the page

Paths may start from the folder of your fragment, from the folder you run the build in, from a folder you pass with `--root`, or be given in full. A file that does not exist stops the build: point only at outputs that are really there.

### This skill's own charts and tables

`<div data-own="NAME"></div>` places a part this skill draws from its own indicators, for whatever data the mapping described. Run `python3 scripts/build_report.py --workdir W --list-parts`: it lists the parts **this dataset supports**, with descriptions, and says why any other is not available. The full set is `headline`, `epicurve`, `alerts-curve`, `place`, `area-groups`, `age`, `severity-table`, `hospital-capacity`, `surveillance`, `vaccination-table`, `contacts-table`, `serosurvey-table`, `data-notes` and `sources`. Each can be placed once. Place only the ones that earn their space. A part the data cannot support is left out with a note if you ask for it; remove it instead.

The time charts take dated events: `<div data-own="epicurve" data-marks="2026-01-12=Schools closed; 2026-02-01=Tracing starts"></div>` draws a marked line at each date. Use it for the start of an intervention.

### A figure made by another analysis

```html
<figure class="ext">
  <figcaption>What the figure shows, in one line</figcaption>
  <img src="path/to/figure.png" alt="One sentence a reader who cannot see the figure needs">
  <div class="sub">How to read it, and the limit that matters most.</div>
  <span class="credit">name of the analysis</span>
</figure>
```

The image is made smaller if it is very wide, and held in the page. The reader can select it to see it at full size. Alt text is required.

### A table from a CSV of aggregates

```html
<table data-csv="path/to/table.csv" data-columns="area,estimate,low,high"
       data-labels="Area,Estimate,Low,High" data-sort="estimate desc" data-rows="10"></table>
```

| Attribute | Meaning |
|---|---|
| `data-csv` | The file. Required |
| `data-columns` | Columns to show, in order. Default: all |
| `data-labels` | A heading for each column shown. Default: the column names tidied |
| `data-where` | Keep only some rows: `column=value`. Several conditions joined with `;`. Several accepted values joined with `\|` |
| `data-sort` | `column` or `column desc` |
| `data-rows` | Show this many rows, with a button for the rest |
| `data-decimals` | Decimal places for numbers |

The reader can sort by any column. A file with one row per person or record (it has a name or record-identifier column) is refused, and so is a table of more than 500 rows: a report shows aggregates.

### A chart drawn from a CSV

Use this when an analysis saved the numbers behind its chart and the chart is a line with an interval, or bars. The chart is then drawn in the report's own style, and the reader can hover for values. For anything more complex, show the analysis's own figure.

```html
<div data-chart="interval" data-csv="path/series.csv" data-x="date" data-y="median"
     data-lo="lower" data-hi="upper" data-ref="1" data-ref-label="Threshold"
     data-label="Name of the measure" data-band="2026-01-20=Incomplete" data-mark="2026-01-27=Data cut-off"></div>

<div data-chart="bars" data-csv="path/by_area.csv" data-x="area" data-y="estimate"
     data-lo="lower" data-hi="upper" data-sort="desc" data-unit="%"></div>
```

| Attribute | Meaning |
|---|---|
| `data-chart` | `interval`: a line over dates, numbers or categories, with a band from `data-lo` to `data-hi`. `bars`: one horizontal bar per row |
| `data-x`, `data-y` | Columns. Required |
| `data-lo`, `data-hi` | Interval columns. Optional |
| `data-series` | `interval` only: a column that splits the rows into up to six lines |
| `data-obs`, `data-obs-label` | `interval` only: a column of observed counts, drawn as light columns behind the line |
| `data-where` | As for tables |
| `data-ref`, `data-ref-label` | A reference line at this value |
| `data-band` | `interval` only: `x=label`. Shades from that x to the right edge. Use it for an incomplete or projected period |
| `data-mark` | `interval` only: `x=label`. A vertical line. Several joined with `;` |
| `data-label`, `data-unit` | Name of the measure and its unit, for the hover text |
| `data-sort` | `bars` only: `asc` or `desc` by value |
| `data-style="points"` | `bars` only: a point with its interval in place of a bar, for estimates where zero is not a natural start |
| `data-zero="false"` | `interval` only: do not force the value axis to start at zero |

Give every chart a heading or caption above it and, where the analysis states a limit, a `caveat` or `note` below it.

## Figures in your text

- **This skill's own counts.** Use the placeholder from the data brief, for example `{{counts.cases}}`, `{{headline.cases.trend}}` or `{{area:NAME.cases}}`. The build fills it and the check can trace it. The brief lists the placeholders this dataset has; a percentage placeholder gives the number only, so write the % sign after it. Placeholders work anywhere in your text.
- **A figure from another analysis.** Type it as its output file gives it, with its interval and what it refers to (the date, the population, the method where there are several). Then name the file on the element that holds the figure: `<p data-source="path/estimates.csv">…</p>`. Several files are joined with `;`. `check_report.py` looks for every figure you type in the files the page cites, allowing for rounding, and fails on any it cannot find.
- **Rounding.** Round to what the file supports: the same decimals, or fewer significant figures. Do not add precision.
- **A figure you work out.** Avoid it. Where a simple one helps the reader (a ratio of two cited figures), wrap it: `<span data-derived="peak beds divided by beds available">6.9</span>`. It is listed for a person to check.
- **If no file holds the figure, do not give it.** Say it in words or leave it out.

## Choosing what to show

You know what this session produced. Use that knowledge; there is no list to fill.

- **The reader has a minute for the first screen.** Highlights and headline figures come first. Everything else supports them.
- **One view per question.** Where a specialised analysis answers a question better than this skill's own simple view, show the analysis's output and leave the simple view out. Keep both only when they show different things, and say how they differ.
- **Use the main result of each analysis.** Leave out sensitivity runs, reference or superseded copies, diagnostics and logs, unless the point of a section is how robust a result is.
- **A figure travels with its limits.** Put the analysis's own stated caveats beside its figure, in its words or shorter. If a review, audit or uncertainty analysis covered an estimate, say what it concluded beside that estimate, with a `badge`.
- **Estimates need their interval, their date and their kind.** A reproduction number, a projection, an adjusted fatality or hospitalisation ratio, or a vaccine effect appears only when an analysis estimated it, always with its interval, and never as more certain than its review found it.
- **Say when counts differ.** If another analysis counts cases differently from this report's headline (a different rule for duplicate records, for example), give both figures once in the data notes and say why they differ. Do not change either.
- **Sections follow the content.** A usual order is: situation in time, place and person; severity and hospital pressure; surveillance; the response; transmission and outlook; suggested actions; quality and review; data notes. Leave out a section with nothing to say, split one that has too much, and add one the outbreak needs.
- **The report follows the data, not a previous report.** Call areas, interventions and classifications what this dataset and this response call them. Do not write a section about something this outbreak does not have.

## Writing

- Short sentences and plain words. Keep what the data shows apart from what it may mean (may, suggests, is consistent with).
- Never describe the most recent onset-date or reporting-date counts as a fall, a slowdown or a peak. They are incomplete and will rise. Judge the trend from the period against the previous period, from complete weeks, or from a nowcast if one was made.
- Never give a fatality figure without the reason it is uncertain in the same paragraph.
- Never name or describe an individual, and do not single out a group small enough to identify.
- Compare like with like: never a part week against a full one.
- Word actions as suggestions for the incident team ("Consider…", "Confirm…"), each tied to a figure in the report.
- Write the highlights last: four to six points, each opening with a bold sentence that carries the message. Every claim in them must also appear in a section below.
- End with data notes, and with a list headed "A person must check before release" that fits what this report contains.

## Extra panels for the Dashboard tab

The Dashboard tab is built by scripts and lets the reader switch between areas. You can add panels to it from other analyses, in a second fragment, `outputs/sitrep/dashboard-extras.html`, passed to `build_interactive.py --extras`. It holds one or more `<section>` elements written as above (`<img>`, `<table data-csv>`, `<div data-chart>`, `data-source`), with these additions:

| Attribute | On | Meaning |
|---|---|---|
| `data-area="COLUMN"` | a `<table data-csv>` or a `<div data-chart="bars">` | The column that holds the area name. The panel then follows the reader's selection: it shows the rows for the selected area. Use it for every table that has one row per area |
| `data-after="ID"` | a `<section>` | Place the panel after the dashboard section with that id. Without it the panel goes before the gaps and actions section |
| `data-replaces="ID"` | a `<section>` | Hide the dashboard section with that id and show this one in its place. Use `sScen` when a real forecast was made: it then replaces the illustrative scenarios |
| `data-credit="text"` | a `<section>` | Which analysis made the content |
| `data-scope="all"` | any element | Mark a part as describing all areas together |
| `data-nav="Short name"` | a `<section>` | The label in the dashboard's section menu |
| `data-area-level="ward"` or `"zone"` | an element with `data-area` | Needed only when the same name is used for a small area and a larger one |

What the fragment may hold: `<section>` elements only, each with an `<h2>`, and no scripts, event attributes or ids the dashboard already uses. A table with `data-area` is written with nothing between its tags. On a `data-area` bar chart, `data-x` may be left out: the area column is the label. An `interval` chart cannot take `data-area`.

Rules the dashboard applies:

- Rows are matched to the dashboard's areas by name. The build prints how many rows matched for each panel, and stops if none do. Rows that match no area, such as a total, are shown as "All areas".
- Estimates are filtered, never added up. With one area selected, a table that has figures only for the larger area shows that row and says so.
- Figures, static charts and tables without `data-area` describe all areas. They carry a label saying they do not change when the reader selects an area.

Add a panel where it helps a reader who has selected one area: forecasts, rates and estimates by area. Keep whole-area material short on the dashboard: the Situation report tab is the place for it.
