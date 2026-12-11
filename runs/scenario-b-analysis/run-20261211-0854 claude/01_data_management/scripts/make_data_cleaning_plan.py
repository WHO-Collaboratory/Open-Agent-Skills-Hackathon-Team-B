#!/usr/bin/env python3
"""Generate 05_clean_data/data_cleaning_plan.json (dq-data-clean step 3) for Scenario B. Run from project root."""
import json, os, sys

RUN = sys.argv[1] if len(sys.argv) > 1 else "runs/scenario-b-analysis/run-20261211-0854/01_data_management"
dq = json.load(open(os.path.join(RUN, "02_quality/dq_checks.json")))
syn = {c["sheet"] + "." + c["columns"][0]: c["args"].get("synonyms") for c in dq["checks"]
       if c["helper"] == "dq_variants" and c["args"].get("synonyms")}
AREAS = "data-scenario-B/raw/areas.geojson"
HZ = "data-scenario-B/raw/health_zones.geojson"
WB = dq["context"]["workbook"]

A = []
def act(**k): A.append(k)
act(id="CLN_MERGE_DATES", kind="merge_clean_dates", sheet="*",
    reason="Adopt the Z3-verified <col>__clean dates from dq-date-clean (ISO; 452+7+1 consistent date swaps; 604 batch-entry reporting dates on heap day 2026-04-16 cleared; 23 cells cleared for residual order conflicts) before any deduplication, so duplicate copies are compared on corrected dates.")
act(id="CLN_TRIM_ALL", kind="trim_whitespace", sheet="*", columns="*",
    reason="Leading/trailing and doubled spaces (D02 findings C010, C018-C023, C028, C046) are entry noise and block exact matching of labels and duplicates.")
act(id="CLN_PH_CONTACT_STATUS", kind="normalize_placeholders", sheet="contacts", columns=["status"],
    placeholders=["NA", "N/A", "null", "none", "-"],
    reason="Generic missing-value tokens become blank. 'unknown' in contacts.status is a documented category in the data dictionary and is deliberately NOT listed as a placeholder.")
# ---- categories (synonyms reused from dq_checks.json)
ct = syn["linelist.case_type"]
act(id="CLN_MAP_CASE_TYPE", kind="map_categories", sheet="linelist", column="case_type",
    allowed=["Confirmed case", "Not a case", "Suspected case"], synonyms=ct,
    reason="Case, abbreviation and synonym variants of the three classifications in the data dictionary (D02 C011). 'negative' = tested negative = Not a case by the briefing definition; 'discarded' mapped to Not a case (agent decision, needs human confirmation).")
sexsyn = {"f": ["female"] + syn["linelist.sex"]["female"], "m": ["male"] + syn["linelist.sex"]["male"]}
for sh, col in [("linelist", "sex"), ("contacts", "contact_sex"), ("serosurvey", "sex")]:
    act(id=f"CLN_MAP_SEX_{sh.upper()}", kind="map_categories", sheet=sh, column=col, allowed=["f", "m"],
        synonyms=sexsyn,
        reason="Sex written 20 ways in the line list (F/f/female/Woman/Feminin/f., M/m/male/Man/Masculin/m.; D02 C012); mapped to the f/m coding already used in the contacts and serosurvey sheets so all sheets share one coding.")
oc = syn["linelist.outcome"]
act(id="CLN_MAP_OUTCOME", kind="map_categories", sheet="linelist", column="outcome", allowed=["recovered", "died"],
    synonyms=oc,
    reason="The dictionary defines outcome as death or recovery. Case/abbreviation variants mapped; 'discharged' and 'alive' mapped to recovered (agent decision, needs human confirmation); 'dead'/'Deceased' to died.")
act(id="CLN_MAP_VACC", kind="map_categories", sheet="linelist", column="vaccination_status",
    allowed=["vaccinated", "unvaccinated"], synonyms={}, reason="Enforce the two dictionary labels (already clean; declared so post-cleaning validity is proved).")
