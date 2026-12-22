"""The critic reports how many independent records it retrieved, as a structured count that the
confidence engine uses to decide whether a "supports" verdict is backed by evidence."""
import src.agents.critic as critic_mod

EMPTY_LABEL = {"nonclinical_toxicology": "", "clinical_pharmacology": "", "clinical_studies": "", "warnings": ""}


def _patch(monkeypatch, *, reactions, applications, label):
    monkeypatch.setattr(critic_mod, "drug_label", lambda drug: label)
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
