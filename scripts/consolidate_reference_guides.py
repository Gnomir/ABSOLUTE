#!/usr/bin/env python
"""
Reference Guides Consolidation Script

Consolidates all scattered reference guides into 02-reference-guides/:
- docs/for-clients/ → user-guides/
- docs/for-admin/ → admin-guides/
- docs/guides-manuals/ → developer-guides/ + user-guides/
- docs/climate/ → developer-guides/ (SDK references)
- docs/02-reference-guides/ → quick-references/ (already there)

Author: Chief Architect
Date: May 19, 2026
"""

import os
import shutil
from pathlib import Path

# Base paths
DOCS_DIR = Path("docs")
REFERENCE_DIR = DOCS_DIR / "02-reference-guides"

# Consolidation plan: (source_dir, source_files, target_subdir)
CONSOLIDATION_PLAN = [
    # For-clients → User Guides
    ("for-clients", [
        "PROFESSIONAL_GUIDE.md",
        "PROFESSIONAL_GUIDE_UA.md",
        "USER_GUIDE_UA.md",
        "USAGE_GUIDE.md",
        "EXAMPLES_COOKBOOK.md",
        "EXAMPLES_COOKBOOK_UA.md",
        "GENERAL_PROVISIONS_UA.md",
    ], "user-guides"),

    # For-clients → Business Guides (new subdir)
    ("for-clients", [
        "LICENSE_ARCHITECTURE_CLIENT_REFERENCE.md",
        "NDA_LICENSE_AGreement_UA.md",
        "PRICING_LICENSING_GUIDE.md",
        "COMMERCIAL_PRICING_STRATEGY.md",
        "COMMERCIAL_PRICING_STRATEGY_UA.md",
        "EMAIL_OUTREACH_TEMPLATES_UA.md",
    ], "business-guides"),

    # For-clients → Archive (HTML files, not docs)
    ("for-clients", [
        "landing.html",
        "roi_calculator.html",
    ], "../06-archive"),

    # For-admin → Admin Guides
    ("for-admin", [
        "QUICKSTART_GUIDE.md",
        "SYSADMIN_COMPLETE.md",
        "TROUBLESHOOTING_GUIDE.md",
        "INCIDENT_RUNBOOKS.md",
        "CORPORATE_DEPLOYMENT_UA.md",
    ], "admin-guides"),

    # Guides-manuals → Developer Guides
    ("guides-manuals", [
        "API_EXAMPLES_COOKBOOK.md",
        "THEORETICAL_MANUAL.md",
        "quantum_irrelevance_tutorial.md",
    ], "developer-guides"),

    # Guides-manuals → User Guides
    ("guides-manuals", [
        "PRACTICAL_MANUAL.md",
        "QUICK_START_GUIDE.md",
    ], "user-guides"),

    # Climate → Developer Guides (SDK references)
    ("climate", [
        "CLIMATE_CLI_REFERENCE.md",
        "CLIMATE_JS_SDK_REFERENCE.md",
        "CLIMATE_PYTHON_SDK_REFERENCE.md",
        "CLIMATE_WEB_DASHBOARD_REFERENCE.md",
        "CLIMATE_MODULE_COMPLETE_GUIDE.md",
        "CLIMATE_POSTGRESQL_INTEGRATION.md",
        "CLIMATE_DOCUMENTATION_INDEX.md",
    ], "developer-guides/climate"),

    # VS Code Extension → Developer Guides
    ("for-clients/vscode-extension", None, "developer-guides/vscode-extension"),
]


def create_reference_structure():
    """Create the consolidated reference guides structure."""
    print("📁 Creating reference guides structure...")

    subdirs = [
        "user-guides",
        "developer-guides/climate",
        "developer-guides/vscode-extension",
        "admin-guides",
        "business-guides",
        "quick-references",  # Already exists
    ]

    for subdir in subdirs:
        full_path = REFERENCE_DIR / subdir
        full_path.mkdir(parents=True, exist_ok=True)
        print(f"  ✅ Created: {subdir}")

    print()


