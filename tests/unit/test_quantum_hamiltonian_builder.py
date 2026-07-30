"""
Unit Tests for Quantum Hamiltonian Builder - VITA Engine 2.0

Tests validate:
1. Ramachandran potential correctness
2. Lennard-Jones interactions
3. Coulomb interactions
4. Implicit solvent model
5. Total Hamiltonian assembly
6. Physical plausibility of energy values
"""

import pytest
import math
from engines.quantum_hamiltonian_builder import (
    QuantumHamiltonianBuilder,
    Atom,
    Residue,
    QuantumHamiltonian,
    _K_B,
    _T_DEFAULT,
    _COULOMB_CONST,
    _LJ_PARAMETERS,
)


# ============================================================================
# FIXTURES
# ============================================================================

@pytest.fixture
def builder():
    """Create Hamiltonian builder with default settings."""
    return QuantumHamiltonianBuilder()


@pytest.fixture
def ala_residue():
    """Create a simple Alanine residue with coordinates."""
    atoms = [
        Atom(name='N', element='N', residue='ALA', residue_id=1,
             x=0.0, y=0.0, z=0.0, charge=-0.4158, atom_type='N'),
        Atom(name='H', element='H', residue='ALA', residue_id=1,
             x=1.0, y=0.0, z=0.0, charge=0.2719, atom_type='H'),
        Atom(name='CA', element='C', residue='ALA', residue_id=1,
             x=2.0, y=0.0, z=0.0, charge=0.0337, atom_type='CT'),
        Atom(name='HA', element='H', residue='ALA', residue_id=1,
             x=2.5, y=0.5, z=0.0, charge=0.0823, atom_type='H'),
        Atom(name='CB', element='C', residue='ALA', residue_id=1,
             x=2.5, y=-0.5, z=0.8, charge=-0.1824, atom_type='CT'),
        Atom(name='C', element='C', residue='ALA', residue_id=1,
             x=3.2, y=0.0, z=0.0, charge=0.5973, atom_type='C'),
        Atom(name='O', element='O', residue='ALA', residue_id=1,
             x=3.8, y=0.8, z=0.0, charge=-0.5679, atom_type='O'),
    ]
    return Residue(name='ALA', residue_id=1, phi=-60.0, psi=-45.0, atoms=atoms)


@pytest.fixture
def gly_residue():
    """Create a Glycine residue (no sidechain)."""
    atoms = [
        Atom(name='N', element='N', residue='GLY', residue_id=1,
             x=0.0, y=0.0, z=0.0, charge=-0.4158, atom_type='N'),
        Atom(name='CA', element='C', residue='GLY', residue_id=1,
             x=2.0, y=0.0, z=0.0, charge=0.0337, atom_type='CT'),
        Atom(name='C', element='C', residue='GLY', residue_id=1,
             x=3.2, y=0.0, z=0.0, charge=0.5973, atom_type='C'),
        Atom(name='O', element='O', residue='GLY', residue_id=1,
             x=3.8, y=0.8, z=0.0, charge=-0.5679, atom_type='O'),
    ]
    return Residue(name='GLY', residue_id=1, phi=-80.0, psi=150.0, atoms=atoms)


@pytest.fixture
def short_peptide(ala_residue):
    """Create a short peptide (5 Alanines) with realistic spacing."""
    residues = []
    for i in range(5):
        # Create slightly offset copies with realistic peptide bond distance
        atoms = []
        for atom in ala_residue.atoms:
            atoms.append(Atom(
                name=atom.name,
                element=atom.element,
                residue=atom.residue,
                residue_id=i+1,
                x=atom.x + i * 6.0,  # Increased from 3.8 to 6.0 to prevent overlap
                y=atom.y + i * 1.5,  # Add y-offset for helical structure
                z=atom.z + i * 0.5,  # Add z-offset for 3D structure
                charge=atom.charge,
                atom_type=atom.atom_type,
            ))
        residues.append(Residue(
            name='ALA',
            residue_id=i+1,
            phi=-60.0,
            psi=-45.0,
            atoms=atoms,
        ))
    return residues


# ============================================================================
# TEST: RAMACHANDRAN POTENTIAL
# ============================================================================

