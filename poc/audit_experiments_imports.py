# -*- coding: utf-8 -*-
"""
POC: Діагностика імпортів та API для експериментів у experiments/.
Перевіряє: (1) чи існують усі модулі, (2) ключові сигнатури, які
використовують експериментальні скрипти.
"""
import importlib
import inspect
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

MODULES = [
    "core.omega_solver",
    "core.omega_solver_enhanced",
    "core.omega_ultimate",
    "core.alo_enhanced",
    "core.np_hard_solver",
    "core.np_hard_complete",
    "core.exact_solver",
    "core.qubo_solver",
    "core.pot_framework",
    "core.pemf_framework",
    "core.qubo_ops",
    "core.max_sat_solver",
    "core.max_clique_solver",
    "core.qap_solver",
    "engines.wasm_bridge",
    "omega_core_native",
]

print("=" * 70)
print("1. МОДУЛІ")
print("=" * 70)
loaded = {}
for m in MODULES:
    try:
        loaded[m] = importlib.import_module(m)
        print(f"  OK      {m}")
    except Exception as e:
        print(f"  FAIL    {m}: {type(e).__name__}: {e}")

print()
print("=" * 70)
print("2. СИГНАТУРИ, ЯКІ ВИКОРИСТОВУЮТЬ ЕКСПЕРИМЕНТИ")
print("=" * 70)

CHECKS = [
    ("core.qap_solver", "QAPInstance"),
    ("core.qap_solver", "QAPSolver.solve"),
    ("core.qap_solver", "build_qap_qubo"),
    ("core.max_sat_solver", "MaxSATInstance"),
    ("core.max_sat_solver", "MaxSATSolver.solve"),
    ("core.max_clique_solver", "GraphInstance"),
    ("core.max_clique_solver", "MaxCliqueSolver.solve"),
    ("core.max_clique_solver", "build_clique_qubo"),
    ("core.omega_solver", "OmegaSolver.solve_domain"),
    ("core.omega_ultimate", "OmegaUltimate.solve"),
    ("core.alo_enhanced", "EnhancedAmplitudeLandscape"),
    ("core.alo_enhanced", "EnhancedLandscapeConfig"),
    ("core.np_hard_solver", "NPHardSolver.solve_qubo"),
    ("core.np_hard_complete", "CompleteNPHardSolver.solve_qubo"),
    ("core.exact_solver", "ExactNPHardSolver.solve_qubo"),
    ("core.qubo_solver", "QUBOSolver"),
    ("core.qubo_solver", "QUBOSolver.solve"),
    ("core.omega_solver_enhanced", "OmegaSolverEnhanced.solve_qubo"),
    ("core.pot_framework", "build_maxcut_pos"),
    ("core.pemf_framework", "build_maxcut_qubo"),
    ("core.qubo_ops", "compute_energy"),
    ("omega_core_native", "py_calculate_amplitude_precise"),
]

for mod_name, attr_path in CHECKS:
    mod = loaded.get(mod_name)
    if mod is None:
        print(f"  SKIP    {mod_name}.{attr_path} (модуль не завантажено)")
        continue
    obj = mod
    ok = True
    for part in attr_path.split("."):
        if hasattr(obj, part):
            obj = getattr(obj, part)
        else:
            print(f"  MISSING {mod_name}.{attr_path} (немає '{part}')")
            ok = False
            break
    if ok:
        try:
            sig = str(inspect.signature(obj))
        except (ValueError, TypeError):
            sig = "<builtin/dataclass>"
        print(f"  OK      {mod_name}.{attr_path}{sig[:90]}")

print()
print("=" * 70)
print("3. ПОЛЯ РЕЗУЛЬТАТІВ (dataclass fields)")
print("=" * 70)
FIELD_CHECKS = [
    ("core.omega_solver", "OmegaResult"),
    ("core.omega_ultimate", "UltimateResult"),
    ("core.max_clique_solver", "CliqueResult"),
    ("core.max_sat_solver", "MaxSATResult"),
    ("core.qap_solver", "QAPResult"),
]
for mod_name, cls_name in FIELD_CHECKS:
    mod = loaded.get(mod_name)
    if mod is None or not hasattr(mod, cls_name):
        # спробувати знайти будь-який *Result клас
        if mod is not None:
            cands = [a for a in dir(mod) if a.endswith("Result")]
            print(f"  {mod_name}: {cls_name} відсутній; наявні Result-класи: {cands}")
        continue
    cls = getattr(mod, cls_name)
    fields = getattr(cls, "__dataclass_fields__", {})
    print(f"  {mod_name}.{cls_name}: {sorted(fields.keys())}")
