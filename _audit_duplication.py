"""
Task 2: Code Duplication Detection
firmware/stm32h743 vs PATENT/прошивка/stm32h743
"""
import filecmp
import os

base = r"e:\A.B.S.O.L.U.T.E"
fw = os.path.join(base, "firmware", "stm32h743")
pt = os.path.join(base, "PATENT", "прошивка", "stm32h743")

# Shared files to compare
shared_files = [
    "hardware_init.c", "hardware_init.h",
    "main.c",
    "military_modules.c", "military_modules.h",
    "puf_early_extract.c", "puf_early_extract.h",
    "system_clock.c", "system_clock.h",
    "thermal_monitor.c", "thermal_monitor.h",
    "hardware_init_sim.c", "hardware_init_sim.h",
]

print("=" * 70)
print("TASK 2: CODE DUPLICATION DETECTION")
print("=" * 70)
print(f"\nfirmware/: {fw}")
print(f"PATENT/:   {pt}")
print()

identical = []
different = []
missing_fw = []
missing_pt = []

for f in shared_files:
    fp = os.path.join(fw, f)
    pp = os.path.join(pt, f)

    fw_exists = os.path.exists(fp)
    pt_exists = os.path.exists(pp)

    if not fw_exists:
        missing_fw.append(f)
        print(f"  MISSING in firmware/: {f}")
    elif not pt_exists:
        missing_pt.append(f)
        print(f"  MISSING in PATENT/:   {f}")
    else:
        same = filecmp.cmp(fp, pp, shallow=False)
        if same:
            identical.append(f)
            print(f"  IDENTICAL: {f}")
        else:
            different.append(f)
            # Get line counts for both
            with open(fp, 'r', encoding='utf-8', errors='replace') as fh:
                fw_lines = len(fh.readlines())
            with open(pp, 'r', encoding='utf-8', errors='replace') as ph:
                pt_lines = len(ph.readlines())
            print(
                f"  DIFFERENT: {f} (firmware={fw_lines}L, PATENT={pt_lines}L)")

# Check for PATENT-only files
patent_only = [
    "aqpu_collapse.c", "aqpu_collapse.h",
    "puf_auto_read.c", "puf_auto_read.h",
    "aqpu_oracle_signatures.h",
    "aqpu_precision.h",
    "aqpu_puf_fuzzy.h",
]

print(f"\nPATENT-only files (not in firmware/):")
for f in patent_only:
    pp = os.path.join(pt, f)
    fp = os.path.join(fw, f)
    if os.path.exists(pp) and not os.path.exists(fp):
        with open(pp, 'r', encoding='utf-8', errors='replace') as ph:
            lines = len(ph.readlines())
        print(f"  PATENT-ONLY: {f} ({lines} lines)")
    elif os.path.exists(pp) and os.path.exists(fp):
        print(f"  EXISTS IN BOTH: {f}")

print(f"\n{'=' * 70}")
print(f"SUMMARY:")
print(f"  IDENTICAL:     {len(identical)} files")
print(f"  DIFFERENT:     {len(different)} files")
print(f"  Missing fw:    {len(missing_fw)} files")
print(f"  Missing pt:    {len(missing_pt)} files")
print(f"  PATENT-only:   {len(patent_only)} files")
