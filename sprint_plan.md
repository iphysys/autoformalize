# Sprint Plan — Stage 1: Nuclear Sentence Decomposer

**Project:** Autoformalize NL Requirements Pipeline  
**Stage:** 1 — Two-Pass Decomposer (Split → Normalize)  
**Domain:** Fixed-Wing UAV Design Requirements  
**Sprint length:** 2 weeks  
**Total sprints:** 7 (Sprint 0 → Sprint 6)  
**Estimated duration:** ~14 weeks  

> Reference: [stage1_implementation_plan.md](stage1_implementation_plan.md)

---

## Sprint Overview

| Sprint | Name | Weeks | Milestone(s) | Key Deliverable |
|--------|------|-------|--------------|-----------------|
| S0 | Project Setup | 1–2 | pre-M1 | Repo scaffold, env, CI, data files |
| S1 | Foundation | 3–4 | M1, M2 | Data models + full pre-processor |
| S2 | Pass A — Core Splitting | 5–6 | M3 (partial) | EARS detector + coordinate splitter |
| S3 | Pass A — Subordinate Splitting | 7–8 | M3 (complete) | Subordinate extractor + Pass A orchestrator |
| S4 | Pass B — Slot Extraction | 9–10 | M4 (partial) | Dependency slot extractor + modal normalizer |
| S5 | Pass B — SRL & Renderer | 11–12 | M4 (complete) | SRL layer + renderer + Pass B orchestrator |
| S6 | Quality Gate & Integration | 13–14 | M5, M6 | Quality gate + Stage1Pipeline + JSON handoff |

---

## Velocity Assumptions

- 1 developer, part-time (~20 hrs/week)
- Story points use a simple S/M/L/XL scale: S=2 pts, M=3 pts, L=5 pts, XL=8 pts
- Target velocity: ~15 pts/sprint
- Spikes (research/setup tasks) are capped at 3 pts regardless of effort uncertainty

---

## Sprint 0 — Project Setup

**Duration:** Week 1–2  
**Goal:** Working repository skeleton with all dependencies installed, CI running, and seed data ready. No production logic yet.

### Tasks

| # | Task | File(s) | Size | Notes |
|---|------|---------|------|-------|
| 0.1 | Create virtual environment; pin all dependencies in `requirements.txt` and `requirements-dev.txt` | `requirements.txt`, `requirements-dev.txt` | S | spacy, coreferee, pydantic, pytest; optional allennlp block |
| 0.2 | Download and verify `en_core_web_trf` and `coreferee en` models | — | S | Script in `scripts/setup_models.sh` |
| 0.3 | Scaffold full directory tree (`stage1/`, `tests/`, `data/`, `scripts/`) with empty `__init__.py` files | project root | S | Match §9 structure in impl plan |
| 0.4 | Create `data/uav_jargon.json` with all 13 abbreviation entries from impl plan §6.2 | `data/uav_jargon.json` | S | JSON format: `{"AGL": "above ground level", ...}` |
| 0.5 | Create `data/test_requirements.txt` with ≥10 fixed-wing UAV requirement sentences covering all EARS types | `data/test_requirements.txt` | M | Include: ubiquitous, event, state, optional-feature, unwanted-behavior, prohibition, timed, ordering |
| 0.6 | Set up `pytest` with `pytest.ini`; add `conftest.py` with shared fixtures (raw text loader, blank spaCy doc stub) | `pytest.ini`, `tests/conftest.py` | S | |
| 0.7 | Set up GitHub Actions CI: lint (flake8/ruff), type-check (mypy), run pytest on push | `.github/workflows/ci.yml` | M | Fail on type errors; skip allennlp in CI |
| 0.8 | Write `stage1/config.py` skeleton with `Config` dataclass fields (spacy_model, use_srl, jargon_path) | `stage1/config.py` | S | Pydantic BaseSettings; env-var override |

**Sprint 0 Total:** ~15 pts

### Definition of Done
- [ ] `pip install -r requirements.txt` completes without errors on a clean env
- [ ] `pytest tests/` exits 0 (only fixtures loaded, no logic yet)
- [ ] CI pipeline runs and passes on the main branch
- [ ] `data/uav_jargon.json` is valid JSON with ≥13 entries
- [ ] `data/test_requirements.txt` contains ≥10 sentences, one per line

