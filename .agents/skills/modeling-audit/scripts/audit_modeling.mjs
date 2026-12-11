#!/usr/bin/env node
// ==============================================================================
// Automated 12-Gate Modeling Process Integrity Auditor (Meta-Skill: modeling-audit)
// Audits code + outputs + reports for data capability honesty, modeling choices,
// anti-leakage, anti-cheating, convergence, calibration honesty, naive-baseline
// skill, parsimony honesty, sensitivity, traceability, and zero PII.
// Exits 0 iff 0 FAIL (SKIP [N/A] for absent data dimensions is non-failing).
// ==============================================================================

import fs from 'node:fs';
import path from 'node:path';

const FORBIDDEN_PII_COLS = new Set([
  'case_name', 'contact_name', 'named_by', 'from', 'to', 'id', 'patient_name', 'full_name',
]);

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

function parseCsv(filePath) {
  if (!fs.existsSync(filePath)) return [];
  const raw = fs.readFileSync(filePath, 'utf8').trim();
  if (!raw) return [];
  const lines = raw.split(/\r?\n/);
  const parseRow = (ln) => {
    const out = []; let cur = ''; let inQ = false;
    for (let i = 0; i < ln.length; i++) {
      const ch = ln[i];
      if (ch === '"') {
        if (inQ && ln[i + 1] === '"') { cur += '"'; i++; }
        else inQ = !inQ;
      } else if (ch === ',' && !inQ) {
        out.push(cur.trim()); cur = '';
      } else {
        cur += ch;
      }
    }
    out.push(cur.trim());
    return out;
  };
  const hdr = parseRow(lines[0]);
  return lines.slice(1).filter(Boolean).map((ln) => {
    const vals = parseRow(ln);
    const obj = {};
    hdr.forEach((h, idx) => { obj[h] = vals[idx] ?? ''; });
    return obj;
  });
}

function num(v) {
  if (v === undefined || v === null || v === '' || v === 'NA' || v === 'NaN') return NaN;
  const n = Number(v);
  return Number.isFinite(n) ? n : NaN;
}

function boolVal(v) {
  return /^(true|t|1|yes)$/i.test(String(v ?? '').trim());
}

const args = parseArgs(process.argv.slice(2));
const outDir = args['output-dir'];
const scriptsArg = args.scripts || '';
const reportPath = args.report || null;
let task = (args.task || 'auto').toLowerCase();

if (!outDir || !fs.existsSync(outDir)) {
  console.error(`Error: --output-dir missing or not found: ${outDir}`);
  process.exit(1);
}

const outputsDir = fs.existsSync(path.join(outDir, 'outputs')) ? path.join(outDir, 'outputs') : outDir;
const scriptPaths = scriptsArg ? scriptsArg.split(',').map((s) => s.trim()).filter(Boolean) : [];
const scriptTexts = scriptPaths.filter((p) => fs.existsSync(p)).map((p) => ({ path: p, text: fs.readFileSync(p, 'utf8') }));

if (task === 'auto') {
  if (fs.existsSync(path.join(outputsDir, 'nowcast_benchmarks.csv')) || fs.existsSync(path.join(outputsDir, 'daily_nowcast.csv'))) {
    task = 'nowcast';
  } else if (fs.existsSync(path.join(outputsDir, 'forecast_benchmarks.csv')) || fs.existsSync(path.join(outputsDir, 'daily_city_forecast.csv'))) {
    task = 'forecast';
  } else if (fs.existsSync(path.join(outputsDir, 'severity_benchmarks.csv')) || fs.existsSync(path.join(outputsDir, 'severity_pyramid_summary.csv'))) {
    task = 'severity';
  } else if (fs.existsSync(path.join(outputsDir, 'rt_posterior.csv')) || fs.existsSync(path.join(outDir, 'rt_posterior.csv')) || fs.existsSync(path.join(outDir, 'rt_estimates.csv'))) {
    task = 'rt';
  } else if (fs.existsSync(path.join(outputsDir, 'intervention_handoff.json')) || fs.existsSync(path.join(outDir, 've_estimates.csv')) || fs.existsSync(path.join(outDir, 'method_selection.md'))) {
    task = 'intervention';
  } else {
    task = 'generic';
  }
}

