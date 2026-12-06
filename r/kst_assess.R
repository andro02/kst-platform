# Deterministic assessment of respondents (kst::kassess) with fringes.
#
# Input:
#   structure  {"items": [...], "states": [[0, 1, ...], ...]}
#   responses  {"items": [...], "matrix": [[0, 1, ...], ...]}  same items, any order
# Result:
#   items, method ("deterministic"), n_respondents
#   respondents  one entry per response row, in input order:
#     state         0/1 row over `items`: the knowledge state assigned
#     outer_fringe  items not in the state that can be learned next
#                   (adding one gives another state of the structure)
#     inner_fringe  items in the state that were learned last
#                   (removing one gives another state of the structure)
#
# kassess simulates an adaptive test: it asks the item contained in about half
# of the remaining states and answers it from the response pattern, until one
# state is left. A pattern that is not a state of the structure therefore ends
# in some nearby state, and which one depends on the order of the questions.

script_dir <- dirname(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)))
source(file.path(script_dir, "common.R"))

run_analysis(packages = c("kst", "sets", "relations"), analysis = function(input) {
  items <- input$structure$items
  structure <- kst_structure(input$structure)
  patterns <- aligned_responses(input$responses, items)

  assigned <- kassess(structure, rpatterns = patterns)

  # Fringes depend only on the state, so compute them once per distinct state.
  fringes <- list()
  respondents <- lapply(assigned, function(state) {
    ids <- as.character(unlist(as.list(state)))
    key <- paste0("state:", paste(sort(ids), collapse = ","))  # never empty: R drops "" names
    if (is.null(fringes[[key]])) {
      fringes[[key]] <<- list(
        outer = as.character(unlist(as.list(kfringe_outer(structure, state = state)))),
        inner = as.character(unlist(as.list(kfringe_inner(structure, state = state))))
      )
    }
    list(
      state = as.integer(items %in% ids),
      outer_fringe = I(items[items %in% fringes[[key]]$outer]),
      inner_fringe = I(items[items %in% fringes[[key]]$inner])
    )
  })

  list(
    items = items,
    method = "deterministic",
    n_respondents = nrow(patterns),
    respondents = unname(respondents)
  )
})
