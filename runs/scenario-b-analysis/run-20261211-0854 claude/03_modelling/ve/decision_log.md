# Decision log - vaccine effectiveness (Scenario B, run-20261211-0854, stage 3b)

Machine-written rows are in `decision_log_raw.csv`; this file adds the remaining items. No reviewer answers existed (no earlier `questions_for_review.md`), so skill defaults were used.

| Item | Observed value | Rule | Choice | Alternative rejected | Source |
|---|---|---|---|---|---|
| Data version | processed and raw workbooks both present | Prefer processed | processed xlsx | raw xlsx | Skill step 2 |
| De-duplication | 52,957 -> 51,672 (2.43% removed); briefing 51,673 (0.002% off) | Stop if > 0.1% off or > 5% removed | Proceed | Exact-duplicate removal (misses 803 partial duplicates) | Data + briefing |
| Intervention start | first doses 2026-03-24 | First date doses > 0 unless stated | 2026-03-24 | - | Data + briefing |
| Cut-off | 2026-04-28 | Briefing | 2026-04-28 | - | Briefing |
| Protection lag | 14 d (sensitivity 10, 18, 21 d) | Vaccine-type default | 14 d | Lag chosen to maximise VE (forbidden) | Skill `references/parameters.md` (inactivated/pandemic influenza vaccine: I-MOVE and US Flu VE Network protocol convention); ~2 weeks to post-vaccination antibody response (Cox RJ, Brokstad KA, Ogra P. Scand J Immunol 2004;59:1-15) |
| Lag check | VE 0-6 d -28%, 7-13 d -9%, 14-17 d 13%, 18-24 d 51% | Curve should plateau near chosen lag | Keep 14 d; raise Q2 | Switch to 18 d | Data; the 14-d convention is vaccination->protection, onset follows infection by an incubation period of ~2.8 d (estimated from contacts by the forecast skill) |
| Reporting completeness | 95th pct onset->test 13 d | Exclude onsets in last d days | onsets <= 2026-04-15 | Use all onsets | Data |
| Vaccinated after onset | 65.9% of 'vaccinated' tested records | Classify at onset | Unvaccinated at onset (kept in reference group) | Drop / count as vaccinated | Data; skill step 4.3 |
| Unknown status | 4,275 records with blank status and no date (1,640 in TND window) | Exclude main; sensitivity as unvaccinated | Excluded | - | Skill step 4.3 |
| Recently vaccinated | 0-13 d | Analyse separately, never pool | Separate category | Pool with unvaccinated or protected | Skill |
| TND stratification | 203 protected in informative ward x week strata | >= 50 -> finest area x week FE | Ward x ISO-week FE + age group + sex | Separate ward + week terms (sensitivity) | Skill step 5 |
| M2 cohort definition | protected = vaccinated >= 14 d before first contact; complete follow-up = last contact <= cut-off - 14 d; lost/unknown excluded (792) | Skill M2 | 5 protected -> exploratory, crude Fisher CI | Including incomplete follow-up (forecast-skill style; inflates VE because late exposures have had no time to become cases) | Skill |
| M2 adjustment | ward fixed effects gave singular robust covariance | - | Health zone instead of ward (only relevant for the adjusted model, which was dropped as too sparse) | - | Data |
| M3 coverage | cumulative doses / ward population 14 d before onset; 1,217 cases in ward-dates with zero lagged coverage excluded | Skill M3 | doses = people | - | Skill |
| M4 serosurvey | 0 participants vaccinated >= 14 d before first exposure | >= 20 | Not run; crude seropositivity only | - | Skill |
| Serosurvey accuracy | Se 87.3%, Sp 98.9% | Data dictionary | Used for Rogan-Gladen | - | Data dictionary |
| Serial interval | 184 unique-name pairs, gamma mean 2.90 d (SD 1.52 d) | >= 30 pairs -> estimate | Data-derived | Literature 3.6 d (Cowling BJ et al., Epidemiology 2009;20:344-347) | Data |
| Rt method | Cori et al. 2013 (EpiEstim), 7-day window, onsets to 2026-04-15 | Skill step 7 | - | - | Cori A et al., Am J Epidemiol 2013;178:1505-1512 |
| M6 eligibility | 0 complete ward-weeks with lagged coverage > 10% | >= 20 | Exploratory regression reported only in `ward_ecological_impact.csv`; M7 descriptive | - | Skill |
| Cases averted | direct only, main VE | Skill step 7.4 | 320 protected cases x (1/(1-VE) - 1) | Indirect effects (would need a transmission model) | Skill |
