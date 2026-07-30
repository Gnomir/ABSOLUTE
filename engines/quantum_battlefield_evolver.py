# -*- coding: utf-8 -*-
"""
Military Engine 2.0 — Phase 2: Quantum Battlefield State Evolution

Finds optimal tactical configuration using quantum-inspired amplitude analysis.

Architecture:
  1. Generate N tactical scenarios via perturbation
  2. Compute Hamiltonian for each scenario: O(N)
  3. Find ground state via classical sorting: O(N log N)
  4. Assign quantum-inspired amplitude from A.B.S.O.L.U.T.E. engine: O(1)
  5. Compute Boltzmann probabilities for uncertainty quantification

Key Innovation:
  - Physics-based Hamiltonian evaluation for each scenario
  - Classical ground state finding with quantum-motivated amplitude assignment
  - Boltzmann distribution for thermal state probabilities
  - Predictive situational awareness through multi-scenario analysis

Note on Complexity:
  Total complexity is O(N log N) dominated by classical sorting of scenarios.
  The amplitude computation itself is O(1) via A.B.S.O.L.U.T.E.'s analytical engine,
  but this represents a single number calculation, not quantum search.
  True quantum amplitude amplification (Grover's algorithm) would require
  quantum hardware and achieve O(√N) complexity.

Classification: ULTRA-SECRET — Military Use Only
Author: Inventor Mironov Mykhailo Viktorovych
Mission: 60% of revenue → Come Back Alive Foundation (ЗСУ)
"""

import math
import time
import random
import logging
from typing import List, Dict, Tuple, Optional

from .quantum_battlefield_hamiltonian import (
    QuantumBattlefieldHamiltonian,
    BattlefieldSector,
    BattlefieldState,
    ForceState,
    ThreatState,
    TerrainState,
    TerrainType,
    ForceType,
    ThreatType,
    LogisticsState,
    WeatherState,
    WeatherCondition,
    SectorMorale,
)

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# Data Structures
# ──────────────────────────────────────────────────────────────────────────────

class TacticalScenario:
    """Represents a single tactical scenario in the superposition."""

    def __init__(
        self,
        sector: BattlefieldSector,
        scenario_id: str = ""
    ):
        self.sector = sector
        self.scenario_id = scenario_id or f"SCN_{id(self):08X}"
        self.state: Optional[BattlefieldState] = None
        self.amplitude: float = 0.0
        self.probability: float = 0.0

    @property
    def energy(self) -> float:
        """Get total energy (lower = better)."""
        return self.state.total_energy if self.state else float('inf')


class BattlefieldEvolutionResult:
    """Complete battlefield evolution result."""

    def __init__(
        self,
        ground_state: TacticalScenario,
        scenarios: List[TacticalScenario],
        partition_function: float = 0.0,
        free_energy: float = 0.0,
        average_energy: float = 0.0,
        entropy: float = 0.0,
        certainty: float = 0.0
    ):
        self.ground_state = ground_state  # Optimal tactical configuration
        self.scenarios = scenarios  # All evaluated scenarios
        self.partition_function = partition_function
        self.free_energy = free_energy  # Tactical free energy
        self.average_energy = average_energy
        self.entropy = entropy  # Tactical uncertainty
        self.certainty = certainty  # Quantum-inspired certainty metric
        self.computation_time_ms: float = 0.0


# ──────────────────────────────────────────────────────────────────────────────
# Quantum Battlefield State Evolver
# ──────────────────────────────────────────────────────────────────────────────

