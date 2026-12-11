# ==============================================================================
# Format-Agnostic Outbreak Surveillance Data Loader
# Supports: CSV, TSV, TXT (and .gz), Excel (.xlsx/.xls/.xlsm), Parquet (.parquet/.pq),
# Feather/IPC (.feather/.ipc), JSON / NDJSON (.json/.ndjson/.jsonl), SQLite
# (.sqlite/.sqlite3/.db), DuckDB (.duckdb), R (.rds/.rdata/.rda), Stata (.dta),
# SPSS (.sav/.zsav), SAS (.sas7bdat), ZIP archives (.zip), and mixed-format dirs.
# Privacy guardrail: Never prints personal identifier values during discovery.
# ==============================================================================

suppressPackageStartupMessages(library(data.table))

SUPPORTED_TABULAR_EXTS <- c(
  "csv", "tsv", "txt", "gz", "parquet", "pq", "feather", "ipc",
  "json", "ndjson", "jsonl", "rds", "dta", "sav", "zsav", "sas7bdat"
)
SUPPORTED_CONTAINER_EXTS <- c("xlsx", "xls", "xlsm", "sqlite", "sqlite3", "db", "duckdb", "zip", "rdata", "rda")
ALL_SUPPORTED_EXTS <- c(SUPPORTED_TABULAR_EXTS, SUPPORTED_CONTAINER_EXTS)

ROLE_PATTERNS <- list(
  linelist     = "(linelist|line[_-]?list|cases|case[_-]?list|patients|surveillance)",
  alerts       = "(alert|syndromic|signal)",
  vaccinations = "(vacc|immuniz|doses|campaign)",
  contacts     = "(contact|tracing|pairs)",
  serosurvey   = "(sero|antibody|serology)",
  facilities   = "(facilit|hospital|clinic|beds|capacity)",
  population   = "(pop|demograph|census|denominat)",
  mobility     = "(mobil|commut|od[_-]?matrix|travel|movement|flow)"
)

get_ext_lower <- function(p) {
  bn <- tolower(basename(p))
  if (grepl("\\.(csv|tsv|txt)\\.gz$", bn)) return("gz")
  if (!grepl("\\.", bn)) return("")
  sub("^.*\\.", "", bn)
}

strip_labelled <- function(df) {
  for (nm in names(df)) {
    v <- df[[nm]]
    if (inherits(v, "haven_labelled") || inherits(v, "labelled")) {
      if (requireNamespace("haven", quietly = TRUE)) {
        df[[nm]] <- haven::zap_labels(v)
      } else {
        df[[nm]] <- as.vector(v)
      }
    }
  }
  df
}

parse_date_safe <- function(x) {
  if (inherits(x, "Date")) return(x)
  if (inherits(x, "POSIXt")) return(as.Date(x))
  if (is.numeric(x)) {
    # Handle Excel serial dates if encountered
    ok <- !is.na(x) & x > 20000 & x < 80000
    out <- as.Date(rep(NA_character_, length(x)))
    if (any(ok)) out[ok] <- as.Date(x[ok], origin = "1899-12-30")
    return(out)
  }
  xc <- trimws(as.character(x))
  xc[xc %in% c("", "NA", "NaN", "null", "NULL", "None")] <- NA_character_
  out <- suppressWarnings(as.Date(xc))
  # Fallback for DD/MM/YYYY if ISO failed on non-missing entries
  miss <- !is.na(xc) & is.na(out)
  if (any(miss)) {
    out[miss] <- suppressWarnings(as.Date(xc[miss], format = "%d/%m/%Y"))
  }
  miss2 <- !is.na(xc) & is.na(out)
  if (any(miss2)) {
    out[miss2] <- suppressWarnings(as.Date(substr(xc[miss2], 1, 10)))
  }
  out
}

parse_logical_safe <- function(x) {
  if (is.logical(x)) return(x)
  if (is.numeric(x)) return(ifelse(is.na(x), NA, x != 0))
  xc <- tolower(trimws(as.character(x)))
  out <- rep(NA, length(xc))
  out[xc %in% c("true", "t", "1", "yes", "y")] <- TRUE
  out[xc %in% c("false", "f", "0", "no", "n")] <- FALSE
  out
}

