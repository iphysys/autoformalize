# Stage 1 Implementation Plan: Nuclear Sentence Decomposer

**Project:** Autoformalize NL Requirements Pipeline  
**Stage:** 1 — Two-Pass Decomposer (Split → Normalize)  
**Domain:** Fixed-Wing UAV Design Requirements  
**Input:** Raw multi-sentence string of natural language requirements  
**Output:** List of nuclear obligation strings in canonical slot schema  

---

## 1. Goals & Scope

Stage 1 converts a freeform requirements paragraph into a flat list of **nuclear atomic obligation strings**, each conforming to the canonical schema:

```
[scope] [condition] <subject> shall [timing] <action> <object> [constraint]
```

This output feeds directly into Stage 2 (template classification → 12-template taxonomy) and Stage 3 (AP lifting → formal logic).

Stage 1 does **not**:
- Classify obligations into the 12 templates (Stage 2)
- Lift atomic propositions (Stage 3)
- Generate LTL/STL/FOL

---

## 2. High-Level Architecture

```
Input string (multi-sentence NL requirements)
          │
          ▼
┌─────────────────────┐
│   Pre-processor     │  Sentence segmentation, coreference resolution,
│                     │  abbreviation expansion, UAV jargon normalization
└─────────┬───────────┘
          │  List[SentenceRecord]
          ▼
┌─────────────────────┐
│   PASS A            │  Discourse-aware clause splitter
│   ClauseSplitter    │  Produces List[ClauseUnit] with rhetorical labels
└─────────┬───────────┘
          │  List[ClauseUnit]
          ▼
┌─────────────────────┐
│   PASS B            │  Slot filler
│   ClauseNormalizer  │  Fills [scope][condition][subject][timing][action]
│                     │  [object][constraint] from dependency parse + SRL
└─────────┬───────────┘
          │  List[NuclearObligation]
          ▼
┌─────────────────────┐
│  Quality Gate       │  Singularity check: reject/flag obligations that
│                     │  still contain compound structure, multiple modals,
│                     │  or unresolved pronouns
└─────────┬───────────┘
          │
          ▼
Output: List[NuclearObligation]  (JSON + human-readable strings)
```

---

## 3. Input Specification

**Type:** `str` — a single Python string  
**Content:** One or more natural language sentences describing fixed-wing UAV requirements.  
**Language:** English  
**Assumptions:**
- Sentences may be compound, complex, or compound-complex
- May contain EARS keywords (While / When / Where / If…then)
- May contain UAV domain jargon (see §8)
- No guaranteed formatting; bullet lists, numbered lists, or plain paragraphs all valid

**Example input:**

```python
input_text = """
The UAV shall maintain a cruise altitude of 500 m AGL during all non-terminal flight phases.
When the autopilot detects an airspeed below 18 m/s, the flight controller shall increase 
engine throttle by 15% and simultaneously pitch the nose down by 3 degrees.
While the landing gear is deployed, the maximum indicated airspeed shall not exceed 55 knots.
If the primary GPS signal is lost and no secondary navigation source is available, 
then the UAV shall enter a predetermined holding pattern and transmit a distress beacon.
The wing leveler shall engage automatically after 10 seconds of uncontrolled roll 
unless the pilot override switch is active.
"""
```

---

## 4. Data Models

```python
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

class RhetoricalRelation(Enum):
    CONDITION    = "condition"      # if / unless
    TEMPORAL     = "temporal"       # while / when / before / after / until
    CONTRAST     = "contrast"       # but / however / except
    PURPOSE      = "purpose"        # in order to / so that
    ELABORATION  = "elaboration"    # which / that (non-restrictive)
    COORDINATION = "coordination"   # and / or (core clause list)
    NONE         = "none"

class ClauseRole(Enum):
    CORE      = "core"       # nucleus — independent / coordinated clause
    CONTEXT   = "context"    # satellite — subordinate / adverbial clause
    CONDITION = "condition"  # special context carrying the trigger/guard

@dataclass
class SentenceRecord:
    sentence_id: int
    raw_text: str
    doc: object          # spaCy Doc

@dataclass
class ClauseUnit:
    clause_id: str               # e.g. "S2.C1"
    text: str                    # reconstructed clause text
    role: ClauseRole
    relation: RhetoricalRelation
    parent_id: Optional[str]     # None for top-level core clauses
    source_sentence_id: int
    ears_keyword: Optional[str]  # "While" | "When" | "Where" | "If" | None

@dataclass
class SlotSchema:
    scope:      Optional[str] = None   # ISO 29148 / FRET scope
    condition:  Optional[str] = None   # EARS trigger/guard text
    subject:    Optional[str] = None   # PropBank ARG0
    timing:     Optional[str] = None   # FRET timing field; ARGM-TMP
    action:     Optional[str] = None   # predicate lemma + auxiliaries
    obj:        Optional[str] = None   # PropBank ARG1/ARG2
    constraint: Optional[str] = None   # ARGM-MNR, ARGM-EXT, numerical bounds

@dataclass
class NuclearObligation:
    obligation_id: str
    source_clause_id: str
    slots: SlotSchema
    canonical_string: str        # rendered "[scope][condition] <subject> shall [timing] <action> <obj> [constraint]"
    modal: str                   # shall / shall not / should
    quality_flags: list[str] = field(default_factory=list)  # populated by quality gate
```