for sh, col, al in [("contacts", "status", ["case", "under_followup", "lost_to_followup", "unknown"]),
                    ("serosurvey", "result", ["positive", "negative"]), ("facilities", "type", ["referral", "local"]),
                    ("population", "age_group", ["0-4", "5-14", "15-64", "65+"])]:
    act(id=f"CLN_MAP_{sh.upper()}_{col.upper()}", kind="map_categories", sheet=sh, column=col, allowed=al,
        synonyms={}, reason="Enforce the labels the data dictionary allows (already clean; declared so post-cleaning validity is proved).")
# ---- geography
for sh, col in [("linelist", "ward"), ("contacts", "ward"), ("vaccinations", "ward"), ("serosurvey", "ward"),
                ("alerts", "ward"), ("facilities", "ward"), ("population", "ward"), ("mobility", "origin"),
                ("mobility", "destination")]:
    k = dict(id=f"CLN_WARD_{sh.upper()}_{col.upper()}", kind="fix_typos_to_allowed", sheet=sh, column=col,
             allowed_geojson={"path": AREAS, "property": "ward"}, max_edit_distance=2, min_similarity=0.75,
             on_unmapped="leave_unresolved",
             reason="Wards must be one of the 30 wards in areas.geojson. Case/space variants (BARKO, barko, Tabar ) are normalised to the reference spelling; letter-swap typos Bakro->Barko and Taabr->Tabar (D03 C091; the only ward within edit distance 2 and consistent with the recorded health zone) are corrected (agent decision, needs human confirmation).")
    if sh == "linelist":
        k["typo_map"] = {"Bakro": "Barko", "Taabr": "Tabar"}
    act(**k)
for sh in ["linelist", "contacts", "vaccinations", "serosurvey", "alerts"]:
    act(id=f"CLN_HZ_{sh.upper()}", kind="fix_typos_to_allowed", sheet=sh, column="health_zone",
        allowed_geojson={"path": HZ, "property": "health_zone"}, max_edit_distance=1, min_similarity=0.8,
        on_unmapped="leave_unresolved", reason="Health zone must be one of the 5 zones of health_zones.geojson (already clean; declared so it is enforced).")
act(id="CLN_HOSPITAL", kind="fix_typos_to_allowed", sheet="linelist", column="hospital",
    allowed_ref={"sheet": "facilities", "column": "hospital"}, max_edit_distance=2, min_similarity=0.8,
    on_unmapped="leave_unresolved", reason="Hospital must be one listed in the facilities sheet (already clean; declared so it is enforced).")
# ---- numbers
for sh, col in [("linelist", "age"), ("contacts", "contact_age"), ("serosurvey", "age")]:
    act(id=f"CLN_AGE_{sh.upper()}", kind="extract_numeric", sheet=sh, column=col, min=0, max=110, integer=True,
        on_invalid="leave_unresolved",
        reason="Ages carry unit words in French/English ('10 ans', '12 yrs', '4y', '16 years'; D02 C025, 1,507 rows); the number is kept, unit dropped, range 0-110 checked. Invalid values are kept and logged, not cleared.")
for sh, col in [("vaccinations", "doses"), ("alerts", "alerts"), ("alerts", "investigated"), ("alerts", "validated"),
                ("facilities", "beds"), ("population", "population")]:
    act(id=f"CLN_NUM_{sh.upper()}_{col.upper()}", kind="extract_numeric", sheet=sh, column=col, min=0, integer=True,
        on_invalid="leave_unresolved", reason="Counts must be non-negative integers (already clean; declared so it is enforced).")
act(id="CLN_NUM_MOBILITY_SHARE", kind="extract_numeric", sheet="mobility", column="share_of_contacts", min=0, max=1,
    on_invalid="leave_unresolved", reason="Shares must lie in [0, 1] (already clean; declared so it is enforced).")
# ---- identifiers (in memory only)
act(id="CLN_NORM_ID", kind="normalize_id_in_memory", sheet="linelist", column="id",
    strip_prefix_regex="^[A-Za-z]+[-_\\s]*", strip_trailing_dot_zero=True, strip_leading_zeros=True,
    reason="Alert ids carry an 'ID-' prefix, a '.0' suffix, leading zeros or trailing spaces (D02 C009, 1,195 rows); normalised in memory only, so copies of one alert share a key for deduplication. Ids are never exported.")
