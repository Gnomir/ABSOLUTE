"""
Part 8 resume: N=1000 chunked Gauss-Seidel, full 60 epochs.

Reproduces the exact reproduction snippet from RESULTS.md's "Part 8" section
(prepare_batch(n_train=1000, n_holdout=250, scan_limit=2500) ->
run_readout_head_training_gs(60, 0.05, ..., l2_lambda=0.05, chunk=128)),
plus the SetProcessInformation power-throttling disable that RESULTS.md's
3rd attempt used (Part 8, "Чому немає повного результату N=1000", attempt 3)
-- the only one of the three that got further than the previous two.

Never checkpoints mid-run (matches the underlying Rust function, which has
no incremental save -- same as all 3 prior attempts). Writes a full JSON
result (history + final train/holdout BCE) only on successful completion.
"""
import ctypes
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def _disable_power_throttling() -> bool:
    """Windows-only: PROCESS_POWER_THROTTLING_EXECUTION_SPEED off for this
    process. Best-effort -- RESULTS.md's own finding is this only partially
    mitigates the throttling, not a full fix."""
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
            StateMask=0,  # 0 = disable throttling for this mechanism
        )
        kernel32 = ctypes.windll.kernel32
        # Explicit argtypes/restype are required here: GetCurrentProcess's
        # pseudo-handle is 0xFFFFFFFFFFFFFFFF on x64, and ctypes' default
        # c_int restype/argtypes silently truncate it to 32 bits, which
        # makes SetProcessInformation fail (confirmed live -- omitting these
        # two lines returns ok=False every time on this machine; adding them
        # returns ok=True).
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

    print("[INFO] Preparing N=1000/250 Tox21 batch (scan_limit=2500)...", flush=True)
    t0 = time.time()
    train_inp, train_tgt, train_msk, n_train, hold_inp, hold_tgt, hold_msk, n_hold = (
        prepare_batch(n_train=1000, n_holdout=250, scan_limit=2500)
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
    out_path = Path(__file__).parent / "part8_gs_n1000_result.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[INFO] Result written to {out_path}", flush=True)


if __name__ == "__main__":
    main()
