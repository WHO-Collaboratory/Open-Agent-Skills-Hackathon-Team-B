#!/usr/bin/env python3
"""Generate 02_quality/dq_checks.json for Scenario B (dq-dimensions skill, step 4).

Allowed values come from the data dictionary, the briefing and the reference
files (areas.geojson, health_zones.geojson, facilities sheet); never from the
values observed. Run from the project root.
"""
import json, os, sys

RUN = sys.argv[1] if len(sys.argv) > 1 else "runs/scenario-b-analysis/run-20261211-0854/01_data_management"
WB = "data-scenario-B/raw/outbreak_data_2026-04-29.xlsx"
AREAS = "data-scenario-B/raw/areas.geojson"
HZ = "data-scenario-B/raw/health_zones.geojson"
aims = json.load(open(os.path.join(RUN, "01_aims/aims.json")))
START, END = aims["context"]["study_start"], aims["context"]["data_end"]
DMIN = "2026-03-01"      # alerts sheet starts 2026-03-02: pre-outbreak alerts (other illnesses) are valid records
VACC_START = "2026-03-24"  # briefing: campaign began 24 March 2026

kinds = {
 "linelist": {"id": "id", "case_name": "name", "case_type": "category", "sex": "category", "age": "number",
              "health_zone": "category", "ward": "category", "date_onset": "date", "date_reporting": "date",
              "date_test": "date", "date_admission": "date", "hospital": "category", "outcome": "category",
              "date_outcome": "date", "date_first_contact": "date", "date_last_contact": "date",
              "vaccination_status": "category", "date_vaccination": "date"},
 "contacts": {"from": "name", "health_zone": "category", "ward": "category", "to": "name", "contact_age": "number",
              "contact_sex": "category", "date_first_contact": "date", "date_last_contact": "date",
              "was_case": "flag", "status": "category", "date_vaccination": "date"},
 "vaccinations": {"date": "date", "health_zone": "category", "ward": "category", "doses": "count"},
 "serosurvey": {"participant_id": "id", "contact_name": "name", "named_by": "name", "health_zone": "category",
                "ward": "category", "date_sampled": "date", "age": "number", "sex": "category", "result": "category"},
 "alerts": {"date": "date", "health_zone": "category", "ward": "category", "alerts": "count",
            "investigated": "count", "validated": "count"},
 "facilities": {"hospital": "category", "ward": "category", "type": "category", "beds": "count",
                "longitude": "coordinate", "latitude": "coordinate"},
 "population": {"ward": "category", "age_group": "category", "population": "count"},
 "mobility": {"origin": "category", "destination": "category", "share_of_contacts": "share"},
}
columns = [{"sheet": s, "column": c, "kind": k} for s, d in kinds.items() for c, k in d.items()]

SYN = {
 "case_type": {"Confirmed case": ["confirmed", "conf", "conf.", "lab confirmed", "confirmed case"],
               "Not a case": ["not case", "negative", "discarded", "ruled out"],
               "Suspected case": ["suspected", "suspect", "susp"]},
 "sex": {"female": ["f", "f.", "woman", "feminin", "femme"], "male": ["m", "m.", "man", "masculin", "homme"]},
 "outcome": {"recovered": ["recov", "recovered", "discharged", "alive"], "died": ["dead", "deceased", "death"]},
}
CASE_ALLOWED = ["Confirmed case", "Not a case", "Suspected case"]
checks, na = [], []
NAME_FN = {("linelist", "case_name"): "ll_case_name_format", ("contacts", "from"): "contacts_from_format",
           ("contacts", "to"): "contacts_to_format", ("serosurvey", "contact_name"): "sero_contact_name_format",
           ("serosurvey", "named_by"): "sero_named_by_format"}
n = [0]
def add(dim, sheet, cols, rule, sev, helper, args=None, **kw):
    n[0] += 1
    ck = {"id": f"C{n[0]:03d}", "dimension": dim, "sheet": sheet, "columns": cols, "rule": rule,
          "severity": sev, "helper": helper, "args": args or {}}
    ck.update(kw)
    checks.append(ck)
def NA(dim, sheet, col, reason):
    na.append({"dimension": dim, "sheet": sheet, "column": col, "reason": reason})
