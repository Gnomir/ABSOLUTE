#!/usr/bin/env python
"""
Documentation Reorganization Script

Migrates files from the current flat/mixed structure to organized categories:
- 01-technical-documentation/
- 02-reference-guides/
- 03-scientific-papers/
- 04-reports/
- 05-roadmaps/
- 06-archive/

Author: Chief Architect
Date: May 19, 2026
"""

import os
import shutil
from pathlib import Path
from typing import Dict, List

# Base paths
DOCS_DIR = Path("docs")
ARCHIVE_DIR = DOCS_DIR / "archive"

# Migration plan: {source_pattern: target_directory}
MIGRATION_RULES: Dict[str, List[tuple]] = {
    "archive": [
        # Technical documentation
        ("CIRCUIT_BREAKER_HTTP_INTEGRATION_AND_THREAD_SAFETY.md",
         "01-technical-documentation/architecture"),
        ("HOLOMISHA_CIRCUIT_BREAKER_IMPLEMENTATION.md",
         "01-technical-documentation/architecture"),
        ("AUTHENTICATION_SECURITY_REVIEW_UA.md",
         "01-technical-documentation/security"),
        ("INDUSTRIAL_MODULES_DATABASE_INTEGRATION.md",
         "01-technical-documentation/architecture"),

        # Scientific papers
        ("MATHEMATICAL_PARADIGM_SHIFT_ANALYSIS.md",
         "03-scientific-papers/mathematical-foundation"),
        ("MATEMATYCHNYI_PARADYGMALNYI_ZSUV_ANALIZ.md",
         "03-scientific-papers/mathematical-foundation"),
        ("SCIENTIFIC_PAPER_MIRONOV_COMPLETE_ANALYSIS.md",
         "03-scientific-papers/drafts"),
        ("SCIENTIFIC_PAPER_MIRONOV_INDEPENDENT_ANALYSIS_PART1.md",
         "03-scientific-papers/drafts"),
        ("SCIENTIFIC_PAPER_ROADMAP_MIRONOV_2026.md", "03-scientific-papers/drafts"),
        ("SCIENTIFIC_ACHIEVEMENTS_AI_SCHOOL.md", "03-scientific-papers/drafts"),
        ("SCIENTIFIC_ANALYSIS_HONEST_ASSESSMENT.md", "03-scientific-papers/drafts"),
        ("SCIENTIFIC_JOURNEY_SUMMARY.md", "03-scientific-papers/drafts"),
        ("SCIENTIFIC_LANCEDB_INTEGRATION_SECRET.md", "03-scientific-papers/drafts"),
        ("SCIENTIFIC_MICRO_ARCHITECTURE_CORRELATION_EXPERIMENT.md",
         "03-scientific-papers/drafts"),

        # Reports (audit, code review, test, benchmark)
        ("*_AUDIT_REPORT*.md", "04-reports/audit-reports"),
        ("*_CODE_REVIEW*.md", "04-reports/audit-reports"),
        ("*_TEST_REPORT*.md", "04-reports/test-reports"),
        ("*_BENCHMARK*.md", "04-reports/performance-reports"),
        ("*_COMPLETION_REPORT*.md", "04-reports/progress-reports"),
        ("*_IMPLEMENTATION_REPORT*.md", "04-reports/progress-reports"),
        ("COMPREHENSIVE_AUDIT_REPORT_REAL_TESTS.md", "04-reports/audit-reports"),
        ("EMPIRICAL_CODEBASE_INVESTIGATION_REPORT.md", "04-reports/audit-reports"),
        ("ENGINE_PERFORMANCE_DIAGNOSTIC_REPORT.md",
         "04-reports/performance-reports"),
        ("MINOR_ISSUES_FIX_REPORT.md", "04-reports/progress-reports"),
        ("MODULE_STATUS_REPORT.md", "04-reports/progress-reports"),
        ("PERFORMANCE_ANALYSIS_REALITY_CHECK.md", "04-reports/performance-reports"),
        ("SYSTEM_RECOVERY_REPORT_MAY_2026.md", "04-reports/progress-reports"),
        ("TECHNICAL_AUDIT_REPORT_CTO_MAY_2026.md", "04-reports/audit-reports"),

        # Roadmaps
        ("MASTER_ROADMAP.md", "05-roadmaps/strategic"),
        ("ROADMAP_*.md", "05-roadmaps/implementation"),
        ("COMPREHENSIVE_AUDIT_ROADMAP_2026.md", "05-roadmaps/strategic"),
        ("PHASE*_ROADMAP*.md", "05-roadmaps/implementation"),
        ("MATH_AUDIT_ROADMAP.md", "05-roadmaps/implementation"),
        ("ROADMAP_BUG_FIXES.md", "05-roadmaps/implementation"),
        ("ROADMAP_MATHEMATICAL_RIGOR.md", "05-roadmaps/implementation"),

        # Archive (everything else)
        ("*", "06-archive"),
    ],
    "root": [
        # Technical documentation
        ("HYBRID_PIPELINE_API.md", "01-technical-documentation/api-reference"),
        ("HYBRID_PIPELINE_INTEGRATION_REPORT.md",
         "01-technical-documentation/architecture"),
        ("THREE_ENGINE_VERIFICATION_FULL_RANGE.md",
         "01-technical-documentation/specifications"),

        # Reference guides
        ("CIRCUIT_BREAKER_QUICK_REFERENCE.md",
         "02-reference-guides/quick-references"),
        ("REDIS_CACHE_ISOLATION_QUICK_REFERENCE.md",
         "02-reference-guides/quick-references"),
        ("PHARMA_CLI_QUICK_REFERENCE.md", "02-reference-guides/quick-references"),
        ("PHARMA_USER_GUIDE.md", "02-reference-guides/user-guides"),
        ("PHARMA_TECHNICAL_DOCUMENTATION.md",
         "02-reference-guides/developer-guides"),
        ("AI_TRAINING_GUIDE_UKRAINIAN.md", "02-reference-guides/user-guides"),

        # Scientific papers
        ("AQOE_WHITEPAPER.md", "03-scientific-papers/published"),
        ("quantum_irrelevance_mathematical_foundation.tex",
         "03-scientific-papers/mathematical-foundation"),

        # Reports
        ("HYBRID_PIPELINE_PHASE1_2_REPORT.md", "04-reports/progress-reports"),
        ("HYBRID_PIPELINE_PHASE3_4_REPORT.md", "04-reports/progress-reports"),
        ("HYBRID_PIPELINE_TEST_REPORT.md", "04-reports/test-reports"),
        ("PHASE_STABILITY_VERIFICATION_REPORT_N1M.md", "04-reports/test-reports"),
        ("PHASE_STABILITY_VERIFICATION_UA.md", "04-reports/test-reports"),
        ("MICROCHIP_FLASHING_METRICS_ANALYSIS.md",
         "04-reports/performance-reports"),

        # Roadmaps
        ("DYNAMIC_CONFIG_ROADMAP.md", "05-roadmaps/implementation"),
        ("SERVER_INFRASTRUCTURE_ROADMAP.md", "05-roadmaps/infrastructure"),
        ("WEB_PLATFORM_ROADMAP.md", "05-roadmaps/implementation"),

        # Archive
        ("COMMISSION_VERIFICATION_REPORT_UA.md", "06-archive"),
        ("CTO_REALITY_UPGRADE_2026.md", "06-archive"),
        ("DIGITAL_SPECNAZ_REFERENCE.md", "06-archive"),
    ],
}


