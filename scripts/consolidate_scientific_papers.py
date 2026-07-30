#!/usr/bin/env python
"""
Scientific Papers Consolidation Script

Consolidates all scattered scientific papers into 03-scientific-papers/:
- docs/scientific-papers/ → published/ or drafts/
- docs/mathematical-foundation/ → mathematical-foundation/
- docs/whitepapers/ → whitepapers/
- docs/03-scientific-papers/ → already there

Author: Chief Architect
Date: May 19, 2026
"""

import os
import shutil
from pathlib import Path

# Base paths
DOCS_DIR = Path("docs")
SCIENTIFIC_DIR = DOCS_DIR / "03-scientific-papers"

# Consolidation plan
CONSOLIDATION_PLAN = [
    # Scientific papers (published/complete)
    ("scientific-papers", [
        "SCIENTIFIC_PAPER_ABSOLUTE_COMPLETE.md",  # 143 KB - Complete
        "SCIENTIFIC_PAPER_ABSOLUTE.md",            # 37 KB
        "scientific_paper_A.B.S.O.L.U.T.E.md",    # 9 KB
        "scientific_paper_A.B.S.O.L.U.T.E_UA.md",  # 14 KB
        "IEEE_PAPER_O1_ANALYTICAL_AMPLITUDE_2026.md",     # 34 KB
        "IEEE_PAPER_O1_ANALYTICAL_AMPLITUDE_2026_UA.md",  # 51 KB
    ], "published"),

    # Scientific essays (drafts)
    ("scientific-papers", [
        "SCIENTIFIC_ESSAY_ABSOLUTE.md",            # 33 KB
        "SCIENTIFIC_ESSAY_ABSOLUTE_UA.md",         # 53 KB
    ], "drafts"),

    # AQPU Physical Implementation (drafts - implementation papers)
    ("scientific-papers", [
        "AQPU_STM32H743_PHYSICAL_IMPLEMENTATION_UA_PART1.md",  # 35 KB
        "AQPU_STM32H743_PHYSICAL_IMPLEMENTATION_UA_PART2.md",  # 19 KB
    ], "drafts"),

    # Mathematical foundation
    ("mathematical-foundation", [
        "KATALOG_MATEMATYCHNYKH_TEOREM.md",                   # 7 KB
        "quantum_irrelevance_mathematical_foundation.md",     # 11 KB
        "quantum_irrelevance_mathematical_foundation_spec.md",  # 10 KB
        "quantum_irrelevance_mathematical_foundation_spec.pdf.md",  # 10 KB
    ], "mathematical-foundation"),

    # Whitepapers (LaTeX source files for journal submission)
    ("whitepapers", [
        "nature_quantum_irrelevance.tex",    # 4.6 KB - Nature format
        "pnas_quantum_irrelevance.tex",      # 2.9 KB - PNAS format
        "science_quantum_irrelevance.tex",   # 3.5 KB - Science format
    ], "whitepapers"),
]


def create_scientific_structure():
    """Create the consolidated scientific papers structure."""
    print("Creating scientific papers structure...")

    subdirs = [
        "published",
        "drafts",
        "mathematical-foundation",
        "whitepapers",
    ]

    for subdir in subdirs:
        full_path = SCIENTIFIC_DIR / subdir
        full_path.mkdir(parents=True, exist_ok=True)
        print(f"  Created: {subdir}")

    print()


def move_file(source: Path, target: Path, dry_run: bool = False):
    """Move a file from source to target."""
    if source.exists():
        if dry_run:
            print(f"  Would move: {source.name}")
            print(f"     -> {target.relative_to(DOCS_DIR)}")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(source), str(target))
            print(f"  Moved: {source.name}")
    else:
        print(f"  Not found: {source.name}")


def process_consolidation(dry_run: bool = False):
    """Process the consolidation plan."""
    print("Consolidating scientific papers...\n")

    total_moved = 0

    for source_dir, files, target_subdir in CONSOLIDATION_PLAN:
        source_path = DOCS_DIR / source_dir

        if not source_path.exists():
            print(f"  Directory not found: {source_dir}")
            continue

        print(f"\n  From: {source_dir}/ -> {target_subdir}/")
        for filename in files:
            source_file = source_path / filename
            target_file = SCIENTIFIC_DIR / target_subdir / filename
            move_file(source_file, target_file, dry_run)
            total_moved += 1

    print(f"\n{'=' * 80}")
    print(f"Total files processed: {total_moved}")
    print(f"{'=' * 80}\n")


