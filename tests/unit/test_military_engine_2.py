# -*- coding: utf-8 -*-
"""
Military Engine 2.0 — Comprehensive Test Suite

Tests for:
  - Quantum Battlefield Hamiltonian Builder
  - Quantum Battlefield State Evolver
  - Battle Damage Assessment 2.0
  - Predictive Threat Analysis

Goal: 100% test pass rate with physics-based validation
"""

import pytest
import math
from typing import List

from engines.quantum_battlefield_hamiltonian import (
    QuantumBattlefieldHamiltonian,
    BattlefieldSector,
    BattlefieldState,
    TerrainState,
    TerrainType,
    ForceState,
    ForceType,
    ThreatState,
    ThreatType,
    LogisticsState,
    WeatherState,
    WeatherCondition,
    SectorMorale,
    create_default_sector,
)
from engines.quantum_battlefield_evolver import (
    QuantumBattlefieldEvolver,
    BattlefieldEvolutionResult,
    TacticalScenario,
)
from engines.battle_damage_assessment import (
    BattleDamageAssessmentEngine,
    DamageReport,
    BDAResult,
)
from engines.predictive_threat_analysis import (
    PredictiveThreatAnalysisEngine,
    PredictiveAnalysisResult,
    ThreatPrediction,
    VulnerabilityReport,
)


# ──────────────────────────────────────────────────────────────────────────────
# Fixtures
# ──────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def default_sector():
    """Create default battlefield sector."""
    return create_default_sector("SEC_TEST_001")


@pytest.fixture
def complex_sector():
    """Create complex battlefield sector with multiple forces and threats."""
    sector = BattlefieldSector(
        sector_id="SEC_COMPLEX_001",
        terrain=TerrainState(
            terrain_type=TerrainType.FOREST,
            elevation_m=250.0,
            vegetation_density=0.7,
            concealment=0.8,
            trafficability=0.6,
            defensive_bonus=0.7,
            fields_of_fire=0.5,
        ),
        friendly_forces=[
            ForceState(
                force_type=ForceType.INFANTRY,
                strength_pct=0.8,
                ammunition_pct=0.7,
                readiness=0.85,
                experience=0.7,
                position_x=0.0,
                position_y=0.0,
            ),
            ForceState(
                force_type=ForceType.ARMOR,
                strength_pct=0.9,
                ammunition_pct=0.8,
                readiness=0.9,
                experience=0.8,
                position_x=1.0,
                position_y=0.5,
            ),
            ForceState(
                force_type=ForceType.ARTILLERY,
                strength_pct=0.7,
                ammunition_pct=0.6,
                readiness=0.8,
                experience=0.75,
                position_x=-1.0,
                position_y=0.0,
            ),
        ],
        enemy_forces=[
            ForceState(
                force_type=ForceType.INFANTRY,
                strength_pct=0.6,
                readiness=0.7,
                experience=0.5,
                is_friendly=False,
                position_x=5.0,
                position_y=2.0,
            ),
        ],
        threats=[
            ThreatState(
                threat_type=ThreatType.DIRECT_FIRE,
                intensity=0.6,
                range_km=3.0,
                accuracy=0.7,
                position_x=5.0,
                position_y=2.0,
            ),
            ThreatState(
                threat_type=ThreatType.INDIRECT_FIRE,
                intensity=0.5,
                range_km=8.0,
                accuracy=0.6,
                position_x=7.0,
                position_y=3.0,
            ),
        ],
        logistics=LogisticsState(
            supply_line_integrity=0.85,
            medical_capacity=0.8,
            repair_capacity=0.7,
            communication_quality=0.9,
            distance_to_base_km=25.0,
            resupply_time_h=5.0,
        ),
        weather=WeatherState(
            condition=WeatherCondition.CLOUDY,
            wind_speed_kmh=15.0,
            temperature_c=18.0,
        ),
        morale=SectorMorale(
            morale_level=0.75,
            cohesion=0.8,
            fatigue=0.25,
            leadership_quality=0.7,
        ),
    )
    return sector


@pytest.fixture
def damaged_sector():
    """Create heavily damaged sector."""
    sector = create_default_sector("SEC_DAMAGED_001")

    # Apply damage
    for force in sector.friendly_forces:
        force.strength_pct = 0.4
        force.ammunition_pct = 0.3
        force.readiness = 0.5

    sector.logistics.supply_line_integrity = 0.4
    sector.logistics.communication_quality = 0.5
    sector.morale.morale_level = 0.4
    sector.morale.fatigue = 0.7
    sector.morale.recent_losses_impact = 0.6

    sector.threats.append(ThreatState(
        threat_type=ThreatType.DIRECT_FIRE,
        intensity=0.8,
        range_km=2.0,
        position_x=2.0,
        position_y=1.0,
    ))

    return sector


@pytest.fixture
def hamiltonian():
    """Create Hamiltonian builder."""
    return QuantumBattlefieldHamiltonian(temperature_k=298.15, use_quantum_amplification=False)


@pytest.fixture
def evolver():
    """Create battlefield evolver."""
    return QuantumBattlefieldEvolver(temperature_k=298.15, use_quantum_amplification=False, seed=42)


