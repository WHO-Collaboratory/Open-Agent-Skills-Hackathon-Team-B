#!/usr/bin/env node
// ==============================================================================
// Zero-dependency Wiki Publisher (Skill: wiki-publisher)
// Publishes outputs from any analytical skill into an Azure DevOps-style
// markdown wiki (Documentation/ or --wiki-root) and syncs the skills catalogue.
// Privacy guardrail: Hard PII pre-flight scan before writing any file.
// ==============================================================================

import fs from 'node:fs';
import path from 'node:path';

const FORBIDDEN_PII_COLS = new Set([
  'case_name', 'contact_name', 'named_by', 'from', 'to', 'id', 'patient_name', 'full_name',
]);
const ALLOWED_FIG_EXTS = new Set(['.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp', '.pdf']);
const PAGE_NAME_RE = /^[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*$/;

function parseArgs(argv) {
  const out = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a.startsWith('--')) {
      const k = a.slice(2);
      const next = argv[i + 1];
      if (next !== undefined && !next.startsWith('--')) {
        out[k] = next;
        i++;
      } else {
        out[k] = true;
      }
    }
  }
  return out;
}

function titleOf(hyphenName) {
  return hyphenName.replace(/-/g, ' ');
}

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function readOrder(dir) {
  const p = path.join(dir, '.order');
  if (!fs.existsSync(p)) return [];
  return fs.readFileSync(p, 'utf8')
    .split(/\r?\n/)
    .map((s) => s.trim())
    .filter(Boolean);
}

function writeOrder(dir, entries) {
  const seen = new Set();
  const deduped = [];
  for (const e of entries) {
    if (!seen.has(e)) {
      seen.add(e);
      deduped.push(e);
    }
  }
  fs.writeFileSync(path.join(dir, '.order'), deduped.join('\n') + '\n', 'utf8');
}

function upsertOrder(dir, item, { after = null, before = null } = {}) {
  const list = readOrder(dir);
  if (list.includes(item)) {
    writeOrder(dir, list);
    return;
  }
  if (after && list.includes(after)) {
    list.splice(list.indexOf(after) + 1, 0, item);
  } else if (before && list.includes(before)) {
    list.splice(list.indexOf(before), 0, item);
  } else {
    list.push(item);
  }
  writeOrder(dir, list);
}

function parseCsvHeader(filePath) {
  const raw = fs.readFileSync(filePath, 'utf8');
  const firstLine = raw.split(/\r?\n/, 1)[0] || '';
  return firstLine
    .split(',')
    .map((c) => c.trim().replace(/^"|"$/g, '').toLowerCase())
    .filter(Boolean);
}

function piiPreflight(reportPath, csvPaths) {
  const hits = [];
  for (const cp of csvPaths) {
    const cols = parseCsvHeader(cp);
    for (const c of cols) {
      if (FORBIDDEN_PII_COLS.has(c)) {
        hits.push(`CSV ${path.basename(cp)} contains forbidden PII column "${c}"`);
      }
    }
  }
  if (reportPath && fs.existsSync(reportPath)) {
    const txt = fs.readFileSync(reportPath, 'utf8');
    const m = txt.match(/\b(case_name|contact_name|named_by)\b/);
    if (m) hits.push(`Report ${path.basename(reportPath)} references PII column "${m[1]}"`);
  }
  if (hits.length > 0) {
    console.error('PII PRE-FLIGHT FAILED — aborting wiki write:\n  - ' + hits.join('\n  - '));
    process.exit(1);
  }
}

function convertLatexInner(expr) {
  let s = expr.trim();
  // Unwrap \widehat{...}, \hat{...}, \text{...}, \mathrm{...}
  s = s.replace(/\\(?:widehat|hat|bar|tilde|mathbf|mathrm|text)\{([^{}]*)\}/g, '$1');
  s = s.replace(/\\(?:widehat|hat|bar|tilde|mathbf|mathrm|text)\{([^{}]*)\}/g, '$1');
  // Named LaTeX symbols
  const repl = [
    [/\\rho\b/g, 'ρ'], [/\\alpha\b/g, 'α'], [/\\beta\b/g, 'β'], [/\\gamma\b/g, 'γ'],
    [/\\sigma\b/g, 'σ'], [/\\delta\b/g, 'δ'], [/\\lambda\b/g, 'λ'], [/\\mu\b/g, 'μ'],
    [/\\pi\b/g, 'π'], [/\\tau\b/g, 'τ'], [/\\theta\b/g, 'θ'], [/\\eta\b/g, 'η'],
    [/\\geq\b|\\ge\b/g, '≥'], [/\\leq\b|\\le\b/g, '≤'], [/\\neq\b|\\ne\b/g, '≠'],
    [/\\times\b/g, '×'], [/\\cdot\b/g, '·'], [/\\pm\b/g, '±'], [/\\approx\b/g, '≈'],
    [/\\sim\b/g, '~'], [/\\in\b/g, '∈'], [/\\infty\b/g, '∞'],
    [/\\rightarrow\b|\\to\b/g, '→'], [/\\leftarrow\b/g, '←'],
    [/\\%/g, '%'], [/\\,/g, ' '], [/\\;/g, ' '], [/\\quad/g, ' '],
  ];
  for (const [re, to] of repl) s = s.replace(re, to);
  // Common subscripts like R_t, R_0, R_{eff}, p_{blank}
  s = s.replace(/([A-Za-z])_\{([^{}]+)\}/g, '$1_$2');
  s = s.replace(/\bR_t\b/g, 'Rt');
  s = s.replace(/\bR_0\b/g, 'R0');
  s = s.replace(/\bR_eff\b/g, 'Reff');
  s = s.replace(/([A-Za-z])_([A-Za-z0-9]+)/g, '$1$2');
  // Clean remaining braces & backslashes
  s = s.replace(/[{}]/g, '');
  s = s.replace(/\\/g, '');
  // Clean italic single-letter stats like n=199, p=0.33, p > 0.15
  s = s.replace(/^([np])\s*([=<>≤≥])\s*(.+)$/, '*$1* $2 $3');
  return s.replace(/\s+/g, ' ').trim();
}