read_parquet_or_feather <- function(file_path, ext, n_max = Inf) {
  is_pq <- ext %in% c("parquet", "pq")
  if (requireNamespace("arrow", quietly = TRUE)) {
    df <- if (is_pq) arrow::read_parquet(file_path) else arrow::read_feather(file_path)
    dt <- as.data.table(df)
    if (is.finite(n_max) && nrow(dt) > n_max) dt <- dt[seq_len(as.integer(n_max))]
    return(dt)
  }
  if (is_pq && requireNamespace("duckdb", quietly = TRUE) && requireNamespace("DBI", quietly = TRUE)) {
    con <- DBI::dbConnect(duckdb::duckdb())
    on.exit(DBI::dbDisconnect(con, shutdown = TRUE), add = TRUE)
    lim <- if (is.finite(n_max)) sprintf(" LIMIT %d", as.integer(n_max)) else ""
    sql <- sprintf("SELECT * FROM read_parquet('%s')%s", gsub("'", "''", file_path), lim)
    return(as.data.table(DBI::dbGetQuery(con, sql)))
  }
  if (is_pq && nzchar(Sys.which("duckdb"))) {
    tmp_csv <- tempfile(fileext = ".csv")
    on.exit(unlink(tmp_csv), add = TRUE)
    lim <- if (is.finite(n_max)) sprintf(" LIMIT %d", as.integer(n_max)) else ""
    q <- sprintf("COPY (SELECT * FROM read_parquet('%s')%s) TO '%s' (HEADER, DELIMITER ',');",
                 gsub("'", "''", file_path), lim, gsub("'", "''", tmp_csv))
    rc <- system2("duckdb", c("-c", q), stdout = FALSE, stderr = FALSE)
    if (rc == 0L && file.exists(tmp_csv)) {
      return(fread(tmp_csv, na.strings = c("", "NA", "NaN", "null", "NULL", "None")))
    }
  }
  if (nzchar(Sys.which("python3"))) {
    tmp_csv <- tempfile(fileext = ".csv")
    tmp_py  <- tempfile(fileext = ".py")
    on.exit({ unlink(tmp_csv); unlink(tmp_py) }, add = TRUE)
    lim_py <- if (is.finite(n_max)) as.character(as.integer(n_max)) else "None"
    py_code <- paste(
      "import sys",
      "src, dst, is_pq, lim = sys.argv[1], sys.argv[2], sys.argv[3]=='1', (None if sys.argv[4]=='None' else int(sys.argv[4]))",
      "for mod in ('pyarrow', 'polars', 'pandas', 'duckdb'):",
      "  try:",
      "    if mod == 'pyarrow':",
      "      import pyarrow.parquet as pq, pyarrow.feather as pf, pyarrow.csv as pc",
      "      t = pq.read_table(src) if is_pq else pf.read_table(src)",
      "      if lim is not None: t = t.slice(0, lim)",
      "      pc.write_csv(t, dst); sys.exit(0)",
      "    elif mod == 'polars':",
      "      import polars as pl",
      "      d = pl.read_parquet(src) if is_pq else pl.read_ipc(src)",
      "      if lim is not None: d = d.head(lim)",
      "      d.write_csv(dst); sys.exit(0)",
      "    elif mod == 'pandas':",
      "      import pandas as pd",
      "      d = pd.read_parquet(src) if is_pq else pd.read_feather(src)",
      "      if lim is not None: d = d.head(lim)",
      "      d.to_csv(dst, index=False); sys.exit(0)",
      "    elif mod == 'duckdb' and is_pq:",
      "      import duckdb",
      "      l = f' LIMIT {lim}' if lim is not None else ''",
      "      duckdb.sql(f\"COPY (SELECT * FROM read_parquet('{src}'){l}) TO '{dst}' (HEADER, DELIMITER ',')\"); sys.exit(0)",
      "  except Exception:",
      "    pass",
      "sys.exit(2)",
      sep = "\n"
    )
    writeLines(py_code, tmp_py)
    rc <- system2("python3", shQuote(c(tmp_py, file_path, tmp_csv, ifelse(is_pq, "1", "0"), lim_py)),
                  stdout = FALSE, stderr = FALSE)
    if (rc == 0L && file.exists(tmp_csv)) {
      return(fread(tmp_csv, na.strings = c("", "NA", "NaN", "null", "NULL", "None")))
    }
  }
  stop(sprintf(
    "Cannot read %s file '%s': none of R 'arrow', R/CLI 'duckdb', or Python 'pyarrow'/'polars'/'pandas' is installed. Install one (e.g., install.packages('arrow') or pip install pyarrow) and re-run.",
    toupper(ext), file_path
  ))
}