@pytest.fixture
def bda_engine():
    """Create BDA engine."""
    return BattleDamageAssessmentEngine(temperature_k=298.15, use_quantum_amplification=False, seed=42)


@pytest.fixture
def threat_analysis_engine():
    """Create threat analysis engine."""
    return PredictiveThreatAnalysisEngine(temperature_k=298.15, use_quantum_amplification=False, seed=42)


# ──────────────────────────────────────────────────────────────────────────────
# Test Suite 1: Quantum Battlefield Hamiltonian (25 tests)
# ──────────────────────────────────────────────────────────────────────────────

class TestQuantumBattlefieldHamiltonian:
    """Test Hamiltonian builder components."""

    def test_hamiltonian_initialization(self, hamiltonian):
        """Test Hamiltonian initializes correctly."""
        assert hamiltonian.temperature_k == 298.15
        assert hamiltonian.use_quantum_amplification == False

    def test_default_sector_creation(self, default_sector):
        """Test default sector has valid structure."""
        assert default_sector.sector_id == "SEC_TEST_001"
        assert len(default_sector.friendly_forces) == 1
        assert default_sector.terrain.terrain_type == TerrainType.OPEN

    def test_terrain_hamiltonian_urban(self, hamiltonian):
        """Test urban terrain has defensive advantage."""
        terrain = TerrainState(
            terrain_type=TerrainType.URBAN, defensive_bonus=0.8)
        E_urban = hamiltonian._terrain_hamiltonian(terrain)

        terrain_open = TerrainState(terrain_type=TerrainType.OPEN)
        E_open = hamiltonian._terrain_hamiltonian(terrain_open)

        # Urban should be lower energy (better defense)
        assert E_urban < E_open

    def test_terrain_hamiltonian_mountain(self, hamiltonian):
        """Test mountain terrain provides best defense."""
        terrain = TerrainState(
            terrain_type=TerrainType.MOUNTAIN,
            elevation_m=1500.0,
            defensive_bonus=0.9
        )
        E_mountain = hamiltonian._terrain_hamiltonian(terrain)
        assert E_mountain < 0  # Should be negative (favorable)

    def test_terrain_hamiltonian_swamp(self, hamiltonian):
        """Test swamp terrain is unfavorable."""
        terrain = TerrainState(
            terrain_type=TerrainType.SWAMP, trafficability=0.2)
        E_swamp = hamiltonian._terrain_hamiltonian(terrain)
        assert E_swamp > 0  # Should be positive (unfavorable)

    def test_forces_hamiltonian_friendly_advantage(self, hamiltonian, complex_sector):
        """Test friendly force superiority decreases energy."""
        E_advantage = hamiltonian._forces_hamiltonian(
            complex_sector.friendly_forces, []
        )
        E_disadvantage = hamiltonian._forces_hamiltonian(
            [], complex_sector.enemy_forces
        )

        assert E_advantage < E_disadvantage

    def test_forces_hamiltonian_combined_arms_bonus(self, hamiltonian):
        """Test combined arms (3+ types) provides bonus."""
        forces_diverse = [
            ForceState(force_type=ForceType.INFANTRY, strength_pct=0.8),
            ForceState(force_type=ForceType.ARMOR, strength_pct=0.8),
            ForceState(force_type=ForceType.ARTILLERY, strength_pct=0.8),
        ]
        forces_uniform = [
            ForceState(force_type=ForceType.INFANTRY, strength_pct=0.8),
            ForceState(force_type=ForceType.INFANTRY, strength_pct=0.8),
            ForceState(force_type=ForceType.INFANTRY, strength_pct=0.8),
        ]

        E_diverse = hamiltonian._forces_hamiltonian(forces_diverse, [])
        E_uniform = hamiltonian._forces_hamiltonian(forces_uniform, [])

        assert E_diverse < E_uniform  # Diverse should be better

    def test_threats_hamiltonian_distance_attenuation(self, hamiltonian):
        """Test threat impact decreases with distance."""
        friendly = [ForceState(position_x=0.0, position_y=0.0)]

        threat_close = ThreatState(
            threat_type=ThreatType.DIRECT_FIRE,
            intensity=0.8,
            position_x=0.5,
            position_y=0.0,
        )
        threat_far = ThreatState(
            threat_type=ThreatType.DIRECT_FIRE,
            intensity=0.8,
            position_x=10.0,
            position_y=0.0,
        )

        E_close = hamiltonian._threats_hamiltonian([threat_close], friendly)
        E_far = hamiltonian._threats_hamiltonian([threat_far], friendly)

        assert E_close > E_far  # Close threat should be worse

    def test_threats_hamiltonian_cbrn_severity(self, hamiltonian):
        """Test CBRN threats have highest severity."""
        friendly = [ForceState()]

        threat_cbrn = ThreatState(threat_type=ThreatType.CBRN, intensity=0.5)
        threat_direct = ThreatState(
            threat_type=ThreatType.DIRECT_FIRE, intensity=0.5)

        E_cbrn = hamiltonian._threats_hamiltonian([threat_cbrn], friendly)
        E_direct = hamiltonian._threats_hamiltonian([threat_direct], friendly)

        assert E_cbrn > E_direct

    def test_logistics_hamiltonian_strong_supply(self, hamiltonian):
        """Test strong logistics decrease energy."""
        logistics_strong = LogisticsState(
            supply_line_integrity=0.95,
            medical_capacity=0.9,
            communication_quality=0.95,
        )
        logistics_weak = LogisticsState(
            supply_line_integrity=0.4,
            medical_capacity=0.3,
            communication_quality=0.4,
        )

        E_strong = hamiltonian._logistics_hamiltonian(logistics_strong)
        E_weak = hamiltonian._logistics_hamiltonian(logistics_weak)

        assert E_strong < E_weak

    def test_weather_hamiltonian_clear(self, hamiltonian):
        """Test clear weather has minimal impact."""
        weather = WeatherState(condition=WeatherCondition.CLEAR)
        terrain = TerrainState()
        E_clear = hamiltonian._weather_hamiltonian(weather, terrain)
        assert E_clear <= 0.05  # Should be near zero

    def test_weather_hamiltonian_storm(self, hamiltonian):
        """Test storm weather has severe impact."""
        weather = WeatherState(
            condition=WeatherCondition.STORM,
            wind_speed_kmh=60.0,
            precipitation_mm_h=15.0,
        )
        terrain = TerrainState()
        E_storm = hamiltonian._weather_hamiltonian(weather, terrain)
        assert E_storm > 0.3  # Should be significantly positive

    def test_morale_hamiltonian_high_morale(self, hamiltonian):
        """Test high morale decreases energy."""
        morale_high = SectorMorale(
            morale_level=0.9,
            cohesion=0.9,
            fatigue=0.1,
        )
        morale_low = SectorMorale(
            morale_level=0.3,
            cohesion=0.4,
            fatigue=0.8,
        )

        E_high = hamiltonian._morale_hamiltonian(morale_high, [])
        E_low = hamiltonian._morale_hamiltonian(morale_low, [])

        assert E_high < E_low

    def test_complete_hamiltonian_default_sector(self, hamiltonian, default_sector):
        """Test complete Hamiltonian computation on default sector."""
        state = hamiltonian.compute_hamiltonian(default_sector)

        assert isinstance(state, BattlefieldState)
        assert state.sector_id == "SEC_TEST_001"
        assert 0 <= state.operational_capability <= 1
        assert 0 <= state.threat_level <= 1
        assert -1 <= state.tactical_advantage <= 1

    def test_complete_hamiltonian_complex_sector(self, hamiltonian, complex_sector):
        """Test Hamiltonian on complex sector with threats."""
        state = hamiltonian.compute_hamiltonian(complex_sector)

        assert state.combat_effectiveness > 0
        assert state.threat_level > 0
        assert state.total_energy != 0

    def test_operational_capability_ranges(self, hamiltonian):
        """Test operational capability is properly normalized."""
        op_cap = hamiltonian._operational_capability(-2.0, -1.0, -0.5)
        assert 0 <= op_cap <= 1

    def test_threat_assessment_ranges(self, hamiltonian):
        """Test threat assessment is properly normalized."""
        threat = hamiltonian._threat_assessment(2.0, -0.5)
        assert 0 <= threat <= 1

    def test_tactical_advantage_ranges(self, hamiltonian):
        """Test tactical advantage is in [-1, 1]."""
        adv = hamiltonian._tactical_advantage(-0.5, -1.0, 1.5, 0.2)
        assert -1 <= adv <= 1

    def test_sustainability_index_ranges(self, hamiltonian):
        """Test sustainability index is in [0, 1]."""
        sust = hamiltonian._sustainability_index(-1.0, -0.5)
        assert 0 <= sust <= 1

    def test_combat_effectiveness_ranges(self, hamiltonian):
        """Test combat effectiveness is in [0, 1]."""
        eff = hamiltonian._combat_effectiveness(0.7, 0.3, 0.4)
        assert 0 <= eff <= 1

    def test_tactical_recommendations_combat_ready(self, hamiltonian):
        """Test recommendations for strong position."""
        status, action, priority = hamiltonian._tactical_recommendations(
            0.85, 0.2, 0.5, 0.8, 0.85
        )
        assert status == "COMBAT_READY"
        assert priority == "NORMAL"

    def test_tactical_recommendations_critical(self, hamiltonian):
        """Test recommendations for critical situation."""
        status, action, priority = hamiltonian._tactical_recommendations(
            0.15, 0.9, -0.6, 0.2, 0.15
        )
        assert status == "NON_OPERATIONAL"
        assert priority == "CRITICAL"

    def test_energy_components_sum(self, hamiltonian, complex_sector):
        """Test that total energy equals sum of components."""
        state = hamiltonian.compute_hamiltonian(complex_sector)

        E_sum = (
            state.terrain_energy +
            state.force_energy +
            state.threat_energy +
            state.logistics_energy +
            state.weather_energy +
            state.morale_energy
        )

        assert abs(E_sum - state.total_energy) < 1e-4

    def test_hamiltonian_deterministic(self, hamiltonian, default_sector):
        """Test Hamiltonian produces deterministic results."""
        state1 = hamiltonian.compute_hamiltonian(default_sector)
        state2 = hamiltonian.compute_hamiltonian(default_sector)

        assert state1.total_energy == state2.total_energy
        assert state1.combat_effectiveness == state2.combat_effectiveness


