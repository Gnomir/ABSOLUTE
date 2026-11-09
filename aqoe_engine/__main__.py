# -*- coding: utf-8 -*-
"""
python -m aqoe_engine — the thin LogScalar Core™ closed-loop CLI.

This closes the last documented gap (TECHNICAL_SPECIFICATION §8.1): a single
reproducible command that runs the whole Zero-Trust closed loop end to end and
emits an auditable trail. It is a *thin* façade — it adds NO new math, no
networking, no storage engine. Every number is produced by the same control
plane the library exposes (imported from the package root, see __init__.py):

    blueprint.json  ->  assert_executable  ->  run_closed_loop[_tensor]
                      (preflight gate -> governor re-tune -> frozen golden
                       compute -> AccuracyPassport -> hash-chained Ledger)
                  ->  ledger.jsonl  ->  verify_ledger_against_kernel

Two subcommands
---------------
  run    <blueprint.json> [--ledger-out PATH] [--tensor] [--target T]
                           [--preflight-iterations N] [--json]
        Execute the loop for one Blueprint. Exits 0 on a verified run, 2 when
        the loop BLOCKED execution (unsafe preflight / out of Golden Zone /
        bad manifest), 3 when the run produced passports that do NOT attest
        against the frozen kernel.

  attest <ledger.jsonl> [--json]
        Reload a persisted ledger (verifies the hash chain) and independently
        re-derives every recorded passport against the frozen kernel. Exits 0
        when intact *and* truthful, 3 otherwise.

  profile [--json]
        Report this machine's deployment profile (host, SIMD tier, cache line,
        io_uring, engine availability, measured throughput) straight from
        hardware.profile_hardware. Every field carries its own provenance
        (measured / detected / assumed_default / not_detected) — nothing is
        fabricated. Informational; always exits 0. Closes TECHNICAL_SPECIFICATION
        §8.6 (no standalone hardware profiler).

Honesty: "attest" proves the recorded probabilities match the kernel and the
chain was not edited. It does NOT certify that the chosen weights were the
right ones in the real world (that is provenance/Article 13), nor any external
legal registry status. Exit codes and stderr messages state the real reason.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Optional

from .attestation import verify_ledger_against_kernel
from .blueprint import (
    BlueprintError,
    assert_executable,
    compute_reproducibility_hash,
    load_manifest,
)
from .challenge import (
    ChallengeError,
    answer_challenge as _answer_cmd,
    check_friction,
    close_challenge as _close_cmd,
    open_challenge as _open_cmd,
)
from .decision_store import get_default_store
from .governor import run_closed_loop, run_closed_loop_tensor
from .hardware import profile_hardware
from .ledger import Ledger

EXIT_OK = 0
EXIT_BLOCKED = 2
EXIT_ATTEST_FAILED = 3
EXIT_FRICTION_BLOCKED = 4


def _print_human(title: str, lines: list) -> None:
    print(f"== {title} ==")
    for line in lines:
        print(f"  {line}")


def _cmd_run(args: argparse.Namespace) -> int:
    try:
        manifest = load_manifest(path=args.blueprint)
        assert_executable(manifest)  # structural + Golden-Zone circuit breaker
    except (BlueprintError, OSError, ValueError) as exc:
        print(f"error: invalid blueprint: {exc}", file=sys.stderr)
        return EXIT_BLOCKED

    repro = compute_reproducibility_hash(manifest)
    ledger = Ledger()

    if args.tensor:
        result = run_closed_loop_tensor(
            manifest,
            ledger=ledger,
            target=args.target,
            preflight_iterations=args.preflight_iterations,
        )
        report = result.report()
        detail = {
            "combined_probability": (
                result.tensor.combined_probability if result.tensor else None
            ),
            "block_count": result.tensor.block_count if result.tensor else None,
            "guaranteed_golden_zone": (
                result.tensor.guaranteed_golden_zone if result.tensor else None
            ),
        }
    else:
        result = run_closed_loop(
            manifest,
            ledger=ledger,
            target=args.target,
            preflight_iterations=args.preflight_iterations,
        )
        report = result.report()
        detail = {
            "probability": (
                result.orchestration.amplitude.probability
                if result.orchestration else None
            ),
        }

    if args.ledger_out:
        ledger.save(args.ledger_out)

    attestation = verify_ledger_against_kernel(ledger)

    if args.json:
        payload = {
            "reproducibility_hash": repro,
            "ran": result.ran,
            "governor": report["governor"],
            "preflight": report["preflight"],
            "detail": detail,
            "ledger_blocks": len(ledger),
            "ledger_out": args.ledger_out,
            "attestation": attestation.as_dict(),
        }
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        _print_human("blueprint", [f"path={args.blueprint}", f"reproducibility_hash={repro}"])
        _print_human("closed loop", [
            f"ran={result.ran}",
            f"blocked={report['governor']['blocked']}",
            f"n_eff={report['governor']['n_eff']}",
            f"reason={report['governor']['reason']}",
            *[f"{k}={v}" for k, v in detail.items()],
        ])
        _print_human("ledger", [
            f"blocks={len(ledger)}",
            f"chain_intact={attestation.chain_intact}",
            f"saved={args.ledger_out or '(not written; --ledger-out)'}",
        ])
        _print_human("attestation", [
            f"ok={attestation.ok}",
            f"passports={attestation.verified_count}/{attestation.passport_count}",
            *[f"FAIL: {f}" for f in attestation.failures],
        ])

    if not result.ran:
        print("blocked: closed loop did not execute (see governor reason)", file=sys.stderr)
        return EXIT_BLOCKED
    if not attestation.ok:
        print("attestation FAILED: recorded passports do not match the kernel", file=sys.stderr)
        return EXIT_ATTEST_FAILED
    return EXIT_OK


def _cmd_attest(args: argparse.Namespace) -> int:
    try:
        ledger = Ledger.load(args.ledger)  # raises ValueError on a broken chain
    except (OSError, ValueError, KeyError) as exc:
        print(f"error: cannot load ledger: {exc}", file=sys.stderr)
        return EXIT_ATTEST_FAILED

    report = verify_ledger_against_kernel(ledger)
    if args.json:
        print(json.dumps(report.as_dict(), indent=2, sort_keys=True))
    else:
        _print_human("attestation", [
            f"ledger={args.ledger}",
            f"chain_intact={report.chain_intact}",
            f"ok={report.ok}",
            f"passports={report.verified_count}/{report.passport_count}",
            *[f"FAIL: {f}" for f in report.failures],
        ])
    return EXIT_OK if report.ok else EXIT_ATTEST_FAILED


def _cmd_profile(args: argparse.Namespace) -> int:
    prof = profile_hardware()
    if args.json:
        print(json.dumps(prof.as_dict(), indent=2, sort_keys=True))
        return EXIT_OK
    d = prof.as_dict()
    _print_human("host", [
        f"system={d['system']} ({d['machine']})",
        f"python={d['python']}",
        f"cpu_count={d['cpu_count']}",
    ])
    _print_human("simd / caches", [
        f"simd_instruction_set={d['simd_instruction_set']}",
        f"vector_isa={d['vector_isa']['value']} ({d['vector_isa']['source']})",
        f"cache_line_bytes={d['cache_line_bytes']['value']} ({d['cache_line_bytes']['source']})",
        f"io_uring={d['io_uring']['value']} ({d['io_uring']['source']}) {d['io_uring'].get('detail', '')}",
    ])
    _print_human("engines", [f"{k}={v}" for k, v in d["engines"].items()])
    t = d["throughput"]
    if t.get("available"):
        _print_human("throughput (measured)", [
            f"single_call_ops_per_core={t.get('single_call_ops_per_core')}",
            f"batched_ops_per_core={t.get('batched_ops_per_core')} @batch={t.get('batch_size')}",
            f"provenance={t.get('provenance')}",
            f"note={t.get('note')}",
        ])
    else:
        _print_human("throughput", [
            f"available=False ({t.get('source')}): {t.get('detail', '')}",
        ])
    return EXIT_OK


def _cmd_challenge(args: argparse.Namespace) -> int:
    """Open a formal challenge against a stored decision."""
    store = get_default_store()
    try:
        cid = _open_cmd(
            store,
            decision_id=args.decision_id,
            opened_by=args.opened_by,
            feature_name=args.feature,
            proposed_value=args.value,
            rationale=args.rationale,
        )
    except ChallengeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_BLOCKED
    # Report counterfactual
    ch = store.get_challenge(cid)
    if args.json:
        print(json.dumps(ch, indent=2, sort_keys=True, default=str))
    else:
        _print_human("challenge opened", [
            f"id={cid}",
            f"decision={args.decision_id}",
            f"feature={args.feature}",
            f"P_original={ch['p_original']:.12f}",
            f"P_proposed={ch['p_proposed']:.12f}",
            f"delta_P={ch['delta_p']:+.12f}",
            f"valid={bool(ch['valid'])}",
            f"friction_status=OPEN — decisions in domain '{ch['domain']}' blocked",
        ])
    return EXIT_OK


def _cmd_challenges(args: argparse.Namespace) -> int:
    """List challenges (filterable by status/domain)."""
    store = get_default_store()
    items = store.list_challenges(status=args.status, domain=args.domain)
    if args.json:
        print(json.dumps(items, indent=2, sort_keys=True, default=str))
    else:
        _print_human(f"challenges ({len(items)})", [
            f"{c['challenge_id']}  {c['status']:8s}  {c['feature_name']:20s}  "
            f"dP={c['delta_p']:+.6f}  opened_by={c['opened_by']}"
            for c in items
        ] or ["(none)"])
    # Report friction status for the domain
    if args.domain:
        friction = check_friction(store, args.domain)
        if friction:
            print(f"\n  FRICTION: {friction['open_count']} open challenge(s) "
                  f"blocking domain '{args.domain}'", file=sys.stderr)
            return EXIT_FRICTION_BLOCKED
    return EXIT_OK


def _cmd_answer(args: argparse.Namespace) -> int:
    """Answer or close a challenge."""
    store = get_default_store()
    try:
        if args.close:
            _close_cmd(store, challenge_id=args.challenge_id)
            action = "closed"
        else:
            _answer_cmd(
                store,
                challenge_id=args.challenge_id,
                answer_from=args.answer_from or "unknown",
                answer_text=args.text or "",
            )
            action = "answered"
    except ChallengeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_BLOCKED
    print(f"challenge {args.challenge_id} {action} successfully")
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m aqoe_engine",
        description="Thin closed-loop CLI: blueprint -> loop -> ledger.jsonl -> attestation.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run the Zero-Trust closed loop for one blueprint")
    run.add_argument("blueprint", help="path to a GeminiConfigurator manifest JSON")
    run.add_argument("--ledger-out", dest="ledger_out", default=None,
                     help="write the hash-chained ledger here (JSON Lines)")
    run.add_argument("--tensor", action="store_true",
                     help="use Hilbert tensor decomposition (wide domains)")
    run.add_argument("--target", type=float, default=1.0, help="Grover target amplitude")
    run.add_argument("--preflight-iterations", dest="preflight_iterations",
                     type=int, default=None, help="override preflight probe iterations")
    run.add_argument("--json", action="store_true", help="machine-readable output")
    run.set_defaults(func=_cmd_run)

    attest = sub.add_parser("attest", help="re-verify a persisted ledger against the kernel")
    attest.add_argument("ledger", help="path to a ledger.jsonl written by `run`")
    attest.add_argument("--json", action="store_true", help="machine-readable output")
    attest.set_defaults(func=_cmd_attest)

    prof = sub.add_parser(
        "profile",
        help="report this machine's honest hardware/SIMD/engine/throughput profile",
    )
    prof.add_argument("--json", action="store_true", help="machine-readable output")
    prof.set_defaults(func=_cmd_profile)

    # ── Challenge protocol (Art.14 human oversight) ─────────────────────
    ch = sub.add_parser(
        "challenge",
        help="open a formal dispute against a stored decision",
    )
    ch.add_argument("--decision-id", dest="decision_id", required=True,
                    help="the decision_id to challenge")
    ch.add_argument("--opened-by", dest="opened_by", required=True,
                    help="identity of the reviewer opening the challenge")
    ch.add_argument("--feature", required=True,
                    help="name of the feature/variable under challenge")
    ch.add_argument("--value", type=float, required=True,
                    help="proposed alternative value for the feature")
    ch.add_argument("--rationale", required=True,
                    help="justification text (>= 32 bytes)")
    ch.add_argument("--json", action="store_true", help="machine-readable output")
    ch.set_defaults(func=_cmd_challenge)

    chs = sub.add_parser(
        "challenges",
        help="list challenges (optionally filtered by status/domain)",
    )
    chs.add_argument("--status", default=None,
                     help="filter: open|answered|closed|escalated")
    chs.add_argument("--domain", default=None, help="filter by domain")
    chs.add_argument("--json", action="store_true", help="machine-readable output")
    chs.set_defaults(func=_cmd_challenges)

    ans = sub.add_parser(
        "answer",
        help="answer or close a challenge",
    )
    ans.add_argument("--challenge-id", dest="challenge_id", required=True,
                     help="the challenge to answer/close")
    ans.add_argument("--from", dest="answer_from", default=None,
                     help="identity of the provenance source answering")
    ans.add_argument("--text", default=None,
                     help="answer text (>= 32 bytes)")
    ans.add_argument("--close", action="store_true",
                     help="close instead of answer")
    ans.set_defaults(func=_cmd_answer)

    return parser


def main(argv: Optional[list] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