sqlite_list_tables <- function(db_path) {
  if (requireNamespace("DBI", quietly = TRUE) && requireNamespace("RSQLite", quietly = TRUE)) {
    con <- DBI::dbConnect(RSQLite::SQLite(), db_path)
    on.exit(DBI::dbDisconnect(con), add = TRUE)
    return(DBI::dbListTables(con))
  }
  if (nzchar(Sys.which("python3"))) {
    tmp_py <- tempfile(fileext = ".py")
    on.exit(unlink(tmp_py), add = TRUE)
    py <- paste(
      "import sqlite3, sys",
      "con = sqlite3.connect(sys.argv[1])",
      "rows = con.execute(\"SELECT name FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%'\").fetchall()",
      "for r in rows: print(r[0])",
      sep = "\n"
    )
    writeLines(py, tmp_py)
    out <- system2("python3", shQuote(c(tmp_py, db_path)), stdout = TRUE, stderr = FALSE)
    return(out[nzchar(out)])
  }
  stop(sprintf("Cannot inspect SQLite file '%s': neither RSQLite nor python3 sqlite3 is available.", db_path))
}

sqlite_read_table <- function(db_path, table_name, n_max = Inf) {
  if (requireNamespace("DBI", quietly = TRUE) && requireNamespace("RSQLite", quietly = TRUE)) {
    con <- DBI::dbConnect(RSQLite::SQLite(), db_path)
    on.exit(DBI::dbDisconnect(con), add = TRUE)
    lim <- if (is.finite(n_max)) sprintf(" LIMIT %d", as.integer(n_max)) else ""
    q <- sprintf('SELECT * FROM "%s"%s', gsub('"', '""', table_name), lim)
    return(as.data.table(DBI::dbGetQuery(con, q)))
  }
  if (nzchar(Sys.which("python3"))) {
    tmp_csv <- tempfile(fileext = ".csv")
    tmp_py  <- tempfile(fileext = ".py")
    on.exit({ unlink(tmp_csv); unlink(tmp_py) }, add = TRUE)
    lim_py <- if (is.finite(n_max)) as.character(as.integer(n_max)) else "None"
    py <- paste(
      "import sqlite3, csv, sys",
      "db, tbl, dst, lim = sys.argv[1], sys.argv[2], sys.argv[3], (None if sys.argv[4]=='None' else int(sys.argv[4]))",
      "con = sqlite3.connect(db)",
      "q = f'SELECT * FROM \"{tbl.replace(chr(34), chr(34)*2)}\"' + (f' LIMIT {lim}' if lim is not None else '')",
      "cur = con.execute(q)",
      "cols = [d[0] for d in cur.description]",
      "with open(dst, 'w', newline='', encoding='utf-8') as f:",
      "  w = csv.writer(f); w.writerow(cols)",
      "  for row in cur: w.writerow(['' if v is None else v for v in row])",
      sep = "\n"
    )
    writeLines(py, tmp_py)
    rc <- system2("python3", shQuote(c(tmp_py, db_path, table_name, tmp_csv, lim_py)), stdout = FALSE, stderr = FALSE)
    if (rc == 0L && file.exists(tmp_csv)) {
      return(fread(tmp_csv, na.strings = c("", "NA", "NaN", "null", "NULL", "None")))
    }
  }
  stop(sprintf("Cannot read SQLite table '%s' from '%s'.", table_name, db_path))
}

