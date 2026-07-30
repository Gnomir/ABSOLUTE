"""
AQUA Hyperparameter Grid Search & Calibration
===============================================
Знаходимо оптимальні параметри (n_qubits, tau, normalization)
для AQUA на задачі NR-AR (Tox21).

Запуск:
  python benchmarks/tau_grid_search.py --epochs 2
"""

import subprocess
import re
import sys
import argparse
import json

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--tau-values", nargs="+", type=float, default=[0.3, 0.5, 0.8, 1.0, 1.2, 1.5, 2.0],
                   help="список tau для тестування")
    p.add_argument("--n-qubits-values", nargs="+", type=int, default=[4, 8, 16, 32],
                   help="список n_qubits для тестування")
    p.add_argument("--epochs",    type=int,   default=2)
    p.add_argument("--d-model",   type=int,   default=64)
    p.add_argument("--limit-dataset", type=int, default=None,
                   help="Limit number of molecules to load in benchmarks")
    return p.parse_args()


def run_tau(tau, n_qubits, epochs, d_model, limit_dataset=None):
    """Запускає measure_aqua_step2.py з заданим tau та n_qubits, повертає AUC для softmax, aqua_rms, aqua_row."""
    cmd = [
        sys.executable,
        "benchmarks/measure_aqua_step2.py",
        "--n-qubits", str(n_qubits),
        "--epochs",   str(epochs),
        "--d-model",  str(d_model),
        "--tau",      str(tau),
    ]
    if limit_dataset is not None:
        cmd.extend(["--limit-dataset", str(limit_dataset)])
        
    result = subprocess.run(cmd, capture_output=True, text=True)
    output = result.stdout + result.stderr

    aucs = {}
    for variant in ("softmax", "aqua_rms", "aqua_row"):
        m = re.search(
            rf"{variant}\s+best_val_AUC\s*=\s*([0-9]\.[0-9]+)",
            output
        )
        if m:
            aucs[variant] = float(m.group(1))

    return aucs, output


def main():
    args = parse_args()
    tau_values = args.tau_values
    n_qubits_values = args.n_qubits_values

    print("=" * 70)
    print("  AQUA Hyperparameter Grid Search & Calibration  |  NR-AR, Tox21")
    print(f"  epochs={args.epochs}  d_model={args.d_model}")
    print(f"  n_qubits values: {n_qubits_values}")
    print(f"  tau values     : {tau_values}")
    print("=" * 70)

    results_grid = []

    best_variant = None
    best_params = {}
    best_auc = -1.0

    for n_q in n_qubits_values:
        for tau in tau_values:
            print(f"\n[n_qubits={n_q}, tau={tau}] запускаємо...", flush=True)
            aucs, raw = run_tau(tau, n_q, args.epochs, args.d_model, limit_dataset=args.limit_dataset)

            if not aucs:
                print(f"  ⚠ Не вдалося розпарсити вивід.")
                continue

            softmax_auc = aucs.get("softmax", 0.0)
            rms_auc     = aucs.get("aqua_rms", 0.0)
            row_auc     = aucs.get("aqua_row", 0.0)

            gap_rms = rms_auc - softmax_auc
            gap_row = row_auc - softmax_auc

            print(f"  softmax  = {softmax_auc:.4f}")
            print(f"  aqua_rms = {rms_auc:.4f}  (gap={gap_rms:+.4f})")
            print(f"  aqua_row = {row_auc:.4f}  (gap={gap_row:+.4f})")

            results_grid.append({
                "n_qubits": n_q,
                "tau": tau,
                "softmax": softmax_auc,
                "aqua_rms": rms_auc,
                "aqua_row": row_auc,
                "gap_rms": gap_rms,
                "gap_row": gap_row
            })

            if rms_auc > best_auc:
                best_auc = rms_auc
                best_variant = "aqua_rms"
                best_params = {"n_qubits": n_q, "tau": tau}
            if row_auc > best_auc:
                best_auc = row_auc
                best_variant = "aqua_row"
                best_params = {"n_qubits": n_q, "tau": tau}

    summary_path = "calibration_summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump({
            "best_variant": best_variant,
            "best_auc": best_auc,
            "best_params": best_params,
            "results": results_grid
        }, f, indent=2)
    print(f"\n[Calibration] Результати збережено в {summary_path}")

    # ── підсумкова таблиця ─────────────────────────────────────────────────
    if not results_grid:
        print("\n❌ Жодного результату. Перевірте measure_aqua_step2.py.")
        return

    print("\n" + "=" * 70)
    print("  ПІДСУМОК: AQUA vs Softmax по сітці параметрів")
    print("=" * 70)
    print(f"  {'n_qub':>5}  {'tau':>5}  {'softmax':>9}  {'aqua_rms':>9}  {'aqua_row':>9}  {'best_gap':>9}")
    print(f"  {'-'*5}  {'-'*5}  {'-'*9}  {'-'*9}  {'-'*9}  {'-'*9}")

    for r in results_grid:
        best_g = max(r["gap_rms"], r["gap_row"])
        print(f"  {r['n_qubits']:>5}  {r['tau']:>5.1f}  {r['softmax']:>9.4f}  {r['aqua_rms']:>9.4f}  {r['aqua_row']:>9.4f}  {best_g:>+9.4f}")

    print("=" * 70)
    print(f"  → Найкраща конфігурація: {best_variant} ({best_params})  AUC={best_auc:.4f}")
    print("=" * 70)


if __name__ == "__main__":
    main()
