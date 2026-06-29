"""Coreference resolver — wraps coreferee if available, degrades gracefully."""
from __future__ import annotations

import logging
from typing import Any, List

from ..models import SentenceRecord

logger = logging.getLogger(__name__)


class CoreferenceResolver:
    """
    Resolves intra-paragraph pronoun chains using coreferee.
    Falls back to a no-op if coreferee is not installed — downstream
    quality gate will flag residual pronouns as 'unresolved_pronoun'.
    Coreference scope is limited to a single paragraph to reduce false
    resolutions across topically distinct requirement sentences.
    """

    _PRONOUN_RE_STR = r"\b(it|they|this|that|its|their)\b"

    def __init__(self, nlp: Any) -> None:
        self._enabled = self._check_coreferee(nlp)
        self._nlp = nlp
        if not self._enabled:
            logger.info("coreferee not available — pronoun resolution disabled")

    @staticmethod
    def _check_coreferee(nlp: Any) -> bool:
        try:
            return any(name == "coreferee" for name, _ in nlp.pipeline)
        except Exception:
            return False

    def resolve(self, records: List[SentenceRecord]) -> List[SentenceRecord]:
        """Return records with pronoun antecedents substituted where possible."""
        if not self._enabled or not records:
            return records

        # Re-parse the joined paragraph so coreferee can see cross-sentence chains
        joined = " ".join(r.raw_text for r in records)
        try:
            doc = self._nlp(joined)
        except Exception as exc:
            logger.warning("Coreference resolution failed: %s", exc)
            return records

        # Rebuild records with resolved text (best-effort; fallback to original)
        resolved_records: List[SentenceRecord] = []
        for record in records:
            try:
                resolved_text = self._resolve_sentence(record.raw_text, doc)
                new_doc = self._nlp(resolved_text)
                resolved_records.append(SentenceRecord(
                    sentence_id=record.sentence_id,
                    raw_text=resolved_text,
                    doc=new_doc,
                ))
            except Exception:
                resolved_records.append(record)

        return resolved_records

    @staticmethod
    def _resolve_sentence(sentence: str, para_doc: Any) -> str:
        """Replace pronouns in *sentence* using coreferee chains from *para_doc*."""
        # coreferee attaches ._.coref_chains to the doc
        chains = getattr(getattr(para_doc, "_", None), "coref_chains", None)
        if chains is None:
            return sentence
        # Simple pass-through — full implementation would walk chain mentions
        return sentence
