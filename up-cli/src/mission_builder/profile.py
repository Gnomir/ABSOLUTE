"""
MissionProfile — YAML/JSON-serializable drone mission configuration.
Bridges natural-language operator input to DroneFlashPlan parameters.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from pathlib import Path
from typing import Optional

try:
    import yaml as _yaml
    _HAS_YAML = True
except ImportError:
    _HAS_YAML = False


class MissionType(str, Enum):
    STRIKE     = "strike"
    RECON      = "recon"
    RELAY      = "relay"
    ARTY       = "arty"
    LOGISTICS  = "logistics"


MISSION_UA = {
    MissionType.STRIKE:    "УДАРНА",
    MissionType.RECON:     "РОЗВІДКА",
    MissionType.RELAY:     "РЕТРАНСЛЯЦІЯ",
    MissionType.ARTY:      "АРТИЛЕРІЯ",
    MissionType.LOGISTICS: "ЛОГІСТИКА",
}

# Default FHSS band per mission type
DEFAULT_FHSS: dict[MissionType, float] = {
    MissionType.STRIKE:    430.0,
    MissionType.RECON:     868.0,
    MissionType.RELAY:     915.0,
    MissionType.ARTY:      430.0,
    MissionType.LOGISTICS: 868.0,
}

# Default drone plan per mission type
DEFAULT_PLAN: dict[MissionType, str] = {
    MissionType.STRIKE:    "PLAN_FPV_KIT",
    MissionType.RECON:     "PLAN_MAVIC_TYPE",
    MissionType.RELAY:     "PLAN_MAVIC_TYPE",
    MissionType.ARTY:      "PLAN_BAYRAKTAR_TYPE",
    MissionType.LOGISTICS: "PLAN_MAVIC_TYPE",
}

# Default hop count per mission type
DEFAULT_HOPS: dict[MissionType, int] = {
    MissionType.STRIKE:    400,
    MissionType.RECON:     300,
    MissionType.RELAY:     200,
    MissionType.ARTY:      400,
    MissionType.LOGISTICS: 200,
}


@dataclass
class MissionProfile:
    unit_id: str
    mission_type: MissionType
    sector: str
    drone_plan: str
    fhss_band_mhz: float
    hop_count: int
    swarm_size: int
    arm_permit_strict: bool
    abort_on_fail: bool
    operator_id: str
    created: str = field(default_factory=lambda: date.today().isoformat())
    notes: str = ""
    profile_hash: str = ""

    def __post_init__(self) -> None:
        if not self.profile_hash:
            raw = f"{self.unit_id}:{self.mission_type}:{self.sector}:{self.created}"
            self.profile_hash = hashlib.sha256(raw.encode()).hexdigest()[:16]

    @property
    def mission_ua(self) -> str:
        return MISSION_UA.get(self.mission_type, self.mission_type.value.upper())

    # ── Serialization ──────────────────────────────────────────────────────────

    def to_dict(self) -> dict:
        return {
            "unit_id":           self.unit_id,
            "mission_type":      self.mission_type.value,
            "sector":            self.sector,
            "drone_plan":        self.drone_plan,
            "fhss_band_mhz":    self.fhss_band_mhz,
            "hop_count":         self.hop_count,
            "swarm_size":        self.swarm_size,
            "arm_permit_strict": self.arm_permit_strict,
            "abort_on_fail":     self.abort_on_fail,
            "operator_id":       self.operator_id,
            "created":           self.created,
            "notes":             self.notes,
            "profile_hash":      self.profile_hash,
        }

    def save(self, profiles_dir: Path) -> Path:
        profiles_dir.mkdir(parents=True, exist_ok=True)
        d = self.to_dict()
        if _HAS_YAML:
            path = profiles_dir / f"{self.unit_id}.yaml"
            with open(path, "w", encoding="utf-8") as f:
                _yaml.dump(d, f, allow_unicode=True,
                           default_flow_style=False, sort_keys=False)
        else:
            path = profiles_dir / f"{self.unit_id}.json"
            with open(path, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=2)
        return path

    @classmethod
    def load(cls, path: Path) -> "MissionProfile":
        with open(path, encoding="utf-8") as f:
            if path.suffix in (".yaml", ".yml"):
                if not _HAS_YAML:
                    raise ImportError("pyyaml is required to load .yaml profiles — pip install pyyaml")
                d = _yaml.safe_load(f)
            else:
                d = json.load(f)
        d["mission_type"] = MissionType(d["mission_type"])
        return cls(**d)

    @classmethod
    def list_profiles(cls, profiles_dir: Path) -> list[Path]:
        if not profiles_dir.exists():
            return []
        exts = {".yaml", ".yml", ".json"}
        return sorted(
            [p for p in profiles_dir.iterdir() if p.suffix in exts],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )

    @classmethod
    def defaults_for(
        cls,
        mission_type: MissionType,
        unit_id: str,
        sector: str,
        operator_id: str,
        swarm_size: int = 1,
    ) -> "MissionProfile":
        return cls(
            unit_id=unit_id,
            mission_type=mission_type,
            sector=sector,
            drone_plan=DEFAULT_PLAN[mission_type],
            fhss_band_mhz=DEFAULT_FHSS[mission_type],
            hop_count=DEFAULT_HOPS[mission_type],
            swarm_size=swarm_size,
            arm_permit_strict=True,
            abort_on_fail=True,
            operator_id=operator_id,
        )
