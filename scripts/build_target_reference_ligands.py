"""
Builds a real, ligand-based reference dataset for target-aware binding
scoring in /pharma/screen.

Root cause this closes (docs/reports/PHARMA_REAL_WORLD_VALIDATION_2026-08-03.md
sections 4-5, 7.3-7.4): virtual_screening()'s binding_energies formula never
reads ScreenRequest.target_protein at all — mw_factor/logp_factor are
centered on fixed constants (MW~500, logP~2.5) regardless of which target
was requested, so two different named targets always score a compound
identically. That report's own §7.4 names the fix: real structural
similarity to known actives for the target, not a hashed pseudo-random
proxy (_target_profile(), still used as the fallback for targets outside
this curated list).

This is ligand-based virtual screening (2D Tanimoto similarity to known
potent binders), not physical docking — no receptor 3D structure is used
or claimed. It is a real, established pharmacological method (distinct
from _target_profile()'s SHA-256-seeded synthetic profile), grounded in
actual ChEMBL bioactivity data for each target.

For each curated target: live ChEMBL search for the human single-protein
target ID, fetch potent activities (IC50/Ki <= 100nM, human, binding/
functional assays), canonicalize + dedupe SMILES, keep up to 150 most
potent unique reference ligands, precompute Morgan fingerprints (r=2,
2048 bit, same convention as core/cns_penetration_predictor.py).

Run inside the absolute-api container (RDKit + internet to
www.ebi.ac.uk):
    docker cp scripts/build_target_reference_ligands.py absolute-api:/app/scripts/
    docker exec absolute-api python /app/scripts/build_target_reference_ligands.py
    docker cp absolute-api:/app/core/ml_models/. core/ml_models/

Output: core/ml_models/target_reference_ligands.joblib
    {target_key: {"fingerprints": np.ndarray (n, 2048) int8,
                   "n_compounds": int, "chembl_target_id": str,
                   "target_name": str, "aliases": [str, ...]}}
"""
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from rdkit import Chem
from rdkit.Chem import rdFingerprintGenerator

OUT_DIR = Path(__file__).resolve().parent.parent / "core" / "ml_models"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_PATH = OUT_DIR / "target_reference_ligands.joblib"

_FP_GEN = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)
_POTENCY_THRESHOLD_NM = 100.0
_MAX_REFS_PER_TARGET = 150

