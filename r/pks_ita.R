# Item tree analysis (pks::ita): a prerequisite relation from response data.
#
# Input:
#   responses  {"items": [...], "matrix": [[0, 1, ...], ...]}
#   params     {"threshold": integer (optional), "search": "local" | "global"}
# Result:
#   items, pairs, relation_form ("transitive_closure")
#   threshold            the threshold L that was used
#   threshold_search     "local" or "global" if L was chosen by the method,
#                        null if it was given
#   candidate_thresholds the thresholds that give a transitive relation
#   counterexamples      per pair in `pairs`: respondents who solved b but not a
#
# Unlike IITA, ITA does not model errors: (a, b) is accepted when at most L
# respondents solved b without solving a, for the largest L that keeps the
# relation transitive and fits the data best. Checked on simulated data:
# I[a, b] = TRUE means a is a prerequisite of b, the platform's direction.

script_dir <- dirname(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)))
source(file.path(script_dir, "common.R"))

run_analysis(packages = c("pks"), analysis = function(input) {
  patterns <- as.matrix(response_frame(input$responses))
  items <- colnames(patterns)
  threshold <- input$params$threshold
  search <- if (is.null(input$params$search)) "local" else input$params$search
  if (!search %in% c("local", "global")) stop("params.search must be local or global.")

  fit <- ita(patterns, L = threshold, search = search)
  if (!is.null(threshold) && !isTRUE(all.equal(fit$L, threshold)))
    stop("pks did not use the given threshold.")

  relation <- unclass(fit$I)[items, items]
  diag(relation) <- FALSE
  index <- which(relation, arr.ind = TRUE)
  index <- index[order(index[, 1], index[, 2]), , drop = FALSE]
  pairs <- lapply(seq_len(nrow(index)), function(i) items[index[i, ]])

  # bb in pks: respondents who failed the row item but solved the column item
  counts <- crossprod(1 - patterns, patterns)
  dimnames(counts) <- list(items, items)

  list(
    items = items,
    pairs = pairs,
    relation_form = "transitive_closure",
    threshold = fit$L,
    threshold_search = if (is.null(threshold)) search else NULL,
    candidate_thresholds = as.integer(fit$transitiveL),
    counterexamples = vapply(pairs, function(p) as.integer(counts[p[1], p[2]]), integer(1))
  )
})