def move_file(source: Path, target: Path, dry_run: bool = False):
    """Move a file from source to target."""
    if source.exists():
        if dry_run:
            print(f"  📄 Would move: {source.name}")
            print(f"     → {target.relative_to(DOCS_DIR)}")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(source), str(target))
            print(f"  ✅ Moved: {source.name}")
    else:
        print(f"  ⚠️  Not found: {source.name}")


def process_consolidation(dry_run: bool = False):
    """Process the consolidation plan."""
    print("📦 Consolidating reference guides...\n")

    total_moved = 0

    for source_dir, files, target_subdir in CONSOLIDATION_PLAN:
        source_path = DOCS_DIR / source_dir

        if not source_path.exists():
            print(f"  ⚠️  Directory not found: {source_dir}")
            continue

        # If files is None, move entire directory
        if files is None:
            print(
                f"\n  📂 Moving entire directory: {source_dir}/ → {target_subdir}/")
            target_path = REFERENCE_DIR / target_subdir

            if target_path.exists():
                print(f"  ⚠️  Target already exists, merging...")
                # Move files individually
                for item in source_path.iterdir():
                    if item.is_file():
                        target_file = target_path / item.name
                        move_file(item, target_file, dry_run)
                        total_moved += 1
            else:
                if dry_run:
                    print(f"  📄 Would move: {source_dir}/ → {target_subdir}/")
                    total_moved += len(list(source_path.iterdir()))
                else:
                    shutil.move(str(source_path), str(target_path))
                    print(f"  ✅ Moved: {source_dir}/ → {target_subdir}/")
                    total_moved += 1
        else:
            # Move specific files
            print(f"\n  📂 From: {source_dir}/ → {target_subdir}/")
            for filename in files:
                source_file = source_path / filename
                target_file = REFERENCE_DIR / target_subdir / filename
                move_file(source_file, target_file, dry_run)
                total_moved += 1

    print(f"\n{'=' * 80}")
    print(f"📊 Total files processed: {total_moved}")
    print(f"{'=' * 80}\n")


