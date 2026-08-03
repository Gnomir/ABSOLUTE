"""Quick test runner for audit - runs all non-torch test files."""
import subprocess
import sys

torch_files = [
    "tests/unit/test_absolute_optimizer_edge_cases.py",
    "tests/unit/test_aqinn.py",
    "tests/unit/test_aqinn_transformer.py",
    "tests/unit/test_aqinn_transformer_edge_cases.py",
    "tests/unit/test_aqua_dialogue_agent.py",
    "tests/unit/test_aqua_generator.py",
    "tests/unit/test_aqua_harness.py",
    "tests/unit/test_aqua_hologram.py",
    "tests/unit/test_aqua_injection.py",
    "tests/unit/test_aqua_llm_pipeline.py",
    "tests/unit/test_aqua_triton.py",
    "tests/unit/test_grover_attention_edge_cases.py",
    "tests/unit/test_holographic_aqua_model.py",
    "tests/unit/test_modality_bridge.py",
    "tests/unit/test_optimization_n_annealing.py",
    "tests/unit/test_optimization_paged_cache.py",
    "tests/unit/test_optimization_qalf_loss.py",
    "tests/unit/test_quantum_autograd.py",
    "tests/unit/test_tox21_benchmark.py",
]

ignore_args = []
for f in torch_files:
    ignore_args.extend(["--ignore", f])

result = subprocess.run(
    [sys.executable, "-m", "pytest", "tests/unit/",
        "-q", "--tb=line", "--timeout=60"] + ignore_args,
    capture_output=True, text=True, encoding="utf-8"
)
print(result.stdout[-3000:] if len(result.stdout) > 3000 else result.stdout)
if result.stderr:
    print("STDERR:", result.stderr[-1000:]
          if len(result.stderr) > 1000 else result.stderr)
print(f"\nExit code: {result.returncode}")