---

## Sprint 1 — Foundation: Data Models & Pre-processor

**Duration:** Week 3–4  
**Goal:** All core data models are defined and validated. The pre-processor correctly segments sentences, resolves pronouns, and expands UAV jargon.  
**Milestone:** M1 (data models), M2 (pre-processor)

### Tasks

| # | Task | File(s) | Size | Notes |
|---|------|---------|------|-------|
| 1.1 | Implement `RhetoricalRelation` and `ClauseRole` enums | `stage1/models.py` | S | Exact values from impl plan §4 |
| 1.2 | Implement `SentenceRecord` dataclass with pydantic validation | `stage1/models.py` | S | `doc` field typed as `Any` to avoid spaCy import in model layer |
| 1.3 | Implement `ClauseUnit` dataclass with pydantic validation | `stage1/models.py` | S | `clause_id` format: `"S{n}.C{m}"` enforced by validator |
| 1.4 | Implement `SlotSchema` dataclass — all 7 optional fields | `stage1/models.py` | S | |
| 1.5 | Implement `NuclearObligation` dataclass; add `.to_dict()` and `.to_json()` serialization | `stage1/models.py` | M | JSON output must be Stage-2-consumable |
| 1.6 | Implement `SentenceSegmenter` — wraps spaCy `sentencize`; returns `List[SentenceRecord]` | `stage1/preprocessor/sentence_segmenter.py` | M | Handle bullet/numbered list stripping before segmentation |
| 1.7 | Implement `UAVJargonExpander` — regex-based abbreviation expander using `data/uav_jargon.json`; runs before spaCy parse | `stage1/preprocessor/jargon_expander.py` | M | Word-boundary regex `\bAGL\b`; case-insensitive; preserve original span offset map |
| 1.8 | Implement `CoreferenceResolver` — wraps `coreferee`; resolves pronouns within paragraph scope; returns updated `SentenceRecord` list | `stage1/preprocessor/coref_resolver.py` | L | Fallback: if coreferee unavailable, flag `"unresolved_pronoun"` in output and skip |
| 1.9 | Write unit tests for all models: pydantic validation pass/fail, `.to_json()` round-trip | `tests/test_models.py` | M | |
| 1.10 | Write unit tests for pre-processor: segmentation of multi-sentence paragraph, jargon expansion of all 13 abbreviations, pronoun resolution on sample text | `tests/test_preprocessor.py` | M | |

**Sprint 1 Total:** ~15 pts

### Definition of Done
- [ ] All dataclasses pass pydantic validation with both valid and invalid inputs
- [ ] `NuclearObligation.to_json()` produces valid JSON that can be loaded back into the dataclass
- [ ] `SentenceSegmenter` correctly segments the 5-sentence example from impl plan §3
- [ ] `UAVJargonExpander` expands all 13 entries from `uav_jargon.json` with word-boundary safety (e.g., `"EARS"` is not expanded to `"above ground level S"`)
- [ ] `CoreferenceResolver` resolves at least one pronoun in a hand-crafted test sentence; degrades gracefully when coreferee not installed
- [ ] All Sprint 1 tests pass in CI

---

## Sprint 2 — Pass A (Part 1): EARS Detection & Coordinate Splitting

**Duration:** Week 5–6  
**Goal:** The highest-precision splitting path works end-to-end: EARS keywords identified, coordinated independent clauses split, and output invariants enforced.  
**Milestone:** M3 (partial — A1, A2, A6 complete)

### Tasks

