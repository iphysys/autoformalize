"""Pass B orchestrator — normalises a ClauseUnit into a NuclearObligation."""
from __future__ import annotations

from typing import Any, Optional

from ..models import ClauseRole, ClauseUnit, NuclearObligation
from .dep_slot_extractor import DependencySlotExtractor
from .modal_normalizer import ModalNormalizer
from .renderer import CanonicalStringRenderer
from .srl_refinement import SRLRefinementLayer


class ClauseNormalizer:
    """
    For each CORE ClauseUnit:
      B1  Extract slots via dependency parse
      B2  Optionally refine with SRL (if config.use_srl)
      B3  Normalise modal
      B4  Render canonical string
    """

    def __init__(self, nlp: Any, use_srl: bool = False) -> None:
        self._nlp      = nlp
        self._dep      = DependencySlotExtractor()
        self._srl      = SRLRefinementLayer(enabled=use_srl)
        self._modal    = ModalNormalizer()
        self._renderer = CanonicalStringRenderer()
        self._counter  = 0

    def normalize(
        self,
        clause: ClauseUnit,
        condition_text: Optional[str] = None,
    ) -> NuclearObligation:
        self._counter += 1

        # Re-parse the isolated clause text for accurate slot extraction
        doc = self._nlp(clause.text)
        slots = self._dep.extract(clause, doc)

        # Inject condition forwarded from Pass A context clauses
        if condition_text is not None and slots.condition is None:
            slots.condition = condition_text

        # Optional SRL refinement (fills remaining empty slots)
        slots = self._srl.refine(clause.text, slots)

        # Modal normalisation
        modal, inferred = self._modal.normalize(clause.text)

        # Canonical string rendering
        canonical = self._renderer.render(slots, modal)

        quality_flags = []
        if inferred:
            quality_flags.append("modal_inferred")

        return NuclearObligation(
            obligation_id=f"OBL-{self._counter:04d}",
            source_clause_id=clause.clause_id,
            slots=slots,
            canonical_string=canonical,
            modal=modal,
            quality_flags=quality_flags,
        )

    def reset_counter(self) -> None:
        self._counter = 0
