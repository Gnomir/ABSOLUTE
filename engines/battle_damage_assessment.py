# -*- coding: utf-8 -*-
"""
Military Engine 2.0 — Phase 3: Battle Damage Assessment 2.0

REPLACES: Empirical 4D lattice formula in military.py (_assess_sector)
NEW: Physics-based BDA using quantum battlefield state evolution

Architecture:
  1. Current state → Quantum evolution → Ground state
  2. Compare pre/post damage states
  3. Compute damage differential using quantum certainty
  4. Generate actionable recommendations with quantum-inspired confidence metrics

VITA 1.0 (OLD):
  det = φ·x² + y² + z² - w  # Empirical magic formula

VITA 2.0 (NEW):
  ΔE = E_damaged - E_undamaged  # Physical energy differential
  Δcapability = capability_undamaged - capability_damaged
  certainty = amplitude²  # Quantum mathematical certainty

Classification: ULTRA-SECRET — Military Use Only
Author: Inventor Mironov Mykhailo Viktorovych
Mission: 60% of revenue → Come Back Alive Foundation (ЗСУ)
"""

import math
import time
import logging
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass

from .quantum_battlefield_hamiltonian import (
    BattlefieldSector,
    BattlefieldState,
    ForceState,
    ForceType,
    ThreatState,
    ThreatType,
    TerrainType,
    LogisticsState,
    SectorMorale,
)
from .quantum_battlefield_evolver import (
    QuantumBattlefieldEvolver,
    BattlefieldEvolutionResult,
    TacticalScenario,
)

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# Data Structures
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class DamageReport:
    """Battle damage assessment for a single sector."""
    sector_id: str

    # Pre-damage state
    pre_damage_capability: float = 0.0
    pre_damage_threat: float = 0.0
    pre_damage_energy: float = 0.0

    # Post-damage state
    post_damage_capability: float = 0.0
    post_damage_threat: float = 0.0
    post_damage_energy: float = 0.0

    # Damage assessment
    capability_loss_pct: float = 0.0  # 0-100%
    energy_increase: float = 0.0  # Tactical energy change
    damage_severity: str = "NONE"  # NONE, LIGHT, MODERATE, SEVERE, CRITICAL

    # Quantum metrics
    certainty: float = 0.0  # Quantum-inspired certainty metric
    amplitude: float = 0.0

    # Recommendations
    status: str = "COMBAT_READY"
    recommended_action: str = ""
    priority: str = "NORMAL"

    # Timing
    assessment_time_ms: float = 0.0


@dataclass
class BDAResult:
    """Complete Battle Damage Assessment result."""
    assessment_id: str
    sectors_assessed: int
    overall_capability_loss: float = 0.0  # Average %
    overall_status: str = "MISSION_GO"
    sectors: List[DamageReport] = None

    # Quantum metrics
    avg_certainty: float = 0.0
    qubits_used: int = 0

    # Timing
    total_assessment_ms: float = 0.0

    def __post_init__(self):
        if self.sectors is None:
            self.sectors = []


# ──────────────────────────────────────────────────────────────────────────────
# Battle Damage Assessment Engine 2.0
# ──────────────────────────────────────────────────────────────────────────────