geo_ward = {"geojson": {"path": AREAS, "property": "ward"}}
geo_hz = {"geojson": {"path": HZ, "property": "health_zone"}}
geo_pair = {"geojson": {"path": AREAS, "property": ["ward", "health_zone"]}}
def cols_of(sheet, *ks): return [c for c, k in kinds[sheet].items() if k in ks]

# ---------------- D01 structure (every sheet)
for s in kinds:
    add("D01", s, [], "Sheet has the columns the data dictionary lists, and no column mixes cell kinds", "medium",
        "dq_structure", {"wb": {"wb": True}, "sheet": s, "dict_cols": {"dictionary_columns": True}})

# ---------------- D02 representation
for s in kinds:
    ids_ = cols_of(s, "id")
    if ids_:
        add("D02", s, [], "Identifier written in one format (shape only, values never shown)", "medium",
            "dq_formats", {"x": {"col": "$column"}}, for_each=ids_)
    for c in cols_of(s, "name"):
        add("D02", s, [c], "Name written consistently: no extra spaces, not all lower/upper case (values never shown)",
            "low", "custom", function=NAME_FN[(s, c)])
    cats = cols_of(s, "category")
    for c in cats:
        syn = SYN.get("sex") if c in ("sex", "contact_sex") else (SYN.get(c) if s == "linelist" else None)
        args = {"x": {"col": c}}
        extra = {}
        if syn:
            args["synonyms"] = syn
        if s == "linelist" and c == "case_type":
            extra["question"] = ("Is 'discarded' the same as 'Not a case' (ruled out after a negative test)? "
                                 "'negative' is taken as tested negative = Not a case per the briefing.")
        if s == "linelist" and c == "outcome":
            extra["question"] = ("Are 'discharged' and 'alive' the same as 'recovered'? The data dictionary "
                                 "describes date_outcome as date of death or recovery, so only two outcomes are expected.")
        add("D02", s, [c], "One spelling per label (case, spaces, abbreviations, translations)", "high"
            if c in ("case_type", "outcome", "ward", "sex") else "medium", "dq_variants", args, **extra)
    for c in cols_of(s, "category"):
        add("D02", s, [c], "No leading or trailing spaces", "low", "dq_whitespace", {"x": {"col": c}})
    nums = cols_of(s, "number", "count", "coordinate")
    if nums:
        add("D02", s, [], "Numeric field holds only a number (no units or words)", "high", "dq_not_numeric",
            {"x": {"col": "$column"}}, for_each=nums)
    dates = cols_of(s, "date")
    if dates:
        add("D02", s, [], "Date is a real calendar date (Excel date or ISO text)", "high", "dq_bad_date",
            {"x": {"col": "$column"}}, for_each=dates)

# ---------------- D03 validity
allowed = {
 ("linelist", "case_type"): (CASE_ALLOWED, SYN["case_type"]),
 ("linelist", "sex"): (["female", "male"], SYN["sex"]),
 ("linelist", "outcome"): (["recovered", "died"], SYN["outcome"]),
 ("linelist", "vaccination_status"): (["vaccinated", "unvaccinated"], None),
 ("contacts", "contact_sex"): (["female", "male"], SYN["sex"]),
 ("contacts", "status"): (["case", "under_followup", "lost_to_followup", "unknown"], None),
 ("serosurvey", "sex"): (["female", "male"], SYN["sex"]),
 ("serosurvey", "result"): (["positive", "negative"], None),
 ("facilities", "type"): (["referral", "local"], None),
 ("population", "age_group"): (["0-4", "5-14", "15-64", "65+"], None),
}
for (s, c), (al, syn) in allowed.items():
    a = {"x": {"col": c}, "allowed": al, "normalise": True}
    if syn: a["synonyms"] = syn
    add("D03", s, [c], "Label is one of the values the data dictionary allows (spelling variants accepted)",
        "high", "dq_not_in", a)