def create_directory_structure():
    """Create the new organized directory structure."""
    print("📁 Creating directory structure...")

    directories = [
        "01-technical-documentation/architecture",
        "01-technical-documentation/api-reference",
        "01-technical-documentation/deployment",
        "01-technical-documentation/security",
        "01-technical-documentation/specifications",

        "02-reference-guides/user-guides",
        "02-reference-guides/developer-guides",
        "02-reference-guides/admin-guides",
        "02-reference-guides/quick-references",

        "03-scientific-papers/published",
        "03-scientific-papers/drafts",
        "03-scientific-papers/mathematical-foundation",

        "04-reports/audit-reports",
        "04-reports/progress-reports",
        "04-reports/test-reports",
        "04-reports/performance-reports",

        "05-roadmaps/strategic",
        "05-roadmaps/implementation",
        "05-roadmaps/infrastructure",

        "06-archive",
    ]

    for dir_path in directories:
        full_path = DOCS_DIR / dir_path
        full_path.mkdir(parents=True, exist_ok=True)
        print(f"  ✅ Created: {dir_path}")

    print()


def move_file(source: Path, target: Path, dry_run: bool = True):
    """Move a file from source to target."""
    if dry_run:
        print(f"  📄 Would move: {source.name}")
        print(f"     → {target}")
    else:
        if source.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(source), str(target))
            print(f"  ✅ Moved: {source.name}")
        else:
            print(f"  ⚠️  Not found: {source.name}")


