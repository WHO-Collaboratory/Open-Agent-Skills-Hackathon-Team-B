# dq_helpers.R: common data-quality checks for the dq-dimensions skill.
#
# Every check returns list(rows = <data row numbers affected>, examples = <text>)
# or, for checks on a whole sheet, list(n = <count>, examples = <text>).
# dq_finding() turns that into one row of dq_findings.csv.
# Nothing here changes the data.
#
# Needs: readxl, stringdist   (install.packages(c("readxl", "stringdist")))

suppressPackageStartupMessages({
  library(readxl)
  library(stringdist)
})

# ------------------------------------------------------------------ reading
# Reads every sheet once, keeping both the text of each cell and the kind of
# cell Excel stored (text, number, date, logical, blank), so that D01 can see
# a column that mixes date cells with text.
dq_read <- function(path) {
  out <- list(text = list(), cell = list())
  for (sh in excel_sheets(path)) {
    raw <- read_excel(path, sheet = sh, col_types = "list", trim_ws = FALSE, .name_repair = "minimal")
    txt <- as.data.frame(lapply(raw, function(col) vapply(col, .cell_text, "")),
                         stringsAsFactors = FALSE, check.names = FALSE)
    typ <- as.data.frame(lapply(raw, function(col) vapply(col, .cell_type, "")),
                         stringsAsFactors = FALSE, check.names = FALSE)
    txt[txt == ""] <- NA
    out$text[[sh]] <- txt
    out$cell[[sh]] <- typ
  }
  out
}
.cell_text <- function(v) {
  if (length(v) == 0 || is.null(v) || (length(v) == 1 && is.na(v))) return("")
  if (inherits(v, "POSIXt")) return(format(v, "%Y-%m-%d"))
  if (is.numeric(v)) return(format(v, scientific = FALSE, trim = TRUE, digits = 15))
  as.character(v)
}
.cell_type <- function(v) {
  if (length(v) == 0 || is.null(v) || (length(v) == 1 && is.na(v))) return("blank")
  if (inherits(v, "POSIXt")) return("date")
  if (is.numeric(v)) return("number")
  if (is.logical(v)) return("logical")
  "text"
}

# ------------------------------------------------------------------ small tools
.blank <- function(x) is.na(x) | trimws(x) == ""
.norm  <- function(x) gsub("[[:punct:][:space:]]+", "", tolower(trimws(x)))
.tab   <- function(x, k = 8) {               # "value (n); value (n)" for the k most common
  t <- sort(table(x), decreasing = TRUE)
  if (!length(t)) return("")
  t <- head(t, k)
  paste0(names(t), " (", as.integer(t), ")", collapse = "; ")
}
dq_as_date <- function(x) {                  # ISO text or Excel serial number -> Date
  d <- suppressWarnings(as.Date(x, format = "%Y-%m-%d"))
  ser <- is.na(d) & grepl("^[0-9]{5}(\\.0+)?$", x)
  d[ser] <- as.Date(as.numeric(x[ser]), origin = "1899-12-30")
  d
}

# ------------------------------------------------------------------ D01 structure
# Columns the dictionary lists but the sheet lacks, columns the sheet has but the
# dictionary lacks, and columns whose cells mix Excel storage kinds.
dq_structure <- function(wb, sheet, dict_cols) {
  have <- names(wb$text[[sheet]])
  miss <- setdiff(dict_cols, have); extra <- setdiff(have, dict_cols)
  types <- wb$cell[[sheet]]
  mixed <- names(types)[vapply(types, function(t) length(setdiff(unique(t), "blank")) > 1, TRUE)]
  mixdesc <- vapply(mixed, function(m) paste0(m, " [", .tab(types[[m]][types[[m]] != "blank"]), "]"), "")
  ex <- c(if (length(miss)) paste("missing:", paste(miss, collapse = ", ")),
          if (length(extra)) paste("not in dictionary:", paste(extra, collapse = ", ")),
          if (length(mixed)) paste("mixed cell kinds:", paste(mixdesc, collapse = "; ")))
  list(n = length(miss) + length(extra) + length(mixed), examples = paste(ex, collapse = " | "),
       n_checked = length(union(dict_cols, have)), value_free = TRUE)
}

