# An example analysis: Rscript strict.R <input.json> <output.json>
#
# Input:  responses {"items", "matrix"}, params {"tolerance"}
# Result: items, pairs; (a, b) means a is a prerequisite of b
#
# common.R reads the input, catches errors and records the versions of R and of `packages`.

source(if (file.exists("common.R")) "common.R" else "../common.R")

run_analysis(packages = c("jsonlite"), analysis = function(input) {
  frame <- response_frame(input$responses)
  items <- colnames(frame)
  pairs <- list()
  for (a in items) for (b in items) {
    broken <- sum(frame[[b]] == 1 & frame[[a]] == 0)
    if (a != b && broken <= input$params$tolerance * nrow(frame)) pairs[[length(pairs) + 1]] <- c(a, b)
  }
  list(items = I(items), pairs = pairs, relation_form = "as_given")
})