function sanitizeLatexText(text) {
  // Replace inline $...$ math (single-line) when interior looks like math (not currency)
  return text.replace(/\$([^$\n]+?)\$/g, (full, inner) => {
    const trimmed = inner.trim();
    // Skip if looks like currency span between two dollar prices
    if (/^\d[\d,.]*\s+(?:to|and|or|-)\s+/i.test(trimmed)) return full;
    const isMath =
      /\\[A-Za-z%]/.test(trimmed) ||
      /[_^=<>]/.test(trimmed) ||
      /^\d[\d,.\s]*\/\s*\d[\d,.\s]*$/.test(trimmed) ||
      /^[A-Za-z]$/.test(trimmed);
    if (!isMath) return full;
    return convertLatexInner(trimmed);
  });
}

function sanitizeMarkdownLatex(md) {
  // Preserve fenced code blocks and inline code spans untouched
  const parts = md.split(/(```[\s\S]*?```|`[^`\n]+`)/g);
  return parts
    .map((part, idx) => (idx % 2 === 1 ? part : sanitizeLatexText(part)))
    .join('');
}

function detectCutoff(sourceDir, reportText) {
  const metaCsv = path.join(sourceDir, 'outputs', 'run_metadata.csv');
  if (fs.existsSync(metaCsv)) {
    const lines = fs.readFileSync(metaCsv, 'utf8').trim().split(/\r?\n/);
    if (lines.length >= 2) {
      const cols = lines[0].split(',').map((c) => c.trim().replace(/^"|"$/g, ''));
      const vals = lines[1].split(',').map((v) => v.trim().replace(/^"|"$/g, ''));
      const idx = cols.indexOf('cutoff_date');
      if (idx >= 0 && vals[idx]) return vals[idx];
    }
  }
  const mIso = reportText.match(/\b(20\d{2}-\d{2}-\d{2})\b/);
  if (mIso) return mIso[1];
  const mLong = reportText.match(/\b(\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+20\d{2})\b/i);
  if (mLong) return mLong[1];
  return new Date().toISOString().slice(0, 10);
}

function upsertHubPage(wikiRoot, section, entry) {
  const hubPath = path.join(wikiRoot, `${section}.md`);
  const sectionDir = path.join(wikiRoot, section);
  const order = readOrder(sectionDir);

  const rowMap = new Map();
  let existingContent = null;
  if (fs.existsSync(hubPath)) {
    existingContent = fs.readFileSync(hubPath, 'utf8');
    const blockMatch = existingContent.match(/<!-- wiki-publisher:start -->([\s\S]*?)<!-- wiki-publisher:end -->/);
    if (blockMatch) {
      for (const line of blockMatch[1].split(/\r?\n/)) {
        const m = line.match(/^\|\s*\[([^\]]+)\]\(([^)]+)\)\s*\|(.*)$/);
        if (m) {
          const pageKey = path.basename(m[2], '.md');
          rowMap.set(pageKey, line.trim());
        }
      }
    }
  }

  const cleanSummary = (entry.summary || 'Published analytical report and data tables.').replace(/\|/g, '/').trim();
  const linkPath = `${section}/${entry.page}.md`;
  rowMap.set(
    entry.page,
    `| [${entry.title}](${linkPath}) | \`${entry.skill}\` | **${entry.status}** | ${entry.cutoff} | ${cleanSummary} |`
  );

  // Sort rows by .order then alphabetically
  const sortedKeys = [...rowMap.keys()].sort((a, b) => {
    const ia = order.indexOf(a);
    const ib = order.indexOf(b);
    const ra = ia >= 0 ? ia : order.length;
    const rb = ib >= 0 ? ib : order.length;
    return ra - rb || a.localeCompare(b);
  });
  const tableBlock = [
    '<!-- wiki-publisher:start -->',
    '| Page | Originating Skill | Status | Data Cut-Off | Summary |',
    '|---|---|---|---|---|',
    ...sortedKeys.map((k) => rowMap.get(k)),
    '<!-- wiki-publisher:end -->',
  ].join('\n');

  if (existingContent && /<!-- wiki-publisher:start -->[\s\S]*?<!-- wiki-publisher:end -->/.test(existingContent)) {
    const updated = existingContent.replace(
      /<!-- wiki-publisher:start -->[\s\S]*?<!-- wiki-publisher:end -->/,
      tableBlock
    );
    fs.writeFileSync(hubPath, updated, 'utf8');
  } else {
    const secTitle = titleOf(section);
    const hubMd = [
      `# ${secTitle}`,
      '',
      '> [!NOTE]',
      `> **Status:** Living section maintained by \`wiki-publisher\`. Last updated **${new Date().toISOString().slice(0, 10)}**. Re-running any analytical skill and publishing via \`wiki-publisher\` refreshes pages, figures, and aggregate tables in place.`,
      '',
      '[[_TOC_]]',
      '',
      '## Published Analyses',
      '',
      tableBlock,
      '',
      '## How Analytical Skills Populate This Section',
      '',
      'Analytical skills (`nowcasting`, `rt-estimation`, `forecasting`, `severity-estimation`, `intervention-effectiveness`, and other domain skills) remain standalone and repo-agnostic. The separate `wiki-publisher` skill handles wiki formatting, `.attachments/` routing, `.order` maintenance, PII gating, and 12-criterion link verification.',
      '',
      '::: mermaid',
      'flowchart LR',
      '  D["Processed Surveillance Data"] --> N["nowcasting"]',
      '  D --> R["rt-estimation"]',
      '  D --> F["forecasting"]',
      '  D --> S["severity-estimation"]',
      '  D --> I["intervention-effectiveness"]',
      '  N --> P["wiki-publisher skill"]',
      '  R --> P',
      '  F --> P',
      '  S --> P',
      '  I --> P',
      `  P --> W["Living Wiki (${secTitle} + .attachments/)"]`,
      '  P --> V["check_wiki.mjs (12/12 Gates)"]',
      ':::',
      '',
    ].join('\n');
    fs.writeFileSync(hubPath, hubMd, 'utf8');
  }
}

