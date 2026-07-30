"""
Example 2: ADMET Profiling
==========================

Classified ADMET properties per Artursson (1991), FDA BCS (Amidon 1995),
and standard medicinal chemistry thresholds.

Run:
    python 02_admet_profiling.py
"""

import aqoe

molecules = {
    "Aspirin":    "CC(=O)OC1=CC=CC=C1C(=O)O",
    "Ibuprofen":  "CC(C)Cc1ccc(cc1)C(C)C(=O)O",
    "Caffeine":   "CN1C=NC2=C1C(=O)N(C(=O)N2C)C",
    "Atorvastatin": "CC(C)c1c(C(=O)Nc2ccccc2)c(-c2ccccc2)c(-c2ccc(F)cc2)n1CC[C@@H](O)C[C@@H](O)CC(=O)O",
}

for name, smiles in molecules.items():
    print(f"\n{'='*50}")
    print(f"  {name}")
    print(f"  {smiles[:60]}...")
    print(f"{'='*50}")

    try:
        p = aqoe.admet(smiles)

        print(f"\n  Absorption:")
        print(f"    Caco-2 class:         {p.get('caco2_class', '—')}")
        print(f"    BCS class:            {p.get('bcs_class', '—')}")
        print(f"    Oral bioavailability: {p.get('oral_bioavailability_class', '—')}")

        print(f"\n  Distribution:")
        print(f"    BBB penetration:      {p.get('bbb_class', '—')}")
        print(f"    Plasma binding (%):   {p.get('plasma_protein_binding_pct', '—')}")
        print(f"    Vd (L/kg):            {p.get('vd_l_kg', '—')}")

        print(f"\n  Metabolism & Excretion:")
        print(f"    CYP3A4 risk:          {p.get('cyp3a4_risk', '—')}")
        print(f"    Metabolic stability:  {p.get('metabolic_stability', '—')}")
        print(f"    Half-life (h):        {p.get('estimated_half_life_h', '—')}")
        print(f"    Excretion route:      {p.get('excretion_route', '—')}")

        print(f"\n  Safety:")
        print(f"    hERG risk:            {p.get('herg_risk', '—')}")
        print(f"    AMES mutagenicity:    {p.get('ames_mutagenicity_risk', '—')}")
        print(f"    Hepatotoxicity:       {p.get('hepatotoxicity_risk', '—')}")

        suggestions = p.get("improvement_suggestions", [])
        if suggestions:
            print(f"\n  Suggestions for next synthesis cycle:")
            for s in suggestions:
                print(f"    • {s}")

    except Exception as e:
        print(f"  Error: {e}")

print("\n\nCitation:")
print(aqoe.admet(list(molecules.values())[0]).cite())