| # | Task | File(s) | Size | Notes |
|---|------|---------|------|-------|
| 2.1 | Implement `EARSKeywordDetector` — regex scanner for all 8 EARS keyword patterns; returns `List[EARSMatch]` with keyword, span, EARS type | `stage1/pass_a/ears_detector.py` | M | Patterns from impl plan §5.1 A1 table; flag sentence as "Complex" if ≥2 distinct keywords |
| 2.2 | Implement subject-ellipsis resolution helper — given two coordinate verb spans sharing a subject, return the reconstructed subject span for the second VP | `stage1/pass_a/coord_splitter.py` | L | Walk dep tree upward from the `cc` token to find shared `nsubj`; handles subject on left side only |
| 2.3 | Implement `CoordinateClauseSplitter.split()` — finds `cc` relation between root-level verbs; calls ellipsis resolver; produces two `ClauseUnit(CORE, COORDINATION)` | `stage1/pass_a/coord_splitter.py` | L | Must handle ≥3 coordinated VPs (chain of `conj` arcs) |
| 2.4 | Implement `ClauseValidator` — checks three output invariants (one finite verb, one modal, no coordinating conj joining independent clauses, subject present for CORE) | `stage1/pass_a/clause_validator.py` | M | Returns `List[str]` of violated invariant names; empty = valid |
| 2.5 | Write unit tests for `EARSKeywordDetector`: all 8 keyword patterns, Complex-requirement flagging, negative cases | `tests/test_pass_a.py` | M | |
| 2.6 | Write unit tests for `CoordinateClauseSplitter`: simple 2-VP coord, 3-VP chain, coord with shared subject, coord with explicit subjects (no ellipsis) | `tests/test_pass_a.py` | M | |
| 2.7 | Write unit tests for `ClauseValidator`: each invariant triggered independently | `tests/test_pass_a.py` | S | |
| 2.8 | Spike: manually annotate 5 UAV sentences from `test_requirements.txt` with expected `ClauseUnit` outputs (gold standard for Sprint 3 integration test) | `data/gold_standard_pass_a.json` | M | Spike — 3 pts capped |

**Sprint 2 Total:** ~15 pts

### Definition of Done
- [ ] `EARSKeywordDetector` correctly identifies all keywords in the 5-sentence example from impl plan §3
- [ ] `CoordinateClauseSplitter` produces 2 CORE clauses from `"...shall increase throttle and simultaneously pitch nose down"` (coordinate VP)
- [ ] `ClauseValidator` raises violations on a clause with two finite verbs and on a CORE clause missing a subject
- [ ] All Sprint 2 tests pass in CI
- [ ] Gold standard file created with ≥5 annotated examples

---

## Sprint 3 — Pass A (Part 2): Subordinate Extraction & Orchestrator

**Duration:** Week 7–8  
**Goal:** All 7 subordinate-clause rules implemented; simultaneous-action splitting working; `ClauseSplitter` orchestrates all sub-steps into a single `split()` call.  
**Milestone:** M3 (complete)

### Tasks

| # | Task | File(s) | Size | Notes |
|---|------|---------|------|-------|
| 3.1 | Implement `SubordinateClauseExtractor` — rules 1–7 from impl plan §5.1 A3 table, applied in priority order; reconstructs clause text via antecedent substitution | `stage1/pass_a/subord_extractor.py` | XL | Core of Pass A; rules 1–3 highest priority; relative-clause pronoun substitution uses `token.head` chain |
| 3.2 | Implement `SimultaneousActionSplitter` — detects `simultaneously`, `at the same time`, `and also`, `as well as` between two VPs; splits into two CORE clauses | `stage1/pass_a/simul_splitter.py` | M | Only fires when the pattern connects VPs on the same subject |
| 3.3 | Implement `ClauseSplitter` orchestrator — runs pre-processor output through A1→A2→A3→A4 in order; calls `ClauseValidator` on each output clause; re-queues if `SplitIncomplete` raised | `stage1/pass_a/clause_splitter.py` | L | Max re-queue depth = 2 to avoid infinite loops; log any depth-exceeded clause |
| 3.4 | Write unit tests for `SubordinateClauseExtractor`: all 7 rules with one UAV example each | `tests/test_pass_a.py` | L | Use sentences from `test_requirements.txt`; compare against gold standard |
| 3.5 | Write unit tests for `SimultaneousActionSplitter`: positive case, negative case (no simultaneity), implicit concurrency (not split) | `tests/test_pass_a.py` | S | |
| 3.6 | Write integration test for full Pass A: run `ClauseSplitter.split()` on all 5 gold-standard sentences; compare output to gold annotations | `tests/test_pass_a.py` | M | Assert: clause count, role, relation, ears_keyword per clause |
| 3.7 | Manual review pass: run Pass A on all 10 sentences in `test_requirements.txt`; document any unexpected splits in `data/pass_a_review_notes.md` | `data/pass_a_review_notes.md` | M | Not a test — a quality review artifact |

