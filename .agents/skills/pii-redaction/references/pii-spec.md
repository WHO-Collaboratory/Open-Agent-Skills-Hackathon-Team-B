# PII redaction specification (version 1.0)

The contract every redaction script must meet, in any language. Two scripts written from this page, given the same input files and the same key, must produce **byte-identical redacted CSV files** and the same `_pii_columns.csv`. Their vaults differ (each uses a random IV) but must decrypt to the same plaintext table.

Where this page says "must", a script that does otherwise is wrong and has to be fixed before its output is used.

## 1. Settings

| Setting | Default | Meaning |
|---|---|---|
| mode | required | `scan`, `redact`, `verify` or `decrypt` (section 10) |
| source | `outputs/09_pii` | A dataset folder, or a folder of dataset folders, holding copies made for redaction (from `outputs/08_dedup` in pipeline mode, from `outputs/02_extract` standalone). The script never redacts files in `outputs/02_extract` or `data-scenario-B/` |
| key file | `$PII_VAULT_KEY_FILE`, else `~/.pii-vault/<project folder name>.key` | The vault key (section 5). Must be outside the project folder |
| out | none | `decrypt` only: where restored files go. Must be outside the project folder |

Command line: `<mode> [source] [--key-file FILE] [--out DIR]`, run from the project root. Every path a script writes into a file is relative to the project root, uses forward slashes, and writes the home folder as `~`.

A **dataset folder** directly holds at least one `.csv` file whose name does not start with `.` or `_`. If the source is not one, process each subfolder of it that is one (names not starting with `.` or `_`, sorted by code point).

**Data files** are the `.csv` files directly in the dataset folder whose names do not start with `.` or `_`, sorted by code point. The **file stem** is the name without `.csv`. A file named `data_dictionary.csv` (any case) with the columns `sheet`, `column` and `description` is the **data dictionary**. It is used as evidence for classification and is never redacted.

## 2. Reading CSV files

- Read every value as text, exactly as stored: no trimming, no type conversion. An empty field is an empty string, never a missing value. The text `NA` is a value.
- **Canonical check:** write the parsed table back with the rules of section 9. If the bytes differ from the file, add warning `csv.not_canonical` for that file. Redaction still runs, but restoring gives the same values, not the same bytes.
- A file whose first header is `pii_key` is **already redacted**. It is classified (section 4) but never redacted again.
- A file that cannot be read: error `file.read_failed` for it, and carry on with the other files.

## 3. Classes and actions

| Class | Holds | Action | Token prefix | Normalisation |
|---|---|---|---|---|
| `person_name` | names of people (cases, contacts, relatives, health workers) | pseudonymise | `PER` | name |
| `phone` | phone numbers | pseudonymise | `TEL` | phone |
| `email` | e-mail addresses | pseudonymise | `EML` | email |
| `address` | personal street address, house number, postal code | pseudonymise | `ADR` | name |
| `national_id` | national ID, passport, voter, insurance or licence numbers | pseudonymise | `NID` | id |
| `record_identifier` | row identifiers in a person-level file (`id`, `patient_id`, `participant_id`) | pseudonymise | `REC` | id |
| `date_of_birth` | dates of birth | remove | | |
| `personal_location` | GPS coordinates in a person-level file | remove | | |
| `free_text` | notes, comments, remarks in a person-level file | remove | | |
| `geography` | country, province, region, district, health zone, ward, village | keep | | |
| `facility` | hospital, health facility, clinic, laboratory, and coordinates in a file that is not person-level | keep | | |
| `quasi_identifier` | age, sex, dates of events, occupation, in a person-level file | keep, listed in the report | | |
| `other` | everything else | keep | | |
| `row_key` | the `pii_key` column of an already redacted file | keep | | |

**Geography and facility names are never personal data** in this project. Personal addresses, phone numbers and e-mail addresses always are.

A column is **redacted** when its action is `pseudonymise` (each value replaced by a token, section 5) or `remove` (each value replaced by an empty field). The originals of every redacted cell go into the vault.

## 4. Classifying a column

