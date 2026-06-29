"""Dependency-parse-driven slot extractor — fills SlotSchema from spaCy doc."""
from __future__ import annotations

from typing import Any, Optional

from ..models import ClauseRole, ClauseUnit, SlotSchema

# Temporal cue words — used to disambiguate timing vs. constraint preps
_TEMPORAL_CUES = {
    "second", "seconds", "millisecond", "milliseconds",
    "minute", "minutes", "hour", "hours",
    "cycle", "cycles", "hz", "ms", "timepoint",
    "immediately", "eventually", "always", "never", "finally",
}

_OBJ_DEPS   = {"dobj", "attr", "oprd", "nsubjpass"}
_SUBJ_DEPS  = {"nsubj", "nsubjpass", "csubj"}


class DependencySlotExtractor:
    """
    Maps spaCy dependency labels to ISO 29148 / FRETish slot fields.
    Processes a single re-parsed ClauseUnit doc (not the full sentence doc).
    """

    def extract(self, clause: ClauseUnit, doc: Any) -> SlotSchema:
        slots = SlotSchema()

        root = next((t for t in doc if t.dep_ == "ROOT"), None)
        if root is None:
            return slots

        # Subject (ARG0)
        subj = next((t for t in root.children if t.dep_ in _SUBJ_DEPS), None)
        if subj:
            slots.subject = self._subtree_text(subj)

        # Action: aux chain + root + negation
        slots.action = self._extract_action(root)

        # Object (ARG1)
        obj = next((t for t in root.children if t.dep_ in _OBJ_DEPS), None)
        if obj:
            slots.obj = self._subtree_text(obj)

        # Timing: advmod or prep whose subtree contains a temporal cue
        for child in root.children:
            if child.dep_ in ("advmod", "prep") and self._is_temporal(child):
                slots.timing = self._subtree_text(child)
                break

        # Constraint: first prep phrase with a numeric that is NOT temporal
        for child in root.children:
            if child.dep_ == "prep" and not self._is_temporal(child):
                if self._has_numeric(child):
                    slots.constraint = self._subtree_text(child)
                    break

        # Condition: forwarded from parent context in the pipeline
        # (Not set here — ClauseNormalizer injects it from the CONDITION clause)

        # Scope: When the clause carries a TEMPORAL/While context itself
        if clause.ears_keyword == "While" and clause.role == ClauseRole.CONTEXT:
            slots.scope = clause.text

        return slots

    # ------------------------------------------------------------------

    @staticmethod
    def _extract_action(root: Any) -> str:
        aux_tokens = sorted(
            (t for t in root.children if t.dep_ in ("aux", "auxpass")),
            key=lambda t: t.i,
        )
        neg_tokens = [t for t in root.children if t.dep_ == "neg"]

        all_action = sorted(aux_tokens + [root] + neg_tokens, key=lambda t: t.i)
        return " ".join(t.text for t in all_action)

    @staticmethod
    def _is_temporal(token: Any) -> bool:
        subtree_words = {t.text.lower() for t in token.subtree}
        return bool(subtree_words & _TEMPORAL_CUES) or any(
            t.pos_ == "NUM" for t in token.subtree
        )

    @staticmethod
    def _has_numeric(token: Any) -> bool:
        return any(t.pos_ == "NUM" or t.like_num for t in token.subtree)

    @staticmethod
    def _subtree_text(token: Any) -> str:
        return " ".join(t.text for t in token.subtree)
