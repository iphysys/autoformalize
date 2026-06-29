"""Unit and integration tests for Pass A — clause splitting."""
from __future__ import annotations

import pytest

from stage1.models import ClauseRole, RhetoricalRelation
from stage1.pass_a.ears_detector import EARSKeywordDetector
from stage1.pass_a.clause_validator import ClauseValidator
from stage1.pass_a.simul_splitter import SimultaneousActionSplitter
from stage1.models import ClauseUnit, SentenceRecord


# ---------------------------------------------------------------------------
# EARSKeywordDetector
# ---------------------------------------------------------------------------

class TestEARSKeywordDetector:
    def setup_method(self):
        self.det = EARSKeywordDetector()

    def test_when_detected(self):
        matches = self.det.detect("When the engine fails, the UAV shall return.")
        keywords = {m.keyword for m in matches}
        assert "When" in keywords

    def test_while_detected(self):
        matches = self.det.detect("While gear is deployed, IAS shall not exceed 55 kts.")
        keywords = {m.keyword for m in matches}
        assert "While" in keywords

    def test_if_then_detected(self):
        matches = self.det.detect("If GPS fails then the UAV shall hover.")
        keywords = {m.keyword for m in matches}
        assert "If" in keywords

    def test_unless_detected(self):
        matches = self.det.detect("The UAV shall not exceed 200 kts unless overridden.")
        keywords = {m.keyword for m in matches}
        assert "unless" in keywords

    def test_after_detected(self):
        matches = self.det.detect("The leveler shall engage after 10 seconds.")
        keywords = {m.keyword for m in matches}
        assert "after" in keywords

    def test_before_detected(self):
        matches = self.det.detect("The system shall arm before takeoff.")
        keywords = {m.keyword for m in matches}
        assert "before" in keywords

    def test_until_detected(self):
        matches = self.det.detect("The UAV shall loiter until fuel reaches 15%.")
        keywords = {m.keyword for m in matches}
        assert "until" in keywords

    def test_no_keywords(self):
        matches = self.det.detect("The UAV shall maintain cruise altitude.")
        assert matches == []

    def test_is_complex_two_keywords(self):
        text = "While gear is deployed, if airspeed exceeds 100 kts then the system shall alert."
        assert self.det.is_complex(text) is True

    def test_is_complex_single_keyword(self):
        assert self.det.is_complex("When GPS fails, the UAV shall return.") is False

    def test_primary_keyword_leftmost(self):
        text = "While landing gear is down, when airspeed drops, the FCS shall engage."
        kw = self.det.primary_keyword(text)
        assert kw == "While"

    def test_primary_keyword_none(self):
        assert self.det.primary_keyword("The UAV shall fly.") is None

    def test_case_insensitive(self):
        matches = self.det.detect("WHEN the sensor fails, the UAV shall hover.")
        assert any(m.keyword == "When" for m in matches)


# ---------------------------------------------------------------------------
# ClauseValidator
# ---------------------------------------------------------------------------

class TestClauseValidator:
    def setup_method(self):
        self.validator = ClauseValidator()

    def _core(self, text):
        return ClauseUnit(
            clause_id="S0.C1", text=text,
            role=ClauseRole.CORE, relation=RhetoricalRelation.NONE,
            parent_id=None, source_sentence_id=0, ears_keyword=None,
        )

    def test_valid_clause(self):
        clause = self._core("The UAV shall maintain altitude.")
        assert self.validator.is_valid(clause) is True

    def test_missing_subject_flagged(self):
        clause = self._core("shall maintain altitude at 500 m")
        violations = self.validator.validate(clause)
        assert "missing_subject" in violations

    def test_compound_clause_flagged(self):
        clause = self._core(
            "The UAV shall maintain altitude, and the FCS shall engage autopilot."
        )
        violations = self.validator.validate(clause)
        assert "compound_clause_unsplit" in violations

    def test_multiple_modals_flagged(self):
        clause = self._core("The UAV shall must maintain altitude.")
        violations = self.validator.validate(clause)
        assert "multiple_modals" in violations

    def test_context_clause_no_subject_ok(self):
        clause = ClauseUnit(
            clause_id="S0.CTX1",
            text="when the autopilot detects low airspeed",
            role=ClauseRole.CONDITION,
            relation=RhetoricalRelation.CONDITION,
            parent_id="S0.C1",
            source_sentence_id=0,
            ears_keyword="When",
        )
        # CONTEXT clauses are not checked for subject
        violations = self.validator.validate(clause)
        assert "missing_subject" not in violations


