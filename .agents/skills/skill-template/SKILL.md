---
name: skill-template
description: Starter structure for authoring a new hackathon agent skill.
  Use when creating a new skill in .agents/skills/ and you need a consistent
  layout for inputs, instructions, outputs, and review criteria.
---

# Skill title

## Inputs
- Required: file or data, with its format and columns
- Optional: anything that changes what the Skill does

## Tools and resources
- Packages to use
- Bundled scripts, reference files or templates
- Data sources or connections needed

## Instructions
1. First step, with the reason if it is not obvious.
2. Next step.
3. When to stop and tell the user (for example too few cases).

## Outputs
- What is produced, with its format and where it is saved
- What must be reported with it (assumptions, sources, choices made)

## Success criteria
- Three to five checks that can be made from the outputs

## Assumptions Checklist
Every analytical or pipeline skill MUST log its explicit assumptions (using the unified 12-column register `outputs/modeling_assumptions.csv` + `modeling_assumptions.md` for quantitative/modelling skills: `assumption_id, domain, origin, assumption, value_or_spec, basis, alternatives_considered, handling, sensitivity_or_check, impact_if_violated, reviewer_check, status`) and include tailored verification checkboxes:
- [ ] **Data & input provenance (`origin: Data-dictated`)**: Input schema, cut-off date, and exclusions verified (`handling: Sensitivity`).
- [ ] **Methodological & analyst choices (`origin: Analyst choice`)**: Key thresholds, priors, and structural assumptions documented with alternatives (`handling: Sensitivity`).
- [ ] **External parameters & uncertainty (`origin: Literature/External`)**: Sourced parameters propagated with uncertainty rather than plugged in silently (`handling: Propagate`).
- [ ] **Privacy & downstream boundaries (`origin: Operational`)**: Zero PII leakage and clean delegation to other canonical skills (`handling: Limitation`).

## Limitations and human review
- Known limits and assumptions
- What a person must check before the output is used