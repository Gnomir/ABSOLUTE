"""
ORACLE — Torch DLL Crash: Емпірична діагностика
"""
import os
import sys
sys.path.insert(0, r'e:\A.B.S.O.L.U.T.E')

print('=== TORCH CRASH: EMPIRICAL REPRODUCTION ===')
print()

print('[1] Чи встановлено torch?')
try:
    import torch
    print(f'    torch version: {torch.__version__}')
    print(f'    torch location: {torch.__file__}')
except ImportError:
    print('    torch NOT installed (ImportError)')
except OSError as e:
    print(f'    torch INSTALLED but DLL CRASH: {e}')
except Exception as e:
    print(f'    torch INSTALLED but OTHER ERROR: {type(e).__name__}: {e}')

print()
print('[2] Точний тип помилки:')
try:
    import torch
    print('    torch OK')
except BaseException as e:
    print(f'    Exception type: {type(e).__name__}')
    print(f'    Is ImportError: {isinstance(e, ImportError)}')
    print(f'    Is OSError: {isinstance(e, OSError)}')
    print(f'    Is Exception: {isinstance(e, Exception)}')
    print(f'    Message: {str(e)[:200]}')

print()
print('[3] Чи catch ImportError ловить OSError?')
try:
    raise OSError(1114, 'DLL test')
except ImportError:
    print('    CAUGHT by ImportError')
except OSError:
    print('    NOT CAUGHT by ImportError — OSError passes through!')

print()
print('[4] dialogue.py try/except аналіз:')
print('    Код:')
print('        try:')
print('            import torch')
print('            from core.nano_aqua_model import NanoAQUAModel')
print('            from core.aqua_dialogue_agent import AQUADialogueAgent')
print('            _TORCH_AVAILABLE = True')
print('        except ImportError:')
print('            _TORCH_AVAILABLE = False')
print()
print('    ПРОБЛЕМА: except ImportError НЕ ловить OSError (WinError 1114)')
print('    РЕЗУЛЬТАТ: Весь API сервер падає при старті')

print()
print('[5] Ланцюжок імпорту (чому падає весь API):')
print('    api/__init__.py → from .gateway import create_app')
print('    → gateway.py → from api.routes import ... (line 36-51)')
print('    → api/routes/__init__.py → from . import dialogue (line 10)')
print('    → dialogue.py → import torch (line 12)')
print('    → torch.__init__.py → _load_dll_cranes() → OSError(1114)')
print('    → CRASH (не caught except ImportError)')

print()
print('[6] Скільки файлів core/ імпортують torch?')
torch_files = []
core_dir = r'e:\A.B.S.O.L.U.T.E\core'
for f in os.listdir(core_dir):
    if f.endswith('.py'):
        path = os.path.join(core_dir, f)
        with open(path, 'r', encoding='utf-8', errors='ignore') as fh:
            content = fh.read()
            if 'import torch' in content or 'from torch' in content:
                torch_files.append(f)
print(f'    Файлів з torch: {len(torch_files)}')
for f in sorted(torch_files):
    print(f'      - core/{f}')

print()
print('[7] Висновок:')
print('    dialogue.py — ЄДИНИЙ файл в api/ з torch')
print('    Але api/routes/__init__.py імпортує dialogue БЕЗУМОВНО')
print('    Це означає: torch crash → весь API сервер недоступний')
print('    Навіть якщо dialogue не використовується!')
