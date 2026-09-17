"""
Cheminformatics — SMILES descriptor calculator for A.B.S.O.L.U.T.E.

Triple-core strategy (K-272, 13.09.2026, audit/findings/K.md, Фаза 1):
  Core A — RDKit (exact, if installed) -- single-lookup priority (parse_smiles())
  Core C — Rust native extension (core/native_extension/src/cheminformatics.rs)
           -- one batched FFI call, Rayon-parallel internally; real RDKit
           HBD/HBA SMARTS + Wildman-Crippen LogP (incl. H-atom contributions)
           ported to Rust, measured on a 2000-real-compound sample vs RDKit:
           MW 94.4%/HBD 99.3%/HBA 93.8%/rot_bonds 97.5% exact, LogP mean abs
           error 0.28 (vs the old Core B approximation's 1.20). Batch-call
           priority (parse_smiles_batch()) -- ~31-39x vs RDKit's per-compound
           GIL-bound sequential loop, the real bottleneck this phase targets.
  Core B — pure-Python SMILES parser (zero deps, last-resort fallback when
           neither RDKit nor the native extension is available)

Returns MW, LogP, HBD, HBA, RotBonds for any SMILES string.
Invalid input → error dict, never raises.

Author: Inventor Mironov Mykhailo Viktorovych
"""
from __future__ import annotations

import os
import re
import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)

# ── Atomic masses (IUPAC 2021) ────────────────────────────────────────────────
_MASS: Dict[str, float] = {
    "H": 1.00794, "C": 12.011,  "N": 14.007, "O": 15.999,
    "F": 18.998,  "P": 30.974,  "S": 32.065, "Cl": 35.453,
    "Br": 79.904, "I": 126.904, "B": 10.811, "Si": 28.086,
    "Se": 78.971, "Na": 22.990, "K": 39.098, "Ca": 40.078,
    "Mg": 24.305, "Fe": 55.845, "Zn": 65.38,
}

# ── Standard valence table ────────────────────────────────────────────────────
_VALENCE: Dict[str, int] = {
    "C": 4, "N": 3, "O": 2, "S": 2, "P": 3,
    "F": 1, "Cl": 1, "Br": 1, "I": 1, "B": 3,
    "Si": 4, "Se": 2,
}

# ── Simplified Wildman-Crippen LogP contributions ─────────────────────────────
_LOGP: Dict[str, float] = {
    "C_ar":  0.1441,   # aromatic carbon
    "C_al":  0.1581,   # aliphatic carbon
    "C_co": -0.0516,   # carbonyl carbon (bonded to =O)
    "N":    -0.2035,
    "O_oh": -0.2148,   # hydroxyl / NH
    "O_et":  0.1245,   # ether / ester O without H
    "O_co": -0.0867,   # carbonyl O (=O)
    "S":     0.4476,
    "F":     0.4202,
    "Cl":    0.6895,
    "Br":    0.8456,
    "I":     0.8857,
}

_TWO_CHAR_ELEMENTS = {
    "Cl", "Br", "Si", "Se", "Na", "Ca", "Mg", "Fe",
    "Zn", "Cu", "Co", "Ni", "Mn", "Al", "As", "Sn",
}

# Uppercase atom letters valid OUTSIDE square brackets in organic SMILES
_VALID_OUTER_UPPER = frozenset("BCFINOPS")

# Lowercase aromatic atoms valid OUTSIDE square brackets
_VALID_OUTER_LOWER = frozenset("bcnops")

def _validate_smiles_charset(smiles: str) -> Optional[str]:
    """
    Return an error string if smiles contains characters impossible in valid SMILES,
    or None if the string passes the charset check.

    Checks outside bracket content only (bracket atoms may use any element symbol).
    """
    # Remove bracket atoms [...]
    outer = re.sub(r'\[[^\]]*\]', '', smiles)

    i = 0
    while i < len(outer):
        c = outer[i]

        # Special SMILES chars — always valid outside brackets
        if c in "()=#-+:.~/\\@%\n\r\t ":
            i += 1
            continue

        if c.isdigit():
            i += 1
            continue

        if c.isupper():
            # Check two-char element first
            two = outer[i:i+2]
            if two in _TWO_CHAR_ELEMENTS:
                i += 2
                continue
            # Valid single-char uppercase
            if c in _VALID_OUTER_UPPER:
                i += 1
                continue
            # H is valid in explicit-H SMILES (e.g. [H]O[H] → handled above, but also OHO)
            if c == "H":
                i += 1
                continue
            # Anything else (A, D, E, G, J, K, L, M, Q, R, T, U, V, W, X, Y, Z)
            return (
                f"Invalid SMILES: character '{c}' at position {i} "
                f"is not a valid SMILES atom symbol in '{smiles}'"
            )

        if c.islower():
            if c in _VALID_OUTER_LOWER:
                i += 1
                continue
            # lowercase Cl → 'l' follows 'C', already consumed by two-char check;
            # 'r' after 'B' same. Standalone lowercase invalid.
            return (
                f"Invalid SMILES: character '{c}' at position {i} "
                f"is not a valid aromatic atom symbol in '{smiles}'"
            )

        # Underscore, punctuation, etc.
        return (
            f"Invalid SMILES: illegal character '{c}' at position {i} "
            f"in '{smiles}'"
        )

    return None  # all chars are valid


# ─────────────────────────────────────────────────────────────────────────────
# Core A — RDKit (exact values)
# ─────────────────────────────────────────────────────────────────────────────

