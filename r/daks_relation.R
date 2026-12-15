# Prerequisite relation of a knowledge structure (DAKS::state2imp).
#
# Input:
#   structure  {"items": [...], "states": [[0, 1, ...], ...]}
# Result:
#   items, pairs ((a, b) = a is a prerequisite of b), relation_form
#   ("transitive_closure": the surmise relation is a quasi order)
#
# The relation holds (a, b) when every state that contains b also contains a.
# For a knowledge space built from a relation, this gives the closure of that
# relation back. For a structure that is not closed under union, building the
# space from this relation gives a larger structure. DAKS refers to items by
# column index; they are mapped back to item ids here.

script_dir <- dirname(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)))
source(file.path(script_dir, "common.R"))

run_analysis(packages = c("DAKS", "sets"), analysis = function(input) {
  items <- input$structure$items
  implications <- state2imp(unname(structure_matrix(input$structure)))

  index <- do.call(rbind, lapply(as.list(implications), function(t) c(t[[1]], t[[2]])))
  if (is.null(index)) index <- matrix(integer(0), ncol = 2)
  index <- index[index[, 1] != index[, 2], , drop = FALSE]
  index <- index[order(index[, 1], index[, 2]), , drop = FALSE]

  list(
    items = items,
    pairs = lapply(seq_len(nrow(index)), function(i) items[index[i, ]]),
    relation_form = "transitive_closure"
  )
})
