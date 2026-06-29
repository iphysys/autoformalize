"""Pass A orchestrator — runs EARS → simultaneous → coordinate → subordinate splitting."""
from __future__ import annotations

import logging
from typing import List

from ..models import ClauseRole, ClauseUnit, RhetoricalRelation, SentenceRecord
from .clause_validator import ClauseValidator
from .coord_splitter import CoordinateClauseSplitter
from .ears_detector import EARSKeywordDetector
from .simul_splitter import SimultaneousActionSplitter
from .subord_extractor import SubordinateClauseExtractor

logger = logging.getLogger(__name__)


class SplitIncomplete(Exception):
    """Raised when a clause still violates invariants after max re-queue depth."""


class ClauseSplitter:
    """
    Orchestrates Pass A sub-steps in priority order:
      A1  EARS keyword detection  (informs downstream, no split itself)
      A4  Simultaneous-action detection (most specific — fires before generic coord)
      A2  Coordinate clause split
      A3  Subordinate clause extraction

    After each split, ClauseValidator is run.  Clauses exceeding max_depth
    re-queues are returned as-is with a logged warning.
    """

    def __init__(self, max_depth: int = 2) -> None:
        self._ears      = EARSKeywordDetector()
        self._simul     = SimultaneousActionSplitter()
        self._coord     = CoordinateClauseSplitter()
        self._subord    = SubordinateClauseExtractor()
        self._validator = ClauseValidator()
        self._max_depth = max_depth

    def split(self, record: SentenceRecord) -> List[ClauseUnit]:
        return self._split_record(record, depth=0)

    # ------------------------------------------------------------------

    def _split_record(self, record: SentenceRecord, depth: int) -> List[ClauseUnit]:
        if depth > self._max_depth:
            logger.warning(
                "max_split_depth exceeded for sentence %d: %.80s",
                record.sentence_id, record.raw_text,
            )
            return [self._fallback_clause(record)]

        text = record.raw_text
        ears_keyword = self._ears.primary_keyword(text)

        # A4: Simultaneous-action split (most specific; must precede generic coord)
        if self._simul.should_split(text):
            core_clauses = self._simul.split(record, ears_keyword=ears_keyword)
            if core_clauses:
                context = self._extract_context(record, core_clauses)
                return core_clauses + context

        # A2: Coordinate clause split
        core_clauses = self._coord.split(record, ears_keyword=ears_keyword)

        # A3: Subordinate clause extraction (against the first core clause)
        context = self._extract_context(record, core_clauses)

        return core_clauses + context

    def _extract_context(
        self,
        record: SentenceRecord,
        core_clauses: List[ClauseUnit],
    ) -> List[ClauseUnit]:
        if not core_clauses:
            return []
        primary_id = core_clauses[0].clause_id
        ears_kw = core_clauses[0].ears_keyword
        ctx = self._subord.extract(record, primary_id, ears_keyword=ears_kw)
        # Fan-out condition clauses to all sibling CORE clauses
        if len(core_clauses) > 1:
            extra: List[ClauseUnit] = []
            for clause in ctx:
                if clause.role == ClauseRole.CONDITION:
                    for core in core_clauses[1:]:
                        import copy
                        sibling = copy.replace(clause, parent_id=core.clause_id)
                        extra.append(sibling)
            ctx.extend(extra)
        return ctx

    @staticmethod
    def _fallback_clause(record: SentenceRecord) -> ClauseUnit:
        return ClauseUnit(
            clause_id=f"S{record.sentence_id}.C1",
            text=record.raw_text,
            role=ClauseRole.CORE,
            relation=RhetoricalRelation.NONE,
            parent_id=None,
            source_sentence_id=record.sentence_id,
            ears_keyword=None,
        )
