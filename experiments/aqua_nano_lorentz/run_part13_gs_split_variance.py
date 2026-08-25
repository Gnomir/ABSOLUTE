"""
Part 13: split-variance check, complementary to Part 12's seed-variance
check on the same Part 11 headline result (holdout beats baseline).

Part 12 held the train/holdout partition fixed across all 3 weight-init
seeds and found the effect real but seed-dependent (margin ~1.4%-6.6%
better than baseline). RESULTS.md's own honest limit on that section:
"той самий фіксований train/holdout розподіл у всіх трьох прогонах --
не перевіряли чутливість до самого розбиття даних, лише до
ініціалізації ваг." This script is that missing check: same N=6000/1600
full Tox21, same weight-init seed (1337, Part 11's reference seed, held
fixed here on purpose so only the split varies), but the train/holdout
partition itself is now reshuffled via prepare_tox21_data.py's new
split_seed parameter (live-verified before this run: different
split_seed -> genuinely different holdout composition, reproducible).

Two split seeds (11, 22), sequential -- same reasoning as Part 12 for
not running in parallel (Part 7's documented real hard-freeze at
N>=1200 under concurrent load on this laptop).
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
    epochs = 60
    lr = 0.05
    l2_lambda = 0.05
    chunk_size = 128
    seq_len = 1
    weight_init_seed = 1337  # held fixed -- Part 12 already covers this axis

    split_seeds = [11, 22]
    results = {}
    out_path = Path(__file__).parent / "part13_split_variance_result.json"

    for split_seed in split_seeds:
        print(f"[INFO] === split_seed={split_seed} === Preparing N={n_train_target}/"
              f"{n_holdout_target} Tox21 batch (scan_limit={scan_limit})...", flush=True)
        t0 = time.time()
        train_inp, train_tgt, train_msk, n_train, hold_inp, hold_tgt, hold_msk, n_hold = (
            prepare_batch(n_train=n_train_target, n_holdout=n_holdout_target,
                          scan_limit=scan_limit, split_seed=split_seed)
        )
        print(f"[INFO] Data ready in {time.time()-t0:.1f}s: n_train={n_train}, n_hold={n_hold}",
              flush=True)

        aqua_nano_lorentz.set_seed(weight_init_seed)
        print(f"[INFO] split_seed={split_seed} Starting run_readout_head_training_gs("
              f"epochs={epochs}, lr={lr}, l2_lambda={l2_lambda}, chunk={chunk_size})", flush=True)
        t1 = time.time()
        history, w_q, w_k, w_v, w_out, b_out = aqua_nano_lorentz.run_readout_head_training_gs(
            epochs, lr, train_inp, train_tgt, train_msk, seq_len, l2_lambda, chunk_size,
        )
        elapsed = time.time() - t1
        print(f"[INFO] split_seed={split_seed} training finished in {elapsed:.1f}s "
              f"({elapsed/60:.1f} min)", flush=True)

        train_bce = aqua_nano_lorentz.evaluate_holdout_v2(
            w_q, w_k, w_v, w_out, b_out, train_inp, train_tgt, train_msk, seq_len,
        )
        holdout_bce = aqua_nano_lorentz.evaluate_holdout_v2(
            w_q, w_k, w_v, w_out, b_out, hold_inp, hold_tgt, hold_msk, seq_len,
        )
        print(f"[RESULT] split_seed={split_seed} train_bce={train_bce:.6f} "
              f"holdout_bce={holdout_bce:.6f}", flush=True)

        results[str(split_seed)] = {
            "elapsed_seconds": elapsed,
            "final_train_bce": train_bce,
            "final_holdout_bce": holdout_bce,
            "history": [
                {"epoch": e, "bce": bce, "total": total, "lr": lr_e}
                for (e, bce, total, lr_e) in history
            ],
        }
        out_path.write_text(json.dumps({
            "config": {
                "epochs": epochs, "lr": lr, "l2_lambda": l2_lambda,
                "chunk_size": chunk_size, "n_train": n_train, "n_hold": n_hold,
                "method": "gauss_seidel_chunked", "split_seeds": split_seeds,
                "weight_init_seed": weight_init_seed,
                "part11_reference_split": "deterministic (no shuffle)",
            },
            "power_throttling_disabled": ok,
            "results_by_split_seed": results,
        }, indent=2), encoding="utf-8")
        print(f"[INFO] Partial result written to {out_path}", flush=True)

    print("[INFO] All split seeds complete.", flush=True)


if __name__ == "__main__":
    main()