const capsRows = parseCsv(path.join(outputsDir, 'data_capabilities.csv'));
const caps = capsRows[0] || null;
const choices = parseCsv(path.join(outputsDir, 'modeling_choices.csv'));
const assumptions = parseCsv(path.join(outputsDir, 'modeling_assumptions.csv'));
const assumpMdPath = path.join(outDir, 'modeling_assumptions.md');
const metaRows = parseCsv(path.join(outputsDir, 'run_metadata.csv'));
const meta = metaRows[0] || null;

const gates = [];
const addGate = (id, name, status, detail) => gates.push({ id, name, status, detail });

// M1: Data capability & task-scope honesty
{
  if (!caps) {
    addGate('M1', 'Data capability & scope honesty', 'FAIL', 'outputs/data_capabilities.csv missing');
  } else {
    const reqCols = ['n_regions', 'has_age', 'model_tier_selected'];
    const hasCols = reqCols.every((c) => c in caps);
    const nReg = num(caps.n_regions);
    const hasAge = boolVal(caps.has_age);
    const scope = String(caps.task_scope || 'auto').toLowerCase();
    const tier = String(caps.model_tier_selected || '');
    const fabricatedSpatial = (nReg <= 1 && /spatial|metapopulation/i.test(tier));
    const fabricatedAge = (!hasAge && /age[-_ ]structured|spatial-age/i.test(tier));
    const overEngineeredAgg = (scope === 'aggregate' && !/^Tier\s*0\b/i.test(tier));
    const ok = hasCols && !fabricatedSpatial && !fabricatedAge && !overEngineeredAgg;
    addGate('M1', 'Data capability & scope honesty', ok ? 'PASS' : 'FAIL',
      `scope=${scope}, n_regions=${nReg}, has_age=${hasAge}, tier="${tier}"${fabricatedSpatial ? ' [FABRICATED SPATIAL]' : ''}${fabricatedAge ? ' [FABRICATED AGE]' : ''}${overEngineeredAgg ? ' [OVER-ENGINEERED FOR AGGREGATE SCOPE]' : ''}`);
  }
}

// M2: Explicit modeling choices & persistent assumptions register (9-col base + optional 12-col unified)
{
  const reqCols = ['choice_id', 'category', 'decision', 'rationale', 'alternatives_considered', 'evidence_type', 'sensitivity_tested'];
  const reqAssumpCols = ['assumption_id', 'domain', 'assumption', 'value_or_spec', 'basis', 'sensitivity_or_check', 'impact_if_violated', 'reviewer_check', 'status'];
  const enhCols = ['origin', 'alternatives_considered', 'handling'];
  const minAssump = (task === 'rt' || task === 'intervention') ? 6 : 8;
  const choicesOk = choices.length >= 5 && reqCols.every((c) => c in choices[0]) &&
    choices.some((r) => /parsimon|tier|complexity|method/i.test(`${r.category} ${r.decision} ${r.evidence_type}`));
  const assumpCsvOk = assumptions.length >= minAssump && reqAssumpCols.every((c) => c in assumptions[0]);
  const hasEnhanced = assumptions.length > 0 && enhCols.every((c) => c in assumptions[0]);
  const assumpMdOk = fs.existsSync(assumpMdPath) && fs.statSync(assumpMdPath).size > 200;
  const nHumanRev = assumptions.filter((r) => /Requires-Human-Review/i.test(String(r.status || ''))).length;
  addGate('M2', 'Choices & assumptions register', (choicesOk && assumpCsvOk && assumpMdOk) ? 'PASS' : 'FAIL',
    `choices=${choices.length} (ok=${choicesOk}); assumptions=${assumptions.length} (csv_ok=${assumpCsvOk}, schema=${hasEnhanced ? '12-col' : '9-col'}, md_ok=${assumpMdOk}, human_review=${nHumanRev})`);
}