function updateHomeNonDestructive(wikiRoot, section, description) {
  const homePath = path.join(wikiRoot, 'Home.md');
  if (!fs.existsSync(homePath)) return;
  let txt = fs.readFileSync(homePath, 'utf8');
  if (txt.includes(`(${section}.md)`)) return; // Already linked — idempotent

  const secTitle = titleOf(section);
  // 1. Add row to ## Status table if present
  const statusRe = /(## Status[\s\S]*?\|---\|---\|---\|\r?\n(?:[^\n]*\|[^\n]*\r?\n)+)/;
  if (statusRe.test(txt)) {
    txt = txt.replace(
      statusRe,
      `$1| ${secTitle} (published skill outputs) | Done (auto-synced via \`wiki-publisher\`) | [${secTitle}](${section}.md) |\n`
    );
  }
  // 2. Add row to ## Map of the wiki table if present
  const mapRe = /(## Map of the wiki[\s\S]*?\|---\|---\|\r?\n(?:[^\n]*\|[^\n]*\r?\n)+)/;
  if (mapRe.test(txt)) {
    txt = txt.replace(
      mapRe,
      `$1| [${secTitle}](${section}.md) | ${description} |\n`
    );
  }
  fs.writeFileSync(homePath, txt, 'utf8');
}

function publishAnalysis(args) {
  const wikiRoot = args['wiki-root'] || 'Documentation';
  const section = (args.section || 'Analyses').replace(/^\/+|\/+$/g, '');
  const page = args.page;
  const sourceDir = args['source-dir'];
  const skill = args.skill || 'analytical-skill';
  const status = args.status || 'Completed';

  if (!page || !PAGE_NAME_RE.test(page)) {
    console.error(`Error: --page must be a hyphenated name (e.g., Outbreak-Forecast). Got: ${page}`);
    process.exit(1);
  }
  if (!sourceDir || !fs.existsSync(sourceDir)) {
    console.error(`Error: --source-dir does not exist: ${sourceDir}`);
    process.exit(1);
  }
  if (!fs.existsSync(path.join(wikiRoot, 'Home.md'))) {
    console.error(`Error: --wiki-root does not contain Home.md: ${wikiRoot}`);
    process.exit(1);
  }

  // Locate report markdown
  let reportPath = args.report;
  if (!reportPath) {
    const mdFiles = fs.readdirSync(sourceDir).filter((f) => f.endsWith('.md')).sort();
    if (mdFiles.length === 0) {
      console.error(`Error: No .md report found in ${sourceDir}; pass --report explicitly.`);
      process.exit(1);
    }
    reportPath = path.join(sourceDir, mdFiles[0]);
  }
  if (!fs.existsSync(reportPath)) {
    console.error(`Error: Report file not found: ${reportPath}`);
    process.exit(1);
  }

  const figuresDir = args['figures-dir'] || path.join(sourceDir, 'figures');
  const outputsDir = args['outputs-dir'] || path.join(sourceDir, 'outputs');
  const slug = (args.slug || page.toLowerCase()).replace(/[^a-z0-9-]+/g, '-');

  const figFiles = fs.existsSync(figuresDir)
    ? fs.readdirSync(figuresDir)
        .filter((f) => ALLOWED_FIG_EXTS.has(path.extname(f).toLowerCase()))
        .sort()
        .map((f) => path.join(figuresDir, f))
    : [];
  const csvFiles = fs.existsSync(outputsDir)
    ? fs.readdirSync(outputsDir)
        .filter((f) => f.toLowerCase().endsWith('.csv'))
        .sort()
        .map((f) => path.join(outputsDir, f))
    : [];
  const auditCsv = path.join(sourceDir, 'modeling_audit_summary.csv');
  if (fs.existsSync(auditCsv)) csvFiles.push(auditCsv);

  // Hard PII pre-flight scan before any write
  piiPreflight(reportPath, csvFiles);

  // Copy attachments to <wikiRoot>/.attachments/<slug>/
  const attachDir = path.join(wikiRoot, '.attachments', slug);
  ensureDir(attachDir);
  const copiedFigs = [];
  const copiedCsvs = [];
  for (const fp of figFiles) {
    const bn = path.basename(fp);
    fs.copyFileSync(fp, path.join(attachDir, bn));
    copiedFigs.push(bn);
  }
  for (const cp of csvFiles) {
    const bn = path.basename(cp);
    fs.copyFileSync(cp, path.join(attachDir, bn));
    copiedCsvs.push(bn);
  }

  // Transform report markdown
  let md = fs.readFileSync(reportPath, 'utf8');
  const h1Match = md.match(/^#\s+(.+)$/m);
  const pageTitle = args.title || (h1Match ? h1Match[1].trim() : titleOf(page));
  const cutoff = args.cutoff || detectCutoff(sourceDir, md);
  const today = new Date().toISOString().slice(0, 10);

  // Remove original H1 and any pre-existing [[_TOC_]] so we emit a canonical header
  md = md.replace(/^#\s+.+\r?\n?/, '');
  md = md.replace(/^\[\[_TOC_\]\]\s*\r?\n?/gm, '');

  const depth = section ? section.split('/').length : 0;
  const relPrefix = '../'.repeat(depth);
  const attachRel = `${relPrefix}.attachments/${slug}`;

  // Rewrite figures/... and outputs/... markdown links
  md = md.replace(/\]\((?:\.\/)?figures\/([^)]+)\)/g, `](${attachRel}/$1)`);
  md = md.replace(/\]\((?:\.\/)?outputs\/([^)]+)\)/g, `](${attachRel}/$1)`);

  // Sanitize LaTeX -> Unicode outside code blocks/spans
  md = sanitizeMarkdownLatex(md).trim();

  // Helper to render CSV tables cleanly
  const parseCsvRows = (filePath) => {
    const rawLines = fs.readFileSync(filePath, 'utf8').trim().split(/\r?\n/);
    if (rawLines.length < 2) return null;
    const parseRow = (ln) => {
      const out = []; let cur = ''; let inQ = false;
      for (let i = 0; i < ln.length; i++) {
        const ch = ln[i];
        if (ch === '"') {
          if (inQ && ln[i + 1] === '"') { cur += '"'; i++; }
          else inQ = !inQ;
        } else if (ch === ',' && !inQ) { out.push(cur.trim()); cur = ''; }
        else cur += ch;
      }
      out.push(cur.trim());
      return out.map((v) => v.replace(/\|/g, '/'));
    };
    return { hdr: parseRow(rawLines[0]), rows: rawLines.slice(1).map(parseRow) };
  };
  const renderTable = (parsed, keepCols) => {
    const idxs = keepCols.map((k) => parsed.hdr.indexOf(k)).filter((i) => i >= 0);
    if (idxs.length === 0) return [];
    return [
      '| ' + idxs.map((i) => parsed.hdr[i]).join(' | ') + ' |',
      '|' + idxs.map(() => '---').join('|') + '|',
      ...parsed.rows.map((r) => '| ' + idxs.map((i) => r[i] ?? '').join(' | ') + ' |'),
    ];
  };

  // Auto-surface Benchmark, Modeling Choices & Integrity Audit sections whenever present
  const extraLines = [];
  const bmCsv = ['forecast_benchmarks.csv', 'nowcast_benchmarks.csv', 'severity_benchmarks.csv'].find((f) => copiedCsvs.includes(f));
  if (bmCsv && !md.includes(bmCsv)) {
    const parsed = parseCsvRows(path.join(attachDir, bmCsv));
    if (parsed) {
      extraLines.push('---', '', '## Probabilistic & Naive Baseline Benchmarks', '', `Source: [${bmCsv}](${attachRel}/${bmCsv})`, '');
      const keep = bmCsv === 'forecast_benchmarks.csv'
        ? ['horizon_days', 'model', 'wis', 'rel_wis_vs_persistence', 'crps', 'mae', 'mape_pct', 'cov95_pct']
        : bmCsv === 'nowcast_benchmarks.csv'
        ? ['eval_cutoff', 'model', 'wis', 'rel_wis_vs_raw_onset', 'crps', 'mae', 'bias_pct', 'cov95_pct']
        : ['benchmark', 'unit', 'calibrated_est', 'naive_baseline', 'diff_cal_minus_naive', 'naive_rel_bias_pct'];
      extraLines.push(...renderTable(parsed, keep), '');
    }
  }
  if (copiedCsvs.includes('modeling_choices.csv') && !md.includes('modeling_choices.csv')) {
    const parsed = parseCsvRows(path.join(attachDir, 'modeling_choices.csv'));
    if (parsed) {
      extraLines.push('---', '', '## Data Capabilities & Modeling Choices', '');
      if (copiedCsvs.includes('data_capabilities.csv')) {
        const cap = parseCsvRows(path.join(attachDir, 'data_capabilities.csv'));
        if (cap && cap.rows.length > 0) {
          const getC = (k) => { const i = cap.hdr.indexOf(k); return i >= 0 ? cap.rows[0][i] : ''; };
          extraLines.push(`> [!TIP]\n> **Selected Model Tier:** ${getC('model_tier_selected')} · **Regions:** ${getC('n_regions')} · **Age data:** ${getC('has_age')} · **Source:** [data_capabilities.csv](${attachRel}/data_capabilities.csv)`, '');
        }
      }
      extraLines.push(`Source: [modeling_choices.csv](${attachRel}/modeling_choices.csv)`, '');
      extraLines.push(...renderTable(parsed, ['choice_id', 'category', 'decision', 'evidence_type', 'sensitivity_tested']), '');
    }
  }
  if (copiedCsvs.includes('rt_comparison.csv') && !md.includes('rt_comparison.csv')) {
    const parsed = parseCsvRows(path.join(attachDir, 'rt_comparison.csv'));
    if (parsed && parsed.rows.length > 0) {
      const idx = (k) => parsed.hdr.indexOf(k);
      const obsRows = parsed.rows.filter((r) => r[idx('period')] === 'Observed');
      const numCol = (rows, col) => {
        const i = idx(col);
        if (i < 0) return [];
        return rows.map((r) => Number(r[i])).filter((v) => Number.isFinite(v) && v > 0);
      };
      const lastVal = (rows, col) => {
        const i = idx(col);
        if (i < 0) return 'N/A';
        for (let j = rows.length - 1; j >= 0; j--) {
          const v = Number(rows[j][i]);
          if (Number.isFinite(v) && v > 0) return v.toFixed(2);
        }
        return 'N/A';
      };
      const statsOf = (rows, medCol, loCol, hiCol) => {
        const vals = numCol(rows, medCol);
        if (vals.length === 0) return { last: 'N/A', range: 'N/A', mean: 'N/A', n: 0 };
        const last = lastVal(rows, medCol);
        const lo = lastVal(rows, loCol);
        const hi = lastVal(rows, hiCol);
        const mean = (vals.reduce((a, b) => a + b, 0) / vals.length).toFixed(2);
        const pk = Math.max(...vals).toFixed(2);
        return { last: `${last} [${lo}-${hi}]`, peak: pk, mean, n: vals.length };
      };
      const pSt = statsOf(obsRows, 'primary_rt_med', 'primary_rt_lo95', 'primary_rt_hi95');
      const eSt = statsOf(obsRows, 'epinow2_rt_med', 'epinow2_rt_lo95', 'epinow2_rt_hi95');
      const cSt = statsOf(obsRows, 'cori_rt_med', 'cori_rt_lo95', 'cori_rt_hi95');
      const en2Bk = idx('epinow2_backend') >= 0 && obsRows.length > 0 ? obsRows[0][idx('epinow2_backend')] : 'EpiNow2 GP-Renewal';
      const coriBk = idx('cori_backend') >= 0 && obsRows.length > 0 ? obsRows[0][idx('cori_backend')] : 'Cori 7d';
      extraLines.push(
        '---', '', '## Rt Method Cross-Check (Primary vs EpiNow2 vs Cori)', '',
        `Source: [rt_comparison.csv](${attachRel}/rt_comparison.csv)`, '',
        '| Rt Method | Backend / Implementation | Cut-Off Rt [95% CrI] | Peak Observed Rt | Mean Observed Rt | Observed Days |',
        '|---|---|---|---:|---:|---:|',
        `| Primary Model Rt | Mechanistic NGM / Renewal | ${pSt.last} | ${pSt.peak} | ${pSt.mean} | ${pSt.n} |`,
        `| EpiNow2 GP-Renewal | ${en2Bk} | ${eSt.last} | ${eSt.peak} | ${eSt.mean} | ${eSt.n} |`,
        `| Cori (2013) 7d Sliding-Window | ${coriBk} | ${cSt.last} | ${cSt.peak} | ${cSt.mean} | ${cSt.n} |`,
        ''
      );
    }
  }
  if (copiedCsvs.includes('modeling_assumptions.csv') && !md.includes('modeling_assumptions.csv')) {
    const parsed = parseCsvRows(path.join(attachDir, 'modeling_assumptions.csv'));
    if (parsed && parsed.rows.length > 0) {
      const stIdx = parsed.hdr.indexOf('status');
      const nRev = stIdx >= 0 ? parsed.rows.filter((r) => /Requires-Human-Review/i.test(r[stIdx] || '')).length : 0;
      extraLines.push(
        '---', '', '## Modeling Assumptions Register', '',
        `> [!IMPORTANT]\n> **${parsed.rows.length} explicit modeling assumptions logged** (${nRev} flagged \`Requires-Human-Review\`). Full machine-readable register: [modeling_assumptions.csv](${attachRel}/modeling_assumptions.csv)`,
        ''
      );
      const colsToShow = parsed.hdr.includes('origin') && parsed.hdr.includes('handling')
        ? ['assumption_id', 'domain', 'origin', 'assumption', 'value_or_spec', 'handling', 'status']
        : ['assumption_id', 'domain', 'assumption', 'value_or_spec', 'basis', 'status'];
      extraLines.push(...renderTable(parsed, colsToShow), '');
    }
  }
  if (copiedCsvs.includes('modeling_audit_summary.csv') && !md.includes('modeling_audit_summary.csv')) {
    const parsed = parseCsvRows(path.join(attachDir, 'modeling_audit_summary.csv'));
    if (parsed) {
      extraLines.push('---', '', '## Modeling Integrity Audit (12 Gates)', '', `Source: [modeling_audit_summary.csv](${attachRel}/modeling_audit_summary.csv)`, '');
      extraLines.push(...renderTable(parsed, ['gate', 'dimension', 'status', 'detail']), '');
    }
  }

  // Build attached data & figures index so zero attachments are orphaned
  const attachLines = ['## Attached Data & Figures', ''];
  if (copiedCsvs.length > 0) {
    attachLines.push('### Aggregate CSV Outputs', '');
    for (const c of copiedCsvs) {
      attachLines.push(`- [${c}](${attachRel}/${c})`);
    }
    attachLines.push('');
  }
  if (copiedFigs.length > 0) {
    attachLines.push('### Figures', '');
    for (const f of copiedFigs) {
      attachLines.push(`- [${f}](${attachRel}/${f})`);
    }
    attachLines.push('');
  }

  const finalMd = [
    `# ${pageTitle}`,
    '',
    '> [!NOTE]',
    `> **Status:** ${status} · **Data cut-off:** ${cutoff} · **Published to wiki:** ${today} · **Originating skill:** \`${skill}\` · **Parent hub:** [${titleOf(section)}](${relPrefix}${section}.md)`,
    '',
    '[[_TOC_]]',
    '',
    md,
    '',
    ...extraLines,
    '---',
    '',
    ...attachLines,
  ].join('\n');

  const sectionDir = path.join(wikiRoot, section);
  ensureDir(sectionDir);
  const targetPagePath = path.join(sectionDir, `${page}.md`);
  fs.writeFileSync(targetPagePath, finalMd, 'utf8');

  // Update .order files, parent hub, and Home.md
  upsertOrder(wikiRoot, section, { after: 'SitRep', before: 'Wiki-Guide' });
  upsertOrder(sectionDir, page);
  upsertHubPage(wikiRoot, section, {
    page,
    title: pageTitle,
    skill,
    status,
    cutoff,
    summary: args.summary || `Published outputs from ${skill} (${copiedFigs.length} figures, ${copiedCsvs.length} CSV tables).`,
  });
  updateHomeNonDestructive(
    wikiRoot,
    section,
    'Published outputs from analytical skills (forecasts, clinical severity, figures, and aggregate CSVs)'
  );

  console.log(`Published ${targetPagePath} (${copiedFigs.length} figures, ${copiedCsvs.length} CSVs -> ${attachDir})`);
}

