# dq_run.R: run every check in dq_checks.json and write dq_findings.csv.
#
# Usage, from the project root:
#   Rscript .agents/skills/dq-dimensions/scripts/dq_run.R outputs/02_quality/dq_checks.json [outputs/02_quality/dq_custom.R]
#
# Each check names a helper from dq_helpers.R and its arguments. An argument is
# either a plain value or one of these references, resolved against the check's sheet:
#   {"col": "age"}                         that column of the sheet, as text
#   {"cols": ["a", "b"]}                   those columns, as a table
#   {"sheet_df": true}                     the whole sheet, as a table
#   {"ref": {"sheet": "s", "column": "c"}} the distinct values of another sheet's column
#   {"sheet_col": {"sheet": "s", "column": "c"}} another sheet's whole column, row by row
#                                          (for a block that must line up with "ref" values)
#   {"geojson": {"path": "p", "property": "ward"}}  a property of every feature of a map file;
#                                          with "property": ["ward", "health_zone"], pairs "a|b"
#   {"dictionary_columns": true}           the columns the data dictionary lists for the sheet
#   {"wb": true}                           the whole workbook as read by dq_read()
#   {"count_rows": true} or {"count_rows": "sheet"}   the number of rows of a sheet
#   {"count_where": {"column": "c", "values": [...]}}  rows whose value, ignoring case,
#                                          spaces and punctuation, is one of the values
#   {"count_distinct": {"column": "c"}}    distinct non-blank values
#   {"sum": {"column": "c"}}               the sum of a numeric column
#   (count_where, count_distinct and sum take "sheet" to read another sheet)
# A check with "for_each": [...] or "all" runs once per column (see expand() below).
# A check with "helper": "custom" calls the function named in "function", defined
# in the optional custom file, as f(wb, sheet); it must return list(rows=) or list(n=).
# Nothing is changed in the data.

args <- commandArgs(trailingOnly = TRUE)
if (length(args) < 1) stop("usage: Rscript dq_run.R <dq_checks.json> [dq_custom.R]")
here <- dirname(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1]))
source(file.path(here, "dq_helpers.R"))
suppressPackageStartupMessages(library(jsonlite))
if (length(args) >= 2 && file.exists(args[2])) source(args[2])

spec <- fromJSON(args[1], simplifyVector = FALSE)
outdir <- dirname(args[1])
wb <- dq_read(spec$context$workbook)
dict <- wb$text[["data_dictionary"]]
identifying <- vapply(Filter(function(c) c$kind %in% c("id", "name") || isTRUE(c$identifying),
                             spec$columns), function(c) c$column, "")

.norm_count <- function(x) gsub("[[:punct:][:space:]]+", "", tolower(trimws(x)))
resolve <- function(a, sheet, column = NULL) {
  df <- wb$text[[sheet]]
  if (!is.list(a)) return(a)
  if (is.null(names(a)))                      # a JSON array: keep arrays of arrays (blocks) as a list
    return(if (any(vapply(a, is.list, TRUE))) lapply(a, unlist) else unlist(a))
  if (identical(a[["col"]], "$column")) a[["col"]] <- column
  if (!is.null(a[["col"]]))  { stopifnot(a[["col"]] %in% names(df)); return(df[[a[["col"]]]]) }
  if (!is.null(a[["cols"]])) return(df[, unlist(a[["cols"]]), drop = FALSE])
  if (isTRUE(a[["sheet_df"]])) return(df)
  if (!is.null(a[["ref"]]))  return(unique(na.omit(wb$text[[a[["ref"]][["sheet"]]]][[a[["ref"]][["column"]]]])))
  if (!is.null(a[["sheet_col"]])) return(wb$text[[a[["sheet_col"]][["sheet"]]]][[a[["sheet_col"]][["column"]]]])
  if (!is.null(a[["geojson"]])) {
    g <- fromJSON(a[["geojson"]][["path"]], simplifyVector = FALSE)
    pr <- unlist(a[["geojson"]][["property"]])
    return(vapply(g$features, function(f) paste(vapply(pr, function(p) as.character(f$properties[[p]]), ""),
                                                collapse = "|"), ""))
  }
  if (isTRUE(a[["dictionary_columns"]])) return(na.omit(dict[[2]][dict[[1]] == sheet]))
  if (isTRUE(a[["wb"]])) return(wb)
  sh <- function(z) if (!is.null(z[["sheet"]])) wb$text[[z[["sheet"]]]] else df
  if (!is.null(a[["count_rows"]])) return(if (isTRUE(a[["count_rows"]])) nrow(df) else nrow(wb$text[[a[["count_rows"]]]]))
  if (!is.null(a[["count_where"]])) {
    z <- a[["count_where"]]; v <- sh(z)[[z[["column"]]]]
    return(sum(.norm_count(v) %in% .norm_count(unlist(z[["values"]])), na.rm = TRUE))
  }
  if (!is.null(a[["count_distinct"]])) { z <- a[["count_distinct"]]; return(length(unique(na.omit(sh(z)[[z[["column"]]]])))) }
  if (!is.null(a[["sum"]])) { z <- a[["sum"]]; return(sum(as.numeric(sh(z)[[z[["column"]]]]), na.rm = TRUE)) }
  a  # a named list of plain values, e.g. synonyms
}

# A check with "for_each": [columns] (or "all": every dictionary column of the
# sheet) runs once per column, with {"col": "$column"} standing for that column.
# Its findings are named <id>:<column>.
expand <- function(ck) {
  fe <- ck[["for_each"]]
  if (is.null(fe)) return(list(ck))
  cols <- if (identical(fe, "all")) na.omit(dict[[2]][dict[[1]] == ck$sheet]) else unlist(fe)
  lapply(cols, function(cl) { k <- ck; k$id <- paste0(ck$id, ":", cl); k$columns <- list(cl)
                              k$for_each <- NULL; k$column <- cl; k })
}
findings <- list(); failed <- character()
for (ck0 in spec$checks) for (ck in expand(ck0)) {
  sheet <- ck$sheet
  n_rows <- if (!is.null(wb$text[[sheet]])) nrow(wb$text[[sheet]]) else 1
  res <- tryCatch({
    if (identical(ck$helper, "custom")) {
      get(ck[["function"]])(wb, sheet)
    } else {
      fa <- lapply(ck$args, resolve, sheet = sheet, column = ck$column)
      do.call(ck$helper, fa)
    }
  }, error = function(e) { failed <<- c(failed, paste0(ck$id, ": ", conditionMessage(e))); NULL })
  if (!is.null(res)) findings[[length(findings) + 1]] <- dq_finding(ck, res, n_rows, identifying)
}
out <- dq_write_findings(findings, file.path(outdir, "dq_findings.csv"))
cat(sprintf("%d checks run, %d problems present, %d absent, %d failed to run\n",
            nrow(out), sum(out$status == "present"), sum(out$status == "absent"), length(failed)))
if (length(failed)) { cat("Failed:\n", paste0("  ", failed, "\n")); quit(status = 1) }