# ---- pair validation
for sh in ["linelist", "contacts", "vaccinations", "serosurvey", "alerts"]:
    act(id=f"CLN_PAIR_{sh.upper()}", kind="validate_pair_lookup", sheet=sh, col_a="ward", col_b="health_zone",
        ref_geojson={"path": AREAS, "properties": ["ward", "health_zone"]},
        reason="After ward correction every ward must lie in its recorded health zone (areas.geojson); mismatches are logged, not changed.")
# ---- deduplication (line list only; no duplicates found in other sheets, D06)
act(id="CLN_DEDUP_LINELIST", kind="deduplicate_staged", sheet="linelist", require_non_conflicting=True,
    min_shared_nonblank=8,
    stages=[
        {"stage_id": "S0_EXACT", "mode": "exact_row"},
        {"stage_id": "S1_ID", "mode": "blocking_key", "keys": ["id"], "flag_conflicts": True},
        {"stage_id": "S2_NAME_WARD", "mode": "blocking_key", "keys": ["case_name", "ward"]},
        {"stage_id": "S2B_FUZZY_NAME", "mode": "fuzzy_name_block", "name_col": "case_name",
         "block_keys": ["ward", "date_onset"], "min_similarity": 0.85, "max_edit_distance": 2},
        {"stage_id": "S2E_NAME_WARD_ID_TYPO", "mode": "blocking_key", "keys": ["case_name", "ward"],
         "fuzzy_cols": [{"column": "id", "max_edit_distance": 3, "min_similarity": 0.5}]},
        {"stage_id": "S2C_FUZZY_NAME_REPORTING", "mode": "fuzzy_name_block", "name_col": "case_name",
         "block_keys": ["ward", "date_reporting"], "min_similarity": 0.85, "max_edit_distance": 2},
        {"stage_id": "S2D_FUZZY_NAME_TEST", "mode": "fuzzy_name_block", "name_col": "case_name",
         "block_keys": ["ward", "date_test"], "min_similarity": 0.85, "max_edit_distance": 2},
        {"stage_id": "S3_COMPOSITE", "mode": "blocking_key", "min_shared_nonblank": 10,
         "keys": ["ward", "sex", "age", "date_onset", "date_reporting", "date_test", "case_type"]},
        {"stage_id": "S3B_COMPOSITE_DATES", "mode": "blocking_key", "min_shared_nonblank": 10,
         "keys": ["ward", "date_onset", "date_reporting", "date_test"]},
        {"stage_id": "S3C_COMPOSITE_NO_NAME_ID", "mode": "blocking_key", "min_shared_nonblank": 8,
         "keys": ["ward", "case_type", "date_onset", "date_reporting", "date_test"]},
    ],
    reason="The line list has ~1,284 more rows than the briefing's 51,673 records (D11 C236): exact copies (407), copies under a re-formatted id, and copies with a misspelt or blank name/id, and copies re-entered under a mistyped id (same name and ward, ids within 3 edits) or with both id and name blank (composite keys on ward, class and three dates). Copies are merged only when every field both copies fill agrees (require_non_conflicting) and at least 8 (composite stage: 10) fields are shared; blanks are filled only from the other copy of the same record. Pairs that share an id but disagree are kept apart and logged.")
links = [{"group_id": "PERSON_LINK", "token_prefix": "PERSON_",
          "columns": [{"sheet": "linelist", "column": "case_name", "output_column": "person_link_token"},
                      {"sheet": "contacts", "column": "from", "output_column": "from_person_link_token"},
                      {"sheet": "contacts", "column": "to", "output_column": "to_person_link_token"},
                      {"sheet": "serosurvey", "column": "named_by", "output_column": "named_by_person_link_token"},
                      {"sheet": "serosurvey", "column": "contact_name", "output_column": "contact_person_link_token"}],
          "reason": "Contacts are linked to cases by name (data dictionary); opaque run-local tokens keep case-contact-serosurvey joins possible without exporting names."}]
