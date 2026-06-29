"""Post-normalization quality gate — flags (never hard-rejects) obligations."""
from __future__ import annotations

import re
from typing import List

from .models import NuclearObligation

_MODAL_WORDS = {"shall", "should", "will", "must", "may", "might", "can", "could", "would"}

# Matches two independent obligation clauses joined with and/or
_COMPOUND_RE = re.compile(
    r"\b(shall|should|will|must)\b.+\b(and|or)\b.+\b(shall|should|will|must)\b",
    re.IGNORECASE,
)

# Matches a bare pronoun subject
_PRONOUN_RE = re.compile(r"^(it|they|this|that|its|their)$", re.IGNORECASE)

# Unit tokens accepted adjacent to a numeric constraint value
_UNIT_TOKENS = {
    "m", "s", "kg", "kts", "knots", "hz", "ms", "ft", "lb", "lbs",
    "n", "nm", "degrees", "degree", "%", "m/s", "km/h", "v", "volts",
    "rpm", "g", "mach", "bar", "psi", "rad",
}


class QualityGate:
    """
    Runs all 7 singularity / coherence checks defined in the sprint plan.
    Flags are appended to NuclearObligation.quality_flags; the obligation
    is returned regardless so downstream human review can triage.
    """

    def check(self, obligation: NuclearObligation) -> NuclearObligation:
        flags: List[str] = list(obligation.quality_flags)

        flags.extend(self._check_singularity(obligation))
        flags.extend(self._check_single_modal(obligation))
        flags.extend(self._check_subject(obligation))
        flags.extend(self._check_action(obligation))
        flags.extend(self._check_pronoun(obligation))
        flags.extend(self._check_double_negation(obligation))
        flags.extend(self._check_bare_number(obligation))

        obligation.quality_flags = flags
        return obligation

    # ------------------------------------------------------------------
    # Individual checks (each returns a list of zero or one flag strings)
    # ------------------------------------------------------------------

    @staticmethod
    def _check_singularity(o: NuclearObligation) -> List[str]:
        if _COMPOUND_RE.search(o.canonical_string):
            return ["compound_action_remains"]
        return []

    @staticmethod
    def _check_single_modal(o: NuclearObligation) -> List[str]:
        action = o.slots.action or ""
        count = sum(1 for w in action.lower().split() if w in _MODAL_WORDS)
        return ["multiple_modals"] if count > 1 else []

    @staticmethod
    def _check_subject(o: NuclearObligation) -> List[str]:
        return ["no_subject"] if not o.slots.subject else []

    @staticmethod
    def _check_action(o: NuclearObligation) -> List[str]:
        return ["no_action"] if not o.slots.action else []

    @staticmethod
    def _check_pronoun(o: NuclearObligation) -> List[str]:
        subject = (o.slots.subject or "").strip()
        return ["unresolved_pronoun"] if _PRONOUN_RE.fullmatch(subject) else []

    @staticmethod
    def _check_double_negation(o: NuclearObligation) -> List[str]:
        action = (o.slots.action or "").lower()
        if "not not" in action or "never not" in action or "not never" in action:
            return ["double_negation"]
        return []

    @staticmethod
    def _check_bare_number(o: NuclearObligation) -> List[str]:
        constraint = (o.slots.constraint or "").lower()
        if not re.search(r"\b\d+(?:\.\d+)?\b", constraint):
            return []
        # Accept unit as a whole word, or directly suffixed to a digit (e.g. "15%", "55kts")
        has_unit = any(
            re.search(rf"(?:\d|^|\s){re.escape(unit)}(?:\b|$)", constraint)
            for unit in _UNIT_TOKENS
        )
        return [] if has_unit else ["bare_number_constraint"]
