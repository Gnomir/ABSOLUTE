import sys, time
sys.path.insert(0, '.')
from prepare_tox21_data import prepare_batch
import aqua_nano_lorentz

train_inp, train_tgt, train_msk, n_train, hold_inp, hold_tgt, hold_msk, n_hold = prepare_batch(
    n_train=1000, n_holdout=250, scan_limit=2500)

t0 = time.time()
history, w_q, w_k, w_v, w_out, b_out = aqua_nano_lorentz.run_readout_head_training_reg(
    10, 0.05, train_inp, train_tgt, train_msk, 1, 0.05)
elapsed = time.time() - t0
print(f"CALIBRATION: 10 epochs @ N=1000 took {elapsed:.2f}s -> {elapsed/10:.3f}s/epoch")
