"""Modal verb detector and normalizer."""
from __future__ import annotations

import re
from typing import Tuple

_MODAL_RULES: list[Tuple[re.Pattern, str]] = [
    (re.compile(r"\bshall\s+not\b",   re.IGNORECASE), "shall not"),
    (re.compile(r"\bshall\s+never\b", re.IGNORECASE), "shall not"),
    (re.compile(r"\bshall\b",         re.IGNORECASE), "shall"),
    (re.compile(r"\bshould\s+not\b",  re.IGNORECASE), "should not"),
    (re.compile(r"\bshould\b",        re.IGNORECASE), "should"),
    (re.compile(r"\bwill\s+not\b",    re.IGNORECASE), "will not"),
    (re.compile(r"\bwill\b",          re.IGNORECASE), "will"),
    (re.compile(r"\bmust\s+not\b",    re.IGNORECASE), "must not"),
    (re.compile(r"\bmust\b",          re.IGNORECASE), "must"),
    (re.compile(r"\bmay\s+not\b",     re.IGNORECASE), "may not"),
    (re.compile(r"\bmay\b",           re.IGNORECASE), "may"),
]


class ModalNormalizer:
    """
    Detects the dominant modal in a clause text and returns a normalised form.
    Returns ("shall", inferred=True) when no modal is found, so the quality
    gate can flag "modal_inferred" for human review.
    """

    def normalize(self, text: str) -> Tuple[str, bool]:
        """Returns (modal_string, inferred: bool)."""
        for pattern, modal in _MODAL_RULES:
            if pattern.search(text):
                return modal, False
        return "shall", True
