"""
Part 12: seed-variance check on Part 11's headline result.

Part 11 (N=6000/1600, full real Tox21) found holdout_bce=0.239603 beating
the trivial baseline (~0.2564) for the first time in the whole Parts 1-11
series -- but RESULTS.md's own honesty caveat on that section flagged it
as "one run, not averaged over seeds", because `SEED` in src/lib.rs was a
hardcoded `static mut SEED: u32 = 1337` with no way to change it from
Python: every prior run in this series started from byte-identical weight
initialization, so simply re-running Part 11 would have reproduced the
exact same number, not tested anything.

Fixed by adding `set_seed()` (src/lib.rs, live-verified: different seeds
now produce genuinely different w_q and different training trajectories
on a small smoke test before this file existed). This script reruns the
exact same N=6000/1600 full-dataset config from Part 11 -- same data
split (prepare_batch's split is deterministic by CSV row order, not
random, so this isn't re-testing split sensitivity, only weight-init
sensitivity) -- at two more seeds (42, 7), sequentially (not in
parallel -- Part 7's documented real hard-freeze at N>=1200 under too
much concurrent load on this laptop is the reason both here and in
Rayon's own capped thread pool in lib.rs's #[pymodule]).

If holdout beats baseline at both new seeds too: the Part 11 result is
robust to weight initialization, not a lucky draw. If it doesn't: that's
an equally honest, equally important finding, and gets written up the
same way.
"""
import ctypes
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def _disable_power_throttling() -> bool:
    if sys.platform != "win32":
        return False
    try:
        PROCESS_POWER_THROTTLING_EXECUTION_SPEED = 0x1
        ProcessPowerThrottling = 4

        class PROCESS_POWER_THROTTLING_STATE(ctypes.Structure):
            _fields_ = [
                ("Version", ctypes.c_ulong),
                ("ControlMask", ctypes.c_ulong),
                ("StateMask", ctypes.c_ulong),
            ]

        state = PROCESS_POWER_THROTTLING_STATE(
            Version=1,
            ControlMask=PROCESS_POWER_THROTTLING_EXECUTION_SPEED,
            StateMask=0,
        )
        kernel32 = ctypes.windll.kernel32
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        kernel32.SetProcessInformation.restype = ctypes.c_int
        kernel32.SetProcessInformation.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong,
        ]
        h_process = kernel32.GetCurrentProcess()
        ok = kernel32.SetProcessInformation(
            h_process, ProcessPowerThrottling,
            ctypes.byref(state), ctypes.sizeof(state),
        )
        return bool(ok)
    except Exception as exc:
        print(f"[WARN] SetProcessInformation failed: {exc}", flush=True)
        return False


def main() -> None:
    ok = _disable_power_throttling()
    print(f"[INFO] Power throttling disabled: {ok}", flush=True)

    from prepare_tox21_data import prepare_batch
    import aqua_nano_lorentz

    n_train_target = 6000
    n_holdout_target = 1600
    scan_limit = 8000

    print(f"[INFO] Preparing N={n_train_target}/{n_holdout_target} Tox21 batch "
          f"(scan_limit={scan_limit}, same split as Part 11)...", flush=True)
    t0 = time.time()
    train_inp, train_tgt, train_msk, n_train, hold_inp, hold_tgt, hold_msk, n_hold = (
        prepare_batch(n_train=n_train_target, n_holdout=n_holdout_target, scan_limit=scan_limit)
    )
    print(f"[INFO] Data ready in {time.time()-t0:.1f}s: n_train={n_train}, n_hold={n_hold}", flush=True)

    epochs = 60
    lr = 0.05
    l2_lambda = 0.05
    chunk_size = 128
    seq_len = 1

    seeds = [42, 7]
    results = {}
    out_path = Path(__file__).parent / "part12_seed_variance_result.json"

    for seed in seeds:
        aqua_nano_lorentz.set_seed(seed)
        print(f"[INFO] === seed={seed} === Starting run_readout_head_training_gs("
              f"epochs={epochs}, lr={lr}, l2_lambda={l2_lambda}, chunk={chunk_size})", flush=True)
        t1 = time.time()
        history, w_q, w_k, w_v, w_out, b_out = aqua_nano_lorentz.run_readout_head_training_gs(
            epochs, lr, train_inp, train_tgt, train_msk, seq_len, l2_lambda, chunk_size,
        )
        elapsed = time.time() - t1
        print(f"[INFO] seed={seed} training finished in {elapsed:.1f}s ({elapsed/60:.1f} min)", flush=True)

        train_bce = aqua_nano_lorentz.evaluate_holdout_v2(
            w_q, w_k, w_v, w_out, b_out, train_inp, train_tgt, train_msk, seq_len,
        )
        holdout_bce = aqua_nano_lorentz.evaluate_holdout_v2(
            w_q, w_k, w_v, w_out, b_out, hold_inp, hold_tgt, hold_msk, seq_len,
        )
        print(f"[RESULT] seed={seed} train_bce={train_bce:.6f} holdout_bce={holdout_bce:.6f}", flush=True)

        results[str(seed)] = {
            "elapsed_seconds": elapsed,
            "final_train_bce": train_bce,
            "final_holdout_bce": holdout_bce,
            "history": [
                {"epoch": e, "bce": bce, "total": total, "lr": lr_e}
                for (e, bce, total, lr_e) in history
            ],
        }
        # Write after each seed, not just at the end -- so a partial run
        # (crash, forced reboot, Part 7's documented precedent) still
        # leaves whatever seeds finished on disk instead of losing all
        # progress for the whole script.
        out_path.write_text(json.dumps({
            "config": {
                "epochs": epochs, "lr": lr, "l2_lambda": l2_lambda,
                "chunk_size": chunk_size, "n_train": n_train, "n_hold": n_hold,
                "method": "gauss_seidel_chunked", "seeds": seeds,
                "part11_reference_seed": 1337,
            },
            "power_throttling_disabled": ok,
            "results_by_seed": results,
        }, indent=2), encoding="utf-8")
        print(f"[INFO] Partial result written to {out_path}", flush=True)

    print("[INFO] All seeds complete.", flush=True)


if __name__ == "__main__":
    main()
