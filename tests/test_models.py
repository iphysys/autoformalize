"""Unit tests for stage1/models.py — data model validation and serialization."""
from __future__ import annotations

import json
import pytest

from stage1.models import (
    ClauseRole,
    ClauseUnit,
    NuclearObligation,
    RhetoricalRelation,
    SentenceRecord,
    SlotSchema,
)


class TestSlotSchema:
    def test_all_fields_none_by_default(self):
        s = SlotSchema()
        assert all(v is None for v in s.to_dict().values())

    def test_to_dict_keys(self):
        s = SlotSchema(subject="the UAV", action="shall maintain")
        d = s.to_dict()
        assert "subject" in d
        assert "action" in d
        assert d["subject"] == "the UAV"

    def test_partial_fill_simple(self):
        s = SlotSchema(subject="UAV", action="shall fly")
        assert s.subject == "UAV"
        assert s.obj is None


class TestNuclearObligation:
    def _make(self) -> NuclearObligation:
        return NuclearObligation(
            obligation_id="OBL-0001",
            source_clause_id="S0.C1",
            slots=SlotSchema(subject="the UAV", action="shall maintain", obj="altitude"),
            canonical_string="the UAV shall maintain altitude",
            modal="shall",
        )

    def test_to_dict_structure(self):
        o = self._make()
        d = o.to_dict()
        assert d["obligation_id"] == "OBL-0001"
        assert d["modal"] == "shall"
        assert "slots" in d
        assert d["slots"]["subject"] == "the UAV"
        assert d["quality_flags"] == []

    def test_to_json_valid(self):
        o = self._make()
        raw = o.to_json()
        parsed = json.loads(raw)
        assert parsed["canonical_string"] == "the UAV shall maintain altitude"

    def test_round_trip(self):
        o = self._make()
        d = o.to_dict()
        o2 = NuclearObligation.from_dict(d)
        assert o2.obligation_id == o.obligation_id
        assert o2.slots.subject == o.slots.subject
        assert o2.canonical_string == o.canonical_string

    def test_quality_flags_mutable(self):
        o = self._make()
        o.quality_flags.append("no_subject")
        assert "no_subject" in o.quality_flags

    def test_from_dict_preserves_flags(self):
        o = self._make()
        o.quality_flags = ["modal_inferred", "no_action"]
        o2 = NuclearObligation.from_dict(o.to_dict())
        assert o2.quality_flags == ["modal_inferred", "no_action"]


class TestClauseUnit:
    def test_fields_accessible(self):
        cu = ClauseUnit(
            clause_id="S0.C1",
            text="the UAV shall fly",
            role=ClauseRole.CORE,
            relation=RhetoricalRelation.NONE,
            parent_id=None,
            source_sentence_id=0,
            ears_keyword=None,
        )
        assert cu.role == ClauseRole.CORE
        assert cu.ears_keyword is None

    def test_context_clause(self):
        cu = ClauseUnit(
            clause_id="S0.CTX1",
            text="when airspeed drops below 18 m/s",
            role=ClauseRole.CONDITION,
            relation=RhetoricalRelation.CONDITION,
            parent_id="S0.C1",
            source_sentence_id=0,
            ears_keyword="When",
        )
        assert cu.parent_id == "S0.C1"
        assert cu.relation == RhetoricalRelation.CONDITION


class TestEnums:
    def test_rhetorical_relation_values(self):
        assert RhetoricalRelation.CONDITION.value == "condition"
        assert RhetoricalRelation.TEMPORAL.value == "temporal"
        assert RhetoricalRelation.COORDINATION.value == "coordination"

    def test_clause_role_values(self):
        assert ClauseRole.CORE.value == "core"
        assert ClauseRole.CONTEXT.value == "context"
        assert ClauseRole.CONDITION.value == "condition"
