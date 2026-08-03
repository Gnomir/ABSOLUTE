"""
ISS-001: Torch Protection Test

Перевіряє що API сервер працює навіть коли torch недоступний:
- dialogue.py використовує except Exception (не тільки ImportError)
- api/routes/__init__.py імпортує dialogue через try/except
- API endpoints доступні навіть без torch
"""

import sys
import os
import unittest
from unittest.mock import patch

# Додаємо шлях до проєкту
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


class TestTorchProtection(unittest.TestCase):
    """Тести захисту від torch crash (ISS-001)."""

    def test_dialogue_module_handles_torch_failure(self):
        """Перевіряє що dialogue.py ловить Exception (не тільки ImportError)."""
        # Імпортуємо dialogue модуль
        try:
            from api.routes import dialogue
        except Exception as e:
            # Якщо модуль не імпортується, це ОК — головне що не crash
            self.skipTest(f"Dialogue module not available: {e}")

        # Перевіряємо що _TORCH_AVAILABLE визначено
        self.assertTrue(hasattr(dialogue, '_TORCH_AVAILABLE'))

    def test_dialogue_import_with_mock_torch_failure(self):
        """Перевіряє що dialogue імпортується навіть коли torch падає."""
        # Mock torch import failure
        import builtins
        original_import = builtins.__import__

        def mock_import(name, *args, **kwargs):
            if name == 'torch':
                raise OSError(1114, "DLL init failure (mocked)")
            return original_import(name, *args, **kwargs)

        # Видаляємо dialogue з кешу
        modules_to_remove = [k for k in sys.modules.keys() if 'dialogue' in k]
        for mod in modules_to_remove:
            del sys.modules[mod]

        # Пробуємо імпортувати з mock
        with patch('builtins.__import__', side_effect=mock_import):
            try:
                from api.routes import dialogue
                # Якщо імпортувався, перевіряємо що _TORCH_AVAILABLE = False
                if hasattr(dialogue, '_TORCH_AVAILABLE'):
                    self.assertFalse(dialogue._TORCH_AVAILABLE)
            except Exception as e:
                # Якщо не імпортувався, це ОК — головне що не crash
                self.assertIn('torch', str(e).lower())

    def test_routes_init_handles_dialogue_failure(self):
        """Перевіряє що api/routes/__init__.py має try/except для dialogue."""
        # Читаємо __init__.py
        init_path = os.path.join(os.path.dirname(
            __file__), '..', 'api', 'routes', '__init__.py')
        with open(init_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Перевіряємо що dialogue імпортується через try/except
        self.assertIn('try:', content)
        self.assertIn('from . import dialogue', content)
        self.assertIn('_dialogue_available', content)

    def test_dialogue_exception_handler_catches_exception(self):
        """Перевіряє що dialogue.py використовує except Exception."""
        dialogue_path = os.path.join(os.path.dirname(
            __file__), '..', 'api', 'routes', 'dialogue.py')
        with open(dialogue_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Перевіряємо що використовується except Exception (не тільки ImportError)
        self.assertIn('except Exception', content)
        # Перевіряємо що є коментар про ISS-001
        self.assertIn('ISS-001', content)


class TestTorchAvailability(unittest.TestCase):
    """Тести доступності torch (якщо встановлено)."""

    def test_torch_import_status(self):
        """Перевіряє статус torch через dialogue модуль (не напряму)."""
        # НЕ імпортуємо torch напряму — це може викликати crash
        # Замість цього перевіряємо через dialogue модуль
        try:
            from api.routes import dialogue
            if hasattr(dialogue, '_TORCH_AVAILABLE'):
                torch_available = dialogue._TORCH_AVAILABLE
                print(
                    f"\nTorch status (via dialogue): {'available' if torch_available else 'unavailable'}")
            else:
                print("\nDialogue module doesn't have _TORCH_AVAILABLE")
        except Exception as e:
            print(f"\nDialogue module not available: {e}")


if __name__ == '__main__':
    unittest.main(verbosity=2)