# Curated, real, well-documented small-molecule-druggable targets — chosen
# for abundant, high-confidence ChEMBL potency data, not cherry-picked to
# make the demo look good. Aliases used for lookup at inference time
# (case-insensitive) — e.g. a caller writing "ERBB1" should resolve to
# the same reference set as "EGFR".
TARGETS = {
    "egfr":   {"search": "EGFR", "aliases": ["egfr", "erbb1", "her1"]},
    "her2":   {"search": "ERBB2", "aliases": ["her2", "erbb2", "neu"]},
    "braf":   {"search": "BRAF", "aliases": ["braf"]},
    "abl1":   {"search": "ABL1", "aliases": ["abl1", "bcr-abl", "bcr_abl"]},
    "jak2":   {"search": "JAK2", "aliases": ["jak2"]},
    "vegfr2": {"search": "KDR", "aliases": ["vegfr2", "kdr", "vegfr-2"]},
    "mtor":   {"search": "MTOR", "aliases": ["mtor", "frap1"]},
    "parp1":  {"search": "PARP1", "aliases": ["parp1", "parp-1"]},
    # Added 28.08.2026 (partner request: expand curated coverage 8 -> 10
    # for real, live-verified recall on a broader target set). Same
    # selection criteria as the original 8: well-documented, abundant
    # high-confidence ChEMBL potency data, real FDA-approved inhibitors
    # exist for leak-free positive-control testing.
    "alk":    {"search": "ALK", "aliases": ["alk", "anaplastic lymphoma kinase"]},
    "met":    {"search": "MET", "aliases": ["met", "c-met", "hgfr"]},
    # Added 28.08.2026 (K-148: partner request to expand 10 -> 20 curated
    # targets for a statistically stronger aggregate recall figure).
    # Pinned by chembl_id (see build_target()'s pin path above) -- each ID
    # cross-checked with a disambiguating query before use, e.g. "FGFR1"
    # itself (not "fibroblast growth factor receptor 1", which returned
    # the FGF ligands, not the receptor) and "TrkA" (alternate name for
    # NTRK1, cross-confirmed against the same ID as a literal "NTRK1" query).
    "cdk4":   {"chembl_id": "CHEMBL331", "pref_name": "Cyclin-dependent kinase 4", "aliases": ["cdk4"]},
    "flt3":   {"chembl_id": "CHEMBL1974", "pref_name": "Receptor-type tyrosine-protein kinase FLT3", "aliases": ["flt3"]},
    "btk":    {"chembl_id": "CHEMBL5251", "pref_name": "Tyrosine-protein kinase BTK", "aliases": ["btk", "bruton tyrosine kinase"]},
    "ret":    {"chembl_id": "CHEMBL2041", "pref_name": "Proto-oncogene tyrosine-protein kinase receptor Ret", "aliases": ["ret"]},
    "map2k1": {"chembl_id": "CHEMBL3587", "pref_name": "Dual specificity mitogen-activated protein kinase kinase 1", "aliases": ["map2k1", "mek1"]},
    "fgfr1":  {"chembl_id": "CHEMBL3650", "pref_name": "Fibroblast growth factor receptor 1", "aliases": ["fgfr1"]},
    "ros1":   {"chembl_id": "CHEMBL5568", "pref_name": "Proto-oncogene tyrosine-protein kinase ROS", "aliases": ["ros1", "ros"]},
    "kit":    {"chembl_id": "CHEMBL1936", "pref_name": "Mast/stem cell growth factor receptor Kit", "aliases": ["kit", "cd117"]},
    "pik3ca": {"chembl_id": "CHEMBL4005", "pref_name": "Phosphatidylinositol 4,5-bisphosphate 3-kinase catalytic subunit alpha isoform", "aliases": ["pik3ca"]},
    "ntrk1":  {"chembl_id": "CHEMBL2815", "pref_name": "High affinity nerve growth factor receptor", "aliases": ["ntrk1", "trka"]},
    # Added 28.08.2026 (partner request: expand 20 -> 30 curated targets).
    # Deliberately diversified beyond kinases this round: 2 nuclear hormone
    # receptors (AR/ESR1, strong sample size), 1 apoptosis regulator
    # (BCL2), 2 metabolic enzymes (IDH1/IDH2, mutant-selective drugs), 1
    # epigenetic writer (EZH2), 1 DNA topoisomerase (TOP1, natural-product
    # chemotype -- structurally very different from the kinase inhibitors
    # dominating the rest of this set), 1 epigenetic eraser (HDAC1), 1
    # non-oncology metabolic target (DPP4, diabetes), 1 non-oncology
    # inflammation target (PTGS2/COX-2). Each chembl_id cross-checked via
    # a disambiguating query (Homo sapiens + SINGLE PROTEIN only -- several
    # of these, e.g. AR/ESR1/IDH1/IDH2, returned PROTEIN-PROTEIN
    # INTERACTION or PROTEIN FAMILY entries first that had to be excluded).
    "ar":     {"chembl_id": "CHEMBL1871", "pref_name": "Androgen receptor", "aliases": ["ar", "androgen receptor", "nr3c4"]},
    "esr1":   {"chembl_id": "CHEMBL206", "pref_name": "Estrogen receptor", "aliases": ["esr1", "estrogen receptor", "er-alpha", "era"]},
    "bcl2":   {"chembl_id": "CHEMBL4860", "pref_name": "Apoptosis regulator Bcl-2", "aliases": ["bcl2", "bcl-2"]},
    "idh1":   {"chembl_id": "CHEMBL2007625", "pref_name": "Isocitrate dehydrogenase [NADP] cytoplasmic", "aliases": ["idh1"]},
    "idh2":   {"chembl_id": "CHEMBL3991501", "pref_name": "Isocitrate dehydrogenase [NADP], mitochondrial", "aliases": ["idh2"]},
    "ezh2":   {"chembl_id": "CHEMBL2189110", "pref_name": "Histone-lysine N-methyltransferase EZH2", "aliases": ["ezh2"]},
    "top1":   {"chembl_id": "CHEMBL1781", "pref_name": "DNA topoisomerase 1", "aliases": ["top1", "topoisomerase i", "topo1"]},
    "hdac1":  {"chembl_id": "CHEMBL325", "pref_name": "Histone deacetylase 1", "aliases": ["hdac1"]},
    "dpp4":   {"chembl_id": "CHEMBL284", "pref_name": "Dipeptidyl peptidase 4", "aliases": ["dpp4", "dpp-4", "cd26"]},
    "ptgs2":  {"chembl_id": "CHEMBL230", "pref_name": "Prostaglandin G/H synthase 2", "aliases": ["ptgs2", "cox2", "cox-2"]},
}


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def canonical_smiles(smiles: str):
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None
    return Chem.MolToSmiles(mol, canonical=True)


