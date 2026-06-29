"""UAV domain abbreviation expander — runs before spaCy parse."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Tuple


class UAVJargonExpander:
    """
    Replaces UAV-domain abbreviations with full English phrases using
    word-boundary regex so partial matches (e.g. 'EARS' ≠ 'AGL') are safe.
    Must be applied *before* the spaCy parse so the model sees full tokens.
    """

    def __init__(self, jargon_path: Path) -> None:
        with open(jargon_path, encoding="utf-8") as fh:
            raw: Dict[str, str] = json.load(fh)
        # Sort longest abbreviation first to avoid partial-match shadowing
        self._rules: List[Tuple[re.Pattern, str]] = [
            (re.compile(rf"\b{re.escape(abbr)}\b"), expansion)
            for abbr, expansion in sorted(raw.items(), key=lambda x: -len(x[0]))
        ]

    def expand(self, text: str) -> str:
        for pattern, expansion in self._rules:
            text = pattern.sub(expansion, text)
        return text
