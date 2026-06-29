"""Post-split invariant checker for ClauseUnit objects."""
from __future__ import annotations

import re
from typing import List

from ..models import ClauseRole, ClauseUnit

_MODALS = {"shall", "should", "will", "must", "may", "might", "can", "could", "would"}

# Subject-starter heuristic: first token is a determiner, pronoun, or known noun
_SUBJ_STARTERS = {
    "the", "a", "an", "this", "that", "all", "each", "every", "its", "their",
    "flight", "uav", "autopilot", "system", "controller", "aircraft", "sensor",
    "wing", "engine", "payload", "landing", "battery", "ground",
}

# Two independent clauses joined: ", <conj> <subject> <modal>"
_INDEPENDENT_COORD_RE = re.compile(
    r",\s+(and|or|but)\s+\w[\w\s]*(shall|should|will|must)", re.IGNORECASE
)


class ClauseValidator:
    """
    Validates that a ClauseUnit satisfies the three Pass-A output invariants:
      1. Single finite verb
      2. Single modal (or none)
      3. CORE clauses have an identifiable subject
    Returns a list of violation names (empty = valid).
    """

    def validate(self, clause: ClauseUnit) -> List[str]:
        violations: List[str] = []
        text = clause.text

        if clause.role == ClauseRole.CORE:
            if not self._has_subject_signal(text):
                violations.append("missing_subject")
            if self._has_independent_coord(text):
                violations.append("compound_clause_unsplit")

        if self._count_modals(text) > 1:
            violations.append("multiple_modals")

        return violations

    def is_valid(self, clause: ClauseUnit) -> bool:
        return len(self.validate(clause)) == 0

    # ------------------------------------------------------------------

    @staticmethod
    def _has_subject_signal(text: str) -> bool:
        words = text.strip().split()
        if not words:
            return False
        first = words[0].lower()
        return first in _SUBJ_STARTERS or (words[0][0].isupper() and words[0].isalpha())

    @staticmethod
    def _has_independent_coord(text: str) -> bool:
        return bool(_INDEPENDENT_COORD_RE.search(text))

    @staticmethod
    def _count_modals(text: str) -> int:
        words = {w.lower().strip(".,;:") for w in text.split()}
        return sum(1 for m in _MODALS if m in words)
