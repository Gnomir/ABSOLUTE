"""
ORACLE — Теоретичний аналіз екосистеми A.B.S.O.L.U.T.E.
Етап 1: Збір структурних даних (тільки читання, жодних дій)
"""
import os

root = r'd:\A.B.S.O.L.U.T.E'

print('=== CORE SUBMODULES DETAIL ===')
core_dir = os.path.join(root, 'core')
for subdir in ['aqoe_math', 'benchmark', 'native_extension', 'omega_core_src', 'security', 'utils']:
    path = os.path.join(core_dir, subdir)
    if os.path.exists(path):
        files = [f for f in os.listdir(path) if f.endswith(
            '.py') or f.endswith('.rs')]
        print(f'  core/{subdir}: {len(files)} files')
        print(f'    {sorted(files)[:10]}')
    print()

print('=== ROOT-LEVEL PYTHON (standalone scripts) ===')
root_py = [f for f in os.listdir(root) if f.endswith(
    '.py') and os.path.isfile(os.path.join(root, f))]
print(f'  Count: {len(root_py)}')
print(f'  Files: {sorted(root_py)[:20]}')
print()

print('=== CONFIGURATION FILES ===')
configs = [f for f in os.listdir(root) if f.startswith('docker') or f.startswith(
    'Dockerfile') or f.endswith('.yml') or f.endswith('.yaml') or f == '.env' or f == '.env.example']
print(f'  Config files: {sorted(configs)}')
print()

print('=== SCRIPTS DIRECTORY ===')
scripts_dir = os.path.join(root, 'scripts')
if os.path.exists(scripts_dir):
    scripts = [f for f in os.listdir(scripts_dir) if f.endswith(
        '.py') or f.endswith('.sh') or f.endswith('.ps1')]
    print(f'  Script count: {len(scripts)}')
    print(f'  Sample: {sorted(scripts)[:15]}')
print()

print('=== DEMONSTRATION DIRECTORY ===')
demo_dir = os.path.join(root, 'demonstration')
if os.path.exists(demo_dir):
    demo_files = [f for f in os.listdir(demo_dir)]
    print(f'  Total files: {len(demo_files)}')
    print(f'  Sample: {sorted(demo_files)[:15]}')
print()

print('=== BENCHMARKS ===')
bench_dir = os.path.join(root, 'benchmarks')
if os.path.exists(bench_dir):
    bench_files = [f for f in os.listdir(bench_dir) if f.endswith('.py')]
    print(f'  Benchmark scripts: {len(bench_files)}')
    print(f'  Files: {sorted(bench_files)[:15]}')
print()

print('=== EXPERIMENTS ===')
exp_dir = os.path.join(root, 'experiments')
if os.path.exists(exp_dir):
    exp_files = [f for f in os.listdir(exp_dir)]
    print(f'  Total files: {len(exp_files)}')
    print(f'  Files: {sorted(exp_files)[:15]}')
print()

print('=== TELEGRAM BOT ===')
tg_dir = os.path.join(root, 'telegram_bot')
if os.path.exists(tg_dir):
    tg_files = [f for f in os.listdir(tg_dir) if f.endswith('.py')]
    print(f'  Python files: {tg_files}')
print()

print('=== LLM MODULE ===')
llm_dir = os.path.join(root, 'llm')
if os.path.exists(llm_dir):
    llm_files = [f for f in os.listdir(llm_dir)]
    print(f'  Files: {llm_files}')
print()

print('=== MONITORING ===')
mon_dir = os.path.join(root, 'monitoring')
if os.path.exists(mon_dir):
    mon_subdirs = [d for d in os.listdir(
        mon_dir) if os.path.isdir(os.path.join(mon_dir, d))]
    mon_files = [f for f in os.listdir(mon_dir) if f.endswith('.py')]
    print(f'  Python files: {mon_files}')
    print(f'  Subdirs: {sorted(mon_subdirs)}')