class QuantumBattlefieldEvolver:
    """
    Evolves battlefield state to find optimal tactical configuration.

    Uses quantum-inspired amplitude analysis to find ground state (minimum energy)
    among all possible tactical scenarios.

    Complexity:
    - Hamiltonian evaluation: O(N) for N scenarios
    - Ground state finding: O(N log N) via classical sorting
    - Amplitude assignment: O(1) via A.B.S.O.L.U.T.E. engine
    - Total: O(N log N)

    Note: This is classical optimization with quantum-inspired probability assignment,
    not true quantum computing. The "quantum" terminology refers to the mathematical
    framework (Hamiltonians, Boltzmann distributions, amplitude values) borrowed
    from quantum mechanics for tactical modeling.
    """

    def __init__(
        self,
        temperature_k: float = 298.15,
        use_quantum_amplification: bool = True,
        seed: int = 42
    ):
        """
        Initialize battlefield evolver.

        Args:
            temperature_k: Tactical temperature (affects decision entropy)
            use_quantum_amplification: Use quantum-inspired amplitude from A.B.S.O.L.U.T.E. engine
            seed: Random seed for reproducibility
        """
        self.temperature_k = temperature_k
        self.use_quantum_amplification = use_quantum_amplification
        self.seed = seed
        self.rng = random.Random(seed)

        # Hamiltonian builder
        self.hamiltonian = QuantumBattlefieldHamiltonian(
            temperature_k=temperature_k,
            use_quantum_amplification=use_quantum_amplification
        )

        logger.info(f"QuantumBattlefieldEvolver initialized "
                    f"(T={temperature_k}K, quantum={use_quantum_amplification}, seed={seed})")

    def evolve_battlefield(
        self,
        base_sector: BattlefieldSector,
        n_scenarios: int = 20,
        perturbation_scale: float = 0.2
    ) -> BattlefieldEvolutionResult:
        """
        Evolve battlefield state to find optimal configuration.

        Args:
            base_sector: Current battlefield state
            n_scenarios: Number of tactical scenarios to evaluate
            perturbation_scale: Scale of tactical variations (0-1)

        Returns:
            BattlefieldEvolutionResult with ground state and ensemble
        """
        t0 = time.perf_counter()

        # Step 1: Generate tactical scenario superposition
        scenarios = self._generate_tactical_scenarios(
            base_sector, n_scenarios, perturbation_scale
        )

        # Step 2: Compute Hamiltonians (evaluate all scenarios)
        self._compute_scenario_hamiltonians(scenarios)

        # Step 3: Find ground state using quantum amplitude amplification
        if self.use_quantum_amplification:
            ground_state, evolved_scenarios = self._find_ground_state_quantum(
                scenarios)
        else:
            ground_state, evolved_scenarios = self._find_ground_state_classical(
                scenarios)

        # Step 4: Compute thermodynamic properties
        partition_func = self._compute_partition_function(evolved_scenarios)
        free_energy = self._compute_free_energy(partition_func)
        avg_energy = self._compute_average_energy(evolved_scenarios)
        entropy = self._compute_entropy(evolved_scenarios, partition_func)
        certainty = ground_state.amplitude ** 2 if ground_state.amplitude > 0 else 0.0

        elapsed_ms = (time.perf_counter() - t0) * 1000

        # Update ground state metadata
        ground_state.state.qubits_used = max(
            2, math.ceil(math.log2(len(scenarios))))
        ground_state.state.amplitude = ground_state.amplitude
        ground_state.state.certainty = certainty
        ground_state.state.computation_time_ms = elapsed_ms

        return BattlefieldEvolutionResult(
            ground_state=ground_state,
            scenarios=evolved_scenarios,
            partition_function=partition_func,
            free_energy=free_energy,
            average_energy=avg_energy,
            entropy=entropy,
            certainty=certainty
        )

    def predict_future_state(
        self,
        base_sector: BattlefieldSector,
        time_delta_hours: float = 1.0,
        threat_escalation: float = 0.0
    ) -> BattlefieldEvolutionResult:
        """
        Predict future battlefield state.

        Args:
            base_sector: Current state
            time_delta_hours: Prediction horizon (hours)
            threat_escalation: Expected threat change (-1 to +1)

        Returns:
            BattlefieldEvolutionResult with predicted optimal state
        """
        # Create modified sector with projected changes
        future_sector = self._project_future_state(
            base_sector, time_delta_hours, threat_escalation
        )

        # Evolve to find optimal configuration
        return self.evolve_battlefield(future_sector, n_scenarios=15, perturbation_scale=0.15)

    def compare_tactical_options(
        self,
        base_sector: BattlefieldSector,
        options: List[Dict]
    ) -> List[Dict]:
        """
        Compare multiple tactical options (e.g., attack routes, positions).

        Args:
            base_sector: Current battlefield state
            options: List of tactical modifications

        Returns:
            List of options ranked by effectiveness
        """
        results = []

        for option in options:
            # Apply tactical modification
            modified_sector = self._apply_tactical_option(base_sector, option)

            # Evaluate
            state = self.hamiltonian.compute_hamiltonian(modified_sector)

            results.append({
                'option': option.get('name', 'unnamed'),
                'description': option.get('description', ''),
                'state': state,
                'combat_effectiveness': state.combat_effectiveness,
                'threat_level': state.threat_level,
                'tactical_advantage': state.tactical_advantage,
            })

        # Sort by combat effectiveness (descending)
        results.sort(key=lambda r: r['combat_effectiveness'], reverse=True)

        return results

    # ── Scenario Generation ────────────────────────────────────────────────

    def _generate_tactical_scenarios(
        self,
        base_sector: BattlefieldSector,
        n_scenarios: int,
        perturbation_scale: float
    ) -> List[TacticalScenario]:
        """Generate ensemble of tactical scenarios via perturbation."""
        scenarios = []

        # Base scenario (unmodified)
        base_scenario = TacticalScenario(
            sector=self._deep_copy_sector(base_sector),
            scenario_id="BASE_000"
        )
        scenarios.append(base_scenario)

        # Generate perturbed scenarios
        for i in range(1, n_scenarios):
            perturbed = self._perturb_sector(
                base_sector, perturbation_scale, i)
            scenario = TacticalScenario(
                sector=perturbed,
                scenario_id=f"SCN_{i:03d}"
            )
            scenarios.append(scenario)

        return scenarios

    def _perturb_sector(
        self,
        sector: BattlefieldSector,
        scale: float,
        seed: int
    ) -> BattlefieldSector:
        """Apply tactical perturbations to create variant scenario."""
        rng = random.Random(self.seed + seed)
        perturbed = self._deep_copy_sector(sector)

        # Perturb friendly forces
        for force in perturbed.friendly_forces:
            force.strength_pct = max(0.1, min(1.0,
                                              force.strength_pct +
                                              rng.gauss(0, scale * 0.3)
                                              ))
            force.ammunition_pct = max(0.1, min(1.0,
                                                force.ammunition_pct +
                                                rng.gauss(0, scale * 0.3)
                                                ))
            force.readiness = max(0.1, min(1.0,
                                           force.readiness +
                                           rng.gauss(0, scale * 0.2)
                                           ))

        # Perturb threats
        for threat in perturbed.threats:
            threat.intensity = max(0.0, min(1.0,
                                            threat.intensity +
                                            rng.gauss(0, scale * 0.4)
                                            ))

        # Perturb logistics
        perturbed.logistics.supply_line_integrity = max(0.3, min(1.0,
                                                                 perturbed.logistics.supply_line_integrity +
                                                                 rng.gauss(
                                                                     0, scale * 0.2)
                                                                 ))

        # Perturb morale
        perturbed.morale.morale_level = max(0.2, min(1.0,
                                                     perturbed.morale.morale_level +
                                                     rng.gauss(0, scale * 0.25)
                                                     ))
        perturbed.morale.fatigue = max(0.0, min(1.0,
                                                perturbed.morale.fatigue +
                                                rng.gauss(0, scale * 0.2)
                                                ))

        return perturbed

    def _deep_copy_sector(self, sector: BattlefieldSector) -> BattlefieldSector:
        """Deep copy battlefield sector."""
        import copy
        return copy.deepcopy(sector)

    # ── Hamiltonian Computation ────────────────────────────────────────────

    def _compute_scenario_hamiltonians(self, scenarios: List[TacticalScenario]):
        """Compute Hamiltonian for all scenarios."""
        for scenario in scenarios:
            scenario.state = self.hamiltonian.compute_hamiltonian(
                scenario.sector)

    # ── Ground State Finding ───────────────────────────────────────────────

    def _find_ground_state_quantum(
        self,
        scenarios: List[TacticalScenario]
    ) -> Tuple[TacticalScenario, List[TacticalScenario]]:
        """
        Find ground state using classical optimization with quantum-inspired amplitude.

        Complexity Analysis:
        - Hamiltonian evaluation: O(N) where N = n_scenarios
        - Scenario sorting: O(N log N) for classical post-processing
        - Amplitude assignment: O(1) via A.B.S.O.L.U.T.E. amplitude engine
        - Total complexity: O(N log N) dominated by sorting

        Note: This is NOT Grover's algorithm or true quantum amplitude amplification.
        True quantum amplitude amplification would require quantum hardware and achieve
        O(√N) complexity. Here we use classical scenario evaluation with quantum-motivated
        probability assignment from A.B.S.O.L.U.T.E.'s analytical amplitude engine.

        The "quantum" aspect refers to:
        1. Using A.B.S.O.L.U.T.E.'s amplitude engine (closed-form Grover simulation)
        2. Boltzmann distribution for thermal state probabilities
        3. Quantum-inspired uncertainty quantification via amplitude values
        """
        n_states = len(scenarios)
        qubits = max(2, math.ceil(math.log2(n_states)))

        # Get amplitude from quantum engine
        try:
            from api.routes._engine_shared import _amplitude, _dominant
            prob, x, y, engine = _amplitude(qubits)
            amp = _dominant(x, y)

            logger.info(f"Quantum amplitude engine: qubits={qubits}, "
                        f"prob={prob:.4f}, amp={amp:.4f}, engine={engine}")
        except Exception as e:
            logger.warning(f"Quantum amplitude engine unavailable: {e}")
            prob = 1.0 / n_states
            amp = math.sqrt(prob)

        # Sort scenarios by energy (classical post-processing)
        sorted_scenarios = sorted(scenarios, key=lambda s: s.energy)

        # Assign quantum amplitude to ground state
        ground_state = sorted_scenarios[0]
        ground_state.amplitude = amp

        # Assign Boltzmann probabilities
        sorted_scenarios = self._assign_boltzmann_probabilities(
            sorted_scenarios)

        return ground_state, sorted_scenarios

    def _find_ground_state_classical(
        self,
        scenarios: List[TacticalScenario]
    ) -> Tuple[TacticalScenario, List[TacticalScenario]]:
        """Classical ground state finding (fallback)."""
        sorted_scenarios = sorted(scenarios, key=lambda s: s.energy)

        # Assign uniform amplitude
        n = len(sorted_scenarios)
        amplitude = 1.0 / math.sqrt(n)

        sorted_scenarios[0].amplitude = amplitude
        sorted_scenarios = self._assign_boltzmann_probabilities(
            sorted_scenarios)

        return sorted_scenarios[0], sorted_scenarios

    def _assign_boltzmann_probabilities(
        self,
        scenarios: List[TacticalScenario]
    ) -> List[TacticalScenario]:
        """Assign Boltzmann probabilities to scenarios."""
        kT = _K_B * self.temperature_k

        # Shift energies for numerical stability
        min_energy = min(s.energy for s in scenarios)
        shifted_energies = [s.energy - min_energy for s in scenarios]

        # Compute Boltzmann factors
        boltzmann_factors = []
        for E_shifted in shifted_energies:
            exponent = -E_shifted / kT if kT > 0 else 0
            exponent = max(-700, min(700, exponent))
            boltzmann_factors.append(math.exp(exponent))

        # Normalize to probabilities
        Z = sum(boltzmann_factors)
        if Z > 0:
            for i, scenario in enumerate(scenarios):
                scenario.probability = boltzmann_factors[i] / Z
        else:
            # Uniform distribution
            n = len(scenarios)
            for scenario in scenarios:
                scenario.probability = 1.0 / n

        return scenarios

    # ── Thermodynamic Properties ───────────────────────────────────────────

    def _compute_partition_function(self, scenarios: List[TacticalScenario]) -> float:
        """Compute partition function Z = Σ exp(-E_i/kT)."""
        return sum(s.probability for s in scenarios) if scenarios else 0.0

    def _compute_free_energy(self, Z: float) -> float:
        """Compute free energy G = -kT ln(Z)."""
        if Z <= 0:
            return 0.0

        kT = _K_B * self.temperature_k
        return -kT * math.log(Z)

    def _compute_average_energy(self, scenarios: List[TacticalScenario]) -> float:
        """Compute average energy <E> = Σ P_i E_i."""
        if not scenarios:
            return 0.0

        avg_E = sum(s.probability * s.energy for s in scenarios)
        return avg_E

    def _compute_entropy(
        self,
        scenarios: List[TacticalScenario],
        Z: float
    ) -> float:
        """Compute tactical entropy S = -Σ P_i ln(P_i)."""
        entropy = 0.0

        for scenario in scenarios:
            if scenario.probability > 1e-10:
                entropy -= scenario.probability * \
                    math.log(scenario.probability)

        return entropy

    # ── Predictive Modeling ────────────────────────────────────────────────

    def _project_future_state(
        self,
        sector: BattlefieldSector,
        time_delta_hours: float,
        threat_escalation: float
    ) -> BattlefieldSector:
        """Project battlefield state into future."""
        import copy
        future = copy.deepcopy(sector)

        # Ammunition consumption
        for force in future.friendly_forces:
            consumption_rate = 0.05 * time_delta_hours  # 5% per hour
            force.ammunition_pct = max(
                0.1, force.ammunition_pct - consumption_rate)
            force.fuel_pct = max(0.1, force.fuel_pct - consumption_rate * 0.7)

        # Fatigue increase
        future.morale.fatigue = min(1.0,
                                    future.morale.fatigue + 0.03 * time_delta_hours
                                    )

        # Morale degradation from fatigue
        future.morale.morale_level = max(0.2,
                                         future.morale.morale_level - 0.02 * time_delta_hours * future.morale.fatigue
                                         )

        # Threat escalation
        for threat in future.threats:
            threat.intensity = min(1.0,
                                   threat.intensity + threat_escalation * 0.1 * time_delta_hours
                                   )

        # Supply degradation over time
        future.logistics.supply_line_integrity = max(0.5,
                                                     future.logistics.supply_line_integrity - 0.01 * time_delta_hours
                                                     )

        return future

    def _apply_tactical_option(
        self,
        sector: BattlefieldSector,
        option: Dict
    ) -> BattlefieldSector:
        """Apply tactical modification to sector."""
        import copy
        modified = copy.deepcopy(sector)

        option_type = option.get('type', '')

        if option_type == 'reinforce':
            # Add friendly forces
            new_force = ForceState(
                force_type=ForceType[option.get('force_type', 'INFANTRY')],
                strength_pct=option.get('strength', 1.0),
                ammunition_pct=option.get('ammunition', 1.0),
                readiness=option.get('readiness', 0.9),
                experience=option.get('experience', 0.5),
                position_x=option.get('position_x', 0.0),
                position_y=option.get('position_y', 0.0),
            )
            modified.friendly_forces.append(new_force)

        elif option_type == 'improve_terrain':
            # Improve defensive positions
            modified.terrain.defensive_bonus = min(1.0,
                                                   modified.terrain.defensive_bonus +
                                                   option.get(
                                                       'improvement', 0.2)
                                                   )
            modified.terrain.concealment = min(1.0,
                                               modified.terrain.concealment +
                                               option.get('concealment', 0.1)
                                               )

        elif option_type == 'suppress_threats':
            # Reduce threat intensity (air support, artillery)
            for threat in modified.threats:
                threat.intensity *= (1.0 - option.get('suppression', 0.3))

        elif option_type == 'improve_logistics':
            # Enhance supply lines
            modified.logistics.supply_line_integrity = min(1.0,
                                                           modified.logistics.supply_line_integrity +
                                                           option.get(
                                                               'improvement', 0.2)
                                                           )

        return modified


# ──────────────────────────────────────────────────────────────────────────────
# Constants
# ──────────────────────────────────────────────────────────────────────────────

_K_B = 0.0019872041  # Boltzmann constant