def process_archive_migration(dry_run: bool = True):
    """Process migration of files from docs/archive/."""
    print("📦 Processing archive/ migration...")

    archive_files = list(ARCHIVE_DIR.glob("*.md"))
    archive_files.extend(ARCHIVE_DIR.glob("*.json"))
    archive_files.extend(ARCHIVE_DIR.glob("*.txt"))
    archive_files.extend(ARCHIVE_DIR.glob("*.pdf.md"))

    print(f"  Found {len(archive_files)} files in archive/\n")

    for file_path in archive_files:
        file_name = file_path.name

        # Check specific file mappings first
        moved = False
        for pattern, target_dir in MIGRATION_RULES["archive"]:
            if pattern == "*" and not moved:
                # Default: move to archive
                target = DOCS_DIR / target_dir / file_name
                move_file(file_path, target, dry_run)
                moved = True
            elif pattern.startswith("*_"):
                # Pattern matching (e.g., *_AUDIT_REPORT*.md)
                prefix = pattern.split("*_")[1].split("*")[0]
                suffix = pattern.split(
                    "*")[1] if "*" in pattern.split("*_", 1)[1] else ""
                if prefix in file_name and (not suffix or suffix in file_name):
                    target = DOCS_DIR / target_dir / file_name
                    move_file(file_path, target, dry_run)
                    moved = True
                    break
            elif pattern == file_name:
                # Exact match
                target = DOCS_DIR / target_dir / file_name
                move_file(file_path, target, dry_run)
                moved = True
                break

        if not moved:
            print(f"  ❓ No rule for: {file_name}")

    print()


def process_root_migration(dry_run: bool = True):
    """Process migration of files from docs/ root."""
    print("📦 Processing root/ migration...")

    for file_name, target_dir in MIGRATION_RULES["root"]:
        source = DOCS_DIR / file_name
        target = DOCS_DIR / target_dir / file_name
        move_file(source, target, dry_run)

    print()


