---
name: epiaware-packages
description: Routes users and agents to the right EpiAware Julia package, live stable documentation, and per-package extension gotchas without mirroring API tables. Use when a user opts into implementing or cross-checking epidemiological models with EpiAware Julia packages. Do not use for non-Julia stacks, method-neutral problem auditing before a user chooses EpiAware, or package-maintainer CI scaffolding (use epiaware-contributing if installed).
license: MIT
---

# EpiAware Julia Packages

Use this skill only when the user opts into EpiAware Julia packages for implementation or an optional cross-check.
Read only the 1 or 2 package reference cards matching the user's task.
Never load all ten cards at once, and never rely on memorised legacy `EpiAware.jl` monolith APIs.

## Package Routing Table

| Task | Package | Reference card |
| :--- | :--- | :--- |
| Delay censoring, truncation, right censoring | `CensoredDistributions.jl` | [censored-distributions.md](references/censored-distributions.md) |
| Event graphs (sequential, parallel, competing) | `ComposedDistributions.jl` | [composed-distributions.md](references/composed-distributions.md) |
| Sums and convolutions of delay distributions | `ConvolvedDistributions.jl` | [convolved-distributions.md](references/convolved-distributions.md) |
| Affine, weighted, thinned, cumulative modifiers | `ModifiedDistributions.jl` | [modified-distributions.md](references/modified-distributions.md) |
| Lowering distributions to ODE, CTMC, or jumps | `LoweredDistributions.jl` | [lowered-distributions.md](references/lowered-distributions.md) |
| Switching distribution parameterisations | `ReparameterisedDistributions.jl` | [reparameterised-distributions.md](references/reparameterised-distributions.md) |
| Fitting distributions via Turing or Optim | `DistributionsInference.jl` | [distributions-inference.md](references/distributions-inference.md) |
| Discrete renewal recurrences and convolutions | `ComposableRecurrences.jl` | [composable-recurrences.md](references/composable-recurrences.md) |
| Composable Bayesian epidemic Turing models | `ComposableTuringIDModels.jl` | [composable-turing-id-models.md](references/composable-turing-id-models.md) |
| Proper probabilistic forecast scoring rules | `ScoringRules.jl` | [scoring-rules.md](references/scoring-rules.md) |

## Live Lookup Rule

Follow these steps before writing package code.

1. Open the package card and fetch `<site>/stable/llms.txt` (when available) or the linked `stable/` documentation page.
2. Check the installed package version in the user's project with `Pkg.status()`.
3. Inspect live signatures with `@doc Pkg.sym`, `names(Pkg)`, or `pkgdir(Pkg)` instead of guessing APIs.
4. Read the installed package's `[extensions]` table in `joinpath(pkgdir(Pkg), "Project.toml")` to see which `using` triggers activate which methods.

For optional Julia toolchain or warm `AgentREPL.jl` setup, use the `julia-workflow` skill if installed, or read [julia-workflow](https://github.com/EpiAware/skills/blob/main/skills/julia-workflow/SKILL.md).

## Assumptions Checklist
Before writing or running EpiAware Julia code, verify:
- [ ] **User opt-in (`origin: Analyst choice`)**: User explicitly opted into Julia/EpiAware rather than a non-Julia stack (`handling: Limitation`).
- [ ] **Live API & version verification (`origin: Data-dictated`)**: Package version verified via `Pkg.status()` and live signatures inspected with `@doc`/`names()` — zero reliance on legacy `EpiAware.jl` monolith APIs (`handling: Sensitivity`).
- [ ] **Weakdep extension activation (`origin: Data-dictated`)**: `[extensions]` in `Project.toml` checked so required `using` triggers are loaded (`handling: Sensitivity`).
- [ ] **Licence compatibility (`origin: Operational`)**: Non-MIT licences (`Apache-2.0` on `ComposableTuringIDModels.jl`, `GPL-2.0-or-later` on `ScoringRules.jl`) noted where relevant (`handling: Limitation`).
