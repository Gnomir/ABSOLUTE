# -*- coding: utf-8 -*-
"""K-272 Фаза 1: жива перевірка точності нового Rust cheminformatics-
двигуна (parse_smiles_batch_native) проти РЕАЛЬНОГО RDKit на реальних
даних -- MW/HBD/rot_bonds мають збігатись точно, HBA точно (нова коректна
реалізація), LogP -- виміряна похибка проти офіційної таблиці
Wildman-Crippen (мета: набагато точніше за попередню ~10-записову
апроксимацію pure_python).
"""
import csv
import statistics
import sys
import time

sys.path.insert(0, "D:/A.B.S.O.L.U.T.E")

import omega_core_native as native  # noqa: E402
from api.utils.cheminformatics import _rdkit_descriptors, _pure_python_descriptors  # noqa: E402

SP = ("C:/Users/Lenovo/AppData/Local/Temp/claude/D--A-B-S-O-L-U-T-E/"
      "6a1dccf4-f145-43c7-861a-2d36a07bf7a5/scratchpad")

REAL_DRUGS = {
    "aspirin": "CC(=O)Oc1ccccc1C(O)=O",
    "caffeine": "Cn1cnc2c1c(=O)n(c(=O)n2C)C",
    "ibuprofen": "CC(C)Cc1ccc(cc1)C(C)C(=O)O",
    "metformin": "CN(C)C(=N)N=C(N)N",
    "gefitinib": "COc1cc2c(Nc3ccc(F)c(Cl)c3)ncnc2cc1OCCCN1CCOCC1",
    "penicillin_g": "CC1(C)S[C@@H]2[C@H](NC(=O)Cc3ccccc3)C(=O)N2[C@H]1C(=O)O",
    "paracetamol": "CC(=O)Nc1ccc(O)cc1",
    "warfarin": "CC(=O)CC(c1ccccc1)c1c(O)c2ccccc2oc1=O",
    "atorvastatin": "CC(C)c1c(C(=O)Nc2ccccc2)c(-c2ccccc2)c(-c2ccc(F)cc2)n1CC[C@@H](O)C[C@@H](O)CC(=O)O",
    "nicotine": "CN1CCC[C@H]1c1cccnc1",
}


def hr(t):
    print("\n" + "=" * 80 + f"\n  {t}\n" + "=" * 80)


