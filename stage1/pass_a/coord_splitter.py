"""Coordinate clause splitter — splits parallel independent VPs at the dep-tree root."""
from __future__ import annotations

from typing import Any, List, Optional

from ..models import ClauseRole, ClauseUnit, RhetoricalRelation, SentenceRecord


class CoordinateClauseSplitter:
    """
    Finds coordinated root-level verbs (conj arc on the ROOT token) and
    splits them into separate CORE ClauseUnits, resolving subject ellipsis
    by copying the subject subtree from the root to any conjunct that lacks one.
    """

    def split(
        self,
        record: SentenceRecord,
        ears_keyword: Optional[str] = None,
        start_counter: int = 1,
    ) -> List[ClauseUnit]:
        doc = record.doc
        if doc is None:
            return self._single(record, ears_keyword, start_counter)

        root = self._find_root(doc)
        if root is None:
            return self._single(record, ears_keyword, start_counter)

        coord_verbs = self._find_coord_verbs(root)
        if len(coord_verbs) < 2:
            return self._single(record, ears_keyword, start_counter)

        subject = self._find_subject(root)
        subject_text = self._subtree_text(subject) if subject else ""

        clauses: List[ClauseUnit] = []
        for i, verb in enumerate(coord_verbs):
            clause_text = self._reconstruct_clause(verb, subject_text, doc)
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
    def _find_root(doc: Any) -> Optional[Any]:
        return next((t for t in doc if t.dep_ == "ROOT"), None)

    @staticmethod
    def _find_coord_verbs(root: Any) -> List[Any]:
        """Collect root + all direct conj children that are verbs."""
        verbs = [root]
        for token in root.children:
            if token.dep_ == "conj" and token.pos_ in ("VERB", "AUX"):
                verbs.append(token)
        return verbs

    @staticmethod
    def _find_subject(verb: Any) -> Optional[Any]:
        """Walk up conj arcs until a nsubj is found."""
        seen = set()
        current = verb
        while current is not None and id(current) not in seen:
            seen.add(id(current))
            subj = next(
                (c for c in current.children if c.dep_ in ("nsubj", "nsubjpass")), None
            )
            if subj:
                return subj
            if current.dep_ == "conj":
                current = current.head
            else:
                break
        return None

    @staticmethod
    def _subtree_text(token: Any) -> str:
        return " ".join(t.text for t in token.subtree)

    @staticmethod
    def _reconstruct_clause(verb: Any, subject_text: str, doc: Any) -> str:
        """Build clause text from verb subtree, excluding conj/cc siblings."""
        tokens = {verb}
        for t in verb.subtree:
            if t.dep_ not in ("conj", "cc") or t is verb:
                tokens.add(t)
        sorted_tokens = sorted(tokens, key=lambda t: t.i)
        vp_text = " ".join(t.text for t in sorted_tokens)

        has_subj = any(t.dep_ in ("nsubj", "nsubjpass") for t in sorted_tokens)
        if subject_text and not has_subj:
            return f"{subject_text} {vp_text}"
        return vp_text

    def _single(
        self,
        record: SentenceRecord,
        ears_keyword: Optional[str],
        start_counter: int,
    ) -> List[ClauseUnit]:
        return [ClauseUnit(
            clause_id=f"S{record.sentence_id}.C{start_counter}",
            text=record.raw_text,
            role=ClauseRole.CORE,
            relation=RhetoricalRelation.NONE,
            parent_id=None,
            source_sentence_id=record.sentence_id,
            ears_keyword=ears_keyword,
        )]
