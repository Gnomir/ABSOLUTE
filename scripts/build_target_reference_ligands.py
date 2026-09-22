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
target ID, fetch potent activities (IC50/Ki/EC50 <= 100nM, human, binding/
functional assays -- EC50 added K-376, 21.09.2026: excluding it silently
dropped allosteric-modulator drug classes such as CFTR correctors/
potentiators, see fetch_potent_activities()'s docstring for the live-verified
root cause), canonicalize + dedupe SMILES, keep up to 150 most
potent unique reference ligands, precompute Morgan fingerprints (r=2,
2048 bit, same convention as core/cns_penetration_predictor.py).

Run inside the absolute-api container (RDKit + internet to
www.ebi.ac.uk):
    docker cp scripts/build_target_reference_ligands.py absolute-api:/app/scripts/
    docker exec absolute-api python /app/scripts/build_target_reference_ligands.py
    docker cp absolute-api:/app/core/ml_models/. core/ml_models/

Output: core/ml_models/target_reference_ligands.joblib
    {target_key: {"fingerprints": np.ndarray (n, 2048) int8,
                   "pharm_fingerprints": scipy.sparse.csr_matrix (n, 39972) float32,
                   "n_compounds": int, "chembl_target_id": str,
                   "target_name": str, "aliases": [str, ...]}}

