# Knowledge space spanned by a prerequisite relation (DAKS::imp2state).
#
# Input:
#   relation  {"items": [...], "pairs": [["a", "b"], ...], "relation_form": ...}
#             (a, b) = a is a prerequisite of b
# Result:
#   items   item ids, in the same order as the input
#   states  [[0, 1, ...], ...]  one row per state, columns in item order,
#           sorted by size, then states with earlier items first
#
# imp2state needs the transitive closure: with only direct links it silently
# returns wrong states (e.g. {b, c} without a for a -> b -> c). The closure is
# computed here, whatever the input's relation_form. DAKS refers to items by
# column index, so pairs are passed as index tuples. Same result as kst.space
# and learning_spaces.space for the same relation.

script_dir <- dirname(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)))
source(file.path(script_dir, "common.R"))

run_analysis(packages = c("DAKS", "sets"), analysis = function(input) {
  items <- input$relation$items
  closed <- transitive_closure(relation_matrix(input$relation))

  index <- which(closed == 1L, arr.ind = TRUE)
  implications <- as.set(lapply(seq_len(nrow(index)), function(i) tuple(index[i, 1], index[i, 2])))

  states <- unique(imp2state(implications, length(items)))
  storage.mode(states) <- "integer"
  states <- states[do.call(order, c(list(rowSums(states)), as.data.frame(-states))), , drop = FALSE]

  list(items = items, states = unname(states))
})
