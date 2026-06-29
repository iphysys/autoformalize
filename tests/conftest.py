"""Shared fixtures for all test modules."""
from __future__ import annotations

import json
import pytest
from pathlib import Path

# ---------------------------------------------------------------------------
# Raw text fixtures
# ---------------------------------------------------------------------------

SIMPLE_OBLIGATION = "The UAV shall maintain a cruise altitude of 500 m above ground level."
EVENT_DRIVEN      = "When the autopilot detects an airspeed below 18 m/s, the flight controller shall increase engine throttle by 15%."
STATE_DRIVEN      = "While the landing gear is deployed, the maximum indicated airspeed shall not exceed 55 knots."
PROHIBITION       = "The UAV shall not exceed 55 knots unless the pilot override switch is active."
SIMULTANEOUS      = "When the autopilot detects an airspeed below 18 m/s, the flight controller shall increase engine throttle by 15% and simultaneously pitch the nose down by 3 degrees."
UNWANTED          = "If the primary GPS signal is lost and no secondary navigation source is available, then the UAV shall enter a predetermined holding pattern."
ORDERING          = "The wing leveler shall engage automatically after 10 seconds of uncontrolled roll."

SAMPLE_TEXT = "\n".join([
    SIMPLE_OBLIGATION,
    SIMULTANEOUS,
    STATE_DRIVEN,
    UNWANTED,
    ORDERING,
])


@pytest.fixture
def simple_obligation():
    return SIMPLE_OBLIGATION


@pytest.fixture
def event_driven_sentence():
    return EVENT_DRIVEN


@pytest.fixture
def state_driven_sentence():
    return STATE_DRIVEN


@pytest.fixture
def prohibition_sentence():
    return PROHIBITION


@pytest.fixture
def simultaneous_sentence():
    return SIMULTANEOUS


@pytest.fixture
def unwanted_sentence():
    return UNWANTED


@pytest.fixture
def ordering_sentence():
    return ORDERING


@pytest.fixture
def sample_text():
    return SAMPLE_TEXT


# ---------------------------------------------------------------------------
# Data-file fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def jargon_path(tmp_path):
    data = {
        "AGL": "above ground level",
        "IAS": "indicated airspeed",
        "KIAS": "indicated airspeed",
        "AoA": "angle of attack",
        "FCS": "flight control system",
        "GCS": "ground control station",
    }
    p = tmp_path / "jargon.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


# ---------------------------------------------------------------------------
# spaCy fixture (skipped if model not available)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def nlp():
    spacy = pytest.importorskip("spacy")
    try:
        return spacy.load("en_core_web_sm")
    except OSError:
        pytest.skip("en_core_web_sm model not installed")
