"""Parameters that several analyses share, described once.

When two packages offer the same method (e.g. IITA in DAKS and in
learning_spaces), they take the same parameter, so the user sees the same
choice whichever package they pick.
"""

from ._parameters import Choice, Parameter

IITA_VERSION = Parameter(
    name="version",
    type="integer",
    description="Which IITA algorithm to use.",
    default=2,
    choices=(
        Choice(1, "minimized corrected IITA"),
        Choice(2, "corrected IITA"),
        Choice(3, "original IITA"),
    ),
)

BLIM_METHOD = Parameter(
    name="method",
    type="string",
    description="How the model parameters are estimated.",
    default="ML",
    choices=(
        Choice("ML", "maximum likelihood (EM algorithm)"),
        Choice("MD", "minimum discrepancy: fewest expected careless errors and lucky guesses"),
        Choice("MDML", "minimum discrepancy maximum likelihood"),
    ),
)
