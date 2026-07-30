"""
Example 1: Drug Discovery — Virtual Screening
=============================================

Screen a list of drug-like compounds against COX-2.
Results include IC50, pIC50, QED score, ADMET risk flags.

Run:
    python 01_pharma_screening.py

Or in Jupyter:
    %run 01_pharma_screening.py
"""

import aqoe

# ---------------------------------------------------------------------------
# Example 1a: Screen a list of known NSAIDs against COX-2
# ---------------------------------------------------------------------------

nsaids = [
    "CC(=O)OC1=CC=CC=C1C(=O)O",               # Aspirin
    "CC(C)Cc1ccc(cc1)C(C)C(=O)O",              # Ibuprofen
    "COc1ccc2c(c1)CC(C2=O)CC(=O)O",            # Naproxen
    "Cc1cnc(NC(=O)c2cc(C(F)(F)F)ccn2)s1",      # Celecoxib (analogue)
    "O=C(O)c1ccccc1OC(=O)c2ccccc2",            # Salicylate ester
    "CN1C=NC2=C1C(=O)N(C(=O)N2C)C",            # Caffeine (negative control)
    "C[C@@H]1CC[C@H](CC1)NC(=O)c2cncc(c2)C",  # Scaffold A
    "c1ccc(cc1)C(=O)NCC(=O)O",                 # Scaffold B
]

print("Screening 8 NSAIDs against COX-2...\n")
hits = aqoe.screen(nsaids, target="COX2", top=6, lipinski=True)

# Show results as DataFrame
df = hits.to_df()
if hasattr(df, "columns"):
    # pandas available
    cols = [c for c in ["smiles", "ic50_nm", "pic50", "qed_score", "herg_risk", "drug_size_class"]
            if c in df.columns]
    print(df[cols].to_string(index=False))
else:
    for row in df[:6]:
        print(row)

# ---------------------------------------------------------------------------
# Example 1b: Screen from a CSV file
# ---------------------------------------------------------------------------

# Uncomment if you have a CSV file with a 'smiles' column:
# hits = aqoe.screen("my_library.csv", target="EGFR", top=100)
# hits.to_csv("egfr_hits.csv", index=False)
# print(f"Saved {len(hits)} hits")

# ---------------------------------------------------------------------------
# Publication support
# ---------------------------------------------------------------------------

print("\n--- For your paper ---")
print(hits.cite())
print()
print("Methods section:")
print(hits.methods_text())

# Certificate for supplementary material
print(f"\nCertificate: {hits.certificate}")
