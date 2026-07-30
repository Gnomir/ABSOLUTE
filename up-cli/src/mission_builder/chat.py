"""
ZSU Mission Profile Builder — Terminal Chat Interface.
Operator describes mission in Ukrainian → profile built → firmware flashed.

Works with or without `rich` (ANSI fallback for field terminals).
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich.prompt import Prompt, Confirm
    from rich import box as _box
    _HAS_RICH = True
except ImportError:
    _HAS_RICH = False

from .parser import parse_request, _transliterate
from .profile import (
    MissionProfile, MissionType,
    MISSION_UA, DEFAULT_FHSS, DEFAULT_PLAN, DEFAULT_HOPS,
)
from .templates import TEMPLATES, list_templates

# Default profiles storage relative to up-cli root
_DEFAULT_PROFILES_DIR = Path(__file__).parent.parent.parent / "profiles"

# ── Output helpers ─────────────────────────────────────────────────────────────

def _con() -> "Console | None":
    return Console() if _HAS_RICH else None


def _print(con, text: str, style: str = "") -> None:
    if con and _HAS_RICH:
        con.print(text, style=style or None)
    else:
        import re
        clean = re.sub(r'\[/?[^\]]+\]', '', text)
        print(clean)


def _rule(con, title: str = "") -> None:
    if con and _HAS_RICH:
        con.rule(title)
    else:
        label = f"  {title}  " if title else ""
        print(f"\n{'─' * 20}{label}{'─' * 20}")


def _ask(prompt: str, default: str = "", choices: Optional[list[str]] = None) -> str:
    if _HAS_RICH:
        return Prompt.ask(prompt, default=default or None, choices=choices)  # type: ignore[arg-type]
    choice_hint = f" ({'/'.join(choices)})" if choices else ""
    default_hint = f" [{default}]" if default else ""
    while True:
        raw = input(f"{prompt}{choice_hint}{default_hint}: ").strip()
        ans = raw or default
        if choices and ans not in choices:
            print(f"  ! Оберіть: {', '.join(choices)}")
            continue
        return ans


def _ua_confirm(prompt: str, default: bool = True) -> bool:
    hint = "Т/н" if default else "т/Н"
    if _HAS_RICH:
        return Confirm.ask(prompt, default=default)
    while True:
        raw = input(f"{prompt} [{hint}]: ").strip().lower()
        if not raw:
            return default
        if raw in ("т", "y", "yes", "так", "д"):
            return True
        if raw in ("н", "n", "no", "ні"):
            return False


# ── Banner ─────────────────────────────────────────────────────────────────────

_BANNER_TEXT = """\
  ██████╗ ███████╗██╗   ██╗    ███╗   ███╗██████╗
  ╚══███╔╝██╔════╝██║   ██║    ████╗ ████║██╔══██╗
    ███╔╝ ███████╗██║   ██║    ██╔████╔██║██████╔╝
   ███╔╝  ╚════██║██║   ██║    ██║╚██╔╝██║██╔═══╝
  ███████╗███████║╚██████╔╝    ██║ ╚═╝ ██║██║
  ╚══════╝╚══════╝ ╚═════╝     ╚═╝     ╚═╝╚═╝

  Mission Profile Builder — ZSU Edition v1.0
  Powered by A.B.S.O.L.U.T.E. RealityForge Ω-7 MAXIMA
  60% revenue → Come Back Alive Foundation
