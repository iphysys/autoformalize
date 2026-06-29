"""Subordinate clause extractor — DisSim-style 7-rule dependency-tree scanner."""
from __future__ import annotations

from typing import Any, List, Optional

from ..models import ClauseRole, ClauseUnit, RhetoricalRelation, SentenceRecord

_CONDITIONAL_LEMMAS = {"if", "unless", "provided", "assuming"}
_TEMPORAL_LEMMAS    = {"while", "when", "before", "after", "until", "as",
                       "once", "whenever", "as soon as"}
_PURPOSE_LEMMAS     = {"to", "in", "so"}
_EVENT_LEMMAS       = {"when"}   # EARS Event-driven → CONDITION role


class SubordinateClauseExtractor:
    """
    Applies 7 priority-ordered rules against the spaCy dependency tree to
    extract subordinate clauses as CONTEXT or CONDITION ClauseUnits.

    Rules (in priority order):
      1. Adverbial conditional   (if / unless)        → CONDITION / CONDITION
      2. Adverbial temporal      (when / while / …)   → CONDITION or CONTEXT / TEMPORAL
      3. Adverbial purpose       (to / in order to)   → CONTEXT / PURPOSE
      4. Non-defining rel clause (relcl + comma)       → CONTEXT / ELABORATION
      5. Defining rel clause     (relcl, no comma)     → CONTEXT / ELABORATION
      6. Coord VP (already handled by CoordSplitter)  — skipped here
      7. Apposition              (appos)               → CONTEXT / ELABORATION
    """

    def extract(
        self,
        record: SentenceRecord,
        core_id: str,
        ears_keyword: Optional[str] = None,
    ) -> List[ClauseUnit]:
        doc = record.doc
        if doc is None:
            return []

        results: List[ClauseUnit] = []
        ctx_counter = 0

        def next_ctx_id() -> str:
            nonlocal ctx_counter
            ctx_counter += 1
            return f"S{record.sentence_id}.CTX{ctx_counter}"

        for token in doc:
            # Rule 1: Adverbial conditional
            if token.dep_ == "mark" and token.lemma_.lower() in _CONDITIONAL_LEMMAS:
                text = self._advcl_text(token)
                if text:
                    kw = token.lemma_.lower().capitalize()
                    results.append(ClauseUnit(
                        clause_id=next_ctx_id(),
                        text=text,
                        role=ClauseRole.CONDITION,
                        relation=RhetoricalRelation.CONDITION,
                        parent_id=core_id,
                        source_sentence_id=record.sentence_id,
                        ears_keyword=kw,
                    ))

            # Rule 2: Adverbial temporal
            elif token.dep_ == "mark" and token.lemma_.lower() in _TEMPORAL_LEMMAS:
                text = self._advcl_text(token)
                if text:
                    kw = token.lemma_.lower().capitalize()
                    role = (ClauseRole.CONDITION
                            if token.lemma_.lower() in _EVENT_LEMMAS
                            else ClauseRole.CONTEXT)
                    results.append(ClauseUnit(
                        clause_id=next_ctx_id(),
                        text=text,
                        role=role,
                        relation=RhetoricalRelation.TEMPORAL,
                        parent_id=core_id,
                        source_sentence_id=record.sentence_id,
                        ears_keyword=kw,
                    ))

            # Rule 3: Purpose clause
            elif (
                token.dep_ == "advcl"
                and any(c.dep_ == "mark" and c.lemma_.lower() in _PURPOSE_LEMMAS
                        for c in token.children)
            ):
                text = " ".join(t.text for t in token.subtree)
                results.append(ClauseUnit(
                    clause_id=next_ctx_id(),
                    text=text,
                    role=ClauseRole.CONTEXT,
                    relation=RhetoricalRelation.PURPOSE,
                    parent_id=core_id,
                    source_sentence_id=record.sentence_id,
                    ears_keyword=None,
                ))

            # Rules 4 & 5: Relative clause
            elif token.dep_ == "relcl":
                text = self._resolve_relative(token)
                results.append(ClauseUnit(
                    clause_id=next_ctx_id(),
                    text=text,
                    role=ClauseRole.CONTEXT,
                    relation=RhetoricalRelation.ELABORATION,
                    parent_id=core_id,
                    source_sentence_id=record.sentence_id,
                    ears_keyword=None,
                ))

            # Rule 7: Apposition
            elif token.dep_ == "appos":
                antecedent = self._subtree_text(token.head)
                appos_text = self._subtree_text(token)
                text = f"{antecedent} is {appos_text}"
                results.append(ClauseUnit(
                    clause_id=next_ctx_id(),
                    text=text,
                    role=ClauseRole.CONTEXT,
                    relation=RhetoricalRelation.ELABORATION,
                    parent_id=core_id,
                    source_sentence_id=record.sentence_id,
                    ears_keyword=None,
                ))

        return results

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _advcl_text(marker: Any) -> Optional[str]:
        """Return the text of the advcl clause that owns this marker token."""
        parent = marker.head
        if parent.dep_ == "advcl":
            return " ".join(t.text for t in parent.subtree)
        return None

    @staticmethod
    def _resolve_relative(relcl: Any) -> str:
        """Replace the relative pronoun with the antecedent noun phrase."""
        antecedent_text = " ".join(
            t.text for t in relcl.head.subtree if t not in set(relcl.subtree)
        )
        rel_tokens = list(relcl.subtree)
        rel_text_parts = [t.text for t in rel_tokens]

        for i, token in enumerate(rel_tokens):
            if token.lemma_ in ("which", "that", "who", "whom"):
                rel_text_parts[i] = antecedent_text
                break

        return " ".join(rel_text_parts)

    @staticmethod
    def _subtree_text(token: Any) -> str:
        return " ".join(t.text for t in token.subtree)
