"""ISS-105: повний прогін не стартує без БД, якщо це не задано явно."""
import importlib.util
from pathlib import Path

_p = Path(__file__).resolve().parents[2] / "scripts" / "test_preflight.py"
_s = importlib.util.spec_from_file_location("test_preflight", _p)
pf = importlib.util.module_from_spec(_s)
_s.loader.exec_module(pf)


def test_unreachable_db_blocks_the_run(monkeypatch):
    monkeypatch.setattr(pf, "SERVICES", {"Postgres": ("127.0.0.1", 1)})
    assert pf.main([]) == 1
    assert pf.main(["--allow-no-db"]) == 0


def test_power_plan_never_raises_on_oem_bytes(monkeypatch):
    class R:  # powercfg пише назву плану в cp866 — саме на цьому впала 1-ша версія
        stdout = "GUID: 381b4222-f694-41f0-9685-ff5bb260df2e  (".encode() + "Збалансована)".encode("cp866")
    monkeypatch.setattr(pf.subprocess, "run", lambda *a, **k: R())
    assert pf.power_plan() == "Збалансована"