# ------------------------------------------------------------------ D02 representation
# Values that mean the same once case, spaces and punctuation are ignored, or that
# `synonyms` maps to one label, but are written differently. The most common
# spelling in each group counts as the reference; every other spelling is affected.
dq_variants <- function(x, synonyms = NULL) {
  ok <- !.blank(x)
  key <- .norm(x)
  canon <- character()
  if (!is.null(synonyms)) {
    lab <- names(synonyms)
    syn <- setNames(.norm(rep(lab, lengths(synonyms))), .norm(unlist(synonyms, use.names = FALSE)))
    hit <- key %in% names(syn); key[hit] <- syn[key[hit]]
    canon <- setNames(lab, .norm(lab))
  }
  # reference spelling: the synonyms' label if it occurs as written, else the most common spelling
  ref <- tapply(x[ok], key[ok], function(v) names(sort(table(v), decreasing = TRUE))[1])
  for (g in intersect(names(ref), names(canon))) if (any(x[ok] == canon[[g]])) ref[[g]] <- canon[[g]]
  bad <- which(ok & x != ref[key])
  groups <- unique(key[bad])
  ex <- vapply(head(groups, 6), function(g) {
    v <- x[ok & key == g]; paste0("'", ref[[g]], "' also written ", .tab(paste0("'", v[v != ref[[g]]], "'"), 6))
  }, "")
  list(rows = bad, examples = paste(ex, collapse = " | "))
}

# Shape of each value (a run of digits -> 9, a run of letters -> a, leading zeros and
# spaces marked); rows not in the most common shape are affected. For ids, codes and dates.
dq_formats <- function(x) {
  ok <- !.blank(x)
  pat <- gsub("a+", "a", gsub("9+", "9", gsub("[A-Za-z]", "a", gsub("[0-9]", "9", x))))
  pat[grepl("^0[0-9]", x)] <- "0 then digits (padded)"
  pat[ok & x != trimws(x)] <- paste(pat[ok & x != trimws(x)], "(with spaces)")
  top <- names(sort(table(pat[ok]), decreasing = TRUE))[1]
  list(rows = which(ok & pat != top), examples = paste("patterns:", .tab(pat[ok])), value_free = TRUE)
}

dq_whitespace <- function(x) {
  bad <- which(!.blank(x) & x != trimws(x))
  list(rows = bad, examples = .tab(paste0("'", x[bad], "'"), 6))
}

dq_not_numeric <- function(x) {
  bad <- which(!.blank(x) & is.na(suppressWarnings(as.numeric(x))))
  pat <- gsub("[0-9]+", "N", x[bad])
  list(rows = bad, examples = paste("forms:", .tab(pat)))
}

dq_bad_date <- function(x) {
  bad <- which(!.blank(x) & is.na(dq_as_date(x)))
  list(rows = bad, examples = .tab(x[bad], 6))
}

# ------------------------------------------------------------------ D03 validity
# Values outside an allowed set. With normalise = TRUE, spelling variants of an
# allowed value are accepted, so only truly invalid values remain.
dq_not_in <- function(x, allowed, normalise = TRUE, synonyms = NULL) {
  ok <- !.blank(x)
  k <- if (normalise) .norm(x) else x
  a <- if (normalise) .norm(c(allowed, unlist(synonyms))) else c(allowed, unlist(synonyms))
  bad <- which(ok & !(k %in% a))
  ex <- ""
  if (length(bad)) {   # nearest allowed value for each invalid value, by spelling
    t <- sort(table(x[bad]), decreasing = TRUE)
    near <- vapply(names(t), function(v) {
      s <- stringsim(tolower(v), tolower(allowed), method = "osa")
      if (max(s) >= 0.6) paste0(" -> nearest '", allowed[which.max(s)], "'") else ""
    }, "")
    ex <- paste0("'", head(names(t), 8), "' (", head(as.integer(t), 8), ")", head(near, 8), collapse = "; ")
  }
  list(rows = bad, examples = ex)
}

# Pairs of values (e.g. ward and its health zone) not found together in a reference
# list of pairs written "a|b".
dq_pair_lookup <- function(x, y, ref_pairs) {
  ok <- !.blank(x) & !.blank(y)
  bad <- which(ok & !(paste(.norm(x), .norm(y), sep = "|") %in%
                       vapply(strsplit(ref_pairs, "|", fixed = TRUE), function(p) paste(.norm(p), collapse = "|"), "")))
  list(rows = bad, examples = if (length(bad)) paste("pairs:", .tab(paste(x[bad], y[bad], sep = " / "), 6)) else "")
}

