# Prerequisite relation of a knowledge structure (kst: as.relation).
#
# Input:
#   structure  {"items": [...], "states": [[0, 1, ...], ...]}
# Result:
#   items, pairs ((a, b) = a is a prerequisite of b), relation_form
#   ("transitive_closure": the surmise relation is a quasi order)
#
# The relation holds (a, b) when every state that contains b also contains a.
# kst returns it as a reflexive relation; reflexive pairs are dropped here,
# as everywhere on the platform. Checked: incidence[a, b] = 1 means a is a
# prerequisite of b, the platform's direction.

script_dir <- dirname(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)))
source(file.path(script_dir, "common.R"))

run_analysis(packages = c("kst", "sets", "relations"), analysis = function(input) {
  items <- input$structure$items
  incidence <- relation_incidence(as.relation(kst_structure(input$structure)))[items, items, drop = FALSE]
  diag(incidence) <- 0

  index <- which(incidence == 1, arr.ind = TRUE)
  index <- index[order(index[, 1], index[, 2]), , drop = FALSE]

  list(
    items = items,
    pairs = lapply(seq_len(nrow(index)), function(i) items[index[i, ]]),
    relation_form = "transitive_closure"
  )
})