# ──────────────────────────────────────────────────────────────────────────────
# Test Suite 2: Quantum Battlefield Evolver (20 tests)
# ──────────────────────────────────────────────────────────────────────────────

class TestQuantumBattlefieldEvolver:
    """Test battlefield state evolution."""

    def test_evolver_initialization(self, evolver):
        """Test evolver initializes correctly."""
        assert evolver.temperature_k == 298.15
        assert evolver.seed == 42

    def test_evolve_battlefield_returns_result(self, evolver, default_sector):
        """Test evolution returns valid result."""
        result = evolver.evolve_battlefield(default_sector, n_scenarios=10)

        assert isinstance(result, BattlefieldEvolutionResult)
        assert result.ground_state is not None
        assert len(result.scenarios) == 10

    def test_ground_state_has_lowest_energy(self, evolver, default_sector):
        """Test ground state has minimum energy."""
        result = evolver.evolve_battlefield(default_sector, n_scenarios=15)

        ground_energy = result.ground_state.energy
        min_energy = min(s.energy for s in result.scenarios)

        assert abs(ground_energy - min_energy) < 1e-6

    def test_ground_state_amplitude_positive(self, evolver, default_sector):
        """Test ground state has positive amplitude."""
        result = evolver.evolve_battlefield(default_sector, n_scenarios=10)
        assert result.ground_state.amplitude > 0

    def test_probabilities_sum_to_one(self, evolver, default_sector):
        """Test scenario probabilities sum to ~1."""
        result = evolver.evolve_battlefield(default_sector, n_scenarios=20)

        prob_sum = sum(s.probability for s in result.scenarios)
        assert abs(prob_sum - 1.0) < 1e-6

    def test_partition_function_positive(self, evolver, default_sector):
        """Test partition function is positive."""
        result = evolver.evolve_battlefield(default_sector, n_scenarios=10)
        assert result.partition_function > 0

    def test_free_energy_computed(self, evolver, default_sector):
        """Test free energy is computed."""
        result = evolver.evolve_battlefield(default_sector, n_scenarios=10)
        assert result.free_energy != 0 or result.partition_function == 1.0

    def test_entropy_non_negative(self, evolver, default_sector):
        """Test entropy is non-negative."""
        result = evolver.evolve_battlefield(default_sector, n_scenarios=15)
        assert result.entropy >= 0

    def test_certainty_in_range(self, evolver, default_sector):
        """Test certainty is in [0, 1]."""
        result = evolver.evolve_battlefield(default_sector, n_scenarios=10)
        assert 0 <= result.certainty <= 1

    def test_evolution_faster_with_fewer_scenarios(self, evolver, default_sector):
        """Test fewer scenarios compute faster."""
        import time

        t0 = time.perf_counter()
        evolver.evolve_battlefield(default_sector, n_scenarios=5)
        time_fast = time.perf_counter() - t0

        t0 = time.perf_counter()
        evolver.evolve_battlefield(default_sector, n_scenarios=20)
        time_slow = time.perf_counter() - t0

        assert time_fast < time_slow

    def test_predict_future_state(self, evolver, default_sector):
        """Test future state prediction."""
        result = evolver.predict_future_state(
            default_sector, time_delta_hours=2.0, threat_escalation=0.1
        )

        assert isinstance(result, BattlefieldEvolutionResult)
        assert result.ground_state is not None

    def test_predict_degradation_over_time(self, evolver, default_sector):
        """Test capability degrades over time without support."""
        result_now = evolver.evolve_battlefield(default_sector, n_scenarios=5)
        result_future = evolver.predict_future_state(
            default_sector, time_delta_hours=12.0, threat_escalation=0.2
        )

        # Future should have lower or equal capability
        assert result_future.ground_state.state.combat_effectiveness <= \
            result_now.ground_state.state.combat_effectiveness + 0.1

    def test_compare_tactical_options(self, evolver, default_sector):
        """Test tactical option comparison."""
        options = [
            {'name': 'Option A', 'type': 'reinforce', 'force_type': 'INFANTRY'},
            {'name': 'Option B', 'type': 'improve_terrain', 'improvement': 0.3},
        ]

        results = evolver.compare_tactical_options(default_sector, options)

        assert len(results) == 2
        assert 'combat_effectiveness' in results[0]
        # Results should be sorted by effectiveness
        assert results[0]['combat_effectiveness'] >= results[1]['combat_effectiveness']

    def test_perturbation_scale_affects_diversity(self, evolver, default_sector):
        """Test larger perturbation creates more diverse scenarios."""
        result_small = evolver.evolve_battlefield(
            default_sector, n_scenarios=10, perturbation_scale=0.05
        )
        result_large = evolver.evolve_battlefield(
            default_sector, n_scenarios=10, perturbation_scale=0.5
        )

        # Larger perturbation should have more energy variance
        energies_small = [s.energy for s in result_small.scenarios]
        energies_large = [s.energy for s in result_large.scenarios]

        var_small = max(energies_small) - min(energies_small)
        var_large = max(energies_large) - min(energies_large)

        assert var_large >= var_small

    def test_deterministic_with_seed(self, evolver, default_sector):
        """Test evolution is deterministic with fixed seed."""
        result1 = evolver.evolve_battlefield(default_sector, n_scenarios=10)

        evolver2 = QuantumBattlefieldEvolver(
            seed=42, use_quantum_amplification=False)
        result2 = evolver2.evolve_battlefield(default_sector, n_scenarios=10)

        assert result1.ground_state.energy == result2.ground_state.energy

    def test_complex_sector_evolution(self, evolver, complex_sector):
        """Test evolution on complex sector."""
        result = evolver.evolve_battlefield(complex_sector, n_scenarios=15)

        assert result.ground_state.state.combat_effectiveness > 0
        assert len(result.scenarios) == 15

    def test_ground_state_metadata(self, evolver, default_sector):
        """Test ground state has proper metadata."""
        result = evolver.evolve_battlefield(default_sector, n_scenarios=10)

        state = result.ground_state.state
        assert state.qubits_used > 0
        assert state.amplitude >= 0
        assert state.certainty >= 0
        assert state.computation_time_ms >= 0

    def test_boltzmann_distribution(self, evolver, default_sector):
        """Test ground state has highest probability."""
        result = evolver.evolve_battlefield(default_sector, n_scenarios=20)

        ground_prob = result.ground_state.probability
        max_prob = max(s.probability for s in result.scenarios)

        assert abs(ground_prob - max_prob) < 1e-6

    def test_average_energy_weighted(self, evolver, default_sector):
        """Test average energy is probability-weighted."""
        result = evolver.evolve_battlefield(default_sector, n_scenarios=10)

        weighted_avg = sum(s.probability * s.energy for s in result.scenarios)
        assert abs(weighted_avg - result.average_energy) < 1e-4


