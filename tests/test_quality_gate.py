"""Unit tests for QualityGate — all 7 flags."""
from __future__ import annotations

import pytest

from stage1.models import NuclearObligation, SlotSchema
from stage1.quality_gate import QualityGate


def make_obligation(**slot_kwargs) -> NuclearObligation:
    slots = SlotSchema(**slot_kwargs)
    canonical = " ".join(v for v in slot_kwargs.values() if v) or "placeholder"
    return NuclearObligation(
        obligation_id="OBL-0001",
        source_clause_id="S0.C1",
        slots=slots,
        canonical_string=canonical,
        modal="shall",
        quality_flags=[],
    )


class TestQualityGate:
    def setup_method(self):
        self.gate = QualityGate()

    def _check(self, obligation):
        return self.gate.check(obligation).quality_flags

    # 1. compound_action_remains
    def test_compound_action_remains_flagged(self):
        o = NuclearObligation(
            obligation_id="OBL-0001", source_clause_id="S0.C1",
            slots=SlotSchema(subject="the UAV"),
            canonical_string="the UAV shall increase throttle and the FCS shall pitch down",
            modal="shall", quality_flags=[],
        )
        flags = self._check(o)
        assert "compound_action_remains" in flags

    def test_compound_action_clean(self):
        o = NuclearObligation(
            obligation_id="OBL-0001", source_clause_id="S0.C1",
            slots=SlotSchema(subject="the UAV", action="shall maintain"),
            canonical_string="the UAV shall maintain altitude",
            modal="shall", quality_flags=[],
        )
        flags = self._check(o)
        assert "compound_action_remains" not in flags

    # 2. multiple_modals
    def test_multiple_modals_flagged(self):
        o = make_obligation(subject="the UAV", action="shall must maintain")
        flags = self._check(o)
        assert "multiple_modals" in flags

    def test_single_modal_clean(self):
        o = make_obligation(subject="the UAV", action="shall maintain")
        flags = self._check(o)
        assert "multiple_modals" not in flags

    # 3. no_subject
    def test_no_subject_flagged(self):
        o = make_obligation(action="shall maintain")
        flags = self._check(o)
        assert "no_subject" in flags

    def test_subject_present_clean(self):
        o = make_obligation(subject="the UAV", action="shall maintain")
        flags = self._check(o)
        assert "no_subject" not in flags

    # 4. no_action
    def test_no_action_flagged(self):
        o = make_obligation(subject="the UAV")
        flags = self._check(o)
        assert "no_action" in flags

    def test_action_present_clean(self):
        o = make_obligation(subject="the UAV", action="shall maintain")
        flags = self._check(o)
        assert "no_action" not in flags

    # 5. unresolved_pronoun
    def test_unresolved_pronoun_it(self):
        o = make_obligation(subject="it", action="shall maintain")
        flags = self._check(o)
        assert "unresolved_pronoun" in flags

    def test_unresolved_pronoun_they(self):
        o = make_obligation(subject="they", action="shall return")
        flags = self._check(o)
        assert "unresolved_pronoun" in flags

    def test_resolved_subject_clean(self):
        o = make_obligation(subject="the UAV", action="shall return")
        flags = self._check(o)
        assert "unresolved_pronoun" not in flags

    # 6. double_negation
    def test_double_negation_flagged(self):
        o = make_obligation(subject="the UAV", action="shall not not exceed")
        flags = self._check(o)
        assert "double_negation" in flags

    def test_single_negation_clean(self):
        o = make_obligation(subject="the UAV", action="shall not exceed")
        flags = self._check(o)
        assert "double_negation" not in flags

    # 7. bare_number_constraint
    def test_bare_number_constraint_flagged(self):
        o = make_obligation(subject="the UAV", action="shall increase", constraint="by 15")
        flags = self._check(o)
        assert "bare_number_constraint" in flags

    def test_constraint_with_unit_clean(self):
        o = make_obligation(subject="the UAV", action="shall increase", constraint="by 15%")
        flags = self._check(o)
        assert "bare_number_constraint" not in flags

    def test_constraint_with_m_unit_clean(self):
        o = make_obligation(subject="the UAV", action="shall maintain", constraint="at 500 m")
        flags = self._check(o)
        assert "bare_number_constraint" not in flags

    # All flags simultaneously
    def test_multiple_flags_accumulated(self):
        o = NuclearObligation(
            obligation_id="OBL-0001", source_clause_id="S0.C1",
            slots=SlotSchema(subject=None, action=None, constraint="by 10"),
            canonical_string="shall shall do something",
            modal="shall", quality_flags=[],
        )
        flags = self._check(o)
        assert "no_subject" in flags
        assert "no_action" in flags

    # Pre-existing flags are preserved
    def test_existing_flags_preserved(self):
        o = make_obligation(subject="the UAV", action="shall maintain")
        o.quality_flags = ["modal_inferred"]
        flags = self._check(o)
        assert "modal_inferred" in flags