**Header tokens:** insert a break between a lower-case letter or digit and a following upper-case letter, lower-case the ASCII letters `A` to `Z`, then split on every character that is not `a` to `z` or `0` to `9`. Drop empty pieces. `contact_Name` and `contactName` both give `contact`, `name`.

**Description:** the `description` of the data dictionary row whose `sheet` equals the file stem and whose `column` equals the header (both compared case-insensitively), lower-cased. Empty if there is none.

**Word lists.** Header lists match whole tokens. Description lists are regular expressions matched with word boundaries on the lower-cased description.

| List | Header tokens | Description words |
|---|---|---|
| GEO | country province state region county district subdistrict zone area ward commune municipality village locality territory chiefdom parish subcounty settlement neighbourhood neighborhood adm0 to adm4, admin0 to admin4 | country, province, region, district, health zone / health-zone, health area / health-area, ward, village, commune, municipality, territory, county |
| FACILITY | hospital facility clinic centre center lab laboratory site pharmacy | hospital, health facility, facility, clinic, health centre / health center, laboratory |
| NAME | name names fname lname mname firstname lastname surname forename fullname nom prenom postnom | name, names, surname, forename, first name, last name, full name |
| PHONE | phone telephone tel mobile cellphone msisdn whatsapp gsm | phone, telephone, mobile number, cellphone / cell phone, msisdn |
| EMAIL | email mail | email, e-mail |
| ADDRESS | address addr street avenue house postal postcode zip zipcode plot | address, street, house number, postal code, post code, zip code |
| NATID | nin nid passport ssn cni voter insurance licence license; or both `national` and `id`; or both `card` and `id` | national id, national identity, identity card, id card, passport, social security, insurance number, voter card |
| DOB | dob birthdate birthday; or both `birth` and `date` | date of birth, birth date, birthdate |
| FREE_TEXT | note notes comment comments remark remarks observation observations freetext specify | free text, comment, comments, note, notes, remark, remarks |
| COORD | lat latitude lon long lng longitude gps coordinates coord coords | |
| ID | the last token is id uid uuid guid mrn or epid | identifier |
| PERSON | | person, people, patient, case, contact, participant, respondent, individual, child, mother, father, parent, guardian, worker, vaccinee, member |
| QUASI | age sex gender occupation profession job ethnicity ethnic religion nationality pregnant pregnancy date | |

A **direct identifier** is a column that steps 3 or 6 below would class `person_name`, `phone`, `email`, `address`, `national_id` or `date_of_birth`, or that a person classed so. A file is **person-level** if it has a direct identifier, or one column whose tokens include `age` and another whose tokens include `sex` or `gender`.

**Value statistics,** on the non-empty values with padding trimmed (padding: space, tab, CR, LF, U+00A0). Shares are of the non-empty values, 0 when there are none.

| Statistic | A value counts when it |
|---|---|
| `email_share` | matches `^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$` |
| `phone_share` | matches `^(\+\|00)?[0-9][0-9 ().-]{6,18}[0-9]$`, holds 8 to 15 digits, and is not a date (`^[0-9]{4}[-/.][0-9]{1,2}[-/.][0-9]{1,2}$` or `^[0-9]{1,2}[-/.][0-9]{1,2}[-/.][0-9]{4}$`) or a decimal (`^-?[0-9]+\.[0-9]+$`) |
| `name_share` | is two to five words of letters separated by single spaces, each word a letter followed by letters, `'`, `’`, `.` or `-` (letters: any Unicode letter) |
| `date_share` | starts with `[0-9]{4}-[0-9]{2}-[0-9]{2}` |
| `embedded_contact_cells` | (counted on the raw cell) contains `[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}` or `(\+\|00)[0-9][0-9 ().-]{6,18}[0-9]` anywhere |

`distinct` is the number of distinct non-empty values, exactly as stored.

**Rules, in order. The first that matches decides.** The `rule` label goes into `_pii_columns.csv`.

