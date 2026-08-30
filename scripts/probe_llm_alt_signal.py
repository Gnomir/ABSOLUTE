"""K-185 (29.08.2026): multi-LLM (Claude/Gemini/GPT/Grok) alt-signal probe
on the SAME 32 far-miss compounds K-183/K-184 already measured -- partner's
idea after K-184's negative ensemble result: try a signal of a genuinely
different TYPE (qualitative pharmacological judgment via LLM reasoning),
not another Tanimoto-fingerprint variant, since K-184 closed out that line.

Reuses, does not reimplement: fetch_reference_smiles/_TEST_TARGETS (K-183),
build_actives_index/build_recall_index (K-167/K-177), api.utils.llm_providers
get_provider() (BYOK Lab Assistant, sessions 230-231, now also serving this
research probe -- "grok" preset added to that module for this script, see
its own note there).

DEMO MODE (this run, 29.08.2026): partner has no API keys on hand yet.
Every provider without its env var set (ANTHROPIC_API_KEY / GEMINI_API_KEY /
OPENAI_API_KEY / XAI_API_KEY) runs against a local MockClient instead of a
real network call -- same get_provider()/complete() code path, same prompt
construction and response parsing, zero cost, zero real judgment. This
demonstrates the harness end-to-end; it is NOT an empirical result and
MUST NOT be logged into audit/findings/K.md as a completed probe (Principle 1,
docs/WORK_DISCIPLINE.md -- source of truth is a real external call, never a
mock). Re-run with real keys in .env for the actual K-185 finding.
"""
import json
import os
import re
import sys

from dotenv import load_dotenv
load_dotenv()  # explicit -- do not rely on a transitive import happening to call this first
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from api.utils.llm_providers import get_provider, EmptyProviderResponse  # noqa: E402
from probe_pharmacophore_alt_signal import fetch_reference_smiles, _TEST_TARGETS  # noqa: E402
from diagnose_stage2_precognition_loss import build_actives_index  # noqa: E402

BASE = Path(__file__).resolve().parent.parent / "experiments" / "prefilter_recall"

# provider name -> (env var holding the real key, default model)
_PROVIDERS = {
    "anthropic":  ("ANTHROPIC_API_KEY", "claude-sonnet-5"),
    "gemini":     ("GEMINI_API_KEY", "gemini-2.5-pro"),
    "openai":     ("OPENAI_API_KEY", "gpt-5"),
    "grok":       ("XAI_API_KEY", "grok-4"),
    # OpenRouter -- single OpenAI-shaped proxy to 300+ upstream models,
    # already a preset in api/utils/llm_providers.py (INT-style reuse, not a
    # 5th bespoke adapter). K-185 (29.08.2026): partner asked specifically
    # for OpenRouter's best FREE model -- picked by weekly-usage ranking on
    # openrouter.ai/models?order=top-weekly&max_price=0 (highest token
    # volume of any $0/M-token model at the time: 5.92T tokens/week, 1M
    # context, 55B active/550B total MoE). $0 credit-limit cap set on the
    # key itself at creation, independent of this being a free-tier model.
    "openrouter": ("OPENROUTER_API_KEY", "nvidia/nemotron-3-ultra-550b-a55b:free"),
}

_N_REF_EXAMPLES = 6  # keep the prompt small -- calibration examples, not a full dump
_SCORE_RE = re.compile(r"SCORE:\s*(\d{1,3})")


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


class MockClient:
    """Stands in for a real provider SDK client when no API key is set.
    Deterministic (seeded by compound name), clearly not a real judgment --
    every score is tagged demo_mode=True downstream so it can never be
    mistaken for the real thing in the output JSON."""

    def __init__(self, provider_name: str):
        self.provider_name = provider_name

    def _score(self, prompt: str) -> int:
        # Deterministic pseudo-score from the prompt text so repeated runs
        # are stable -- NOT a chemistry judgment of any kind.
        h = sum(ord(c) for c in prompt)
        return 10 + (h % 71)  # 10-80 range, avoids suspicious round numbers

    # -- Anthropic-shaped mock --
    def messages_create(self, **kwargs):
        prompt = kwargs.get("messages", [{}])[-1].get("content", "")
        score = self._score(str(prompt))
        return _FakeAnthropicResponse(score)

    # -- OpenAI-shaped mock --
    def chat_completions_create(self, **kwargs):
        prompt = json.dumps(kwargs.get("messages", []))
        score = self._score(prompt)
        return _FakeOpenAIResponse(score)


class _FakeAnthropicResponse:
    def __init__(self, score: int):
        self.content = [_Block(f"[DEMO MODE -- mocked, not a real judgment]\nSCORE: {score}")]
        self.stop_reason = "end_turn"


class _Block:
    def __init__(self, text: str):
        self.type = "text"
        self.text = text


class _FakeOpenAIResponse:
    def __init__(self, score: int):
        msg = type("M", (), {"content": f"[DEMO MODE -- mocked, not a real judgment]\nSCORE: {score}",
                              "tool_calls": None})()
        choice = type("C", (), {"message": msg, "finish_reason": "stop"})()
        self.choices = [choice]
        self.id, self.model = "mock", "mock"