"""


def _show_banner(con) -> None:
    if con and _HAS_RICH:
        con.print(Panel(_BANNER_TEXT, style="bold green", box=_box.DOUBLE))
    else:
        print("=" * 60)
        print(_BANNER_TEXT)
        print("=" * 60)


# ── Profile summary table ──────────────────────────────────────────────────────

def _show_profile(con, p: MissionProfile) -> None:
    arm = "СТРОГИЙ ✓" if p.arm_permit_strict else "ТЕСТ (relaxed)"
    rows = [
        ("Підрозділ",        p.unit_id),
        ("Місія",            f"{p.mission_ua} ({p.mission_type.value})"),
        ("Сектор",           p.sector),
        ("Шаблон дрона",     p.drone_plan),
        ("FHSS діапазон",    f"{p.fhss_band_mhz:.0f} МГц / {p.hop_count} хопів"),
        ("Кількість дронів", str(p.swarm_size)),
        ("ARM_PERMIT",       arm),
        ("Abort on fail",    "ТАК" if p.abort_on_fail else "НІ"),
        ("Оператор",         p.operator_id),
        ("Створено",         p.created),
        ("Хеш профілю",      p.profile_hash),
    ]
    if p.notes:
        rows.append(("Нотатки", p.notes))

    if con and _HAS_RICH:
        t = Table(box=_box.ROUNDED, show_header=False, padding=(0, 1))
        t.add_column("Поле", style="bold cyan", width=22)
        t.add_column("Значення", style="white")
        for k, v in rows:
            t.add_row(k, v)
        con.print(Panel(t, title="[bold yellow]Профіль місії[/bold yellow]",
                        border_style="yellow"))
    else:
        print("\n" + "─" * 54)
        print("  ПРОФІЛЬ МІСІЇ")
        print("─" * 54)
        for k, v in rows:
            print(f"  {k:<22} {v}")
        print("─" * 54 + "\n")


# ── Mission type menu ──────────────────────────────────────────────────────────

_TYPE_MENU = [
    (MissionType.STRIKE,    "FPV Ударна група"),
    (MissionType.RECON,     "Розвідка / спостереження"),
    (MissionType.RELAY,     "Вузол ретрансляції"),
    (MissionType.ARTY,      "Артилерійський коригувальник"),
    (MissionType.LOGISTICS, "Логістика / постачання"),
]


def _select_mission_type(con) -> MissionType:
    _rule(con, "ТИП МІСІЇ")
    for i, (_, name) in enumerate(_TYPE_MENU, 1):
        _print(con, f"  {i}) {name}")
    choices = [str(i) for i in range(1, len(_TYPE_MENU) + 1)]
    ans = _ask("\n  Ваш вибір", default="1", choices=choices)
    return _TYPE_MENU[int(ans) - 1][0]


# ── Template browser ───────────────────────────────────────────────────────────

def _browse_templates(con) -> Optional[dict]:
    _rule(con, "ГОТОВІ ШАБЛОНИ")
    items = list_templates()
    for i, (key, name) in enumerate(items, 1):
        desc = TEMPLATES[key]["description"]
        _print(con, f"  {i}) [bold]{name}[/bold] — {desc}")
    _print(con, f"  {len(items)+1}) Без шаблону (заповнити вручну)")
    choices = [str(i) for i in range(1, len(items) + 2)]
    ans = _ask("\n  Ваш вибір", default=str(len(items) + 1), choices=choices)
    idx = int(ans) - 1
    if idx >= len(items):
        return None
    return TEMPLATES[items[idx][0]]


# ── Drone flash runner ─────────────────────────────────────────────────────────

def _flash_single_drone(
    con,
    plan_name: str,
    drone_num: int,
    total: int,
    simulation: bool,
) -> bool:
    """Flash one drone and return arm_permit result."""
    try:
        import sys as _sys
        from pathlib import Path as _Path
        _sys.path.insert(0, str(_Path(__file__).parent.parent))
        from drone_profile.drone_profile import (
            DroneFlasher,
            PLAN_FPV_KIT, PLAN_MAVIC_TYPE, PLAN_BAYRAKTAR_TYPE,
        )
    except ImportError as exc:
        _print(con, f"  [red]✗ drone_profile недоступний: {exc}[/red]")
        return False

    plans = {
        "PLAN_FPV_KIT":        PLAN_FPV_KIT,
        "PLAN_MAVIC_TYPE":     PLAN_MAVIC_TYPE,
        "PLAN_BAYRAKTAR_TYPE": PLAN_BAYRAKTAR_TYPE,
    }
    plan = plans.get(plan_name, PLAN_FPV_KIT)

    _rule(con, f"Дрон {drone_num}/{total}")
    fw_map = {s.chip_id: b"AQPU\x01" + b"\xaa" * 251 for s in plan.steps}
    flasher = DroneFlasher(firmware_map=fw_map, simulation=simulation)
    report = flasher.execute(plan)

    for step in report.steps:
        role = step.role.value.upper()
        if step.flash_ok:
            verified_tag = " [aqpu_verified=✓]" if step.aqpu_verified else ""
            _print(con, f"  [green]✓[/green] {role:<24} flash=OK{verified_tag}")
        else:
            err = f" ({step.error})" if step.error else ""
            _print(con, f"  [red]✗[/red] {role:<24} flash=FAIL{err}")

    if report.arm_permit:
        _print(con, "  [bold green]ARM_PERMIT: ✓ ДОЗВОЛЕНО — дрон готовий до вильоту[/bold green]")
    else:
        reason = f" | {report.abort_reason}" if report.abort_reason else ""
        _print(con, f"  [bold red]ARM_PERMIT: ✗ ЗАБЛОКОВАНО{reason}[/bold red]")

    return report.arm_permit


# ── Main chat entrypoint ───────────────────────────────────────────────────────

def run_chat(
    profiles_dir: Path = _DEFAULT_PROFILES_DIR,
    simulation: bool = True,
) -> MissionProfile:
    """
    Run the interactive ZSU Mission Profile Builder chat.

    Parameters
    ----------
    profiles_dir : Path
        Directory where YAML/JSON profiles are saved.
    simulation : bool
        If True, flash is simulated (no hardware needed).

    Returns
    -------
    MissionProfile
        The profile that was built (and optionally saved/flashed).
    """
    con = _con()
    _show_banner(con)

    # ── Step 0: operator ID ───────────────────────────────────────────────────
    operator_id = _ask("  ID оператора", default="UA-OPS-001")
    _print(con, f"\n  [dim]Вітаємо, {operator_id}. Система готова.[/dim]\n")

    # ── Step 1: use template or free input? ────────────────────────────────────
    use_template = _ua_confirm("  Використати готовий шаблон?", default=True)

    template: Optional[dict] = None
    if use_template:
        template = _browse_templates(con)

    # ── Step 2: free-form mission description ──────────────────────────────────
    _rule(con, "ОПИС МІСІЇ")
    _print(con, "  [dim]Опишіть завдання підрозділу одним реченням.[/dim]")
    _print(con, "  [dim]Приклади:[/dim]")
    _print(con, "  [dim]  «FPV ударна група сектор Б7 430 МГц»[/dim]")
    _print(con, "  [dim]  «розвідка сектор А3 868 МГц 4 дрони»[/dim]")
    _print(con, "  [dim]  Або натисніть Enter, щоб заповнити поля окремо.[/dim]\n")

    raw = input("  > ").strip()
    parsed: dict = parse_request(raw) if raw else {}

    if parsed:
        _print(con, f"\n  [dim]Розпізнано з тексту:[/dim]")
        for k, v in parsed.items():
            _print(con, f"    [cyan]{k}[/cyan] = {v}")
        print()

    # ── Step 3: merge template → parsed → interactive fill ─────────────────────
    # template has lower priority than parsed
    base: dict = {}
    if template:
        base.update(template)
    base.update(parsed)

    # Mission type
    if "mission_type" not in base:
        base["mission_type"] = _select_mission_type(con)
    mission_type: MissionType = base["mission_type"]

    # Sector
    if "sector" not in base:
        raw_sector = _ask("  Сектор (наприклад A3, Б7, Г12)", default="A1")
        import re
        m = re.match(
            r'([A-Za-zА-ЯҐЄІЇа-яґєії]{1,2})(\d{1,3})',
            raw_sector.strip()
        )
        if m:
            base["sector"] = (_transliterate(m.group(1)) + m.group(2)).upper()
        else:
            base["sector"] = raw_sector.strip().upper()
    sector: str = base["sector"]

    # Unit ID
    default_uid = f"UA-{mission_type.value.upper()[:3]}-{sector}"
    unit_id = _ask("  ID підрозділу", default=default_uid)

    # Swarm size
    if "swarm_size" not in base:
        sz_raw = _ask("  Кількість дронів у рої [1–16]", default="1")
        base["swarm_size"] = int(sz_raw) if sz_raw.isdigit() else 1
    swarm_size = max(1, min(16, int(base["swarm_size"])))

    # FHSS
    default_fhss = str(int(base.get("fhss_band_mhz") or DEFAULT_FHSS[mission_type]))
    fhss_raw = _ask("  FHSS частота МГц (430 / 868 / 915)", default=default_fhss)
    fhss_band = float(fhss_raw) if fhss_raw.isdigit() else DEFAULT_FHSS[mission_type]

    # Drone plan
    drone_plan: str = str(base.get("drone_plan") or DEFAULT_PLAN[mission_type])

    # ARM_PERMIT
    arm_strict: bool = bool(base.get("arm_permit_strict", True))
    if "arm_permit_strict" not in parsed and "arm_permit_strict" not in (template or {}):
        arm_strict = _ua_confirm("  ARM_PERMIT строгий режим?", default=True)

    # Hop count
    hop_count: int = int(base.get("hop_count") or DEFAULT_HOPS[mission_type])
    if not arm_strict:
        hop_count = min(hop_count, 200)

    # Notes
    notes_default = str(base.get("notes", ""))
    notes = _ask("  Нотатки (опціонально)", default=notes_default)

    # ── Step 4: build + show profile ──────────────────────────────────────────
    profile = MissionProfile(
        unit_id=unit_id,
        mission_type=mission_type,
        sector=sector,
        drone_plan=drone_plan,
        fhss_band_mhz=fhss_band,
        hop_count=hop_count,
        swarm_size=swarm_size,
        arm_permit_strict=arm_strict,
        abort_on_fail=arm_strict,
        operator_id=operator_id,
        notes=notes,
    )

    _rule(con)
    _show_profile(con, profile)

    # ── Step 5: save ───────────────────────────────────────────────────────────
    if _ua_confirm("\n  Зберегти профіль?", default=True):
        saved_path = profile.save(profiles_dir)
        _print(con, f"  [green]✓ Профіль збережено:[/green] {saved_path}")

    # ── Step 6: flash ──────────────────────────────────────────────────────────
    mode_label = "[SIM]" if simulation else "[REAL SWD/UART]"
    if not _ua_confirm(f"\n  Розпочати прошивку {mode_label} зараз?", default=True):
        _print(con, "\n  [dim]Прошивку відкладено. Профіль збережено для подальшого використання.[/dim]")
        return profile

    success_count = 0
    for i in range(1, swarm_size + 1):
        if swarm_size > 1:
            input(f"\n  Підключіть дрон {i}/{swarm_size} і натисніть Enter...")
        ok = _flash_single_drone(con, drone_plan, i, swarm_size, simulation=simulation)
        if ok:
            success_count += 1

    # ── Step 7: mission summary ────────────────────────────────────────────────
    _rule(con, "ПІДСУМОК")
    if success_count == swarm_size:
        _print(con,
               f"  [bold green]✓ Всі {swarm_size}/{swarm_size} дронів прошито успішно.[/bold green]")
        _print(con, f"  [green]Підрозділ {unit_id} готовий до місії.[/green]")
    else:
        _print(con,
               f"  [bold yellow]! {success_count}/{swarm_size} дронів прошито успішно.[/bold yellow]")
        _print(con, "  [yellow]Перевірте несправні апарати перед вильотом.[/yellow]")

    return profile