def generate_scientific_index(dry_run: bool = False):
    """Generate comprehensive scientific papers index."""
    print("Generating scientific papers index...")

    index_content = """# Scientific Papers Master Index

**Last Updated:** May 19, 2026  
**Status:** Consolidated and Organized

---

## Categories

### Published Papers

Complete, submission-ready scientific papers.

| Paper | Language | Size | Description |
|-------|----------|------|-------------|
| [Scientific Paper A.B.S.O.L.U.T.E. Complete](published/SCIENTIFIC_PAPER_ABSOLUTE_COMPLETE.md) | English | 143 KB | Complete scientific paper (comprehensive) |
| [Scientific Paper A.B.S.O.L.U.T.E.](published/SCIENTIFIC_PAPER_ABSOLUTE.md) | English | 37 KB | Main scientific paper |
| [Scientific Paper A.B.S.O.L.U.T.E. (Short)](published/scientific_paper_A.B.S.O.L.U.T.E.md) | English | 9 KB | Short version |
| [Scientific Paper A.B.S.O.L.U.T.E. UA](published/scientific_paper_A.B.S.O.L.U.T.E_UA.md) | Ukrainian | 14 KB | Ukrainian version |
| [IEEE Paper O1 Analytical Amplitude](published/IEEE_PAPER_O1_ANALYTICAL_AMPLITUDE_2026.md) | English | 34 KB | IEEE format - Analytical amplitude method |
| [IEEE Paper O1 Analytical Amplitude UA](published/IEEE_PAPER_O1_ANALYTICAL_AMPLITUDE_2026_UA.md) | Ukrainian | 51 KB | IEEE format - Ukrainian version |

### Drafts

Work-in-progress papers and essays.

| Paper | Language | Size | Description |
|-------|----------|------|-------------|
| [Scientific Essay A.B.S.O.L.U.T.E.](drafts/SCIENTIFIC_ESSAY_ABSOLUTE.md) | English | 33 KB | Scientific essay |
| [Scientific Essay A.B.S.O.L.U.T.E. UA](drafts/SCIENTIFIC_ESSAY_ABSOLUTE_UA.md) | Ukrainian | 53 KB | Scientific essay - Ukrainian |
| [AQPU STM32H743 Physical Implementation Part 1](drafts/AQPU_STM32H743_PHYSICAL_IMPLEMENTATION_UA_PART1.md) | Ukrainian | 35 KB | Physical chip implementation - Part 1 |
| [AQPU STM32H743 Physical Implementation Part 2](drafts/AQPU_STM32H743_PHYSICAL_IMPLEMENTATION_UA_PART2.md) | Ukrainian | 19 KB | Physical chip implementation - Part 2 |

### Mathematical Foundation

Mathematical proofs, theorems, and specifications.

| Document | Language | Size | Description |
|----------|----------|------|-------------|
| [Catalog of Mathematical Theorems](mathematical-foundation/KATALOG_MATEMATYCHNYKH_TEOREM.md) | Ukrainian | 7 KB | Complete theorem catalog |
| [Quantum Irrelevance Mathematical Foundation](mathematical-foundation/quantum_irrelevance_mathematical_foundation.md) | English | 11 KB | Mathematical foundation document |
| [Quantum Irrelevance Specification](mathematical-foundation/quantum_irrelevance_mathematical_foundation_spec.md) | English | 10 KB | Technical specification |
| [Quantum Irrelevance Specification (PDF)](mathematical-foundation/quantum_irrelevance_mathematical_foundation_spec.pdf.md) | English | 10 KB | PDF version of specification |

### Whitepapers

LaTeX source files for journal submission.

| Whitepaper | Journal | Size | Format |
|------------|---------|------|--------|
| [Nature - Quantum Irrelevance](whitepapers/nature_quantum_irrelevance.tex) | Nature | 4.6 KB | LaTeX source |
| [PNAS - Quantum Irrelevance](whitepapers/pnas_quantum_irrelevance.tex) | PNAS | 2.9 KB | LaTeX source |
| [Science - Quantum Irrelevance](whitepapers/science_quantum_irrelevance.tex) | Science | 3.5 KB | LaTeX source |

---

## Quick Navigation

### By Type

**Full Papers:**
- [Complete Scientific Paper](published/SCIENTIFIC_PAPER_ABSOLUTE_COMPLETE.md) (143 KB)
- [Main Scientific Paper](published/SCIENTIFIC_PAPER_ABSOLUTE.md) (37 KB)

**IEEE Format:**
- [IEEE Paper O1 Analytical Amplitude](published/IEEE_PAPER_O1_ANALYTICAL_AMPLITUDE_2026.md)

**Ukrainian Versions:**
- [Scientific Paper UA](published/scientific_paper_A.B.S.O.L.U.T.E_UA.md)
- [IEEE Paper UA](published/IEEE_PAPER_O1_ANALYTICAL_AMPLITUDE_2026_UA.md)
- [Scientific Essay UA](drafts/SCIENTIFIC_ESSAY_ABSOLUTE_UA.md)

**Mathematical:**
- [Theorem Catalog](mathematical-foundation/KATALOG_MATEMATYCHNYKH_TEOREM.md)
- [Mathematical Foundation](mathematical-foundation/quantum_irrelevance_mathematical_foundation.md)

**Journal Submission:**
- [Nature LaTeX](whitepapers/nature_quantum_irrelevance.tex)
- [PNAS LaTeX](whitepapers/pnas_quantum_irrelevance.tex)
- [Science LaTeX](whitepapers/science_quantum_irrelevance.tex)

### By Language

**English:**
- [Scientific Paper A.B.S.O.L.U.T.E.](published/SCIENTIFIC_PAPER_ABSOLUTE.md)
- [IEEE Paper O1](published/IEEE_PAPER_O1_ANALYTICAL_AMPLITUDE_2026.md)
- [Mathematical Foundation](mathematical-foundation/quantum_irrelevance_mathematical_foundation.md)

**Ukrainian:**
- [Scientific Paper UA](published/scientific_paper_A.B.S.O.L.U.T.E_UA.md)
- [IEEE Paper UA](published/IEEE_PAPER_O1_ANALYTICAL_AMPLITUDE_2026_UA.md)
- [Theorem Catalog UA](mathematical-foundation/KATALOG_MATEMATYCHNYKH_TEOREM.md)

---

## Statistics

| Category | Files | Total Size |
|----------|-------|------------|
| Published Papers | 6 | ~290 KB |
| Drafts | 4 | ~140 KB |
| Mathematical Foundation | 4 | ~38 KB |
| Whitepapers | 3 | ~11 KB |
| **TOTAL** | **17** | **~479 KB** |

---

## Paper Versions Explained

### Scientific Paper A.B.S.O.L.U.T.E.

1. **Complete Version** (143 KB) - Full comprehensive paper with all details
2. **Main Version** (37 KB) - Standard paper for submission
3. **Short Version** (9 KB) - Abstract/summary version
4. **Ukrainian Version** (14 KB) - Ukrainian translation

### IEEE Paper O1 Analytical Amplitude

- **English** (34 KB) - IEEE conference format
- **Ukrainian** (51 KB) - Extended Ukrainian version

### Quantum Irrelevance

- **Mathematical Foundation** (11 KB) - Theory and proofs
- **Specification** (10 KB) - Technical details
- **Whitepapers** (3 files) - Journal submission formats (Nature, PNAS, Science)

---

## How to Use This Index

1. **Find your paper type** (Published, Draft, Mathematical, Whitepaper)
2. **Select language** (English or Ukrainian)
3. **Choose version** (Complete, Main, Short)
4. **Download/Read** the appropriate file

---

**Maintained By:** Chief Architect  
**Review Cycle:** Quarterly  
**Last Consolidation:** May 19, 2026
"""

    index_path = SCIENTIFIC_DIR / "INDEX.md"

    if dry_run:
        print(f"  Would create: 03-scientific-papers/INDEX.md")
    else:
        with open(index_path, "w", encoding="utf-8") as f:
            f.write(index_content)
        print(f"  Created: 03-scientific-papers/INDEX.md")

    print()


def main():
    """Main execution function."""
    print("=" * 80)
    print("Scientific Papers Consolidation")
    print("=" * 80)
    print()

    # Check if docs directory exists
    if not DOCS_DIR.exists():
        print(f"Error: {DOCS_DIR} directory not found!")
        return

    # Execution mode
    dry_run = False  # Execute consolidation

    if dry_run:
        print("DRY RUN MODE - No files will be moved")
        print()

    # Step 1: Create structure
    create_scientific_structure()

    # Step 2: Process consolidation
    process_consolidation(dry_run)

    # Step 3: Generate index
    generate_scientific_index(dry_run)

    print("=" * 80)
    if dry_run:
        print("Dry run complete! Review the output above.")
        print("   Set dry_run=False to execute the consolidation.")
    else:
        print("Consolidation complete! Check 03-scientific-papers/INDEX.md")
    print("=" * 80)


if __name__ == "__main__":
    main()
