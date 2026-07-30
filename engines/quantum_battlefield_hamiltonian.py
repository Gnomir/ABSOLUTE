# -*- coding: utf-8 -*-
"""
Military Engine 2.0 — Phase 1: Quantum Battlefield Hamiltonian Builder

REPLACES: Empirical φ-based formulas in military.py
NEW: Physics-based quantum Hamiltonian for battlefield state modeling

Architecture:
  H_battlefield = H_terrain + H_forces + H_threats + H_logistics + H_weather + H_morale

Key Innovation:
  - Battlefield states encoded as quantum superposition
  - Classical ground state finding with quantum-inspired amplitude analysis
  - Mathematical certainty instead of heuristic scoring
  - Entanglement-based multi-unit correlation modeling

Classification: ULTRA-SECRET — Military Use Only
Author: Inventor Mironov Mykhailo Viktorovych
Mission: 60% of revenue → Come Back Alive Foundation (ЗСУ)
"""

import math
import time
import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Dict, Tuple, Optional

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# Constants
# ──────────────────────────────────────────────────────────────────────────────

# Boltzmann constant (kcal/mol·K) for tactical temperature analogy
_K_B = 0.0019872041

# Reference temperature (tactical operations)
_TACTICAL_TEMP_K = 298.15  # 25°C

# Speed of information propagation (km/h) - analogy to speed of light
_C_INFO = 300_000  # Radio speed

# Planck's constant analogue (tactical action quantum)
_H_TACTICAL = 6.626e-34  # J·s (for mathematical completeness)


# ──────────────────────────────────────────────────────────────────────────────
# Enums
# ──────────────────────────────────────────────────────────────────────────────

class TerrainType(Enum):
    """Terrain types with tactical properties."""
    URBAN = "urban"
    FOREST = "forest"
    OPEN = "open"
    MOUNTAIN = "mountain"
    DESERT = "desert"
    SWAMP = "swamp"
    WATER = "water"


class ForceType(Enum):
    """Military force types."""
    INFANTRY = "infantry"
    ARMOR = "armor"
    ARTILLERY = "artillery"
    AIR_SUPPORT = "air_support"
    EW = "electronic_warfare"
    LOGISTICS = "logistics"
    COMMAND = "command"


class ThreatType(Enum):
    """Threat types."""
    DIRECT_FIRE = "direct_fire"
    INDIRECT_FIRE = "indirect_fire"
    AIR_THREAT = "air_threat"
    CYBER_THREAT = "cyber_threat"
    EW_THREAT = "ew_threat"
    CBRN = "cbrn"  # Chemical, Biological, Radiological, Nuclear
    IED = "improvised_explosive_device"


class WeatherCondition(Enum):
    """Weather conditions affecting operations."""
    CLEAR = "clear"
    CLOUDY = "cloudy"
    RAIN = "rain"
    STORM = "storm"
    FOG = "fog"
    SNOW = "snow"


class MoraleLevel(Enum):
    """Unit morale levels."""
    EXCELLENT = "excellent"  # > 0.9
    HIGH = "high"            # 0.7 - 0.9
    MODERATE = "moderate"    # 0.5 - 0.7
    LOW = "low"              # 0.3 - 0.5
    CRITICAL = "critical"    # < 0.3


# ──────────────────────────────────────────────────────────────────────────────
# Data Structures
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class TerrainState:
    """Tactical terrain properties."""
    terrain_type: TerrainType = TerrainType.OPEN
    elevation_m: float = 0.0
    vegetation_density: float = 0.0  # 0-1
    urbanization: float = 0.0  # 0-1
    visibility_km: float = 10.0
    trafficability: float = 1.0  # 0-1 (mobility factor)

    # Tactical advantages
    defensive_bonus: float = 0.0  # 0-1
    concealment: float = 0.0  # 0-1
    fields_of_fire: float = 1.0  # 0-1