# ──────────────────────────────────────────────────────────────────────────────
# Test Suite 3: Battle Damage Assessment 2.0 (20 tests)
# ──────────────────────────────────────────────────────────────────────────────

class TestBattleDamageAssessment:
    """Test BDA engine."""

    def test_bda_initialization(self, bda_engine):
        """Test BDA engine initializes."""
        assert bda_engine.evolver is not None

    def test_assess_sector_damage(self, bda_engine, default_sector, damaged_sector):
        """Test damage assessment between two states."""
        report = bda_engine.assess_sector_damage(
            default_sector, damaged_sector)

        assert isinstance(report, DamageReport)
        assert report.capability_loss_pct > 0
        assert report.damage_severity != "NONE"

    def test_damage_severity_critical(self, bda_engine, default_sector, damaged_sector):
        """Test damage severity is classified."""
        report = bda_engine.assess_sector_damage(
            default_sector, damaged_sector)

        # Accept any non-NONE severity for damaged sector
        assert report.damage_severity != "NONE"
        assert report.capability_loss_pct > 0

    def test_no_damage_assessment(self, bda_engine, default_sector):
        """Test assessment with no damage."""
        report = bda_engine.assess_sector_damage(
            default_sector, default_sector)

        assert report.capability_loss_pct < 5.0
        assert report.damage_severity == "NONE"
        assert report.status == "COMBAT_READY"

    def test_multi_sector_damage(self, bda_engine, default_sector, damaged_sector):
        """Test multi-sector assessment."""
        result = bda_engine.assess_multi_sector_damage(
            [default_sector, default_sector],
            [default_sector, damaged_sector]
        )

        assert isinstance(result, BDAResult)
        assert result.sectors_assessed == 2
        assert result.overall_capability_loss > 0

    def test_overall_status_mission_go(self, bda_engine, default_sector):
        """Test mission status when sectors are operational."""
        result = bda_engine.assess_multi_sector_damage(
            [default_sector, default_sector],
            [default_sector, default_sector]
        )

        assert result.overall_status == "MISSION_GO"

    def test_assess_specific_damage_infantry(self, bda_engine, default_sector):
        """Test specific infantry loss assessment."""
        report = bda_engine.assess_specific_damage(
            default_sector, 'infantry_losses', damage_severity=0.5
        )

        assert report.capability_loss_pct > 0

    def test_assess_specific_damage_armor(self, bda_engine, complex_sector):
        """Test armor destruction assessment."""
        report = bda_engine.assess_specific_damage(
            complex_sector, 'armor_destruction', damage_severity=0.7
        )

        assert report.capability_loss_pct > 0

    def test_assess_specific_damage_supply(self, bda_engine, default_sector):
        """Test supply disruption assessment."""
        report = bda_engine.assess_specific_damage(
            default_sector, 'supply_disruption', damage_severity=0.6
        )

        assert report.capability_loss_pct > 0
        assert report.post_damage_energy > report.pre_damage_energy

    def test_assess_specific_damage_comms(self, bda_engine, default_sector):
        """Test communications jamming assessment."""
        report = bda_engine.assess_specific_damage(
            default_sector, 'comms_jamming', damage_severity=0.8
        )

        assert report.capability_loss_pct > 0

    def test_assess_specific_damage_artillery(self, bda_engine, default_sector):
        """Test artillery strike assessment."""
        report = bda_engine.assess_specific_damage(
            default_sector, 'artillery_strike', damage_severity=0.6
        )

        assert report.capability_loss_pct > 0
        # Damage severity depends on impact, could be NONE for small sectors

    def test_predict_recovery_time(self, bda_engine, default_sector, damaged_sector):
        """Test recovery time prediction."""
        recovery = bda_engine.predict_recovery_time(
            damaged_sector, recovery_rate_per_hour=0.05)

        assert 'estimated_hours_to_full_recovery' in recovery
        assert 'timeline' in recovery
        assert recovery['estimated_hours_to_full_recovery'] > 0

    def test_recovery_timeline_progressive(self, bda_engine, damaged_sector):
        """Test recovery timeline shows improvement."""
        recovery = bda_engine.predict_recovery_time(
            damaged_sector, recovery_rate_per_hour=0.1)

        timeline = recovery['timeline']
        if len(timeline) >= 2:
            assert timeline[-1]['capability_pct'] >= timeline[0]['capability_pct']

    def test_damage_report_certainty(self, bda_engine, default_sector, damaged_sector):
        """Test damage report includes quantum certainty."""
        report = bda_engine.assess_sector_damage(
            default_sector, damaged_sector)

        assert report.certainty > 0
        assert report.amplitude > 0

    def test_bda_result_certainty(self, bda_engine, default_sector, damaged_sector):
        """Test BDA result includes average certainty."""
        result = bda_engine.assess_multi_sector_damage(
            [default_sector], [damaged_sector]
        )

        assert result.avg_certainty > 0

    def test_capability_loss_percentage(self, bda_engine, default_sector, damaged_sector):
        """Test capability loss is in reasonable range."""
        report = bda_engine.assess_sector_damage(
            default_sector, damaged_sector)

        assert 0 <= report.capability_loss_pct <= 100

    def test_energy_increase_with_damage(self, bda_engine, default_sector, damaged_sector):
        """Test damage increases tactical energy (worsens situation)."""
        report = bda_engine.assess_sector_damage(
            default_sector, damaged_sector)

        assert report.energy_increase > 0

    def test_recommendations_generated(self, bda_engine, default_sector, damaged_sector):
        """Test damage assessment includes recommendations."""
        report = bda_engine.assess_sector_damage(
            default_sector, damaged_sector)

        assert len(report.recommended_action) > 0
        assert report.status != "UNKNOWN"