duckdb_list_tables <- function(db_path) {
  if (requireNamespace("duckdb", quietly = TRUE) && requireNamespace("DBI", quietly = TRUE)) {
    con <- DBI::dbConnect(duckdb::duckdb(), dbdir = db_path, read_only = TRUE)
    on.exit(DBI::dbDisconnect(con, shutdown = TRUE), add = TRUE)
    return(DBI::dbListTables(con))
  }
  stop(sprintf("Cannot inspect DuckDB file '%s': install R package 'duckdb'.", db_path))
}

duckdb_read_table <- function(db_path, table_name, n_max = Inf) {
  if (requireNamespace("duckdb", quietly = TRUE) && requireNamespace("DBI", quietly = TRUE)) {
    con <- DBI::dbConnect(duckdb::duckdb(), dbdir = db_path, read_only = TRUE)
    on.exit(DBI::dbDisconnect(con, shutdown = TRUE), add = TRUE)
    lim <- if (is.finite(n_max)) sprintf(" LIMIT %d", as.integer(n_max)) else ""
    q <- sprintf('SELECT * FROM "%s"%s', gsub('"', '""', table_name), lim)
    return(as.data.table(DBI::dbGetQuery(con, q)))
  }
  stop(sprintf("Cannot read DuckDB table '%s' from '%s': install R package 'duckdb'.", table_name, db_path))
}

read_any_table <- function(file_path, table_name = NULL, n_max = Inf) {
  ext <- get_ext_lower(file_path)
  dt <- NULL
  if (ext %in% c("xlsx", "xls", "xlsm")) {
    if (!requireNamespace("readxl", quietly = TRUE)) {
      stop(sprintf("Cannot read Excel file '%s': install R package 'readxl'.", file_path))
    }
    gm <- if (is.finite(n_max)) min(60000L, as.integer(n_max)) else 60000L
    df <- if (!is.null(table_name)) {
      readxl::read_excel(file_path, sheet = table_name, guess_max = gm, n_max = n_max)
    } else {
      readxl::read_excel(file_path, guess_max = gm, n_max = n_max)
    }
    dt <- as.data.table(df)
  } else if (ext %in% c("csv", "tsv", "txt", "gz")) {
    nr <- if (is.finite(n_max)) as.integer(n_max) else -1L
    dt <- fread(file_path, nrows = nr, na.strings = c("", "NA", "NaN", "null", "NULL", "None"), showProgress = FALSE)
  } else if (ext %in% c("parquet", "pq", "feather", "ipc")) {
    dt <- read_parquet_or_feather(file_path, ext, n_max = n_max)
  } else if (ext %in% c("ndjson", "jsonl")) {
    if (!requireNamespace("jsonlite", quietly = TRUE)) stop("Install R package 'jsonlite' to read NDJSON.")
    con <- file(file_path, open = "r")
    on.exit(close(con), add = TRUE)
    dt <- as.data.table(jsonlite::stream_in(con, verbose = FALSE))
    if (is.finite(n_max) && nrow(dt) > n_max) dt <- dt[seq_len(as.integer(n_max))]
  } else if (ext == "json") {
    if (!requireNamespace("jsonlite", quietly = TRUE)) stop("Install R package 'jsonlite' to read JSON.")
    obj <- jsonlite::fromJSON(file_path, flatten = TRUE)
    if (!is.null(table_name) && is.list(obj) && !is.data.frame(obj) && table_name %in% names(obj)) {
      dt <- as.data.table(obj[[table_name]])
    } else if (is.data.frame(obj)) {
      dt <- as.data.table(obj)
    } else {
      stop(sprintf("JSON file '%s' is not a tabular array or named table '%s'.", file_path, paste(table_name)))
    }
    if (is.finite(n_max) && nrow(dt) > n_max) dt <- dt[seq_len(as.integer(n_max))]
  } else if (ext %in% c("sqlite", "sqlite3", "db")) {
    tbls <- sqlite_list_tables(file_path)
    tuse <- if (!is.null(table_name)) table_name else tbls[1]
    dt <- sqlite_read_table(file_path, tuse, n_max = n_max)
  } else if (ext == "duckdb") {
    tbls <- duckdb_list_tables(file_path)
    tuse <- if (!is.null(table_name)) table_name else tbls[1]
    dt <- duckdb_read_table(file_path, tuse, n_max = n_max)
  } else if (ext == "rds") {
    obj <- readRDS(file_path)
    if (!is.null(table_name) && is.list(obj) && !is.data.frame(obj) && table_name %in% names(obj)) {
      dt <- as.data.table(obj[[table_name]])
    } else if (is.data.frame(obj)) {
      dt <- as.data.table(obj)
    } else {
      stop(sprintf("RDS file '%s' does not contain a data.frame or table '%s'.", file_path, paste(table_name)))
    }
    if (is.finite(n_max) && nrow(dt) > n_max) dt <- dt[seq_len(as.integer(n_max))]
  } else if (ext %in% c("rdata", "rda")) {
    e <- new.env(parent = emptyenv())
    nms <- load(file_path, envir = e)
    tuse <- if (!is.null(table_name) && table_name %in% nms) table_name else nms[1]
    dt <- as.data.table(get(tuse, envir = e))
    if (is.finite(n_max) && nrow(dt) > n_max) dt <- dt[seq_len(as.integer(n_max))]
  } else if (ext %in% c("dta", "sav", "zsav", "sas7bdat")) {
    if (!requireNamespace("haven", quietly = TRUE)) stop(sprintf("Install R package 'haven' to read .%s files.", ext))
    df <- if (ext == "dta") haven::read_dta(file_path, n_max = n_max)
          else if (ext %in% c("sav", "zsav")) haven::read_sav(file_path, n_max = n_max)
          else haven::read_sas(file_path, n_max = n_max)
    dt <- as.data.table(strip_labelled(df))
  } else {
    stop(sprintf("Unsupported file extension '.%s' for '%s'.", ext, file_path))
  }
  as.data.table(dt)
}