1. The header is `pii_key` in an already redacted file: `row_key` (rule `row_key`).
2. The column has a row in the existing `_pii_columns.csv` whose `decided_by` is not `auto`, and that row is valid (section 11): use its class and action (rule `person_decision`).
3. Header in ADDRESS: `address` (`header:address`). Address beats geography, so `home_village_address` is an address.
4. Header in COORD: `personal_location` if the file is person-level, else `facility` (`header:coordinates`).
5. Header in GEO: `geography` (`header:geography`). Header in FACILITY: `facility` (`header:facility`).
6. Header in NAME, PHONE, EMAIL, NATID, DOB, in that order: the matching class (`header:name`, `header:phone`, `header:email`, `header:national_id`, `header:date_of_birth`). Header in FREE_TEXT: `free_text` if person-level, else `other` (`header:free_text`).
7. Description in NAME, unless it also matches GEO or FACILITY and does not match PERSON: `person_name` (`dictionary:name`). Then description in PHONE, EMAIL, ADDRESS, NATID, DOB, in that order (`dictionary:<class>`). Description in FREE_TEXT and the file is person-level: `free_text`.
8. The header is not in QUASI, and the description is in GEO: `geography`; in FACILITY: `facility` (`dictionary:geography`, `dictionary:facility`). So `date_admission`, "Date of hospital admission", is not a facility.
9. Header in ID, or description in ID, and the file is person-level: `record_identifier` (`header:id` or `dictionary:identifier`).
10. `email_share` at least 0.2: `email` (`values:email`). `phone_share` at least 0.2: `phone` (`values:phone`). At least 20 non-empty values, `name_share` at least 0.6 and `distinct` at least half the non-empty values: `person_name` (`values:name_shape`).
11. The file is person-level, and the header is in QUASI or `date_share` is at least 0.8: `quasi_identifier` (`header:quasi` or `values:dates`).
12. Otherwise `other` (`default`).

**Confidence:** `person` for rule 2; `low` for rule 10; `medium` for rule 9; `high` for rules 1, 3 to 8 and 11; `-` for rule 12.

**Checks on kept columns** (action `keep`, class not `row_key`):

- `embedded_contact_cells` above 0: warning `kept_column.embedded_contact` with the count. These cells are not redacted automatically.
- **Leak check:** collect the original values of every `person_name`, `phone`, `email`, `address` and `national_id` column that is available (from files not yet redacted, and from the vault when it is opened), normalised as names (section 5), keeping those of 3 characters or more. Count the cells of each kept column whose name-normalised value is in that set. Above 0: warning `kept_column.value_from_redacted_column` with the count.

## 5. Keys, normalisation and tokens

**Key file:** base64 of 32 random bytes from a cryptographic generator, then a newline. Nothing else. `redact` creates it when it is missing: folder mode 700, file mode 600. A key file inside the project folder is refused (error `key.inside_project`). A key that does not decode to 32 bytes is refused (`key.invalid`). Never print or log the key.

**Derived keys** (K is the 32-byte key, labels are ASCII):

- `k_tok = HMAC-SHA256(K, "pii-redaction/v1/token")`
- `k_enc = HMAC-SHA256(K, "pii-redaction/v1/encrypt")`
- `k_mac = HMAC-SHA256(K, "pii-redaction/v1/mac")`
- `key_id` = the first 16 lower-case hex characters of `HMAC-SHA256(K, "pii-redaction/v1/key-id")`. It names the key without revealing it.

**Normalisation:**

- name: trim padding, replace each run of padding inside by one space, lower-case (Unicode simple lower case).
- phone: trim padding. Starts with `+` or `00`: the result starts with `+`. Then all digits, in order, with a leading `00` dropped.
- email: trim padding, lower-case.
- id: trim padding.

**Token:** `<prefix>-<first 12 lower-case hex characters of HMAC-SHA256(k_tok, UTF-8(domain) + 0x1F + UTF-8(normalised value))>`. The domain is the class name, except for `record_identifier`, whose domain is `record_identifier:<file stem>.<column>`. So the same name gets the same token in every file and every run with the same key, which keeps the name links between files. Record identifiers only match within their own column.