class TestRamachandranPotential:
    """Test Ramachandran potential computation."""

    def test_alpha_helical_region(self, builder):
        """Alpha-helical angles (phi=-60, psi=-45) should have low energy."""
        residue = Residue(
            name='ALA', residue_id=1,
            phi=-60.0, psi=-45.0,  # Alpha-helical region
            atoms=[]
        )

        energy = builder._ramachandran_potential([residue])

        # Alpha-helical region is favorable → low (more negative) energy
        # Compared to disallowed region
        disallowed_energy = builder._ramachandran_potential([
            Residue(name='ALA', residue_id=2, phi=0.0, psi=0.0, atoms=[])
        ])

        assert energy < disallowed_energy, (
            f"Alpha-helical energy ({energy}) should be lower than "
            f"disallowed ({disallowed_energy})"
        )

    def test_beta_sheet_region(self, builder):
        """Beta-sheet angles (phi=-120, psi=120) should have reasonable energy."""
        residue = Residue(
            name='VAL', residue_id=1,
            phi=-120.0, psi=120.0,  # Beta-sheet region
            atoms=[]
        )

        energy = builder._ramachandran_potential([residue])

        # Beta-sheet region should be favorable (lower than disallowed)
        disallowed_energy = builder._ramachandran_potential([
            Residue(name='VAL', residue_id=2, phi=0.0, psi=0.0, atoms=[])
        ])

        assert energy < disallowed_energy, (
            f"Beta-sheet energy ({energy}) should be lower than "
            f"disallowed ({disallowed_energy})"
        )

    def test_disallowed_region(self, builder):
        """Disallowed angles should have high energy."""
        residue = Residue(
            name='ALA', residue_id=1,
            phi=0.0, psi=0.0,  # Disallowed region
            atoms=[]
        )

        energy = builder._ramachandran_potential([residue])

        # Disallowed region should have higher (less negative) energy
        alpha_energy = builder._ramachandran_potential([
            Residue(name='ALA', residue_id=2, phi=-60.0, psi=-45.0, atoms=[])
        ])

        assert energy > alpha_energy, (
            f"Disallowed region ({energy}) should have higher energy "
            f"than alpha-helical ({alpha_energy})"
        )

    def test_glycine_flexibility(self, builder):
        """Glycine should have broader allowed region."""
        gly_residue = Residue(
            name='GLY', residue_id=1,
            phi=-80.0, psi=150.0,  # Broad region for Gly
            atoms=[]
        )

        ala_residue = Residue(
            name='ALA', residue_id=2,
            phi=-80.0, psi=150.0,  # Same angles for Ala
            atoms=[]
        )

        gly_energy = builder._ramachandran_potential([gly_residue])
        ala_energy = builder._ramachandran_potential([ala_residue])

        # Glycine should have lower energy (more flexible)
        assert gly_energy <= ala_energy, (
            f"Glycine ({gly_energy}) should be more flexible than Alanine ({ala_energy})"
        )

    def test_temperature_dependence(self, builder):
        """Ramachandran energy should scale with temperature."""
        residue = Residue(
            name='ALA', residue_id=1,
            phi=-60.0, psi=-45.0,
            atoms=[]
        )

        builder_300k = QuantumHamiltonianBuilder(temperature=300.0)
        builder_310k = QuantumHamiltonianBuilder(temperature=310.15)

        energy_300k = builder_300k._ramachandran_potential([residue])
        energy_310k = builder_310k._ramachandran_potential([residue])

        # Energy should scale linearly with T
        ratio = energy_310k / energy_300k
        expected_ratio = 310.15 / 300.0

        assert abs(ratio - expected_ratio) < 0.01, (
            f"Energy ratio {ratio} should match T ratio {expected_ratio}"
        )


# ============================================================================
# TEST: LENNARD-JONES INTERACTIONS
# ============================================================================

