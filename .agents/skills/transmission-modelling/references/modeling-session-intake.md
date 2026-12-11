# Modeling Session Setup & Workflow Intake Protocol (`modeling-session-intake.md`)

This reference defines the shared **first-invocation intake protocol** and persistent session profile (`outputs/00_modeling_session.json`) used across all Domain 3 modelling and QA skills so every skill generates, executes, and verifies scripts in the user's chosen language, compute tier, time budget, and implementation style.

Every Domain 3 `SKILL.md` also embeds a self-contained summary of this protocol so standalone skill runs work without reading sibling folders.

---

## 1. Check-Before-Asking Rule

Before writing or running any script:
1. Check the current conversation context and check whether `outputs/00_modeling_session.json` exists in the project root.
2. If an active session profile exists with `"persist_for_session": true`:
   - Show a concise 1-line summary of the active profile (language, compute, time budget, implementation style).
   - Allow the user to override any field for the current skill without re-asking all 5 questions.
   - Proceed directly to proposing the skill-specific workflow.
3. If the user's prompt already answered some questions (e.g., *"Run nowcasting in Python using PyMC"*), pre-fill those answers and ask **only** the unanswered questions.
4. Never install languages or packages without explicit user consent. You may perform read-only runtime checks (e.g., `python3 --version`, `Rscript --version`, `julia --version`) to report what is already available locally.

---

## 2. The 5 First-Invocation Questions

Ask these in one concise exchange when no session profile is active:

1. **Language**: Which programming language should scripts be written in? (e.g., `Python`, `R`, `Julia`, `Stan / CmdStan`, or another language — never force a default).
2. **Compute available**: What compute resources do you have?
   - `laptop` (<=4 CPU cores, <=16 GB RAM)
   - `workstation` (multi-core CPU, 8–32 cores)
   - `hpc` (cluster / high-core-count nodes)
   - `gpu` (GPU-accelerated JAX/PyTorch/NumPyro/CUDA)
3. **Time budget**: How much time do you have for this analysis?
   - `rapid` (<15 minutes — fast outbreak response)
   - `standard` (15–60 minutes — routine surveillance / SitRep cycle)
   - `deep` (>1 hour — full Bayesian / publication-grade inference)
4. **Implementation style**: How should the analysis code be built?
   - `from_scratch`: minimal/standard libraries only, full transparency and zero exotic dependencies
   - `existing_packages`: leverage established epidemiological/statistical packages in the chosen language
   - `hybrid`: established packages for heavy statistical inference/GLMs + transparent custom code for data ingestion, handoffs, and verification gates
5. **Session persistence**: Should these choices be saved for the rest of this session/project (`outputs/00_modeling_session.json`) so all subsequent modeling skills automatically generate scripts with this setup (while allowing per-skill overrides)?

---

## 3. Session Profile Schema (`outputs/00_modeling_session.json`)

Write to `outputs/00_modeling_session.json` whenever the user opts in (`"persist_for_session": true`):

```json
{
  "schema_version": "1.0",
  "language": "python",
  "compute": "laptop",
  "cpu_cores": 4,
  "time_budget": "standard",
  "implementation_style": "hybrid",
  "preferred_packages": [],
  "persist_for_session": true,
  "confirmed_on": "2026-12-11",
  "overrides": {}
}
```

- `language`: lowercase string (`"python"`, `"r"`, `"julia"`, `"stan"`, etc.).
- `compute`: `"laptop" | "workstation" | "hpc" | "gpu"`.
- `cpu_cores`: integer or `null` if unspecified.
- `time_budget`: `"rapid" | "standard" | "deep"`.
- `implementation_style`: `"from_scratch" | "existing_packages" | "hybrid"`.
- `preferred_packages`: optional list of user-approved packages in `language`.
- `persist_for_session`: boolean.
- `confirmed_on`: ISO date `YYYY-MM-DD`.
- `overrides`: optional object keyed by skill name (e.g., `{"rt-estimation": {"time_budget": "deep"}}`).

---

## 4. Cross-Language Package Ecosystem Map

Only recommend packages when the user selects `existing_packages` or `hybrid`. Load `epiaware-packages` **only** when the user selects `julia` with `existing_packages` or `hybrid`.

