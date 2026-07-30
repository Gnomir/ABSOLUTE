"""
Pre-built mission templates for common ZSU unit types.
An operator can load a template as starting point, then adjust.
"""
from __future__ import annotations

from .profile import MissionType

# Each template provides default values that MissionProfile.defaults_for() can override.
TEMPLATES: dict[str, dict] = {
    "fpv_strike": {
        "name":              "FPV Ударна група",
        "description":       "Стандартний FPV рій для ударних місій. Строгий ARM_PERMIT, 3-чіповий комплект.",
        "mission_type":      MissionType.STRIKE,
        "drone_plan":        "PLAN_FPV_KIT",
        "fhss_band_mhz":    430.0,
        "hop_count":         400,
        "arm_permit_strict": True,
        "abort_on_fail":     True,
        "notes":             "Використовувати на відстані до 5 км від лінії зіткнення.",
    },
    "recon_mavic": {
        "name":              "Розвідка / БПЛА-спостереження",
        "description":       "Розвідувальний профіль. Довший діапазон, тихіший hop-rate, 868 МГц.",
        "mission_type":      MissionType.RECON,
        "drone_plan":        "PLAN_MAVIC_TYPE",
        "fhss_band_mhz":    868.0,
        "hop_count":         300,
        "arm_permit_strict": True,
        "abort_on_fail":     True,
        "notes":             "Передавати координати кожні 30 сек. Не заходити за 3 км від ППО.",
    },
    "relay_node": {
        "name":              "Вузол ретрансляції",
        "description":       "Статичний або повільний вузол mesh-мережі. 915 МГц для мінімальних перешкод.",
        "mission_type":      MissionType.RELAY,
        "drone_plan":        "PLAN_MAVIC_TYPE",
        "fhss_band_mhz":    915.0,
        "hop_count":         200,
        "arm_permit_strict": True,
        "abort_on_fail":     True,
        "notes":             "Висота висіння: 80–120 м. Батарея: мінімум 40% перед позиціюванням.",
    },
    "arty_spotter": {
        "name":              "Артилерійський коригувальник",
        "description":       "Коригування вогню з повітря. BDA-інтеграція, великий апарат.",
        "mission_type":      MissionType.ARTY,
        "drone_plan":        "PLAN_BAYRAKTAR_TYPE",
        "fhss_band_mhz":    430.0,
        "hop_count":         400,
        "arm_permit_strict": True,
        "abort_on_fail":     True,
        "notes":             "Координати в форматі BDA MGRS. Коригування через окремий захищений канал.",
    },
    "logistics": {
        "name":              "Логістика / Постачання",
        "description":       "Вантажні місії. ARM_PERMIT relaxed для прискорення обороту.",
        "mission_type":      MissionType.LOGISTICS,
        "drone_plan":        "PLAN_MAVIC_TYPE",
        "fhss_band_mhz":    868.0,
        "hop_count":         200,
        "arm_permit_strict": False,
        "abort_on_fail":     False,
        "notes":             "Вантаж до 2 кг. Маршрут узгодити з оператором повітряного простору.",
    },
    "test_bench": {
        "name":              "Тестовий стенд (без заліза)",
        "description":       "Для відпрацювання процедур прошивки без реального дрона. Simulation mode.",
        "mission_type":      MissionType.STRIKE,
        "drone_plan":        "PLAN_FPV_KIT",
        "fhss_band_mhz":    430.0,
        "hop_count":         100,
        "arm_permit_strict": False,
        "abort_on_fail":     False,
        "notes":             "SIMULATION MODE. Реальний чіп не потрібен. Тільки для навчання операторів.",
    },
}

TEMPLATE_KEYS = list(TEMPLATES.keys())


def get_template(key: str) -> dict | None:
    return TEMPLATES.get(key)


def list_templates() -> list[tuple[str, str]]:
    return [(k, v["name"]) for k, v in TEMPLATES.items()]