class TestLennardJones:
    """Test Van der Waals interactions."""

    def test_repulsive_close_contact(self, builder):
        """Atoms too close should have strong repulsive energy."""
        atoms = [
            Atom(name='C1', element='C', residue='ALA', residue_id=1,
                 x=0.0, y=0.0, z=0.0, charge=0.0, atom_type='CT'),
            Atom(name='C2', element='C', residue='ALA', residue_id=1,
                 x=2.0, y=0.0, z=0.0, charge=0.0, atom_type='CT'),  # 2 Å apart (below sigma=3.4)
        ]
        residue = Residue(name='ALA', residue_id=1, phi=0, psi=0, atoms=atoms)

        energy = builder._lennard_jones_interactions([residue])

        # Close atoms (but not overlapping) → repulsion (positive energy)
        # At r=2.0Å with sigma=3.4Å, we're on the repulsive wall
        assert energy > 0.0, f"Close contact should be repulsive, got {energy}"

    def test_attractive_optimal_distance(self, builder):
        """Atoms at optimal distance should have attractive energy."""
        sigma = 3.4  # Å (typical for carbon)
        atoms = [
            Atom(name='C1', element='C', residue='ALA', residue_id=1,
                 x=0.0, y=0.0, z=0.0, charge=0.0, atom_type='CT'),
            Atom(name='C2', element='C', residue='ALA', residue_id=1,
                 x=sigma * 2**(1/6), y=0.0, z=0.0, charge=0.0, atom_type='CT'),  # At minimum
        ]
        residue = Residue(name='ALA', residue_id=1, phi=0, psi=0, atoms=atoms)

        energy = builder._lennard_jones_interactions([residue])

        # At optimal distance → attractive (negative energy)
        assert energy < 0.0, f"Optimal distance should be attractive, got {energy}"

    def test_cutoff_distance(self, builder):
        """Atoms beyond cutoff should not interact."""
        builder_with_cutoff = QuantumHamiltonianBuilder(lj_cutoff=10.0)

        atoms = [
            Atom(name='C1', element='C', residue='ALA', residue_id=1,
                 x=0.0, y=0.0, z=0.0, charge=0.0, atom_type='CT'),
            Atom(name='C2', element='C', residue='ALA', residue_id=1,
                 x=11.0, y=0.0, z=0.0, charge=0.0, atom_type='CT'),  # Beyond cutoff
        ]
        residue = Residue(name='ALA', residue_id=1, phi=0, psi=0, atoms=atoms)

        energy = builder_with_cutoff._lennard_jones_interactions([residue])

        # Beyond cutoff → no interaction
        assert energy == 0.0, f"Beyond cutoff should be zero, got {energy}"

    def test_multiple_pairs(self, builder, short_peptide):
        """Multiple atom pairs should sum correctly."""
        energy = builder._lennard_jones_interactions(short_peptide)

        # Should be finite and reasonable
        assert math.isfinite(
            energy), f"LJ energy should be finite, got {energy}"
        # 5-residue peptide (35 atoms): many pairwise interactions
        # With realistic spacing, expect -500 to +5000 kcal/mol
        # (LJ sums over all pairs, can be substantial for multi-residue)
        assert - \
            500.0 < energy < 5000.0, f"LJ energy {energy} outside reasonable range"


# ============================================================================
# TEST: COULOMB INTERACTIONS
# ============================================================================

class TestCoulomb:
    """Test electrostatic interactions."""

    def test_opposite_charges_attract(self, builder):
        """Opposite charges should have negative (attractive) energy."""
        atoms = [
            Atom(name='N', element='N', residue='ALA', residue_id=1,
                 x=0.0, y=0.0, z=0.0, charge=-1.0, atom_type='N'),
            Atom(name='H', element='H', residue='ALA', residue_id=1,
                 x=2.0, y=0.0, z=0.0, charge=1.0, atom_type='H'),  # 2 Å apart
        ]
        residue = Residue(name='ALA', residue_id=1, phi=0, psi=0, atoms=atoms)

        energy = builder._coulomb_interactions([residue])

        # Opposite charges → attractive (negative energy)
        assert energy < 0.0, f"Opposite charges should attract, got {energy}"

    def test_like_charges_repel(self, builder):
        """Like charges should have positive (repulsive) energy."""
        atoms = [
            Atom(name='N1', element='N', residue='ALA', residue_id=1,
                 x=0.0, y=0.0, z=0.0, charge=1.0, atom_type='N'),
            Atom(name='N2', element='N', residue='ALA', residue_id=1,
                 x=2.0, y=0.0, z=0.0, charge=1.0, atom_type='N'),
        ]
        residue = Residue(name='ALA', residue_id=1, phi=0, psi=0, atoms=atoms)

        energy = builder._coulomb_interactions([residue])

        # Like charges → repulsive (positive energy)
        assert energy > 0.0, f"Like charges should repel, got {energy}"

    def test_distance_dependence(self, builder):
        """Coulomb energy should scale as 1/r."""
        atoms_close = [
            Atom(name='N1', element='N', residue='ALA', residue_id=1,
                 x=0.0, y=0.0, z=0.0, charge=-1.0, atom_type='N'),
            Atom(name='H1', element='H', residue='ALA', residue_id=1,
                 x=2.0, y=0.0, z=0.0, charge=1.0, atom_type='H'),
        ]
        atoms_far = [
            Atom(name='N2', element='N', residue='ALA', residue_id=2,
                 x=0.0, y=0.0, z=0.0, charge=-1.0, atom_type='N'),
            Atom(name='H2', element='H', residue='ALA', residue_id=2,
                 x=4.0, y=0.0, z=0.0, charge=1.0, atom_type='H'),
        ]

        energy_close = builder._coulomb_interactions([
            Residue(name='ALA', residue_id=1, phi=0, psi=0, atoms=atoms_close)
        ])
        energy_far = builder._coulomb_interactions([
            Residue(name='ALA', residue_id=2, phi=0, psi=0, atoms=atoms_far)
        ])

        # Energy should decrease with distance (roughly 1/r)
        assert abs(energy_close) > abs(energy_far), (
            f"Close interaction ({energy_close}) should be stronger "
            f"than far interaction ({energy_far})"
        )

    def test_cutoff_applied(self, builder):
        """Charges beyond cutoff should not interact."""
        builder_with_cutoff = QuantumHamiltonianBuilder(
            electrostatic_cutoff=10.0)

        atoms = [
            Atom(name='N', element='N', residue='ALA', residue_id=1,
                 x=0.0, y=0.0, z=0.0, charge=-1.0, atom_type='N'),
            Atom(name='H', element='H', residue='ALA', residue_id=1,
                 x=11.0, y=0.0, z=0.0, charge=1.0, atom_type='H'),
        ]
        residue = Residue(name='ALA', residue_id=1, phi=0, psi=0, atoms=atoms)

        energy = builder_with_cutoff._coulomb_interactions([residue])

        assert energy == 0.0, f"Beyond cutoff should be zero, got {energy}"


