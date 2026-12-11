#!/usr/bin/env python3
"""Generate 03_dates/date_rules.json (dq-date-flags step 3) for Scenario B. Run from project root."""
import json, os, sys

RUN = sys.argv[1] if len(sys.argv) > 1 else "runs/scenario-b-analysis/run-20261211-0854/01_data_management"
dq = json.load(open(os.path.join(RUN, "02_quality/dq_checks.json")))
ctx = dq["context"]
END, DMIN, VSTART = ctx["data_end"], "2026-03-01", "2026-03-24"
SC = {"linelist": "LL", "contacts": "CT", "vaccinations": "VX", "serosurvey": "SS", "alerts": "AL"}
short = lambda c: c.replace("date_", "").upper()

ident = [{"sheet": c["sheet"], "column": c["column"]} for c in dq["columns"] if c["kind"] in ("id", "name")]
PH = ["NA", "N/A", "unknown", "none", "-", ""]
def dc(sheet, col, allow_blank, storage, mn=DMIN, sev=None):
    return {"sheet": sheet, "column": col, "min_date": mn, "max_date": END, "expected_storage": storage,
            "allow_blank": allow_blank, "missing_severity": sev or ("low" if allow_blank else "medium"),
            "placeholders": PH}
date_columns = [
    # linelist dates are stored as ISO text throughout -> expected_storage "any" (text storage is uniform, not an error)
    dc("linelist", "date_onset", False, "any"),
    dc("linelist", "date_reporting", False, "any"),
    dc("linelist", "date_test", True, "any"),          # blank until tested (Suspected cases)
    dc("linelist", "date_admission", True, "any"),     # only hospitalised
    dc("linelist", "date_outcome", True, "any"),       # blank = pending
    dc("linelist", "date_first_contact", True, "any"), # only when a source case is known
    dc("linelist", "date_last_contact", True, "any"),
    dc("linelist", "date_vaccination", True, "date", VSTART),  # campaign began 24 March 2026
    dc("contacts", "date_first_contact", False, "date"),
    dc("contacts", "date_last_contact", True, "date"),   # may be ongoing exposure
    dc("contacts", "date_vaccination", True, "date", VSTART),
    dc("vaccinations", "date", False, "date", VSTART),
    dc("serosurvey", "date_sampled", False, "date"),
    dc("alerts", "date", False, "date"),
]
def dep(sheet, a, b, sev, rule, q=None):
    d = {"id": f"DEP_{SC[sheet]}_{a.upper()}_{b.upper()}", "sheet": sheet, "if_present": a, "requires": b,
         "severity": sev, "rule": rule}
    if q: d["question"] = q
    return d
dependent_rules = [
    dep("linelist", "outcome", "date_outcome", "medium", "An outcome (death or recovery) needs its date"),
    dep("linelist", "date_outcome", "outcome", "medium", "An outcome date needs the outcome it dates"),
    dep("linelist", "hospital", "date_admission", "medium", "A hospital needs its admission date"),
    dep("linelist", "date_admission", "hospital", "medium", "An admission date needs the hospital"),
    dep("linelist", "date_first_contact", "date_last_contact", "low", "A contact period needs its end"),
    dep("linelist", "date_vaccination", "vaccination_status", "medium", "A vaccination date needs the vaccination status"),
    dep("contacts", "date_first_contact", "date_last_contact", "low",
        "A contact period needs its end", "Is a blank last-contact date an ongoing exposure (still under follow-up)?"),
    dep("serosurvey", "result", "date_sampled", "medium", "A serology result needs its sampling date"),
]
def order(sheet, e, l, q=None):
    d = {"id": f"ORD_{SC[sheet]}_{short(e)}_{short(l)}", "sheet": sheet, "earlier": e, "later": l,
         "severity": "high", "rule": f"{l} must not precede {e}"}
    if q: d["question"] = q
    return d
order_rules = [order("linelist", "date_onset", "date_reporting"), order("linelist", "date_onset", "date_test"),
               order("linelist", "date_reporting", "date_test",
                     "Briefing: investigated alerts are validated, then tested; is a test before the investigation/entry date ever genuine?"),
               order("linelist", "date_onset", "date_admission"), order("linelist", "date_onset", "date_outcome"),
               order("linelist", "date_admission", "date_outcome"),
               order("linelist", "date_first_contact", "date_last_contact"),
               order("linelist", "date_first_contact", "date_onset"),
               order("contacts", "date_first_contact", "date_last_contact")]