enumerate_candidates_from_file <- function(file_path) {
  ext <- get_ext_lower(file_path)
  if (!(ext %in% ALL_SUPPORTED_EXTS)) return(list())
  out <- list()
  if (ext %in% c("xlsx", "xls", "xlsm")) {
    if (!requireNamespace("readxl", quietly = TRUE)) return(list())
    shs <- readxl::excel_sheets(file_path)
    for (s in shs) {
      out[[length(out) + 1L]] <- list(file = file_path, table = s, ext = ext, label = paste0(basename(file_path), "::", s))
    }
  } else if (ext %in% c("sqlite", "sqlite3", "db")) {
    tbls <- sqlite_list_tables(file_path)
    for (t in tbls) {
      out[[length(out) + 1L]] <- list(file = file_path, table = t, ext = ext, label = paste0(basename(file_path), "::", t))
    }
  } else if (ext == "duckdb") {
    tbls <- duckdb_list_tables(file_path)
    for (t in tbls) {
      out[[length(out) + 1L]] <- list(file = file_path, table = t, ext = ext, label = paste0(basename(file_path), "::", t))
    }
  } else if (ext == "zip") {
    tmp_dir <- tempfile("zip_extract_")
    dir.create(tmp_dir, recursive = TRUE, showWarnings = FALSE)
    utils::unzip(file_path, exdir = tmp_dir)
    inner_files <- list.files(tmp_dir, recursive = TRUE, full.names = TRUE)
    inner_files <- inner_files[!grepl("(__MACOSX|/\\.)", inner_files)]
    for (f in inner_files) {
      if (!dir.exists(f)) out <- c(out, enumerate_candidates_from_file(f))
    }
  } else if (ext == "json") {
    if (!requireNamespace("jsonlite", quietly = TRUE)) return(list())
    obj <- tryCatch(jsonlite::fromJSON(file_path, flatten = TRUE), error = function(e) NULL)
    if (is.data.frame(obj)) {
      out[[1L]] <- list(file = file_path, table = NULL, ext = ext, label = basename(file_path))
    } else if (is.list(obj) && !is.null(names(obj))) {
      for (nm in names(obj)) {
        if (is.data.frame(obj[[nm]])) {
          out[[length(out) + 1L]] <- list(file = file_path, table = nm, ext = ext, label = paste0(basename(file_path), "::", nm))
        }
      }
    }
  } else if (ext == "rds") {
    obj <- tryCatch(readRDS(file_path), error = function(e) NULL)
    if (is.data.frame(obj)) {
      out[[1L]] <- list(file = file_path, table = NULL, ext = ext, label = basename(file_path))
    } else if (is.list(obj) && !is.null(names(obj))) {
      for (nm in names(obj)) {
        if (is.data.frame(obj[[nm]])) {
          out[[length(out) + 1L]] <- list(file = file_path, table = nm, ext = ext, label = paste0(basename(file_path), "::", nm))
        }
      }
    }
  } else if (ext %in% c("rdata", "rda")) {
    e <- new.env(parent = emptyenv())
    nms <- tryCatch(load(file_path, envir = e), error = function(e) character(0))
    for (nm in nms) {
      if (is.data.frame(get(nm, envir = e))) {
        out[[length(out) + 1L]] <- list(file = file_path, table = nm, ext = ext, label = paste0(basename(file_path), "::", nm))
      }
    }
  } else {
    out[[1L]] <- list(file = file_path, table = NULL, ext = ext, label = basename(file_path))
  }
  out
}