for s in kinds:
    for c, k in kinds[s].items():
        if k == "category" and c in ("ward", "origin", "destination"):
            add("D03", s, [c], "Ward is one of the 30 wards of areas.geojson (spelling variants accepted)", "high",
                "dq_not_in", {"x": {"col": c}, "allowed": geo_ward, "normalise": True},
                question="Wards not found after normalising (e.g. letter swaps) are typos of a real ward? Fix to nearest ward only when one ward is clearly nearest.")
        elif k == "category" and c == "health_zone":
            add("D03", s, [c], "Health zone is one of the 5 zones of health_zones.geojson", "high",
                "dq_not_in", {"x": {"col": c}, "allowed": geo_hz, "normalise": True})
        elif k == "category" and c == "hospital":
            add("D03", s, [c], "Hospital is one listed in the facilities sheet", "high",
                "dq_not_in", {"x": {"col": c}, "allowed": {"ref": {"sheet": "facilities", "column": "hospital"}},
                              "normalise": True})
    for c in cols_of(s, "number"):
        add("D03", s, [c], "Age between 0 and 110 years", "high", "dq_range",
            {"x": {"col": c}, "min": 0, "max": 110, "extract_number": True})
    for c in cols_of(s, "count"):
        add("D03", s, [c], "Count is not negative", "high", "dq_range", {"x": {"col": c}, "min": 0})
    for c in cols_of(s, "share"):
        add("D03", s, [c], "Share between 0 and 1", "high", "dq_range", {"x": {"col": c}, "min": 0, "max": 1})
    for c in cols_of(s, "flag"):
        add("D03", s, [c], "Flag is TRUE or FALSE", "medium", "dq_not_in",
            {"x": {"col": c}, "allowed": ["TRUE", "FALSE"], "normalise": True})
    for c in cols_of(s, "date"):
        add("D03", s, [c], f"Date between {DMIN} and the data cut-off {END}", "high", "dq_date_range",
            {"x": {"col": c}, "min": DMIN, "max": END})
add("D03", "facilities", ["longitude"], "Longitude between -180 and 180", "medium", "dq_range",
    {"x": {"col": "longitude"}, "min": -180, "max": 180})
add("D03", "facilities", ["latitude"], "Latitude between -90 and 90", "medium", "dq_range",
    {"x": {"col": "latitude"}, "min": -90, "max": 90})

# ---------------- D04 completeness (every column)
for s in kinds:
    add("D04", s, [], "Cell is blank or a placeholder", "medium", "dq_missing", {"x": {"col": "$column"}},
        for_each="all")

# ---------------- D05 dependent completeness
L = "linelist"
add("D05", L, ["outcome", "date_outcome"], "Outcome recorded without outcome date", "medium", "dq_requires",
    {"has": {"col": "outcome"}, "needs": {"col": "date_outcome"}})
add("D05", L, ["date_outcome", "outcome"], "Outcome date without outcome", "medium", "dq_requires",
    {"has": {"col": "date_outcome"}, "needs": {"col": "outcome"}})
add("D05", L, ["hospital", "date_admission"], "Hospital recorded without admission date", "medium", "dq_requires",
    {"has": {"col": "hospital"}, "needs": {"col": "date_admission"}})
add("D05", L, ["date_admission", "hospital"], "Admission date without hospital", "medium", "dq_requires",
    {"has": {"col": "date_admission"}, "needs": {"col": "hospital"}})
add("D05", L, ["date_first_contact", "date_last_contact"], "First contact date without last contact date", "low",
    "dq_requires", {"has": {"col": "date_first_contact"}, "needs": {"col": "date_last_contact"}})
add("D05", L, ["vaccination_status", "date_vaccination"],
    "Vaccinated without vaccination date, or a vaccination date on a record not marked vaccinated", "high",
    "custom", function="ll_vaccination_dependency")
add("D05", "contacts", ["date_last_contact", "date_first_contact"], "Last contact date without first contact date",
    "low", "dq_requires", {"has": {"col": "date_last_contact"}, "needs": {"col": "date_first_contact"}})
add("D05", "vaccinations", ["doses", "date"], "Doses recorded without a date", "medium", "dq_requires",
    {"has": {"col": "doses"}, "needs": {"col": "date"}})
add("D05", "serosurvey", ["result", "date_sampled"], "Result without sampling date", "medium", "dq_requires",
    {"has": {"col": "result"}, "needs": {"col": "date_sampled"}})
add("D05", "alerts", ["investigated", "alerts"], "Investigated count without alert count", "medium", "dq_requires",
    {"has": {"col": "investigated"}, "needs": {"col": "alerts"}})
add("D05", "facilities", ["hospital", "beds"], "Hospital without bed count", "medium", "dq_requires",
    {"has": {"col": "hospital"}, "needs": {"col": "beds"}})
add("D05", "population", ["age_group", "population"], "Age group without population", "medium", "dq_requires",
    {"has": {"col": "age_group"}, "needs": {"col": "population"}})