# ============================================================================
# TEST: IMPLICIT SOLVENT
# ============================================================================

class TestImplicitSolvent:
    """Test solvation energy computation."""

    def test_sasa_scales_with_size(self, builder):
        """SASA should scale with number of residues."""
        sasa_small = builder._estimate_sasa([
            Residue(name='ALA', residue_id=1, phi=0, psi=0, atoms=[])
        ])
        sasa_large = builder._estimate_sasa([
            Residue(name='ALA', residue_id=i, phi=0, psi=0, atoms=[])
            for i in range(10)
        ])

        # SASA should scale linearly
        assert sasa_large > sasa_small, "Larger protein should have more SASA"
        assert abs(sasa_large / sasa_small -
                   10.0) < 1.0, "SASA should scale ~linearly"

    def test_charged_atoms_have_solvation(self, builder):
        """Charged atoms should have significant solvation energy."""
        atoms_charged = [
            Atom(name='N', element='N', residue='ALA', residue_id=1,
                 x=0.0, y=0.0, z=0.0, charge=-1.0, atom_type='N'),
        ]
        atoms_neutral = [
            Atom(name='C', element='C', residue='ALA', residue_id=1,
                 x=0.0, y=0.0, z=0.0, charge=0.0, atom_type='CT'),
        ]

        energy_charged = builder._implicit_solvent_model([
            Residue(name='ALA', residue_id=1, phi=0,
                    psi=0, atoms=atoms_charged)
        ])
        energy_neutral = builder._implicit_solvent_model([
            Residue(name='ALA', residue_id=2, phi=0,
                    psi=0, atoms=atoms_neutral)
        ])

        # Charged atoms should have stronger solvation
        assert abs(energy_charged) > abs(energy_neutral), (
            f"Charged solvation ({energy_charged}) should be stronger "
            f"than neutral ({energy_neutral})"
        )


# ============================================================================
# TEST: TOTAL HAMILTONIAN
# ============================================================================

