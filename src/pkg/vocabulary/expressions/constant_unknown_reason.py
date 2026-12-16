"""Why a constant has no value for a rule: the reasons a fact is unknown, so that a rule can tell 'fine' from 'not known'."""
from __future__ import annotations

from enum import StrEnum


class ConstantUnknownReason(StrEnum):
    """The cause of a missing constant value. A bare `None` says only that nothing is known; each member says why, so that a
    rule states in one place what it does for each cause (report, skip, or say unknown)."""

    NO_INSTANCE = "no_instance"  # no instance in the files linted: the module is judged at its defaults, or not built at all
    NO_ELABORATED_INSTANCE = "no_elaborated_instance"  # instantiated in the files linted, but no instance is elaborated (every one sits in a generate branch the design does not select)
    NOT_CONSTANT = "not_constant"  # the expression is a runtime value; the language gives it no compile-time value
    UNFOLDABLE = "unfoldable"  # a constant the compiler could not reduce to an integer (real, string, X or Z, a type)
    DEAD_BRANCH = "dead_branch"  # the code sits in a generate branch that no instance elaborates
    LIMIT_REACHED = "limit_reached"  # the instance limit was reached before this instance was built
    UNRESOLVED = "unresolved"  # a name the analysis could not resolve (a type parameter, a hierarchical name)
    CONFLICTING = "conflicting"  # two places gave one expression different answers (a generate-loop variable, a function body)