- An empty value stays empty. A value that normalises to empty becomes empty, and its original still goes into the vault.
- **Collisions:** if two different normalised values of one domain get the same token, add error `token.collision` and write nothing for the dataset.

## 6. Row key

Every file that has a redacted column gets a new first column `pii_key`. Data row *i* (counted from 1) gets `<file stem>-<i>`, with *i* zero-padded to at least 6 digits. It is unique in the dataset folder and carries no personal data. Files with no redacted column are not changed.

## 7. Vault plaintext

A CSV (section 9) with the header `file,pii_key,column,class,action,token,value`: one row for each cell of a redacted column whose original value is not empty. `token` is what the redacted file holds (empty for `remove`). `value` is the original, exactly as stored. Rows are sorted by file (code point), then row number, then column position. The CSV bytes are then compressed with zlib (RFC 1950, default level).

## 8. Vault file `_pii_vault.enc.json`

One per dataset folder. UTF-8 JSON, indented by 2 spaces:

| Field | Value |
|---|---|
| `format` | `"pii-vault"` |
| `version` | `1` |
| `dataset` | the dataset folder name |
| `vault_id` | `<dataset>@<run_id>` |
| `created_utc` | `YYYY-MM-DDTHH:MM:SSZ` |
| `key_id` | section 5 |
| `algorithm` | `"AES-256-CBC/PKCS7 + HMAC-SHA256, encrypt-then-MAC"` |
| `compression` | `"zlib"` |
| `files` | per redacted file, sorted by name: `file`, `sha256` (of the redacted CSV as written), `rows`, `redacted_columns` (always an array, in column order) |
| `entries` | the number of plaintext rows |
| `iv`, `ciphertext`, `tag` | base64, no line breaks |

**Sealing:** `iv` = 16 random bytes. `ciphertext = AES-256-CBC(k_enc, iv, PKCS#7 padding(compressed plaintext))`. `tag = HMAC-SHA256(k_mac, AAD + iv + ciphertext)`, where AAD is the UTF-8 of these lines, each ending in `\n`: `pii-vault/1`, the dataset, the vault id, the key id, the created time, then `<file>:<sha256>` for each item of `files` in order.

**Opening:** check that `key_id` is the key's (else error `vault.wrong_key`), recompute the tag and compare it before decrypting (else error `vault.tag_mismatch`: the file was changed or damaged), then decrypt, decompress and parse.

**Merging:** when the folder already has a vault and some files are redacted now, open it (an error stops the dataset), drop its entries and `files` items for the files redacted now, keep the rest, add the new entries, sort, and seal it again with a new IV and vault id. A kept file whose SHA-256 no longer matches gets warning `vault.file_changed`.

## 9. CSV format

The same as the extraction step:

- UTF-8 without a byte order mark. Comma delimiter. Every line, including the last, ends with a single LF.
- A field is quoted with `"` if, and only if, it contains a comma, a double quote, a CR or an LF. Double quotes inside are doubled. No other field is quoted.
- Every row has as many fields as the header.

## 10. Modes

**scan.** Classify every column of every data file (section 4). Write `_pii_columns.csv` (section 11) and `_pii_report.md` (section 12). Change nothing else. No key needed. Status `scanned`.

**redact.**

1. Classify, as in scan.
2. The **targets** are data files not already redacted that have a redacted column. None: status `unchanged` if some file is already redacted (write nothing), else `no_pii` (write the columns file and report).
3. Load the key, creating it if missing. Open the existing vault, if any (section 8, merging).
4. Build each redacted table, its tokens and its vault rows. Check for collisions over all domains.
5. **Round trip, in memory, before writing:** seal the vault, open it again, restore every target from its redacted table and the opened entries, and check that the result equals the original table exactly. Any difference: error `roundtrip.failed`, write nothing.
6. Write the vault first, then each redacted CSV, each to a temporary file in the same folder that is then renamed over the target. Then `_pii_columns.csv`, `_pii_report.md`, `_pii_wiki_entry.md` and the run log line. Status `redacted`, or `partial` if a file could not be read.

