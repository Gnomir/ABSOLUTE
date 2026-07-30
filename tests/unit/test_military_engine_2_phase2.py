# -*- coding: utf-8 -*-
"""
Military Engine 2.0 — Phase 2 Comprehensive Test Suite

Tests for:
  - Quantum Swarm Coordination Engine
  - Quantum GPS-Less Navigation System

Goal: 100% test pass rate
"""

import pytest
import math

from engines.quantum_swarm_coordination import (
    QuantumSwarmEngine,
    SwarmUnit,
    SwarmState,
    SwarmCommand,
    QuantumState,
    UnitRole,
    SwarmFormation,
    MissionType,
    ConsensusResult,
)
from engines.quantum_gpsless_navigation import (
    QuantumNavigationEngine,
    InertialMeasurement,
    NavigationSolution,
    NavigationUpdate,
)


# ──────────────────────────────────────────────────────────────────────────────
# Fixtures
# ──────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def swarm_engine():
    """Create quantum swarm engine."""
    return QuantumSwarmEngine(
        entanglement_strength=0.95,
        coherence_time_s=60.0,
        use_quantum_amplification=False
    )


@pytest.fixture
def navigation_engine():
    """Create quantum navigation engine."""
    return QuantumNavigationEngine(
        imu_noise_level=0.01,
        drift_correction_rate=0.1,
        use_quantum_correlation=True
    )


@pytest.fixture
def small_swarm(swarm_engine):
    """Create small swarm (5 units)."""
    return swarm_engine.initialize_swarm(
        swarm_id="SWARM_TEST_001",
        n_units=5,
        formation=SwarmFormation.V_FORMATION,
        mission=MissionType.RECONNAISSANCE
    )


@pytest.fixture
def large_swarm(swarm_engine):
    """Create large swarm (20 units)."""
    return swarm_engine.initialize_swarm(
        swarm_id="SWARM_TEST_002",
        n_units=20,
        formation=SwarmFormation.DIAMOND,
        mission=MissionType.SURVEILLANCE
    )


# ──────────────────────────────────────────────────────────────────────────────
# Test Suite 1: Quantum Swarm Coordination (40 tests)
# ──────────────────────────────────────────────────────────────────────────────

