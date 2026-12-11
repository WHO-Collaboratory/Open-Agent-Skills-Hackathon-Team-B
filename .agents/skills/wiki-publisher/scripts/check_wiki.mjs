#!/usr/bin/env node
// ==============================================================================
// Automated 12-Criterion Verification Script for Skill: wiki-publisher
// Maps 1-to-1 to Success Criteria W1-W12 in SKILL.md. Exits 0 iff 12/12 PASS.
// ==============================================================================

import fs from 'node:fs';
import path from 'node:path';

const SKIP_DIRS = new Set(['node_modules', '.git', '.attachments']);
const isSkipped = (name) => SKIP_DIRS.has(name) || name.startsWith('_') || name.startsWith('.');
const isPageFile = (name) => name.toLowerCase().endsWith('.md') && name.toLowerCase() !== 'readme.md';
const PAGE_NAME_RE = /^[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*\.md$/;
const ATTACH_EXT_RE = /\.(png|jpe?g|gif|svg|webp|pdf|csv)$/i;
const IMG_EXT_RE = /\.(png|jpe?g|gif|svg|webp)$/i;
const FORBIDDEN_PII_COLS = new Set([
  'case_name', 'contact_name', 'named_by', 'from', 'to', 'id', 'patient_name', 'full_name',
]);
const MERMAID_KEYWORDS = /^(flowchart|graph|sequenceDiagram|stateDiagram|classDiagram|erDiagram|xychart-beta|gantt|pie|mindmap|timeline)\b/;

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

function stripCode(md) {
  return md
    .replace(/```[\s\S]*?```/g, '')
    .replace(/`[^`\n]+`/g, '');
}

function resolveViewer(href, fromPage) {
  const parts = href.startsWith('/') ? [] : fromPage.split('/').slice(0, -1);
  for (const seg of href.split('/')) {
    if (!seg || seg === '.') continue;
    if (seg === '..') parts.pop();
    else parts.push(seg);
  }
  return parts.join('/');
}

function walkPages(root, dir = root, prefix = '') {
  const out = [];
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    if (e.isFile() && isPageFile(e.name)) {
      out.push({ page: `${prefix}${e.name.slice(0, -3)}`, file: path.join(dir, e.name), name: e.name });
    } else if (e.isDirectory() && !isSkipped(e.name)) {
      out.push(...walkPages(root, path.join(dir, e.name), `${prefix}${e.name}/`));
    }
  }
  return out;
}

function walkDirs(root, dir = root, prefix = '') {
  const out = [{ dir, prefix }];
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    if (e.isDirectory() && !isSkipped(e.name)) {
      out.push(...walkDirs(root, path.join(dir, e.name), `${prefix}${e.name}/`));
    }
  }
  return out;
}

function walkFiles(dir) {
  if (!fs.existsSync(dir)) return [];
  const out = [];
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    if (e.name.startsWith('.')) continue;
    const full = path.join(dir, e.name);
    if (e.isDirectory()) out.push(...walkFiles(full));
    else out.push(full);
  }
  return out;
}

function readOrder(dir) {
  const p = path.join(dir, '.order');
  if (!fs.existsSync(p)) return null;
  return fs.readFileSync(p, 'utf8').split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
}

function buildTree(root, dir = root, prefix = '') {
  const entries = fs.readdirSync(dir, { withFileTypes: true });
  const pages = new Map();
  for (const e of entries) {
    if (e.isFile() && isPageFile(e.name)) {
      const name = e.name.slice(0, -3);
      pages.set(name, { ...(pages.get(name) || {}), name, hasPage: true });
    } else if (e.isDirectory() && !isSkipped(e.name)) {
      pages.set(e.name, { ...(pages.get(e.name) || {}), name: e.name, hasDir: true });
    }
  }
  const order = readOrder(dir) || [];
  const rank = (n) => { const i = order.indexOf(n); return i >= 0 ? i : order.length; };
  const sorted = [...pages.values()].sort((a, b) => rank(a.name) - rank(b.name) || a.name.localeCompare(b.name));
  const out = [];
  for (const p of sorted) {
    const children = p.hasDir ? buildTree(root, path.join(dir, p.name), `${prefix}${p.name}/`) : [];
    if (!p.hasPage && children.length === 0) continue;
    out.push({ path: p.hasPage ? `${prefix}${p.name}` : null, children });
  }
  return out;
}

const args = parseArgs(process.argv.slice(2));
const wikiRoot = path.resolve(args['wiki-root'] || 'Documentation');
const managedSections = (args['managed-sections'] || 'Analyses').split(',').map((s) => s.trim()).filter(Boolean);
const skillsDir = args['skills-dir'] ? path.resolve(args['skills-dir']) : null;
const piiWordlistPath = args['pii-wordlist'] ? path.resolve(args['pii-wordlist']) : null;

const checks = [];
const add = (id, name, ok, detail) => checks.push({ id, name, ok: Boolean(ok), detail });

if (!fs.existsSync(wikiRoot)) {
  console.error(`Wiki root not found: ${wikiRoot}`);
  process.exit(1);
}

const allPages = walkPages(wikiRoot);
const knownPages = new Set(allPages.map((p) => p.page));
const allDirs = walkDirs(wikiRoot);

// W1: Structure & hyphenated naming
{
  const hasHome = fs.existsSync(path.join(wikiRoot, 'Home.md'));
  const hasOrder = fs.existsSync(path.join(wikiRoot, '.order'));
  const badNames = allPages.filter((p) => !PAGE_NAME_RE.test(p.name)).map((p) => p.page);
  const missingParents = [];
  for (const d of allDirs) {
    if (!d.prefix) continue;
    const parentName = d.prefix.replace(/\/$/, '');
    const hasSubpages = fs.readdirSync(d.dir).some((f) => isPageFile(f));
    if (hasSubpages && !knownPages.has(parentName)) missingParents.push(parentName);
  }
  const ok = hasHome && hasOrder && badNames.length === 0 && missingParents.length === 0;
  add('W1', 'Structure & hyphenated naming', ok,
    ok ? `${allPages.length} pages; Home.md & .order present; 0 naming/parent issues`
      : `home=${hasHome}, order=${hasOrder}, badNames=[${badNames.join(',')}], missingParents=[${missingParents.join(',')}]`);
}

// W2: .order integrity
{
  const issues = [];
  for (const d of allDirs) {
    const entries = readOrder(d.dir);
    if (entries === null) {
      issues.push(`missing .order in ${d.prefix || '/'}`);
      continue;
    }
    const seen = new Set();
    for (const item of entries) {
      if (seen.has(item)) issues.push(`duplicate "${item}" in ${d.prefix || '/'}.order`);
      seen.add(item);
      const mdExists = fs.existsSync(path.join(d.dir, `${item}.md`));
      const dirExists = fs.existsSync(path.join(d.dir, item)) && fs.statSync(path.join(d.dir, item)).isDirectory();
      if (!mdExists && !dirExists) issues.push(`ghost entry "${item}" in ${d.prefix || '/'}.order`);
    }
  }
  add('W2', '.order integrity', issues.length === 0,
    issues.length === 0 ? `${allDirs.length} .order files valid; 0 duplicates; 0 ghost entries` : issues.slice(0, 4).join('; '));
}

// W3 & W4: Internal markdown links & attachment links
const referencedAttachments = new Set();
{
  const brokenMd = [];
  const brokenAttach = [];
  let mdLinks = 0;
  let attachLinks = 0;

  for (const p of allPages) {
    const clean = stripCode(fs.readFileSync(p.file, 'utf8'));
    for (const m of clean.matchAll(/!?\[[^\]]*\]\(([^)]+)\)/g)) {
      const rawHref = m[1].trim().split(/\s+/)[0];
      if (!rawHref || /^(https?:|mailto:|tel:|#)/i.test(rawHref)) continue;
      const target = decodeURIComponent(rawHref.split('#')[0]);
      if (!target) continue;

      if (ATTACH_EXT_RE.test(target)) {
        attachLinks++;
        const rel = resolveViewer(target, p.page);
        const full = path.resolve(wikiRoot, rel);
        if (!full.startsWith(wikiRoot + path.sep) || !fs.existsSync(full)) {
          brokenAttach.push(`${p.page} -> ${rawHref}`);
        } else {
          const sz = fs.statSync(full).size;
          const minSz = IMG_EXT_RE.test(target) ? 20000 : 20;
          if (sz < minSz) brokenAttach.push(`${p.page} -> ${rawHref} (too small: ${sz}B)`);
          referencedAttachments.add(full);
        }
      } else {
        mdLinks++;
        const dest = resolveViewer(target.replace(/\.md$/i, ''), p.page);
        if (!knownPages.has(dest)) {
          brokenMd.push(`${p.page} -> ${rawHref} (resolved: ${dest})`);
        }
      }
    }
  }
  add('W3', 'Zero broken internal links', brokenMd.length === 0,
    brokenMd.length === 0 ? `${mdLinks} internal links verified across ${allPages.length} pages` : brokenMd.slice(0, 4).join('; '));
  add('W4', 'Zero broken attachments & valid figs', brokenAttach.length === 0,
    brokenAttach.length === 0 ? `${attachLinks} attachment links verified; all non-empty` : brokenAttach.slice(0, 4).join('; '));
}

// W5: Zero orphaned attachments
{
  const attachRoot = path.join(wikiRoot, '.attachments');
  const diskFiles = walkFiles(attachRoot);
  const orphans = diskFiles.filter((f) => !referencedAttachments.has(f)).map((f) => path.relative(wikiRoot, f));
  add('W5', 'Zero orphaned attachments', orphans.length === 0,
    orphans.length === 0 ? `${diskFiles.length} attachment files all referenced` : `orphans: ${orphans.slice(0, 4).join(', ')}`);
}

// Managed pages list for W6, W7, W8
const managedPages = allPages.filter((p) =>
  managedSections.some((sec) => p.page === sec || p.page.startsWith(`${sec}/`)) ||
  p.page === 'Skill/Available-Skills'
);
const managedSubpages = allPages.filter((p) =>
  managedSections.some((sec) => p.page.startsWith(`${sec}/`))
);

// W6: Zero raw LaTeX leaks in managed sections
{
  const leaks = [];
  for (const p of managedPages) {
    const clean = stripCode(fs.readFileSync(p.file, 'utf8'));
    for (const m of clean.matchAll(/\$([^$\n]+?)\$/g)) {
      const inner = m[1].trim();
      if (/\\[A-Za-z%]/.test(inner) || /[_^=<>]/.test(inner) || /^[A-Za-z]$/.test(inner)) {
        leaks.push(`${p.page}: "$${inner.slice(0, 30)}$"`);
      }
    }
  }
  add('W6', 'Zero raw LaTeX leaks', leaks.length === 0,
    leaks.length === 0 ? `${managedPages.length} managed pages clean (viewer-safe Unicode)` : leaks.slice(0, 4).join('; '));
}

// W7: Zero PII leakage
{
  const hits = [];
  const attachFiles = walkFiles(path.join(wikiRoot, '.attachments'));
  for (const f of attachFiles) {
    if (f.toLowerCase().endsWith('.csv')) {
      const firstLine = fs.readFileSync(f, 'utf8').split(/\r?\n/, 1)[0] || '';
      const cols = firstLine.split(',').map((c) => c.trim().replace(/^"|"$/g, '').toLowerCase());
      for (const c of cols) {
        if (FORBIDDEN_PII_COLS.has(c)) hits.push(`csv:${path.basename(f)} col=${c}`);
      }
    }
  }
  for (const p of managedPages) {
    const txt = fs.readFileSync(p.file, 'utf8');
    if (/\b(case_name|contact_name|named_by)\b/.test(txt)) hits.push(`md:${p.page} pii-col-name`);
  }
  let wordlistChecked = 0;
  if (piiWordlistPath && fs.existsSync(piiWordlistPath)) {
    const tokens = fs.readFileSync(piiWordlistPath, 'utf8')
      .split(/\r?\n/)
      .map((s) => s.trim())
      .filter((s) => s.length >= 4);
    wordlistChecked = tokens.length;
    const scanFiles = [
      ...managedPages.map((p) => p.file),
      ...attachFiles.filter((f) => f.toLowerCase().endsWith('.csv')),
    ];
    for (const f of scanFiles) {
      const body = fs.readFileSync(f, 'utf8');
      for (const tok of tokens) {
        if (body.includes(tok)) {
          hits.push(`token match in ${path.relative(wikiRoot, f)}`);
          break;
        }
      }
    }
  }
  add('W7', 'Zero personal data (PII guardrail)', hits.length === 0,
    hits.length === 0
      ? `0 PII hits across ${attachFiles.length} attachments & ${managedPages.length} managed pages${wordlistChecked ? ` (${wordlistChecked} live tokens scanned)` : ''}`
      : hits.slice(0, 4).join('; '));
}

// W8: Metadata, TOC & living-wiki hygiene on published analysis sub-pages
{
  const issues = [];
  if (managedSubpages.length === 0) {
    issues.push(`no sub-pages found under [${managedSections.join(',')}]`);
  }
  for (const p of managedSubpages) {
    const txt = fs.readFileSync(p.file, 'utf8');
    if (!/^#\s+.+/m.test(txt)) issues.push(`${p.page}: missing H1`);
    if (!/^\[\[_TOC_\]\]\s*$/m.test(txt)) issues.push(`${p.page}: missing [[_TOC_]]`);
    if (!/^>\s*\[!(NOTE|IMPORTANT|WARNING)\]/m.test(txt)) issues.push(`${p.page}: missing callout`);
    if (!/\b20\d{2}-\d{2}-\d{2}\b|\b\d{1,2}\s+[A-Z][a-z]+\s+20\d{2}\b/.test(txt)) issues.push(`${p.page}: missing date`);
    if (!txt.includes('.attachments/')) issues.push(`${p.page}: missing .attachments/ link`);
  }
  add('W8', 'Metadata, TOC & wiki hygiene', issues.length === 0,
    issues.length === 0 ? `${managedSubpages.length} analysis pages have H1, [[_TOC_]], callout, date & attachments` : issues.slice(0, 4).join('; '));
}

// W9: Hub & navigation reachability
{
  const issues = [];
  const homeTxt = fs.existsSync(path.join(wikiRoot, 'Home.md'))
    ? fs.readFileSync(path.join(wikiRoot, 'Home.md'), 'utf8')
    : '';
  for (const sec of managedSections) {
    if (!homeTxt.includes(`(${sec}.md)`)) issues.push(`Home.md missing link to ${sec}.md`);
    const hubPath = path.join(wikiRoot, `${sec}.md`);
    const secDir = path.join(wikiRoot, sec);
    if (!fs.existsSync(hubPath)) {
      issues.push(`missing parent hub ${sec}.md`);
      continue;
    }
    const hubTxt = fs.readFileSync(hubPath, 'utf8');
    const secOrder = readOrder(secDir) || [];
    const subs = allPages.filter((p) => p.page.startsWith(`${sec}/`));
    for (const s of subs) {
      const bn = path.basename(s.page);
      if (!hubTxt.includes(`${s.page}.md`)) issues.push(`${sec}.md missing link to ${s.page}.md`);
      if (!secOrder.includes(bn)) issues.push(`${sec}/.order missing ${bn}`);
    }
  }
  add('W9', 'Hub & navigation reachability', issues.length === 0,
    issues.length === 0 ? `all ${managedSections.length} managed sections & ${managedSubpages.length} sub-pages linked & ordered` : issues.slice(0, 4).join('; '));
}

// W10: Viewer tree, Mermaid syntax & skills catalogue sync
{
  const issues = [];
  let treeCount = 0;
  try {
    const t = buildTree(wikiRoot);
    const countNodes = (nodes) => nodes.reduce((acc, n) => acc + (n.path ? 1 : 0) + countNodes(n.children), 0);
    treeCount = countNodes(t);
    if (treeCount !== allPages.length) issues.push(`tree=${treeCount} vs pages=${allPages.length}`);
  } catch (e) {
    issues.push(`buildTree failed: ${e.message}`);
  }
  // Mermaid syntax check across all pages
  let mermaidBlocks = 0;
  for (const p of allPages) {
    const txt = fs.readFileSync(p.file, 'utf8');
    const opens = (txt.match(/^:::[ \t]*mermaid[ \t]*$/gm) || []).length;
    const blocks = [...txt.matchAll(/^:::[ \t]*mermaid[ \t]*\r?\n([\s\S]*?)\r?\n:::[ \t]*$/gm)];
    if (opens !== blocks.length) issues.push(`${p.page}: unclosed ::: mermaid block`);
    for (const b of blocks) {
      mermaidBlocks++;
      const firstLine = b[1].trim().split(/\r?\n/, 1)[0]?.trim() || '';
      if (!MERMAID_KEYWORDS.test(firstLine)) issues.push(`${p.page}: invalid mermaid header "${firstLine}"`);
    }
  }
  // Skill sync check
  let skillsChecked = 0;
  const availSkillsPath = path.join(wikiRoot, 'Skill', 'Available-Skills.md');
  if (skillsDir && fs.existsSync(skillsDir) && fs.existsSync(availSkillsPath)) {
    const availTxt = fs.readFileSync(availSkillsPath, 'utf8');
    const skillDirs = fs.readdirSync(skillsDir, { withFileTypes: true })
      .filter((d) => d.isDirectory() && !d.name.startsWith('.') && fs.existsSync(path.join(skillsDir, d.name, 'SKILL.md')))
      .map((d) => d.name);
    skillsChecked = skillDirs.length;
    for (const sd of skillDirs) {
      if (!availTxt.includes(`\`${sd}\``)) issues.push(`Available-Skills.md missing skill "${sd}"`);
    }
  }
  // Machine-readable registry check (if present)
  let registryStatus = '';
  const regPath = path.join(wikiRoot, '_tools', 'wiki_registry.json');
  if (fs.existsSync(regPath)) {
    try {
      const reg = JSON.parse(fs.readFileSync(regPath, 'utf8'));
      const regSkillNames = new Set((reg.skills || []).map((s) => s.folder || s.name));
      if (skillsDir && fs.existsSync(skillsDir)) {
        const diskSkills = fs.readdirSync(skillsDir, { withFileTypes: true })
          .filter((d) => d.isDirectory() && !d.name.startsWith('.') && fs.existsSync(path.join(skillsDir, d.name, 'SKILL.md')))
          .map((d) => d.name);
        for (const ds of diskSkills) {
          if (!regSkillNames.has(ds)) issues.push(`wiki_registry.json missing skill "${ds}"`);
        }
      }
      for (const [sec, pages] of Object.entries(reg.sections || {})) {
        for (const pg of pages) {
          if (!fs.existsSync(path.join(wikiRoot, pg.file))) {
            issues.push(`wiki_registry.json ghost page "${pg.file}"`);
          }
        }
      }
      registryStatus = '; registry_ok=true';
    } catch (e) {
      issues.push(`wiki_registry.json invalid JSON: ${e.message}`);
    }
  }
  add('W10', 'Viewer tree, Mermaid & skill sync', issues.length === 0,
    issues.length === 0
      ? `tree=${treeCount} pages; ${mermaidBlocks} Mermaid blocks valid${skillsChecked ? `; ${skillsChecked}/${skillsChecked} skills synced` : ''}${registryStatus}`
      : issues.slice(0, 4).join('; '));
}