---

## 5. Pass A — Discourse-Aware Clause Splitter

### 5.1 Algorithm

The splitter executes four sub-steps in order on each `SentenceRecord`:

#### Sub-step A1: EARS Keyword Detection (highest precision for RE text)

Scan for EARS delimiters using regex before any parsing:

| Pattern | EARS Type | Assign `ears_keyword` |
|---|---|---|
| `^While\b` / `while\b` | State-driven | `"While"` |
| `^When\b` / `when\b` | Event-driven | `"When"` |
| `^Where\b` / `where\b` | Optional-feature | `"Where"` |
| `^If\b.*\bthen\b` | Unwanted-behavior | `"If"` |
| `\bunless\b` | Prohibition | `"unless"` |
| `\buntil\b` | Duration | `"until"` |
| `\bbefore\b` / `\bafter\b` | Ordering | `"before"` / `"after"` |

**Rule:** Any sentence matching ≥2 distinct EARS keywords is a **Complex requirement** and must be split.

#### Sub-step A2: Dependency-Guided Coordinate Clause Split

Using spaCy dependency parse, find coordinating conjunctions (`cc` relation) between two **root-level verbs**. For each such pair:
- Clone the sentence twice, substituting the shared subject into each half (subject ellipsis resolution)
- Label both halves as `ClauseRole.CORE` / `RhetoricalRelation.COORDINATION`

#### Sub-step A3: Subordinate Clause Extraction (DisSim-style rules)

Apply the following rules against the dependency tree in priority order:

| # | Construct | Dependency Signal | Clause Role | Relation |
|---|---|---|---|---|
| 1 | Adverbial conditional (`if`, `unless`) | `mark` dep with lemma in {if, unless} | CONDITION | CONDITION |
| 2 | Adverbial temporal (`while`, `when`, `before`, `after`, `until`, `as soon as`) | `mark` with temporal lemma | CONTEXT | TEMPORAL |
| 3 | Adverbial purpose (`to`, `in order to`, `so that`) | `advcl` + `mark` "to" | CONTEXT | PURPOSE |
| 4 | Non-defining relative clause (`which`, `, who`) | `relcl` with comma preceding | CONTEXT | ELABORATION |
| 5 | Defining relative clause (`that`, `which`) | `relcl` no comma | CONTEXT | ELABORATION |
| 6 | Coordinate VP sharing subject | `conj` on verb where subj absent in conjunct | CORE | COORDINATION |
| 7 | Apposition | `appos` | CONTEXT | ELABORATION |

For each extracted subordinate clause:
- Reconstruct full clause text by substituting the antecedent for any relative pronoun
- Set `parent_id` to the core clause this satellite modifies

#### Sub-step A4: "Simultaneously" / multi-action split

Flag sentences containing `simultaneously`, `at the same time`, `and also`, `as well as` connecting two **verb phrases** on the same subject — split into two separate CORE clauses with `RhetoricalRelation.COORDINATION`.

### 5.2 Output Invariants

After Pass A, every `ClauseUnit` in the output list must satisfy:
- Contains exactly **one finite verb** (checked via spaCy token `is_stop=False, pos_="VERB"` count)
- Contains at most **one modal** (`shall`, `should`, `will`, `must`, `may`)
- Contains no coordinating conjunction joining two independent clauses
- If role is CORE, it must have an identifiable subject

### 5.3 Implementation Steps