def _rdkit_descriptors(smiles: str) -> Optional[Dict[str, Any]]:
    """Try RDKit. Returns None if RDKit not installed."""
    try:
        from rdkit import Chem
        from rdkit.Chem import Descriptors, rdMolDescriptors

        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            return {
                "smiles": smiles, "error": f"Invalid SMILES (RDKit): '{smiles}'",
                "mw": None, "logp": None, "hbd": None, "hba": None,
                "rot_bonds": None, "formula": None, "engine": "rdkit",
            }
        return {
            "smiles": smiles,
            # 2026-08-19: was Descriptors.ExactMolWt(mol) -- that's the
            # MONOISOTOPIC mass (most-abundant-isotope atomic weights, e.g.
            # aspirin=180.0423), not the standard "molecular weight" used
            # throughout pharma/Lipinski scoring (average atomic weights,
            # e.g. aspirin=180.159 -- matches PubChem's listed MW and this
            # module's own _MASS table above, which already uses average
            # weights correctly). Live-verified: the two only agree to ~3
            # sig figs for small molecules and diverge further as atom
            # count grows, which matters here specifically because
            # api/routes/pharma_chem_validate.py's _lipinski_validation()
            # thresholds this value at MW<=500 -- a systematically
            # under-reported MW could misclassify real compounds near that
            # boundary as Lipinski-compliant when they are not.
            "mw":        round(Descriptors.MolWt(mol), 4),
            "logp":      round(Descriptors.MolLogP(mol), 4),
            "hbd":       rdMolDescriptors.CalcNumHBD(mol),
            "hba":       rdMolDescriptors.CalcNumHBA(mol),
            "rot_bonds": rdMolDescriptors.CalcNumRotatableBonds(mol),
            "formula":   rdMolDescriptors.CalcMolFormula(mol),
            "engine":    "rdkit",
            "error":     None,
        }
    except ImportError:
        return None
    except Exception as exc:
        logger.warning("RDKit error for '%s': %s", smiles, exc)
        return None


# ─────────────────────────────────────────────────────────────────────────────
# Core B — pure-Python SMILES parser
# ─────────────────────────────────────────────────────────────────────────────

class _SMILESParser:
    """
    Character-by-character SMILES parser.
    Tracks atoms, bonds, ring closures, and branches.
    No external dependencies.
    """

    def __init__(self, smiles: str):
        self.smiles = smiles
        self.atoms: List[Dict] = []
        self.bonds: List[tuple] = []   # (atom_i, atom_j, bond_order)
        self._stack: List[Optional[int]] = []
        self._ring_open: Dict[str, int] = {}
        self._pending_bond: Optional[str] = None
        self._prev: Optional[int] = None

    # ── public ────────────────────────────────────────────────────────────────

    def parse(self) -> bool:
        s = self.smiles
        i = 0
        while i < len(s):
            c = s[i]

            if c == "(":
                self._stack.append(self._prev)
                i += 1
                continue

            if c == ")":
                self._prev = self._stack.pop() if self._stack else None
                i += 1
                continue

            if c in "-=#:.~/\\":
                self._pending_bond = c
                i += 1
                continue

            # ring closure %nn
            if c == "%" and i + 2 < len(s):
                self._close_ring(s[i+1:i+3])
                i += 3
                continue

            if c.isdigit():
                self._close_ring(c)
                i += 1
                continue

            # dot — disconnect; treat as reset
            if c == ".":
                self._prev = None
                i += 1
                continue

            if c == "[":
                try:
                    end = s.index("]", i)
                except ValueError:
                    return False
                self._add_atom(self._parse_bracket(s[i+1:end]))
                i = end + 1
                continue

            # aromatic organic atom (lowercase)
            if c in "cnops":
                self._add_atom({
                    "symbol": c.upper(), "aromatic": True,
                    "in_bracket": False, "h_count": None, "charge": 0,
                })
                i += 1
                continue

            # two-char element
            if i + 1 < len(s):
                two = s[i:i+2]
                if two in _TWO_CHAR_ELEMENTS:
                    self._add_atom({
                        "symbol": two, "aromatic": False,
                        "in_bracket": False, "h_count": None, "charge": 0,
                    })
                    i += 2
                    continue

            # single-char uppercase organic subset
            if c.isupper():
                self._add_atom({
                    "symbol": c, "aromatic": False,
                    "in_bracket": False, "h_count": None, "charge": 0,
                })
                i += 1
                continue

            i += 1  # skip unrecognised
        return bool(self.atoms)

    # ── helpers ───────────────────────────────────────────────────────────────

    def _add_atom(self, atom: dict):
        idx = len(self.atoms)
        self.atoms.append(atom)
        if self._prev is not None:
            self.bonds.append((self._prev, idx, self._bond_order(self._pending_bond)))
        self._pending_bond = None
        self._prev = idx

    def _close_ring(self, label: str):
        if label in self._ring_open:
            j = self._ring_open.pop(label)
            self.bonds.append((j, self._prev, self._bond_order(self._pending_bond)))
        else:
            self._ring_open[label] = self._prev
        self._pending_bond = None

    @staticmethod
    def _bond_order(sym: Optional[str]) -> int:
        return {"=": 2, "#": 3, ":": 1}.get(sym, 1)

    @staticmethod
    def _parse_bracket(inner: str) -> dict:
        i = 0
        # skip isotope digits
        while i < len(inner) and inner[i].isdigit():
            i += 1

        symbol = "X"
        aromatic = False

        if i < len(inner):
            if inner[i].islower():
                symbol = inner[i].upper()
                aromatic = True
                i += 1
            elif inner[i].isupper():
                symbol = inner[i]
                i += 1
                if i < len(inner) and inner[i].islower():
                    symbol += inner[i]
                    i += 1

        # Skip chirality markers (@ or @@) before the H-count field -- e.g.
        # [C@H] (one @), [C@@H] (two @). Without this, a chiral atom's '@'
        # occupies the position checked for 'H' below and the real explicit
        # H is silently missed (found live, K-272: nicotine
        # "CN1CCC[C@H]1c1cccnc1" gave MW=161.227 here vs real RDKit
        # MW=162.236, off by exactly one H atom's mass).
        while i < len(inner) and inner[i] == "@":
            i += 1

        h_count = 0
        if i < len(inner) and inner[i] == "H":
            i += 1
            if i < len(inner) and inner[i].isdigit():
                h_count = int(inner[i])
                i += 1
            else:
                h_count = 1

        charge = 0
        if i < len(inner) and inner[i] in "+-":
            sign = 1 if inner[i] == "+" else -1
            i += 1
            if i < len(inner) and inner[i].isdigit():
                charge = sign * int(inner[i])
            else:
                charge = sign

        return {
            "symbol": symbol, "aromatic": aromatic,
            "in_bracket": True, "h_count": h_count, "charge": charge,
        }


