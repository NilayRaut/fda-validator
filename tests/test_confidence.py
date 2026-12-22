"""Tests for the deterministic confidence engine (FR-5, NFR-3).

What confidence means here: how well a claim is backed by records the system actually
retrieved. So only retrieved records earn credit, and signals of doubt (a critic contradiction,
an LLM failure) always lower it. Spec for the no-data case: scripts/eval_weave.py — an unknown
drug name "should ground in NOTHING -> honesty disclaimer + low confidence".
"""
from src.confidence import compute_confidence

LENS = {"source": "Critic 3-lens assessment (nonclinical / CMC / clinical)", "detail": "...", "url": ""}


def finding(records: bool, extra_items: int = 0, conclusion: str = "A conclusion.") -> dict:
    """A researcher finding. The first evidence item is always the raw payload (as researcher.py
    builds it), even when that payload is empty; extra_items are non-record items (e.g. citations)."""
    fda = {"adverse_events": {"top_reactions": [{"term": "NAUSEA", "count": 10}] if records else []},
           "recalls": {"recalls": []}}
    evidence = [{"source": "openFDA FAERS (drug/event)", "detail": str(fda), "url": ""}]
    evidence += [{"source": "web", "detail": f"citation {i}", "url": ""} for i in range(extra_items)]
    return {"fda_data": fda, "evidence": evidence, "conclusion": conclusion}


def grounded_finding(n_trials: int = 3) -> dict:
    """A grounded finding: FAERS payload with records plus n_trials ClinicalTrials.gov records."""
    f = finding(records=True)
    f["evidence"] += [{"source": "ClinicalTrials.gov", "detail": f"NCT0000{i}", "url": ""} for i in range(n_trials)]
    return f


def critic(verdict: str, sources: int) -> dict:
    """The critic's output: its 3-lens text plus `sources` independently retrieved record items."""
    items = [{"source": "openFDA Drug Label — nonclinical_toxicology", "detail": "...", "url": ""}] * sources
    return {"verdict": verdict, "evidence": [LENS] + items, "independent_sources": sources}


def score(f, c):
    return compute_confidence(f, c)[0]


def label(f, c):
    return compute_confidence(f, c)[1]


# --- the bug: a drug with no records anywhere got "high" ---------------------------------

def test_no_records_anywhere_is_low():
    # Zorblaxin case: nothing retrieved, critic (also with no records) says "supports".
    assert label(finding(records=False), critic("supports", sources=0)) == "low"


def test_unbacked_critic_support_earns_no_credit():
    # A "supports" verdict with no independent records is LLM opinion, not evidence.
    for f in (finding(records=False), grounded_finding()):
        assert score(f, critic("supports", 0)) == score(f, critic("silent", 0))


def test_non_record_evidence_items_do_not_count():
    # An empty payload or non-record items must not raise confidence for an ungrounded claim.
    base = score(finding(records=False), critic("silent", 0))
    assert score(finding(records=False, extra_items=3), critic("silent", 0)) == base


def test_missing_source_count_means_no_independent_sources():
    # A critic output without the structured count is treated as unbacked (no credit).
    f = grounded_finding()
    legacy = {"verdict": "supports", "evidence": [LENS]}
    assert score(f, legacy) == score(f, critic("silent", 0))


# --- what must keep working ------------------------------------------------------------

def test_backed_critic_support_raises_confidence():
    f = grounded_finding()
    assert score(f, critic("supports", 2)) > score(f, critic("silent", 0))


def test_ungrounded_claim_backed_by_critic_records_can_reach_medium():
    # The critic's independent records are real grounding for the claim.
    assert label(finding(records=False), critic("supports", 2)) == "medium"


def test_well_grounded_backed_claim_is_high():
    assert label(grounded_finding(), critic("supports", 2)) == "high"


def test_grounded_beats_ungrounded():
    assert score(grounded_finding(0), critic("silent", 0)) > score(finding(records=False), critic("silent", 0))


def test_contradiction_always_lowers_confidence():
    # Doubt lowers confidence whether or not the critic retrieved records (conservative).
    f = grounded_finding()
    for sources in (0, 2):
        assert score(f, critic("contradicts", sources)) < score(f, critic("silent", 0))


def test_llm_failure_lowers_confidence():
    ok = finding(records=True)
    failed = finding(records=True, conclusion="[safety_efficacy LLM unavailable: Error code: 404]")
    assert score(failed, critic("silent", 0)) < score(ok, critic("silent", 0))


def test_deterministic_bounded_and_labelled():
    cases = [(finding(r, n), critic(v, s)) for r in (True, False) for n in (0, 4)
             for v in ("supports", "contradicts", "silent") for s in (0, 3)]
    for f, c in cases:
        s, lab = compute_confidence(f, c)
        assert (s, lab) == compute_confidence(f, c)          # NFR-3
        assert 0.0 <= s <= 1.0 and lab in {"low", "medium", "high"}
    assert compute_confidence(finding(True), {}) == compute_confidence(finding(True), critic("silent", 0))


def test_trials_only_investigational_drug_counts_as_grounded():
    # An investigational drug has ClinicalTrials.gov records but nothing in openFDA. It is not
    # an "unknown name", so it must earn grounding credit, not the no-records penalty.
    f = {"fda_data": {"adverse_events": {"top_reactions": []}, "recalls": {"recalls": []},
                      "clinical_trials": {"drug": "x", "trials": [{"nct_id": "NCT01"}]}},
         "evidence": [{"source": "openFDA FAERS (drug/event)", "detail": "{}", "url": ""},
                      {"source": "ClinicalTrials.gov", "detail": "NCT01", "url": ""}],
         "conclusion": "A conclusion."}
    assert score(f, critic("silent", 0)) > score(finding(records=False), critic("silent", 0))
    assert label(f, critic("silent", 0)) != "low"