- [ ] **A.1** Install and configure spaCy `en_core_web_trf` (transformer-backed for accuracy on technical text)
- [ ] **A.2** Implement `EARSKeywordDetector` — regex scanner returning list of matched keywords + spans
- [ ] **A.3** Implement `CoordinateClauseSplitter` — walks spaCy dep tree for `cc`+root-verb pairs, reconstructs halves
- [ ] **A.4** Implement `SubordinateClauseExtractor` — applies the 7-rule table via `token.dep_` and `token.lemma_` matching
- [ ] **A.5** Implement `SimultaneousActionSplitter` — detects multi-VP patterns with explicit simultaneity markers
- [ ] **A.6** Implement `ClauseValidator` — checks the three output invariants, raises `SplitIncomplete` for re-queuing
- [ ] **A.7** Wire into `ClauseSplitter.split(sentence_record) -> List[ClauseUnit]`

---

## 6. Pass B — Clause Normalizer

### 6.1 Algorithm

Each `ClauseUnit` (especially CORE clauses) is passed through slot extraction to produce a `SlotSchema`.

#### Sub-step B1: Slot Extraction via Dependency Parse

Map spaCy dependency labels to `SlotSchema` fields:

| SlotSchema field | spaCy dep / token property |
|---|---|
| `subject` | token with `dep_` in `{nsubj, nsubjpass, csubj}` relative to root verb |
| `action` | root verb + auxiliary chain (`aux`, `auxpass`) → lemmatize → prepend negation if `neg` child present |
| `obj` | token with `dep_` in `{dobj, attr, pobj, oprd}` + its subtree |
| `timing` | token with `dep_` = `advmod` or `prep` whose head is root, and POS `NUM`/`NOUN` with temporal cue (seconds, ms, Hz, cycles) |
| `condition` | text of `ClauseUnit` with `role=CONDITION` pointing to this CORE as parent |
| `constraint` | numeric/unit spans — `dep_=nummod` or ARGM-EXT from SRL; or prepositional phrase with extent/manner cue |
| `scope` | `ears_keyword`-bearing CONTEXT clause text when `relation=TEMPORAL` and the EARS keyword is `While` |

#### Sub-step B2: SRL Refinement (optional, higher recall)

Use AllenNLP `SemanticRoleLabeler` (PropBank frame) on the clause text to catch arguments missed by the dep parse, particularly:
- `ARGM-TMP` → `timing` slot
- `ARGM-CAU` → `condition` slot
- `ARG2` on ditransitive verbs → secondary `obj` or `constraint`

SRL runs only if dependency extraction leaves `subject` or `action` unfilled.

#### Sub-step B3: Modal Normalization

- If clause contains `shall not` / `shall never` → `modal = "shall not"`
- If clause contains `shall` → `modal = "shall"`
- If clause contains `should` → `modal = "should"`
- If no modal present and clause is CORE → insert `"shall"` and flag `quality_flags.append("modal_inferred")`

#### Sub-step B4: Canonical String Rendering

```python
def render(s: SlotSchema, modal: str) -> str:
    parts = []
    if s.scope:      parts.append(f"[{s.scope}]")
    if s.condition:  parts.append(f"[{s.condition}]")
    parts.append(s.subject or "THE_SYSTEM")
    parts.append(modal)
    if s.timing:     parts.append(s.timing)
    parts.append(s.action)
    if s.obj:        parts.append(s.obj)
    if s.constraint: parts.append(s.constraint)
    return " ".join(parts)
```

### 6.2 UAV Domain Adaptations

A small **domain lexicon** handles UAV-specific jargon before slot extraction:

| Raw term | Canonical form |
|---|---|
| AGL | above ground level |
| IAS / KIAS | indicated airspeed |
| AoA | angle of attack |
| CG | center of gravity |
| CoP | center of pressure |
| ECS | environmental control system |
| FCU / FCS | flight control system |
| GCS | ground control station |
| IMU | inertial measurement unit |
| MTOW | maximum takeoff weight |
| TOGW | takeoff gross weight |
| VNE | never-exceed speed |
| VSO | stall speed in landing configuration |

Apply expansion **before** spaCy parse so the parser sees full English tokens.

### 6.3 Implementation Steps

- [ ] **B.1** Implement `UAVJargonExpander` — regex-based pre-processor using domain lexicon table
- [ ] **B.2** Implement `DependencySlotExtractor` — maps dep labels to `SlotSchema` fields
- [ ] **B.3** Integrate AllenNLP SRL as optional `SRLRefinementLayer`; toggle via `config.use_srl: bool`
- [ ] **B.4** Implement `ModalNormalizer` — detects and normalizes modal, flags inferred modals
- [ ] **B.5** Implement `CanonicalStringRenderer` — `render()` function
- [ ] **B.6** Wire into `ClauseNormalizer.normalize(clause_unit) -> NuclearObligation`