add("D05", "mobility", ["destination", "share_of_contacts"], "Destination without share", "medium", "dq_requires",
    {"has": {"col": "destination"}, "needs": {"col": "share_of_contacts"}})

# ---------------- D06 uniqueness
for s in kinds:
    add("D06", s, [], "Exact duplicate rows", "high", "dq_dup_exact", {"df": {"sheet_df": True}})
add("D06", L, ["id"], "One alert id per record (normalised: prefix, decimals, padding)", "high", "dq_dup_key",
    {"df": {"sheet_df": True}, "key": "id"})
add("D06", L, ["case_name", "ward", "date_onset"],
    "Near-duplicate records: similar name, same ward and onset date, no conflicting fields", "high",
    "dq_near_dup", {"df": {"sheet_df": True}, "name": "case_name", "block": ["ward", "date_onset"],
                    "threshold": 0.85, "ignore": ["id"]},
    question="Are candidate near-duplicate pairs the same person? (agent default: merge only non-conflicting copies, sharing a normalised id or name+place, via the dq-data-clean staged rules)")
add("D06", "contacts", ["from", "to"], "One row per case-contact pair", "medium", "custom",
    function="contacts_pair_dup")
add("D06", "serosurvey", ["participant_id"], "One participant id per row", "high", "dq_dup_key",
    {"df": {"sheet_df": True}, "key": "participant_id"})
add("D06", "vaccinations", ["date", "ward"], "One row per ward and date", "high", "custom", function="vacc_key_dup")
add("D06", "alerts", ["date", "ward"], "One row per ward and date", "high", "custom", function="alerts_key_dup")
add("D06", "facilities", ["hospital"], "One row per hospital", "high", "dq_dup_key",
    {"df": {"sheet_df": True}, "key": "hospital"})
add("D06", "population", ["ward", "age_group"], "One row per ward and age group", "high", "custom",
    function="pop_key_dup")
add("D06", "mobility", ["origin", "destination"], "One row per origin and destination", "high", "custom",
    function="mob_key_dup")

# ---------------- D07 within-record consistency
orders = [("date_onset", "date_reporting"), ("date_onset", "date_test"), ("date_reporting", "date_test"), ("date_onset", "date_admission"),
          ("date_onset", "date_outcome"), ("date_admission", "date_outcome"),
          ("date_first_contact", "date_last_contact"), ("date_first_contact", "date_onset")]
for e, l in orders:
    add("D07", L, [e, l], f"{e} on or before {l}", "high", "dq_date_order",
        {"earlier": {"col": e}, "later": {"col": l}})
add("D07", L, ["case_type", "date_test"],
    "Confirmed / Not a case have a test date; Suspected (not yet tested) has none", "high", "custom",
    function="ll_class_vs_test")
add("D07", L, ["ward", "health_zone"], "Ward lies in the recorded health zone (areas.geojson)", "high",
    "dq_pair_lookup", {"x": {"col": "ward"}, "y": {"col": "health_zone"}, "ref_pairs": geo_pair})
add("D07", "contacts", ["date_first_contact", "date_last_contact"], "First contact on or before last contact",
    "high", "dq_date_order", {"earlier": {"col": "date_first_contact"}, "later": {"col": "date_last_contact"}})
add("D07", "contacts", ["status", "was_case"], "status 'case' exactly when was_case is TRUE", "medium", "custom",
    function="contacts_status_vs_was_case")
add("D07", "contacts", ["ward", "health_zone"], "Ward lies in the recorded health zone", "high", "dq_pair_lookup",
    {"x": {"col": "ward"}, "y": {"col": "health_zone"}, "ref_pairs": geo_pair})
add("D07", "vaccinations", ["ward", "health_zone"], "Ward lies in the recorded health zone", "high",
    "dq_pair_lookup", {"x": {"col": "ward"}, "y": {"col": "health_zone"}, "ref_pairs": geo_pair})
add("D07", "serosurvey", ["ward", "health_zone"], "Ward lies in the recorded health zone", "high",
    "dq_pair_lookup", {"x": {"col": "ward"}, "y": {"col": "health_zone"}, "ref_pairs": geo_pair})
add("D07", "alerts", ["ward", "health_zone"], "Ward lies in the recorded health zone", "high", "dq_pair_lookup",
    {"x": {"col": "ward"}, "y": {"col": "health_zone"}, "ref_pairs": geo_pair})
