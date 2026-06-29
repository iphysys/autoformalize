"""Core data models for the Stage 1 decomposition pipeline."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class RhetoricalRelation(Enum):
    CONDITION    = "condition"    # if / unless — trigger or guard
    TEMPORAL     = "temporal"     # while / when / before / after / until
    CONTRAST     = "contrast"     # but / however / except
    PURPOSE      = "purpose"      # in order to / so that
    ELABORATION  = "elaboration"  # non-restrictive relative clause
    COORDINATION = "coordination" # parallel independent clauses (and / or)
    NONE         = "none"


class ClauseRole(Enum):
    CORE      = "core"      # nucleus — independent obligation clause
    CONTEXT   = "context"   # satellite — subordinate / adverbial modifier
    CONDITION = "condition" # satellite carrying the EARS trigger/guard


@dataclass
class SentenceRecord:
    """A single segmented sentence with its spaCy Doc attached."""
    sentence_id: int
    raw_text: str
    doc: Any = field(default=None, repr=False)


@dataclass
class ClauseUnit:
    """One clause extracted from a sentence, with its rhetorical metadata."""
    clause_id: str                  # "S{n}.C{m}" for CORE, "S{n}.CTX{m}" for CONTEXT
    text: str
    role: ClauseRole
    relation: RhetoricalRelation
    parent_id: Optional[str]        # None for top-level CORE clauses
    source_sentence_id: int
    ears_keyword: Optional[str]     # e.g. "When", "While", "If", "unless"


@dataclass
class SlotSchema:
    """ISO 29148 + FRETish slot schema for a single nuclear obligation."""
    scope:      Optional[str] = None  # FRET scope / EARS While-state
    condition:  Optional[str] = None  # EARS trigger/guard text
    subject:    Optional[str] = None  # PropBank ARG0
    timing:     Optional[str] = None  # FRET timing; ARGM-TMP
    action:     Optional[str] = None  # modal + predicate lemma
    obj:        Optional[str] = None  # PropBank ARG1/ARG2
    constraint: Optional[str] = None  # numerical bounds / ARGM-EXT

    def to_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items()}


@dataclass
class NuclearObligation:
    """A fully decomposed, normalised atomic obligation string."""
    obligation_id: str
    source_clause_id: str
    slots: SlotSchema
    canonical_string: str            # "[scope][condition] subject modal [timing] action obj [constraint]"
    modal: str                       # "shall" | "shall not" | "should" | etc.
    quality_flags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "obligation_id": self.obligation_id,
            "source_clause_id": self.source_clause_id,
            "slots": self.slots.to_dict(),
            "canonical_string": self.canonical_string,
            "modal": self.modal,
            "quality_flags": self.quality_flags,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)

    @classmethod
    def from_dict(cls, d: dict) -> "NuclearObligation":
        slots = SlotSchema(**d["slots"])
        return cls(
            obligation_id=d["obligation_id"],
            source_clause_id=d["source_clause_id"],
            slots=slots,
            canonical_string=d["canonical_string"],
            modal=d["modal"],
            quality_flags=d.get("quality_flags", []),
        )
