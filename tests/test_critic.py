"""The critic reports how many independent records it retrieved, as a structured count that the
confidence engine uses to decide whether a "supports" verdict is backed by evidence."""
import src.agents.critic as critic_mod

EMPTY_LABEL = {"nonclinical_toxicology": "", "clinical_pharmacology": "", "clinical_studies": "", "warnings": ""}


def _patch(monkeypatch, *, reactions, applications, label, trials=()):
    monkeypatch.setattr(critic_mod, "drug_label", lambda drug: label)
    monkeypatch.setattr(critic_mod, "clinical_trials", lambda drug: {"drug": drug, "trials": list(trials)})
    monkeypatch.setattr(critic_mod, "adverse_events", lambda drug: {"top_reactions": reactions})
    monkeypatch.setattr(critic_mod, "recalls", lambda drug: {"recalls": []})
    monkeypatch.setattr(critic_mod, "approvals", lambda drug: {"applications": applications})
    monkeypatch.setattr(critic_mod, "call_claude", lambda *a, **k: {"text": "Looks fine. VERDICT: supports"})


def _run(drug):
    state = {"drug": drug, "findings": [
        {"stance": "safety_efficacy", "claim": "c1", "conclusion": "x"},
        {"stance": "precedent_market", "claim": "c2", "conclusion": "y"}]}
    return {c["stance"]: c for c in critic_mod.critic_node(state)["contradictions"]}


def test_unknown_drug_reports_zero_independent_sources(monkeypatch):
    _patch(monkeypatch, reactions=[], applications=[], label=EMPTY_LABEL)
    out = _run("Zorblaxin")
    assert all(c["verdict"] == "supports" for c in out.values())
    assert all(c["independent_sources"] == 0 for c in out.values())


def test_counts_each_retrieved_record(monkeypatch):
    label = dict(EMPTY_LABEL, nonclinical_toxicology="13 NONCLINICAL TOXICOLOGY ...")
    _patch(monkeypatch, reactions=[{"term": "NAUSEA", "count": 10}, {"term": "VOMITING", "count": 5}],
           applications=[{"application_number": "NDA209637", "sponsor": "NOVO", "products": []}], label=label)
    out = _run("Ozempic")
    assert out["safety_efficacy"]["independent_sources"] == 3    # 2 FAERS reactions + label section
    assert out["precedent_market"]["independent_sources"] == 2   # 1 Drugs@FDA application + label section
    # The count matches the record items shown in the UI (everything after the 3-lens text).
    for c in out.values():
        assert c["independent_sources"] == len(c["evidence"]) - 1


def test_investigational_drug_critic_retrieves_its_own_trials(monkeypatch):
    # An investigational compound is absent from openFDA; ClinicalTrials.gov is the only record.
    # The critic must query it itself, show the trials as sources, and give them to the LLM.
    trials = [{"nct_id": "NCT03874897", "title": "CT041 in gastric cancer", "status": "COMPLETED",
               "phase": "PHASE1", "url": "https://clinicaltrials.gov/study/NCT03874897"},
              {"nct_id": "NCT04581473", "title": "CT041 phase 1b/2", "status": "RECRUITING",
               "phase": "PHASE1, PHASE2", "url": "https://clinicaltrials.gov/study/NCT04581473"}]
    _patch(monkeypatch, reactions=[], applications=[], label=EMPTY_LABEL, trials=trials)
    prompts = []
    monkeypatch.setattr(critic_mod, "call_claude",
                        lambda system, user, **k: prompts.append(user) or {"text": "VERDICT: supports"})
    out = _run("CT041")
    for c in out.values():
        assert c["independent_sources"] == 2
        assert [e["source"] for e in c["evidence"][1:]] == ["ClinicalTrials.gov (API v2)"] * 2
    assert all("NCT03874897" in p for p in prompts)