| Stage / Skill | `from_scratch` (any language) | R (`existing_packages`) | Python (`existing_packages`) | Julia (`existing_packages`) |
|---|---|---|---|---|
| `delay-distribution` | Unique-tuple DIC + RT/RC MLE (NM/BFGS + Hessian MVN) | `primarycensored`, `epidist`, `cmdstanr` | `scipy.optimize`, `pymc`, `numpyro` | `CensoredDistributions.jl`, `DistributionsInference.jl` (`epiaware-packages`) |
| `nowcasting` | Penalized spline NB-GAM / Chain-Ladder + bootstrap | `mgcv`, `baselinenowcast`, `epinowcast` | `statsmodels`, `pygam`, `scipy`, `pymc`, `numpyro` | `Turing.jl`, `epiaware-packages` |
| `rt-estimation` | Cori ($\phi$), Wallinga–Teunis, Growth, RL deconv, KL Matérn-3/2 GP-Renewal Laplace | `EpiEstim`, `EpiNow2`, `epinowcast`, `R0`, `primarycensored` | `scipy`, `statsmodels`, `pymc`, `numpyro`, `epyestim` | `ComposableRecurrences.jl`, `ComposableTuringIDModels.jl` (`epiaware-packages`) |
| `severity-estimation` | Interval-censored RT delay MLE, joint bootstrap, IPW Aalen–Johansen, penalized spline GAM | `mgcv`, `survival`, `stats`, `numDeriv` | `scipy`, `statsmodels`, `pygam`, `lifelines` | `Distributions.jl`, `Survival.jl`, `Optim.jl`, `GLM.jl` |
| `intervention-effectiveness` | Stratified logistic/Poisson GLM, exact MH, ITS on `rt_draws`, E-value | `stats`, `sandwich`, `lmtest`, `fixest`, `did` | `statsmodels`, `scipy`, `linearmodels` | `GLM.jl`, `FixedEffectModels.jl` |
| `forecasting` | Tier 0 Renewal, Tier 1A/1B/2 Erlang-2 SEIR(V) + MAP/Laplace/SNIS/RW-MH | `stats`, `numDeriv`, `odin2`, `monty`, `cmdstanr` | `scipy`, `numpy`, `jax`, `pymc`, `numpyro` | `DifferentialEquations.jl`, `Turing.jl`, `epiaware-packages` |
| `forecast-evaluation` | Vectorised WIS, fair/EDF CRPS, ES, VS, Czado PIT, block bootstrap | `scoringutils`, `scoringRules` | `scoringrules`, `properscoring` | `ScoringRules.jl` (`epiaware-packages`) |
| `uncertainty-analysis` | CI-to-dist NM, LHS + Iman–Conover, PRCC, binned $S_1$, E-value, Rubin/Barnard–Rubin | `lhs`, `sensitivity`, `EValue`, `mice` | `scipy.stats.qmc`, `SALib`, `statsmodels` | `Distributions.jl`, `QuasiMonteCarlo.jl`, `GlobalSensitivity.jl` |
| `human-review-report` | Exact 6 crude checks, Vehtari split $\hat{R}$, FFT/Geyer ESS, PPC & markdown gate | `stats`, `posterior` | `scipy`, `statsmodels`, `arviz` | `MCMCDiagnosticTools.jl`, `Statistics` |
| `modeling-audit` | Zero-dependency stdlib static code + CSV/JSON/MD 12-gate auditor (`M1–M12`) | base R | Python stdlib (`csv`, `re`, `pathlib`, `json`) | Julia stdlib (`DelimitedFiles`, `JSON` / manual) |

---

## 5. Compute × Time-Budget Workflow Routing

Before generating scripts, propose the workflow matching `(compute, time_budget)` and data capabilities, and wait for user confirmation:

| Profile | Recommended Modelling & Inference Strategy |
|---|---|
| `rapid` (<15 min) or `laptop` | Fast deterministic/analytic or Laplace/SNIS methods: unique-tuple MLE delays, NB-GAM + Chain-Ladder nowcast, Cori ($\phi$) + Wallinga–Teunis + Growth + KL GP-Renewal Laplace $R_t$, delay+blanking bootstrap + IPW AJ severity, Tier 0/1 or Tier 2 MAP+Laplace/SNIS forecast, stdlib verification & audit. |
| `standard` (15–60 min) + `laptop`/`workstation` | Full multi-framework cross-checks with $\ge 400$–$1{,}000$ draws, full sensitivity grids, retrospective zero-leakage hindcasts, Tier 2 SEIRV SNIS/RW-MH (or short multi-chain HMC/NUTS on workstation), full `forecast-evaluation` + `uncertainty-analysis` + `modeling-audit` + `human-review-report`. |
| `deep` (>1 hr) + `workstation`/`hpc`/`gpu` | Full Bayesian HMC/NUTS inference (`EpiNow2`, `epinowcast`, `PyMC`, `NumPyro`, `CmdStan`, `Turing.jl` / `epiaware-packages`) with $\ge 4$ chains, $\hat{R} < 1.01$, bulk/tail $\text{ESS} \ge 400$, hierarchical partial pooling across strata, and full multivariate trajectory evaluation. |

---

## 6. Generated Script Hygiene Rules

All scripts written by any Domain 3 skill into the user's project (e.g., `scripts/<skill_slug>/*.<ext>` or `<output_dir>/scripts/*.<ext>` — **never** inside `.agents/skills/`):
- Use **relative paths only** (zero `/Users/`, `/home/`, `C:\`, `setwd()`, `os.chdir()`, or `cd()`).
- Set an explicit reproducible **random seed**.
- Never hardcode scenario names, locations, pathogens, or fixed dates.
- Never leak PII columns (`case_name`, `contact_name`, `named_by`, `from`, `to`, `id`, `patient_name`, `full_name`) into any output CSV, JSON, figure, log, or report.
- Write and execute both the analysis script(s) and the skill's objective verification gate script in the user's chosen language; fix script bugs rather than faking outputs.
