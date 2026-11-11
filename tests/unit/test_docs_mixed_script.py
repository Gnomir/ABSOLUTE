# -*- coding: utf-8 -*-
"""Lexical gate for the Ukrainian documentation surface (ISS-102).

WHY THIS EXISTS
---------------
Every prose document in this repository is Ukrainian, while the identifiers it
cites are Latin (``grep``, ``RDKit``, ``compute``). A single Latin character
substituted inside a Cyrillic word -- or the reverse -- is invisible on screen:
``aспірин`` reads exactly like ``аспірин``, and ``РДKit`` reads exactly like
``RDKit``. Measured 11.11.2026: 41 such defects were live across 5 documents,
including a drug name (``iматиніб``), a library name (``РДKit``) and a stray
HEBREW LETTER DALET inside ``екіדистантних``.

The consequence is not cosmetic. ``audit/findings/K.md`` exists to be grepped
before a new investigation is opened (``docs/AGENT_ONBOARDING_PIPELINE.md``
Етап 1.2 / Етап 3). A drug or library name spelled with one letter from the
wrong script is unreachable by that grep, so the journal silently stops
answering the question it was written to answer.

RULE 1 -- a Latin run glued directly to a Cyrillic run (no separator) is a
defect, unless the Latin run is an all-caps technical token (``ДСТУ`` + ``ISO``)
or is allow-listed below. One letter is enough: a >=2-letter threshold would
have passed ``aспірин`` and ``живa``.

RULE 2 -- the corpus is Ukrainian + Latin terms + Greek for the mathematics
(ε, θ, φ, μ). Any Han/Kana/Hangul/Arabic/Hebrew/Thai codepoint is an IME stray
or a paste from a scraped page. RULE 1 cannot see those.

The concept of a lexical gate is taken from the sibling CORE project's
``tools/cic_doc_glyphscan.py``; this implementation and its target list are
written for this repository.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

# UA-prose surface under the gate. A document outside this list is exactly how
# the 41 defects shipped past review, so additions belong here, not elsewhere.
TARGETS = (
    "CLAUDE.md",
    "docs/RULES.md",
    "docs/ENGINEERING_GUIDE.md",
    "docs/WORK_DISCIPLINE.md",
    "docs/AGENT_ONBOARDING_PIPELINE.md",
    "docs/TESTING.md",
    "docs/ROADMAP_PHASES.md",
    "docs/ISSUES_JOURNAL.md",
    "docs/ARCHITECTURE.md",
    "docs/LAB_INTEGRATION_GUIDE.md",
    "docs/papers/PAPER_DOCTORAL_VERIFIABLE_SUFFICIENCY_2026.md",
    "docs/reports/МЕДИЦИНА_ПОВНИЙ_НАУКОВИЙ_РЕФЕРАТ_2026.md",
    "audit/findings/K.md",
    # Commercial deliverables: a reader pays for these, so an invisible
    # defect here costs more than anywhere else in the corpus.
    "docs/business/guide/WHERE_FLOAT64_GOES_BLIND.md",
    "docs/business/guide/POST_FUNNEL.md",
)

_CYR = r"Ѐ-ӿ"
_LAT = r"A-Za-z"
_WORD = re.compile(f"[{_CYR}{_LAT}'’]+")
_GLUED = re.compile(f"(?:[{_CYR}][{_LAT}]|[{_LAT}][{_CYR}])")
# Han, Kana, Hangul, Arabic, Hebrew, Thai. Greek is deliberately absent: the
# mathematics of this project is written with ε/θ/φ/μ.
_FOREIGN = re.compile(
    r"[一-鿿぀-ヿ가-힯"
    r"؀-ۿ֐-׿฀-๿]"
)
# Words where a glued mix is intentional. Empty on purpose: every entry is a
# licence to ship an invisible defect, so one is added only with a reason.
ALLOW: frozenset[str] = frozenset()


def _is_defect(word: str) -> bool:
    if word in ALLOW:
        return False
    latin = "".join(ch for ch in word if "A" <= ch <= "z" and ch.isalpha())
    # ДСТУISO-style: an all-caps Latin acronym glued to Cyrillic is a token.
    return not (len(latin) >= 2 and latin.isupper())


def scan(text: str, origin: str) -> list[str]:
    """Return a human-readable defect line per violation found in *text*."""
    found: list[str] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        for match in _WORD.finditer(line):
            word = match.group(0)
            if _GLUED.search(word) and _is_defect(word):
                latin = sorted({ch for ch in word if "A" <= ch <= "z" and ch.isalpha()})
                found.append(
                    f"{origin}:{lineno} RULE1 «{word}» "
                    f"(latin: {', '.join(unicodedata.name(c) for c in latin)})"
                )
        for match in _FOREIGN.finditer(line):
            ch = match.group(0)
            found.append(
                f"{origin}:{lineno} RULE2 U+{ord(ch):04X} "
                f"{unicodedata.name(ch, '?')} in: {line.strip()[:70]}"
            )
    return found


@pytest.mark.parametrize("rel", TARGETS)
def test_document_has_no_mixed_script_defect(rel: str) -> None:
    path = REPO / rel
    assert path.is_file(), (
        f"{rel} is under the lexical gate but missing — either restore it or "
        f"remove it from TARGETS deliberately (a vanished target must not "
        f"silently reduce coverage)."
    )
    defects = scan(path.read_text(encoding="utf-8"), rel)
    assert not defects, "mixed-script defects:\n  " + "\n  ".join(defects)


def test_gate_is_not_vacuous() -> None:
    """The gate must detect the exact defects measured on 11.11.2026.

    Without this, shrinking TARGETS or loosening the rules would turn the
    gate green by making it blind — the failure mode of a guard nobody reads
    (ISS-082).
    """
    assert TARGETS, "TARGETS is empty — the gate would pass vacuously"
    real = (
        "aспірин",            # Latin a inside a drug name
        "РДKit",              # Cyrillic РД inside a library name
        "iматиніб",           # Latin i inside a drug name
        "закомiченому",       # Latin i mid-word
        "живa",               # single trailing Latin a
        "екіדистантних",  # HEBREW DALET (RULE 2)
    )
    for word in real:
        assert scan(word, "probe"), f"gate blind to a real defect: {word!r}"


def test_gate_accepts_legitimate_prose() -> None:
    """No false positives on the real writing conventions of this corpus."""
    clean = (
        "Запускати через `grep` і `RDKit`, режим WASM-SIMD, формула cos²(2εθ).",
        "Порог θ = arcsin(√(M/2^N)) для N ≤ 53, інакше log-scalar.",
        "Docker-контейнер absolute-api на :8000, Postgres на :5432.",
        "Похибка ≤ 10⁻¹² (φ-еквідистантних вузлів), μ та ε у межах.",
        "ДСТУISO-токен лишається дозволеним.",
    )
    for line in clean:
        assert not scan(line, "probe"), f"false positive on: {line!r}"