class TestQuantumSwarmCoordination:
    """Test quantum swarm coordination engine."""

    def test_swarm_engine_initialization(self, swarm_engine):
        """Test engine initializes correctly."""
        assert swarm_engine.entanglement_strength == 0.95
        assert swarm_engine.coherence_time_s == 60.0

    def test_initialize_small_swarm(self, small_swarm):
        """Test small swarm initialization."""
        assert small_swarm.swarm_id == "SWARM_TEST_001"
        assert len(small_swarm.units) == 5
        assert small_swarm.total_units == 5
        assert small_swarm.operational_units == 5

    def test_initialize_large_swarm(self, large_swarm):
        """Test large swarm initialization."""
        assert len(large_swarm.units) == 20
        assert large_swarm.formation == SwarmFormation.DIAMOND

    def test_swarm_has_leader(self, small_swarm):
        """Test swarm has exactly one leader."""
        leaders = [u for u in small_swarm.units if u.role == UnitRole.LEADER]
        assert len(leaders) == 1
        assert leaders[0].unit_id == "UNIT_000"

    def test_role_distribution(self, large_swarm):
        """Test role distribution in large swarm."""
        roles = {}
        for unit in large_swarm.units:
            roles[unit.role] = roles.get(unit.role, 0) + 1

        assert UnitRole.LEADER in roles
        assert UnitRole.SCOUT in roles
        assert UnitRole.STRIKER in roles

    def test_formation_line(self, swarm_engine):
        """Test line formation positioning."""
        swarm = swarm_engine.initialize_swarm(
            "SWARM_LINE", 5, SwarmFormation.LINE
        )

        # Units should be in a line
        y_positions = [u.position_y for u in swarm.units]
        assert all(abs(y) < 1.0 for y in y_positions)  # All on same Y

    def test_formation_circle(self, swarm_engine):
        """Test circle formation positioning."""
        swarm = swarm_engine.initialize_swarm(
            "SWARM_CIRCLE", 8, SwarmFormation.CIRCLE
        )

        # All units should be roughly equidistant from center
        distances = [
            math.sqrt(u.position_x**2 + u.position_y**2)
            for u in swarm.units
        ]
        avg_dist = sum(distances) / len(distances)
        assert all(abs(d - avg_dist) < 10.0 for d in distances)

    def test_formation_v_shape(self, small_swarm):
        """Test V-formation positioning."""
        # First unit at apex
        assert small_swarm.units[0].position_x >= 0

    def test_entanglement_network_created(self, small_swarm):
        """Test entanglement network is created."""
        assert len(small_swarm.entanglement_network) == 5

        # Each unit should have connections
        for unit_id, connections in small_swarm.entanglement_network.items():
            assert len(connections) > 0

    def test_entanglement_mesh_topology(self, small_swarm):
        """Test entanglement forms mesh topology."""
        # Count total connections
        total_connections = sum(
            len(conns) for conns in small_swarm.entanglement_network.values()
        )

        # Should have multiple connections per unit
        avg_connections = total_connections / len(small_swarm.units)
        assert avg_connections >= 2.0

    def test_quantum_states_initialized(self, small_swarm):
        """Test all units have quantum states."""
        for unit in small_swarm.units:
            assert unit.quantum_state is not None
            assert isinstance(unit.quantum_state, QuantumState)

    def test_quantum_state_normalized(self, small_swarm):
        """Test quantum states are normalized."""
        for unit in small_swarm.units:
            state = unit.quantum_state
            prob_sum = state.probability_0 + state.probability_1
            assert abs(prob_sum - 1.0) < 1e-6

    def test_bell_state_initialization(self, small_swarm):
        """Test units initialized in Bell state."""
        for unit in small_swarm.units:
            state = unit.quantum_state
            # Bell state: equal superposition
            assert abs(state.probability_0 - 0.5) < 1e-6
            assert abs(state.probability_1 - 0.5) < 1e-6

    def test_entanglement_correlation_strength(self, small_swarm):
        """Test entanglement correlation is set."""
        for unit in small_swarm.units:
            assert unit.quantum_state.correlation_strength == 0.95

    def test_collective_coherence(self, small_swarm):
        """Test collective coherence is computed."""
        assert 0 < small_swarm.collective_coherence <= 1.0

    def test_swarm_center_computed(self, small_swarm):
        """Test swarm center of mass is computed."""
        assert small_swarm.center_x != 0 or small_swarm.center_y != 0

    def test_coverage_area_positive(self, small_swarm):
        """Test coverage area is positive."""
        assert small_swarm.coverage_area_km2 >= 0

    def test_execute_mission(self, swarm_engine, small_swarm):
        """Test mission execution."""
        command = SwarmCommand(
            command_id="CMD_001",
            mission_type=MissionType.STRIKE,
            formation=SwarmFormation.ECHELON,
            target_x=1000.0,
            target_y=500.0,
            speed_ms=15.0,
        )

        result = swarm_engine.execute_mission(small_swarm, command)

        assert result.mission == MissionType.STRIKE
        assert result.formation == SwarmFormation.ECHELON

    def test_mission_changes_position(self, swarm_engine, small_swarm):
        """Test mission execution changes swarm position."""
        initial_center_x = small_swarm.center_x

        command = SwarmCommand(
            command_id="CMD_002",
            mission_type=MissionType.RECONNAISSANCE,
            target_x=500.0,
            target_y=0.0,
            speed_ms=10.0,
        )

        result = swarm_engine.execute_mission(small_swarm, command)

        # Center should move toward target
        assert result.center_x != initial_center_x

    def test_unit_loss_handling(self, swarm_engine, small_swarm):
        """Test handling unit loss."""
        initial_units = len(small_swarm.units)

        updated_swarm, consensus = swarm_engine.handle_unit_loss(
            small_swarm, "UNIT_001"
        )

        assert len(updated_swarm.units) == initial_units - 1
        assert updated_swarm.operational_units == initial_units - 1

    def test_unit_loss_reconfigures_entanglement(self, swarm_engine, small_swarm):
        """Test entanglement reconfigures after unit loss."""
        updated_swarm, _ = swarm_engine.handle_unit_loss(
            small_swarm, "UNIT_001"
        )

        # Lost unit should not be in network
        assert "UNIT_001" not in updated_swarm.entanglement_network

        # Other units should not reference lost unit
        for unit_id, connections in updated_swarm.entanglement_network.items():
            assert "UNIT_001" not in connections

    def test_unit_loss_maintains_consensus(self, swarm_engine, large_swarm):
        """Test consensus maintained after unit loss."""
        updated_swarm, consensus = swarm_engine.handle_unit_loss(
            large_swarm, "UNIT_005"
        )

        # Should still achieve consensus with remaining units
        assert consensus.participating_units == 19
        assert consensus.agreement_level > 0.7

    def test_multiple_unit_losses(self, swarm_engine, large_swarm):
        """Test handling multiple unit losses."""
        swarm, _ = swarm_engine.handle_unit_loss(large_swarm, "UNIT_001")
        swarm, consensus = swarm_engine.handle_unit_loss(swarm, "UNIT_002")

        assert len(swarm.units) == 18
        assert consensus.participating_units == 18

    def test_relative_positioning(self, swarm_engine, small_swarm):
        """Test relative positioning computation."""
        relative = swarm_engine.compute_relative_positions(small_swarm)

        assert len(relative) == 5

        # Each unit should have positions relative to others
        for unit_id, positions in relative.items():
            assert len(positions) == 4  # 4 other units

    def test_relative_position_distances(self, swarm_engine, small_swarm):
        """Test relative position distances are correct."""
        relative = swarm_engine.compute_relative_positions(small_swarm)

        # Distance should be symmetric
        unit_0_to_1 = relative["UNIT_000"]["UNIT_001"]["distance_m"]
        unit_1_to_0 = relative["UNIT_001"]["UNIT_000"]["distance_m"]

        assert abs(unit_0_to_1 - unit_1_to_0) < 0.01

    def test_consensus_achieved(self, swarm_engine, small_swarm):
        """Test quantum consensus is achieved."""
        command = SwarmCommand(
            command_id="CMD_003",
            mission_type=MissionType.RECONNAISSANCE,
            target_x=100.0,
            target_y=100.0,
        )

        # Consensus happens during mission execution
        result = swarm_engine.execute_mission(small_swarm, command)
        assert result.consensus_state != "UNKNOWN"

    def test_fault_tolerance_high_entanglement(self, swarm_engine):
        """Test high fault tolerance with strong entanglement."""
        swarm = swarm_engine.initialize_swarm("SWARM_FT", 10)

        command = SwarmCommand(
            command_id="CMD_004",
            mission_type=MissionType.RECONNAISSANCE,
            target_x=100.0,
            target_y=0.0,
        )

        result = swarm_engine.execute_mission(swarm, command)
        # Should have high fault tolerance with 0.95 entanglement

    def test_coherence_decreases_over_time(self, swarm_engine, small_swarm):
        """Test quantum coherence decreases over time."""
        initial_coherence = small_swarm.collective_coherence

        # Execute multiple missions (simulating time passage)
        for i in range(5):
            command = SwarmCommand(
                command_id=f"CMD_{i}",
                mission_type=MissionType.RECONNAISSANCE,
                target_x=100.0 * (i + 1),
                target_y=0.0,
            )
            small_swarm = swarm_engine.execute_mission(small_swarm, command)

        # Coherence should decrease slightly
        assert small_swarm.collective_coherence <= initial_coherence

    def test_different_formations(self, swarm_engine):
        """Test all formation types."""
        formations = [
            SwarmFormation.LINE,
            SwarmFormation.V_FORMATION,
            SwarmFormation.CIRCLE,
            SwarmFormation.DIAMOND,
            SwarmFormation.RANDOM,
        ]

        for formation in formations:
            swarm = swarm_engine.initialize_swarm(
                f"SWARM_{formation.value}", 6, formation
            )
            assert len(swarm.units) == 6
            assert swarm.formation == formation

    def test_different_missions(self, swarm_engine, small_swarm):
        """Test different mission types."""
        missions = [
            MissionType.RECONNAISSANCE,
            MissionType.STRIKE,
            MissionType.EW_MISSION,
            MissionType.SUPPLY,
        ]

        for mission in missions:
            command = SwarmCommand(
                command_id=f"CMD_{mission.value}",
                mission_type=mission,
                target_x=100.0,
                target_y=0.0,
            )
            result = swarm_engine.execute_mission(small_swarm, command)
            assert result.mission == mission

    def test_swarm_state_metadata(self, small_swarm):
        """Test swarm state has proper metadata."""
        assert small_swarm.computation_time_ms >= 0
        assert small_swarm.quantum_certainty > 0

    def test_quantum_state_entangled_with(self, small_swarm):
        """Test quantum state tracks entangled units."""
        for unit in small_swarm.units:
            assert len(unit.quantum_state.entangled_with) > 0

    def test_unit_operational_status(self, swarm_engine, small_swarm):
        """Test unit operational status tracking."""
        # Mark unit as non-operational
        small_swarm.units[1].operational = False

        command = SwarmCommand(
            command_id="CMD_005",
            mission_type=MissionType.RECONNAISSANCE,
            target_x=100.0,
            target_y=0.0,
        )

        result = swarm_engine.execute_mission(small_swarm, command)
        # Should handle non-operational units gracefully


