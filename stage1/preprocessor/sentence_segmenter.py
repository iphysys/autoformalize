"""Sentence segmenter wrapping spaCy's sentencizer."""
from __future__ import annotations

import re
from typing import Any, List

from ..models import SentenceRecord


class SentenceSegmenter:
    """
    Splits a requirements paragraph into individual sentence records.
    Strips leading bullet/numbered-list markers before segmentation.
    """

    def __init__(self, nlp: Any) -> None:
        self._nlp = nlp

    def segment(self, text: str) -> List[SentenceRecord]:
        cleaned = self._clean(text)
        doc = self._nlp(cleaned)
        records: List[SentenceRecord] = []
        for i, sent in enumerate(doc.sents):
            sent_text = sent.text.strip()
            if not sent_text:
                continue
            records.append(SentenceRecord(
                sentence_id=i,
                raw_text=sent_text,
                doc=sent.as_doc(),
            ))
        return records

    @staticmethod
    def _clean(text: str) -> str:
        # Remove bullet/numbered list prefixes
        text = re.sub(r"^\s*[\-\*\•]\s+", "", text, flags=re.MULTILINE)
        text = re.sub(r"^\s*\d+[\.\)]\s+", "", text, flags=re.MULTILINE)
        return text.strip()
