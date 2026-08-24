"""
Part 11: N=6000/1600 chunked Gauss-Seidel, full 60 epochs -- the full real
Tox21 dataset (scan_limit=8000 covers all 7831 rows; Part 10 found 7678
RDKit-usable after NaN/inf drop, so 6000+1600=7600 fits with margin).
Continuing "по наростаючій" after Part 10 (N=4000/1000, completed:
train_bce=0.234793, holdout_bce=0.260562, 84.7 min) -- the overfit gap
(holdout vs. trivial baseline) has shrunk at every step so far (Part 8
N=1000: ~14.5% worse than baseline -> Part 9 N=2000: ~4.4% worse -> Part 10
N=4000: ~1.4% worse). This run tests whether the gap closes fully or even
crosses over on the full dataset. Same tested method (chunk=128,
l2_lambda=0.05, lr=0.05) and the same verified power-throttling workaround
as Parts 8-10.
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
          f"(scan_limit={scan_limit}, full dataset)...", flush=True)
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

    print(f"[INFO] Starting run_readout_head_training_gs(epochs={epochs}, lr={lr}, "
          f"l2_lambda={l2_lambda}, chunk={chunk_size})", flush=True)
    t1 = time.time()
    history, w_q, w_k, w_v, w_out, b_out = aqua_nano_lorentz.run_readout_head_training_gs(
        epochs, lr, train_inp, train_tgt, train_msk, seq_len, l2_lambda, chunk_size,
    )
    elapsed = time.time() - t1
    print(f"[INFO] Training finished in {elapsed:.1f}s ({elapsed/60:.1f} min)", flush=True)

    train_bce = aqua_nano_lorentz.evaluate_holdout_v2(
        w_q, w_k, w_v, w_out, b_out, train_inp, train_tgt, train_msk, seq_len,
    )
    holdout_bce = aqua_nano_lorentz.evaluate_holdout_v2(
        w_q, w_k, w_v, w_out, b_out, hold_inp, hold_tgt, hold_msk, seq_len,
    )
    print(f"[RESULT] train_bce={train_bce:.6f} holdout_bce={holdout_bce:.6f}", flush=True)

    out = {
        "config": {
            "epochs": epochs, "lr": lr, "l2_lambda": l2_lambda,
            "chunk_size": chunk_size, "n_train": n_train, "n_hold": n_hold,
            "method": "gauss_seidel_chunked",
        },
        "elapsed_seconds": elapsed,
        "power_throttling_disabled": ok,
        "history": [
            {"epoch": e, "bce": bce, "total": total, "lr": lr_e}
            for (e, bce, total, lr_e) in history
        ],
        "final_train_bce": train_bce,
        "final_holdout_bce": holdout_bce,
    }
    out_path = Path(__file__).parent / "part11_gs_full_result.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[INFO] Result written to {out_path}", flush=True)


if __name__ == "__main__":
    main()