scan_dir_candidates <- function(dir_path, max_depth = 2L) {
  ignore_re <- "(^|/)(\\.git|\\.agents|\\.claude|Documentation|outputs|figures|runs|node_modules|forecast_|severity_)"
  files <- character(0)
  walk <- function(d, depth) {
    if (depth > max_depth) return()
    entries <- list.files(d, full.names = TRUE, all.files = FALSE)
    for (e in entries) {
      # match the skip list against the path BELOW the folder being scanned, so that an input
      # folder that itself lies under outputs/ (e.g. outputs/12_export/published) can be read
      rel <- substring(e, nchar(dir_path) + 2L)
      if (grepl(ignore_re, rel)) next
      if (dir.exists(e)) walk(e, depth + 1L)
      else if (get_ext_lower(e) %in% ALL_SUPPORTED_EXTS) files <<- c(files, e)
    }
  }
  walk(dir_path, 0L)
  out <- list()
  for (f in sort(files)) out <- c(out, enumerate_candidates_from_file(f))
  out
}

infer_role_by_name <- function(cand) {
  nm <- if (!is.null(cand$table)) cand$table else sub("\\.(csv|tsv|txt)(\\.gz)?$|\\.[^.]+$", "", basename(cand$file), ignore.case = TRUE)
  nm_l <- tolower(nm)
  for (role in names(ROLE_PATTERNS)) {
    if (grepl(ROLE_PATTERNS[[role]], nm_l, perl = TRUE)) return(role)
  }
  NA_character_
}

infer_role_by_columns <- function(cols) {
  cl <- tolower(cols)
  has <- function(...) all(c(...) %in% cl)
  any_in <- function(v) any(v %in% cl)
  if (any_in(c("date_onset", "onset_date")) && any_in(c("case_type", "case_status", "outcome"))) return("linelist")
  if ("date" %in% cl && any_in(c("alerts", "n_alerts")) && any_in(c("validated", "investigated"))) return("alerts")
  if ("date" %in% cl && any_in(c("doses", "n_doses", "vaccinated"))) return("vaccinations")
  if ((has("from", "to") || has("contact_name", "named_by")) && "was_case" %in% cl) return("contacts")
  if ("date_sampled" %in% cl && any_in(c("result", "seropositive"))) return("serosurvey")
  if (any_in(c("beds", "outbreak_beds", "capacity")) && any_in(c("hospital", "facility"))) return("facilities")
  if ("population" %in% cl && any_in(c("ward", "age_group")) && !("date" %in% cl)) return("population")
  if (has("origin", "destination") && any_in(c("share_of_contacts", "weight", "flow", "trips"))) return("mobility")
  NA_character_
}

