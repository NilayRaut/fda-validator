import weave


def _has_fda_records(fda_data: dict) -> bool:
    # True only if a fetcher actually returned records (openFDA FAERS/recalls/approvals/NDC OR
    # ClinicalTrials.gov trials). Guards against crediting "grounding" for an empty payload — e.g.
    # an unknown drug name — which would otherwise hand out false confidence on no data.
    for value in (fda_data or {}).values():
        if isinstance(value, dict):
            for inner in value.values():
                if isinstance(inner, list) and inner:
                    return True
    return False


@weave.op
def compute_confidence(finding: dict, contradiction: dict) -> tuple[float, str]:
    # COMPUTED from observable signals — reproducible and explainable. Do NOT ask the LLM
    # for a confidence number (FR-5 / NFR-3).
    # Confidence = how well the claim is backed by records the system actually RETRIEVED. Only
    # retrieved records earn credit; signals of doubt (contradiction, LLM failure) always subtract.
    score = 0.5
    # Credit grounding when a real record was actually retrieved (openFDA or ClinicalTrials.gov),
    # regardless of the source label — the records, not the string, are the signal.
    if _has_fda_records(finding.get("fda_data", {})):
        score += 0.15
        # Evidence items count only when records back them: researcher.py always adds the raw
        # payload as the first item, even when it is empty (e.g. an unknown drug name).
        score += min(len(finding.get("evidence", [])), 4) * 0.08
    else:
        # Nothing retrieved: the conclusion is model background, not evidence, so it costs
        # confidence (mirror of the grounding credit) instead of being neutral.
        score -= 0.15
    if "llm unavailable" in str(finding.get("conclusion", "")).lower():
        score -= 0.25
    contradiction = contradiction or {}
    verdict = contradiction.get("verdict", "silent")
    if verdict == "contradicts":
        score -= 0.35
    elif verdict == "supports" and contradiction.get("independent_sources", 0) > 0:
        # "supports" earns credit only when the critic retrieved its own records; without them the
        # verdict is LLM opinion, not independent evidence (REQUIREMENTS acceptance criteria).
        score += 0.15
    score = max(0.0, min(1.0, score))
    return round(score, 2), ("high" if score >= 0.7 else "medium" if score >= 0.4 else "low")