**Sprint 3 Total:** ~15 pts

### Definition of Done
- [ ] `SubordinateClauseExtractor` correctly labels each rule type on dedicated test sentences with no regressions
- [ ] `ClauseSplitter` produces 0 CORE clauses containing two finite verbs on all 10 test sentences
- [ ] Full Pass A integration test passes against gold standard (exact match on clause count; role/relation correct on ≥90% of clauses)
- [ ] `pass_a_review_notes.md` exists with observations on any unexpected split behavior
- [ ] All Sprint 3 tests pass in CI

---

## Sprint 4 — Pass B (Part 1): Dependency Slot Extraction & Modal Normalization

**Duration:** Week 9–10  
**Goal:** Core slot extraction from dependency parse is working; modal normalization handles all four modal patterns; Pass B produces populated `SlotSchema` objects for simple CORE clauses.  
**Milestone:** M4 (partial — B1, B4 complete)

### Tasks

| # | Task | File(s) | Size | Notes |
|---|------|---------|------|-------|
| 4.1 | Implement `DependencySlotExtractor.extract()` — maps spaCy dep labels to the 7 SlotSchema fields per the table in impl plan §6.1 B1; returns `SlotSchema` | `stage1/pass_b/dep_slot_extractor.py` | XL | Priority order: subject → action → obj → timing → constraint → scope → condition (condition filled from parent ClauseUnit) |
| 4.2 | Handle auxiliary chain extraction within `DependencySlotExtractor` — collect `aux` + `auxpass` tokens relative to root verb; prepend `neg` if present | `stage1/pass_b/dep_slot_extractor.py` | M | Produces `"shall not exceed"` from `"IAS shall not exceed 55 kts"` |
| 4.3 | Handle timing slot: detect numeric+unit phrase at root via `advmod` or `prep` with temporal cue words (seconds, ms, Hz, cycles, minutes) | `stage1/pass_b/dep_slot_extractor.py` | M | |
| 4.4 | Handle constraint slot: detect `nummod` spans and prepositional extent phrases (`by 15%`, `down by 3 degrees`) | `stage1/pass_b/dep_slot_extractor.py` | M | |
| 4.5 | Implement `ModalNormalizer.normalize()` — detects `shall not`, `shall`, `should`, `will`, `must`; assigns `modal` field; appends `"modal_inferred"` quality flag when no modal found | `stage1/pass_b/modal_normalizer.py` | S | |
| 4.6 | Write unit tests for `DependencySlotExtractor`: subject extraction, negated action, timing slot, numeric constraint, condition pass-through from parent ClauseUnit | `tests/test_pass_b.py` | L | Use the 5 test cases from impl plan §11 |
| 4.7 | Write unit tests for `ModalNormalizer`: `shall`, `shall not`, `should`, modal-absent (flag), double-modal edge case | `tests/test_pass_b.py` | M | |
| 4.8 | Write unit tests for `UAVJargonExpander` interaction: verify subject/obj slots contain expanded form when input contains `IAS`, `AoA`, `FCS` | `tests/test_pass_b.py` | S | |

**Sprint 4 Total:** ~15 pts

### Definition of Done
- [ ] `DependencySlotExtractor` achieves slot coverage ≥ 90% on the 5 impl-plan test cases (≥9 of 10 expected slots correctly filled)
- [ ] `DependencySlotExtractor` produces `action = "shall not exceed"` on `"IAS shall not exceed 55 kts"`
- [ ] `DependencySlotExtractor` produces `timing = "within 10 seconds"` on `"shall engage within 10 seconds"`
- [ ] `ModalNormalizer` appends `"modal_inferred"` flag when input clause has no modal
- [ ] All Sprint 4 tests pass in CI

---

## Sprint 5 — Pass B (Part 2): SRL Refinement, Renderer & Orchestrator

**Duration:** Week 11–12  
**Goal:** Optional SRL layer covers slots missed by dependency parse; canonical string renderer produces correctly ordered output strings; `ClauseNormalizer` orchestrates the full Pass B chain.  
**Milestone:** M4 (complete)

### Tasks