def morgan_fp_bits(mol) -> np.ndarray:
    fp = _FP_GEN.GetFingerprint(mol)
    arr = np.zeros((2048,), dtype=np.int8)
    for idx in fp.GetOnBits():
        arr[idx] = 1
    return arr


def find_human_target_id(query: str):
    """Live ChEMBL target search — same endpoint discovered and used
    correctly in the original LAT1 investigation (report §15.1): the
    dedicated /target/search resource, not target.json?q=, which silently
    ignores its query parameter."""
    url = f"https://www.ebi.ac.uk/chembl/api/data/target/search?q={urllib.parse.quote(query)}&format=json"
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            data = json.loads(r.read())
    except Exception as e:
        log(f"  target search failed for {query!r}: {e!r}")
        return None
    for t in data.get("targets", []):
        if t.get("target_type") == "SINGLE PROTEIN" and t.get("organism") == "Homo sapiens":
            return t.get("target_chembl_id"), t.get("pref_name")
    return None


def fetch_potent_activities(target_id: str):
    """Paginate IC50/Ki activities, keep only nM-unit, numeric, potent hits."""
    records = []
    offset = 0
    limit = 1000
    while True:
        url = (f"https://www.ebi.ac.uk/chembl/api/data/activity.json"
               f"?target_chembl_id={target_id}&standard_type__in=IC50,Ki"
               f"&standard_units=nM&limit={limit}&offset={offset}")
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                data = json.loads(r.read())
        except Exception as e:
            log(f"  activity fetch failed at offset {offset}: {e!r}")
            break
        batch = data.get("activities", [])
        records.extend(batch)
        total = data.get("page_meta", {}).get("total_count", 0)
        offset += limit
        if offset >= total or not batch:
            break
    return records


def build_target(key: str, cfg: dict):
    # Optional "chembl_id"/"pref_name" pin bypasses the free-text search
    # entirely. Added 28.08.2026 (K-148) after find_human_target_id()'s
    # naive first-match logic was caught returning the wrong target for
    # ambiguous queries under load -- "fibroblast growth factor receptor 1"
    # returned FGF1/FGF2 (the ligands, not the receptor) and "MET" once
    # returned "Granzyme M". Every target added since K-141 is pinned by
    # ID, manually cross-checked via a disambiguating query before adding.
    if "chembl_id" in cfg:
        target_id, pref_name = cfg["chembl_id"], cfg["pref_name"]
        log(f"=== {key} ({target_id}, pinned) ===")
        log(f"  using pinned ID: {target_id} ({pref_name})")
        return _build_from_resolved(key, target_id, pref_name, cfg)

    log(f"=== {key} ({cfg['search']}) ===")
    found = find_human_target_id(cfg["search"])
    if found is None:
        log(f"  no human single-protein target found for {cfg['search']!r} — skipping")
        return None
    target_id, pref_name = found
    log(f"  resolved: {target_id} ({pref_name})")
    return _build_from_resolved(key, target_id, pref_name, cfg)


