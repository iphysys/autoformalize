"""EARS keyword detector — highest-precision first pass for RE text."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional


# (keyword_label, compiled_pattern, EARS_type)
_EARS_SPECS = [
    ("While",   re.compile(r"\bwhile\b",              re.IGNORECASE), "State-driven"),
    ("When",    re.compile(r"\bwhen\b",               re.IGNORECASE), "Event-driven"),
    ("Where",   re.compile(r"\bwhere\b",              re.IGNORECASE), "Optional-feature"),
    ("If",      re.compile(r"\bif\b.*\bthen\b",       re.IGNORECASE | re.DOTALL), "Unwanted-behavior"),
    ("unless",  re.compile(r"\bunless\b",             re.IGNORECASE), "Prohibition"),
    ("until",   re.compile(r"\buntil\b",              re.IGNORECASE), "Duration"),
    ("before",  re.compile(r"\bbefore\b",             re.IGNORECASE), "Ordering"),
    ("after",   re.compile(r"\bafter\b",              re.IGNORECASE), "Ordering"),
]


@dataclass
class EARSMatch:
    keyword: str
    ears_type: str
    span_start: int
    span_end: int


class EARSKeywordDetector:
    """
    Scans a sentence for EARS keyword patterns using pre-compiled regex.
    Returns all matches; 'complex' sentences have ≥2 distinct keywords.
    """

    def detect(self, text: str) -> List[EARSMatch]:
        matches: List[EARSMatch] = []
        for keyword, pattern, ears_type in _EARS_SPECS:
            for m in pattern.finditer(text):
                matches.append(EARSMatch(
                    keyword=keyword,
                    ears_type=ears_type,
                    span_start=m.start(),
                    span_end=m.end(),
                ))
        return matches

    def is_complex(self, text: str) -> bool:
        """True if the sentence contains ≥2 distinct EARS keywords."""
        return len({m.keyword for m in self.detect(text)}) >= 2

    def primary_keyword(self, text: str) -> Optional[str]:
        """Return the leftmost EARS keyword in the text, or None."""
        matches = self.detect(text)
        if not matches:
            return None
        return min(matches, key=lambda m: m.span_start).keyword