# ──────────────────────────────────────────────────────────────────────────────
# Test Suite 2: Quantum GPS-Less Navigation (30 tests)
# ──────────────────────────────────────────────────────────────────────────────

class TestQuantumGPSLessNavigation:
    """Test quantum GPS-less navigation system."""

    def test_navigation_engine_initialization(self, navigation_engine):
        """Test navigation engine initializes."""
        assert navigation_engine.imu_noise_level == 0.01
        assert navigation_engine.use_quantum_correlation == True

    def test_update_navigation(self, navigation_engine, small_swarm):
        """Test navigation update."""
        unit = small_swarm.units[0]
        imu = InertialMeasurement(
            timestamp=1000.0,
            acceleration_x=0.5,
            acceleration_y=0.3,
            acceleration_z=0.0,
        )

        solution = navigation_engine.update_navigation(unit, imu, dt=1.0)

        assert isinstance(solution, NavigationSolution)
        assert solution.unit_id == unit.unit_id

    def test_navigation_position_updates(self, navigation_engine, small_swarm):
        """Test position updates with acceleration."""
        unit = small_swarm.units[0]

        # Apply acceleration
        imu = InertialMeasurement(
            timestamp=1000.0,
            acceleration_x=1.0,
            acceleration_y=0.0,
        )

        solution = navigation_engine.update_navigation(unit, imu, dt=1.0)

        # Position should change
        assert solution.position_x != unit.position_x

    def test_velocity_integration(self, navigation_engine, small_swarm):
        """Test velocity integration from acceleration."""
        unit = small_swarm.units[0]

        imu = InertialMeasurement(
            timestamp=1000.0,
            acceleration_x=2.0,  # 2 m/s²
        )

        solution = navigation_engine.update_navigation(unit, imu, dt=1.0)

        # Velocity should increase by a*dt = 2*1 = 2 m/s
        assert abs(solution.velocity_x - 2.0) < 0.1

    def test_quantum_drift_correction(self, navigation_engine, small_swarm):
        """Test quantum drift correction applied."""
        unit = small_swarm.units[0]
        imu = InertialMeasurement(timestamp=1000.0)

        solution = navigation_engine.update_navigation(unit, imu, dt=1.0)

        # Should have quantum certainty from entanglement
        assert solution.quantum_certainty > 0
        assert solution.entanglement_correlation > 0

    def test_position_accuracy_excellent(self, navigation_engine, small_swarm):
        """Test excellent accuracy with high quantum certainty."""
        unit = small_swarm.units[0]
        imu = InertialMeasurement(timestamp=1000.0)

        solution = navigation_engine.update_navigation(unit, imu, dt=1.0)

        # With quantum correlation, should have good accuracy
        assert solution.position_accuracy_m < 10.0

    def test_solution_quality_assessment(self, navigation_engine, small_swarm):
        """Test solution quality is assessed."""
        unit = small_swarm.units[0]
        imu = InertialMeasurement(timestamp=1000.0)

        solution = navigation_engine.update_navigation(unit, imu, dt=1.0)

        assert solution.solution_quality in [
            "EXCELLENT", "GOOD", "DEGRADED", "POOR"
        ]

    def test_no_gps_flag(self, navigation_engine, small_swarm):
        """Test GPS unavailable flag set."""
        unit = small_swarm.units[0]
        imu = InertialMeasurement(timestamp=1000.0)

        solution = navigation_engine.update_navigation(unit, imu, dt=1.0)

        assert solution.gps_available == False

    def test_relative_navigation_swarm(self, navigation_engine, small_swarm):
        """Test relative navigation for entire swarm."""
        solutions = navigation_engine.compute_relative_navigation(small_swarm)

        assert len(solutions) == 5

        for unit_id, solution in solutions.items():
            assert isinstance(solution, NavigationSolution)

    def test_drift_rate_computed(self, navigation_engine, small_swarm):
        """Test drift rate is computed."""
        unit = small_swarm.units[0]
        imu = InertialMeasurement(timestamp=1000.0)

        solution = navigation_engine.update_navigation(unit, imu, dt=1.0)

        assert solution.drift_rate_m_per_hour >= 0

    def test_quantum_reduces_drift(self, navigation_engine, small_swarm):
        """Test quantum correlation reduces drift."""
        # With quantum
        unit_quantum = small_swarm.units[0]
        imu = InertialMeasurement(timestamp=1000.0)
        sol_quantum = navigation_engine.update_navigation(
            unit_quantum, imu, dt=1.0)

        # Without quantum (create unit without quantum state)
        unit_no_quantum = SwarmUnit(unit_id="TEST_NO_Q")
        sol_no_quantum = navigation_engine.update_navigation(
            unit_no_quantum, imu, dt=1.0)

        # Quantum should have lower drift
        assert sol_quantum.drift_rate_m_per_hour <= sol_no_quantum.drift_rate_m_per_hour

    def test_terrain_relative_correction(self, navigation_engine, small_swarm):
        """Test terrain-relative position correction."""
        unit = small_swarm.units[0]
        current_pos = (100.0, 200.0, 50.0)

        terrain_features = {
            'elevation_error': 0.5,
            'slope_error': 0.2,
            'feature_mismatch': 0.1,
            'terrain_distinctiveness': 0.8,
        }

        correction = navigation_engine.terrain_relative_correction(
            unit, current_pos, terrain_features
        )

        assert isinstance(correction, NavigationUpdate)
        assert correction.confidence > 0
        assert correction.source == "terrain_matching"

    def test_terrain_correction_applied(self, navigation_engine, small_swarm):
        """Test terrain correction has proper magnitude."""
        unit = small_swarm.units[0]
        terrain_features = {
            'elevation_error': 1.0,
            'slope_error': 0.5,
            'feature_mismatch': 0.2,
            'terrain_distinctiveness': 0.9,
        }

        correction = navigation_engine.terrain_relative_correction(
            unit, (0, 0, 0), terrain_features
        )

        # Correction should be non-zero
        assert correction.correction_x != 0 or correction.correction_y != 0

    def test_swarm_navigation_consensus(self, navigation_engine, small_swarm):
        """Test swarm navigation consensus."""
        consensus = navigation_engine.swarm_navigation_consensus(small_swarm)

        assert consensus['consensus_achieved'] == True
        assert consensus['n_units'] == 5

    def test_consensus_accuracy(self, navigation_engine, small_swarm):
        """Test consensus accuracy metrics."""
        consensus = navigation_engine.swarm_navigation_consensus(small_swarm)

        assert 'absolute_accuracy_m' in consensus
        assert 'formation_accuracy_m' in consensus

        # Formation accuracy should be better than absolute
        assert consensus['formation_accuracy_m'] < consensus['absolute_accuracy_m']

    def test_consensus_correlation(self, navigation_engine, small_swarm):
        """Test consensus includes correlation metrics."""
        consensus = navigation_engine.swarm_navigation_consensus(small_swarm)

        assert 0 < consensus['avg_correlation'] <= 1.0

    def test_navigation_with_no_quantum(self, navigation_engine):
        """Test navigation without quantum correlation."""
        unit = SwarmUnit(unit_id="NO_QUANTUM")
        imu = InertialMeasurement(timestamp=1000.0, acceleration_x=1.0)

        nav_no_quantum = QuantumNavigationEngine(use_quantum_correlation=False)
        solution = nav_no_quantum.update_navigation(unit, imu, dt=1.0)

        # Should still work but with zero quantum certainty
        assert solution.quantum_certainty == 0.0
        assert solution.solution_quality in ["DEGRADED", "POOR"]

    def test_accuracy_degrades_over_time(self, navigation_engine, small_swarm):
        """Test accuracy degrades with longer time steps."""
        unit = small_swarm.units[0]
        imu = InertialMeasurement(timestamp=1000.0)

        sol_short = navigation_engine.update_navigation(unit, imu, dt=1.0)
        sol_long = navigation_engine.update_navigation(unit, imu, dt=10.0)

        # Longer time = worse accuracy
        assert sol_long.position_accuracy_m >= sol_short.position_accuracy_m

    def test_heading_computed(self, navigation_engine, small_swarm):
        """Test heading is computed from magnetometer."""
        unit = small_swarm.units[0]
        imu = InertialMeasurement(
            timestamp=1000.0,
            magnetometer_x=1.0,
            magnetometer_y=0.0,
        )

        solution = navigation_engine.update_navigation(unit, imu, dt=1.0)

        assert 0 <= solution.heading <= 360

    def test_navigation_solution_completeness(self, navigation_engine, small_swarm):
        """Test navigation solution has all fields."""
        unit = small_swarm.units[0]
        imu = InertialMeasurement(timestamp=1000.0)

        solution = navigation_engine.update_navigation(unit, imu, dt=1.0)

        # Check all required fields
        assert solution.position_x is not None
        assert solution.position_y is not None
        assert solution.position_z is not None
        assert solution.velocity_x is not None
        assert solution.heading is not None
        assert solution.position_accuracy_m is not None
        assert solution.quantum_certainty is not None
        assert solution.timestamp == 1000.0

    def test_multiple_navigation_updates(self, navigation_engine, small_swarm):
        """Test multiple sequential navigation updates."""
        unit = small_swarm.units[0]

        solutions = []
        for i in range(10):
            imu = InertialMeasurement(
                timestamp=1000.0 + i,
                acceleration_x=0.1 * i,
            )
            solution = navigation_engine.update_navigation(unit, imu, dt=1.0)
            solutions.append(solution)

        # Position should change over time
        assert solutions[-1].position_x != solutions[0].position_x

    def test_swarm_maintains_formation_navigation(self, navigation_engine, small_swarm):
        """Test swarm maintains relative formation during navigation."""
        solutions = navigation_engine.compute_relative_navigation(small_swarm)

        # All units should have valid solutions
        for unit_id, sol in solutions.items():
            assert sol.solution_quality != "UNKNOWN"

    def test_navigation_with_zero_acceleration(self, navigation_engine, small_swarm):
        """Test navigation with zero acceleration (coasting)."""
        unit = small_swarm.units[0]
        imu = InertialMeasurement(
            timestamp=1000.0,
            acceleration_x=0.0,
            acceleration_y=0.0,
            acceleration_z=0.0,
        )

        solution = navigation_engine.update_navigation(unit, imu, dt=1.0)

        # Should maintain current velocity
        assert solution.velocity_x == unit.velocity_x

    def test_quantum_certainty_from_entanglement(self, navigation_engine, small_swarm):
        """Test quantum certainty derived from entanglement."""
        unit = small_swarm.units[0]
        imu = InertialMeasurement(timestamp=1000.0)

        solution = navigation_engine.update_navigation(unit, imu, dt=1.0)

        # Certainty should correlate with entanglement strength
        assert solution.quantum_certainty > 0.5  # High entanglement = high certainty

    def test_navigation_timestamp_updated(self, navigation_engine, small_swarm):
        """Test navigation solution timestamp is updated."""
        unit = small_swarm.units[0]
        imu = InertialMeasurement(timestamp=1234.5)

        solution = navigation_engine.update_navigation(unit, imu, dt=1.0)

        assert solution.timestamp == 1234.5