dq_range <- function(x, min = -Inf, max = Inf, extract_number = FALSE) {
  v <- if (extract_number) suppressWarnings(as.numeric(sub("^\\s*(-?[0-9.]+).*$", "\\1", x)))
       else suppressWarnings(as.numeric(x))
  bad <- which(!is.na(v) & (v < min | v > max))
  list(rows = bad, examples = if (length(bad)) paste0("values: ", .tab(v[bad], 8),
       " (allowed ", min, " to ", max, ")") else "")
}

dq_date_range <- function(x, min, max) {
  d <- dq_as_date(x); lo <- as.Date(min); hi <- as.Date(max)
  bad <- which(!is.na(d) & (d < lo | d > hi))
  list(rows = bad, examples = if (length(bad)) paste0(sum(d[bad] < lo), " before ", lo, ", ",
       sum(d[bad] > hi), " after ", hi, "; range ", min(d[bad]), " to ", max(d[bad])) else "")
}

# ------------------------------------------------------------------ D04 completeness
dq_missing <- function(x, placeholders = c("na", "n/a", "unknown", "-", "?", "999", "none", "null")) {
  ph <- !.blank(x) & .norm(x) %in% .norm(placeholders)
  bad <- which(.blank(x) | ph)
  list(rows = bad, examples = paste0(sum(.blank(x)), " blank, ", sum(ph), " placeholder",
       if (any(ph)) paste0(" (", .tab(x[ph], 4), ")") else ""))
}

# ------------------------------------------------------------------ D05 / D07 pairs of fields
# Rows where `has` is filled in but `needs` is blank.
dq_requires <- function(has, needs) {
  bad <- which(!.blank(has) & .blank(needs))
  list(rows = bad, examples = if (length(bad)) paste("values of the filled field:", .tab(has[bad], 5)) else "")
}

# Rows where both dates are present and `later` is before `earlier`.
dq_date_order <- function(earlier, later) {
  a <- dq_as_date(earlier); b <- dq_as_date(later)
  bad <- which(!is.na(a) & !is.na(b) & b < a)
  gap <- as.integer(b[bad] - a[bad])
  list(rows = bad, examples = if (length(bad)) paste0("days out of order: median ", median(gap),
       ", range ", min(gap), " to ", max(gap)) else "", value_free = TRUE)
}

# ------------------------------------------------------------------ D06 uniqueness
# Every copy after the first of a row repeated in all columns.
dq_dup_exact <- function(df) {
  bad <- which(duplicated(df))
  list(rows = bad, examples = paste(length(bad), "repeated rows"), value_free = TRUE)
}

# Rows sharing a key (e.g. an id) with another row; reports how many of those
# groups disagree in other columns (likely different people under one id).
dq_dup_key <- function(df, key, normalise = TRUE) {
  k <- df[[key]]; if (normalise) k <- sub("^0+", "", sub("\\.0+$", "", gsub("^[A-Za-z]+-", "", trimws(k))))
  ok <- !.blank(k)
  bad <- which(ok & (duplicated(k) | duplicated(k, fromLast = TRUE)))
  grp <- split(bad, k[bad])
  other <- setdiff(names(df), key)
  differ <- sum(vapply(grp, function(g) {
    sub <- df[g, other, drop = FALSE]
    any(vapply(sub, function(col) length(unique(col[!.blank(col)])) > 1, TRUE))
  }, TRUE))
  list(rows = bad, examples = paste0(length(grp), " keys used more than once; ", differ,
       " of them with conflicting values in other columns"), value_free = TRUE)
}

# ---- shared by the duplicate checks: values compared after removing differences of writing
.dq_cache <- new.env()
.canon_key <- function(k) sub("^0+", "", sub("\\.0+$", "", gsub("^[A-Za-z]+-", "", trimws(k))))
.canon <- function(df, synonyms = NULL, numeric = character(), key = NULL) {
  out <- lapply(names(df), function(cl) {
    x <- df[[cl]]; b <- .blank(x)
    if (!is.null(key) && cl == key) v <- .canon_key(x)
    else if (cl %in% numeric) v <- sub("^\\s*(-?[0-9.]+).*$", "\\1", x)
    else {
      d <- dq_as_date(x)
      v <- if (sum(!is.na(d)) >= 0.9 * max(1, sum(!b))) format(d, "%Y-%m-%d") else .norm(x)
      syn <- synonyms[[cl]]
      if (!is.null(syn)) {
        m <- setNames(.norm(rep(names(syn), lengths(syn))), .norm(unlist(syn, use.names = FALSE)))
        m <- c(m, setNames(.norm(names(syn)), .norm(names(syn))))
        hit <- v %in% names(m); v[hit] <- m[v[hit]]
      }
    }
    v[b] <- NA; v
  })
  as.data.frame(setNames(out, names(df)), stringsAsFactors = FALSE)
}
.swap1 <- function(a, b) {     # equal, or one adjacent swap, or one edit apart
  !is.na(a) & !is.na(b) & (a == b | stringdist(a, b, method = "osa") <= 1)
}

