"""Independent, simple data prep for crude QA checks (no model code shared).
Reads the processed workbook, drops all PII columns, removes exact duplicate rows
(on all non-PII fields + id), writes aggregate-ready case-level CSV without identifiers."""
import pandas as pd, sys
wb = "data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx"; out = sys.argv[1]
ll = pd.read_excel(wb, sheet_name="linelist")
n0 = len(ll)
ll = ll.drop_duplicates()                       # exact full-row duplicates (incl. id)
n1 = len(ll)
ll = ll.drop_duplicates(subset=[c for c in ll.columns if c not in ("id",)])  # same record, different id
n2 = len(ll)
ll = ll.drop(columns=["id", "case_name"])
ll["outcome"] = ll["outcome"].astype("string").str.strip().str.lower()
ll["case_type"] = ll["case_type"].astype("string").str.strip()
ll.to_csv(f"{out}/linelist_crude.csv", index=False)
conf = ll[ll.case_type.str.lower().str.startswith("confirmed")]
conf.to_csv(f"{out}/confirmed_crude.csv", index=False)
with open(f"{out}/prep_log.txt", "w") as f:
    f.write(f"rows read {n0}; after exact-duplicate removal {n1}; after duplicate-ignoring-id removal {n2}\n")
    f.write(ll.case_type.value_counts(dropna=False).to_string()+"\n")
    f.write("outcome among not ruled out:\n"+ll[~ll.case_type.str.lower().str.startswith("not")].outcome.value_counts(dropna=False).to_string()+"\n")
print(open(f"{out}/prep_log.txt").read())
