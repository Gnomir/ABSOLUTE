# -*- coding: utf-8 -*-
"""
Real 20-epoch experiment: plateau-triggered N-Annealing curriculum vs a
fixed-N control, on NanoAQUAModel + AQUALongContextTrainer + Tiny Shakespeare.

Partner's proposal (2026-08-04, explicitly framed as a hypothesis to test,
not an established method): train quietly, detect a real validation-loss
breakthrough, let the model consolidate for a few epochs, then discretely
grow the model's attention resolution ("add 1 qubit") and watch whether it
keeps progressing; if growth stalls, grow again. Reward hypothesis under
test (also explicit, not assumed): if this works, expanding the space could
let the model learn "30x better" than a fixed-capacity run. This script
measures the real numbers -- it does not assume the hypothesis holds.

Critical numeric grounding (found and fixed 2026-08-04, NOT guessed):
core/grover_attention.py::_compute_theta(n) decays like 2^(-n/2), not
pi/(4*sqrt(n)) -- at the model's old default n_qubits=64, theta is already
~2.3e-10 and cos^2(2*eps*theta) is >0.9999 for every realistic epsilon, so
the attention mechanism stops discriminating between tokens at all. An
empirical sweep (see core/nano_aqua_model.py's n_qubits docstring and
tests/unit/test_n_qubits_curriculum_hooks.py) confirmed the real,
non-degenerate operating range is roughly n_qubits in [1, 10-12]. Both
sessions below start at n_qubits=1 for exactly this reason.

Usage:
    python scripts/train_aqua_plateau_curriculum.py [--quick]

--quick runs a tiny smoke config (2 epochs, few steps) to calibrate real
wall-clock time before committing to the full 20-epoch x2 run.
"""
import argparse
import importlib.util
import json
import math
import sys
import time
from pathlib import Path

import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader, Dataset

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.nano_aqua_model import NanoAQUAModel  # noqa: E402
from core.plateau_n_annealing_curriculum import (  # noqa: E402
    PlateauTriggeredCurriculum, AdaptivePullScheduler,
)