# Staged near-duplicate search. Rows are compared only within a block (rows that
# share the block's columns, after removing differences of writing); a pair is a
# duplicate when it agrees on every column where both rows have a value (names
# may differ by a typo: similarity >= threshold; keys by one edit or swap) and
# both rows have a value in at least `min_shared` columns. Blocks are tried in
# order; matches are chained into groups. Flags only; merges nothing.
# Affected rows: every row of a group after its first (the extra copies).
dq_near_dup <- function(df, blocks, name = NULL, key = NULL, min_shared = 6, threshold = 0.8,
                        synonyms = NULL, numeric = character(), ignore = character(), max_block = 400) {
  ck <- paste(nrow(df), paste(names(df), collapse = ","), deparse(list(blocks, name, key, min_shared,
              threshold, synonyms, numeric, ignore)), collapse = "")
  if (!is.null(.dq_cache[[ck]])) return(.dq_cache[[ck]])
  cv <- .canon(df, synonyms, numeric, key)
  cmp <- setdiff(names(df), ignore)
  M <- as.matrix(cv[cmp]); has <- !is.na(M)
  nm <- if (!is.null(name)) tolower(trimws(df[[name]])) else NULL
  jn <- match(name, cmp); jk <- match(key, cmp); other <- setdiff(seq_along(cmp), c(jn, jk))
  parent <- seq_len(nrow(df))
  find <- function(i) { while (parent[i] != i) i <- parent[i]; i }
  agree <- function(i, j) {
    both <- has[i, ] & has[j, ]
    if (sum(both) < min_shared) return(FALSE)
    o <- other[both[other]]
    if (any(M[i, o] != M[j, o])) return(FALSE)
    if (!is.na(jn) && both[jn] && stringsim(nm[i], nm[j], method = "osa") < threshold) return(FALSE)
    if (!is.na(jk) && both[jk] && !.swap1(M[i, jk], M[j, jk])) return(FALSE)
    TRUE
  }
  per_stage <- integer(); skipped <- 0
  for (bl in blocks) {
    bl <- unlist(bl); merged <- 0
    ok <- complete.cases(cv[bl]); idx <- which(ok)
    grp <- split(idx, do.call(paste, c(cv[idx, bl, drop = FALSE], sep = "\r")))
    for (g in grp) {
      if (length(g) < 2) next
      if (length(g) > max_block) { skipped <- skipped + 1; next }
      cand <- if (!is.null(name) && !(name %in% bl)) {       # pre-filter on name similarity
        s <- stringsimmatrix(ifelse(is.na(nm[g]), "", nm[g]), ifelse(is.na(nm[g]), "", nm[g]), method = "osa")
        miss <- is.na(nm[g]); s[miss, ] <- 1; s[, miss] <- 1
        which(s >= threshold & upper.tri(s), arr.ind = TRUE)
      } else which(upper.tri(diag(length(g))), arr.ind = TRUE)
      for (h in seq_len(nrow(cand))) {
        i <- g[cand[h, 1]]; j <- g[cand[h, 2]]
        a <- find(i); b <- find(j)
        if (a != b && agree(i, j)) { parent[a] <- b; merged <- merged + 1 }
      }
    }
    per_stage <- c(per_stage, merged)
  }
  roots <- vapply(seq_along(parent), find, 1L)
  extra <- which(duplicated(roots))
  res <- list(rows = extra, groups = roots, value_free = TRUE,
              examples = paste0(length(extra), " extra copies in ", length(unique(roots[extra])), " groups; merged per stage: ",
                                paste0("[", vapply(blocks, function(b) paste(unlist(b), collapse = "+"), ""), "] ",
                                       per_stage, collapse = ", "),
                                if (skipped) paste0("; ", skipped, " blocks over ", max_block, " rows skipped") else ""))
  assign(ck, res, envir = .dq_cache)
  res
}

