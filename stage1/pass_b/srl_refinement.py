"""Optional AllenNLP PropBank SRL refinement layer."""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..models import SlotSchema

logger = logging.getLogger(__name__)


class SRLRefinementLayer:
    """
    Fills slots left empty by DependencySlotExtractor using AllenNLP
    SemanticRoleLabeler (PropBank).  Activated only when config.use_srl=True
    and allennlp is installed.  Degrades to a no-op otherwise.

    Mapping:
      ARGM-TMP → timing
      ARGM-CAU → condition
      ARG2     → obj (secondary object / constraint)
    """

    _MODEL_URL = (
        "https://storage.googleapis.com/allennlp-public-models/"
        "structured-prediction-srl-bert.2020.12.15.tar.gz"
    )

    def __init__(self, enabled: bool = False) -> None:
        self._enabled = enabled
        self._predictor: Optional[Any] = None
        if enabled:
            self._predictor = self._load_predictor()

    def _load_predictor(self) -> Optional[Any]:
        try:
            from allennlp.predictors.predictor import Predictor  # type: ignore
            return Predictor.from_path(self._MODEL_URL)
        except ImportError:
            logger.info("allennlp not installed — SRL refinement disabled")
            self._enabled = False
            return None
        except Exception as exc:
            logger.warning("SRL predictor load failed: %s", exc)
            self._enabled = False
            return None

    def refine(self, text: str, slots: SlotSchema) -> SlotSchema:
        if not self._enabled or self._predictor is None:
            return slots
        try:
            result = self._predictor.predict(sentence=text)
        except Exception as exc:
            logger.warning("SRL inference failed: %s", exc)
            return slots

        words = result.get("words", [])
        for verb_info in result.get("verbs", []):
            tags = verb_info.get("tags", [])
            self._apply_tags(tags, words, slots)

        return slots

    @staticmethod
    def _apply_tags(tags: list, words: list, slots: SlotSchema) -> None:
        current_label: Optional[str] = None
        span_words: list[str] = []

        def flush(label: str, span: list[str]) -> None:
            value = " ".join(span)
            if label == "ARGM-TMP" and slots.timing is None:
                slots.timing = value
            elif label == "ARGM-CAU" and slots.condition is None:
                slots.condition = value
            elif label == "ARG2" and slots.obj is None:
                slots.obj = value

        for tag, word in zip(tags, words):
            if tag.startswith("B-"):
                if current_label:
                    flush(current_label, span_words)
                current_label = tag[2:]
                span_words = [word]
            elif tag.startswith("I-") and current_label:
                span_words.append(word)
            else:
                if current_label:
                    flush(current_label, span_words)
                current_label = None
                span_words = []

        if current_label:
            flush(current_label, span_words)