def _implicit_h(symbol: str, valence_sum: int, aromatic: bool) -> int:
    """Calculate implicit H count from standard valence minus bond-order sum."""
    std = _VALENCE.get(symbol, 0)
    if aromatic:
        std = max(std - 1, 0)
    return max(std - valence_sum, 0)


def _ring_bond_indices(n_atoms: int, bonds: List[tuple]) -> set:
    """
    Return set of bond indices that are part of a ring.
    A bond i-j is a ring bond iff there exists another path from i to j
    when that bond is removed.  O(B * (V+B)) — fine for typical molecules.
    """
    adj: List[List[tuple]] = [[] for _ in range(n_atoms)]
    for bi, (i, j, _) in enumerate(bonds):
        adj[i].append((j, bi))
        adj[j].append((i, bi))

    ring_bonds: set = set()
    for bi, (src, dst, _) in enumerate(bonds):
        # BFS from src to dst, skipping bond bi
        visited = {src}
        queue = [src]
        found = False
        while queue and not found:
            curr = queue.pop(0)
            for nb, bni in adj[curr]:
                if bni == bi:
                    continue
                if nb == dst:
                    found = True
                    break
                if nb not in visited:
                    visited.add(nb)
                    queue.append(nb)
        if found:
            ring_bonds.add(bi)
    return ring_bonds