# Within the duplicate groups found by dq_near_dup (same arguments), groups whose
# copies disagree on `column`: one copy carries a typing error (a misspelt name,
# an id with two characters swapped). Which copy is wrong cannot be told from
# the copies alone, so all copies of such a group are affected; the count is
# the number of groups, i.e. the number of errors to resolve.
dq_dup_disagree <- function(df, column, blocks, name = NULL, key = NULL, min_shared = 6, threshold = 0.8,
                            synonyms = NULL, numeric = character(), ignore = character(), max_block = 400) {
  nd <- dq_near_dup(df, blocks, name, key, min_shared, threshold, synonyms, numeric, ignore, max_block)
  v <- if (!is.null(key) && column == key) .canon_key(df[[column]]) else tolower(trimws(df[[column]]))
  v[.blank(df[[column]])] <- NA
  g <- nd$groups; multi <- g %in% g[duplicated(g)]
  rows <- integer(); ngrp <- 0; swaps <- 0
  for (grp in split(which(multi & !is.na(v)), g[multi & !is.na(v)])) {
    u <- unique(v[grp]); if (length(u) < 2) next
    ngrp <- ngrp + 1; rows <- c(rows, grp)
    swaps <- swaps + any(nchar(u[1]) == nchar(u[-1]) & stringdist(u[1], u[-1], method = "osa") == 1 &
                         stringdist(u[1], u[-1], method = "lv") == 2)
  }
  list(n = ngrp, rows = sort(rows), n_checked = length(unique(g[multi])), value_free = TRUE,
       examples = paste0(ngrp, " duplicate groups whose copies differ in ", column,
                         if (swaps) paste0(" (", swaps, " by two swapped characters)") else "",
                         "; one copy in each is misspelt"))
}

# Values not found in a reference list but within `max_dist` edits of a value in
# it: probably misspelt. Use for names that should match names on another
# sheet. With `x_block` and `ref_block` (e.g. the ward on each side), a value is
# compared only with reference values from the same block: faster, and fewer
# different people with similar names.
dq_near_miss <- function(x, ref, max_dist = 1, min_len = 5, x_block = NULL, ref_block = NULL) {
  k <- tolower(trimws(x)); r <- tolower(trimws(ref))
  xb <- if (is.null(x_block)) rep("", length(x)) else .norm(x_block)
  rb <- if (is.null(ref_block)) rep("", length(ref)) else .norm(ref_block)
  rows <- integer(); nval <- 0
  for (b in unique(xb[!.blank(x)])) {
    rr <- unique(r[rb == b & !.blank(ref)])
    if (!length(rr)) next
    sel <- which(xb == b & !.blank(x) & !(k %in% rr) & nchar(k) >= min_len)
    u <- unique(k[sel]); hit <- u[!is.na(amatch(u, rr, method = "osa", maxDist = max_dist))]
    nval <- nval + length(hit); rows <- c(rows, sel[k[sel] %in% hit])
  }
  list(rows = sort(rows), value_free = TRUE,
       examples = paste0(nval, " distinct values within ", max_dist, " edit of a reference value",
                         if (!is.null(x_block)) " in the same block" else "", ", in ", length(rows), " rows"))
}

# ------------------------------------------------------------------ D08 / D11 against references
# Values not found in a reference vector (another sheet's column, a map file's list).
dq_lookup <- function(x, ref, normalise = FALSE) {
  k <- if (normalise) .norm(x) else x
  r <- if (normalise) .norm(ref) else ref
  bad <- which(!.blank(x) & !(k %in% r))
  list(rows = bad, examples = paste0(length(unique(x[bad])), " distinct values not found"), value_free = TRUE)
}

# A figure from the data against the figure it should equal.
dq_total <- function(observed, expected, label = "") {
  d <- observed - expected
  list(n = abs(d), examples = paste0(label, if (nzchar(label)) ": " else "", "data ", observed,
       ", expected ", expected, ", difference ", sprintf("%+d", as.integer(round(d)))),
       n_checked = expected, value_free = TRUE)
}

# ------------------------------------------------------------------ D09 / D10 summaries
# Values beyond k interquartile ranges from the quartiles.
dq_outlier <- function(x, k = 3) {
  v <- suppressWarnings(as.numeric(x)); q <- quantile(v, c(.25, .75), na.rm = TRUE); r <- diff(q)
  lo <- q[1] - k * r; hi <- q[2] + k * r
  bad <- which(!is.na(v) & (v < lo | v > hi))
  list(rows = bad, examples = paste0("outside ", round(lo, 2), " to ", round(hi, 2), ": ", .tab(v[bad], 6)))
}

