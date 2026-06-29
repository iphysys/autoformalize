"""Simultaneous-action splitter for 'and simultaneously / at the same time' patterns."""
from __future__ import annotations

import re
from typing import Any, List, Optional

from ..models import ClauseRole, ClauseUnit, RhetoricalRelation, SentenceRecord

_SIMUL_PATTERNS = [
    re.compile(r"\bsimultaneously\b",    re.IGNORECASE),
    re.compile(r"\bat the same time\b",  re.IGNORECASE),
    re.compile(r"\band also\b",          re.IGNORECASE),
    re.compile(r"\bas well as\b",        re.IGNORECASE),
]


class SimultaneousActionSplitter:
    """
    Detects explicit simultaneity markers between coordinated VPs sharing one
    subject and produces two CORE clauses.  Only fires when the marker
    connects two verb phrases — single-verb sentences are left untouched.
    """

    def should_split(self, text: str) -> bool:
        return any(p.search(text) for p in _SIMUL_PATTERNS)

    def split(
        self,
        record: SentenceRecord,
        ears_keyword: Optional[str] = None,
        start_counter: int = 1,
    ) -> List[ClauseUnit]:
        if not self.should_split(record.raw_text):
            return []
        doc = record.doc
        if doc is None:
            return []

        root = next((t for t in doc if t.dep_ == "ROOT"), None)
        if root is None:
            return []

        subject = self._find_subject(root)
        subject_text = " ".join(t.text for t in subject.subtree) if subject else ""

        coord_verbs = self._find_simul_coord_verbs(root)
        if len(coord_verbs) < 2:
            return []

        clauses: List[ClauseUnit] = []
        for i, verb in enumerate(coord_verbs):
            vp_tokens = [
                t for t in verb.subtree
                if t.dep_ not in ("conj", "cc", "advmod") or t is verb
            ]
            # Exclude simultaneity adverbs from the reconstructed VP
            vp_tokens = [
                t for t in vp_tokens
                if not any(p.search(t.text) for p in _SIMUL_PATTERNS)
            ]
            vp_text = " ".join(t.text for t in sorted(vp_tokens, key=lambda t: t.i))

            has_subj = any(t.dep_ in ("nsubj", "nsubjpass") for t in vp_tokens)
            clause_text = (f"{subject_text} {vp_text}" if subject_text and not has_subj
                           else vp_text)

            clauses.append(ClauseUnit(
                clause_id=f"S{record.sentence_id}.C{start_counter + i}",
                text=clause_text.strip(),
                role=ClauseRole.CORE,
                relation=RhetoricalRelation.COORDINATION,
                parent_id=None,
                source_sentence_id=record.sentence_id,
                ears_keyword=ears_keyword,
            ))

        return clauses

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _find_subject(verb: Any) -> Optional[Any]:
        return next(
            (c for c in verb.children if c.dep_ in ("nsubj", "nsubjpass")), None
        )

    @staticmethod
    def _find_simul_coord_verbs(root: Any) -> List[Any]:
        """Return root + conj children whose cc/advmod contains a simul marker."""
        verbs = [root]
        for child in root.children:
            if child.dep_ == "conj" and child.pos_ in ("VERB", "AUX"):
                adjacents = [c.text for c in child.children
                             if c.dep_ in ("cc", "advmod", "mark")]
                combined = " ".join(adjacents)
                if any(p.search(combined) for p in _SIMUL_PATTERNS):
                    verbs.append(child)
        return verbs