// W11: Content fidelity (zero unresolved placeholders, TODO/TBD, or NaN/Inf in tables)
{
  const issues = [];
  for (const p of managedPages) {
    const clean = stripCode(fs.readFileSync(p.file, 'utf8'));
    if (/\{\{[^}]+\}\}/.test(clean)) issues.push(`${p.page}: unresolved {{...}} placeholder`);
    if (/\b(TODO|TBD)\b/.test(clean)) issues.push(`${p.page}: TODO/TBD marker`);
    for (const line of clean.split(/\r?\n/)) {
      if (line.trim().startsWith('|') && /\|\s*(NaN|Inf|-Inf)\s*\|/.test(line)) {
        issues.push(`${p.page}: NaN/Inf in markdown table`);
        break;
      }
    }
  }
  add('W11', 'Zero placeholders / NaN / Inf leaks', issues.length === 0,
    issues.length === 0 ? `${managedPages.length} managed pages free of placeholders, TODOs & NaN/Inf` : issues.slice(0, 4).join('; '));
}

// W12: Baseline/benchmark coverage & idempotency invariant
{
  const issues = [];
  for (const p of managedSubpages) {
    const txt = fs.readFileSync(p.file, 'utf8');
    if (!/\b(baseline|benchmark|naive)\b/i.test(txt)) {
      issues.push(`${p.page}: missing baseline/naive benchmark comparison`);
    }
    const h2s = [...txt.matchAll(/^##\s+(.+)$/gm)].map((m) => m[1].trim().toLowerCase());
    const dupH2 = h2s.filter((h, i) => h2s.indexOf(h) !== i);
    if (dupH2.length > 0) issues.push(`${p.page}: duplicate H2 "${dupH2[0]}"`);
  }
  add('W12', 'Benchmark coverage & idempotency', issues.length === 0,
    issues.length === 0 ? `${managedSubpages.length} analysis pages cover naive/baseline comparisons with 0 duplicate H2s` : issues.slice(0, 4).join('; '));
}

console.log(`\n=== WIKI-PUBLISHER VERIFICATION (${checks.length} CRITERIA) ===`);
let passed = 0;
for (const c of checks) {
  if (c.ok) passed++;
  console.log(`[${c.ok ? 'PASS' : 'FAIL'}] ${c.id.padEnd(3)} ${c.name.padEnd(36)} | ${c.detail}`);
}
console.log(`TOTAL: ${passed} / ${checks.length} PASSED`);
process.exit(passed === checks.length ? 0 : 1);