targets = [
    {"id": "TGT_RECORDS", "sheet": "linelist", "metric": "row_count", "expected": 51673, "tolerance_pct": 1.0, "label": "Deduplicated line-list records vs briefing 51,673"},
    {"id": "TGT_CONFIRMED", "sheet": "linelist", "metric": "count_where", "column": "case_type", "values": ["Confirmed case"], "expected": 8642, "tolerance_pct": 1.0, "label": "Confirmed vs briefing 8,642"},
    {"id": "TGT_NOT_A_CASE", "sheet": "linelist", "metric": "count_where", "column": "case_type", "values": ["Not a case"], "expected": 41103, "tolerance_pct": 1.0, "label": "Not a case vs briefing 41,103"},
    {"id": "TGT_SUSPECTED", "sheet": "linelist", "metric": "count_where", "column": "case_type", "values": ["Suspected case"], "expected": 1928, "tolerance_pct": 1.0, "label": "Suspected vs briefing 1,928"},
    {"id": "TGT_DEATHS", "sheet": "linelist", "metric": "count_where_multi",
     "conditions": [{"column": "outcome", "values": ["died"]}, {"column": "case_type", "values": ["Confirmed case", "Suspected case"]}],
     "expected": 122, "tolerance_pct": 1.0, "label": "Deaths among alerts not ruled out vs briefing 122"},
    {"id": "TGT_POPULATION", "sheet": "population", "metric": "sum", "column": "population", "expected": 858000, "tolerance_pct": 0.1, "label": "Census population vs briefing 858,000"},
]
not_cleaned = [
    {"sheet": "linelist", "columns": ["sex", "age", "date_onset", "date_reporting", "outcome", "vaccination_status"], "issue": "Random missingness (D04)", "reason": "Blanks are never imputed except where recovered by merging verified duplicate copies of the same record."},
    {"sheet": "linelist", "columns": ["id"], "issue": "Ids shared by records that disagree on other fields (conflicting duplicate keys)", "reason": "Could be two people under one id or one person with an entry error; never force-merged, logged in data_unresolved_log.csv for review."},
    {"sheet": "linelist", "columns": ["outcome", "date_outcome", "hospital", "date_admission"], "issue": "Paired field missing (D05 C141-C143)", "reason": "A partner value cannot be inferred from the record; left blank and reported."},
    {"sheet": "contacts", "columns": ["from"], "issue": "Naming case not found among line-list names (D08 C205, 8.9%) and serosurvey named_by (C206, 8.5%)", "reason": "Name-based linkage fails where the line-list copy of the name is blank or misspelt; links are not guessed. Tokens are exact (normalised) matches only."},
    {"sheet": "alerts", "columns": ["validated"], "issue": "Sum of validated alerts (64,182) exceeds line-list records (D08 C208)", "reason": "Alerts are counted by date of alert, including validation after the extract and alerts later found to be duplicates; an aggregate reporting-lag difference, not a cell error."},
    {"sheet": "population", "columns": ["population"], "issue": "Census total 857,900 vs briefing 858,000 (D11 C243)", "reason": "The census sheet matches areas.geojson (857,900) exactly; the briefing figure is rounded. No change."},
    {"sheet": "linelist", "columns": ["date_reporting"], "issue": "Reporting heap day 2026-04-16 (non-conflicting rows)", "reason": "Kept with a caveat by dq-date-clean; may be a genuine catch-up."},
    {"sheet": "vaccinations", "columns": ["doses"], "issue": "Outlying daily dose counts (D09 C212) and 192 zero-dose ward-days", "reason": "Plausible under supply-limited reactive vaccination; not errors."},
    {"sheet": "facilities", "columns": ["beds"], "issue": "One hospital with 242 beds (D09 C217)", "reason": "The referral hospital; plausible."},
]
plan = {"context": {"workbook": WB, "dq_dir": os.path.join(RUN, "02_quality"),
                    "clean_dates_dir": os.path.join(RUN, "04_clean_dates"),
                    "aims_json": os.path.join(RUN, "01_aims/aims.json"),
                    "policy": "clean_into_new_files_only", "allow_imputation": False,
                    "drop_identifying_columns": True},
        "actions": A, "link_key_groups": links, "validation_targets": targets, "not_cleaned": not_cleaned}
out = os.path.join(RUN, "05_clean_data/data_cleaning_plan.json")
json.dump(plan, open(out, "w"), indent=1)
print("wrote", out, len(A), "actions")