# Delay in days between two dates: rows over `max_days` are affected; the
# examples give the distribution.
dq_delay <- function(from, to, max_days = 30) {
  d <- as.integer(dq_as_date(to) - dq_as_date(from))
  bad <- which(!is.na(d) & d > max_days)
  q <- quantile(d, c(.5, .9, .99), na.rm = TRUE)
  list(rows = bad, examples = paste0("delay median ", q[1], ", 90th pct ", q[2], ", 99th pct ", q[3],
       " days; ", length(bad), " over ", max_days), value_free = TRUE)
}

# Days with far more records (or, with `weight`, a far larger total) than the
# days around them: batch entry, a default date, a date filled in for many
# records at once. Expected count = straight line through the `half_window` days
# on each side; a day is flagged when it exceeds that by more than `z` times the
# square root of the expected count and by more than `min_ratio` of it. The first
# and last two days have no days on one side and are not assessed.
# Affected count = the estimated excess records on flagged days.
dq_spike <- function(x, weight = NULL, half_window = 3, z = 4, min_ratio = 0.25) {
  d <- dq_as_date(x); ok <- !is.na(d)
  w <- if (is.null(weight)) rep(1, length(x)) else suppressWarnings(as.numeric(weight))
  if (!any(ok)) return(list(n = 0, examples = "no dates", value_free = TRUE))
  days <- seq(min(d[ok]), max(d[ok]), by = 1)
  cnt <- vapply(split(w[ok], factor(d[ok], levels = days)), sum, 0)
  flag <- character(); excess <- 0; ex <- character()
  for (i in seq_along(days)) {
    nb <- setdiff(max(1, i - half_window):min(length(days), i + half_window), i)
    if (sum(nb < i) < 2 || sum(nb > i) < 2) next   # needs days on both sides: edges are not assessed
    fit <- lm(cnt[nb] ~ nb); e <- max(1, predict(fit, data.frame(nb = i)))
    if (cnt[i] - e > max(z * sqrt(e), min_ratio * e)) {
      flag <- c(flag, format(days[i])); excess <- excess + (cnt[i] - e)
      ex <- c(ex, sprintf("%s: %s, about %s expected", days[i], format(round(cnt[i]), big.mark = ","),
                          format(round(e), big.mark = ",")))
    }
  }
  rows <- which(ok & format(d) %in% flag)
  list(n = round(excess), rows = rows, value_free = TRUE,
       examples = paste0(if (length(flag)) paste(ex, collapse = "; ") else "no day stands out",
                         " (first and last two days not assessed)"))
}

# ------------------------------------------------------------------ D12 personal data
dq_identifying <- function(x) list(rows = which(!.blank(x)), examples = "values not shown: identifies people",
                                   value_free = TRUE)

# ------------------------------------------------------------------ findings
# One row of dq_findings.csv. `n_total` is the number of rows the check looked
# at. Row numbers are Excel row numbers (data row + 1 for the header).
dq_finding <- function(check, res, n_total, identifying = character()) {
  n <- if (!is.null(res$n)) as.integer(res$n) else length(res$rows)
  if (!is.null(res$n_checked)) n_total <- res$n_checked
  ex <- gsub("[\r\n]+", " ", res$examples %||% "")
  # never show values from a column that identifies people
  if (any(unlist(check$columns) %in% identifying) && !isTRUE(res$value_free))
    ex <- "values not shown: the column identifies people"
  data.frame(
    check_id = check$id, dimension = check$dimension, sheet = check$sheet,
    columns = paste(unlist(check$columns), collapse = ";"),
    status = if (n > 0) "present" else "absent",
    n_affected = n, n_checked = as.integer(n_total),
    pct = if (n_total > 0) round(100 * n / n_total, 2) else NA_real_,
    examples = ex,
    excel_rows = if (!is.null(res$rows) && length(res$rows)) paste(head(res$rows + 1, 15), collapse = ";") else "",
    stringsAsFactors = FALSE)
}
`%||%` <- function(a, b) if (is.null(a) || length(a) == 0) b else a

dq_write_findings <- function(findings, path) {
  out <- do.call(rbind, findings)
  write.csv(out, path, row.names = FALSE, na = "")
  invisible(out)
}
