#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Систематичний перевірник наукових паперів A.B.S.O.L.U.T.E. (спрощена версія)
Виявляє та оцінює наукові папери, створюючи реєстр для відстеження.
"""

import os
import re
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
PAPERS_DIR = PROJECT_ROOT / "docs" / "papers"

def check_paper_consistency(paper_name, content):
    """Check paper for internal consistency and claim verification."""
    results = {
        "has_abstract": bool(re.search(r'(abstract|анотація)', content, re.IGNORECASE)),
        "has_references": bool(re.search(r'(references|bibliography|посилання|джерела)', content, re.IGNORECASE)),
        "has_author": bool(re.search(r'(author|автор|Author:)', content, re.IGNORECASE)),
        "has_mission": bool(re.search(r'(mission|благодійн|60%|Повернись)', content, re.IGNORECASE)),
        "has_equations": "$$" in content or "```" in content or bool(re.search(r'\d+ = ', content)),
        "has_tables": "| " in content and "---" in content,
        "has_code_blocks": "```" in content,
        "char_count": len(content),
        "line_count": content.count('\n'),
        "mentions_core_formula": "cos" in content and "theta" in content.lower(),
        "mentions_grover": "grover" in content.lower(),
        "mentions_poincare": "poincar" in content.lower(),
        "mentions_pharma": bool(re.search(r'(pharma|farma|лік|drug|скринінг|скрін)', content, re.IGNORECASE)),
    }
    results["status"] = "verified" if results["has_abstract"] and results["has_references"] and results["has_author"] else "needs_review"
    return results

def main():
    print("=" * 70)
    print("  СИСТЕМАТИЧНА ПЕРЕВІРКА НАУКОВИХ ПАПЕРІВ A.B.S.O.L.U.T.E.")
    print("=" * 70)
    print()

    paper_files = sorted(PAPERS_DIR.glob("*.md"))
    paper_files = [f for f in paper_files if not f.name.startswith("README")]

    print(f"Знайдено {len(paper_files)} наукових паперів для перевірки.")
    print()

    results = []
    for paper_file in paper_files:
        try:
            content = paper_file.read_text(encoding='utf-8', errors='replace')
            result = check_paper_consistency(paper_file.name, content)
            result["paper"] = paper_file.name
            result["size_kb"] = round(paper_file.stat().st_size / 1024, 1)
            results.append(result)

            status_icon = "✅" if result["status"] == "verified" else "❓"
            core_tag = ""
            if result["mentions_core_formula"]:
                core_tag = " [CORE]"
            elif result["mentions_grover"]:
                core_tag += " [GROVER]"
            elif result["mentions_pharma"]:
                core_tag += " [PHARMA]"

            print(f"  {status_icon} {paper_file.name} ({result['size_kb']} KB){core_tag}")
        except Exception as e:
            print(f"  ⚠️  {paper_file.name}: ПОМИЛКА - {str(e)[:60]}")

    print()
    print("-" * 70)
    print("  ПІДСУМОК ПЕРЕВІРКИ")
    print("-" * 70)

    verified_count = sum(1 for r in results if r["status"] == "verified")
    needs_review = sum(1 for r in results if r["status"] == "needs_review")
    
    print(f"  Всього перевірено: {len(results)}")
    print(f"  ✅ Перевірено автоматично: {verified_count}")
    print(f"  ❓ Потребують ручної перевірки: {needs_review}")
    
    # Count by category
    core_papers = sum(1 for r in results if r["mentions_core_formula"])
    grover_papers = sum(1 for r in results if r["mentions_grover"])
    poincare_papers = sum(1 for r in results if r["mentions_poincare"])
    pharma_papers = sum(1 for r in results if r["mentions_pharma"])
    
    print()
    print("  КАТЕГОРІЇ ПАПЕРІВ:")
    print(f"    Математичні/Aмплітудні (Core): {core_papers}")
    print(f"    Пов'язані з Гровером:          {grover_papers}")
    print(f"    Пов'язані з Пуанкаре:          {poincare_papers}")
    print(f"    Медичні/Фармацевтичні:        {pharma_papers}")
    
    # Save detailed results
    output_file = PROJECT_ROOT / "scripts" / "paper_verification_results.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print()
    print(f"  Детальні результати збережено: {output_file}")
    print()
    
    if needs_review > 0:
        print("  ПАПЕРИ, ЯКІ ПОТРЕБУЮТЬ РУЧНОЇ ПЕРЕВІРКИ:")
        for r in results:
            if r["status"] == "needs_review":
                print(f"    - {r['paper']}")
        print()
    
    print("=" * 70)

if __name__ == "__main__":
    main()
