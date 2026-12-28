# Inductive item tree analysis (DAKS::iita).
#
# Input:
#   responses  {"items": ["a", ...], "matrix": [[0, 1, ...], ...]}
#              respondents x items, binary, columns in item order
#   params     {"version": 1 | 2 | 3}          1 = minimized corrected,
#                                              2 = corrected, 3 = original
# Result:
#   pairs          [["a", "b"], ...]   (a, b) = a is a prerequisite of b
#   relation_form  "transitive_closure" (IITA selects quasi orders)
#   items, diff, error_rate, selection_set_index
#
# Direction was checked on simulated data: DAKS reports (a, b) when solving b
# implies solving a, which is the platform's convention, so nothing is flipped.
# DAKS refers to items by column index; they are mapped back to item ids here.

# DAKS goes through every pair of items again for every candidate relation, with R sets.
# On the fraction subtraction data (536 students) it took 5 s for 8 items, 27 s for 10,
# 2 minutes for 12 and did not finish within 9 minutes for 20. learning_spaces has the
# same algorithm on matrices: the same result, 20 items in 2 s.
MAX_ITEMS <- 12

source(if (file.exists("common.R")) "common.R" else "../common.R")

# DAKS stops with "each item must be solved at least once" also when every item was
# solved, but whoever solved one of them solved all the others too: that item has no
# counterexamples, which the method divides by. Say what is really the case.
explain_refusal <- function(error, frame) {
  if (!grepl("solved at least once", conditionMessage(error))) stop(error)
  unsolved <- names(frame)[colSums(frame) == 0]
  if (length(unsolved)) stop("IITA needs every item solved at least once; nobody solved ", paste(unsolved, collapse = ", "), ".")
  all_others <- names(frame)[sapply(seq_along(frame), function(j) all(frame[frame[[j]] == 1, ] == 1))]
  stop("IITA cannot use these responses: everyone who solved ", paste(all_others, collapse = ", "),
       " solved all the other items too, so there are no exceptions to estimate errors from. ",
       "More students, or item tree analysis (pks.ita), can help.")
}

run_analysis(packages = c("DAKS"), analysis = function(input) {
  frame <- response_frame(input$responses)
  if (ncol(frame) > MAX_ITEMS) {
    stop("IITA in DAKS is too slow for ", ncol(frame), " items; it can take hours above ", MAX_ITEMS,
         ". Use iita from learning_spaces instead: it gives the same result in seconds.")
  }
  version <- if (is.null(input$params$version)) 2L else as.integer(input$params$version)
  if (!version %in% 1:3) stop("params.version must be 1, 2 or 3.")

  fit <- tryCatch(iita(frame, v = version), error = function(e) explain_refusal(e, frame))

  items <- colnames(frame)
  pairs <- lapply(as.list(fit$implications), function(t) items[c(t[[1]], t[[2]])])

  list(
    items = items,
    pairs = pairs,
    relation_form = "transitive_closure",
    diff = fit$diff,
    error_rate = fit$error.rate,
    selection_set_index = fit$selection.set.index
  )
})