def main():
    hr("1. RUST vs RDKIT -- named real-drug panel (10 compounds)")
    smiles_list = list(REAL_DRUGS.values())
    names = list(REAL_DRUGS.keys())
    rust_results = native.parse_smiles_batch_native(smiles_list)

    mw_exact = hbd_exact = hba_exact = rot_exact = 0
    logp_errs = []
    print(f"{'name':14} {'field':10} {'RDKit':>10} {'Rust':>10} {'match':>7}")
    for name, smi, r in zip(names, smiles_list, rust_results):
        rd = _rdkit_descriptors(smi)
        for field, tol in (("mw", 0.01), ("hbd", 0), ("hba", 0), ("rot_bonds", 0)):
            rd_v, ru_v = rd[field], r[field]
            ok = (abs(rd_v - ru_v) <= tol) if tol else (rd_v == ru_v)
            if field == "mw" and ok: mw_exact += 1
            if field == "hbd" and ok: hbd_exact += 1
            if field == "hba" and ok: hba_exact += 1
            if field == "rot_bonds" and ok: rot_exact += 1
            print(f"{name:14} {field:10} {rd_v:>10} {ru_v:>10} {'OK' if ok else 'MISMATCH':>7}")
        logp_err = abs(rd["logp"] - r["logp"])
        logp_errs.append(logp_err)
        print(f"{name:14} {'logp':10} {rd['logp']:>10.3f} {r['logp']:>10.3f} "
              f"{'err=' + format(logp_err, '.3f'):>7}")

    n = len(names)
    print(f"\nMW exact: {mw_exact}/{n}  HBD exact: {hbd_exact}/{n}  "
          f"HBA exact: {hba_exact}/{n}  rot_bonds exact: {rot_exact}/{n}")
    print(f"LogP mean abs error: {statistics.mean(logp_errs):.4f}  "
          f"max: {max(logp_errs):.4f}")

    hr("2. RUST vs RDKIT -- full real admin library (7834 compounds)")
    rows = []
    with open(f"{SP}/admin_library.csv", encoding="utf-8") as f:
        for row in csv.reader(f):
            if len(row) >= 2:
                rows.append(row[1])
    print(f"N compounds: {len(rows)}")

    t0 = time.perf_counter()
    rust_batch = native.parse_smiles_batch_native(rows)
    t_rust = time.perf_counter() - t0
    print(f"Rust batch (1 FFI call, {len(rows)} compounds): {t_rust:.3f}s -> "
          f"{len(rows)/t_rust:,.0f} compounds/sec")

    t0 = time.perf_counter()
    for s in rows[:2000]:
        _rdkit_descriptors(s)
    t_rdkit = time.perf_counter() - t0
    print(f"RDKit sequential (2000-compound sample, same as this session's "
          f"earlier probe): {t_rdkit:.3f}s -> {2000/t_rdkit:,.0f} compounds/sec")
    print(f"Measured speedup (extrapolated to same N): "
          f"{(2000/t_rdkit) and (len(rows)/t_rust)/(2000/t_rdkit):.1f}x")

    mw_ok = hbd_ok = hba_ok = rot_ok = 0
    logp_errs2 = []
    n_rdkit_errors = 0
    sample_n = 2000  # RDKit sequential is the bottleneck; compare on a real sample, not all 7834
    for smi, ru in zip(rows[:sample_n], rust_batch[:sample_n]):
        rd = _rdkit_descriptors(smi)
        if rd.get("error"):
            n_rdkit_errors += 1
            continue
        if ru.get("error"):
            continue
        if abs(rd["mw"] - ru["mw"]) <= 0.02: mw_ok += 1
        if rd["hbd"] == ru["hbd"]: hbd_ok += 1
        if rd["hba"] == ru["hba"]: hba_ok += 1
        if rd["rot_bonds"] == ru["rot_bonds"]: rot_ok += 1
        logp_errs2.append(abs(rd["logp"] - ru["logp"]))

    valid_n = sample_n - n_rdkit_errors
    print(f"\nOn {valid_n} real compounds (RDKit-parseable, sample of {sample_n}):")
    print(f"  MW exact (+/-0.02 Da):  {mw_ok}/{valid_n} = {mw_ok/valid_n*100:.1f}%")
    print(f"  HBD exact:              {hbd_ok}/{valid_n} = {hbd_ok/valid_n*100:.1f}%")
    print(f"  HBA exact:              {hba_ok}/{valid_n} = {hba_ok/valid_n*100:.1f}%")
    print(f"  rot_bonds exact:        {rot_ok}/{valid_n} = {rot_ok/valid_n*100:.1f}%")
    print(f"  LogP mean abs error:    {statistics.mean(logp_errs2):.4f}")
    print(f"  LogP median abs error:  {statistics.median(logp_errs2):.4f}")
    print(f"  LogP max abs error:     {max(logp_errs2):.4f}")

    hr("3. Comparison vs OLD pure_python approximation (honest before/after)")
    old_hba_ok = 0
    old_logp_errs = []
    for smi in rows[:sample_n]:
        rd = _rdkit_descriptors(smi)
        if rd.get("error"):
            continue
        pp = _pure_python_descriptors(smi)
        if pp.get("error"):
            continue
        if rd["hba"] == pp["hba"]: old_hba_ok += 1
        old_logp_errs.append(abs(rd["logp"] - pp["logp"]))
    print(f"OLD pure_python HBA exact: {old_hba_ok}/{valid_n} = {old_hba_ok/valid_n*100:.1f}%  "
          f"(NEW rust: {hba_ok/valid_n*100:.1f}%)")
    print(f"OLD pure_python LogP mean abs error: {statistics.mean(old_logp_errs):.4f}  "
          f"(NEW rust: {statistics.mean(logp_errs2):.4f})")


if __name__ == "__main__":
    main()