function parseFrontmatter(skillMd) {
  const m = skillMd.match(/^---\r?\n([\s\S]*?)\r?\n---/);
  if (!m) return { name: '', description: '' };
  const lines = m[1].split(/\r?\n/);
  let name = '';
  let descLines = [];
  let inDesc = false;
  for (const line of lines) {
    if (/^name:\s*/.test(line)) {
      inDesc = false;
      name = line.replace(/^name:\s*/, '').trim().replace(/^["']|["']$/g, '');
    } else if (/^description:\s*/.test(line)) {
      inDesc = true;
      const rest = line.replace(/^description:\s*/, '').trim();
      if (rest && !/^[>|]-?$/.test(rest)) descLines.push(rest);
    } else if (inDesc) {
      if (/^\s+/.test(line)) descLines.push(line.trim());
      else inDesc = false;
    }
  }
  return { name, description: descLines.join(' ').replace(/^["']|["']$/g, '').trim() };
}

function listSubfiles(dir) {
  if (!fs.existsSync(dir)) return [];
  return fs.readdirSync(dir).filter((f) => !f.startsWith('.')).sort();
}

function syncSkills(args) {
  const wikiRoot = args['wiki-root'] || 'Documentation';
  const skillsDir = args['skills-dir'] || path.join('.agents', 'skills');

  if (!fs.existsSync(path.join(wikiRoot, 'Home.md'))) {
    console.error(`Error: --wiki-root does not contain Home.md: ${wikiRoot}`);
    process.exit(1);
  }
  if (!fs.existsSync(skillsDir)) {
    console.error(`Error: --skills-dir does not exist: ${skillsDir}`);
    process.exit(1);
  }

  const dirs = fs.readdirSync(skillsDir, { withFileTypes: true })
    .filter((d) => d.isDirectory() && !d.name.startsWith('.'))
    .map((d) => d.name)
    .sort();

  const harnessNames = new Set(['ai-hackathon-testing', 'skill-template']);
  const projectSkills = [];
  const harnessSkills = [];

  for (const d of dirs) {
    const smPath = path.join(skillsDir, d, 'SKILL.md');
    if (!fs.existsSync(smPath)) continue;
    const fm = parseFrontmatter(fs.readFileSync(smPath, 'utf8'));
    const scripts = listSubfiles(path.join(skillsDir, d, 'scripts'));
    const refs = listSubfiles(path.join(skillsDir, d, 'references'));
    const assets = listSubfiles(path.join(skillsDir, d, 'assets'));
    const rec = {
      folder: d,
      name: fm.name || d,
      description: fm.description.replace(/\|/g, '/'),
      scripts,
      refs,
      assets,
    };
    if (harnessNames.has(d)) harnessSkills.push(rec);
    else projectSkills.push(rec);
  }

  // Check if Analyses pages exist for cross-linking
  const analysisLinks = [];
  const analysesDir = path.join(wikiRoot, 'Analyses');
  if (fs.existsSync(analysesDir)) {
    for (const f of fs.readdirSync(analysesDir).filter((x) => x.endsWith('.md')).sort()) {
      const p = f.slice(0, -3);
      analysisLinks.push(`- [${titleOf(p)}](../Analyses/${f})`);
    }
  }

  const today = new Date().toISOString().slice(0, 10);
  const fmtList = (arr) => (arr.length ? arr.map((x) => `\`${x}\``).join(', ') : '—');
  const skillRow = (s) => {
    const shortDesc = s.description.length > 180 ? s.description.slice(0, 177) + '...' : s.description;
    const label = s.name && s.name !== s.folder ? `\`${s.folder}\` (YAML: \`${s.name}\`)` : `\`${s.folder}\``;
    return `| ${label} | ${shortDesc} | ${fmtList(s.scripts)} | ${fmtList([...s.refs, ...s.assets])} |`;
  };

  const md = [
    '# Available Skills',
    '',
    '> [!NOTE]',
    `> **Status:** Live inventory auto-synced from \`${skillsDir}/\` on **${today}** by \`wiki-publisher\`.`,
    '',
    '[[_TOC_]]',
    '',
    '## Two-Layer Skill Architecture',
    '',
    'Analytical skills stay standalone and repo-agnostic (each with its own 12-criterion verification gate). The `modeling-audit` meta-skill certifies integrity (`M1–M12`), and the separate `wiki-publisher` skill publishes and formally registers all analytical outputs, assumptions registers, and skills into this living wiki.',
    '',
    '::: mermaid',
    'flowchart LR',
    '  subgraph Analytical["Canonical Domain 3 & QA Skills Layer"]',
    '    N["nowcasting<br/>(12/12 criteria)"]',
    '    RT["rt-estimation<br/>(single source of Rt)"]',
    '    F["forecasting<br/>(12/12 criteria)"]',
    '    S["severity-estimation<br/>(12/12 criteria)"]',
    '    IE["intervention-effectiveness<br/>(Track A VE + Track B NPIs)"]',
    '    M["modeling-audit (M1-M12)<br/>+ human-review-report"]',
    '  end',
    '  subgraph Publishing["Wiki Publishing & Registration Layer"]',
    '    W["wiki-publisher<br/>(publish_to_wiki.mjs + check_wiki.mjs)"]',
    '  end',
    '  subgraph Wiki["Living Wiki (Documentation/)"]',
    '    A["Analyses/ + .attachments/"]',
    '    C["Skill/Available-Skills.md"]',
    '    R["_tools/wiki_registry.json"]',
    '  end',
    '  N --> RT',
    '  RT --> IE',
    '  N --> F',
    '  RT --> F',
    '  S --> F',
    '  IE --> F',
    '  F --> M',
    '  S --> M',
    '  IE --> M',
    '  M --> W',
    '  W --> A',
    '  W --> C',
    '  W --> R',
    ':::',
    '',
    '## Project Analytical & Publishing Skills',
    '',
    '| Skill | Purpose | Bundled Scripts | References & Templates |',
    '|---|---|---|---|',
    ...projectSkills.map(skillRow),
    '',
    ...(analysisLinks.length
      ? ['## Published Wiki Outputs', '', ...analysisLinks, '']
      : []),
    '## Provided Harness & Template Skills',
    '',
    '| Skill | Purpose | Bundled Scripts | References & Templates |',
    '|---|---|---|---|',
    ...harnessSkills.map(skillRow),
    '',
    '## Publishing & Registering Any New Skill Output in the Wiki',
    '',
    'After any analytical skill finishes and passes its verification script (and `modeling-audit`), publish and formally register everything via `wiki-publisher`:',
    '',
    '```bash',
    'node .agents/skills/wiki-publisher/scripts/publish_to_wiki.mjs \\',
    '  --mode analysis \\',
    '  --wiki-root Documentation \\',
    '  --section Analyses \\',
    '  --page My-New-Analysis \\',
    '  --source-dir outputs/my_analysis \\',
    '  --skill my-skill-name',
    '',
    'node .agents/skills/wiki-publisher/scripts/publish_to_wiki.mjs \\',
    '  --mode register \\',
    '  --wiki-root Documentation \\',
    '  --skills-dir .agents/skills',
    '',
    'node .agents/skills/wiki-publisher/scripts/check_wiki.mjs \\',
    '  --wiki-root Documentation \\',
    '  --managed-sections Analyses \\',
    '  --skills-dir .agents/skills',
    '```',
    '',
  ].join('\n');

  const skillSectionDir = path.join(wikiRoot, 'Skill');
  ensureDir(skillSectionDir);
  const outPath = path.join(skillSectionDir, 'Available-Skills.md');
  fs.writeFileSync(outPath, md, 'utf8');

  // Update Skill/.order and Skill.md non-destructively
  upsertOrder(skillSectionDir, 'Available-Skills');
  const skillHubPath = path.join(wikiRoot, 'Skill.md');
  if (fs.existsSync(skillHubPath)) {
    let txt = fs.readFileSync(skillHubPath, 'utf8');
    if (!txt.includes('Skill/Available-Skills.md')) {
      const tblRe = /(\| Page \| Use it for \|\r?\n\|---\|---\|\r?\n(?:[^\n]*\|[^\n]*\r?\n)+)/;
      if (tblRe.test(txt)) {
        txt = txt.replace(
          tblRe,
          '$1| [Available Skills](Skill/Available-Skills.md) | Live inventory of implemented analytical & wiki-publishing skills and how they compose |\n'
        );
        fs.writeFileSync(skillHubPath, txt, 'utf8');
      }
    }
  }

  console.log(`Synced ${projectSkills.length} project skills + ${harnessSkills.length} harness skills -> ${outPath}`);
  return { projectSkills, harnessSkills };
}

function registerWiki(args) {
  const wikiRoot = args['wiki-root'] || 'Documentation';
  const skillsDir = args['skills-dir'] || path.join('.agents', 'skills');
  const sectionsArg = args['managed-sections'] || 'Analyses';
  const sections = sectionsArg.split(',').map((s) => s.trim()).filter(Boolean);

  const { projectSkills, harnessSkills } = syncSkills(args);
  const today = new Date().toISOString().slice(0, 10);
  const registeredSections = {};
  let totalPages = 0;

  for (const sec of sections) {
    const secDir = path.join(wikiRoot, sec);
    if (!fs.existsSync(secDir)) continue;
    upsertOrder(wikiRoot, sec, { after: 'SitRep', before: 'Wiki-Guide' });
    updateHomeNonDestructive(
      wikiRoot,
      sec,
      'Published outputs from analytical skills (forecasts, clinical severity, assumptions register, integrity audit, figures, and aggregate CSVs)'
    );

    const mdFiles = fs.readdirSync(secDir).filter((f) => f.endsWith('.md')).sort();
    for (const f of mdFiles) {
      upsertOrder(secDir, f.slice(0, -3));
    }
    const order = readOrder(secDir);
    const pageList = mdFiles
      .map((f) => {
        const page = f.slice(0, -3);
        const full = path.join(secDir, f);
        const txt = fs.readFileSync(full, 'utf8');
        const h1 = (txt.match(/^#\s+(.+)$/m) || [])[1]?.trim() || titleOf(page);
        const slug = page.toLowerCase();
        const attDir = path.join(wikiRoot, '.attachments', slug);
        const attFiles = fs.existsSync(attDir) ? fs.readdirSync(attDir).sort() : [];
        return {
          page,
          title: h1,
          file: `${sec}/${f}`,
          order_index: order.indexOf(page),
          attachments_slug: attFiles.length > 0 ? slug : null,
          figures: attFiles.filter((x) => ALLOWED_FIG_EXTS.has(path.extname(x).toLowerCase())),
          csvs: attFiles.filter((x) => x.toLowerCase().endsWith('.csv')),
        };
      })
      .sort((a, b) => a.order_index - b.order_index || a.page.localeCompare(b.page));

    registeredSections[sec] = pageList;
    totalPages += pageList.length;
  }

  const toolsDir = path.join(wikiRoot, '_tools');
  ensureDir(toolsDir);
  const registryPath = path.join(toolsDir, 'wiki_registry.json');
  const registry = {
    generated_at: today,
    wiki_root: wikiRoot,
    skills: [
      ...projectSkills.map((s) => ({ ...s, kind: 'project' })),
      ...harnessSkills.map((s) => ({ ...s, kind: 'harness' })),
    ],
    sections: registeredSections,
  };
  fs.writeFileSync(registryPath, JSON.stringify(registry, null, 2) + '\n', 'utf8');
  console.log(`Registered ${projectSkills.length} project skills, ${harnessSkills.length} harness skills, and ${totalPages} wiki pages -> ${registryPath}`);
}

const args = parseArgs(process.argv.slice(2));
const mode = args.mode || 'analysis';
if (mode === 'analysis') {
  publishAnalysis(args);
} else if (mode === 'sync-skills') {
  syncSkills(args);
} else if (mode === 'register') {
  registerWiki(args);
} else {
  console.error(`Unknown --mode "${mode}". Use "analysis", "sync-skills", or "register".`);
  process.exit(1);
}