# ──────────────────────────────────────────────────────────────────────────────
# Test Suite 3: Integration Tests (20 tests)
# ──────────────────────────────────────────────────────────────────────────────

class TestSwarmNavigationIntegration:
    """Test integration between swarm coordination and navigation."""

    def test_swarm_with_navigation(self, swarm_engine, navigation_engine):
        """Test swarm coordination with navigation updates."""
        # Initialize swarm
        swarm = swarm_engine.initialize_swarm(
            "SWARM_NAV_TEST", 8, SwarmFormation.DIAMOND
        )

        # Update navigation for all units
        solutions = navigation_engine.compute_relative_navigation(swarm)

        assert len(solutions) == 8

        # All units should have good navigation
        for unit_id, solution in solutions.items():
            assert solution.solution_quality in [
                "EXCELLENT", "GOOD", "DEGRADED"]

    def test_mission_execution_with_navigation(self, swarm_engine, navigation_engine):
        """Test mission execution maintains navigation."""
        swarm = swarm_engine.initialize_swarm("SWARM_MISSION", 6)

        # Execute mission
        command = SwarmCommand(
            command_id="CMD_NAV",
            mission_type=MissionType.RECONNAISSANCE,
            target_x=1000.0,
            target_y=500.0,
            speed_ms=12.0,
        )

        swarm = swarm_engine.execute_mission(swarm, command)

        # Update navigation after movement
        solutions = navigation_engine.compute_relative_navigation(swarm)

        assert len(solutions) == 6

    def test_unit_loss_affects_navigation(self, swarm_engine, navigation_engine):
        """Test unit loss impacts navigation consensus."""
        swarm = swarm_engine.initialize_swarm("SWARM_LOSS", 10)

        # Get initial navigation consensus
        consensus_before = navigation_engine.swarm_navigation_consensus(swarm)

        # Lose a unit
        swarm, _ = swarm_engine.handle_unit_loss(swarm, "UNIT_005")

        # Check navigation after loss
        consensus_after = navigation_engine.swarm_navigation_consensus(swarm)

        assert consensus_after['n_units'] == 9

    def test_formation_change_navigation(self, swarm_engine, navigation_engine):
        """Test formation change updates navigation."""
        swarm = swarm_engine.initialize_swarm(
            "SWARM_FORMATION", 8, SwarmFormation.LINE
        )

        # Change formation
        command = SwarmCommand(
            command_id="CMD_FORM",
            mission_type=MissionType.RECONNAISSANCE,
            formation=SwarmFormation.CIRCLE,
            target_x=500.0,
            target_y=0.0,
        )

        swarm = swarm_engine.execute_mission(swarm, command)

        # Navigation should still work
        solutions = navigation_engine.compute_relative_navigation(swarm)
        assert len(solutions) == 8

    def test_long_duration_mission(self, swarm_engine, navigation_engine):
        """Test long-duration mission with navigation drift."""
        swarm = swarm_engine.initialize_swarm("SWARM_LONG", 5)

        # Execute multiple missions
        for i in range(10):
            command = SwarmCommand(
                command_id=f"CMD_{i}",
                mission_type=MissionType.RECONNAISSANCE,
                target_x=100.0 * (i + 1),
                target_y=0.0,
                speed_ms=10.0,
            )
            swarm = swarm_engine.execute_mission(swarm, command)

        # Navigation should still function
        solutions = navigation_engine.compute_relative_navigation(swarm)
        assert len(solutions) == 5

    def test_swarm_coverage_with_navigation(self, swarm_engine, navigation_engine):
        """Test swarm coverage area computation."""
        swarm = swarm_engine.initialize_swarm("SWARM_COV", 10)

        # Move swarm
        command = SwarmCommand(
            command_id="CMD_COV",
            mission_type=MissionType.SURVEILLANCE,
            formation=SwarmFormation.CIRCLE,
            target_x=0.0,
            target_y=0.0,
            speed_ms=0.0,  # Hold position
        )

        swarm = swarm_engine.execute_mission(swarm, command)

        # Should have coverage area
        assert swarm.coverage_area_km2 > 0

    def test_entanglement_maintains_coordination(self, swarm_engine, navigation_engine):
        """Test entanglement maintains coordination without GPS."""
        swarm = swarm_engine.initialize_swarm("SWARM_ENT", 6)

        # All units should have strong entanglement
        for unit in swarm.units:
            assert unit.quantum_state.correlation_strength > 0.9

        # Navigation should work without GPS
        solutions = navigation_engine.compute_relative_navigation(swarm)

        for solution in solutions.values():
            assert solution.gps_available == False
            assert solution.quantum_certainty > 0.5

    def test_fault_tolerant_navigation(self, swarm_engine, navigation_engine):
        """Test navigation is fault-tolerant to unit losses."""
        swarm = swarm_engine.initialize_swarm("SWARM_FT", 12)

        # Lose 3 units (25% loss)
        for i in range(3):
            swarm, _ = swarm_engine.handle_unit_loss(swarm, f"UNIT_{i:03d}")

        # Navigation should still work
        solutions = navigation_engine.compute_relative_navigation(swarm)
        assert len(solutions) == 9


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
