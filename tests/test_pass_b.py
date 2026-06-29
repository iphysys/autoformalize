"""Unit tests for Pass B — slot extraction, modal normalization, rendering."""
from __future__ import annotations

import pytest

from stage1.models import ClauseRole, ClauseUnit, RhetoricalRelation, SlotSchema
from stage1.pass_b.modal_normalizer import ModalNormalizer
from stage1.pass_b.renderer import CanonicalStringRenderer


# ---------------------------------------------------------------------------
# ModalNormalizer
# ---------------------------------------------------------------------------

class TestModalNormalizer:
    def setup_method(self):
        self.mn = ModalNormalizer()

    def test_shall(self):
        modal, inferred = self.mn.normalize("The UAV shall maintain altitude.")
        assert modal == "shall"
        assert inferred is False

    def test_shall_not(self):
        modal, inferred = self.mn.normalize("The IAS shall not exceed 55 knots.")
        assert modal == "shall not"
        assert inferred is False

    def test_shall_never(self):
        modal, inferred = self.mn.normalize("The system shall never exceed VNE.")
        assert modal == "shall not"
        assert inferred is False

    def test_should(self):
        modal, inferred = self.mn.normalize("The autopilot should maintain heading.")
        assert modal == "should"
        assert inferred is False

    def test_must_not(self):
        modal, inferred = self.mn.normalize("The UAV must not enter restricted airspace.")
        assert modal == "must not"
        assert inferred is False

    def test_no_modal_inferred(self):
        modal, inferred = self.mn.normalize("The autopilot maintains heading within 2 degrees.")
        assert modal == "shall"
        assert inferred is True

    def test_case_insensitive(self):
        modal, inferred = self.mn.normalize("THE UAV SHALL MAINTAIN ALTITUDE.")
        assert modal == "shall"
        assert inferred is False

    def test_shall_takes_priority_over_should(self):
        modal, _ = self.mn.normalize("The UAV shall increase throttle.")
        assert modal == "shall"


# ---------------------------------------------------------------------------
# CanonicalStringRenderer
# ---------------------------------------------------------------------------

class TestCanonicalStringRenderer:
    def setup_method(self):
        self.renderer = CanonicalStringRenderer()

    def test_minimal_subject_modal_action(self):
        slots = SlotSchema(subject="the UAV", action="shall maintain")
        result = self.renderer.render(slots, "shall")
        assert result == "the UAV shall maintain"

    def test_full_slots(self):
        slots = SlotSchema(
            scope="while landing",
            condition="when airspeed drops",
            subject="the FCS",
            timing="within 5 seconds",
            action="shall increase",
            obj="engine throttle",
            constraint="by 15%",
        )
        result = self.renderer.render(slots, "shall")
        assert "[while landing]" in result
        assert "[when airspeed drops]" in result
        assert "the FCS" in result
        assert "within 5 seconds" in result
        assert "engine throttle" in result
        assert "by 15%" in result

    def test_no_double_shall(self):
        slots = SlotSchema(subject="the UAV", action="shall maintain")
        result = self.renderer.render(slots, "shall")
        assert result.count("shall") == 1

    def test_shall_not_no_duplication(self):
        slots = SlotSchema(subject="the UAV", action="shall not exceed")
        result = self.renderer.render(slots, "shall not")
        assert "shall not" in result
        assert "shall not shall not" not in result

    def test_no_none_in_output(self):
        slots = SlotSchema(subject="the UAV", action="shall fly")
        result = self.renderer.render(slots, "shall")
        assert "None" not in result

    def test_no_double_spaces(self):
        slots = SlotSchema(subject="the UAV", action="shall fly")
        result = self.renderer.render(slots, "shall")
        assert "  " not in result

    def test_empty_optional_omitted(self):
        slots = SlotSchema(subject="the UAV", action="maintain")
        result = self.renderer.render(slots, "shall")
        assert "[]" not in result
        assert "[None]" not in result

    def test_fallback_subject(self):
        slots = SlotSchema(action="shall return")
        result = self.renderer.render(slots, "shall")
        assert "THE_SYSTEM" in result


# ---------------------------------------------------------------------------
# DependencySlotExtractor — requires spaCy
# ---------------------------------------------------------------------------

class TestDependencySlotExtractor:
    @pytest.mark.slow
    def test_subject_extraction(self, nlp):
        from stage1.pass_b.dep_slot_extractor import DependencySlotExtractor
        extractor = DependencySlotExtractor()
        clause = ClauseUnit(
            clause_id="S0.C1",
            text="the flight controller shall increase engine throttle by 15%",
            role=ClauseRole.CORE,
            relation=RhetoricalRelation.NONE,
            parent_id=None, source_sentence_id=0, ears_keyword=None,
        )
        doc = nlp(clause.text)
        slots = extractor.extract(clause, doc)
        assert slots.subject is not None
        assert "controller" in slots.subject.lower() or "flight" in slots.subject.lower()

    @pytest.mark.slow
    def test_negated_action(self, nlp):
        from stage1.pass_b.dep_slot_extractor import DependencySlotExtractor
        extractor = DependencySlotExtractor()
        clause = ClauseUnit(
            clause_id="S0.C1",
            text="the indicated airspeed shall not exceed 55 knots",
            role=ClauseRole.CORE,
            relation=RhetoricalRelation.NONE,
            parent_id=None, source_sentence_id=0, ears_keyword=None,
        )
        doc = nlp(clause.text)
        slots = extractor.extract(clause, doc)
        assert slots.action is not None
        assert "not" in slots.action.lower() or "exceed" in slots.action.lower()

    @pytest.mark.slow
    def test_timing_slot(self, nlp):
        from stage1.pass_b.dep_slot_extractor import DependencySlotExtractor
        extractor = DependencySlotExtractor()
        clause = ClauseUnit(
            clause_id="S0.C1",
            text="the wing leveler shall engage after 10 seconds",
            role=ClauseRole.CORE,
            relation=RhetoricalRelation.NONE,
            parent_id=None, source_sentence_id=0, ears_keyword=None,
        )
        doc = nlp(clause.text)
        slots = extractor.extract(clause, doc)
        assert slots.timing is not None
        assert "10" in slots.timing or "second" in slots.timing.lower()

    @pytest.mark.slow
    def test_jargon_expanded_subject(self, nlp):
        from stage1.preprocessor.jargon_expander import UAVJargonExpander
        from stage1.pass_b.dep_slot_extractor import DependencySlotExtractor
        import json, tempfile, os
        jargon = {"IAS": "indicated airspeed"}
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(jargon, f)
            fname = f.name
        try:
            exp = UAVJargonExpander(fname)
            text = exp.expand("IAS shall not exceed 55 kts")
            clause = ClauseUnit(
                clause_id="S0.C1", text=text, role=ClauseRole.CORE,
                relation=RhetoricalRelation.NONE,
                parent_id=None, source_sentence_id=0, ears_keyword=None,
            )
            doc = nlp(text)
            slots = DependencySlotExtractor().extract(clause, doc)
            assert "indicated airspeed" in (slots.subject or "").lower() or \
                   "airspeed" in (slots.subject or "").lower()
        finally:
            os.unlink(fname)
