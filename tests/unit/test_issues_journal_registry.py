"""ISS-103: зведений реєстр docs/ISSUES_JOURNAL.md узгоджений і актуальний."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("journal_index", ROOT / "scripts" / "journal_index.py")
ji = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ji)


def test_real_journal_is_consistent_and_registry_current():
    text = ji.JOURNAL.read_text(encoding="utf-8")
    pre, rest = text.split(ji.BEGIN, 1)
    _, post = rest.split(ji.END, 1)
    reg = ji.parse((pre + post).splitlines())
    assert ji.errors(reg) == []
    assert pre + ji.render(reg) + post == text, "запустіть scripts/journal_index.py"


def test_journal_has_no_replacement_characters():
    assert "�" not in ji.JOURNAL.read_text(encoding="utf-8")


def test_open_and_fixed_for_same_id_is_caught():
    # саме так ISS-037 лишався OPEN поруч із «FIXED — ISS-036 / ISS-037»
    lines = ["### ✅ FIXED — ISS-001 / ISS-002", "**Назва:** a",
             "### 🟡 OPEN — ISS-002", "**Назва:** b"]
    errs = ji.errors(ji.parse(lines))
    assert any("ISS-002" in e and "одночасно" in e for e in errs)


def test_history_heading_is_not_a_status_and_gap_is_caught():
    lines = ["### (історія) ISS-001", "### ✅ FIXED — ISS-003"]
    errs = ji.errors(ji.parse(lines))
    assert any("ISS-001" in e and "немає" in e for e in errs)
    assert any("ISS-002" in e for e in errs)