add("D07", "alerts", ["alerts", "investigated", "validated"], "validated <= investigated <= alerts", "high",
    "custom", function="alerts_funnel")
add("D07", "facilities", ["hospital", "ward"], "Hospital is named after the ward it is in", "low", "custom",
    function="fac_hospital_ward")
add("D07", "mobility", ["origin", "share_of_contacts"], "Shares of each origin ward sum to 1 (+/- 0.001)",
    "medium", "custom", function="mob_share_sum")
NA("D07", "population", None, "One count per ward and age group; no two fields of one record can disagree "
   "(the ward-level total is compared with areas.geojson under D08).")

# ---------------- D08 cross-sheet consistency
for s in kinds:
    for c in ("ward", "origin", "destination"):
        if c in kinds[s]:
            add("D08", s, [c], "Ward found in areas.geojson (exact spelling)", "high", "dq_lookup",
                {"x": {"col": c}, "ref": geo_ward, "normalise": False})
    if "health_zone" in kinds[s]:
        add("D08", s, ["health_zone"], "Health zone found in health_zones.geojson", "high", "dq_lookup",
            {"x": {"col": "health_zone"}, "ref": geo_hz, "normalise": False})
add("D08", L, ["hospital"], "Hospital found in the facilities sheet", "high", "dq_lookup",
    {"x": {"col": "hospital"}, "ref": {"ref": {"sheet": "facilities", "column": "hospital"}}, "normalise": True})
add("D08", "contacts", ["from"], "Naming case found among line-list names (values never shown)", "medium",
    "dq_lookup", {"x": {"col": "from"}, "ref": {"ref": {"sheet": "linelist", "column": "case_name"}},
                  "normalise": True})
add("D08", "serosurvey", ["named_by"], "Naming case found among line-list names (values never shown)", "medium",
    "dq_lookup", {"x": {"col": "named_by"}, "ref": {"ref": {"sheet": "linelist", "column": "case_name"}},
                  "normalise": True})
add("D08", "serosurvey", ["contact_name"], "Survey participant found among contacts (values never shown)",
    "medium", "dq_lookup", {"x": {"col": "contact_name"}, "ref": {"ref": {"sheet": "contacts", "column": "to"}},
                            "normalise": True})
add("D08", "alerts", ["validated"], "Validated alerts (sum) match the line-list record count of the briefing",
    "medium", "dq_total", {"observed": {"sum": {"column": "validated"}}, "expected": 51673,
                           "label": "sum of validated alerts vs 51,673 line-list records"},
    question="Validated alerts by date of alert include alerts validated after the extract? The difference is expected to reflect reporting lag, not an error.")
add("D08", "population", ["population"], "Census population sum matches areas.geojson population sum", "medium",
    "dq_total", {"observed": {"sum": {"column": "population"}}, "expected": 857900,
                 "label": "population sheet vs areas.geojson (857,900)"})

# ---------------- D09 plausibility
for s in kinds:
    for c in cols_of(s, "number", "count"):
        add("D09", s, [c], "Value beyond 3 IQR of the quartiles", "low", "dq_outlier", {"x": {"col": c}, "k": 3})
    for c in cols_of(s, "share"):
        add("D09", s, [c], "Share beyond 3 IQR (self-mixing shares expected to be high)", "low", "dq_outlier",
            {"x": {"col": c}, "k": 3})
delays = [("date_onset", "date_reporting", 30), ("date_onset", "date_test", 30), ("date_onset", "date_admission", 30),
          ("date_onset", "date_outcome", 60), ("date_first_contact", "date_last_contact", 30),
          ("date_last_contact", "date_onset", 14)]
for a, b, m in delays:
    add("D09", L, [a, b], f"Delay {a} -> {b} over {m} days", "low", "dq_delay",
        {"from": {"col": a}, "to": {"col": b}, "max_days": m})
add("D09", L, ["date_vaccination"], f"Vaccination not before the campaign start {VACC_START}", "medium",
    "dq_date_range", {"x": {"col": "date_vaccination"}, "min": VACC_START, "max": END})
add("D09", "contacts", ["date_first_contact", "date_last_contact"], "Contact period over 30 days", "low",
    "dq_delay", {"from": {"col": "date_first_contact"}, "to": {"col": "date_last_contact"}, "max_days": 30})