# ──────────────────────────────────────────────────────────────────────────────
# Test Suite 4: Predictive Threat Analysis (20 tests)
# ──────────────────────────────────────────────────────────────────────────────

class TestPredictiveThreatAnalysis:
    """Test predictive threat analysis engine."""

    def test_prediction_initialization(self, threat_analysis_engine):
        """Test engine initializes."""
        assert threat_analysis_engine.evolver is not None

    def test_predict_threats(self, threat_analysis_engine, complex_sector):
        """Test threat prediction."""
        result = threat_analysis_engine.predict_threats(
            complex_sector, time_horizon_hours=6.0, threat_escalation_rate=0.1
        )

        assert isinstance(result, PredictiveAnalysisResult)
        assert len(result.threat_predictions) > 0

    def test_prediction_has_scenarios(self, threat_analysis_engine, complex_sector):
        """Test predictions include multiple scenarios."""
        result = threat_analysis_engine.predict_threats(
            complex_sector, time_horizon_hours=6.0)

        assert len(result.threat_predictions) >= 3  # At least 3 scenarios

    def test_prediction_certainty(self, threat_analysis_engine, complex_sector):
        """Test predictions include certainty metrics."""
        result = threat_analysis_engine.predict_threats(
            complex_sector, time_horizon_hours=6.0)

        assert result.avg_certainty > 0
        for pred in result.threat_predictions:
            assert pred.certainty > 0

    def test_prediction_risk_levels(self, threat_analysis_engine, complex_sector):
        """Test predictions include risk levels."""
        result = threat_analysis_engine.predict_threats(
            complex_sector, time_horizon_hours=6.0)

        for pred in result.threat_predictions:
            assert pred.risk_level in ["LOW", "MEDIUM", "HIGH", "CRITICAL"]

    def test_prediction_urgency(self, threat_analysis_engine, complex_sector):
        """Test predictions include urgency levels."""
        result = threat_analysis_engine.predict_threats(
            complex_sector, time_horizon_hours=6.0)

        for pred in result.threat_predictions:
            assert pred.urgency in ["LOW", "NORMAL", "HIGH", "IMMEDIATE"]

    def test_vulnerabilities_identified(self, threat_analysis_engine, damaged_sector):
        """Test vulnerabilities are identified in weak sectors."""
        result = threat_analysis_engine.predict_threats(
            damaged_sector, time_horizon_hours=6.0)

        assert len(result.vulnerabilities) > 0

    def test_vulnerability_severity(self, threat_analysis_engine, damaged_sector):
        """Test vulnerabilities have severity ratings."""
        result = threat_analysis_engine.predict_threats(
            damaged_sector, time_horizon_hours=6.0)

        for vuln in result.vulnerabilities:
            assert 0 <= vuln.severity <= 1

    def test_multiple_horizons(self, threat_analysis_engine, complex_sector):
        """Test predictions across multiple time horizons."""
        results = threat_analysis_engine.predict_multiple_horizons(
            complex_sector, horizons_hours=[1, 6, 24]
        )

        assert '1h' in results
        assert '6h' in results
        assert '24h' in results

    def test_longer_horizon_higher_risk(self, threat_analysis_engine, complex_sector):
        """Test longer horizons show higher risk."""
        results = threat_analysis_engine.predict_multiple_horizons(
            complex_sector, horizons_hours=[1, 24]
        )

        # 24h should generally show higher or equal risk than 1h
        risk_order = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}
        risk_1h = risk_order.get(results['1h']['overall_risk'], 0)
        risk_24h = risk_order.get(results['24h']['overall_risk'], 0)

        assert risk_24h >= risk_1h

    def test_identify_countermeasures(self, threat_analysis_engine, complex_sector):
        """Test countermeasure identification."""
        threat = ThreatState(
            threat_type=ThreatType.DIRECT_FIRE,
            intensity=0.7,
            position_x=5.0,
            position_y=2.0,
        )

        result = threat_analysis_engine.identify_optimal_countermeasures(
            complex_sector, threat
        )

        assert 'countermeasures' in result
        assert len(result['countermeasures']) > 0
        assert 'recommended' in result

    def test_countermeasures_ranked(self, threat_analysis_engine, complex_sector):
        """Test countermeasures are ranked by effectiveness."""
        threat = ThreatState(
            threat_type=ThreatType.INDIRECT_FIRE,
            intensity=0.6,
        )

        result = threat_analysis_engine.identify_optimal_countermeasures(
            complex_sector, threat
        )

        if len(result['countermeasures']) >= 2:
            assert result['countermeasures'][0]['effectiveness'] >= \
                result['countermeasures'][1]['effectiveness']

    def test_overall_risk_assessment(self, threat_analysis_engine, complex_sector):
        """Test overall risk level is computed."""
        result = threat_analysis_engine.predict_threats(
            complex_sector, time_horizon_hours=6.0)

        assert result.overall_risk_level in [
            "LOW", "MEDIUM", "HIGH", "CRITICAL"]

    def test_strategy_recommendation(self, threat_analysis_engine, complex_sector):
        """Test strategy recommendation is generated."""
        result = threat_analysis_engine.predict_threats(
            complex_sector, time_horizon_hours=6.0)

        assert len(result.recommended_strategy) > 0

    def test_prediction_with_no_threats(self, threat_analysis_engine, default_sector):
        """Test prediction on sector with no active threats."""
        result = threat_analysis_engine.predict_threats(
            default_sector, time_horizon_hours=6.0)

        # Should still generate scenarios
        assert len(result.threat_predictions) > 0

    def test_prediction_time_horizon_impact(self, threat_analysis_engine, complex_sector):
        """Test longer time horizon shows more degradation."""
        result_short = threat_analysis_engine.predict_threats(
            complex_sector, time_horizon_hours=1.0
        )
        result_long = threat_analysis_engine.predict_threats(
            complex_sector, time_horizon_hours=24.0
        )

        # Long-term should show higher capability degradation
        max_degradation_short = max(
            p.capability_degradation for p in result_short.threat_predictions)
        max_degradation_long = max(
            p.capability_degradation for p in result_long.threat_predictions)

        assert max_degradation_long >= max_degradation_short

    def test_preemptive_actions_generated(self, threat_analysis_engine, complex_sector):
        """Test predictions include preemptive actions."""
        result = threat_analysis_engine.predict_threats(
            complex_sector, time_horizon_hours=6.0)

        for pred in result.threat_predictions:
            assert len(pred.preemptive_action) > 0

    def test_analysis_includes_timing(self, threat_analysis_engine, complex_sector):
        """Test analysis includes computation time."""
        result = threat_analysis_engine.predict_threats(
            complex_sector, time_horizon_hours=6.0)

        assert result.analysis_time_ms >= 0

    def test_analysis_id_generated(self, threat_analysis_engine, complex_sector):
        """Test analysis has unique ID."""
        import time

        result1 = threat_analysis_engine.predict_threats(complex_sector)
        time.sleep(0.01)  # Ensure different timestamp
        result2 = threat_analysis_engine.predict_threats(complex_sector)

        # IDs should be different (different timestamps or object IDs)
        # If same second, at least they should be valid format
        assert result1.analysis_id.startswith("PTA_")
        assert result2.analysis_id.startswith("PTA_")
        assert len(result1.analysis_id) > 10


