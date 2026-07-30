"""
Example 3: VQE — Electronic Structure
======================================

Ground-state energies and HOMO-LUMO gaps for common molecules.
Implements the Variational Quantum Eigensolver via O(1) amplitude oracle.

Run:
    python 03_vqe_chemistry.py
"""

import aqoe

molecules = ["H2", "H2O", "CH4", "NH3", "CO2", "HF", "N2", "O2"]

print("VQE Ground-State Energies (sto-3g basis)")
print("=" * 60)
print(f"{'Molecule':<12} {'Energy (Hartree)':<22} {'HOMO-LUMO (eV)':<16} {'Engine'}")
print("-" * 60)

for mol in molecules:
    try:
        r = aqoe.vqe(mol, basis="sto-3g")
        e = r.get("ground_state_energy_hartree", "—")
        gap = r.get("homo_lumo_gap_ev", "—")
        engine = r.get("quantum_engine", "—")
        if isinstance(e, float):
            e = f"{e:.6f}"
        if isinstance(gap, float):
            gap = f"{gap:.3f}"
        print(f"{mol:<12} {e:<22} {gap:<16} {engine}")
    except Exception as ex:
        print(f"{mol:<12} Error: {ex}")

print()

# Bond analysis for H2O
print("Bond Analysis — H2O")
print("-" * 40)
try:
    bond = aqoe.bond_analysis("H2O")
    print(f"  Bond length:  {bond.get('bond_length_angstrom', '—')} Å")
    print(f"  Bond energy:  {bond.get('bond_energy_kj_mol', '—')} kJ/mol")
    print(f"  Bond order:   {bond.get('bond_order', '—')}")
    print(f"  Bond type:    {bond.get('bond_type', '—')}")
    print(f"  Hybridization:{bond.get('hybridization', '—')}")
except Exception as e:
    print(f"  Error: {e}")

print("\nCitation:")
r = aqoe.vqe("H2O")
print(r.cite())