def _make_provider(name: str, model: str):
    """Real provider if the env key is set, else the same get_provider()
    call but with a mock client injected -- identical downstream code path."""
    env_var, default_model = _PROVIDERS[name]
    api_key = os.environ.get(env_var, "").strip()
    if api_key:
        return get_provider(name, api_key=api_key, model=model or default_model), False
    # Demo mode: get_provider requires a client when api_key is empty.
    mock = MockClient(name)
    provider = get_provider(name, api_key="", model=model or default_model, client=mock)
    # Patch the provider's internal client accessor so complete() calls our mock
    # regardless of whether the real SDK is even installed.
    if hasattr(provider, "_get_client"):
        provider._get_client = lambda: mock
    return provider, True


def _judge(provider, provider_name: str, demo: bool, target: str, ref_smiles: list,
           candidate_smiles: str) -> dict:
    examples = ref_smiles[:_N_REF_EXAMPLES]
    prompt = (
        f"You are assisting a pharmacology triage review. Target: {target}.\n"
        f"Known active reference ligands for this target (SMILES):\n"
        + "\n".join(f"  - {s}" for s in examples)
        + f"\n\nCandidate compound (SMILES): {candidate_smiles}\n\n"
        "On a scale of 0-100, how plausible is it that this candidate is also "
        "a genuine active ligand for this target, based on pharmacophoric/"
        "mechanistic reasoning (not just substructure overlap)? "
        "Answer with exactly one line: SCORE: <integer>"
    )
    try:
        if demo:
            # MockClient path -- call it directly, bypassing the real SDK's
            # request shape entirely (this is a harness test, not a live call).
            if provider_name == "anthropic":
                resp = provider._get_client().messages_create(messages=[{"role": "user", "content": prompt}])
                text = resp.content[0].text
            else:
                resp = provider._get_client().chat_completions_create(messages=[{"role": "user", "content": prompt}])
                text = resp.choices[0].message.content
        else:
            resp = provider.complete(messages=[{"role": "user", "content": prompt}])
            text = resp.text
        m = _SCORE_RE.search(text or "")
        score = int(m.group(1)) if m else None
        return {"provider": provider_name, "demo_mode": demo, "score": score, "raw_text": text}
    except EmptyProviderResponse as e:
        return {"provider": provider_name, "demo_mode": demo, "score": None, "error": str(e)}
    except Exception as e:  # noqa: BLE001 -- research probe, log and continue
        return {"provider": provider_name, "demo_mode": demo, "score": None, "error": repr(e)}


def main() -> None:
    actives_idx = build_actives_index()
    morgan_dist = json.loads((BASE / "miss_rank_distribution.json").read_text(encoding="utf-8"))
    far_misses = [m for m in morgan_dist["all_misses"] if m["bucket"].startswith("10x+")]

    providers = {}
    any_real = False
    for name, (env_var, default_model) in _PROVIDERS.items():
        provider, demo = _make_provider(name, default_model)
        providers[name] = (provider, demo)
        any_real = any_real or not demo
        log(f"{name}: {'LIVE (key found)' if not demo else 'DEMO MODE (no ' + env_var + ')'}")

    if not any_real:
        log("!! No API keys found for ANY provider -- this entire run is DEMO MODE. "
            "Results below are mocked and MUST NOT be recorded as a K-185 finding.")

    results = []
    ref_cache = {}
    for row in far_misses:
        target = row["target"]
        chembl_id = _TEST_TARGETS.get(target)
        if chembl_id is None:
            continue
        if target not in ref_cache:
            log(f"Fetching reference ligands for {target} ({chembl_id})...")
            ref_cache[target] = fetch_reference_smiles(chembl_id)
        ref_smiles = ref_cache[target]
        if not ref_smiles:
            continue
        candidate_name = row["compound"]
        candidate_smiles = actives_idx.get(target, {}).get(candidate_name) \
            or actives_idx.get(target, {}).get(candidate_name.upper()) \
            or actives_idx.get(target, {}).get(candidate_name.lower())
        if not candidate_smiles:
            log(f"  {candidate_name}: no SMILES found in actives index -- skipping")
            continue

        row_result = {
            "target": target, "compound": candidate_name,
            "n_sample": row["n_sample"], "morgan_rank": row["rank"],
            "judgments": [],
        }
        for name, (provider, demo) in providers.items():
            j = _judge(provider, name, demo, target, ref_smiles, candidate_smiles)
            row_result["judgments"].append(j)
        results.append(row_result)
        scores = [j["score"] for j in row_result["judgments"] if j["score"] is not None]
        log(f"  {candidate_name} ({target}): scores={scores}")

    out_path = BASE / "llm_alt_signal_probe.json"
    out_path.write_text(json.dumps({
        "note": (
            "K-185 harness: multi-LLM (Claude/Gemini/GPT/Grok) qualitative "
            "plausibility scoring of the K-183/K-184 far-miss compounds. "
            "If demo_mode_run is true, EVERY score below is a deterministic "
            "mock from scripts/probe_llm_alt_signal.py's MockClient, not a "
            "real LLM judgment -- do not treat this file as an empirical "
            "K-185 result until re-run with real API keys."
        ),
        "demo_mode_run": not any_real,
        "providers": {name: {"demo_mode": demo} for name, (_, demo) in providers.items()},
        "n_far_misses_attempted": len(far_misses),
        "n_scored": len(results),
        "rows": results,
    }, indent=2), encoding="utf-8")
    print(f"\n[INFO] Written {out_path}")
    if not any_real:
        print("[INFO] This was a DEMO MODE run (no real API keys). Add "
              "ANTHROPIC_API_KEY / GEMINI_API_KEY / OPENAI_API_KEY / XAI_API_KEY / "
              "OPENROUTER_API_KEY to .env and re-run for the real K-185 probe.")


if __name__ == "__main__":
    main()