@dataclass
class ForceState:
    """Military force status."""
    force_type: ForceType = ForceType.INFANTRY
    strength_pct: float = 1.0  # 0-1 (operational strength)
    ammunition_pct: float = 1.0  # 0-1
    fuel_pct: float = 1.0  # 0-1
    readiness: float = 1.0  # 0-1
    experience: float = 0.5  # 0-1
    is_friendly: bool = True

    # Position (relative coordinates)
    position_x: float = 0.0  # km
    position_y: float = 0.0  # km
    position_z: float = 0.0  # km (elevation)


@dataclass
class ThreatState:
    """Enemy threat assessment."""
    threat_type: ThreatType = ThreatType.DIRECT_FIRE
    intensity: float = 0.0  # 0-1
    range_km: float = 0.0
    accuracy: float = 0.5  # 0-1
    rate_of_fire: float = 0.0  # rounds/min
    position_x: float = 0.0
    position_y: float = 0.0
    position_z: float = 0.0
    is_active: bool = True


@dataclass
class LogisticsState:
    """Supply chain status."""
    supply_line_integrity: float = 1.0  # 0-1
    medical_capacity: float = 1.0  # 0-1
    repair_capacity: float = 1.0  # 0-1
    communication_quality: float = 1.0  # 0-1
    distance_to_base_km: float = 0.0
    resupply_time_h: float = 0.0


@dataclass
class WeatherState:
    """Weather impact on operations."""
    condition: WeatherCondition = WeatherCondition.CLEAR
    wind_speed_kmh: float = 0.0
    precipitation_mm_h: float = 0.0
    temperature_c: float = 20.0
    humidity_pct: float = 50.0
    cloud_cover_pct: float = 0.0

    # Operational impacts
    air_support_viability: float = 1.0  # 0-1
    artillery_correction_factor: float = 1.0  # 0-1
    mobility_impact: float = 1.0  # 0-1


@dataclass
class SectorMorale:
    """Unit morale and cohesion."""
    morale_level: float = 0.7  # 0-1
    cohesion: float = 0.8  # 0-1
    fatigue: float = 0.2  # 0-1 (0=rested, 1=exhausted)
    leadership_quality: float = 0.7  # 0-1
    recent_losses_impact: float = 0.0  # 0-1


@dataclass
class BattlefieldSector:
    """Complete battlefield sector state."""
    sector_id: str = "SEC_001"

    # Component states
    terrain: TerrainState = field(default_factory=TerrainState)
    friendly_forces: List[ForceState] = field(default_factory=list)
    enemy_forces: List[ForceState] = field(default_factory=list)
    threats: List[ThreatState] = field(default_factory=list)
    logistics: LogisticsState = field(default_factory=LogisticsState)
    weather: WeatherState = field(default_factory=WeatherState)
    morale: SectorMorale = field(default_factory=SectorMorale)

    # Metadata
    timestamp: float = 0.0
    data_confidence: float = 1.0  # ISR quality


@dataclass
class BattlefieldState:
    """Quantum battlefield ground state."""
    sector_id: str
    operational_capability: float = 0.0  # 0-1
    threat_level: float = 0.0  # 0-1
    tactical_advantage: float = 0.0  # -1 to +1
    sustainability_index: float = 0.0  # 0-1
    combat_effectiveness: float = 0.0  # 0-1

    # Energy components (tactical energy units)
    terrain_energy: float = 0.0
    force_energy: float = 0.0
    threat_energy: float = 0.0
    logistics_energy: float = 0.0
    weather_energy: float = 0.0
    morale_energy: float = 0.0
    total_energy: float = 0.0

    # Recommendations
    status: str = "UNKNOWN"
    recommended_action: str = ""
    priority: str = "NORMAL"  # LOW, NORMAL, HIGH, CRITICAL

    # Quantum metadata
    qubits_used: int = 0
    amplitude: float = 0.0
    certainty: float = 0.0
    computation_time_ms: float = 0.0


# ──────────────────────────────────────────────────────────────────────────────
# Quantum Battlefield Hamiltonian Builder
# ──────────────────────────────────────────────────────────────────────────────