def _pure_python_descriptors(smiles: str) -> Dict[str, Any]:
    """Pure-Python descriptor calculation (Core B)."""
    parser = _SMILESParser(smiles)
    if not parser.parse() or not parser.atoms:
        return {
            "smiles": smiles,
            "error": f"Invalid SMILES: could not parse '{smiles}'",
            "mw": None, "logp": None, "hbd": None,
            "hba": None, "rot_bonds": None, "formula": None,
            "engine": "pure_python",
        }

    atoms = parser.atoms
    bonds = parser.bonds
    n = len(atoms)

    # ── valence sums (sum of bond orders per atom) ───────────────────────────
    val = [0] * n
    for i, j, order in bonds:
        val[i] += order
        val[j] += order

    # ── resolve implicit H for each atom ─────────────────────────────────────
    full: List[Dict] = []
    for idx, a in enumerate(atoms):
        if a["in_bracket"]:
            h = a["h_count"]
        else:
            h = _implicit_h(a["symbol"], val[idx], a["aromatic"])
        full.append({**a, "h": h})

    # ── MW & formula ─────────────────────────────────────────────────────────
    counts: Dict[str, int] = {}
    mw = 0.0
    for a in full:
        sym = a["symbol"]
        h   = a["h"]
        mw += _MASS.get(sym, 0.0) + h * _MASS["H"]
        counts[sym] = counts.get(sym, 0) + 1
        if h:
            counts["H"] = counts.get("H", 0) + h

    def _build_formula(c: Dict[str, int]) -> str:
        order = ["C", "H"] + sorted(k for k in c if k not in ("C", "H"))
        parts = []
        for e in order:
            cnt = c.get(e, 0)
            if cnt == 1:
                parts.append(e)
            elif cnt > 1:
                parts.append(f"{e}{cnt}")
        return "".join(parts)

    formula = _build_formula(counts)

    # ── HBD: O or N with at least one H ──────────────────────────────────────
    hbd = sum(1 for a in full if a["symbol"] in ("O", "N") and a["h"] > 0)

    # ── HBA: all O and N atoms (Lipinski definition) ──────────────────────────
    hba = sum(1 for a in full if a["symbol"] in ("O", "N"))

    # ── degree (bond count, not order) ───────────────────────────────────────
    degree = [0] * n
    for i, j, _ in bonds:
        degree[i] += 1
        degree[j] += 1

    # ── ring bond detection ──────────────────────────────────────────────────
    ring_bi = _ring_bond_indices(n, bonds)

    # ── rotatable bonds ───────────────────────────────────────────────────────
    rot_bonds = 0
    for bi, (i, j, order) in enumerate(bonds):
        if order != 1:
            continue                  # skip double/triple/aromatic bonds
        if bi in ring_bi:
            continue                  # skip ring bonds
        if degree[i] <= 1 or degree[j] <= 1:
            continue                  # skip terminal bonds (CH3, OH, ...)
        rot_bonds += 1

    # ── simplified LogP (Wildman-Crippen fragments) ───────────────────────────
    # build a set of atom indices that are carbonyl-C (bonded to =O)
    carbonyl_c: set = set()
    for i, j, order in bonds:
        if order == 2:
            if atoms[i]["symbol"] == "C" and atoms[j]["symbol"] == "O":
                carbonyl_c.add(i)
            elif atoms[j]["symbol"] == "C" and atoms[i]["symbol"] == "O":
                carbonyl_c.add(j)

    logp = 0.0
    for idx, a in enumerate(full):
        sym = a["symbol"]
        if sym == "C":
            if a["aromatic"]:
                logp += _LOGP["C_ar"]
            elif idx in carbonyl_c:
                logp += _LOGP["C_co"]
            else:
                logp += _LOGP["C_al"]
        elif sym == "N":
            logp += _LOGP["N"]
        elif sym == "O":
            # Check if this O is the =O of a carbonyl
            is_carbonyl_o = any(
                (i == idx and order == 2) or (j == idx and order == 2)
                for i, j, order in bonds
            )
            if is_carbonyl_o:
                logp += _LOGP["O_co"]
            elif a["h"] > 0:
                logp += _LOGP["O_oh"]
            else:
                logp += _LOGP["O_et"]
        elif sym == "S":
            logp += _LOGP["S"]
        elif sym in ("F", "Cl", "Br", "I"):
            logp += _LOGP.get(sym, 0.5)

    return {
        "smiles":    smiles,
        "mw":        round(mw, 4),
        "logp":      round(logp, 3),
        "hbd":       hbd,
        "hba":       hba,
        "rot_bonds": rot_bonds,
        "formula":   formula,
        "engine":    "pure_python",
        "error":     None,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Core C — Rust native extension (K-272, 13.09.2026, audit/findings/K.md,
# Фаза 1) -- one batched FFI call, Rayon-parallel internally, real RDKit
# HBD/HBA SMARTS + Wildman-Crippen LogP (with H-atom contributions) ported
# to Rust, see core/native_extension/src/cheminformatics.rs module docstring
# for the full accuracy measurement (MW 94.4%/HBD 99.3%/HBA 93.8%/rot_bonds
# 97.5% exact vs real RDKit on a 2000-compound real sample; LogP mean abs
# error 0.28, down from the old pure-Python approximation's 1.20).
# ─────────────────────────────────────────────────────────────────────────────

def _native_descriptors_batch(smiles_list: List[str]) -> Optional[List[Dict[str, Any]]]:
    """
    Try the Rust native extension for a whole batch in one FFI call.
    Returns None (whole-batch fallback to RDKit/pure-Python) only when the
    extension itself isn't importable in this environment -- per-compound
    parse failures are returned as normal error dicts, same convention as
    _rdkit_descriptors()/_pure_python_descriptors().

    Runs this module's own charset/type guards first (same ones parse_smiles()
    applies) -- the Rust parser has no equivalent charset validation of its
    own, so an un-guarded call could silently misparse non-SMILES garbage
    (e.g. English words) as a string of one-letter atom symbols instead of
    rejecting it.
    """
    try:
        import omega_core_native as _native
    except ImportError:
        return None

    out: List[Optional[Dict[str, Any]]] = [None] * len(smiles_list)
    valid_idx: List[int] = []
    valid_smiles: List[str] = []
    _guard_none_fields = {
        "mw": None, "logp": None, "hbd": None, "hba": None,
        "rot_bonds": None, "formula": None,
        "ring_heavy_atoms": None, "total_heavy_atoms": None,
        "molecular_volume_angstrom3": None, "engine": None,
    }
    for i, smiles in enumerate(smiles_list):
        if not smiles or not isinstance(smiles, str):
            out[i] = {"smiles": str(smiles), "error": "Empty or non-string input", **_guard_none_fields}
            continue
        s = smiles.strip()
        if not re.search(r"[A-Za-z]", s):
            out[i] = {
                "smiles": s,
                "error": f"Invalid SMILES: no atom symbols found in '{s}'",
                **_guard_none_fields,
            }
            continue
        charset_err = _validate_smiles_charset(s)
        if charset_err:
            out[i] = {"smiles": s, "error": charset_err, **_guard_none_fields}
            continue
        valid_idx.append(i)
        valid_smiles.append(s)

    if valid_smiles:
        try:
            native_results = _native.parse_smiles_batch_native(valid_smiles)
        except Exception as exc:
            logger.warning("Native cheminformatics batch failed, falling back: %s", exc)
            return None
        for i, s, r in zip(valid_idx, valid_smiles, native_results):
            if r.get("error"):
                out[i] = {
                    "smiles": s, "error": r["error"],
                    "mw": None, "logp": None, "hbd": None,
                    "hba": None, "rot_bonds": None, "formula": None,
                    # K-275: ring descriptors folded into this same batch --
                    # see parse_smiles_batch()'s own docstring below.
                    "ring_heavy_atoms": None, "total_heavy_atoms": None,
                    "molecular_volume_angstrom3": None,
                    "engine": "rust_native",
                }
            else:
                out[i] = {
                    "smiles": s, "mw": r["mw"], "logp": r["logp"],
                    "hbd": r["hbd"], "hba": r["hba"], "rot_bonds": r["rot_bonds"],
                    "formula": r["formula"],
                    "ring_heavy_atoms": r["ring_heavy_atoms"],
                    "total_heavy_atoms": r["total_heavy_atoms"],
                    "molecular_volume_angstrom3": r["molecular_volume_angstrom3"],
                    "engine": "rust_native", "error": None,
                }

    return out  # type: ignore[return-value]


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────

def parse_smiles(smiles: str) -> Dict[str, Any]:
    """
    Calculate molecular descriptors from a SMILES string.

    Returns a dict with keys:
        smiles, mw, logp, hbd, hba, rot_bonds, formula, engine, error

    On invalid input: error key is set, numeric fields are None.
    Never raises an exception.

    Priority: RDKit (exact) → Rust native (Core C, K-272 -- fast + far more
    accurate than the pure-Python fallback) → pure-Python (zero deps, last
    resort when neither RDKit nor the native extension is available).
    """
    if not smiles or not isinstance(smiles, str):
        return {
            "smiles": str(smiles), "error": "Empty or non-string input",
            "mw": None, "logp": None, "hbd": None,
            "hba": None, "rot_bonds": None, "formula": None, "engine": None,
        }

    smiles = smiles.strip()

    if not re.search(r"[A-Za-z]", smiles):
        return {
            "smiles": smiles,
            "error": f"Invalid SMILES: no atom symbols found in '{smiles}'",
            "mw": None, "logp": None, "hbd": None,
            "hba": None, "rot_bonds": None, "formula": None, "engine": None,
        }

    # Fast charset guard — catches English words, underscores, etc.
    charset_err = _validate_smiles_charset(smiles)
    if charset_err:
        return {
            "smiles": smiles, "error": charset_err,
            "mw": None, "logp": None, "hbd": None,
            "hba": None, "rot_bonds": None, "formula": None, "engine": None,
        }

    try:
        rdkit = _rdkit_descriptors(smiles)
        if rdkit is not None:
            return rdkit
    except Exception as exc:
        logger.debug("RDKit fallback triggered: %s", exc)

    native = _native_descriptors_batch([smiles])
    if native is not None:
        return native[0]

    try:
        return _pure_python_descriptors(smiles)
    except Exception as exc:
        logger.error("Pure-Python parser failed for '%s': %s", smiles, exc)
        return {
            "smiles": smiles,
            "error": f"Internal parse error: {exc}",
            "mw": None, "logp": None, "hbd": None,
            "hba": None, "rot_bonds": None, "formula": None,
            "engine": "pure_python",
        }


def parse_smiles_batch(smiles_list: List[str]) -> List[Dict[str, Any]]:
    """
    Batch descriptor calculation. Returns list parallel to input.

    Priority: Rust native (K-272, Core C) -- one batched FFI call,
    Rayon-parallel internally, avoids RDKit's GIL-bound per-compound Python
    loop entirely (measured 2026-09-13: ~80-95k compounds/sec vs RDKit
    sequential's ~2.5k/sec on the same real library, ~31-39x). Falls back
    to a plain per-compound parse_smiles() loop (RDKit exact -> pure-Python)
    only when the native extension isn't importable in this environment.

    K-275 (14.09.2026): the native-engine path ALSO includes ring_heavy_
    atoms/total_heavy_atoms/molecular_volume_angstrom3 (the same fields
    compute_ring_descriptors() computes) -- free, since the Rust engine
    already builds the ring-bond set for rot_bonds. These 3 keys are
    None when the fallback (non-native) path is used; callers that need
    them unconditionally should still call compute_ring_descriptors()
    when these come back None (see api/utils/prefilter_jobs.py's hot
    loop for the exact pattern).
    """
    if not smiles_list:
        return []
    native = _native_descriptors_batch(smiles_list)
    if native is not None:
        return native
    return [parse_smiles(s) for s in smiles_list]


def compute_ring_descriptors(smiles: str) -> Dict[str, Any]:
    """
    Real ring/heavy-atom-count descriptors for
    core/entropic_tensor_prefilter.py's rigidity_factor (K-249/K-252
    follow-up, 11.09.2026, audit/findings/K.md) -- NOT already returned
    by parse_smiles() (mw/logp/hbd/hba/rot_bonds only).

    Dual-core, same convention as parse_smiles(): RDKit's real 2D ring
    perception when available (mol.GetRingInfo().AtomRings(), no 3D
    conformer needed -- ring membership is a graph property); pure-Python
    fallback reuses this module's own _ring_bond_indices() (already used
    by parse_smiles()'s rotatable-bond count) -- any atom that is an
    endpoint of a ring bond is a ring atom, real graph derivation, not a
    fabricated placeholder.

    molecular_volume_angstrom3 is a disclosed APPROXIMATION (volume ≈
    1.5 x MW), not a real 3D-embedded volume -- computing an actual
    volume needs conformer generation (ETKDG + force-field optimization),
    which is exactly the expensive downstream step this analytical
    pre-filter exists to avoid before running it on the reduced hit set.
    1.5 Å³/Da is a commonly-cited ballpark for drug-like organics
    (density ≈ 1.0-1.3 g/cm³); do not treat it as measured.
    """
    _VOLUME_PER_DALTON_ANGSTROM3 = 1.5

    try:
        from rdkit import Chem
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            # RDKit IS available and gave a definitive verdict -- trust it,
            # same convention as parse_smiles()/_rdkit_descriptors(): do
            # NOT fall through to the pure-Python path on a real "invalid"
            # (only fall through when RDKit itself isn't installed).
            return {
                "ring_heavy_atoms": None, "total_heavy_atoms": None,
                "molecular_volume_angstrom3": None, "engine": "rdkit",
                "error": f"Invalid SMILES (RDKit): '{smiles}'",
            }
        ring_atoms = set()
        for ring in mol.GetRingInfo().AtomRings():
            ring_atoms.update(ring)
        total_heavy = mol.GetNumHeavyAtoms()
        from rdkit.Chem import Descriptors
        mw = Descriptors.MolWt(mol)
        return {
            "ring_heavy_atoms": len(ring_atoms),
            "total_heavy_atoms": total_heavy,
            "molecular_volume_angstrom3": round(mw * _VOLUME_PER_DALTON_ANGSTROM3, 2),
            "engine": "rdkit",
            "error": None,
        }
    except ImportError:
        pass
    except Exception as exc:
        logger.debug("RDKit ring-descriptor fallback triggered for '%s': %s", smiles, exc)

    try:
        # K-249/K-252 fix: this pure-Python path must reject malformed
        # input the same way _pure_python_descriptors() does (found live
        # via a real test: "NOT_A_REAL_SMILES_!!!" partially "parsed" into
        # bogus atoms without this guard, silently returning a fabricated
        # non-error result instead of an honest error).
        charset_err = _validate_smiles_charset(smiles)
        if charset_err:
            return {
                "ring_heavy_atoms": None, "total_heavy_atoms": None,
                "molecular_volume_angstrom3": None, "engine": "pure_python",
                "error": charset_err,
            }
        parser = _SMILESParser(smiles)
        if not parser.parse() or not parser.atoms:
            return {
                "ring_heavy_atoms": None, "total_heavy_atoms": None,
                "molecular_volume_angstrom3": None, "engine": "pure_python",
                "error": f"Invalid SMILES: could not parse '{smiles}'",
            }
        n = len(parser.atoms)
        ring_bi = _ring_bond_indices(n, parser.bonds)
        ring_atom_idx: set = set()
        for bi in ring_bi:
            i, j, _order = parser.bonds[bi]
            ring_atom_idx.add(i)
            ring_atom_idx.add(j)

        val = [0] * n
        for i, j, order in parser.bonds:
            val[i] += order
            val[j] += order
        mw = 0.0
        for idx, a in enumerate(parser.atoms):
            h = a["h_count"] if a["in_bracket"] else _implicit_h(a["symbol"], val[idx], a["aromatic"])
            mw += _MASS.get(a["symbol"], 0.0) + h * _MASS["H"]

        return {
            "ring_heavy_atoms": len(ring_atom_idx),
            "total_heavy_atoms": n,
            "molecular_volume_angstrom3": round(mw * _VOLUME_PER_DALTON_ANGSTROM3, 2),
            "engine": "pure_python",
            "error": None,
        }
    except Exception as exc:
        logger.error("compute_ring_descriptors failed for '%s': %s", smiles, exc)
        return {
            "ring_heavy_atoms": None, "total_heavy_atoms": None,
            "molecular_volume_angstrom3": None, "engine": "pure_python",
            "error": f"Internal parse error: {exc}",
        }


# K-265 (12.09.2026, audit/findings/K.md): the real, named, industry-
# recognized RDKit FilterCatalogs -- not our own invention. Each is a
# real, literature-backed structural-alert set already bundled with
# RDKit (rdkit.Chem.FilterCatalog.FilterCatalogParams.FilterCatalogs),
# live-verified in this session to carry real entry counts and to match
# real test compounds (e.g. BRENK correctly flags a plain aliphatic
# aldehyde). Exposed as a researcher choice instead of only PAINS so a
# "яку саме методику відсіву застосувати" question has a real, honest
# answer grounded in what RDKit itself ships, not a fabricated taxonomy.
FILTER_CATALOGS: Dict[str, str] = {
    "PAINS": "Pan-Assay Interference Compounds (Baell & Holloway 2010, 480 патернів) -- вже реалізовано в K-259/K-263.",
    "BRENK": "Brenk et al. 2008 -- структурні алерти \"unwanted functionality\" (реактивні/токсичні групи), 105 патернів.",
    "NIH": "NIH-бібліотечні фільтри реактивних/небажаних груп, 180 патернів.",
    "ZINC": "Власний druglikeness-фільтр бази ZINC, 50 патернів.",
    "CHEMBL_Glaxo": "Історичний фільтр GlaxoSmithKline, зведений у ChEMBL, 55 патернів.",
    "CHEMBL_Dundee": "Історичний фільтр University of Dundee, зведений у ChEMBL, 105 патернів.",
    "CHEMBL_BMS": "Історичний фільтр Bristol-Myers Squibb, зведений у ChEMBL, 180 патернів.",
    "CHEMBL_Inpharmatica": "Історичний фільтр Inpharmatica, зведений у ChEMBL, 91 патерн.",
    "CHEMBL_LINT": "Історичний фільтр LINT, зведений у ChEMBL, 57 патернів.",
    "CHEMBL_MLSMR": "NIH Molecular Libraries Small Molecule Repository, зведений у ChEMBL, 116 патернів.",
    "CHEMBL_SureChEMBL": "Патентно-орієнтований фільтр SureChEMBL, зведений у ChEMBL, 166 патернів.",
}

_filter_catalog_cache: Dict[str, Any] = {}  # lazy singleton per catalog name -- compile once each


def _get_filter_catalog(catalog_name: str):
    if catalog_name not in _filter_catalog_cache:
        from rdkit.Chem import FilterCatalog
        params = FilterCatalog.FilterCatalogParams()
        cat_enum = getattr(FilterCatalog.FilterCatalogParams.FilterCatalogs, catalog_name)
        params.AddCatalog(cat_enum)
        _filter_catalog_cache[catalog_name] = FilterCatalog.FilterCatalog(params)
    return _filter_catalog_cache[catalog_name]


def compute_filter_catalog_alert(smiles: str, catalog_name: str = "PAINS") -> Dict[str, Any]:
    """
    Real SMARTS-substructure structural-alert check (K-259/K-265,
    audit/findings/K.md) against any of RDKit's real, named FilterCatalogs
    (see FILTER_CATALOGS above for the full list and provenance) -- RDKit's
    built-in FilterCatalog engine, the same one used for PAINS since K-259.

    This is a SEPARATE, ADDITIONAL signal by default -- it does not replace
    or modify api/routes/pharma.py::_pains_alert()'s existing property-based
    behavior anywhere it's already used (pharma screening, the prefilter
    cascade's Stage 0 gate). It exists to give a researcher the real
    substructure-match verdict ALONGSIDE the cheaper property-based one, so
    they can judge for themselves when the two disagree, exactly the case
    found in K-254/K-256: gefitinib (real, approved EGFR inhibitor) trips
    the property-based REACTIVE_ELECTROPHILE band but is PAINS-SMARTS-clean.

    Unlike parse_smiles()/compute_ring_descriptors(), there is no pure-
    Python fallback here -- matching real literature SMARTS patterns
    without RDKit's substructure-matching engine would mean reimplementing
    a subgraph isomorphism matcher from scratch, which is exactly the kind
    of "looks like real chemistry, isn't" trap already found and flagged
    in independent audits of this project's own draft materials (see
    13.04-20.04/filter/ЖУРНАЛ АУДИТУ.md §2, §4 -- naive substring/regex
    "SMARTS" matching). When RDKit is unavailable, this returns an honest
    "unavailable" status, never a fabricated verdict.

    Also returns `matched_atom_indices` (K-263) -- the real molecule-atom
    indices (RDKit's own FilterCatalogEntry.GetFilterMatches()) that make
    up the matched substructure, so a caller can highlight exactly where
    the alert motif sits on the 2D depiction (see render_structure_2d()'s
    highlight_atoms param) instead of only showing a text label. Empty
    list when type != "<CATALOG>_MATCH". Live-verified on EGCG against
    PAINS: [10, 11, 12, 13, 14, 15, 16, 18] for its "catechol_A(92)" match.
    """
    if catalog_name not in FILTER_CATALOGS:
        return {"available": True, "type": None, "description": None,
                "error": f"Unknown filter catalog: '{catalog_name}'", "matched_atom_indices": []}

    try:
        from rdkit import Chem
    except ImportError:
        return {"available": False, "type": None, "description": None,
                "error": "RDKit not installed -- no pure-Python SMARTS matcher exists for this check",
                "matched_atom_indices": []}

    try:
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            return {"available": True, "type": None, "description": None,
                    "error": f"Invalid SMILES (RDKit): '{smiles}'", "matched_atom_indices": []}
        catalog = _get_filter_catalog(catalog_name)
        entry = catalog.GetFirstMatch(mol)
        if entry is None:
            return {"available": True, "type": "NONE", "description": None, "error": None,
                    "matched_atom_indices": []}
        atom_indices = sorted({pair[1] for match in entry.GetFilterMatches(mol) for pair in match.atomPairs})
        return {"available": True, "type": f"{catalog_name}_MATCH",
                "description": entry.GetDescription(), "error": None,
                "matched_atom_indices": atom_indices}
    except Exception as exc:
        logger.error("compute_filter_catalog_alert(%s) failed for '%s': %s", catalog_name, smiles, exc)
        return {"available": True, "type": None, "description": None,
                "error": f"Internal error: {exc}", "matched_atom_indices": []}


def compute_smarts_pains_alert(smiles: str) -> Dict[str, Any]:
    """K-259/K-263: real SMARTS-substructure PAINS check -- thin wrapper
    over compute_filter_catalog_alert(smiles, "PAINS") kept for backward
    compatibility (existing callers/tests expect type == "PAINS_SMARTS_MATCH",
    not the generic "PAINS_MATCH" the K-265 generalization would otherwise
    produce)."""
    result = compute_filter_catalog_alert(smiles, "PAINS")
    if result.get("type") == "PAINS_MATCH":
        result = {**result, "type": "PAINS_SMARTS_MATCH"}
    return result


# ─────────────────────────────────────────────────────────────────────────────
# 2D structure rendering (RDKit only — no pure-Python equivalent exists for
# molecular layout/depiction, unlike the descriptor dual-core above)
# ─────────────────────────────────────────────────────────────────────────────

def render_structure_2d(smiles: str, fmt: str = "png",
                         width: int = 400, height: int = 400,
                         highlight_atoms: Optional[List[int]] = None) -> bytes:
    """Render a 2D depiction of a molecule.

    highlight_atoms (K-263, 12.09.2026, audit/findings/K.md): optional
    real molecule-atom indices to highlight -- e.g. the
    matched_atom_indices returned by compute_smarts_pains_alert() for a
    real PAINS substructure match. Out-of-range indices are silently
    dropped (never raises) rather than letting RDKit throw on a caller's
    stale index against a since-changed molecule.

    Raises:
        RuntimeError: RDKit is not installed.
        ValueError: smiles does not parse to a valid molecule.
    """
    if not smiles or not smiles.strip():
        raise ValueError("Empty SMILES")

    try:
        from rdkit import Chem, RDLogger
        from rdkit.Chem import Draw
    except ImportError as exc:
        raise RuntimeError("RDKit is not installed — structure rendering unavailable") from exc

    RDLogger.DisableLog("rdApp.*")  # suppress RDKit's C++ stderr parse-error spam
    mol = Chem.MolFromSmiles(smiles)
    # RDKit parses "" as a valid zero-atom Mol (not None) — reject explicitly,
    # a blank image is never a useful response.
    if mol is None or mol.GetNumAtoms() == 0:
        raise ValueError(f"Invalid SMILES: '{smiles}'")

    n_atoms = mol.GetNumAtoms()
    valid_highlights = (
        [i for i in highlight_atoms if 0 <= i < n_atoms] if highlight_atoms else None
    )

    if fmt == "svg":
        from rdkit.Chem.Draw import rdMolDraw2D
        drawer = rdMolDraw2D.MolDraw2DSVG(width, height)
        if valid_highlights:
            drawer.DrawMolecule(mol, highlightAtoms=valid_highlights)
        else:
            drawer.DrawMolecule(mol)
        drawer.FinishDrawing()
        return drawer.GetDrawingText().encode("utf-8")

    import io
    if valid_highlights:
        img = Draw.MolToImage(mol, size=(width, height), highlightAtoms=valid_highlights)
    else:
        img = Draw.MolToImage(mol, size=(width, height))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ─────────────────────────────────────────────────────────────────────────────
# Synthetic Accessibility Score (2026-08-10)
# Ertl & Schuffenhauer, J. Cheminform. 2009 — standard medchem hit-triage
# metric (1 = easy to synthesize, 10 = very difficult), estimated from
# fragment-contribution frequency (rarer fragments -> harder) plus a
# complexity penalty (ring systems, stereocenters, macrocycles, size).
# Ships as RDKit's own Contrib/SA_Score module (fpscores.pkl.gz, a
# precomputed fragment-frequency table from ~1M PubChem structures) — not
# vendored here, imported from the installed rdkit package at call time.
# ─────────────────────────────────────────────────────────────────────────────

_sascorer = None  # lazy singleton — the fpscores.pkl.gz load is not free


def calculate_tpsa(smiles: str) -> Optional[float]:
    """Topological Polar Surface Area (Å²), RDKit's rdMolDescriptors.CalcTPSA.

    K-294 (15.09.2026): the shared descriptor path (_rdkit_descriptors/
    parse_smiles/parse_smiles_batch above) never computed TPSA -- the
    Batch Grover Pre-Filter cascade (api/utils/prefilter_jobs.py) has no
    use for it, only api/routes/pharma_discovery.py's Veber-rule/ADMET
    scoring does, and that path always got it from compound_library rows
    (already stored at upload time, api/routes/pharma_library.py) or the
    synthetic generator -- never from a bare SMILES. Needed now for the
    unified Discovery+Pre-Filter pipeline (api/utils/unified_pipeline_jobs.py),
    which hands Discovery's scoring stage a bounded (top_k-capped) list of
    real prefilter survivors that only carry the cascade's own descriptor
    set (mw/logp/hbd/hba/rot_bonds -- no tpsa). Same fail-soft contract as
    calculate_sa_score: None on any parse/compute failure, never raises.
    """
    if not smiles or not smiles.strip():
        return None
    try:
        from rdkit import Chem, RDLogger
        from rdkit.Chem import rdMolDescriptors
        RDLogger.DisableLog("rdApp.*")
        mol = Chem.MolFromSmiles(smiles)
        if mol is None or mol.GetNumAtoms() == 0:
            return None
        return round(rdMolDescriptors.CalcTPSA(mol), 3)
    except Exception as exc:
        logger.warning("calculate_tpsa failed for '%s': %s", smiles, exc)
        return None


def calculate_sa_score(smiles: str) -> Optional[float]:
    """Synthetic accessibility score, 1 (easy) - 10 (hard).

    Returns None if RDKit (or its bundled SA_Score contrib module) isn't
    available, or the SMILES doesn't parse — callers must handle None,
    this never raises for a routine "can't compute" case.
    """
    global _sascorer
    if not smiles or not smiles.strip():
        return None
    try:
        if _sascorer is None:
            import sys
            from rdkit.Chem import RDConfig
            sa_dir = os.path.join(RDConfig.RDContribDir, "SA_Score")
            if sa_dir not in sys.path:
                sys.path.append(sa_dir)
            import sascorer as _sascorer_module
            _sascorer = _sascorer_module

        from rdkit import Chem, RDLogger
        RDLogger.DisableLog("rdApp.*")
        mol = Chem.MolFromSmiles(smiles)
        if mol is None or mol.GetNumAtoms() == 0:
            return None
        return round(_sascorer.calculateScore(mol), 3)
    except Exception as exc:
        logger.warning("calculate_sa_score failed for '%s': %s", smiles, exc)
        return None


def _warm_sascorer() -> None:
    """K-299 (18.09.2026, audit/findings/K.md): eagerly pay calculate_sa_score's
    one-time lazy-import cost (sascorer's fpscores.pkl.gz load from RDKit's
    Contrib directory) at worker startup instead of on whichever real user
    request happens to be first. Live-profiled: the first-ever call in a
    fresh process costs ~229ms; every call after that costs ~0.20ms -- a
    ~1145x difference. This was previously misattributed as a genuine
    per-request ADMET bottleneck (api/routes/pharma_discovery.py's Stage 5/7
    "admet_ms", cited in docs/papers/CANDIDATE_REFERAT_DISCOVERY_ORACLE_
    ADMET_CERT_2026.md §3.10 as "376.56ms, 55.8% of total runtime") --
    corrected there once this fix was verified. Same pattern already
    established for the WASM engine (api/routes/_engine_shared.py::
    _warm_wasm_engine) -- gunicorn --preload is disabled for this image
    (see docs/ARCHITECTURE.md's WASM fork-safety note), so each of the 4
    workers independently pays this cost once at its own startup, never at
    request time. Safe to call multiple times (no-op once _sascorer is set)."""
    try:
        calculate_sa_score("C")  # methane -- trivial, real, always parses
        logger.info("cheminformatics: sascorer warm-up succeeded")
    except Exception as e:
        logger.warning("cheminformatics: sascorer warm-up failed (non-fatal): %s", e)


# Trigger pre-warm at import time, same convention as _engine_shared.py's
# WASM engine -- skipped in TEST_MODE (the unit test suite calls
# calculate_sa_score directly plenty of times already; no need to force it
# at every one of ~140 test-file imports).
if os.environ.get("TEST_MODE", "").lower() != "true":
    _warm_sascorer()


# ─────────────────────────────────────────────────────────────────────────────
# Quick self-test (python api/utils/cheminformatics.py)
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import json

    TEST_CASES = [
        ("Aspirin",         "CC(=O)OC1=CC=CC=C1C(=O)O"),
        ("Invalid SMILES",  "INVALID_SMILES_STRING"),
        ("Empty string",    ""),
        ("Ibuprofen",       "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O"),
        ("Caffeine",        "CN1C=NC2=C1C(=O)N(C(=O)N2C)C"),
    ]

    results = []
    for name, smi in TEST_CASES:
        result = parse_smiles(smi)
        results.append({"name": name, "result": result})

    print(json.dumps(results, indent=2))

    # ── QA assertions ─────────────────────────────────────────────────────────
    aspirin = parse_smiles("CC(=O)OC1=CC=CC=C1C(=O)O")
    invalid = parse_smiles("INVALID_SMILES_STRING")

    assert aspirin["error"] is None, f"Expected no error, got: {aspirin['error']}"
    assert 180.15 <= aspirin["mw"] <= 180.16, f"MW out of range: {aspirin['mw']}"
    assert aspirin["hbd"] == 1, f"HBD expected 1, got: {aspirin['hbd']}"
    assert aspirin["hba"] == 4, f"HBA expected 4, got: {aspirin['hba']}"
    assert invalid["error"] is not None, "Expected error for invalid SMILES"
    assert invalid["mw"] is None, "Expected mw=None for invalid SMILES"

    print("\n✓ All QA assertions passed.")
    print(f"  Aspirin MW={aspirin['mw']}  HBD={aspirin['hbd']}  HBA={aspirin['hba']}  engine={aspirin['engine']}")
    print(f"  Invalid SMILES → error='{invalid['error']}'")
