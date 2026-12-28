# Cognitive diagnosis with the DINA or DINO model (CDM::din).
#
# Input:
#   responses  {"items", "matrix"}                      respondents x items, 0/1
#   q_matrix   {"items", "competencies", "cells"}       items x competencies, 0/1
#   params     {"rule": "DINA" | "DINO"}
# Result:
#   items, competencies, rule, n_respondents
#   respondents   one entry per response row, in input order:
#     mastered      0/1 per competency, the most probable profile (MAP)
#     probability   probability of mastery per competency
#   guess, slip   per item: solving it without the competencies, failing with them
#   prevalence    per competency: estimated share of respondents who mastered it
#   log_likelihood, n_parameters, aic, bic, converged, iterations
#
# din() matches the rows of the Q-matrix to the columns of the data by position, so
# the rows are put in the order of the responses' items here, by name.
#
# A probability near 0.5 is common and means the responses say nothing about that
# competency (e.g. every item that needs it also needs one the respondent lacks);
# the estimate is then only the model's prior. So probabilities are always returned.

script_dir <- dirname(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)))
source(file.path(script_dir, "common.R"))

listed <- function(x) paste(x, collapse = ", ")

run_analysis(packages = c("CDM"), analysis = function(input) {
  frame <- response_frame(input$responses)
  items <- colnames(frame)
  competencies <- input$q_matrix$competencies
  q <- matrix(as.integer(unlist(input$q_matrix$cells)), nrow = length(input$q_matrix$items),
              dimnames = list(input$q_matrix$items, competencies))

  without <- setdiff(items, rownames(q))
  extra <- setdiff(rownames(q), items)
  if (length(without) || length(extra)) {
    stop("The Q-matrix and the responses must be about the same items.",
         if (length(without)) paste0(" Only in the responses: ", listed(without), "."),
         if (length(extra)) paste0(" Only in the Q-matrix: ", listed(extra), "."))
  }
  q <- q[items, , drop = FALSE]
  if (any(rowSums(q) == 0)) stop("These items require no competency in the Q-matrix: ", listed(items[rowSums(q) == 0]), ".")
  if (any(colSums(q) == 0)) stop("No item requires these competencies, so nothing can be said about them: ",
                                 listed(competencies[colSums(q) == 0]), ".")
  if (ncol(q) > 12) stop("At most 12 competencies: the model has a class for every combination of them.")
  if (nrow(frame) < 2) stop("At least two respondents are needed.")

  model <- din(frame, as.data.frame(q), rule = input$params$rule, progress = FALSE)

  posterior <- as.matrix(model$pattern[, paste0("post.attr", seq_along(competencies)), drop = FALSE])
  profiles <- as.character(model$pattern$map.est)
  respondents <- lapply(seq_len(nrow(frame)), function(i) list(
    mastered = I(as.integer(strsplit(profiles[i], "")[[1]])),
    probability = I(unname(posterior[i, ]))
  ))
  named <- function(values, names) setNames(as.list(as.numeric(values)), names)

  list(
    items = I(items),
    competencies = I(competencies),
    rule = input$params$rule,
    n_respondents = nrow(frame),
    respondents = respondents,
    guess = named(model$guess$est, items),
    slip = named(model$slip$est, items),
    prevalence = named(model$skill.patt[, 1], competencies),
    log_likelihood = as.numeric(model$loglike),
    n_parameters = as.numeric(model$Npars),
    aic = model$AIC,
    bic = model$BIC,
    converged = isTRUE(model$converged),
    iterations = model$iter
  )
})