K-393 (22.09.2026, audit/findings/K.md, follows up on K-379): each
target's entry now ALSO carries Gobbi 2D pharmacophore fingerprints
(rdkit.Chem.Pharm2D.Gobbi_Pharm2D) alongside the original Morgan
fingerprints. K-379 live-confirmed this catches real structural-novelty
blind spots 2D-Tanimoto misses (Darolutamide vs AR: 0.1525 -> 0.3252;
Nintedanib vs VEGFR2: 0.2632 -> 0.3479), with a negative-control check
on unrelated drugs (aspirin/metformin/caffeine/ibuprofen) showing mixed,
mostly-negative deltas -- not a scale artifact. Stored as a
scipy.sparse.csr_matrix (not a dense numpy array): a single Gobbi Pharm2D
fingerprint is 39972 bits wide but only ~1-2% ever set for a real
drug-like molecule (confirmed live: imatinib-class molecule -> 789/39972
on-bits), so dense storage would be ~20x bigger than the existing Morgan
matrix for no benefit -- sparse keeps the joblib small (measured:
~900 bytes/compound pickled) and lets the runtime scorer
(core/target_reference_screening.py) do the Tanimoto batch as one
sparse@sparse.T matmul, live-benchmarked at 0.0039 ms/query for 2000
queries x 150 references (vs 7.3ms/query for RDKit's own
BulkTanimotoSimilarity called per-query in a loop -- ~1900x slower,
would have made the production batch path a strict correctness upgrade
that also became a real performance regression at the platform's
documented 1M-compound batch ceiling).
"""
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import scipy.sparse as sp
from rdkit import Chem
from rdkit.Chem import rdFingerprintGenerator
from rdkit.Chem.Pharm2D import Gobbi_Pharm2D, Generate

OUT_DIR = Path(__file__).resolve().parent.parent / "core" / "ml_models"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_PATH = OUT_DIR / "target_reference_ligands.joblib"

_FP_GEN = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)
_PHARM_N_BITS = 39972  # Gobbi_Pharm2D.factory's fixed fingerprint width (live-confirmed)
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
    # Pinned K-376 (21.09.2026): free-text "MET" search resolved to
    # CHEMBL4523234 "Granzyme M" (first Homo-sapiens SINGLE-PROTEIN hit,
    # completely unrelated target) -- live-confirmed while rebuilding this
    # target for the EC50 fix below. Correct human c-MET/HGFR receptor is
    # CHEMBL3717 "Hepatocyte growth factor receptor" (Homo sapiens, SINGLE
    # PROTEIN), disambiguated from CHEMBL5585 (Mus musculus) and
    # CHEMBL2046265 (Canis lupus familiaris) via a full-name search.
    "met":    {"chembl_id": "CHEMBL3717", "pref_name": "Hepatocyte growth factor receptor", "aliases": ["met", "c-met", "hgfr"]},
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
    # Added 28.08.2026 (partner pushback on curation bias: "цільова
    # вибірка з пам'яті це не статистика" -- correct). Sourced
    # SYSTEMATICALLY, not from memory: full ChEMBL /mechanism census of
    # max_phase=4 (approved) molecular mechanisms -> 850 unique target
    # ids -> 448 filtered to Homo sapiens + SINGLE PROTEIN -> 418 not
    # already curated -> random.seed(2026) sample of 30 -> 17 of those
    # had >=1 approved SMALL MOLECULE drug (13 were biologic-only
    # targets -- antibodies/peptides, outside this method's domain,
    # itself a documented finding, K-151). Candidate SMILES fetched
    # directly from ChEMBL /molecule (canonical_smiles), NOT from
    # memory or PubChem name lookup -- removes the human-recall
    # bottleneck/bias entirely. Keys are standard HGNC-style gene
    # symbols, not drug-class names.
    "ptger2": {"chembl_id": "CHEMBL1881", "pref_name": "Prostaglandin E2 receptor EP2 subtype", "aliases": ["ptger2", "ep2"]},
    "scn4a":  {"chembl_id": "CHEMBL2072", "pref_name": "Sodium channel protein type 4 subunit alpha", "aliases": ["scn4a", "nav1.4"]},
    "ptgdr":  {"chembl_id": "CHEMBL4427", "pref_name": "Prostaglandin D2 receptor", "aliases": ["ptgdr", "dp1"]},
    "ptafr":  {"chembl_id": "CHEMBL250", "pref_name": "Platelet-activating factor receptor", "aliases": ["ptafr", "pafr"]},
    "chrm1":  {"chembl_id": "CHEMBL216", "pref_name": "Muscarinic acetylcholine receptor M1", "aliases": ["chrm1", "m1 receptor"]},
    "akr1b1": {"chembl_id": "CHEMBL1900", "pref_name": "Aldo-keto reductase family 1 member B1", "aliases": ["akr1b1", "aldose reductase"]},
    "slc9a3": {"chembl_id": "CHEMBL3273", "pref_name": "Sodium/hydrogen exchanger 3", "aliases": ["slc9a3", "nhe3"]},
    "pklr":   {"chembl_id": "CHEMBL1075126", "pref_name": "Pyruvate kinase PKLR", "aliases": ["pklr"]},
    "xpo1":   {"chembl_id": "CHEMBL5661", "pref_name": "Exportin-1", "aliases": ["xpo1", "crm1"]},
    "eef1a2": {"chembl_id": "CHEMBL1795122", "pref_name": "Elongation factor 1-alpha 2", "aliases": ["eef1a2"]},
    "ntrk3":  {"chembl_id": "CHEMBL5608", "pref_name": "NT-3 growth factor receptor", "aliases": ["ntrk3", "trkc"]},
    "ntrk2":  {"chembl_id": "CHEMBL4898", "pref_name": "BDNF/NT-3 growth factors receptor", "aliases": ["ntrk2", "trkb"]},
    "abca1":  {"chembl_id": "CHEMBL2362986", "pref_name": "Phospholipid-transporting ATPase ABCA1", "aliases": ["abca1"]},
    "f2":     {"chembl_id": "CHEMBL204", "pref_name": "Prothrombin", "aliases": ["f2", "prothrombin", "thrombin"]},
    "htr1b":  {"chembl_id": "CHEMBL1898", "pref_name": "5-hydroxytryptamine receptor 1B", "aliases": ["htr1b", "5-ht1b"]},
    "map2k2": {"chembl_id": "CHEMBL2964", "pref_name": "Dual specificity mitogen-activated protein kinase kinase 2", "aliases": ["map2k2", "mek2"]},
    "htr1a":  {"chembl_id": "CHEMBL214", "pref_name": "5-hydroxytryptamine receptor 1A", "aliases": ["htr1a", "5-ht1a"]},
    # Added 28.08.2026 (K-151 continuation, partner: "це лише початок... +10").
    # Second wave of the same systematic census sample (seed=20260828,
    # continuing from the pool already excluding the first 30-target
    # random draw + the 30 pre-existing curated targets -- 388 remaining).
    # 7 of the 10 draws had >=1 approved SMALL MOLECULE drug.
    "smo":     {"chembl_id": "CHEMBL5971", "pref_name": "Protein smoothened", "aliases": ["smo", "smoothened"]},
    "slc29a1": {"chembl_id": "CHEMBL1997", "pref_name": "Equilibrative nucleoside transporter 1", "aliases": ["slc29a1", "ent1"]},
    "rarg":    {"chembl_id": "CHEMBL2003", "pref_name": "Retinoic acid receptor gamma", "aliases": ["rarg", "rar-gamma"]},
    "cpt1b":   {"chembl_id": "CHEMBL2216739", "pref_name": "Carnitine O-palmitoyltransferase 1, muscle isoform", "aliases": ["cpt1b"]},
    "pde10a":  {"chembl_id": "CHEMBL4409", "pref_name": "cAMP and cAMP-inhibited cGMP 3',5'-cyclic phosphodiesterase 10A", "aliases": ["pde10a"]},
    "lck":     {"chembl_id": "CHEMBL258", "pref_name": "Tyrosine-protein kinase Lck", "aliases": ["lck"]},
    "avpr2":   {"chembl_id": "CHEMBL1790", "pref_name": "Vasopressin V2 receptor", "aliases": ["avpr2", "v2 receptor"]},
    # Added 28.08.2026 (K-151 continuation, third random census wave,
    # seed=20260830, partner: "продовжуй, чекаю решту цілей").
    "htr2b":  {"chembl_id": "CHEMBL1833", "pref_name": "5-hydroxytryptamine receptor 2B", "aliases": ["htr2b", "5-ht2b"]},
    "ggcx":   {"chembl_id": "CHEMBL2012", "pref_name": "Vitamin K-dependent gamma-carboxylase", "aliases": ["ggcx"]},
    "p2rx3":  {"chembl_id": "CHEMBL2998", "pref_name": "P2X purinoceptor 3", "aliases": ["p2rx3"]},
    "avpr1a": {"chembl_id": "CHEMBL1889", "pref_name": "Vasopressin V1a receptor", "aliases": ["avpr1a", "v1a receptor"]},
    "s1pr4":  {"chembl_id": "CHEMBL3230", "pref_name": "Sphingosine 1-phosphate receptor 4", "aliases": ["s1pr4"]},
    "gnrhr":  {"chembl_id": "CHEMBL1855", "pref_name": "Gonadotropin-releasing hormone receptor", "aliases": ["gnrhr"]},
    "p2ry4":  {"chembl_id": "CHEMBL2123", "pref_name": "P2Y purinoceptor 4", "aliases": ["p2ry4"]},
    "gsr":    {"chembl_id": "CHEMBL2755", "pref_name": "Glutathione reductase, mitochondrial", "aliases": ["gsr", "glutathione reductase"]},
    # Added 28.08.2026 (K-151/K-152 continuation, fourth random census
    # wave, seed=20260901, partner: "продовжуй, ще одну хвилю на +10").
    "hcrtr2": {"chembl_id": "CHEMBL4792", "pref_name": "Orexin receptor type 2", "aliases": ["hcrtr2", "orexin receptor 2"]},
    "impdh1": {"chembl_id": "CHEMBL1822", "pref_name": "Inosine-5'-monophosphate dehydrogenase 1", "aliases": ["impdh1"]},
    "slc5a1": {"chembl_id": "CHEMBL4979", "pref_name": "Sodium/glucose cotransporter 1", "aliases": ["slc5a1", "sglt1"]},
    "bche":   {"chembl_id": "CHEMBL1914", "pref_name": "Cholinesterase", "aliases": ["bche", "butyrylcholinesterase"]},
    "ddr2":   {"chembl_id": "CHEMBL5122", "pref_name": "Discoidin domain-containing receptor 2", "aliases": ["ddr2"]},
    "hmgcr":  {"chembl_id": "CHEMBL402", "pref_name": "3-hydroxy-3-methylglutaryl-coenzyme A reductase", "aliases": ["hmgcr"]},
    "ptgdr2": {"chembl_id": "CHEMBL5071", "pref_name": "Prostaglandin D2 receptor 2", "aliases": ["ptgdr2", "crth2"]},
    "slc22a6": {"chembl_id": "CHEMBL1641347", "pref_name": "Solute carrier family 22 member 6", "aliases": ["slc22a6", "oat1"]},
    "ache":   {"chembl_id": "CHEMBL220", "pref_name": "Acetylcholinesterase", "aliases": ["ache", "acetylcholinesterase"]},
    # Added 28.08.2026 (K-151/152/153 continuation, fifth random census
    # wave, seed=20260902, partner: "продовжуй, ще одну хвилю на +10").
    "cyp17a1": {"chembl_id": "CHEMBL3522", "pref_name": "Steroid 17-alpha-hydroxylase/17,20 lyase", "aliases": ["cyp17a1"]},
    "rock2":   {"chembl_id": "CHEMBL2973", "pref_name": "Rho-associated protein kinase 2", "aliases": ["rock2"]},
    "ryr1":    {"chembl_id": "CHEMBL1846", "pref_name": "Ryanodine receptor 1", "aliases": ["ryr1"]},
    "keap1":   {"chembl_id": "CHEMBL2069156", "pref_name": "Kelch-like ECH-associated protein 1", "aliases": ["keap1"]},
    "slc10a2": {"chembl_id": "CHEMBL2778", "pref_name": "Ileal sodium/bile acid cotransporter", "aliases": ["slc10a2"]},
    # Added 28.08.2026 (K-151..154 continuation, sixth random census
    # wave, seed=20260903, partner: "продовжуй, ще одну хвилю на +10").
    "ghr":    {"chembl_id": "CHEMBL1976", "pref_name": "Growth hormone receptor", "aliases": ["ghr"]},
    "ptger3": {"chembl_id": "CHEMBL3710", "pref_name": "Prostaglandin E2 receptor EP3 subtype", "aliases": ["ptger3", "ep3"]},
    "soat1":  {"chembl_id": "CHEMBL2782", "pref_name": "Sterol O-acyltransferase 1", "aliases": ["soat1"]},
    "cnr1":   {"chembl_id": "CHEMBL218", "pref_name": "Cannabinoid receptor 1", "aliases": ["cnr1", "cb1"]},
    "kcnn4":  {"chembl_id": "CHEMBL4305", "pref_name": "Intermediate conductance calcium-activated potassium channel protein 4", "aliases": ["kcnn4"]},
    "tacr1":  {"chembl_id": "CHEMBL249", "pref_name": "Substance-P receptor", "aliases": ["tacr1", "nk1"]},
    # Added 28.08.2026 (K-151..155 continuation, seventh random census
    # wave, seed=20260904, partner: "продовжуй, чекаю решту цілей").
    "dnmt3a": {"chembl_id": "CHEMBL1992", "pref_name": "DNA (cytosine-5)-methyltransferase 3A", "aliases": ["dnmt3a"]},
    "crhr1":  {"chembl_id": "CHEMBL1800", "pref_name": "Corticotropin-releasing factor receptor 1", "aliases": ["crhr1"]},
    "tek":    {"chembl_id": "CHEMBL4128", "pref_name": "Angiopoietin-1 receptor", "aliases": ["tek", "tie2"]},
    "dhcr24": {"chembl_id": "CHEMBL2331059", "pref_name": "Delta(24)-sterol reductase", "aliases": ["dhcr24"]},
    "hck":    {"chembl_id": "CHEMBL3234", "pref_name": "Tyrosine-protein kinase HCK", "aliases": ["hck"]},
    "cftr":   {"chembl_id": "CHEMBL4051", "pref_name": "Cystic fibrosis transmembrane conductance regulator", "aliases": ["cftr"]},
    "kcnj11": {"chembl_id": "CHEMBL1886", "pref_name": "ATP-sensitive inward rectifier potassium channel 11", "aliases": ["kcnj11"]},
    "top2a":  {"chembl_id": "CHEMBL1806", "pref_name": "DNA topoisomerase 2-alpha", "aliases": ["top2a"]},
    # Added 28.08.2026 (K-151..157 continuation, eighth random census
    # wave, seed=20260905, partner: "продовжуй, ще одну хвилю на +10").
    "scn10a": {"chembl_id": "CHEMBL5451", "pref_name": "Sodium channel protein type 10 subunit alpha", "aliases": ["scn10a", "nav1.8"]},
    "fkbp1a": {"chembl_id": "CHEMBL1902", "pref_name": "Peptidyl-prolyl cis-trans isomerase FKBP1A", "aliases": ["fkbp1a"]},
    "jak3":   {"chembl_id": "CHEMBL2148", "pref_name": "Tyrosine-protein kinase JAK3", "aliases": ["jak3"]},
    "dio1":   {"chembl_id": "CHEMBL2019", "pref_name": "Type I iodothyronine deiodinase", "aliases": ["dio1"]},
    "ppara":  {"chembl_id": "CHEMBL239", "pref_name": "Peroxisome proliferator-activated receptor alpha", "aliases": ["ppara"]},
    "pah":    {"chembl_id": "CHEMBL3076", "pref_name": "Phenylalanine-4-hydroxylase", "aliases": ["pah"]},
    # Added 28.08.2026 (K-151..158 continuation, ninth random census
    # wave, seed=20260906, partner: "продовжуй, ще одну хвилю на +10").
    "nep":    {"chembl_id": "CHEMBL1944", "pref_name": "Neprilysin", "aliases": ["nep", "mme", "neprilysin"]},
    "dhodh":  {"chembl_id": "CHEMBL1966", "pref_name": "Dihydroorotate dehydrogenase (quinone), mitochondrial", "aliases": ["dhodh"]},
    "acvr1":  {"chembl_id": "CHEMBL5903", "pref_name": "Activin receptor type-1", "aliases": ["acvr1", "alk2"]},
    "p2ry2":  {"chembl_id": "CHEMBL4398", "pref_name": "P2Y purinoceptor 2", "aliases": ["p2ry2"]},
    "fdps":   {"chembl_id": "CHEMBL1782", "pref_name": "Farnesyl pyrophosphate synthase", "aliases": ["fdps"]},
    # Added 28.08.2026 (K-151..161 continuation, tenth random census wave,
    # seed=20260907, partner: "виправ! Ппісля збільшити реальний recall
    # ще на 10 цілей"). 7/10 drawn targets had a small-molecule approved
    # drug (mmp13/tbxa2r/mapk11/trpm8/ptk6/sigmar1/paics); the other 3
    # (sstr3, vwf, rpe65) are biologics-only (cyclic peptide, protein,
    # gene therapy) -- structurally outside 2D Tanimoto's domain, same
    # documented pattern as every prior wave.
    "mmp13":  {"chembl_id": "CHEMBL280", "pref_name": "Collagenase 3", "aliases": ["mmp13", "collagenase3"]},
    "tbxa2r": {"chembl_id": "CHEMBL2069", "pref_name": "Thromboxane A2 receptor", "aliases": ["tbxa2r", "txa2r"]},
    "mapk11": {"chembl_id": "CHEMBL3961", "pref_name": "Mitogen-activated protein kinase 11", "aliases": ["mapk11", "p38beta"]},
    "trpm8":  {"chembl_id": "CHEMBL1075319", "pref_name": "Transient receptor potential cation channel subfamily M member 8", "aliases": ["trpm8"]},
    "ptk6":   {"chembl_id": "CHEMBL4601", "pref_name": "Protein-tyrosine kinase 6", "aliases": ["ptk6", "brk"]},
    "sigmar1": {"chembl_id": "CHEMBL287", "pref_name": "Sigma non-opioid intracellular receptor 1", "aliases": ["sigmar1", "sigma1"]},
    "paics":  {"chembl_id": "CHEMBL3972", "pref_name": "Trifunctional purine biosynthetic protein adenosine-3", "aliases": ["paics"]},
    # Added 28.08.2026 (K-151..162 continuation, eleventh random census
    # wave, seed=20260908, partner: "продовжуємо"). 7/10 drawn targets
    # had a small-molecule approved drug (mmp1/mgam/ednra/p2ry1/clcn2/
    # pnlip/ren); the other 3 (sstr1, cd3e, smn1) are biologics-only
    # (cyclic peptide, antibody, gene therapy) -- same documented
    # pattern as every prior wave.
    "mmp1":   {"chembl_id": "CHEMBL332", "pref_name": "Interstitial collagenase", "aliases": ["mmp1", "collagenase1"]},
    "mgam":   {"chembl_id": "CHEMBL2074", "pref_name": "Maltase-glucoamylase", "aliases": ["mgam"]},
    "ednra":  {"chembl_id": "CHEMBL252", "pref_name": "Endothelin-1 receptor", "aliases": ["ednra", "eta"]},
    "p2ry1":  {"chembl_id": "CHEMBL4315", "pref_name": "P2Y purinoceptor 1", "aliases": ["p2ry1"]},
    "clcn2":  {"chembl_id": "CHEMBL1628478", "pref_name": "Chloride channel protein 2", "aliases": ["clcn2"]},
    "pnlip":  {"chembl_id": "CHEMBL1812", "pref_name": "Pancreatic triacylglycerol lipase", "aliases": ["pnlip"]},
    "ren":    {"chembl_id": "CHEMBL286", "pref_name": "Renin", "aliases": ["ren", "renin"]},
    # Added 28.08.2026 (K-151..163 continuation, twelfth random census
    # wave, seed=20260909, partner: "продовжуємо"). 7/10 drawn targets
    # had a small-molecule approved drug (slc12a3/dat/pik3cg/klkb1/
    # oprd1/ddc/plg); the other 3 (antithrombin-iii, tnfsf13b, glp2r)
    # are biologics-only (heparins/oligosaccharides, antibody, protein)
    # -- same documented pattern as every prior wave.
    "slc12a3": {"chembl_id": "CHEMBL1876", "pref_name": "Solute carrier family 12 member 3", "aliases": ["slc12a3", "ncc"]},
    "dat":    {"chembl_id": "CHEMBL238", "pref_name": "Sodium-dependent dopamine transporter", "aliases": ["dat", "slc6a3"]},
    "pik3cg": {"chembl_id": "CHEMBL3267", "pref_name": "Phosphatidylinositol 4,5-bisphosphate 3-kinase catalytic subunit gamma isoform", "aliases": ["pik3cg"]},
    "klkb1":  {"chembl_id": "CHEMBL2000", "pref_name": "Plasma kallikrein", "aliases": ["klkb1"]},
    "oprd1":  {"chembl_id": "CHEMBL236", "pref_name": "Delta-type opioid receptor", "aliases": ["oprd1"]},
    "ddc":    {"chembl_id": "CHEMBL1843", "pref_name": "Aromatic-L-amino-acid decarboxylase", "aliases": ["ddc", "aadc"]},
    "plg":    {"chembl_id": "CHEMBL1801", "pref_name": "Plasminogen", "aliases": ["plg"]},
    # Added 28.08.2026 (K-151..164 continuation, thirteenth random
    # census wave, seed=20260910, partner: "продовжуємо"). 9/10 drawn
    # targets had a small-molecule approved drug (cyp11a1/htr3a/dnmt1/
    # rxra/cgrpr1/ryr3/agtr1/slc12a1/drd1); only 1/10 (il11ra) is
    # biologics-only (oprelvekin protein).
    "cyp11a1": {"chembl_id": "CHEMBL2033", "pref_name": "Cholesterol side-chain cleavage enzyme, mitochondrial", "aliases": ["cyp11a1"]},
    "htr3a":  {"chembl_id": "CHEMBL1899", "pref_name": "5-hydroxytryptamine receptor 3A", "aliases": ["htr3a", "5ht3"]},
    "dnmt1":  {"chembl_id": "CHEMBL1993", "pref_name": "DNA (cytosine-5)-methyltransferase 1", "aliases": ["dnmt1"]},
    "rxra":   {"chembl_id": "CHEMBL2061", "pref_name": "Retinoic acid receptor RXR-alpha", "aliases": ["rxra"]},
    "cgrpr1": {"chembl_id": "CHEMBL3798", "pref_name": "Calcitonin gene-related peptide type 1 receptor", "aliases": ["cgrpr1", "calcrl"]},
    "ryr3":   {"chembl_id": "CHEMBL2062", "pref_name": "Ryanodine receptor 3", "aliases": ["ryr3"]},
    "agtr1":  {"chembl_id": "CHEMBL227", "pref_name": "Type-1 angiotensin II receptor", "aliases": ["agtr1", "at1r"]},
    "slc12a1": {"chembl_id": "CHEMBL1874", "pref_name": "Solute carrier family 12 member 1", "aliases": ["slc12a1", "nkcc2"]},
    "drd1":   {"chembl_id": "CHEMBL2056", "pref_name": "D(1A) dopamine receptor", "aliases": ["drd1"]},
    # Added 28.08.2026 (K-151..165 continuation, fourteenth random census
    # wave, seed=20260911, n=20, partner: "продовжуємо ще 20 і усе").
    # 15/20 drawn targets had a small-molecule approved drug (highest
    # ABSOLUTE count of any wave); 5/20 (sstr2, f8, ctla4, fgf23, hbb)
    # are biologics-only (peptide agonists, recombinant clotting factor,
    # antibodies, gene therapy).
    "parp2":  {"chembl_id": "CHEMBL5366", "pref_name": "Poly [ADP-ribose] polymerase 2", "aliases": ["parp2"]},
    "tacr3":  {"chembl_id": "CHEMBL4429", "pref_name": "Neuromedin-K receptor", "aliases": ["tacr3", "nk3r"]},
    "pdgfrb": {"chembl_id": "CHEMBL1913", "pref_name": "Platelet-derived growth factor receptor beta", "aliases": ["pdgfrb"]},
    "irak1":  {"chembl_id": "CHEMBL3357", "pref_name": "Interleukin-1 receptor-associated kinase 1", "aliases": ["irak1"]},
    "adra1d": {"chembl_id": "CHEMBL223", "pref_name": "Alpha-1D adrenergic receptor", "aliases": ["adra1d"]},
    "ppard":  {"chembl_id": "CHEMBL3979", "pref_name": "Peroxisome proliferator-activated receptor delta", "aliases": ["ppard"]},
    "s1pr5":  {"chembl_id": "CHEMBL2274", "pref_name": "Sphingosine 1-phosphate receptor 5", "aliases": ["s1pr5"]},
    "itk":    {"chembl_id": "CHEMBL2959", "pref_name": "Tyrosine-protein kinase ITK/TSK", "aliases": ["itk"]},
    "oprm1":  {"chembl_id": "CHEMBL233", "pref_name": "Mu-type opioid receptor", "aliases": ["oprm1", "mor"]},
    "txnrd1": {"chembl_id": "CHEMBL1927", "pref_name": "Thioredoxin reductase 1, cytoplasmic", "aliases": ["txnrd1"]},
    "chrm4":  {"chembl_id": "CHEMBL1821", "pref_name": "Muscarinic acetylcholine receptor M4", "aliases": ["chrm4"]},
    "comt":   {"chembl_id": "CHEMBL2023", "pref_name": "Catechol O-methyltransferase", "aliases": ["comt"]},
    "cyp11b2": {"chembl_id": "CHEMBL2722", "pref_name": "Cytochrome P450 11B2, mitochondrial", "aliases": ["cyp11b2"]},
    "ghsr":   {"chembl_id": "CHEMBL4616", "pref_name": "Growth hormone secretagogue receptor type 1", "aliases": ["ghsr"]},
    "ada":    {"chembl_id": "CHEMBL1910", "pref_name": "Adenosine deaminase", "aliases": ["ada"]},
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


def pharm_fp_on_bits(mol) -> list:
    """Gobbi 2D pharmacophore fingerprint's on-bit indices for one molecule
    -- returned as a plain list (not a dense array; see module docstring
    for why sparse storage is the correct choice here)."""
    fp = Generate.Gen2DFingerprint(mol, Gobbi_Pharm2D.factory)
    return list(fp.GetOnBits())


def build_pharm_sparse_matrix(mols: list) -> "sp.csr_matrix":
    """Stacks one Gobbi 2D fingerprint per molecule into a single
    (len(mols), _PHARM_N_BITS) sparse matrix -- same shape convention as
    the dense Morgan matrix, so core/target_reference_screening.py can
    treat "is pharm_fingerprints present" as the only branch it needs."""
    rows, cols = [], []
    for i, mol in enumerate(mols):
        for b in pharm_fp_on_bits(mol):
            rows.append(i)
            cols.append(b)
    data = np.ones(len(rows), dtype=np.float32)
    return sp.csr_matrix((data, (rows, cols)), shape=(len(mols), _PHARM_N_BITS))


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
    """Paginate IC50/Ki/EC50 activities, keep only nM-unit, numeric, potent hits.

    K-376 (21.09.2026, audit/findings/K.md): EC50 added after live-confirming
    the root cause of K-363's documented CFTR blind spot (all 6 modern Vertex
    CFTR modulators missed, similarity 0.13-0.19 -- PAPER_TARGET_TRIAGE_DOSSIER_2026.md
    §6.4-6.5). Direct ChEMBL query confirmed Ivacaftor (CHEMBL2010601) has
    ZERO IC50/Ki activity records against CFTR (CHEMBL4051) -- all 45 of its
    real activity records are EC50 (channel-potentiation assays) or
    qualitative "Activity %" readouts, because CFTR correctors/potentiators
    are allosteric functional modulators, not competitive
    binders -- IC50/Ki is not how their potency is normally reported. CFTR
    itself had only 155 IC50/Ki(nM) records total vs 1353 EC50(nM) records
    (8.7x more) -- the old query silently discarded the majority of this
    target's real, clinically-relevant pharmacology, not just a CFTR-specific
    edge case. This affects any target class whose approved drugs work by
    positive allosteric modulation rather than classic inhibition (e.g. GPCR
    PAMs, ion channel potentiators) -- CFTR is the one this session has
    direct empirical evidence for, not necessarily the only one affected."""
    records = []
    offset = 0
    limit = 1000
    while True:
        url = (f"https://www.ebi.ac.uk/chembl/api/data/activity.json"
               f"?target_chembl_id={target_id}&standard_type__in=IC50,Ki,EC50"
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
    log(f"  {len(activities)} total IC50/Ki/EC50 (nM) records")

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
    kept_mols = []
    for smi in canon_smiles:
        mol = Chem.MolFromSmiles(smi)
        if mol is None:
            continue
        fps.append(morgan_fp_bits(mol))
        kept_mols.append(mol)

    pharm_matrix = build_pharm_sparse_matrix(kept_mols)

    return {
        "fingerprints": np.array(fps, dtype=np.int8),
        "pharm_fingerprints": pharm_matrix,
        "n_compounds": len(fps),
        "chembl_target_id": target_id,
        "target_name": pref_name,
        "aliases": cfg["aliases"],
        "potency_threshold_nm": _POTENCY_THRESHOLD_NM,
    }


def main(only_keys: list = None):
    """only_keys (K-393, 22.09.2026): rebuild ONLY these target keys and
    MERGE the result into the existing joblib, leaving every other
    already-verified target's entry byte-for-byte untouched -- added so
    pharm_fingerprints (K-393) can be rolled out to a couple of
    live-verified targets (vegfr2, ar) without a full ~133-target
    ChEMBL re-fetch (slow, and risks introducing incidental drift in
    targets this pass never intended to touch). Omit (None, the
    original behavior) to do a full rebuild of every entry in TARGETS."""
    import joblib

    existing_data, existing_alias_map = {}, {}
    if only_keys and OUT_PATH.exists():
        prior = joblib.load(OUT_PATH)
        existing_data = dict(prior["data"])
        existing_alias_map = dict(prior["alias_map"])
        log(f"Loaded existing {OUT_PATH} ({len(existing_data)} targets) -- "
            f"merging rebuild of {only_keys} into it")

    targets_to_build = {k: v for k, v in TARGETS.items() if only_keys is None or k in only_keys}

    result = dict(existing_data)
    alias_map = dict(existing_alias_map)
    for key, cfg in targets_to_build.items():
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
            "fingerprints r=2/2048bit, + Gobbi 2D pharmacophore fingerprints "
            "as a second signal where available -- K-393) against real "
            "ChEMBL potent actives (IC50/Ki/EC50 <= 100nM, human "
            "single-protein target) per curated target. NOT physical "
            "docking — no receptor 3D structure used. See "
            "docs/reports/PHARMA_REAL_WORLD_VALIDATION_2026-08-03.md "
            "sections 4-5, 7.3-7.4 for the root-cause problem this replaces "
            "(target_protein previously ignored entirely by binding_energy)."
        ),
        "targets": {
            k: {"chembl_target_id": v["chembl_target_id"],
                "target_name": v["target_name"],
                "n_compounds": v["n_compounds"],
                "aliases": v["aliases"],
                "has_pharmacophore": "pharm_fingerprints" in v}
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
    import sys
    _only = sys.argv[1:] if len(sys.argv) > 1 else None
    if _only:
        log(f"Scoped rebuild requested via CLI args: {_only}")
    main(only_keys=_only)
