# Work log

Open items first, then what has shipped. Newest entries on top.

## To do

- [ ] **Critic verdict is not stable between runs.** The verdict (supports / contradicts / silent) comes from a single LLM call. The same drug can flip between runs: Ozempic's safety claim came back "silent" in one 2026-12-21 recording and "contradicts" in the next. Computed confidence is deterministic *given* the verdict, so it inherits the flip (0.62 vs higher). Next step: measure the flip rate on the eval dataset (`scripts/eval_weave.py`, several runs per drug). Then pick a fix:
  - majority vote of 3 critic calls
  - temperature 0
  - cache per (drug, claim)
- [ ] **Confidence saturates at 1.0.** Ozempic's precedent claim and CT041 (after #19) both score 1.0, so the scale can't tell strong evidence from very strong. Consider diminishing returns or a lower cap. `tests/test_confidence.py` is the spec: update it first.
- [ ] **Critic says "supports" with zero sources.** Seen live for Zorblaxin, a made-up name. Since #18 this no longer adds confidence, but the UI still shows a green "supports". Options:
  - force "silent" when `independent_sources == 0`
  - label it "supports (no independent evidence)"
- [ ] **Re-record `docs/media/fda-demo.gif`.** It was recorded before #19, so the critic panel doesn't show ClinicalTrials.gov sources.
- [ ] *(Optional simplification)* The `fda-validator` W&B project is now **Public** (2026-12-22). W&B Inference only refuses **Open** projects, so `WANDB_INFERENCE_PROJECT` could point back at the main project. Leave it unless you want one project.

## Operational notes

- **Streamlit Community Cloud keeps imported `src/` modules after a git update.** After merging anything that touches `src/`, reboot the app from the Streamlit dashboard, then run one live query to confirm. This was needed after #17 and again after #18.
- **Upstream model churn breaks the demo silently.** Run one live end-to-end query before recording demos or sharing the link. W&B retired DeepSeek-V3.1 without notice.

## Done

### 2026-12-22: live demo repaired, confidence fixed, README GIFs

- **#14** `fix:` W&B Inference refuses Open projects (403), so inference is billed to a separate project via `WANDB_INFERENCE_PROJECT`.
- **#15** `fix:` Drugs@FDA matched by `products.brand_name` too, since some records lack the `openfda` block.
- **#16** `docs:` Weave trace screenshot, plus corrected Open-vs-Public wording.
- **#17** `fix:` W&B retired DeepSeek-V3.1 (404), so the app moved to `deepseek-ai/DeepSeek-V4.1-Flash`.
  - `max_tokens` raised from 1500 to 4000, because it's a reasoning model and empty critic replies were being cut off.
  - Added a `WANDB_INFERENCE_MODEL` override.
- **#18** `fix:` A made-up drug scored 0.73 "high". Two fixes:
  - No retrieved records (openFDA or ClinicalTrials.gov) now costs 0.15, and evidence items earn nothing.
  - A critic "supports" only earns credit when it has `independent_sources > 0`.

  Added `tests/` (pytest, `requirements-dev.txt`) and an eval check that unknown names come out low. Verified live after reboot: Zorblaxin scores 0.35 low.
- **#19** `feat:` The critic queries ClinicalTrials.gov itself. Investigational compounds now get independent evidence: CT041 went from 0 to 5 critic sources.
- **#20** `docs:` README demo GIFs (Ozempic run, plus a made-up drug), and a wake-up note on the live link.
- W&B `fda-validator` project switched from Open to Public, so outsiders can view traces but can't write to them.