| # | Task | File(s) | Size | Notes |
|---|------|---------|------|-------|
| 5.1 | Implement `SRLRefinementLayer.refine()` — calls AllenNLP `SemanticRoleLabeler`; maps `ARGM-TMP → timing`, `ARGM-CAU → condition`, `ARG2 → obj/constraint`; only fills slots left empty by dep parse | `stage1/pass_b/srl_refinement.py` | L | Guard with `if config.use_srl`; no-op stub when allennlp not installed |
| 5.2 | Implement `CanonicalStringRenderer.render()` — assembles slot fields into `"[scope][condition] subject modal [timing] action obj [constraint]"` with correct bracket/spacing rules | `stage1/pass_b/renderer.py` | M | Empty optional fields are omitted, not printed as `"None"` |
| 5.3 | Implement `ClauseNormalizer` orchestrator — runs jargon expansion, dep extraction, optional SRL refinement, modal normalization, rendering per `ClauseUnit`; returns `NuclearObligation` | `stage1/pass_b/clause_normalizer.py` | M | |
| 5.4 | Write unit tests for `CanonicalStringRenderer`: all combinations of optional fields present/absent; ensure no `"None"` or double spaces in output | `tests/test_pass_b.py` | M | |
| 5.5 | Write unit tests for `SRLRefinementLayer`: mock AllenNLP output; verify correct slot mapping; verify no-op when slot already filled | `tests/test_pass_b.py` | M | Use mock/patch — do not require GPU in CI |
| 5.6 | Write integration test for full Pass B: feed Pass A output from Sprint 3 gold-standard sentences through `ClauseNormalizer`; assert canonical strings match hand-written expected outputs | `tests/test_pass_b.py` | L | Compare both `canonical_string` and individual slot values |
| 5.7 | Manual review: run Pass B on all 10 sentences; document slot fill rates and any systematic misses in `data/pass_b_review_notes.md` | `data/pass_b_review_notes.md` | M | |

**Sprint 5 Total:** ~15 pts

### Definition of Done
- [ ] `CanonicalStringRenderer` produces the exact two strings from the impl plan §8 worked example
- [ ] `SRLRefinementLayer` passes its mock-based tests without requiring a GPU install
- [ ] Full Pass B integration test achieves ≥90% slot coverage on all gold-standard clauses
- [ ] No `"None"`, double spaces, or extra brackets appear in any rendered canonical string
- [ ] All Sprint 5 tests pass in CI

---

## Sprint 6 — Quality Gate & Integration

**Duration:** Week 13–14  
**Goal:** All 7 quality flags are detectable; `Stage1Pipeline.run()` combines both passes into a single callable; output is serializable JSON ready for Stage 2.  
**Milestone:** M5 (quality gate), M6 (Stage 1 handoff)

### Tasks

| # | Task | File(s) | Size | Notes |
|---|------|---------|------|-------|
| 6.1 | Implement `QualityGate.check()` — all 7 checks from impl plan §7; populates `NuclearObligation.quality_flags`; never hard-rejects | `stage1/quality_gate.py` | L | Implement each check as a private method; run all checks always |
| 6.2 | Implement `Stage1Pipeline.run(text: str) -> List[NuclearObligation]` — orchestrates: jargon expander → sentence segmenter → coref resolver → `ClauseSplitter` → `ClauseNormalizer` → `QualityGate` | `stage1/pipeline.py` | M | |
| 6.3 | Implement `Stage1Pipeline.run_and_export(text: str, output_path: str)` — runs pipeline and writes results as `List[NuclearObligation.to_dict()]` to a JSON file | `stage1/pipeline.py` | S | |
| 6.4 | Write unit tests for `QualityGate`: each of the 7 flags triggered by a deliberately malformed `NuclearObligation` | `tests/test_quality_gate.py` | L | |
| 6.5 | Write end-to-end integration test: run `Stage1Pipeline.run()` on the full 5-sentence example from impl plan §3; assert exactly 7 obligations, all `quality_flags == []`, all contain `shall` | `tests/test_pipeline.py` | L | This is the M6 acceptance test |
| 6.6 | Write Stage 2 interface contract document — defines JSON schema of `NuclearObligation` output, field types, allowed `modal` values, `quality_flags` enumeration | `data/stage2_interface_contract.json` | M | JSON Schema (draft-07); Stage 2 team can validate against it |
| 6.7 | Add CLI entrypoint `scripts/run_stage1.py` — accepts `--input` file path and `--output` JSON path; prints summary (sentence count, obligation count, flag count) to stdout | `scripts/run_stage1.py` | M | |
| 6.8 | Final pass: run full pipeline on all 10 sentences in `test_requirements.txt`; verify obligation count and flag rate; record in `data/final_metrics.md` | `data/final_metrics.md` | M | Target: ≥90% obligations flag-free; slot coverage ≥90% |