**verify.** Needs the key. Open the vault and check, counting failures as errors:

- each item of `files`: the file exists, its SHA-256 matches, its first header is `pii_key`, its row count matches;
- every already redacted file in the folder is listed in `files`;
- each vault row: its `pii_key` and column exist, the redacted cell holds its token (or is empty for `remove`), and the token equals one recomputed from the value;
- each redacted column: every non-empty cell has a vault row, and `remove` columns are empty;
- the leak check of section 4 on kept columns (warnings);
- data files not redacted yet that have a redacted column (warning `file.not_redacted`).

Status `verified` when there are no errors, else `verify_failed`. Writes only the run log line.

**decrypt.** Needs the key and `--out`, which must be outside the project folder (else error `out.inside_project`). Open the vault. For each file in it, restore the original table (drop `pii_key`, put each vault value back in its cell) and write it to `<out>/<dataset>/<file>`. Also write the vault table to `<out>/<dataset>/_pii_vault.csv`. Create files with mode 600. Print paths only. Status `decrypted`.

## 11. `_pii_columns.csv`

One row per column of each data file (not the dictionary), in file order then column order. Columns:

`file, column, class, action, confidence, decided_by, rule, non_empty, distinct, email_share, phone_share, name_share, date_share, embedded_contact_cells`

Shares have 3 decimals (`0.000`). `decided_by` is `auto` for the script's decisions. **A person changes a decision** by editing `class` and `action` and putting their name in `decided_by`. Such a row is valid when `class` is a class of section 3 and `action` is `keep`, `remove`, or `pseudonymise` for a class that has a token prefix. An invalid row gets error `decision.invalid` and the automatic decision is used.

## 12. Report `_pii_report.md`

For people. Never quote a cell value. It gives:

- run name (`YYYY-MM-DD HH:MM UTC: <dataset>`), mode, status, files with personal data, columns and cells redacted, vault entries and key id;
- a table of redacted columns: file, column, class, action, what it is replaced with, cells, distinct values, how it was detected, and whether the file is redacted now, already redacted, or still to redact;
- columns kept because they are geography or facility, by file;
- quasi-identifiers kept, by file, with the warning that together they can single a person out;
- **Needs attention:** every error and warning in plain words; classifications of low confidence; record identifiers that were pseudonymised (a person should confirm);
- a table of files: rows, state, SHA-256 of the redacted file;
- how to verify and decrypt, with the commands.

## 13. Run log

`_pii_redaction_log.csv` in the parent folder of the dataset folders. One line per dataset per run, header written when the file is created:

`run_id, run_name, dataset, mode, status, files_scanned, files_redacted, columns_redacted, cells_redacted, vault_entries, errors, warnings, key_id, language, script_sha256`

`run_id` is the run's UTC start time, `YYYYMMDDTHHMMSSZ`.

## 14. Wiki entry `_pii_wiki_entry.md`

Written by `redact` when the status is `redacted` or `partial`. A `###` heading with the run name, then bullet points: status and counts with the data extract date (from a `YYYY-MM-DD` in the dataset name); the **table of redacted fields** (file, column, what it holds, replaced with, cells); columns kept as geography or facility; quasi-identifiers kept; needs attention; the vault path and key id, the report path and the script. Counts and names of files and columns only.

## 15. Script header

The script starts with a comment naming: the skill and spec version (`pii-redaction`, 1.0) and the date it was written; the language and libraries; the path of this specification; the usage lines.

## 16. Conformance

Check a new or changed script with all of these before its output is used:

1. `verify` passes straight after `redact`.
2. `decrypt` to a folder outside the project gives files byte-identical to the CSVs before redaction (for canonical input). Compare with a fresh extraction written outside the project.
3. `redact` run again reports `unchanged` and rewrites nothing (same SHA-256 for every file in the folder).
4. A script in a second language, with the same key, recomputes the same tokens from the decrypted vault values.
5. Changing one byte of the vault's `ciphertext` makes `verify` fail with `vault.tag_mismatch`.
6. No cell value appears in the console output, report, columns file, run log or wiki entry.