def _build_from_resolved(key: str, target_id: str, pref_name: str, cfg: dict):
    """Shared tail of build_target(): fetch/filter/fingerprint once a
    target_chembl_id is known, whether via free-text search or a pin."""
    activities = fetch_potent_activities(target_id)
    log(f"  {len(activities)} total IC50/Ki (nM) records")

    # Per-compound best (lowest = most potent) value, then filter by threshold
    best_by_cid = {}
    for a in activities:
        val = a.get("standard_value")
        smi = a.get("canonical_smiles")
        cid = a.get("molecule_chembl_id")
        if val is None or smi is None or cid is None:
            continue
        try:
            val_f = float(val)
        except (TypeError, ValueError):
            continue
        if val_f <= 0:
            continue
        if cid not in best_by_cid or val_f < best_by_cid[cid][1]:
            best_by_cid[cid] = (smi, val_f)

    potent = [(smi, val) for smi, val in best_by_cid.values() if val <= _POTENCY_THRESHOLD_NM]
    potent.sort(key=lambda t: t[1])  # most potent first
    log(f"  {len(potent)} unique compounds <= {_POTENCY_THRESHOLD_NM}nM")

    canon_smiles = []
    seen = set()
    for smi, val in potent:
        csmi = canonical_smiles(smi)
        if csmi is None or csmi in seen:
            continue
        seen.add(csmi)
        canon_smiles.append(csmi)
        if len(canon_smiles) >= _MAX_REFS_PER_TARGET:
            break
    log(f"  {len(canon_smiles)} unique canonical reference ligands kept "
        f"(cap={_MAX_REFS_PER_TARGET})")

    if not canon_smiles:
        return None

    fps = []
    for smi in canon_smiles:
        mol = Chem.MolFromSmiles(smi)
        if mol is None:
            continue
        fps.append(morgan_fp_bits(mol))

    return {
        "fingerprints": np.array(fps, dtype=np.int8),
        "n_compounds": len(fps),
        "chembl_target_id": target_id,
        "target_name": pref_name,
        "aliases": cfg["aliases"],
        "potency_threshold_nm": _POTENCY_THRESHOLD_NM,
    }


def main():
    import joblib

    result = {}
    alias_map = {}
    for key, cfg in TARGETS.items():
        entry = build_target(key, cfg)
        if entry is None:
            continue
        result[key] = entry
        for alias in cfg["aliases"]:
            alias_map[alias] = key

    manifest = {
        "built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "methodology": (
            "Ligand-based virtual screening (2D Tanimoto similarity, Morgan "
            "fingerprints r=2/2048bit) against real ChEMBL potent actives "
            "(IC50/Ki <= 100nM, human single-protein target) per curated "
            "target. NOT physical docking — no receptor 3D structure used. "
            "See docs/reports/PHARMA_REAL_WORLD_VALIDATION_2026-08-03.md "
            "sections 4-5, 7.3-7.4 for the root-cause problem this replaces "
            "(target_protein previously ignored entirely by binding_energy)."
        ),
        "targets": {
            k: {"chembl_target_id": v["chembl_target_id"],
                "target_name": v["target_name"],
                "n_compounds": v["n_compounds"],
                "aliases": v["aliases"]}
            for k, v in result.items()
        },
        "alias_map": alias_map,
        "unresolved_or_empty": [k for k in TARGETS if k not in result],
    }

    joblib.dump({"data": result, "alias_map": alias_map, "manifest": manifest},
                OUT_PATH, compress=3)
    log(f"Wrote {OUT_PATH} ({OUT_PATH.stat().st_size / 1e6:.2f} MB)")
    log(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
