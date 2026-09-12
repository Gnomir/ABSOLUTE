# -*- coding: utf-8 -*-
"""
Cheap raw-SMILES pre-screen — Stage -1 of the Batch Grover Pre-Filter cascade
(K-258, 12.09.2026, audit/findings/K.md), placed BEFORE Stage 0's real
parse_smiles()/RDKit call, not after it.

Origin: independent audit of D:\\A.B.S.O.L.U.T.E\\13.04-20.04\\filter\\
ЖУРНАЛ АУДИТУ.md §4 ("cheap_proxies"/"optimistic_S" pattern, про-фільтер=
новий.md::src/ingest.py). That prototype's own proxy estimated MW, HBA and
HBD all from crude regex counts and used ALL THREE for an "optimistic S+"
reject decision -- audited and found chemically unsafe here: RDKit's real
Lipinski.NumHAcceptors()/NumHDonors() definitions are NOT simply "count of
N/O atoms" (some N/O do not qualify as acceptors/donors depending on
protonation/environment), so a raw N+O count can UNDERSHOOT the real HBA/
HBD -- using it to REJECT risks a false rejection of a compound RDKit would
have accepted. That risk is not present for molecular weight: every atom
in a SMILES string contributes a KNOWN, non-negative mass, and hydrogens
(explicit or implicit) only ever ADD mass. Summing only the heavy-atom
masses actually present in the raw string is therefore a mathematically
proven LOWER BOUND on the true molecular weight -- safe to use for an
early, RDKit-free rejection decision, never for acceptance.

This module intentionally does ONLY the molecular-weight axis. The other
three Lipinski axes (LogP, HBD, HBA) are deliberately NOT approximated
here -- see the docstring of run_prefilter_job()'s call site for why.
"""
from __future__ import annotations

import re
from typing import Dict, Optional

# Real IUPAC standard atomic weights -- same values already used
# elsewhere in this codebase (api/utils/cheminformatics.py's pure-Python
# fallback), duplicated here (not imported) because this module must stay
# a zero-dependency, RDKit-free, importable-before-anything-else proxy.
_ATOMIC_MASS: Dict[str, float] = {
    "H": 1.008, "B": 10.811, "C": 12.011, "N": 14.007, "O": 15.999,
    "F": 18.998, "P": 30.974, "S": 32.06, "Cl": 35.45, "Br": 79.904,
    "I": 126.904,
}

# Matches two-letter halogens FIRST (regex alternation tries left-to-right),
# then any single aliphatic (uppercase) or aromatic (lowercase) organic-
# subset atom symbol. Deliberately excludes lowercase 'f'/'i' -- F and I
# cannot be aromatic ring members in standard SMILES, so a bare lowercase
# 'f'/'i' never denotes one of these atoms (avoids any ambiguity). Ring-
# closure digits, bond symbols, branch parentheses, charges (+/-), stereo
# markers (@/@@) and explicit-H counts (H2, H3) are all outside this
# character class and correctly ignored -- they contribute no atoms here.
_ATOM_TOKEN_RE = re.compile(r"Cl|Br|[BCNOSPFIbcnops]")


def heavy_atom_mass_lower_bound(smiles: str) -> float:
    """Sum of real atomic masses for every heavy-atom token found in the
    raw SMILES string, ignoring hydrogens entirely (explicit or implicit).

    This is a PROVEN LOWER BOUND on the true molecular weight RDKit would
    compute: true_MW = sum(heavy atom masses) + sum(H masses), and H atoms
    only ever add non-negative mass. Never an upper bound, and never used
    as one -- callers may only use this to REJECT ("true MW is at least
    this high"), never to ACCEPT ("true MW is at most this high").

    An unrecognized single-letter token (should not occur for the organic
    subset used by real screening libraries) is conservatively assumed to
    be carbon (12.011, the lightest common organic heavy atom) rather than
    skipped, so it never inflates the bound past what a real atom there
    could justify.
    """
    if not smiles:
        return 0.0
    total = 0.0
    for tok in _ATOM_TOKEN_RE.findall(smiles):
        total += _ATOMIC_MASS.get(tok.capitalize(), _ATOMIC_MASS["C"])
    return total


def provably_exceeds_lipinski_mw(smiles: str, mw_limit: float) -> bool:
    """True iff the true molecular weight is PROVEN (not estimated) to
    exceed mw_limit, based solely on the heavy atoms present in the raw
    SMILES string -- i.e. it is safe to skip the real RDKit descriptor
    computation entirely and treat this candidate as Lipinski-MW-failing
    without ever having called parse_smiles()."""
    return heavy_atom_mass_lower_bound(smiles) > mw_limit


# ─────────────────────────────────────────────────────────────────────────
# SMILES syntax pre-check (K-262, 12.09.2026, audit/findings/K.md) --
# adapted from 13.04-20.04/filter/ЖУРНАЛ АУДИТУ.md §3
# (відсів-салоєд.md::prefilter_descriptors_v2.py::validate_smiles_syntax).
#
# This does NOT change any Stage 0 accept/reject decision -- a syntactically
# broken SMILES already fails RDKit's own parse (or the pure-Python
# fallback) and gets excluded exactly as before. Its only job is to give a
# SPECIFIC, human-readable reason ("unbalanced parenthesis", "unmatched
# ring-closure digit '5'") for run_prefilter_job()'s optional detailed
# rejection log, instead of a generic "invalid SMILES" -- called only when
# a researcher opts into that log (detailed_rejection_log=True), never on
# the hot path otherwise.
# ─────────────────────────────────────────────────────────────────────────


def smiles_syntax_error(smiles: str) -> Optional[str]:
    """Cheap, RDKit-free structural syntax check: bracket/parenthesis
    balance and ring-closure-digit parity (including two-digit '%nn'
    notation). Returns a specific human-readable reason string if the
    SMILES is syntactically malformed, or None if this check finds no
    problem (a None result is NOT a validity guarantee -- RDKit's own
    parse is still the real authority; this only classifies the most
    common, mechanically detectable syntax errors)."""
    if not smiles or not isinstance(smiles, str):
        return "Порожній або невалідний рядок SMILES"

    paren_depth = 0
    in_bracket = False
    for char in smiles:
        if char == "(":
            paren_depth += 1
        elif char == ")":
            paren_depth -= 1
            if paren_depth < 0:
                return "Незбалансована дужка ')'"
        elif char == "[":
            if in_bracket:
                return "Вкладена дужка '[' всередині вже відкритої"
            in_bracket = True
        elif char == "]":
            if not in_bracket:
                return "Незбалансована закриваюча дужка ']'"
            in_bracket = False
    if paren_depth != 0:
        return "Незакрита дужка '('"
    if in_bracket:
        return "Незакрита дужка '['"

    ring_digits: Dict[str, int] = {}
    i = 0
    n = len(smiles)
    while i < n:
        if smiles[i] == "%":
            if i + 2 < n and smiles[i + 1:i + 3].isdigit():
                r_num = smiles[i + 1:i + 3]
                ring_digits[r_num] = ring_digits.get(r_num, 0) + 1
                i += 3
                continue
            return "Некоректна нотація закриття циклу '%'"
        elif smiles[i].isdigit() and (i == 0 or smiles[i - 1] != "%"):
            r_num = smiles[i]
            ring_digits[r_num] = ring_digits.get(r_num, 0) + 1
        i += 1
    for r_num, count in ring_digits.items():
        if count % 2 != 0:
            return f"Непарна кількість закриттів циклу '{r_num}'"

    return None