add("D09", "contacts", ["date_vaccination"], f"Vaccination not before the campaign start {VACC_START}", "medium",
    "dq_date_range", {"x": {"col": "date_vaccination"}, "min": VACC_START, "max": END})
add("D09", "vaccinations", ["date"], f"Register date not before the campaign start {VACC_START}", "medium",
    "dq_date_range", {"x": {"col": "date"}, "min": VACC_START, "max": END})
NA("D09", "alerts", "date", "Fixed daily grid (one row per ward per day); no second date to form a delay, every day is expected.")
NA("D09", "serosurvey", "date_sampled", "No contact date in the sheet to form the 2-4 week sampling delay; range is checked under D03/D10.")

# ---------------- D10 timeliness and truncation
add("D10", L, ["date_onset", "date_reporting"], "Onset-to-reporting delay over 14 days (reporting lag)", "medium",
    "dq_delay", {"from": {"col": "date_onset"}, "to": {"col": "date_reporting"}, "max_days": 14})
add("D10", L, ["date_reporting"], "Reported after the data cut-off", "high", "dq_date_range",
    {"x": {"col": "date_reporting"}, "min": DMIN, "max": END})
add("D10", "contacts", ["date_last_contact"], "Contact dated after the data cut-off", "high", "dq_date_range",
    {"x": {"col": "date_last_contact"}, "min": DMIN, "max": END})
add("D10", "vaccinations", ["date"], "Register dated after the data cut-off", "high", "dq_date_range",
    {"x": {"col": "date"}, "min": DMIN, "max": END})
add("D10", "serosurvey", ["date_sampled"], "Sample dated after the data cut-off", "high", "dq_date_range",
    {"x": {"col": "date_sampled"}, "min": DMIN, "max": END})
add("D10", "alerts", ["date"], "Alert dated after the data cut-off", "high", "dq_date_range",
    {"x": {"col": "date"}, "min": DMIN, "max": END})
for s in ("facilities", "population", "mobility"):
    NA("D10", s, None, "Reference sheet without dates; timeliness does not apply.")

# ---------------- D11 agreement with the briefing
ct = lambda lab: {"count_where": {"column": "case_type", "values": [lab] + SYN["case_type"][lab]}}
add("D11", L, [], "Records in the line list vs briefing 51,673", "high", "dq_total",
    {"observed": {"count_rows": True}, "expected": 51673, "label": "line-list records"})
add("D11", L, ["case_type"], "Confirmed cases vs briefing 8,642", "high", "dq_total",
    {"observed": ct("Confirmed case"), "expected": 8642, "label": "confirmed"})
add("D11", L, ["case_type"], "Not a case vs briefing 41,103", "high", "dq_total",
    {"observed": ct("Not a case"), "expected": 41103, "label": "not a case"})
add("D11", L, ["case_type"], "Suspected cases vs briefing 1,928", "high", "dq_total",
    {"observed": ct("Suspected case"), "expected": 1928, "label": "suspected"})
add("D11", L, ["outcome", "case_type"], "Deaths among alerts not ruled out vs briefing 122", "high", "custom",
    function="ll_deaths_not_ruled_out")
add("D11", L, ["date_onset", "case_type"], "Earliest confirmed onset vs briefing 6 March 2026", "medium", "custom",
    function="ll_earliest_confirmed_onset")
add("D11", L, ["ward"], "Distinct ward spellings vs briefing 30 wards", "medium", "dq_total",
    {"observed": {"count_distinct": {"column": "ward"}}, "expected": 30, "label": "distinct ward values"})
add("D11", "population", ["population"], "Census population vs briefing 858,000", "medium", "dq_total",
    {"observed": {"sum": {"column": "population"}}, "expected": 858000, "label": "population sheet total"})

# ---------------- D12 personal data
for s in kinds:
    idn = cols_of(s, "id", "name")
    if idn:
        add("D12", s, [], "Column identifies people (values never shown)", "high", "dq_identifying",
            {"x": {"col": "$column"}}, for_each=idn)

spec = {"context": {"workbook": WB, "briefing": "README.md", "study_start": START, "data_end": END},
        "columns": columns, "checks": checks, "not_applicable": na}
out = os.path.join(RUN, "02_quality/dq_checks.json")
json.dump(spec, open(out, "w"), indent=1)
print(f"wrote {out}: {len(checks)} checks, {len(na)} not-applicable")