def _load_aqua_long_context_trainer():
    """
    Load AQUALongContextTrainer/AQUATrainerConfig directly from the
    ABSOLUTE_COLAB copy by file path, WITHOUT touching sys.modules['core.*']
    -- avoids the exact root-vs-ABSOLUTE_COLAB `core` package shadowing
    conflict documented in tests/unit/conftest.py (found 2026-07-30). Safe
    here because aqua_lm_trainer.py's own imports are stdlib+torch only (no
    cross-package imports), confirmed by reading the file in full.
    """
    path = ROOT / "ABSOLUTE_COLAB" / "core" / "aqua_lm_trainer.py"
    spec = importlib.util.spec_from_file_location("aqua_lm_trainer_colab", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.AQUALongContextTrainer, mod.AQUATrainerConfig


AQUALongContextTrainer, AQUATrainerConfig = _load_aqua_long_context_trainer()

DATA_PATH = ROOT / "ABSOLUTE_COLAB" / "data" / "tinyshakespeare.txt"
RESULTS_DIR = ROOT / "aqua_plateau_curriculum_results"


class CharTokenizer:
    """Same pattern as ABSOLUTE_COLAB/benchmarks/nlp_aqua_benchmark.py's
    CharTokenizer, for consistency with the existing real corpus pipeline."""

    def __init__(self):
        self.char2idx = {}
        self.idx2char = {}
        self.vocab_size = 0

    def build_vocab(self, text: str) -> None:
        chars = sorted(set(text))
        self.char2idx = {ch: i for i, ch in enumerate(chars)}
        self.idx2char = {i: ch for i, ch in enumerate(chars)}
        self.vocab_size = len(chars)

    def encode(self, text: str) -> list:
        return [self.char2idx[c] for c in text if c in self.char2idx]


class TextChunkDataset(Dataset):
    def __init__(self, data: torch.Tensor, seq_len: int):
        self.data = data
        self.seq_len = seq_len

    def __len__(self):
        return max(0, len(self.data) - self.seq_len)

    def __getitem__(self, idx):
        x = self.data[idx: idx + self.seq_len]
        y = self.data[idx + 1: idx + self.seq_len + 1]
        return x, y


def load_data(seq_len: int, val_fraction: float = 0.1):
    text = DATA_PATH.read_text(encoding="utf-8")
    tok = CharTokenizer()
    tok.build_vocab(text)
    ids = torch.tensor(tok.encode(text), dtype=torch.long)
    split = int(len(ids) * (1.0 - val_fraction))
    train_ids, val_ids = ids[:split], ids[split:]
    train_ds = TextChunkDataset(train_ids, seq_len)
    val_ds = TextChunkDataset(val_ids, seq_len)
    return tok, train_ds, val_ds


@torch.no_grad()
def estimate_val_loss(model, loader: DataLoader, trainer, max_batches: int) -> float:
    model.eval()
    losses = []
    for i, (xb, yb) in enumerate(loader):
        if i >= max_batches:
            break
        logits, _ = model(xb)
        loss = trainer.compute_loss(logits, yb)
        losses.append(loss.item())
    model.train()
    return sum(losses) / len(losses) if losses else float("nan")


def run_session(
    name: str, use_curriculum: bool, seed: int, epochs: int,
    vocab_size: int, train_loader: DataLoader, val_loader: DataLoader,
    steps_per_epoch: int, val_batches: int, lr: float,
    d_model: int = 128, num_layers: int = 4, num_heads: int = 4,
    fixed_n_qubits: int = 4, pull_epochs: int = 2,
) -> dict:
    torch.manual_seed(seed)
    start_n = 1  # empirically-grounded starting point, see module docstring

    model = NanoAQUAModel(vocab_size=vocab_size, d_model=d_model,
                          num_layers=num_layers, num_heads=num_heads,
                          n_qubits=start_n if use_curriculum else fixed_n_qubits)

    config = AQUATrainerConfig(N_init=float(start_n if use_curriculum else fixed_n_qubits),
                               alpha_qalf=0.0, lambda_N=0.0)
    trainer = AQUALongContextTrainer(model, config)
    # N/tau are externally (curriculum-)driven in this experiment, not
    # gradient-learned -- see plan rationale: avoids the trainer's own
    # lambda*N^2 regularizer fighting the curriculum's discrete control.
    trainer.n_log.requires_grad_(False)
    trainer.tau_log.requires_grad_(False)

    optimizer = torch.optim.AdamW(model.parameters(), lr=lr)
    curriculum = PlateauTriggeredCurriculum(initial_n_qubits=start_n) if use_curriculum else None
    # AdaptivePullScheduler (2026-08-04, see its own docstring in
    # core/plateau_n_annealing_curriculum.py): reacts to the ACTUAL measured
    # post-expansion shock instead of using a fixed pull_epochs for every
    # expansion -- a real GPU run showed the same fixed pull_epochs=2 that
    # gave a +1.0% shock here gave +42.6% there, because the model had
    # already converged much further before its first expansion.
    pull_scheduler = AdaptivePullScheduler() if use_curriculum else None

    train_iter = iter(train_loader)
    history = []
    t0 = time.perf_counter()
    # Coordination fix (2026-08-05, found live on the first real GPU V19
    # run): the curriculum's own phase logic can decide to expand AGAIN
    # while a pull toward the PREVIOUS target is still in progress (its
    # observation-window counters keep advancing regardless of the pull
    # scheduler's state). Calling pull_scheduler.start() unconditionally in
    # that case resets current_blend/step_size to 0/initial, silently
    # discarding any slowdowns already applied and skipping the in-progress
    # target entirely. queued_target defers a same-epoch second expansion
    # until the active pull actually finishes, so no target is ever skipped
    # and no slowdown progress is ever thrown away.
    queued_target = None

    for epoch in range(1, epochs + 1):
        was_pulling = pull_scheduler is not None and pull_scheduler.active
        if was_pulling:
            blend = pull_scheduler.next_blend()
            model.pull_n_qubits_toward(pull_scheduler.target_n_qubits, blend)
            blended_n = math.exp(
                (1 - blend) * math.log(model.layers[0]["attn"].aqua.n_qubits or 1)
                + blend * math.log(pull_scheduler.target_n_qubits)
            )
            with torch.no_grad():
                trainer.n_log.fill_(math.log(max(blended_n, 1e-6)))
        just_finished_pull = was_pulling and not (pull_scheduler is not None and pull_scheduler.active)

        model.train()
        epoch_losses = []
        for _ in range(steps_per_epoch):
            try:
                xb, yb = next(train_iter)
            except StopIteration:
                train_iter = iter(train_loader)
                xb, yb = next(train_iter)
            logits, _ = model(xb)
            loss = trainer.compute_loss(logits, yb)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

        val_loss = estimate_val_loss(model, val_loader, trainer, val_batches)
        record = {
            "epoch": epoch,
            "train_loss": sum(epoch_losses) / len(epoch_losses),
            "val_loss": val_loss,
            "n_qubits": model.layers[0]["attn"].aqua.n_qubits,
            "elapsed_s": round(time.perf_counter() - t0, 2),
        }

        if was_pulling:
            pull_scheduler.report_val_loss(val_loss)

        if use_curriculum:
            c_rec = curriculum.record_epoch(val_loss)
            record.update({
                "phase": c_rec.phase_after.value,
                "is_breakthrough": c_rec.is_breakthrough,
                "expanded_this_epoch": c_rec.expanded_this_epoch,
                "pull_step_size": pull_scheduler.step_size if pull_scheduler.active else None,
            })
            if curriculum.just_expanded:
                if pull_scheduler.active:
                    # Mid-pull already -- don't reset it. Remember the
                    # latest requested target; start() will fire once the
                    # current pull actually finishes (below).
                    queued_target = curriculum.current_n_qubits
                else:
                    pull_scheduler.start(curriculum.current_n_qubits,
                                         pre_pull_val_loss=val_loss, initial_pull_epochs=pull_epochs)
                    queued_target = None

        if (just_finished_pull and queued_target is not None
                and queued_target != model.layers[0]["attn"].aqua.n_qubits):
            pull_scheduler.start(queued_target, pre_pull_val_loss=val_loss,
                                 initial_pull_epochs=pull_epochs)
            record["queued_pull_started"] = queued_target
            queued_target = None

        history.append(record)
        slowdown_note = ""
        if was_pulling and use_curriculum and pull_scheduler.slowdowns_applied:
            slowdown_note = f"SLOWDOWN(x{pull_scheduler.slowdowns_applied})"
        if record.get("queued_pull_started"):
            slowdown_note += f" QUEUED-PULL-START({record['queued_pull_started']})"
        print(f"[{name}] epoch={epoch:2d}/{epochs} "
              f"train_loss={record['train_loss']:.4f} val_loss={val_loss:.4f} "
              f"n_qubits={record['n_qubits']} "
              f"{'phase=' + record.get('phase', '') if use_curriculum else ''} "
              f"{'EXPANDED(pull-start)' if record.get('expanded_this_epoch') else ''} "
              f"{slowdown_note}")

    return {
        "name": name, "use_curriculum": use_curriculum, "seed": seed,
        "epochs": epochs, "history": history,
        "final_val_loss": history[-1]["val_loss"],
        "final_n_qubits": history[-1]["n_qubits"],
        "total_expansions": sum(1 for r in history if r.get("expanded_this_epoch")),
        "total_time_s": history[-1]["elapsed_s"],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true",
                        help="tiny smoke config to calibrate wall-clock time")
    args = parser.parse_args()

    RESULTS_DIR.mkdir(exist_ok=True)

    if args.quick:
        seq_len, batch_size, epochs, steps_per_epoch, val_batches = 32, 16, 2, 10, 3
    else:
        seq_len, batch_size, epochs, steps_per_epoch, val_batches = 64, 32, 20, 100, 10

    tok, train_ds, val_ds = load_data(seq_len)
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=True)
    print(f"Data: vocab_size={tok.vocab_size}, train={len(train_ds)} windows, "
          f"val={len(val_ds)} windows, seq_len={seq_len}")

    common = dict(
        vocab_size=tok.vocab_size, train_loader=train_loader, val_loader=val_loader,
        steps_per_epoch=steps_per_epoch, val_batches=val_batches, lr=3e-4,
        epochs=epochs, seed=42,
    )

    print("\n=== Session 1/2: CURRICULUM (plateau-triggered N-Annealing) ===")
    curriculum_result = run_session("curriculum", use_curriculum=True, **common)

    print("\n=== Session 2/2: CONTROL (fixed n_qubits, no expansion) ===")
    control_result = run_session("control", use_curriculum=False, **common)

    comparison = {
        "curriculum": curriculum_result,
        "control": control_result,
        "final_val_loss_ratio_control_over_curriculum": (
            control_result["final_val_loss"] / curriculum_result["final_val_loss"]
            if curriculum_result["final_val_loss"] else None
        ),
    }
    out_path = RESULTS_DIR / ("quick_history.json" if args.quick else "history.json")
    out_path.write_text(json.dumps(comparison, indent=2), encoding="utf-8")

    print("\n=== RESULT (real, measured -- not assumed) ===")
    print(f"Curriculum final val_loss: {curriculum_result['final_val_loss']:.4f} "
          f"(n_qubits reached {curriculum_result['final_n_qubits']}, "
          f"{curriculum_result['total_expansions']} expansions)")
    print(f"Control    final val_loss: {control_result['final_val_loss']:.4f} "
          f"(fixed n_qubits={control_result['final_n_qubits']})")
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