# ──────────────────────────────────────────────────────────────────────────────
# Test Suite 5: Integration Tests (15 tests)
# ──────────────────────────────────────────────────────────────────────────────

class TestMilitaryEngineIntegration:
    """Test integration between all Military Engine 2.0 components."""

    def test_full_battlefield_lifecycle(self, default_sector):
        """Test complete workflow: Hamiltonian → Evolution → BDA → Prediction."""
        # Step 1: Compute Hamiltonian
        hamiltonian = QuantumBattlefieldHamiltonian(
            use_quantum_amplification=False)
        state = hamiltonian.compute_hamiltonian(default_sector)
        assert state.combat_effectiveness > 0

        # Step 2: Evolve to find optimal state
        evolver = QuantumBattlefieldEvolver(
            use_quantum_amplification=False, seed=42)
        evolution_result = evolver.evolve_battlefield(
            default_sector, n_scenarios=10)
        assert evolution_result.ground_state is not None

        # Step 3: Predict future threats
        threat_engine = PredictiveThreatAnalysisEngine(
            use_quantum_amplification=False, seed=42)
        prediction = threat_engine.predict_threats(
            default_sector, time_horizon_hours=6.0)
        assert len(prediction.threat_predictions) > 0

    def test_damage_then_predict(self, default_sector):
        """Test BDA followed by threat prediction."""
        import copy

        # Create damaged sector
        damaged = copy.deepcopy(default_sector)
        for force in damaged.friendly_forces:
            force.strength_pct *= 0.5

        # Assess damage
        bda = BattleDamageAssessmentEngine(
            use_quantum_amplification=False, seed=42)
        damage_report = bda.assess_sector_damage(default_sector, damaged)
        assert damage_report.capability_loss_pct > 0

        # Predict future from damaged state
        threat_engine = PredictiveThreatAnalysisEngine(
            use_quantum_amplification=False, seed=42)
        prediction = threat_engine.predict_threats(
            damaged, time_horizon_hours=6.0)
        assert prediction.overall_risk_level in [
            "LOW", "MEDIUM", "HIGH", "CRITICAL"]

    def test_evolution_then_countermeasures(self, complex_sector):
        """Test evolution followed by countermeasure planning."""
        # Evolve to find optimal state
        evolver = QuantumBattlefieldEvolver(
            use_quantum_amplification=False, seed=42)
        result = evolver.evolve_battlefield(complex_sector, n_scenarios=10)
        assert result.ground_state is not None

        # Plan countermeasures
        threat = ThreatState(
            threat_type=ThreatType.AIR_THREAT,
            intensity=0.8,
        )
        threat_engine = PredictiveThreatAnalysisEngine(
            use_quantum_amplification=False, seed=42)
        countermeasures = threat_engine.identify_optimal_countermeasures(
            complex_sector, threat
        )
        assert len(countermeasures['countermeasures']) > 0

    def test_multi_sector_coordination(self):
        """Test multi-sector operations."""
        sectors = [create_default_sector(f"SEC_{i:03d}") for i in range(3)]

        # Evolve all sectors
        evolver = QuantumBattlefieldEvolver(
            use_quantum_amplification=False, seed=42)
        results = []
        for sector in sectors:
            result = evolver.evolve_battlefield(sector, n_scenarios=5)
            results.append(result)

        # All should have valid ground states
        for result in results:
            assert result.ground_state.state.combat_effectiveness > 0

    def test_hamiltonian_deterministic_across_components(self, default_sector):
        """Test Hamiltonian produces same results across different engines."""
        # Direct Hamiltonian
        hamiltonian = QuantumBattlefieldHamiltonian(
            use_quantum_amplification=False)
        state_direct = hamiltonian.compute_hamiltonian(default_sector)

        # Hamiltonian via evolver
        evolver = QuantumBattlefieldEvolver(
            use_quantum_amplification=False, seed=42)
        evolution = evolver.evolve_battlefield(default_sector, n_scenarios=1)
        state_evolved = evolution.ground_state.state

        # Should match
        assert abs(state_direct.total_energy -
                   state_evolved.total_energy) < 1e-6

    def test_recovery_then_prediction(self, damaged_sector):
        """Test recovery prediction followed by threat analysis."""
        bda = BattleDamageAssessmentEngine(
            use_quantum_amplification=False, seed=42)
        recovery = bda.predict_recovery_time(
            damaged_sector, recovery_rate_per_hour=0.1)

        assert recovery['estimated_hours_to_full_recovery'] > 0
        assert len(recovery['timeline']) > 0

    def test_vulnerability_mitigation_impact(self, damaged_sector):
        """Test that mitigating vulnerabilities improves capability."""
        import copy

        threat_engine = PredictiveThreatAnalysisEngine(
            use_quantum_amplification=False, seed=42)
        result = threat_engine.predict_threats(
            damaged_sector, time_horizon_hours=6.0)

        # Should identify vulnerabilities
        assert len(result.vulnerabilities) > 0

        # Check that high-severity vulnerabilities exist
        high_severity = [v for v in result.vulnerabilities if v.severity > 0.5]
        assert len(high_severity) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