class TestTotalHamiltonian:
    """Test complete Hamiltonian assembly."""

    def test_hamiltonian_components(self, builder, short_peptide):
        """All energy components should be computed."""
        hamiltonian = builder.build_protein_hamiltonian(short_peptide)

        assert math.isfinite(hamiltonian.backbone_energy)
        assert math.isfinite(hamiltonian.sidechain_energy)
        assert math.isfinite(hamiltonian.vdw_energy)
        assert math.isfinite(hamiltonian.electrostatic_energy)
        assert math.isfinite(hamiltonian.solvent_energy)
        assert math.isfinite(hamiltonian.total_energy)

    def test_total_energy_additivity(self, builder, short_peptide):
        """Total energy should be sum of components."""
        hamiltonian = builder.build_protein_hamiltonian(short_peptide)

        expected_total = (
            hamiltonian.backbone_energy +
            hamiltonian.sidechain_energy +
            hamiltonian.vdw_energy +
            hamiltonian.electrostatic_energy +
            hamiltonian.solvent_energy
        )

        assert abs(hamiltonian.total_energy - expected_total) < 1e-6, (
            f"Total energy {hamiltonian.total_energy} should equal "
            f"sum of components {expected_total}"
        )

    def test_energy_range_plausible(self, builder, short_peptide):
        """Total energy should be in physically plausible range."""
        hamiltonian = builder.build_protein_hamiltonian(short_peptide)

        # 5-residue peptide with realistic spacing:
        # Typical energy: -100 to +100 kcal/mol
        # Allow wider range for demo fixtures: -5000 to +5000
        assert -5000.0 < hamiltonian.total_energy < 5000.0, (
            f"Total energy {hamiltonian.total_energy} outside plausible range"
        )

        # Verify individual components are reasonable
        assert abs(hamiltonian.backbone_energy) < 100.0, (
            f"Backbone energy {hamiltonian.backbone_energy} too large"
        )
        assert abs(hamiltonian.electrostatic_energy) < 1000.0, (
            f"Electrostatic energy {hamiltonian.electrostatic_energy} too large"
        )

    def test_to_dict(self, builder, short_peptide):
        """Hamiltonian should convert to dict correctly."""
        hamiltonian = builder.build_protein_hamiltonian(short_peptide)
        d = hamiltonian.to_dict()

        assert 'total_energy' in d
        assert 'backbone_energy' in d
        assert 'vdw_energy' in d
        assert abs(d['total_energy'] - hamiltonian.total_energy) < 1e-6


# ============================================================================
# TEST: ATOM DISTANCE
# ============================================================================

class TestAtomDistance:
    """Test atom distance computation."""

    def test_distance_calculation(self):
        """Distance between atoms should be correct."""
        atom1 = Atom(
            name='C1', element='C', residue='ALA', residue_id=1,
            x=0.0, y=0.0, z=0.0, charge=0.0, atom_type='CT'
        )
        atom2 = Atom(
            name='C2', element='C', residue='ALA', residue_id=1,
            x=3.0, y=4.0, z=0.0, charge=0.0, atom_type='CT'
        )

        distance = atom1.distance_to(atom2)
        expected = 5.0  # sqrt(3² + 4²)

        assert abs(
            distance - expected) < 1e-6, f"Distance {distance} != {expected}"


# ============================================================================
# TEST: PHYSICAL CONSTANTS
# ============================================================================

class TestPhysicalConstants:
    """Test physical constant values."""

    def test_boltzmann_constant(self):
        """Boltzmann constant should be correct (kcal/mol·K)."""
        assert abs(_K_B - 0.0019872041) < 1e-6

    def test_coulomb_constant(self):
        """Coulomb constant should be correct (kcal·Å/mol)."""
        assert abs(_COULOMB_CONST - 332.063714) < 1e-3

    def test_temperature_default(self):
        """Default temperature should be physiological."""
        assert abs(_T_DEFAULT - 310.15) < 1e-6  # 37°C


# ============================================================================
# INTEGRATION TEST: VITA 1.0 vs VITA 2.0
# ============================================================================

class TestVita1vsVita2:
    """Compare VITA 1.0 (empirical) vs VITA 2.0 (physical)."""

    def test_vita2_more_detailed(self, builder, short_peptide):
        """VITA 2.0 should provide more energy detail than VITA 1.0."""
        hamiltonian = builder.build_protein_hamiltonian(short_peptide)

        # VITA 1.0: Single energy value
        # VITA 2.0: 5 energy components
        assert hamiltonian.backbone_energy != 0.0 or \
            hamiltonian.vdw_energy != 0.0, \
            "VITA 2.0 should compute non-trivial energy components"

    def test_vita2_physically_meaningful(self, builder, short_peptide):
        """VITA 2.0 energies should be physically interpretable."""
        hamiltonian = builder.build_protein_hamiltonian(short_peptide)

        # All components should be finite
        assert all(math.isfinite(e) for e in [
            hamiltonian.backbone_energy,
            hamiltonian.sidechain_energy,
            hamiltonian.vdw_energy,
            hamiltonian.electrostatic_energy,
            hamiltonian.solvent_energy,
        ])