normalize_table <- function(dt, role) {
  dt <- copy(as.data.table(dt))
  # 1. Standardize empty strings / textual NAs to real NA_character_
  for (nm in names(dt)) {
    if (is.character(dt[[nm]])) {
      v <- trimws(dt[[nm]])
      v[v %in% c("", "NA", "NaN", "null", "NULL", "None")] <- NA_character_
      set(dt, j = nm, value = v)
    } else if (is.factor(dt[[nm]])) {
      v <- trimws(as.character(dt[[nm]]))
      v[v %in% c("", "NA", "NaN", "null", "NULL", "None")] <- NA_character_
      set(dt, j = nm, value = v)
    }
  }
  # 2. Common column alias normalization
  aliases <- list(
    date_onset       = c("onset_date", "symptom_onset_date", "dt_onset"),
    date_reporting   = c("report_date", "reporting_date", "dt_report"),
    date_admission   = c("admission_date", "hosp_date", "dt_admission"),
    date_outcome     = c("outcome_date", "dt_outcome"),
    date_test        = c("test_date", "dt_test"),
    date_vaccination = c("vaccination_date", "vacc_date", "dt_vaccination"),
    case_type        = c("case_status", "classification")
  )
  for (canon in names(aliases)) {
    if (!(canon %in% names(dt))) {
      hit <- intersect(aliases[[canon]], names(dt))
      if (length(hit) >= 1L) setnames(dt, hit[1], canon)
    }
  }
  # 3. Robust date parsing
  for (c in grep("^date_", names(dt), value = TRUE)) {
    set(dt, j = c, value = parse_date_safe(dt[[c]]))
  }
  if ("date" %in% names(dt)) set(dt, j = "date", value = parse_date_safe(dt[["date"]]))
  if ("date_sampled" %in% names(dt)) set(dt, j = "date_sampled", value = parse_date_safe(dt[["date_sampled"]]))
  # 4. Role-specific type normalization (e.g., SQLite 0/1 booleans)
  if (role == "contacts" && "was_case" %in% names(dt)) {
    set(dt, j = "was_case", value = parse_logical_safe(dt[["was_case"]]))
  }
  if (role == "linelist" && "age" %in% names(dt)) {
    set(dt, j = "age", value = suppressWarnings(as.numeric(dt[["age"]])))
  }
  if (role == "population" && "population" %in% names(dt)) {
    set(dt, j = "population", value = suppressWarnings(as.numeric(dt[["population"]])))
  }
  if (role == "facilities" && "beds" %in% names(dt)) {
    set(dt, j = "beds", value = suppressWarnings(as.numeric(dt[["beds"]])))
  }
  if (role == "mobility" && "share_of_contacts" %in% names(dt)) {
    set(dt, j = "share_of_contacts", value = suppressWarnings(as.numeric(dt[["share_of_contacts"]])))
  }
  dt
}

parse_override_spec <- function(spec) {
  if (grepl("::", spec, fixed = TRUE)) {
    pts <- strsplit(spec, "::", fixed = TRUE)[[1]]
    list(file = pts[1], table = pts[2], ext = get_ext_lower(pts[1]), label = spec)
  } else {
    list(file = spec, table = NULL, ext = get_ext_lower(spec), label = basename(spec))
  }
}

auto_discover_input <- function() {
  # Search workspace for processed folders first, then generic data folders (any format)
  pref_dirs <- unique(c(
    Sys.glob("processed"),
    Sys.glob(file.path("*", "processed")),
    Sys.glob("data"),
    Sys.glob(file.path("data", "processed")),
    Sys.glob("inputs")
  ))
  pref_dirs <- pref_dirs[dir.exists(pref_dirs)]
  for (d in pref_dirs) {
    cands <- scan_dir_candidates(d, max_depth = 1L)
    if (length(cands) > 0L) return(d)
  }
  # Fallback: scan current working directory up to depth 2
  cands <- scan_dir_candidates(".", max_depth = 2L)
  if (length(cands) > 0L) return(".")
  stop("No --input provided and no supported surveillance data files (CSV/TSV/Parquet/Excel/SQLite/JSON/RDS/Stata/ZIP) found in workspace.")
}