allowed_inversions = [
    {"sheet": "linelist", "first": "date_onset", "second": "date_last_contact",
     "reason": "Contact with the source case can continue after the case's own symptom onset (household exposure)."},
    {"sheet": "linelist", "first": "date_outcome", "second": "date_reporting",
     "reason": "Mild alerts can recover before they are investigated and entered in the line list."},
    {"sheet": "linelist", "first": "date_admission", "second": "date_reporting",
     "reason": "Hospital admission often precedes investigation/entry of the alert."},
    {"sheet": "linelist", "first": "date_outcome", "second": "date_test",
     "reason": "Alerts (most are other illnesses) can recover before their sample is tested."},
    {"sheet": "linelist", "first": "date_onset", "second": "date_vaccination",
     "reason": "vaccination_status is 'at any time before the extract': doses after illness onset are expected."},
    {"sheet": "contacts", "first": "date_last_contact", "second": "date_vaccination",
     "reason": "Reactive vaccination of contacts happens after exposure."},
]
def delay(sheet, a, b, m, cat, sev):
    return {"id": f"DLY_{SC[sheet]}_{short(a)}_{short(b)}_{m}", "sheet": sheet, "from": a, "to": b, "max_days": m,
            "category": cat, "severity": sev, "rule": f"Delay from {a} to {b} exceeds {m} days"}
delay_rules = [
    delay("linelist", "date_onset", "date_reporting", 30, "plausibility", "medium"),
    delay("linelist", "date_onset", "date_test", 30, "plausibility", "medium"),
    delay("linelist", "date_onset", "date_admission", 30, "plausibility", "medium"),
    delay("linelist", "date_onset", "date_outcome", 60, "plausibility", "low"),
    delay("linelist", "date_admission", "date_outcome", 60, "plausibility", "low"),
    delay("linelist", "date_first_contact", "date_last_contact", 30, "plausibility", "low"),
    delay("linelist", "date_last_contact", "date_onset", 14, "plausibility", "medium"),
    delay("contacts", "date_first_contact", "date_last_contact", 30, "plausibility", "low"),
    delay("linelist", "date_onset", "date_reporting", 14, "timeliness_truncation", "low"),
    delay("linelist", "date_reporting", "date_test", 7, "timeliness_truncation", "low"),
]
def heap(sheet, col, mx, ratio=1.5):
    return {"id": f"HEP_{SC[sheet]}_{short(col)}", "sheet": sheet, "column": col, "window_days": 7,
            "ratio_threshold": ratio, "min_excess": mx, "severity": "medium",
            "rule": "Daily count spikes sharply above surrounding days (possible batch-entry date)"}
# min_excess ~25% of the typical daily volume of each column (date_overview.md)
heaping_rules = [heap("linelist", "date_onset", 250), heap("linelist", "date_reporting", 250),
                 heap("linelist", "date_test", 250), heap("linelist", "date_outcome", 250),
                 heap("linelist", "date_admission", 25), heap("linelist", "date_first_contact", 10),
                 heap("linelist", "date_last_contact", 10), heap("linelist", "date_vaccination", 60),
                 heap("contacts", "date_first_contact", 75), heap("contacts", "date_last_contact", 75)]
diag = []
for e, l in [("date_onset", "date_reporting"), ("date_onset", "date_test"), ("date_onset", "date_admission"),
             ("date_onset", "date_outcome")]:
    diag.append({"id": f"DIAG_LL_SWAP_{short(e)}_{short(l)}", "sheet": "linelist", "kind": "swap_candidate",
                 "col_a": e, "col_b": l,
                 "rule": f"Check whether swapping {e} and {l} resolves all order_rules on the row"})
for h in heaping_rules:
    rel = [o["id"] for o in order_rules if o["sheet"] == h["sheet"] and h["column"] in (o["earlier"], o["later"])]
    if rel:
        diag.append({"id": f"DIAG_{SC[h['sheet']]}_HEAP_{short(h['column'])}", "sheet": h["sheet"],
                     "kind": "heaping_conflict", "heaping_rule": h["id"], "order_rules": rel,
                     "rule": "Check whether order conflicts sit on a statistically detected heap day"})
not_applicable = [
    {"scope": "heaping", "sheet": "vaccinations", "column": "date",
     "reason": "Fixed daily summary grid (one row per ward per day); daily counts are constant by design."},
    {"scope": "heaping", "sheet": "alerts", "column": "date",
     "reason": "Fixed daily summary grid (one row per ward per day); daily counts are constant by design."},
    {"scope": "heaping", "sheet": "serosurvey", "column": "date_sampled",
     "reason": "Scheduled survey bleeds (2-4 weeks after last contact, before the extract): clustering of sampling days is by design."},
    {"scope": "heaping", "sheet": "contacts", "column": "date_vaccination",
     "reason": "Campaign vaccination days are operational bursts limited by daily vaccine supply, not individual event dates."},
]
spec = {"context": {"workbook": ctx["workbook"], "study_start": ctx["study_start"], "data_end": END,
                    "policy": "flag_only", "dq_checks": os.path.join(RUN, "02_quality/dq_checks.json")},
        "identifying_columns": ident, "date_columns": date_columns, "dependent_rules": dependent_rules,
        "order_rules": order_rules, "allowed_inversions": allowed_inversions, "delay_rules": delay_rules,
        "heaping_rules": heaping_rules, "diagnostic_patterns": diag, "not_applicable": not_applicable}
out = os.path.join(RUN, "03_dates/date_rules.json")
json.dump(spec, open(out, "w"), indent=1)
print("wrote", out)
