# Probabilistic assessment of respondents with a BLIM (pks::blim + predict).
#
# Input:
#   structure  {"items": [...], "states": [[0, 1, ...], ...]}
#   responses  {"items": [...], "matrix": [[0, 1, ...], ...]}  same items, any order
#   params     {"method": "ML" | "MD" | "MDML"}  how the BLIM is estimated
# Result:
#   items, method, n_respondents
#   respondents  one entry per response row, in input order:
#     state         0/1 row over `items`: the most probable knowledge state
#     probability   posterior probability of that state given the responses
#     outer_fringe  items not in the state that can be learned next
#     inner_fringe  items in the state that were learned last
#
# The BLIM is fitted on the same responses, then every response pattern gets
# the state with the highest posterior probability (ties: first state in the
# order of the input). Unlike kst.assess, a careless error or a lucky guess
# does not move a respondent to a wrong state if the model finds it unlikely.
# predict.blim exists from pks 0.7-0. pks matches columns by position, so
# both K and the responses are put in the structure's item order.

script_dir <- dirname(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)))
source(file.path(script_dir, "common.R"))

run_analysis(packages = c("pks"), analysis = function(input) {
  if (packageVersion("pks") < "0.7.0") stop("pks.assess needs pks 0.7-0 or newer (predict.blim).")
  items <- input$structure$items
  method <- if (is.null(input$params$method)) "ML" else input$params$method
  if (!method %in% c("ML", "MD", "MDML")) stop("params.method must be ML, MD or MDML.")

  K <- structure_matrix(input$structure)
  patterns <- aligned_responses(input$responses, items)

  fit <- blim(K, as.pattern(patterns, freq = TRUE), method = method)
  posterior <- predict(fit, newdata = as.pattern(patterns), type = "probs", method = method, quiet = TRUE)

  outer <- getKFringe(K, outer = TRUE)
  inner <- getKFringe(K, outer = FALSE)

  respondents <- lapply(seq_len(nrow(posterior)), function(i) {
    k <- which.max(posterior[i, ])
    list(
      state = unname(K[k, ]),
      probability = unname(posterior[i, k]),
      outer_fringe = state_items(outer[k, ], items),
      inner_fringe = state_items(inner[k, ], items)
    )
  })

  list(
    items = items,
    method = method,
    n_respondents = nrow(patterns),
    respondents = respondents
  )
})