load_surveillance_data <- function(
  input_path = NULL,
  table_overrides = list(),
  required_tables = c("linelist"),
  optional_tables = character(0),
  n_max = Inf,
  verbose = TRUE
) {
  all_roles <- unique(c(required_tables, optional_tables))
  override_roles <- names(table_overrides)[vapply(table_overrides, function(x) !is.null(x) && nzchar(x), logical(1))]

  if (is.null(input_path) && length(override_roles) == 0L) {
    input_path <- auto_discover_input()
  }

  candidates <- list()
  input_label <- if (!is.null(input_path)) input_path else paste(override_roles, collapse = "+")

  if (!is.null(input_path)) {
    if (!file.exists(input_path) && !dir.exists(input_path)) {
      stop(sprintf("Input path does not exist: %s", input_path))
    }
    if (dir.exists(input_path)) {
      candidates <- scan_dir_candidates(input_path, max_depth = 2L)
    } else {
      ext <- get_ext_lower(input_path)
      if (ext %in% SUPPORTED_CONTAINER_EXTS) {
        candidates <- enumerate_candidates_from_file(input_path)
      } else {
        # Single tabular file: include it AND sibling files in the same folder
        candidates <- enumerate_candidates_from_file(input_path)
        sibs <- scan_dir_candidates(dirname(input_path), max_depth = 0L)
        seen_f <- normalizePath(input_path, mustWork = FALSE)
        for (s in sibs) {
          if (normalizePath(s$file, mustWork = FALSE) != seen_f) {
            candidates[[length(candidates) + 1L]] <- s
          }
        }
      }
    }
  }

  # Match candidates to roles: Pass 1 (overrides), Pass 2 (name synonyms), Pass 3 (column signatures)
  matched <- list()
  used_idx <- integer(0)

  for (r in override_roles) {
    spec <- parse_override_spec(table_overrides[[r]])
    if (!file.exists(spec$file)) stop(sprintf("Override file for '%s' not found: %s", r, spec$file))
    matched[[r]] <- spec
  }

  for (i in seq_along(candidates)) {
    role <- infer_role_by_name(candidates[[i]])
    if (!is.na(role) && role %in% all_roles && is.null(matched[[role]])) {
      matched[[role]] <- candidates[[i]]
      used_idx <- c(used_idx, i)
    }
  }

  # Column-signature fallback for any remaining needed roles
  missing_now <- setdiff(all_roles, names(matched))
  if (length(missing_now) > 0L) {
    for (i in setdiff(seq_along(candidates), used_idx)) {
      hdr <- tryCatch(read_any_table(candidates[[i]]$file, candidates[[i]]$table, n_max = 5L), error = function(e) NULL)
      if (is.null(hdr) || ncol(hdr) == 0L) next
      role <- infer_role_by_columns(names(hdr))
      if (!is.na(role) && role %in% missing_now && is.null(matched[[role]])) {
        matched[[role]] <- candidates[[i]]
        used_idx <- c(used_idx, i)
        missing_now <- setdiff(missing_now, role)
      }
    }
  }

  miss_req <- setdiff(required_tables, names(matched))
  if (length(miss_req) > 0L) {
    avail_lbl <- if (length(candidates) > 0L) paste(vapply(candidates, `[[`, character(1), "label"), collapse = ", ") else "none"
    stop(sprintf("Missing required table(s): %s. Discovered candidates: %s", paste(miss_req, collapse = ", "), avail_lbl))
  }

  tables <- list()
  sources <- list()
  if (verbose) cat(sprintf("Data source: %s\n", input_label))
  for (r in all_roles) {
    if (!is.null(matched[[r]])) {
      m <- matched[[r]]
      dt <- normalize_table(read_any_table(m$file, m$table, n_max = n_max), r)
      tables[[r]] <- dt
      sources[[r]] <- m$label
      if (verbose) cat(sprintf("  [%-12s] <- %s [%s, %d rows x %d cols]\n", r, m$label, m$ext, nrow(dt), ncol(dt)))
    } else {
      tables[[r]] <- NULL
      sources[[r]] <- NA_character_
      if (verbose) cat(sprintf("  [%-12s] <- (not found; optional fallback)\n", r))
    }
  }

  list(tables = tables, sources = sources, input_label = input_label)
}