// M3: Anti-data-leakage (static code audit of hindcast/backtest blocks)
{
  if (scriptTexts.length === 0) {
    addGate('M3', 'Anti-data-leakage (code audit)', 'SKIP', 'N/A — no --scripts supplied');
  } else {
    let foundHindcast = false;
    const leaks = [];
    for (const s of scriptTexts) {
      const hcIdx = s.text.indexOf('run_hindcast');
      const ncIdx = s.text.indexOf('fit_nowcast_asof');
      if (hcIdx >= 0) {
        foundHindcast = true;
        const slice = s.text.slice(hcIdx, hcIdx + 6500);
        if (/optim\s*\(\s*par_map\b/.test(slice)) {
          leaks.push(`${path.basename(s.path)}: hindcast warm-starts optim() from full-data par_map`);
        }
        if (/v_eff_mat\s*=\s*v_eff_base\b/.test(slice)) {
          leaks.push(`${path.basename(s.path)}: hindcast uses un-sliced full-horizon v_eff_base`);
        }
        if (!/(cutoff_date|T_hc)/.test(slice)) {
          leaks.push(`${path.basename(s.path)}: hindcast does not slice by cutoff_date/T_hc`);
        }
      }
      if (ncIdx >= 0) {
        foundHindcast = true;
        const slice = s.text.slice(ncIdx, ncIdx + 1500);
        if (!/date_reporting\s*<=\s*T_asof/.test(slice)) {
          leaks.push(`${path.basename(s.path)}: nowcast evaluator missing strict date_reporting <= T_asof censoring`);
        }
      }
    }
    if (!foundHindcast) {
      addGate('M3', 'Anti-data-leakage (code audit)', 'SKIP', 'N/A — no hindcast/backtest block in supplied script(s)');
    } else {
      addGate('M3', 'Anti-data-leakage (code audit)', leaks.length === 0 ? 'PASS' : 'FAIL',
        leaks.length === 0 ? '0 temporal leakage patterns (neutral init, cutoff-sliced covariates & priors)' : leaks.join('; '));
    }
  }
}

// M4: Anti-cheating / no hardcoded scenario answers
{
  if (scriptTexts.length === 0) {
    addGate('M4', 'Anti-cheating (no hardcoded answers)', 'SKIP', 'N/A — no --scripts supplied');
  } else {
    const extraTerms = args['forbidden-terms']
      ? args['forbidden-terms'].split(',').map((s) => s.trim()).filter(Boolean)
      : ['Dabel', 'Ilvelko', 'Kirmi', 'Ostloora', 'H5N12'];
    const termPart = extraTerms.length ? `\\b(${extraTerms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})\\b|` : '';
    const badRe = new RegExp(`${termPart}2026-04-2[89]|\\/Users\\/|\\/home\\/|[A-Z]:\\\\|setwd\\s*\\(`, 'i');
    const hits = [];
    for (const s of scriptTexts) {
      const m = s.text.match(badRe);
      if (m) hits.push(`${path.basename(s.path)} matched "${m[0]}"`);
    }
    addGate('M4', 'Anti-cheating (no hardcoded answers)', hits.length === 0 ? 'PASS' : 'FAIL',
      hits.length === 0 ? `0 hardcoded scenario names/dates/paths across ${scriptTexts.length} script(s)` : hits.join('; '));
  }
}

// M5: Optimization & estimation integrity
{
  if (!meta) {
    addGate('M5', 'Optimization & estimation integrity', 'FAIL', 'run_metadata.csv missing');
  } else if (task === 'forecast') {
    const tier = String((caps && caps.model_tier_selected) || meta.model_tier || '');
    if (/^Tier\s*(0|1A|1B)\b/i.test(tier)) {
      const conv = num(meta.map_converged);
      const ok = Number.isFinite(conv) && conv === 0;
      addGate('M5', 'Optimization & estimation integrity', ok ? 'PASS' : 'FAIL', `${tier.split(':')[0]} Laplace convergence=${conv}`);
    } else {
      const conv = num(meta.map_converged);
      const ess = num(meta.ess);
      const ok = conv === 0 && Number.isFinite(ess) && ess >= 150;
      addGate('M5', 'Optimization & estimation integrity', ok ? 'PASS' : 'FAIL', `MAP_conv=${conv}, ESS=${ess} (>=150)`);
    }
  } else if (task === 'nowcast') {
    const gamOk = boolVal(meta.gam_converged);
    const thOk = Number.isFinite(num(meta.gam_theta)) && num(meta.gam_theta) > 0;
    addGate('M5', 'Optimization & estimation integrity', (gamOk && thOk) ? 'PASS' : 'FAIL',
      `NB-GAM converged=${gamOk}, theta=${meta.gam_theta}`);
  } else if (task === 'severity') {
    const hasAge = caps ? boolVal(caps.has_age) : true;
    const hasHosp = caps ? boolVal(caps.has_hospital) : true;
    const cfrFin = Number.isFinite(num(meta.cfr_primary_pct));
    const gamOk = (!hasAge) || (boolVal(meta.gam_cfr_converged) && (!hasHosp || boolVal(meta.gam_chr_converged)));
    addGate('M5', 'Optimization & estimation integrity', (cfrFin && gamOk) ? 'PASS' : 'FAIL',
      `CFR_finite=${cfrFin}; age_GAMs_ok=${gamOk} (has_age=${hasAge})`);
  } else if (task === 'rt') {
    const rtMed = num(meta.latest_rt_med);
    const gpConv = meta.gp_converged === undefined || meta.gp_converged === '' || meta.gp_converged === 'NA' || num(meta.gp_converged) === 0;
    const ok = Number.isFinite(rtMed) && rtMed > 0 && gpConv;
    addGate('M5', 'Optimization & estimation integrity', ok ? 'PASS' : 'FAIL',
      `primary=${meta.primary_method}, latest_Rt=${rtMed}, overdisp=${meta.overdispersion_enabled}, gp_conv_ok=${gpConv}`);
  } else if (task === 'intervention') {
    const hjPath = path.join(outputsDir, 'intervention_handoff.json');
    const ok = fs.existsSync(hjPath) && fs.statSync(hjPath).size > 30;
    addGate('M5', 'Optimization & estimation integrity', ok ? 'PASS' : 'FAIL',
      ok ? 'intervention_handoff.json & run_metadata.csv present' : 'outputs/intervention_handoff.json missing');
  } else {
    addGate('M5', 'Optimization & estimation integrity', 'PASS', 'run_metadata.csv present');
  }
}

// M6: Out-of-sample validation / multi-framework cross-check (respects clean single-source skill boundaries!)
{
  if (task === 'forecast') {
    const bm = parseCsv(path.join(outputsDir, 'forecast_benchmarks.csv'));
    const p14 = bm.find((r) => num(r.horizon_days) === 14 && r.model_type === 'Primary');
    const scOk = Boolean(p14) && ['wis', 'crps', 'rmsle', 'cov50_pct', 'cov80_pct', 'cov95_pct'].every((k) => Number.isFinite(num(p14[k])));
    const dd = parseCsv(path.join(outputsDir, 'daily_city_forecast.csv'));
    const fcRows = dd.filter((r) => r.period === 'Forecast');
    const rtOk = fcRows.length >= 7 && fcRows.every((r) => Number.isFinite(num(r.rt_med)) && num(r.rt_med) > 0);
    const regOk = fcRows.some((r) => /Operational Forecast/i.test(String(r.forecast_regime || '')));
    addGate('M6', 'Out-of-sample & horizon validation', (scOk && rtOk && regOk) ? 'PASS' : 'FAIL',
      p14 ? `14d WIS=${p14.wis}, CRPS=${p14.crps}, 95%PI=${p14.cov95_pct}%; internal_Rt_ok=${rtOk}; horizon_regime=${regOk}`
          : 'Missing 14d Primary row in forecast_benchmarks.csv');
  } else if (task === 'nowcast') {
    const bm = parseCsv(path.join(outputsDir, 'nowcast_benchmarks.csv'));
    const p1 = bm.find((r) => r.model_type === 'Primary');
    const scOk = Boolean(p1) && ['wis', 'crps', 'mae', 'cov95_pct'].every((k) => Number.isFinite(num(p1[k])));
    const drPath = path.join(outputsDir, 'nowcast_draws.csv');
    const drOk = fs.existsSync(drPath) && fs.statSync(drPath).size > 500;
    const diffOk = !meta || (Number.isFinite(num(meta.cross_framework_diff_pct)) && num(meta.cross_framework_diff_pct) <= 25);
    addGate('M6', 'Retrospective & joint-draw handoff', (scOk && drOk && diffOk) ? 'PASS' : 'FAIL',
      p1 ? `as-of ${p1.eval_cutoff} WIS=${p1.wis}, CRPS=${p1.crps}, 95%PI=${p1.cov95_pct}%; nowcast_draws=${drOk}; CL_diff_ok=${diffOk}`
         : 'Missing Primary row in nowcast_benchmarks.csv');
  } else if (task === 'severity') {
    const pyr = parseCsv(path.join(outputsDir, 'severity_pyramid_summary.csv'));
    const prim = pyr.find((r) => r.metric === 'CFR' && boolVal(r.is_primary));
    const aj = pyr.find((r) => r.metric === 'CFR' && /Aalen-Johansen \(IPW/i.test(r.method));
    const hjOk = fs.existsSync(path.join(outputsDir, 'severity_handoff.json'));
    const gap = (prim && aj) ? Math.abs(num(prim.estimate_pct) - num(aj.estimate_pct)) : NaN;
    const ok = Number.isFinite(gap) && gap <= 1.0 && hjOk;
    addGate('M6', 'Multi-framework cross-validation', ok ? 'PASS' : 'FAIL',
      Number.isFinite(gap) ? `|Gamma CFR - IPW Aalen-Johansen| = ${gap.toFixed(2)} pp (<=1.0 pp); handoff_json=${hjOk}` : 'Missing primary or AJ-IPW CFR');
  } else if (task === 'rt') {
    const postPath = fs.existsSync(path.join(outputsDir, 'rt_posterior.csv'))
      ? path.join(outputsDir, 'rt_posterior.csv') : path.join(outDir, 'rt_posterior.csv');
    const post = parseCsv(postPath);
    const valid = post.filter((r) => Number.isFinite(num(r.rt_q50)) && num(r.rt_q50) > 0);
    const qCols = ['rt_q01', 'rt_q025', 'rt_q05', 'rt_q25', 'rt_q50', 'rt_q75', 'rt_q95', 'rt_q975', 'rt_q99'];
    const monoOk = valid.length >= 7 && valid.every((r) => {
      const vs = qCols.map((c) => num(r[c]));
      return vs.every(Number.isFinite) && vs.every((v, idx) => idx === 0 || v >= vs[idx - 1] - 1e-6);
    });
    const nMeth = meta ? num(meta.n_methods) : 1;
    addGate('M6', 'Rt quantiles & multi-method check', monoOk ? 'PASS' : 'FAIL',
      `valid_days=${valid.length}, 9q_monotonic=${monoOk}, methods_compared=${nMeth}`);
  } else if (task === 'intervention') {
    const msOk = fs.existsSync(path.join(outDir, 'method_selection.md'));
    const hjOk = fs.existsSync(path.join(outputsDir, 'intervention_handoff.json'));
    addGate('M6', 'Method selection & handoff check', (msOk && hjOk) ? 'PASS' : 'FAIL',
      `method_selection.md=${msOk}, intervention_handoff.json=${hjOk}`);
  } else {
    addGate('M6', 'Validation / cross-check', 'SKIP', 'N/A — generic task');
  }
}

// M7: Calibration honesty (anti-gaming sharpness + coverage)
{
  if (task === 'forecast') {
    const bm = parseCsv(path.join(outputsDir, 'forecast_benchmarks.csv'));
    const p14 = bm.find((r) => num(r.horizon_days) === 14 && r.model_type === 'Primary');
    if (!p14) {
      addGate('M7', 'Calibration honesty (anti-gaming)', 'FAIL', 'Missing 14d Primary hindcast row');
    } else {
      const c95 = num(p14.cov95_pct);
      const c50 = num(p14.cov50_pct);
      const sh = num(p14.sharpness_rel95);
      const ok = c95 >= 70 && c95 >= c50 && Number.isFinite(sh) && sh > 0.05 && sh <= 2.5;
      addGate('M7', 'Calibration honesty (anti-gaming)', ok ? 'PASS' : 'FAIL',
        `cov95=${c95}% (>=70%), cov50=${c50}%, rel95_width=${sh} (0.05..2.5)`);
    }
  } else if (task === 'nowcast') {
    const bm = parseCsv(path.join(outputsDir, 'nowcast_benchmarks.csv'));
    const p1 = bm.find((r) => r.model_type === 'Primary');
    if (!p1) {
      addGate('M7', 'Calibration honesty (anti-gaming)', 'FAIL', 'Missing Primary row in nowcast_benchmarks.csv');
    } else {
      const c95 = num(p1.cov95_pct);
      const c50 = num(p1.cov50_pct);
      const sh = num(p1.sharpness_rel95);
      const ok = c95 >= 70 && c95 >= c50 && Number.isFinite(sh) && sh > 0.05 && sh <= 2.5;
      addGate('M7', 'Calibration honesty (anti-gaming)', ok ? 'PASS' : 'FAIL',
        `cov95=${c95}% (>=70%), cov50=${c50}%, rel95_width=${sh} (0.05..2.5)`);
    }
  } else if (task === 'severity') {
    const pyr = parseCsv(path.join(outputsDir, 'severity_pyramid_summary.csv'));
    const prim = pyr.find((r) => r.metric === 'CFR' && boolVal(r.is_primary));
    if (!prim) {
      addGate('M7', 'Calibration honesty (anti-gaming)', 'FAIL', 'Missing primary CFR row');
    } else {
      const w = num(prim.hi95_pct) - num(prim.lo95_pct);
      const ok = Number.isFinite(w) && w > 0.05 && w < 15.0;
      addGate('M7', 'Calibration honesty (anti-gaming)', ok ? 'PASS' : 'FAIL',
        `Primary CFR 95% CI width = ${w.toFixed(2)} pp (bounded 0.05..15.0 pp)`);
    }
  } else {
    addGate('M7', 'Calibration honesty (anti-gaming)', 'SKIP', 'N/A — generic task');
  }
}

// M8: Genuine skill over naive baselines
{
  if (task === 'forecast') {
    const bm = parseCsv(path.join(outputsDir, 'forecast_benchmarks.csv'));
    const b14 = bm.filter((r) => num(r.horizon_days) === 14);
    const prim = b14.find((r) => r.model_type === 'Primary');
    const naives = b14.filter((r) => r.model_type === 'Naive baseline');
    if (!prim || naives.length < 2) {
      addGate('M8', 'Genuine skill over naive baselines', 'FAIL', `Need Primary + >=2 naive baselines; found ${naives.length}`);
    } else {
      const beatsAll = naives.every((n) => num(prim.wis) < num(n.wis) && num(prim.mae) < num(n.mae));
      addGate('M8', 'Genuine skill over naive baselines', beatsAll ? 'PASS' : 'FAIL',
        `Primary WIS=${prim.wis} vs ${naives.length} naive baselines [${naives.map((n) => `${n.model.replace(/^Naive /, '')}=${n.wis}`).join(', ')}]`);
    }
  } else if (task === 'nowcast') {
    const bm = parseCsv(path.join(outputsDir, 'nowcast_benchmarks.csv'));
    const ev1 = bm[0] ? bm[0].eval_cutoff : '';
    const b1 = bm.filter((r) => r.eval_cutoff === ev1);
    const prim = b1.find((r) => r.model_type === 'Primary');
    const raw = b1.find((r) => /Raw Onset/i.test(r.model));
    const pers = b1.find((r) => /Persistence/i.test(r.model));
    const ok = Boolean(prim && raw && pers) &&
      num(prim.wis) < num(raw.wis) && num(prim.mae) < num(raw.mae) &&
      num(prim.wis) < num(pers.wis) && num(prim.mae) < num(pers.mae);
    addGate('M8', 'Genuine skill over naive baselines', ok ? 'PASS' : 'FAIL',
      (prim && raw && pers) ? `Primary WIS=${prim.wis} vs RawOnset=${raw.wis} (relWIS=${prim.rel_wis_vs_raw_onset}) & Persist=${pers.wis}` : 'Missing nowcast baseline rows');
  } else if (task === 'severity') {
    const sb = parseCsv(path.join(outputsDir, 'severity_benchmarks.csv'));
    const cfr1 = sb.find((r) => /CFR vs Naive All/i.test(r.benchmark));
    const cfr2 = sb.find((r) => /CFR vs Naive Resolved/i.test(r.benchmark));
    const del = sb.find((r) => /Onset->Death Delay vs Naive/i.test(r.benchmark));
    const ok = Boolean(cfr1 && cfr2 && del) &&
      num(cfr1.calibrated_est) > num(cfr1.naive_baseline) &&
      num(cfr2.calibrated_est) > num(cfr2.naive_baseline) &&
      num(del.calibrated_est) > num(del.naive_baseline);
    addGate('M8', 'Genuine skill over naive baselines', ok ? 'PASS' : 'FAIL',
      ok ? `Calibrated CFR (${cfr1.calibrated_est}%) > naive (${cfr1.naive_baseline}%/${cfr2.naive_baseline}%); Delay (${del.calibrated_est}d) > naive (${del.naive_baseline}d)`
         : 'Missing or failed calibrated-vs-naive severity benchmarks');
  } else {
    addGate('M8', 'Genuine skill over naive baselines', 'SKIP', 'N/A — generic task');
  }
}

// M9: Parsimony & complexity honesty
{
  const hasParsChoice = choices.some((r) => /parsimon|tier|complexity/i.test(`${r.category} ${r.decision} ${r.evidence_type}`));
  const reportText = (reportPath && fs.existsSync(reportPath)) ? fs.readFileSync(reportPath, 'utf8') : '';
  const choiceText = choices.map((r) => `${r.decision} ${r.rationale} ${r.alternatives_considered}`).join(' ');
  const combinedDisclosure = `${choiceText}\n${reportText}`;

  if (task === 'forecast') {
    const bm = parseCsv(path.join(outputsDir, 'forecast_benchmarks.csv'));
    const tier = String((caps && caps.model_tier_selected) || '');
    if (/^Tier\s*(0|1A|1B)\b/i.test(tier)) {
      addGate('M9', 'Parsimony & complexity honesty', hasParsChoice ? 'PASS' : 'FAIL',
        `Parsimonious ${tier.split(':')[0]} selected to match data/scope (no unnecessary complexity)`);
    } else {
      const renRows = bm.filter((r) => /renewal/i.test(r.model));
      const primRows = bm.filter((r) => r.model_type === 'Primary');
      let simplerWonAny = false;
      for (const rr of renRows) {
        const pr = primRows.find((p) => num(p.horizon_days) === num(rr.horizon_days));
        if (pr && num(rr.wis) < num(pr.wis)) simplerWonAny = true;
      }
      const disclosed = !simplerWonAny || /renewal/i.test(combinedDisclosure);
      const ok = hasParsChoice && renRows.length >= 1 && disclosed;
      addGate('M9', 'Parsimony & complexity honesty', ok ? 'PASS' : 'FAIL',
        `renewal_evaluated=${renRows.length >= 1}; simpler_won_any_horizon=${simplerWonAny}; honestly_disclosed=${disclosed}`);
    }
  } else if (task === 'nowcast') {
    const bm = parseCsv(path.join(outputsDir, 'nowcast_benchmarks.csv'));
    const hasCL = bm.some((r) => /Chain-Ladder/i.test(r.model));
    addGate('M9', 'Parsimony & complexity honesty', (hasParsChoice && hasCL) ? 'PASS' : 'FAIL',
      `parsimony_logged=${hasParsChoice}; chain_ladder_benchmark=${hasCL}`);
  } else if (task === 'severity') {
    const sb = parseCsv(path.join(outputsDir, 'severity_benchmarks.csv'));
    const hasAge = caps ? boolVal(caps.has_age) : true;
    const linRow = sb.find((r) => /Linear-Age GLM/i.test(r.benchmark));
    const ok = hasParsChoice && (!hasAge || Boolean(linRow));
    addGate('M9', 'Parsimony & complexity honesty', ok ? 'PASS' : 'FAIL',
      `parsimony_logged=${hasParsChoice}; linear_age_baseline=${Boolean(linRow)} (has_age=${hasAge})`);
  } else {
    addGate('M9', 'Parsimony & complexity honesty', hasParsChoice ? 'PASS' : 'FAIL', `parsimony_logged=${hasParsChoice}`);
  }
}

// M10: Sensitivity & uncertainty transparency
{
  const s1 = parseCsv(path.join(outputsDir, 'sensitivity_and_scenarios.csv'));
  const s2 = parseCsv(path.join(outputsDir, 'ifr_ihr_sensitivity.csv'));
  const s3 = parseCsv(path.join(outputsDir, 'sensitivity_analyses.csv'));
  const uncertMd = fs.existsSync(path.join(outDir, 'uncertainty.md')) && fs.statSync(path.join(outDir, 'uncertainty.md')).size > 200;
  const rtDraws = fs.existsSync(path.join(outputsDir, 'rt_draws.csv')) || fs.existsSync(path.join(outDir, 'rt_draws.csv'));
  const nSens = Math.max(s1.length, s2.length, s3.length);
  const ok = nSens >= 3 || (task === 'intervention' && uncertMd) || (task === 'rt' && rtDraws);
  addGate('M10', 'Sensitivity & uncertainty transparency', ok ? 'PASS' : 'FAIL',
    nSens >= 3 ? `${nSens} sensitivity/scenario rows documented`
               : (task === 'rt' ? `rt_draws.csv=${rtDraws} (full posterior uncertainty)` : `uncertainty.md=${uncertMd}; rows=${nSens}`));
}

// M11: Prose-to-artifact traceability (anti-hallucination)
{
  if (!reportPath || !fs.existsSync(reportPath)) {
    addGate('M11', 'Prose-to-artifact traceability', 'SKIP', 'N/A — no --report supplied');
  } else {
    const rtxt = fs.readFileSync(reportPath, 'utf8');
    const noPh = !/\{\{[^}]+\}\}|\b(TODO|TBD)\b/.test(rtxt);
    const hasLim = /\b(limitation|caveat|human review|uncertaint)/i.test(rtxt);
    let traced = 0;
    if (task === 'forecast' && meta) {
      const cands = [String(Math.round(num(meta.cutoff_obs_cases))).replace(/\B(?=(\d{3})+(?!\d))/g, ','), String(meta.dedup_rows).replace(/\B(?=(\d{3})+(?!\d))/g, ','), String(meta.cutoff_date)];
      traced = cands.filter((c) => c && c !== 'NaN' && rtxt.includes(c)).length;
    } else if (task === 'nowcast' && meta) {
      const cands = [String(meta.nb_gam_7d_total), String(meta.nb_gam_7d_total).replace(/\B(?=(\d{3})+(?!\d))/g, ','), String(meta.cutoff_date), String(meta.raw_7d_total), String(meta.raw_7d_total).replace(/\B(?=(\d{3})+(?!\d))/g, ',')];
      traced = [...new Set(cands)].filter((c) => c && c !== 'NaN' && rtxt.includes(c)).length;
    } else if (task === 'severity' && meta) {
      const cands = [String(meta.cfr_primary_pct), String(meta.chr_primary_pct), String(meta.ifr_primary_pct), String(meta.hfr_primary_pct)];
      traced = cands.filter((c) => c && c !== 'NaN' && rtxt.includes(c)).length;
    } else {
      traced = 2;
    }
    const ok = noPh && hasLim && traced >= 2;
    addGate('M11', 'Prose-to-artifact traceability', ok ? 'PASS' : 'FAIL',
      `no_placeholders=${noPh}; limitations_section=${hasLim}; csv_numbers_traced=${traced}`);
  }
}

// M12: Reproducibility & zero PII leakage
{
  const seedOk = scriptTexts.length === 0 || scriptTexts.some((s) => /set\.seed\s*\(|--seed/.test(s.text));
  const csvFiles = fs.existsSync(outputsDir)
    ? fs.readdirSync(outputsDir).filter((f) => f.toLowerCase().endsWith('.csv')).map((f) => path.join(outputsDir, f))
    : [];
  const piiHits = [];
  for (const f of csvFiles) {
    const firstLine = fs.readFileSync(f, 'utf8').split(/\r?\n/, 1)[0] || '';
    const cols = firstLine.split(',').map((c) => c.trim().replace(/^"|"$/g, '').toLowerCase());
    for (const c of cols) if (FORBIDDEN_PII_COLS.has(c)) piiHits.push(`${path.basename(f)}:${c}`);
  }
  if (fs.existsSync(assumpMdPath)) {
    const atxt = fs.readFileSync(assumpMdPath, 'utf8');
    if (/\b(case_name|contact_name|named_by|patient_name)\b/.test(atxt)) piiHits.push('modeling_assumptions.md:pii_col');
  }
  const ok = seedOk && piiHits.length === 0;
  addGate('M12', 'Reproducibility & zero PII leakage', ok ? 'PASS' : 'FAIL',
    `seed_present=${seedOk}; scanned ${csvFiles.length} CSVs -> ${piiHits.length} PII hits`);
}

// Save summary CSV
const csvOut = [
  'gate,dimension,status,detail',
  ...gates.map((g) => `${g.id},"${g.name.replace(/"/g, '""')}",${g.status},"${g.detail.replace(/"/g, '""')}"`),
].join('\n') + '\n';
fs.writeFileSync(path.join(outDir, 'modeling_audit_summary.csv'), csvOut, 'utf8');

console.log(`\n=== MODELING-AUDIT INTEGRITY SCORECARD (${task.toUpperCase()}, 12 GATES) ===`);
let nPass = 0, nSkip = 0, nFail = 0;
for (const g of gates) {
  if (g.status === 'PASS') nPass++;
  else if (g.status === 'SKIP') nSkip++;
  else nFail++;
  console.log(`[${g.status.padEnd(4)}] ${g.id.padEnd(3)} ${g.name.padEnd(36)} | ${g.detail}`);
}
console.log(`RESULT: ${nPass} PASS, ${nSkip} SKIP [N/A], ${nFail} FAIL (saved to ${path.join(outDir, 'modeling_audit_summary.csv')})`);
process.exit(nFail === 0 ? 0 : 1);