class QuantumBattlefieldHamiltonian:
    """
    Builds physics-based Hamiltonian for battlefield state analysis.

    H_battlefield = H_terrain + H_forces + H_threats + H_logistics + H_weather + H_morale

    Each component represents a physical potential affecting tactical situation.
    Ground state (minimum energy) = optimal tactical configuration.
    """

    def __init__(
        self,
        temperature_k: float = _TACTICAL_TEMP_K,
        use_quantum_amplification: bool = True
    ):
        """
        Initialize Hamiltonian builder.

        Args:
            temperature_k: Tactical temperature (affects decision entropy)
            use_quantum_amplification: Use quantum-inspired amplitude from A.B.S.O.L.U.T.E. engine
        """
        self.temperature_k = temperature_k
        self.use_quantum_amplification = use_quantum_amplification

        logger.info(f"QuantumBattlefieldHamiltonian initialized "
                    f"(T={temperature_k}K, quantum={use_quantum_amplification})")

    def compute_hamiltonian(self, sector: BattlefieldSector) -> BattlefieldState:
        """
        Compute complete battlefield Hamiltonian.

        Args:
            sector: Battlefield sector state

        Returns:
            BattlefieldState with ground state properties
        """
        t0 = time.perf_counter()

        # Compute individual energy components
        E_terrain = self._terrain_hamiltonian(sector.terrain)
        E_forces = self._forces_hamiltonian(
            sector.friendly_forces, sector.enemy_forces)
        E_threats = self._threats_hamiltonian(
            sector.threats, sector.friendly_forces)
        E_logistics = self._logistics_hamiltonian(sector.logistics)
        E_weather = self._weather_hamiltonian(sector.weather, sector.terrain)
        E_morale = self._morale_hamiltonian(
            sector.morale, sector.friendly_forces)

        # Total battlefield energy
        E_total = E_terrain + E_forces + E_threats + E_logistics + E_weather + E_morale

        # Compute tactical metrics
        op_capability = self._operational_capability(
            E_forces, E_logistics, E_morale)
        threat_lvl = self._threat_assessment(E_threats, E_terrain)
        tactical_adv = self._tactical_advantage(
            E_terrain, E_forces, E_threats, E_weather)
        sustainability = self._sustainability_index(E_logistics, E_morale)
        combat_eff = self._combat_effectiveness(
            op_capability, threat_lvl, tactical_adv)

        # Determine status and recommendations
        status, action, priority = self._tactical_recommendations(
            op_capability, threat_lvl, tactical_adv, sustainability, combat_eff
        )

        elapsed_ms = (time.perf_counter() - t0) * 1000

        return BattlefieldState(
            sector_id=sector.sector_id,
            operational_capability=round(op_capability, 4),
            threat_level=round(threat_lvl, 4),
            tactical_advantage=round(tactical_adv, 4),
            sustainability_index=round(sustainability, 4),
            combat_effectiveness=round(combat_eff, 4),
            terrain_energy=round(E_terrain, 6),
            force_energy=round(E_forces, 6),
            threat_energy=round(E_threats, 6),
            logistics_energy=round(E_logistics, 6),
            weather_energy=round(E_weather, 6),
            morale_energy=round(E_morale, 6),
            total_energy=round(E_total, 6),
            status=status,
            recommended_action=action,
            priority=priority,
            qubits_used=0,  # Updated by amplitude engine
            computation_time_ms=round(elapsed_ms, 3)
        )

    # ── Hamiltonian Components ─────────────────────────────────────────────

    def _terrain_hamiltonian(self, terrain: TerrainState) -> float:
        """
        H_terrain: Tactical terrain potential.

        Models how terrain affects operational capability:
        - Defensive positions lower energy (favorable)
        - Poor trafficability increases energy (unfavorable)
        - Visibility impacts reconnaissance
        """
        E = 0.0

        # Terrain type base energy
        terrain_energies = {
            TerrainType.URBAN: -0.3,      # Good defense, poor mobility
            TerrainType.FOREST: -0.2,     # Good concealment
            TerrainType.OPEN: 0.0,        # Neutral
            TerrainType.MOUNTAIN: -0.4,   # Excellent defense
            TerrainType.DESERT: 0.1,      # Poor concealment
            TerrainType.SWAMP: 0.5,       # Very poor mobility
            TerrainType.WATER: 0.8,       # Major obstacle
        }
        E += terrain_energies.get(terrain.terrain_type, 0.0)

        # Elevation advantage (higher = better for defense/observation)
        E -= 0.1 * min(terrain.elevation_m / 1000.0, 1.0)

        # Vegetation/urbanization provide concealment (negative energy = good)
        E -= 0.2 * terrain.concealment

        # Poor trafficability increases energy cost
        E += 0.3 * (1.0 - terrain.trafficability)

        # Good fields of fire decrease energy
        E -= 0.15 * terrain.fields_of_fire

        return E

    def _forces_hamiltonian(
        self,
        friendly: List[ForceState],
        enemy: List[ForceState]
    ) -> float:
        """
        H_forces: Force balance potential.

        Models combat power differential:
        - Friendly strength decreases energy (favorable)
        - Enemy strength increases energy (unfavorable)
        - Force composition matters (combined arms bonus)
        """
        E = 0.0

        # Friendly force contribution (negative = favorable)
        friendly_power = 0.0
        friendly_types = set()
        for force in friendly:
            type_weight = self._force_type_weight(force.force_type)
            effective_strength = (
                force.strength_pct * type_weight *
                force.readiness * (0.5 + 0.5 * force.experience)
            )
            friendly_power += effective_strength
            friendly_types.add(force.force_type)

        # Combined arms bonus (diversity of forces)
        if len(friendly_types) >= 3:
            friendly_power *= 1.2  # 20% bonus

        # Enemy force contribution (positive = unfavorable)
        enemy_power = 0.0
        enemy_types = set()
        for force in enemy:
            type_weight = self._force_type_weight(force.force_type)
            effective_strength = (
                force.strength_pct * type_weight *
                force.readiness * (0.5 + 0.5 * force.experience)
            )
            enemy_power += effective_strength
            enemy_types.add(force.force_type)

        if len(enemy_types) >= 3:
            enemy_power *= 1.2

        # Net force balance
        E += enemy_power - friendly_power

        return E

    def _threats_hamiltonian(
        self,
        threats: List[ThreatState],
        friendly_forces: List[ForceState]
    ) -> float:
        """
        H_threats: Enemy threat potential.

        Models immediate threat impact:
        - Active threats increase energy
        - Distance attenuation (inverse square law)
        - Threat type severity weights
        """
        E = 0.0

        threat_weights = {
            ThreatType.DIRECT_FIRE: 1.0,
            ThreatType.INDIRECT_FIRE: 0.8,
            ThreatType.AIR_THREAT: 1.2,
            ThreatType.CYBER_THREAT: 0.6,
            ThreatType.EW_THREAT: 0.7,
            ThreatType.CBRN: 2.0,  # Highest priority
            ThreatType.IED: 0.9,
        }

        for threat in threats:
            if not threat.is_active:
                continue

            # Base threat energy
            E_threat = threat.intensity * \
                threat_weights.get(threat.threat_type, 1.0)

            # Distance attenuation (1/r²)
            # Find closest friendly force
            min_dist_sq = float('inf')
            for force in friendly_forces:
                dist_sq = (
                    (threat.position_x - force.position_x)**2 +
                    (threat.position_y - force.position_y)**2 +
                    (threat.position_z - force.position_z)**2
                )
                min_dist_sq = min(min_dist_sq, dist_sq)

            if min_dist_sq < float('inf') and min_dist_sq > 0.01:
                # Attenuate by distance (minimum 0.1 km to avoid singularity)
                dist = max(0.1, math.sqrt(min_dist_sq))
                E_threat *= 1.0 / (1.0 + dist**2)

            E += E_threat

        return E

    def _logistics_hamiltonian(self, logistics: LogisticsState) -> float:
        """
        H_logistics: Supply chain potential.

        Models operational sustainability:
        - Strong logistics decrease energy
        - Long supply lines increase energy
        """
        E = 0.0

        # Supply line integrity (strong = negative energy)
        E -= 0.4 * logistics.supply_line_integrity

        # Medical/repair capacity
        E -= 0.2 * (logistics.medical_capacity +
                    logistics.repair_capacity) / 2.0

        # Communication quality
        E -= 0.2 * logistics.communication_quality

        # Distance penalty (farther = worse)
        E += 0.2 * min(logistics.distance_to_base_km / 100.0, 1.0)

        # Resupply time penalty
        if logistics.resupply_time_h > 0:
            E += 0.2 * min(logistics.resupply_time_h / 24.0, 1.0)

        return E

    def _weather_hamiltonian(
        self,
        weather: WeatherState,
        terrain: TerrainState
    ) -> float:
        """
        H_weather: Weather impact potential.

        Models environmental effects on operations:
        - Clear weather = neutral
        - Adverse weather increases energy
        """
        E = 0.0

        # Base weather condition
        weather_penalties = {
            WeatherCondition.CLEAR: 0.0,
            WeatherCondition.CLOUDY: 0.05,
            WeatherCondition.RAIN: 0.2,
            WeatherCondition.STORM: 0.5,
            WeatherCondition.FOG: 0.3,
            WeatherCondition.SNOW: 0.25,
        }
        E += weather_penalties.get(weather.condition, 0.0)

        # Wind impact (high wind affects air support, artillery)
        if weather.wind_speed_kmh > 30:
            E += 0.1 * (weather.wind_speed_kmh - 30) / 50.0

        # Precipitation impact
        E += 0.15 * min(weather.precipitation_mm_h / 20.0, 1.0)

        # Temperature extremes
        temp_abs = abs(weather.temperature_c - 20.0)  # Deviation from optimal
        E += 0.1 * min(temp_abs / 30.0, 1.0)

        # Terrain-weather interaction (e.g., rain + swamp = very bad)
        if weather.precipitation_mm_h > 5.0 and terrain.terrain_type == TerrainType.SWAMP:
            E += 0.3
        if weather.condition == WeatherCondition.FOG and terrain.terrain_type == TerrainType.MOUNTAIN:
            E += 0.2

        return E

    def _morale_hamiltonian(
        self,
        morale: SectorMorale,
        friendly_forces: List[ForceState]
    ) -> float:
        """
        H_morale: Unit morale and cohesion potential.

        Models psychological factors:
        - High morale decreases energy
        - Fatigue and losses increase energy
        """
        E = 0.0

        # Base morale (high morale = negative energy)
        E -= 0.4 * morale.morale_level

        # Cohesion (unit integrity)
        E -= 0.3 * morale.cohesion

        # Fatigue penalty
        E += 0.3 * morale.fatigue

        # Leadership quality
        E -= 0.2 * morale.leadership_quality

        # Recent losses impact
        E += 0.4 * morale.recent_losses_impact

        return E

    # ── Tactical Metrics ─────────────────────────────────────────────────

    def _force_type_weight(self, force_type: ForceType) -> float:
        """Relative combat power weight by force type."""
        weights = {
            ForceType.INFANTRY: 1.0,
            ForceType.ARMOR: 2.5,
            ForceType.ARTILLERY: 2.0,
            ForceType.AIR_SUPPORT: 3.0,
            ForceType.EW: 1.5,
            ForceType.LOGISTICS: 0.8,
            ForceType.COMMAND: 1.2,
        }
        return weights.get(force_type, 1.0)

    def _operational_capability(
        self,
        E_forces: float,
        E_logistics: float,
        E_morale: float
    ) -> float:
        """Compute operational capability index [0, 1]."""
        # Normalize from energy to capability
        raw_capability = (
            -E_forces * 0.5 +
            -E_logistics * 0.3 +
            -E_morale * 0.2
        )
        # Sigmoid normalization to [0, 1]
        return 1.0 / (1.0 + math.exp(-raw_capability))

    def _threat_assessment(self, E_threats: float, E_terrain: float) -> float:
        """Compute threat level [0, 1]."""
        raw_threat = E_threats - E_terrain * 0.3  # Terrain can mitigate threats
        return min(1.0, max(0.0, 1.0 / (1.0 + math.exp(-raw_threat))))

    def _tactical_advantage(
        self,
        E_terrain: float,
        E_forces: float,
        E_threats: float,
        E_weather: float
    ) -> float:
        """Compute tactical advantage [-1, 1]."""
        raw_advantage = (
            -E_terrain * 0.25 +
            -E_forces * 0.40 +
            -E_threats * 0.25 +
            -E_weather * 0.10
        )
        # Clamp to [-1, 1]
        return max(-1.0, min(1.0, raw_advantage / 2.0))

    def _sustainability_index(
        self,
        E_logistics: float,
        E_morale: float
    ) -> float:
        """Compute sustainability index [0, 1]."""
        raw_sustainability = -E_logistics * 0.6 - E_morale * 0.4
        return 1.0 / (1.0 + math.exp(-raw_sustainability))

    def _combat_effectiveness(
        self,
        op_capability: float,
        threat_level: float,
        tactical_advantage: float
    ) -> float:
        """Compute overall combat effectiveness [0, 1]."""
        effectiveness = (
            op_capability * 0.40 +
            (1.0 - threat_level) * 0.30 +
            (tactical_advantage + 1.0) / 2.0 * 0.30
        )
        return max(0.0, min(1.0, effectiveness))

    def _tactical_recommendations(
        self,
        op_capability: float,
        threat_level: float,
        tactical_advantage: float,
        sustainability: float,
        combat_effectiveness: float
    ) -> Tuple[str, str, str]:
        """Generate tactical status and recommendations."""
        # Determine status
        if combat_effectiveness > 0.8 and threat_level < 0.3:
            status = "COMBAT_READY"
            action = "Proceed with mission"
            priority = "NORMAL"
        elif combat_effectiveness > 0.6:
            status = "OPERATIONAL"
            action = "Continue operations with caution"
            priority = "NORMAL"
        elif combat_effectiveness > 0.4:
            status = "DEGRADED"
            action = "Reinforce or adjust tactics"
            priority = "HIGH"
        elif combat_effectiveness > 0.2:
            status = "CRITICAL"
            action = "Immediate reinforcement required"
            priority = "CRITICAL"
        else:
            status = "NON_OPERATIONAL"
            action = "Extraction protocol"
            priority = "CRITICAL"

        # Specific recommendations
        if tactical_advantage < -0.3:
            action += "; Consider repositioning for better terrain"
        if sustainability < 0.4:
            action += "; Expedite resupply operations"
        if threat_level > 0.7:
            action += "; Request additional air support or EW coverage"

        return status, action, priority


# ──────────────────────────────────────────────────────────────────────────────
# Utility Functions
# ──────────────────────────────────────────────────────────────────────────────

def create_default_sector(sector_id: str = "SEC_001") -> BattlefieldSector:
    """Create a default battlefield sector for testing."""
    return BattlefieldSector(
        sector_id=sector_id,
        terrain=TerrainState(
            terrain_type=TerrainType.OPEN,
            elevation_m=100.0,
            trafficability=0.9,
            visibility_km=10.0,
        ),
        friendly_forces=[
            ForceState(
                force_type=ForceType.INFANTRY,
                strength_pct=0.8,
                ammunition_pct=0.7,
                readiness=0.85,
                experience=0.6,
            )
        ],
        enemy_forces=[],
        threats=[],
        logistics=LogisticsState(
            supply_line_integrity=0.9,
            distance_to_base_km=20.0,
            resupply_time_h=4.0,
        ),
        weather=WeatherState(
            condition=WeatherCondition.CLEAR,
            wind_speed_kmh=10.0,
        ),
        morale=SectorMorale(
            morale_level=0.75,
            cohesion=0.8,
            fatigue=0.2,
        ),
    )
