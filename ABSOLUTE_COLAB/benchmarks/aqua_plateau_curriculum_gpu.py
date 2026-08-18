# -*- coding: utf-8 -*-
"""
GPU/Colab-ready version of the plateau-triggered N-Annealing curriculum
experiment (originally scripts/train_aqua_plateau_curriculum.py, CPU-only,
local dev). Adds: device auto-detect (cuda/cpu), per-epoch checkpointing +
--resume, --ckpt-dir/--results-dir for Google Drive (same rationale as
nlp_aqua_benchmark.py's own flags -- ABSOLUTE_COLAB/COLAB_INSTRUCTIONS.md
documents a real incident where a 60-epoch run was lost mid-session when
Colab exhausted its GPU quota and refused to execute ANY cell, including a
last-second save -- checkpointing every epoch to a mounted Drive is the
only real defense).

Same critical numeric grounding as the CPU version -- see
core/nano_aqua_model.py's n_qubits docstring and core/plateau_n_annealing_
curriculum.py's module docstring: compute_grover_theta(n) decays like
2^(-n/2), so both sessions start at n_qubits=1, not the model's old
(numerically degenerate) default of 64.

Usage (Colab, after !unzip + Step 0/0b in COLAB_INSTRUCTIONS.md):
    !python benchmarks/aqua_plateau_curriculum_gpu.py \\
        --epochs 20 --resume \\
        --ckpt-dir /content/drive/MyDrive/aqua_plateau_checkpoints \\
        --results-dir /content/drive/MyDrive/aqua_plateau_results

Local smoke test (CPU, tiny config):
    python benchmarks/aqua_plateau_curriculum_gpu.py --quick
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import torch
from torch.utils.data import DataLoader, Dataset

ROOT = Path(__file__).resolve().parent.parent  # ABSOLUTE_COLAB/
sys.path.insert(0, str(ROOT))

from core.nano_aqua_model import NanoAQUAModel  # noqa: E402
from core.plateau_n_annealing_curriculum import (  # noqa: E402
    PlateauTriggeredCurriculum, CurriculumPhase, AdaptivePullScheduler,
)
from core.aqua_lm_trainer import AQUALongContextTrainer, AQUATrainerConfig  # noqa: E402

DATA_PATH = ROOT / "data" / "tinyshakespeare.txt"
_CKPT_DIR = ROOT / "aqua_plateau_checkpoints"
_RESULTS_DIR = ROOT / "aqua_plateau_results"


class CharTokenizer:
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
    train_ds = TextChunkDataset(ids[:split], seq_len)
    val_ds = TextChunkDataset(ids[split:], seq_len)
    return tok, train_ds, val_ds


def _ckpt_path(name: str, ckpt_dir: Path) -> Path:
    return ckpt_dir / f"aqua_plateau_{name}_checkpoint.pt"


def _history_path(name: str, results_dir: Path) -> Path:
    return results_dir / f"aqua_plateau_{name}_history.json"


def save_checkpoint(name, ckpt_dir, epoch, model, optimizer, curriculum, pull_scheduler=None, queued_target=None):
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "epoch": epoch,
        "model_state_dict": model.state_dict(),
        "optimizer_state_dict": optimizer.state_dict(),
        "n_qubits_per_layer": [l["attn"].aqua.n_qubits for l in model.layers],
        "pull_scheduler_state": pull_scheduler.to_state_dict() if pull_scheduler is not None else None,
        "queued_target": queued_target,
    }
    if curriculum is not None:
        payload["curriculum_state"] = curriculum.to_state_dict()
    torch.save(payload, _ckpt_path(name, ckpt_dir))


def load_checkpoint(name, ckpt_dir, model, optimizer, device):
    path = _ckpt_path(name, ckpt_dir)
    if not path.exists():
        return None, None, None, None
    ckpt = torch.load(path, map_location=device)
    model.load_state_dict(ckpt["model_state_dict"])
    optimizer.load_state_dict(ckpt["optimizer_state_dict"])
    # _theta is a registered buffer, already restored correctly (including a
    # mid-pull blended value) by load_state_dict above -- only the plain
    # n_qubits int attribute needs manual restore. Calling set_n_qubits(n)
    # here would RE-DERIVE theta from n (the pre-pull, not-yet-arrived
    # integer), silently discarding an in-progress soft-pull's blended theta
    # on every --resume. Direct attribute assignment avoids that.
    for n, layer in zip(ckpt.get("n_qubits_per_layer", []), model.layers):
        layer["attn"].aqua.n_qubits = n
    curriculum = None
    if "curriculum_state" in ckpt:
        curriculum = PlateauTriggeredCurriculum.from_state_dict(ckpt["curriculum_state"])
    pull_scheduler = None
    if ckpt.get("pull_scheduler_state") is not None:
        pull_scheduler = AdaptivePullScheduler.from_state_dict(ckpt["pull_scheduler_state"])
    queued_target = ckpt.get("queued_target")
    return ckpt["epoch"], curriculum, pull_scheduler, queued_target


@torch.no_grad()
def estimate_val_loss(model, loader, trainer, max_batches, device):
    model.eval()
    losses = []
    for i, (xb, yb) in enumerate(loader):
        if i >= max_batches:
            break
        xb, yb = xb.to(device), yb.to(device)
        logits, _ = model(xb)
        loss = trainer.compute_loss(logits, yb)
        losses.append(loss.item())
    model.train()
    return sum(losses) / len(losses) if losses else float("nan")


def run_session(
    name, use_curriculum, seed, epochs, vocab_size, train_loader, val_loader,
    steps_per_epoch, val_batches, lr, device, ckpt_dir, results_dir, resume,
    d_model=128, num_layers=4, num_heads=4, fixed_n_qubits=4, pull_epochs=2,
):
    torch.manual_seed(seed)
    start_n = 1

    model = NanoAQUAModel(vocab_size=vocab_size, d_model=d_model,
                          num_layers=num_layers, num_heads=num_heads,
                          n_qubits=start_n if use_curriculum else fixed_n_qubits).to(device)
    config = AQUATrainerConfig(N_init=float(start_n if use_curriculum else fixed_n_qubits),
                               alpha_qalf=0.0, lambda_N=0.0)
    trainer = AQUALongContextTrainer(model, config)
    trainer.n_log.requires_grad_(False)
    trainer.tau_log.requires_grad_(False)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr)

    curriculum = PlateauTriggeredCurriculum(initial_n_qubits=start_n) if use_curriculum else None
    start_epoch = 1
    history = []
    # AdaptivePullScheduler (2026-08-04, see core/plateau_n_annealing_
    # curriculum.py's docstring): the fixed pull_epochs=2 soft-pull that
    # scripts/train_aqua_plateau_curriculum.py (CPU sibling) validated closes
    # most of the instant-jump gap on ITS setup (control/curriculum ratio
    # 0.9786 -> 0.9967) turned out NOT to generalize -- a real Tesla T4 run
    # with this exact fixed-pace mechanism produced a +42.6% shock on the
    # first expansion (vs +1.0% on the less-converged CPU run at the same
    # epoch), because the model had already converged much further by then.
    # AdaptivePullScheduler reacts to the ACTUAL measured post-step val_loss
    # instead of trusting a fixed schedule, halving its own pace whenever a
    # real shock is detected.
    pull_scheduler = AdaptivePullScheduler() if use_curriculum else None
    queued_target = None

    if resume:
        loaded_epoch, loaded_curriculum, loaded_pull_scheduler, loaded_queued_target = load_checkpoint(
            name, ckpt_dir, model, optimizer, device)
        if loaded_epoch is not None:
            start_epoch = loaded_epoch + 1
            if use_curriculum and loaded_curriculum is not None:
                curriculum = loaded_curriculum
            if use_curriculum and loaded_pull_scheduler is not None:
                pull_scheduler = loaded_pull_scheduler
            queued_target = loaded_queued_target
            hist_path = _history_path(name, results_dir)
            if hist_path.exists():
                history = json.loads(hist_path.read_text(encoding="utf-8"))
            mid_pull_note = (f" (mid pull: target={pull_scheduler.target_n_qubits}, "
                             f"blend={pull_scheduler.current_blend:.3f})"
                             if pull_scheduler is not None and pull_scheduler.active else "")
            queued_note = f" (queued target={queued_target})" if queued_target is not None else ""
            print(f"[{name}] resumed from epoch {loaded_epoch}, continuing at {start_epoch}{mid_pull_note}{queued_note}")

    train_iter = iter(train_loader)
    t0 = time.perf_counter()
    # Coordination fix (2026-08-05, found live on the first real GPU V19
    # run): curriculum's phase logic can decide to expand AGAIN while a pull
    # toward the PREVIOUS target is still active (its observation-window
    # counters advance regardless of pull_scheduler's state) -- especially
    # likely now that AdaptivePullScheduler can legitimately take more than
    # observation_epochs epochs to finish a heavily-slowed-down pull. Calling
    # pull_scheduler.start() unconditionally in that case reset current_
    # blend/step_size, discarding real slowdown progress and skipping the
    # in-progress target entirely (confirmed live: n_qubits jumped 1->3,
    # silently never visiting 2). queued_target defers a same-epoch second
    # expansion until the active pull actually finishes.

    for epoch in range(start_epoch, epochs + 1):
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
            xb, yb = xb.to(device), yb.to(device)
            logits, _ = model(xb)
            loss = trainer.compute_loss(logits, yb)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            epoch_losses.append(loss.item())

        val_loss = estimate_val_loss(model, val_loader, trainer, val_batches, device)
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
            })
            if curriculum.just_expanded:
                if pull_scheduler.active:
                    # Mid-pull already -- don't reset it. Remember the
                    # latest requested target; start() fires once the
                    # current pull actually finishes (below).
                    queued_target = curriculum.current_n_qubits
                else:
                    pull_scheduler.start(curriculum.current_n_qubits,
                                         pre_pull_val_loss=val_loss, initial_pull_epochs=pull_epochs)
                    queued_target = None

        if (use_curriculum and just_finished_pull and queued_target is not None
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
        print(f"[{name}] epoch={epoch:2d}/{epochs} device={device} "
              f"train_loss={record['train_loss']:.4f} val_loss={val_loss:.4f} "
              f"n_qubits={record['n_qubits']} "
              f"{'phase=' + record.get('phase', '') if use_curriculum else ''} "
              f"{'EXPANDED(pull-start)' if record.get('expanded_this_epoch') else ''} "
              f"{slowdown_note}")

        save_checkpoint(name, ckpt_dir, epoch, model, optimizer, curriculum, pull_scheduler,
                        queued_target=queued_target if use_curriculum else None)
        results_dir.mkdir(parents=True, exist_ok=True)
        _history_path(name, results_dir).write_text(json.dumps(history, indent=2), encoding="utf-8")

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
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--seq-len", type=int, default=128)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--steps-per-epoch", type=int, default=300)
    parser.add_argument("--val-batches", type=int, default=20)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--resume", action="store_true", default=False)
    parser.add_argument("--pull-epochs", type=int, default=2,
                        help="epochs over which a curriculum expansion is "
                             "softened via log-space theta interpolation "
                             "(see GroverProjectionLayer.pull_theta_toward)")
    parser.add_argument("--ckpt-dir", type=str, default="")
    parser.add_argument("--results-dir", type=str, default="")
    args = parser.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Device: {device}"
          + (f" ({torch.cuda.get_device_name(0)})" if device == "cuda" else ""))

    ckpt_dir = Path(args.ckpt_dir) if args.ckpt_dir else _CKPT_DIR
    results_dir = Path(args.results_dir) if args.results_dir else _RESULTS_DIR

    if args.quick:
        seq_len, batch_size, epochs, steps_per_epoch, val_batches = 32, 16, 2, 10, 3
    else:
        seq_len, batch_size, epochs = args.seq_len, args.batch_size, args.epochs
        steps_per_epoch, val_batches = args.steps_per_epoch, args.val_batches

    tok, train_ds, val_ds = load_data(seq_len)
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=True)
    print(f"Data: vocab_size={tok.vocab_size}, train={len(train_ds)} windows, "
          f"val={len(val_ds)} windows, seq_len={seq_len}, batch_size={batch_size}, "
          f"steps_per_epoch={steps_per_epoch}")

    common = dict(
        vocab_size=tok.vocab_size, train_loader=train_loader, val_loader=val_loader,
        steps_per_epoch=steps_per_epoch, val_batches=val_batches, lr=args.lr,
        epochs=epochs, seed=42, device=device, ckpt_dir=ckpt_dir,
        results_dir=results_dir, resume=args.resume, pull_epochs=args.pull_epochs,
    )

    print("\n=== Session 1/2: CURRICULUM (plateau-triggered N-Annealing) ===")
    curriculum_result = run_session("curriculum", use_curriculum=True, **common)

    print("\n=== Session 2/2: CONTROL (fixed n_qubits, no expansion) ===")
    control_result = run_session("control", use_curriculum=False, **common)

    comparison = {
        "device": device,
        "curriculum": curriculum_result,
        "control": control_result,
        "final_val_loss_ratio_control_over_curriculum": (
            control_result["final_val_loss"] / curriculum_result["final_val_loss"]
            if curriculum_result["final_val_loss"] else None
        ),
    }
    out_path = results_dir / ("quick_comparison.json" if args.quick else "comparison.json")
    results_dir.mkdir(parents=True, exist_ok=True)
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