---

## 7. Quality Gate

After Pass B, apply the following checks to each `NuclearObligation`. Failures populate `quality_flags` rather than hard-reject, allowing downstream human review:

| Check | Condition | Flag |
|---|---|---|
| Singularity | `canonical_string` still contains ` and `, ` or ` joining two verb phrases | `"compound_action_remains"` |
| Single modal | More than one modal token in `action` slot | `"multiple_modals"` |
| Subject present | `slots.subject` is None | `"no_subject"` |
| Action present | `slots.action` is None or empty | `"no_action"` |
| Pronoun unresolved | `slots.subject` matches `r'\b(it|they|this|that)\b'` | `"unresolved_pronoun"` |
| No double negation | `action` contains `not not` or `never not` | `"double_negation"` |
| Numeric unit attached | Numeric token in constraint has no adjacent unit token (m, s, kg, kts, Hz) | `"bare_number_constraint"` |

---

## 8. End-to-End Worked Example

**Input sentence:**

```
When the autopilot detects an airspeed below 18 m/s, the flight controller shall 
increase engine throttle by 15% and simultaneously pitch the nose down by 3 degrees.
```

**After Pre-processor:**  
Jargon expansion: none needed. Coreference: none needed.

**After Pass A:**

| clause_id | text | role | relation | ears_keyword |
|---|---|---|---|---|
| S1.C1 | `the flight controller shall increase engine throttle by 15%` | CORE | COORDINATION | `"When"` |
| S1.C2 | `the flight controller shall pitch the nose down by 3 degrees` | CORE | COORDINATION | `"When"` |
| S1.CTX1 | `when the autopilot detects an airspeed below 18 m/s` | CONDITION | CONDITION | `"When"` |

S1.CTX1 has `parent_id` pointing to both S1.C1 and S1.C2.

**After Pass B — S1.C1:**

```
slots:
  scope:      None
  condition:  "when the autopilot detects an airspeed below 18 m/s"
  subject:    "the flight controller"
  timing:     None
  action:     "shall increase"
  obj:        "engine throttle"
  constraint: "by 15%"

canonical_string:
  "[when the autopilot detects an airspeed below 18 m/s] the flight controller shall increase engine throttle by 15%"
```

**After Pass B — S1.C2:**

```
slots:
  condition:  "when the autopilot detects an airspeed below 18 m/s"
  subject:    "the flight controller"
  action:     "shall pitch"
  obj:        "the nose"
  constraint: "down by 3 degrees"

canonical_string:
  "[when the autopilot detects an airspeed below 18 m/s] the flight controller shall pitch the nose down by 3 degrees"
```

**Quality Gate:** Both pass all checks. `quality_flags = []`.

---

## 9. Project Structure

```
autoformalize/
├── stage1/
│   ├── __init__.py
│   ├── config.py                  # Config dataclass (use_srl, jargon_path, spacy_model)
│   ├── models.py                  # SentenceRecord, ClauseUnit, SlotSchema, NuclearObligation
│   ├── preprocessor/
│   │   ├── sentence_segmenter.py  # wraps spaCy sentencizer
│   │   ├── coref_resolver.py      # wraps coreferee or neuralcoref
│   │   └── jargon_expander.py     # UAVJargonExpander
│   ├── pass_a/
│   │   ├── ears_detector.py       # EARSKeywordDetector
│   │   ├── coord_splitter.py      # CoordinateClauseSplitter
│   │   ├── subord_extractor.py    # SubordinateClauseExtractor
│   │   ├── simul_splitter.py      # SimultaneousActionSplitter
│   │   ├── clause_validator.py    # ClauseValidator
│   │   └── clause_splitter.py     # ClauseSplitter (orchestrator)
│   ├── pass_b/
│   │   ├── dep_slot_extractor.py  # DependencySlotExtractor
│   │   ├── srl_refinement.py      # SRLRefinementLayer (optional)
│   │   ├── modal_normalizer.py    # ModalNormalizer
│   │   ├── renderer.py            # CanonicalStringRenderer
│   │   └── clause_normalizer.py   # ClauseNormalizer (orchestrator)
│   ├── quality_gate.py            # QualityGate
│   └── pipeline.py                # Stage1Pipeline.run(text: str) -> List[NuclearObligation]
├── data/
│   ├── uav_jargon.json            # domain lexicon
│   └── test_requirements.txt      # sample UAV requirements for testing
└── tests/
    ├── test_pass_a.py
    ├── test_pass_b.py
    └── test_pipeline.py
```