def generate_index(dry_run: bool = True):
    """Generate master documentation index."""
    print("📝 Generating documentation index...")

    index_content = """# 📚 A.B.S.O.L.U.T.E. Documentation Master Index

**Last Updated:** May 19, 2026  
**Status:** Organized and Categorized

---

## 📖 Documentation Categories

### 1️⃣ [Technical Documentation](01-technical-documentation/)

System architecture, API references, specifications, and deployment guides.

- **Architecture:** System design, component interactions
- **API Reference:** Endpoint documentation, request/response formats
- **Deployment:** Production deployment procedures
- **Security:** Security specifications, hardening guides
- **Specifications:** Technical requirements, system constraints

### 2️⃣ [Reference Guides](02-reference-guides/)

User manuals, developer guides, and quick reference cards.

- **User Guides:** End-user documentation, tutorials
- **Developer Guides:** API usage, integration examples
- **Admin Guides:** System administration, troubleshooting
- **Quick References:** Cheat sheets, command references

### 3️⃣ [Scientific Papers](03-scientific-papers/)

Research papers, mathematical proofs, and academic publications.

- **Published:** Submission-ready papers, published works
- **Drafts:** Work-in-progress research
- **Mathematical Foundation:** Theorems, proofs, mathematical analysis

### 4️⃣ [Reports](04-reports/)

Progress reports, audit results, and test execution summaries.

- **Audit Reports:** Security audits, code reviews
- **Progress Reports:** Implementation progress, completion reports
- **Test Reports:** Test execution results, verification reports
- **Performance Reports:** Benchmark results, performance analysis

### 5️⃣ [Roadmaps](05-roadmaps/)

Strategic plans, implementation timelines, and compliance roadmaps.

- **Strategic:** Long-term vision, multi-year plans
- **Implementation:** Feature roadmaps, sprint plans
- **Infrastructure:** Server infrastructure, deployment plans

### 6️⃣ [Archive](06-archive/)

Historical documents, superseded specifications, and legacy documentation.

---

## 🔍 Quick Links

### For Developers
- [API Reference](01-technical-documentation/api-reference/)
- [Developer Guides](02-reference-guides/developer-guides/)
- [Architecture Docs](01-technical-documentation/architecture/)

### For Users
- [User Guides](02-reference-guides/user-guides/)
- [Quick References](02-reference-guides/quick-references/)
- [Examples & Cookbook](02-reference-guides/user-guides/EXAMPLES_COOKBOOK.md)

### For Researchers
- [Scientific Papers](03-scientific-papers/)
- [Mathematical Foundation](03-scientific-papers/mathematical-foundation/)

### For Administrators
- [Admin Guides](02-reference-guides/admin-guides/)
- [Deployment Guides](01-technical-documentation/deployment/)
- [Security Docs](01-technical-documentation/security/)

---

## 📊 Documentation Statistics

| Category | Files | Size |
|----------|-------|------|
| Technical Documentation | TBD | TBD |
| Reference Guides | TBD | TBD |
| Scientific Papers | TBD | TBD |
| Reports | TBD | TBD |
| Roadmaps | TBD | TBD |
| Archive | TBD | TBD |

---

## 🎯 Documentation Standards

### File Naming
- Use `UPPERCASE_WITH_UNDERSCORES.md` for consistency
- Include date in reports: `REPORT_NAME_YYYY-MM-DD.md`
- Language suffix: `_UA` for Ukrainian, no suffix for English

### Categories
- **Technical:** How the system works (architecture, APIs)
- **Reference:** How to use the system (guides, manuals)
- **Scientific:** Why the system works (papers, proofs)
- **Reports:** What we did (audits, tests, progress)
- **Roadmaps:** What we will do (plans, timelines)
- **Archive:** What we did before (historical)

---

## 📝 Contributing

When adding new documentation:
1. Choose the correct category
2. Follow naming conventions
3. Update this index
4. Add cross-references where relevant

---

**Maintained By:** Chief Architect  
**Review Cycle:** Quarterly
"""

    index_path = DOCS_DIR / "INDEX.md"
    if dry_run:
        print(f"  📄 Would create: INDEX.md")
    else:
        with open(index_path, "w", encoding="utf-8") as f:
            f.write(index_content)
        print(f"  ✅ Created: INDEX.md")

    print()


def main():
    """Main execution function."""
    print("=" * 80)
    print("📚 A.B.S.O.L.U.T.E. Documentation Reorganization")
    print("=" * 80)
    print()

    # Check if docs directory exists
    if not DOCS_DIR.exists():
        print(f"❌ Error: {DOCS_DIR} directory not found!")
        return

    # Dry run mode (default)
    dry_run = False  # EXECUTE MIGRATION - Chief Architect directive

    if dry_run:
        print("⚠️  DRY RUN MODE - No files will be moved")
        print("   Set dry_run=False in main() to execute migration")
        print()

    # Step 1: Create directory structure
    create_directory_structure()

    # Step 2: Process migrations
    process_archive_migration(dry_run)
    process_root_migration(dry_run)

    # Step 3: Generate index
    generate_index(dry_run)

    print("=" * 80)
    if dry_run:
        print("✅ Dry run complete! Review the output above.")
        print("   Set dry_run=False to execute the migration.")
    else:
        print("✅ Migration complete! Check docs/INDEX.md for organized structure.")
    print("=" * 80)


if __name__ == "__main__":
    main()
