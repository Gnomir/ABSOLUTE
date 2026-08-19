import sys, time, json
sys.path.insert(0, '.')
from prepare_tox21_data import prepare_batch
import aqua_nano_lorentz

N_TRAIN = 1000
N_HOLDOUT = 250
SCAN_LIMIT = 2500
EPOCHS = 120
LR = 0.05
L2_LAMBDA = 0.05

print(f"[PART6] N_TRAIN={N_TRAIN} N_HOLDOUT={N_HOLDOUT} EPOCHS={EPOCHS} LR={LR} L2={L2_LAMBDA}", flush=True)

train_inp, train_tgt, train_msk, n_train, hold_inp, hold_tgt, hold_msk, n_hold = prepare_batch(
    n_train=N_TRAIN, n_holdout=N_HOLDOUT, scan_limit=SCAN_LIMIT)

t0 = time.time()
history, w_q, w_k, w_v, w_out, b_out = aqua_nano_lorentz.run_readout_head_training_reg(
    EPOCHS, LR, train_inp, train_tgt, train_msk, 1, L2_LAMBDA)
elapsed = time.time() - t0

train_bce = aqua_nano_lorentz.evaluate_holdout_v2(w_q, w_k, w_v, w_out, b_out, train_inp, train_tgt, train_msk, 1)
holdout_bce = aqua_nano_lorentz.evaluate_holdout_v2(w_q, w_k, w_v, w_out, b_out, hold_inp, hold_tgt, hold_msk, 1)

# real positive rate baseline (const p = observed train positive rate)
n_pos = sum(1 for i in range(0, len(train_tgt)) if train_msk[i] > 0 and train_tgt[i] == 1.0)
n_labeled = sum(1 for i in range(0, len(train_tgt)) if train_msk[i] > 0)
p_base = n_pos / n_labeled

result = {
    "n_train": N_TRAIN, "n_holdout": N_HOLDOUT, "scan_limit": SCAN_LIMIT,
    "epochs": EPOCHS, "lr": LR, "l2_lambda": L2_LAMBDA,
    "elapsed_sec": elapsed,
    "history": history,
    "train_bce": train_bce, "holdout_bce": holdout_bce,
    "baseline_p": p_base,
}
with open("part6_result.json", "w", encoding="utf-8") as f:
    json.dump(result, f, indent=2)

print(f"[PART6] Done in {elapsed:.1f}s ({elapsed/60:.1f} min)", flush=True)
print(f"[PART6] train_bce={train_bce:.4f} holdout_bce={holdout_bce:.4f} baseline_p={p_base:.4f}", flush=True)
print("[PART6] Saved to part6_result.json", flush=True)
