import os, weave, openai

# Backend: W&B Inference (OpenAI-compatible), billed against WANDB_API_KEY — no Anthropic key needed.
# W&B Inference serves open models only (model below is DeepSeek-V4.1-Flash, not Claude) and has NO web-search
# tool, so `use_search`/`max_uses` are accepted for interface compatibility but are NO-OPS and `citations`
# is always empty — grounding is openFDA-only (BUILD_SPEC §10 cut-order). The function name `call_claude`
# and its {"text", "citations"} return contract are unchanged so no lane import breaks.
#
# The client is built LAZILY on first call (not at import) so import order doesn't matter — the entry
# point can `load_dotenv()` before any LLM call happens — and a keyless clone can still import this module.
# W&B retires models without notice (DeepSeek-V3.1 started returning 404 in Dec 2026), so the default can be
# overridden with the WANDB_INFERENCE_MODEL env var / Streamlit secret — no code change needed next time.
MODEL = "deepseek-ai/DeepSeek-V4.1-Flash"
_client = None


def _get_client():
    global _client
    if _client is None:
        _client = openai.OpenAI(base_url="https://api.inference.wandb.ai/v1",
                                api_key=os.environ.get("WANDB_API_KEY"),
                                # W&B refuses inference billed to a project with "Open" visibility (403
                                # "not available for open projects"); the Weave trace project was set to
                                # Open — so bill inference to a separate non-Open project when configured.
                                project=os.environ.get("WANDB_INFERENCE_PROJECT")
                                or os.environ.get("WANDB_PROJECT"))
    return _client


@weave.op
def call_claude(system: str, user: str, use_search: bool = True, max_uses: int = 3) -> dict:
    resp = _get_client().chat.completions.create(model=os.environ.get("WANDB_INFERENCE_MODEL") or MODEL,
                                                 # 4000, not 1500: DeepSeek-V4.1 is a reasoning model and its hidden
                                                 # reasoning counts against this budget (1500 left critic replies empty).
                                                 max_tokens=4000,
                                                 messages=[{"role": "system", "content": system},
                                                           {"role": "user", "content": user}])
    return {"text": resp.choices[0].message.content or "", "citations": []}