def generate_reference_index(dry_run: bool = False):
    """Generate comprehensive reference guides index."""
    print("📝 Generating reference guides index...")

    index_content = """# 📖 Reference Guides Master Index

**Last Updated:** May 19, 2026  
**Status:** Consolidated and Organized

---

## 📚 Guide Categories

### 👥 User Guides

End-user documentation for clients and operators.

| Guide | Language | Description |
|-------|----------|-------------|
| [Professional Guide](user-guides/PROFESSIONAL_GUIDE.md) | English | Comprehensive platform guide for professional users |
| [Professional Guide UA](user-guides/PROFESSIONAL_GUIDE_UA.md) | Ukrainian | Українська версія професійного посібника |
| [User Guide UA](user-guides/USER_GUIDE_UA.md) | Ukrainian | Посібник користувача |
| [Usage Guide](user-guides/USAGE_GUIDE.md) | English | How to use the platform effectively |
| [Examples Cookbook](user-guides/EXAMPLES_COOKBOOK.md) | English | Practical examples and recipes |
| [Examples Cookbook UA](user-guides/EXAMPLES_COOKBOOK_UA.md) | Ukrainian | Практичні приклади українською |
| [General Provisions UA](user-guides/GENERAL_PROVISIONS_UA.md) | Ukrainian | Загальні положення |
| [Practical Manual](user-guides/PRACTICAL_MANUAL.md) | English | Hands-on practical manual |
| [Quick Start Guide](user-guides/QUICK_START_GUIDE.md) | English | Get started in 5 minutes |

### 💻 Developer Guides

Technical documentation for developers and integrators.

| Guide | Category | Description |
|-------|----------|-------------|
| [API Examples Cookbook](developer-guides/API_EXAMPLES_COOKBOOK.md) | API | Code examples for API integration |
| [Theoretical Manual](developer-guides/THEORETICAL_MANUAL.md) | Theory | Mathematical and theoretical foundation |
| [Quantum Irrelevance Tutorial](developer-guides/quantum_irrelevance_tutorial.md) | Tutorial | Learn quantum irrelevance concept |

#### Climate Module SDK References

| Guide | Type | Description |
|-------|------|-------------|
| [Climate CLI Reference](developer-guides/climate/CLIMATE_CLI_REFERENCE.md) | CLI | Command-line interface reference |
| [Climate JS SDK Reference](developer-guides/climate/CLIMATE_JS_SDK_REFERENCE.md) | SDK | JavaScript/TypeScript SDK |
| [Climate Python SDK Reference](developer-guides/climate/CLIMATE_PYTHON_SDK_REFERENCE.md) | SDK | Python SDK reference |
| [Climate Web Dashboard Reference](developer-guides/climate/CLIMATE_WEB_DASHBOARD_REFERENCE.md) | Web | Web dashboard documentation |
| [Climate Module Complete Guide](developer-guides/climate/CLIMATE_MODULE_COMPLETE_GUIDE.md) | Guide | Complete module documentation |
| [Climate PostgreSQL Integration](developer-guides/climate/CLIMATE_POSTGRESQL_INTEGRATION.md) | Integration | Database integration guide |
| [Climate Documentation Index](developer-guides/climate/CLIMATE_DOCUMENTATION_INDEX.md) | Index | Climate docs master index |

#### VS Code Extension

| Guide | Description |
|-------|-------------|
| [VS Code Extension Docs](developer-guides/vscode-extension/) | Extension documentation and setup |

### 🔧 Admin Guides

System administration and operations guides.

| Guide | Type | Description |
|-------|------|-------------|
| [Quickstart Guide](admin-guides/QUICKSTART_GUIDE.md) | Setup | Quick deployment guide |
| [Sysadmin Complete](admin-guides/SYSADMIN_COMPLETE.md) | Complete | Comprehensive sysadmin manual (61 KB) |
| [Troubleshooting Guide](admin-guides/TROUBLESHOOTING_GUIDE.md) | Troubleshooting | Common issues and solutions |
| [Incident Runbooks](admin-guides/INCIDENT_RUNBOOKS.md) | Operations | Incident response procedures |
| [Corporate Deployment UA](admin-guides/CORPORATE_DEPLOYMENT_UA.md) | Deployment | Корпоративне розгортання |

### 💼 Business Guides

Licensing, pricing, and commercial documentation.

| Guide | Language | Description |
|-------|----------|-------------|
| [License Architecture Reference](business-guides/LICENSE_ARCHITECTURE_CLIENT_REFERENCE.md) | English | License system architecture |
| [NDA License Agreement UA](business-guides/NDA_LICENSE_AGreement_UA.md) | Ukrainian | NDA та ліцензійна угода |
| [Pricing & Licensing Guide](business-guides/PRICING_LICENSING_GUIDE.md) | English | Pricing tiers and licensing |
| [Commercial Pricing Strategy](business-guides/COMMERCIAL_PRICING_STRATEGY.md) | English | Pricing strategy documentation |
| [Commercial Pricing Strategy UA](business-guides/COMMERCIAL_PRICING_STRATEGY_UA.md) | Ukrainian | Комерційна стратегія |
| [Email Outreach Templates UA](business-guides/EMAIL_OUTREACH_TEMPLATES_UA.md) | Ukrainian | Шаблони email розсилок |

### ⚡ Quick References

Cheat sheets and quick lookup references.

| Reference | Description |
|-----------|-------------|
| [Circuit Breaker Quick Reference](quick-references/CIRCUIT_BREAKER_QUICK_REFERENCE.md) | Circuit breaker configuration |
| [Redis Cache Isolation Quick Reference](quick-references/REDIS_CACHE_ISOLATION_QUICK_REFERENCE.md) | Cache isolation setup |
| [Pharma CLI Quick Reference](quick-references/PHARMA_CLI_QUICK_REFERENCE.md) | Pharma module CLI commands |

---

## 🔍 Quick Navigation

### By Role

**For End Users:**
- Start with: [Quick Start Guide](user-guides/QUICK_START_GUIDE.md)
- Then read: [User Guide UA](user-guides/USER_GUIDE_UA.md) or [Usage Guide](user-guides/USAGE_GUIDE.md)
- Examples: [Examples Cookbook](user-guides/EXAMPLES_COOKBOOK.md)

**For Developers:**
- API: [API Examples Cookbook](developer-guides/API_EXAMPLES_COOKBOOK.md)
- SDK: [Climate SDK References](developer-guides/climate/)
- Theory: [Theoretical Manual](developer-guides/THEORETICAL_MANUAL.md)

**For Administrators:**
- Start: [Quickstart Guide](admin-guides/QUICKSTART_GUIDE.md)
- Complete: [Sysadmin Complete](admin-guides/SYSADMIN_COMPLETE.md)
- Troubleshoot: [Troubleshooting Guide](admin-guides/TROUBLESHOOTING_GUIDE.md)

**For Business:**
- Licensing: [License Architecture](business-guides/LICENSE_ARCHITECTURE_CLIENT_REFERENCE.md)
- Pricing: [Pricing & Licensing Guide](business-guides/PRICING_LICENSING_GUIDE.md)

### By Language

**English:**
- [Professional Guide](user-guides/PROFESSIONAL_GUIDE.md)
- [Usage Guide](user-guides/USAGE_GUIDE.md)
- [Examples Cookbook](user-guides/EXAMPLES_COOKBOOK.md)
- [Sysadmin Complete](admin-guides/SYSADMIN_COMPLETE.md)

**Ukrainian:**
- [Professional Guide UA](user-guides/PROFESSIONAL_GUIDE_UA.md)
- [User Guide UA](user-guides/USER_GUIDE_UA.md)
- [Examples Cookbook UA](user-guides/EXAMPLES_COOKBOOK_UA.md)
- [Corporate Deployment UA](admin-guides/CORPORATE_DEPLOYMENT_UA.md)

---

## 📊 Statistics

| Category | Files | Total Size |
|----------|-------|------------|
| User Guides | 9 | ~200 KB |
| Developer Guides | 11 | ~150 KB |
| Admin Guides | 5 | ~120 KB |
| Business Guides | 6 | ~140 KB |
| Quick References | 3 | ~30 KB |
| **TOTAL** | **34** | **~640 KB** |

---

## 🎯 How to Use This Index

1. **Find your role** (User, Developer, Admin, Business)
2. **Select the appropriate guide** from the table
3. **Follow the learning path** (Start → Complete → Examples)
4. **Use quick references** for fast lookup

---

**Maintained By:** Chief Architect  
**Review Cycle:** Monthly  
**Last Consolidation:** May 19, 2026
"""

    index_path = REFERENCE_DIR / "INDEX.md"

    if dry_run:
        print(f"  📄 Would create: 02-reference-guides/INDEX.md")
    else:
        with open(index_path, "w", encoding="utf-8") as f:
            f.write(index_content)
        print(f"  ✅ Created: 02-reference-guides/INDEX.md")

    print()


def main():
    """Main execution function."""
    print("=" * 80)
    print("Reference Guides Consolidation")
    print("=" * 80)
    print()

    # Check if docs directory exists
    if not DOCS_DIR.exists():
        print(f"❌ Error: {DOCS_DIR} directory not found!")
        return

    # Execution mode
    dry_run = False  # Execute consolidation

    if dry_run:
        print("⚠️  DRY RUN MODE - No files will be moved")
        print()

    # Step 1: Create structure
    create_reference_structure()

    # Step 2: Process consolidation
    process_consolidation(dry_run)

    # Step 3: Generate index
    generate_reference_index(dry_run)

    print("=" * 80)
    if dry_run:
        print("Dry run complete! Review the output above.")
        print("   Set dry_run=False to execute the consolidation.")
    else:
        print("Consolidation complete! Check 02-reference-guides/INDEX.md")
    print("=" * 80)


if __name__ == "__main__":
    main()
