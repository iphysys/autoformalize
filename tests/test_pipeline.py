"""Integration tests for Stage1Pipeline end-to-end."""
from __future__ import annotations

import json
import pytest

from stage1.config import Config


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_pipeline(nlp_fixture):
    """Build a Stage1Pipeline that reuses an already-loaded spaCy model."""
    import spacy
    from stage1.pipeline import Stage1Pipeline
    from stage1.config import Config
    from stage1.preprocessor.sentence_segmenter import SentenceSegmenter
    from stage1.preprocessor.jargon_expander import UAVJargonExpander
    from stage1.preprocessor.coref_resolver import CoreferenceResolver
    from stage1.pass_a.clause_splitter import ClauseSplitter
    from stage1.pass_b.clause_normalizer import ClauseNormalizer
    from stage1.quality_gate import QualityGate
    from pathlib import Path

    config = Config(spacy_model="en_core_web_sm", use_srl=False)
    pipeline = Stage1Pipeline.__new__(Stage1Pipeline)
    pipeline._config     = config
    pipeline._nlp        = nlp_fixture
    pipeline._expander   = UAVJargonExpander(config.jargon_path)
    pipeline._segmenter  = SentenceSegmenter(nlp_fixture)
    pipeline._coref      = CoreferenceResolver(nlp_fixture)
    pipeline._splitter   = ClauseSplitter()
    pipeline._normalizer = ClauseNormalizer(nlp_fixture, use_srl=False)
    pipeline._gate       = QualityGate()
    return pipeline


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

@pytest.mark.slow
@pytest.mark.integration
class TestStage1PipelineIntegration:

    def test_simple_obligation_produces_one_output(self, nlp):
        pipeline = make_pipeline(nlp)
        text = "The UAV shall maintain a cruise altitude of 500 m above ground level."
        obligations = pipeline.run(text)
        assert len(obligations) >= 1

    def test_canonical_string_contains_shall(self, nlp):
        pipeline = make_pipeline(nlp)
        text = "The UAV shall maintain a cruise altitude of 500 m."
        obligations = pipeline.run(text)
        for o in obligations:
            assert "shall" in o.canonical_string.lower()

    def test_no_none_in_canonical_string(self, nlp):
        pipeline = make_pipeline(nlp)
        text = "The UAV shall maintain altitude. When GPS fails, the UAV shall return home."
        obligations = pipeline.run(text)
        for o in obligations:
            assert "None" not in o.canonical_string
            assert "  " not in o.canonical_string

    def test_multi_sentence_produces_multiple_obligations(self, nlp):
        pipeline = make_pipeline(nlp)
        # Use explicit sentence breaks that sm reliably splits
        text = (
            "The UAV shall maintain a cruise altitude.\n"
            "The flight controller shall engage autopilot during cruise.\n"
            "The wing leveler shall activate after ten seconds of roll."
        )
        obligations = pipeline.run(text)
        assert len(obligations) >= 2  # at least 2 distinct obligations

    def test_json_serialisable(self, nlp):
        pipeline = make_pipeline(nlp)
        text = "The UAV shall maintain altitude."
        obligations = pipeline.run(text)
        for o in obligations:
            raw = o.to_json()
            parsed = json.loads(raw)
            assert "obligation_id" in parsed
            assert "canonical_string" in parsed
            assert "slots" in parsed

    def test_round_trip_from_dict(self, nlp):
        from stage1.models import NuclearObligation
        pipeline = make_pipeline(nlp)
        obligations = pipeline.run("The UAV shall maintain altitude.")
        for o in obligations:
            o2 = NuclearObligation.from_dict(o.to_dict())
            assert o2.obligation_id == o.obligation_id
            assert o2.modal == o.modal

    def test_jargon_expanded_before_parse(self, nlp):
        pipeline = make_pipeline(nlp)
        text = "The IAS shall not exceed 55 kts while landing gear is deployed."
        obligations = pipeline.run(text)
        combined = " ".join(o.canonical_string for o in obligations).lower()
        assert "indicated airspeed" in combined or "airspeed" in combined

    def test_export_writes_valid_json(self, nlp, tmp_path):
        pipeline = make_pipeline(nlp)
        text = "The UAV shall maintain altitude."
        output_file = tmp_path / "output.json"
        pipeline.run_and_export(text, str(output_file))
        assert output_file.exists()
        data = json.loads(output_file.read_text())
        assert isinstance(data, list)
        assert len(data) >= 1
        assert "canonical_string" in data[0]

    def test_quality_flags_are_list(self, nlp):
        pipeline = make_pipeline(nlp)
        obligations = pipeline.run("The UAV shall maintain altitude.")
        for o in obligations:
            assert isinstance(o.quality_flags, list)

    def test_five_sentence_sample(self, nlp, sample_text):
        pipeline = make_pipeline(nlp)
        obligations = pipeline.run(sample_text)
        # Should produce at least 5 obligations (one per sentence minimum)
        assert len(obligations) >= 5
        for o in obligations:
            assert "shall" in o.canonical_string.lower()
            assert "None" not in o.canonical_string