class BattleDamageAssessmentEngine:
    """
    Quantum-enhanced Battle Damage Assessment.

    Compares pre-damage and post-damage battlefield states using
    quantum amplitude amplification to determine exact damage impact
    with mathematical certainty.
    """

    def __init__(
        self,
        temperature_k: float = 298.15,
        use_quantum_amplification: bool = True,
        seed: int = 42
    ):
        """
        Initialize BDA engine.

        Args:
            temperature_k: Tactical temperature
            use_quantum_amplification: Use quantum-inspired amplitude from A.B.S.O.L.U.T.E. engine
            seed: Random seed for reproducibility
        """
        self.evolver = QuantumBattlefieldEvolver(
            temperature_k=temperature_k,
            use_quantum_amplification=use_quantum_amplification,
            seed=seed
        )

        logger.info(f"BattleDamageAssessmentEngine initialized "
                    f"(T={temperature_k}K, quantum={use_quantum_amplification})")

    def assess_sector_damage(
        self,
        pre_damage_sector: BattlefieldSector,
        post_damage_sector: BattlefieldSector
    ) -> DamageReport:
        """
        Assess battle damage for a single sector.

        Args:
            pre_damage_sector: State before damage
            post_damage_sector: State after damage

        Returns:
            DamageReport with detailed assessment
        """
        t0 = time.perf_counter()

        # Evolve both states to find optimal configurations
        pre_evolution = self.evolver.evolve_battlefield(
            pre_damage_sector, n_scenarios=15, perturbation_scale=0.1
        )

        post_evolution = self.evolver.evolve_battlefield(
            post_damage_sector, n_scenarios=15, perturbation_scale=0.1
        )

        # Extract ground states
        pre_state = pre_evolution.ground_state.state
        post_state = post_evolution.ground_state.state

        # Compute damage metrics
        capability_loss = (
            (pre_state.combat_effectiveness - post_state.combat_effectiveness) /
            max(0.01, pre_state.combat_effectiveness) * 100.0
        )
        capability_loss = max(0.0, min(100.0, capability_loss))

        energy_increase = post_state.total_energy - pre_state.total_energy

        # Determine damage severity
        severity = self._classify_damage_severity(
            capability_loss, energy_increase)

        # Generate recommendations
        status, action, priority = self._generate_recommendations(
            capability_loss, severity, post_state
        )

        elapsed_ms = (time.perf_counter() - t0) * 1000

        return DamageReport(
            sector_id=pre_damage_sector.sector_id,
            pre_damage_capability=round(pre_state.combat_effectiveness, 4),
            pre_damage_threat=round(pre_state.threat_level, 4),
            pre_damage_energy=round(pre_state.total_energy, 6),
            post_damage_capability=round(post_state.combat_effectiveness, 4),
            post_damage_threat=round(post_state.threat_level, 4),
            post_damage_energy=round(post_state.total_energy, 6),
            capability_loss_pct=round(capability_loss, 2),
            energy_increase=round(energy_increase, 6),
            damage_severity=severity,
            certainty=round(post_evolution.certainty, 4),
            amplitude=round(post_evolution.ground_state.amplitude, 4),
            status=status,
            recommended_action=action,
            priority=priority,
            assessment_time_ms=round(elapsed_ms, 3)
        )

    def assess_multi_sector_damage(
        self,
        pre_damage_sectors: List[BattlefieldSector],
        post_damage_sectors: List[BattlefieldSector]
    ) -> BDAResult:
        """
        Assess battle damage across multiple sectors.

        Args:
            pre_damage_sectors: Pre-damage states
            post_damage_sectors: Post-damage states

        Returns:
            BDAResult with comprehensive assessment
        """
        t0 = time.perf_counter()

        if len(pre_damage_sectors) != len(post_damage_sectors):
            raise ValueError(
                f"Mismatched sector counts: "
                f"pre={len(pre_damage_sectors)}, post={len(post_damage_sectors)}"
            )

        sector_reports = []
        total_capability_loss = 0.0
        total_certainty = 0.0
        max_qubits = 0

        for pre_sec, post_sec in zip(pre_damage_sectors, post_damage_sectors):
            report = self.assess_sector_damage(pre_sec, post_sec)
            sector_reports.append(report)

            total_capability_loss += report.capability_loss_pct
            total_certainty += report.certainty
            max_qubits = max(max_qubits, report.amplitude)

        # Overall metrics
        n_sectors = len(sector_reports)
        avg_capability_loss = total_capability_loss / n_sectors if n_sectors > 0 else 0.0
        avg_certainty = total_certainty / n_sectors if n_sectors > 0 else 0.0

        # Determine overall mission status
        critical_count = sum(
            1 for r in sector_reports if r.status == "NON_OPERATIONAL")
        operational_count = sum(1 for r in sector_reports if r.status in [
                                "COMBAT_READY", "OPERATIONAL"])

        if critical_count > n_sectors * 0.5:
            overall_status = "MISSION_ABORT"
        elif operational_count >= n_sectors * 0.6:
            overall_status = "MISSION_GO"
        else:
            overall_status = "MISSION_HOLD"

        elapsed_ms = (time.perf_counter() - t0) * 1000

        return BDAResult(
            assessment_id=f"BDA_{int(time.time())}_{id(self):08X}",
            sectors_assessed=n_sectors,
            overall_capability_loss=round(avg_capability_loss, 2),
            overall_status=overall_status,
            sectors=sector_reports,
            avg_certainty=round(avg_certainty, 4),
            qubits_used=max_qubits,
            total_assessment_ms=round(elapsed_ms, 3)
        )

    def assess_specific_damage(
        self,
        sector: BattlefieldSector,
        damage_type: str,
        damage_severity: float
    ) -> DamageReport:
        """
        Assess impact of specific damage type.

        Args:
            sector: Current sector state
            damage_type: Type of damage ('infantry_losses', 'armor_destruction', 
                        'supply_disruption', 'comms_jamming', 'artillery_strike')
            damage_severity: Severity 0-1

        Returns:
            DamageReport
        """
        import copy

        # Create damaged version
        damaged_sector = copy.deepcopy(sector)

        # Apply damage based on type
        if damage_type == 'infantry_losses':
            for force in damaged_sector.friendly_forces:
                if force.force_type == ForceType.INFANTRY:
                    force.strength_pct *= (1.0 - damage_severity)

        elif damage_type == 'armor_destruction':
            for force in damaged_sector.friendly_forces:
                if force.force_type == ForceType.ARMOR:
                    force.strength_pct *= (1.0 - damage_severity)

        elif damage_type == 'supply_disruption':
            damaged_sector.logistics.supply_line_integrity *= (
                1.0 - damage_severity)

        elif damage_type == 'comms_jamming':
            damaged_sector.logistics.communication_quality *= (
                1.0 - damage_severity)
            damaged_sector.morale.morale_level *= (1.0 - damage_severity * 0.5)

        elif damage_type == 'artillery_strike':
            # Multiple impacts
            for force in damaged_sector.friendly_forces:
                force.strength_pct *= (1.0 - damage_severity * 0.7)
                force.readiness *= (1.0 - damage_severity * 0.5)
            damaged_sector.morale.morale_level *= (1.0 - damage_severity * 0.4)
            damaged_sector.morale.recent_losses_impact = min(1.0,
                                                             damaged_sector.morale.recent_losses_impact + damage_severity * 0.6
                                                             )

        # Compare original vs damaged
        return self.assess_sector_damage(sector, damaged_sector)

    def predict_recovery_time(
        self,
        damaged_sector: BattlefieldSector,
        recovery_rate_per_hour: float = 0.05
    ) -> Dict:
        """
        Predict time to recover from damage.

        Args:
            damaged_sector: Current damaged state
            recovery_rate_per_hour: Recovery rate (fraction per hour)

        Returns:
            Recovery prediction with timeline
        """
        import copy

        # Assess current damage
        ideal_sector = copy.deepcopy(damaged_sector)
        # Restore to full strength
        for force in ideal_sector.friendly_forces:
            force.strength_pct = 1.0
            force.ammunition_pct = 1.0
            force.fuel_pct = 1.0
            force.readiness = 1.0
        ideal_sector.logistics.supply_line_integrity = 1.0
        ideal_sector.morale.morale_level = max(
            ideal_sector.morale.morale_level, 0.8
        )
        ideal_sector.morale.fatigue = min(0.2, ideal_sector.morale.fatigue)

        current_report = self.assess_sector_damage(
            ideal_sector, damaged_sector)

        # Estimate recovery time
        if current_report.capability_loss_pct > 0:
            hours_to_recover = current_report.capability_loss_pct / \
                (recovery_rate_per_hour * 100)
        else:
            hours_to_recover = 0.0

        # Generate recovery timeline
        timeline = []
        for hour in [0, 1, 2, 4, 8, 12, 24]:
            if hour > hours_to_recover * 1.5:
                break

            recovery_progress = min(1.0, recovery_rate_per_hour * hour)

            # Simulate partially recovered state
            recovered_sector = self._simulate_recovery(
                damaged_sector, recovery_progress
            )

            recovered_report = self.assess_sector_damage(
                ideal_sector, recovered_sector)

            timeline.append({
                'hours': hour,
                'recovery_pct': round(recovery_progress * 100, 1),
                'capability_pct': round(100.0 - recovered_report.capability_loss_pct, 1),
                'status': recovered_report.status,
            })

        return {
            'current_capability_loss_pct': current_report.capability_loss_pct,
            'estimated_hours_to_full_recovery': round(hours_to_recover, 1),
            'recovery_rate_per_hour': recovery_rate_per_hour,
            'timeline': timeline,
            'recommendation': (
                "Immediate resupply and reinforcement required" if hours_to_recover > 12
                else "Standard recovery procedures sufficient" if hours_to_recover > 4
                else "Minor damage, self-recovery expected"
            )
        }

    # ── Helper Methods ───────────────────────────────────────────────────

    def _classify_damage_severity(
        self,
        capability_loss_pct: float,
        energy_increase: float
    ) -> str:
        """Classify damage severity."""
        if capability_loss_pct < 10:
            return "NONE"
        elif capability_loss_pct < 25:
            return "LIGHT"
        elif capability_loss_pct < 50:
            return "MODERATE"
        elif capability_loss_pct < 75:
            return "SEVERE"
        else:
            return "CRITICAL"

    def _generate_recommendations(
        self,
        capability_loss_pct: float,
        severity: str,
        post_state: BattlefieldState
    ) -> Tuple[str, str, str]:
        """Generate tactical recommendations based on damage."""
        if severity == "NONE":
            return "COMBAT_READY", "Continue operations", "NORMAL"
        elif severity == "LIGHT":
            return "OPERATIONAL", "Monitor situation, minor reinforcements helpful", "NORMAL"
        elif severity == "MODERATE":
            action = "Request reinforcements; Improve supply lines"
            if post_state.threat_level > 0.6:
                action += "; Reposition to safer terrain"
            return "DEGRADED", action, "HIGH"
        elif severity == "SEVERE":
            return "CRITICAL", "Immediate reinforcement required; Consider tactical withdrawal", "CRITICAL"
        else:  # CRITICAL
            return "NON_OPERATIONAL", "Emergency extraction protocol; All available support required", "CRITICAL"

    def _simulate_recovery(
        self,
        damaged_sector: BattlefieldSector,
        recovery_fraction: float
    ) -> BattlefieldSector:
        """Simulate partial recovery state."""
        import copy
        recovered = copy.deepcopy(damaged_sector)

        # Recover forces
        for i, force in enumerate(recovered.friendly_forces):
            force.strength_pct = min(1.0,
                                     force.strength_pct +
                                     (1.0 - force.strength_pct) *
                                     recovery_fraction
                                     )
            force.ammunition_pct = min(1.0,
                                       force.ammunition_pct +
                                       (1.0 - force.ammunition_pct) *
                                       recovery_fraction * 0.8
                                       )

        # Recover logistics
        recovered.logistics.supply_line_integrity = min(1.0,
                                                        recovered.logistics.supply_line_integrity +
                                                        (1.0 - recovered.logistics.supply_line_integrity) *
                                                        recovery_fraction
                                                        )

        # Recover morale
        recovered.morale.morale_level = min(1.0,
                                            recovered.morale.morale_level +
                                            (1.0 - recovered.morale.morale_level) *
                                            recovery_fraction * 0.5
                                            )
        recovered.morale.fatigue = max(0.1,
                                       recovered.morale.fatigue *
                                       (1.0 - recovery_fraction * 0.7)
                                       )

        return recovered
