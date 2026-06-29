"""Stage 1 top-level pipeline: text → List[NuclearObligation]."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import List, Optional

import spacy

from .config import Config
from .models import ClauseRole, NuclearObligation
from .pass_a.clause_splitter import ClauseSplitter
from .pass_b.clause_normalizer import ClauseNormalizer
from .preprocessor.coref_resolver import CoreferenceResolver
from .preprocessor.jargon_expander import UAVJargonExpander
from .preprocessor.sentence_segmenter import SentenceSegmenter
from .quality_gate import QualityGate

logger = logging.getLogger(__name__)


class Stage1Pipeline:
    """
    Orchestrates the full Stage 1 decomposition chain:
      Pre-process → Pass A (split) → Pass B (normalize) → Quality Gate
    Returns a flat list of NuclearObligation objects ready for Stage 2.
    """

    def __init__(self, config: Optional[Config] = None) -> None:
        self._config    = config or Config()
        self._nlp       = spacy.load(self._config.spacy_model)
        self._expander  = UAVJargonExpander(self._config.jargon_path)
        self._segmenter = SentenceSegmenter(self._nlp)
        self._coref     = CoreferenceResolver(self._nlp)
        self._splitter  = ClauseSplitter(max_depth=self._config.max_split_depth)
        self._normalizer = ClauseNormalizer(self._nlp, use_srl=self._config.use_srl)
        self._gate      = QualityGate()

    def run(self, text: str) -> List[NuclearObligation]:
        # ── Pre-processing ───────────────────────────────────────────
        expanded = self._expander.expand(text)
        records  = self._segmenter.segment(expanded)
        records  = self._coref.resolve(records)

        obligations: List[NuclearObligation] = []

        for record in records:
            # ── Pass A: split into ClauseUnits ────────────────────────
            clauses = self._splitter.split(record)

            # Build condition lookup: context/condition clauses → parent CORE
            condition_map: dict[str, list[str]] = {}
            for clause in clauses:
                if clause.role in (ClauseRole.CONDITION, ClauseRole.CONTEXT):
                    if clause.parent_id:
                        condition_map.setdefault(clause.parent_id, []).append(clause.text)

            # ── Pass B: normalize CORE clauses only ───────────────────
            for clause in clauses:
                if clause.role != ClauseRole.CORE:
                    continue
                conditions = condition_map.get(clause.clause_id, [])
                condition_text = "; ".join(conditions) if conditions else None
                obligation = self._normalizer.normalize(clause, condition_text=condition_text)

                # ── Quality Gate ─────────────────────────────────────
                obligation = self._gate.check(obligation)
                obligations.append(obligation)

        logger.info(
            "Stage1Pipeline: %d sentences → %d obligations (%d flagged)",
            len(records),
            len(obligations),
            sum(1 for o in obligations if o.quality_flags),
        )
        return obligations

    def run_and_export(self, text: str, output_path: str) -> List[NuclearObligation]:
        """Run pipeline and write results as JSON to *output_path*."""
        obligations = self.run(text)
        with open(output_path, "w", encoding="utf-8") as fh:
            json.dump([o.to_dict() for o in obligations], fh, indent=2)
        return obligations