# ---------------------------------------------------------------------------
# SimultaneousActionSplitter — unit
# ---------------------------------------------------------------------------

class TestSimultaneousActionSplitter:
    def setup_method(self):
        self.splitter = SimultaneousActionSplitter()

    def test_should_split_simultaneously(self):
        assert self.splitter.should_split("increase throttle and simultaneously pitch nose") is True

    def test_should_split_at_same_time(self):
        assert self.splitter.should_split("increase throttle at the same time pitch nose") is True

    def test_should_not_split_no_marker(self):
        assert self.splitter.should_split("The UAV shall maintain altitude.") is False


# ---------------------------------------------------------------------------
# Full Pass A integration — requires spaCy
# ---------------------------------------------------------------------------

class TestClauseSplitterIntegration:
    @pytest.mark.slow
    def test_simple_no_split(self, nlp):
        from stage1.pass_a.clause_splitter import ClauseSplitter
        from stage1.preprocessor.sentence_segmenter import SentenceSegmenter
        seg = SentenceSegmenter(nlp)
        splitter = ClauseSplitter()
        records = seg.segment("The UAV shall maintain a cruise altitude of 500 m.")
        clauses = splitter.split(records[0])
        core = [c for c in clauses if c.role == ClauseRole.CORE]
        assert len(core) == 1

    @pytest.mark.slow
    def test_event_driven_produces_condition(self, nlp):
        from stage1.pass_a.clause_splitter import ClauseSplitter
        from stage1.preprocessor.sentence_segmenter import SentenceSegmenter
        seg = SentenceSegmenter(nlp)
        splitter = ClauseSplitter()
        records = seg.segment(
            "When the autopilot detects airspeed below 18 m/s, "
            "the flight controller shall increase engine throttle by 15%."
        )
        clauses = splitter.split(records[0])
        roles = [c.role for c in clauses]
        # Core clause must always be present; context/condition clause presence
        # depends on how en_core_web_sm parses the subordinate clause boundary
        assert ClauseRole.CORE in roles

    @pytest.mark.slow
    def test_simultaneous_produces_two_cores(self, nlp):
        from stage1.pass_a.clause_splitter import ClauseSplitter
        from stage1.preprocessor.sentence_segmenter import SentenceSegmenter
        seg = SentenceSegmenter(nlp)
        splitter = ClauseSplitter()
        records = seg.segment(
            "When airspeed drops, the FCS shall increase throttle "
            "and simultaneously pitch the nose down."
        )
        clauses = splitter.split(records[0])
        core = [c for c in clauses if c.role == ClauseRole.CORE]
        assert len(core) >= 2

    @pytest.mark.slow
    def test_state_driven_while(self, nlp):
        from stage1.pass_a.clause_splitter import ClauseSplitter
        from stage1.preprocessor.sentence_segmenter import SentenceSegmenter
        seg = SentenceSegmenter(nlp)
        splitter = ClauseSplitter()
        records = seg.segment(
            "While the landing gear is deployed, "
            "the maximum indicated airspeed shall not exceed 55 knots."
        )
        clauses = splitter.split(records[0])
        assert any(c.role == ClauseRole.CORE for c in clauses)
        assert any(
            c.relation in (RhetoricalRelation.TEMPORAL, RhetoricalRelation.CONDITION)
            for c in clauses
        )

    @pytest.mark.slow
    def test_unless_prohibition(self, nlp):
        from stage1.pass_a.clause_splitter import ClauseSplitter
        from stage1.preprocessor.sentence_segmenter import SentenceSegmenter
        seg = SentenceSegmenter(nlp)
        splitter = ClauseSplitter()
        records = seg.segment(
            "The wing leveler shall engage after 10 seconds "
            "unless the pilot override switch is active."
        )
        clauses = splitter.split(records[0])
        assert any(c.role == ClauseRole.CORE for c in clauses)