---

## 10. Dependencies

| Library | Version | Purpose |
|---|---|---|
| `spacy` | ≥3.7 | Dependency parsing, tokenization, sentence segmentation |
| `en_core_web_trf` | ≥3.7 | Transformer-backed English model for technical accuracy |
| `coreferee` | ≥1.4 | Coreference resolution (pronoun→antecedent) |
| `allennlp` | ≥2.10 | PropBank SRL (optional; skip if latency budget tight) |
| `allennlp-models` | ≥2.10 | SRL model weights |
| `pydantic` | ≥2.0 | Data model validation |
| `pytest` | ≥8.0 | Testing |

```bash
pip install spacy coreferee pydantic pytest
python -m spacy download en_core_web_trf
python -m coreferee install en
# Optional SRL:
pip install allennlp allennlp-models
```

---

## 11. Testing Strategy

### Unit Tests

**Pass A tests (`test_pass_a.py`):**

| Test case | Input | Expected output |
|---|---|---|
| Simple no-split | `"The UAV shall maintain 500 m AGL."` | 1 CORE clause, no split |
| EARS event-driven | `"When airspeed drops below 18 m/s, the FCS shall increase throttle."` | 1 CORE + 1 CONDITION |
| Simultaneous actions | `"...shall increase throttle and simultaneously pitch nose down."` | 2 CORE + 1 CONDITION |
| State-driven | `"While landing gear is deployed, IAS shall not exceed 55 kts."` | 1 CORE + 1 CONTEXT (TEMPORAL) |
| Complex (3-way) | Multi-EARS input from §3 GPS failure example | ≥3 clauses |
| Unless (prohibition) | `"...unless the pilot override switch is active."` | 1 CORE (prohibition) + 1 CONDITION |

**Pass B tests (`test_pass_b.py`):**

| Test case | Input ClauseUnit | Expected slot |
|---|---|---|
| Subject extraction | `"the flight controller shall increase throttle"` | subject=`"the flight controller"` |
| Action + negation | `"IAS shall not exceed 55 kts"` | action=`"shall not exceed"` |
| Timing slot | `"shall engage within 10 seconds"` | timing=`"within 10 seconds"` |
| Numeric constraint | `"increase throttle by 15%"` | constraint=`"by 15%"` |
| Jargon expansion | Input with `IAS` | subject/obj contains `indicated airspeed` |

**Quality gate tests:** Verify each flag fires on a deliberately malformed clause.

### Integration Test

Run `Stage1Pipeline.run(input_text)` on the full example from §3, assert:
- Output contains exactly 7 `NuclearObligation` objects
- All have `quality_flags == []`
- All `canonical_string` values contain the word `shall`

---

## 12. Milestones

| # | Deliverable | Criteria |
|---|---|---|
| M1 | Data models & config | All dataclasses defined; pass `pydantic` validation; no runtime errors |
| M2 | Pre-processor complete | Sentence segmentation + coreference + jargon expansion on sample UAV text |
| M3 | Pass A complete | All unit tests for clause splitting pass; 0 CORE clauses contain two finite verbs |
| M4 | Pass B complete | All unit tests for slot extraction pass; slot coverage ≥ 90% on sample set |
| M5 | Quality gate complete | All 7 flags detectable; integration test passes end-to-end |
| M6 | Stage 1 handoff ready | `Stage1Pipeline.run(str) -> List[NuclearObligation]` returns serializable JSON; Stage 2 can consume it |

---

## 13. Open Questions / Risks

| Risk | Mitigation |
|---|---|
| spaCy `en_core_web_trf` parses UAV jargon poorly (e.g., `VNE`, `AoA`) | Run `UAVJargonExpander` **before** spaCy; expand abbreviations to full English |
| Coreference resolution misses cross-sentence pronoun chains | Limit coreference scope to one paragraph; flag `"unresolved_pronoun"` for manual review |
| SRL latency too high for interactive use | Make SRL optional (`config.use_srl = False`); dep parse alone covers >80% of cases |
| Sentence contains no modal verb at all (design note rather than requirement) | Quality gate flag `"modal_inferred"` triggers human review; do not silently insert `shall` in final output |
| "simultaneously" detection fails for implicit concurrency (`and … and …`) | Accept missed split; Stage 2 validation will catch residual compound actions via template mismatch |