**Sprint 6 Total:** ~15 pts

### Definition of Done
- [ ] All 7 quality flags fire correctly on crafted malformed inputs
- [ ] End-to-end integration test passes: exactly 7 obligations from the §3 example, all flag-free
- [ ] `Stage1Pipeline.run()` handles the full 5-sentence example in under 30 seconds (dep parse only, `use_srl=False`)
- [ ] `stage2_interface_contract.json` is valid JSON Schema
- [ ] `scripts/run_stage1.py` runs from command line and produces valid JSON output
- [ ] `final_metrics.md` shows ≥90% flag-free obligations on the 10-sentence test set
- [ ] All Sprint 6 tests pass in CI; total test count ≥50

---

## Dependency Map

```
Sprint 0 ──────────────────────────────────────────────┐
(scaffold, data)                                        │
    │                                                   │
    ▼                                                   │
Sprint 1                                                │
(models, pre-processor)                                 │
    │                                                   │
    ├──────────────────────┐                            │
    ▼                      ▼                            │
Sprint 2               (models reused by Pass B)        │
(EARS, coord split)        │                            │
    │                      │                            │
    ▼                      │                            │
Sprint 3                   │                            │
(subord, simul, orch)      │                            │
    │                      │                            │
    │              ┌───────┘                            │
    │              ▼                                    │
    │          Sprint 4                                 │
    │          (dep slots, modal)                       │
    │              │                                    │
    │              ▼                                    │
    │          Sprint 5                                 │
    │          (SRL, renderer, orch)                    │
    │              │                                    │
    └──────────────┤                                    │
                   ▼                                    │
               Sprint 6 ◄──────────────────────────────┘
               (quality gate, pipeline, handoff)
```

---

## Cross-Sprint Risks & Mitigations

| Risk | Affects | Mitigation |
|------|---------|------------|
| spaCy `en_core_web_trf` dependency parse errors on UAV jargon | S1–S5 | `UAVJargonExpander` runs before parse in all passes; abbreviations expanded to full English |
| `coreferee` pronouns missed across long sentences | S1 | Degrade gracefully: flag `"unresolved_pronoun"`, continue pipeline; limit coref scope to one paragraph |
| AllenNLP SRL GPU requirement breaks CI | S5 | SRL is mock-tested in CI (`use_srl=False`); real SRL only tested manually |
| Subordinate rule ordering conflicts (rule 1 and rule 2 both match) | S3 | Rules applied in strict priority order (1–7); first match wins; logged for review |
| Pass A output exceeds max re-queue depth (complex nested sentence) | S3, S6 | Log as `"split_depth_exceeded"` quality flag; pass through as single clause for manual review |
| `simultaneously` split creates invalid subject ellipsis | S3 | `ClauseValidator` catches missing subject; `SimultaneousActionSplitter` does not split if subject would be absent |

---

## Acceptance Criteria for Stage 1 Complete

The following must all be true before Stage 1 is handed off to Stage 2:

1. `Stage1Pipeline.run(text: str) -> List[NuclearObligation]` runs without errors on the impl-plan §3 example
2. Output contains exactly 7 `NuclearObligation` objects for that example
3. All 7 objects have `quality_flags == []`
4. All `canonical_string` values contain the word `shall` or `shall not`
5. All `canonical_string` values are free of `"None"`, double spaces, and empty brackets `"[]"`
6. Slot coverage ≥ 90% across the 10-sentence `test_requirements.txt` set
7. `NuclearObligation.to_json()` output validates against `stage2_interface_contract.json`
8. Total test suite: ≥ 50 tests, all passing in CI
9. Pipeline latency ≤ 30 s for a 10-sentence input (`use_srl=False`)
