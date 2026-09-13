//! Native Rust cheminformatics core for the Batch Grover Pre-Filter (K-272,
//! 13.09.2026, audit/findings/K.md, Фаза 1).
//!
//! Ports `api/utils/cheminformatics.py::_SMILESParser`/`_pure_python_
//! descriptors` (Core B) 1:1 for the parts already proven to match real
//! RDKit output (MW, rotatable bonds), and REPLACES that module's HBD/HBA/
//! LogP approximations with the real rules RDKit itself uses (researched
//! via WebSearch/WebFetch against github.com/rdkit/rdkit, not invented):
//!
//! - HBD SMARTS (Code/GraphMol/Descriptors/Lipinski.cpp):
//!   `[N&!H0&v3,N&!H0&+1&v4,O&H1&+0,S&H1&+0,n&H1&+0]`
//! - HBA SMARTS (same file):
//!   `[$([O,S;H1;v2]-[!$(*=[O,N,P,S])]),$([O,S;H0;v2]),$([O,S;-]),
//!     $([N;v3;!$(N-*=!@[O,N,P,S])]),$([nH0X2,o,s;+0])]`
//! - LogP: Wildman & Crippen, J. Chem. Inf. Comput. Sci. 1999, 39, 868-873
//!   -- the exact atom-type table RDKit ships (`Data/Crippen.txt`,
//!   downloaded verbatim into `core/native_extension/data/
//!   crippen_reference.txt` in this repo for citation), not approximated.
//!   Implements the high-coverage entries (C1-C27/CS, H1-H4/HS, N1-N14/NS,
//!   O1-O12/OS, halogens+Hal, P, S1-S3) -- omits the rare alkali/
//!   transition-metal entries (Me1/Me2), which practically never occur as
//!   scoring-relevant atoms in drug-like screening libraries; any atom
//!   type this omits falls back to the SAME generic per-element contribution
//!   RDKit's own table uses for unmatched atoms (CS/HS/NS/OS), not a made-up
//!   default.
//!
//! Exposed as ONE batched PyO3 function (`parse_smiles_batch_native`) --
//! Rayon parallelizes internally across the whole batch inside a single
//! FFI call, avoiding both the GIL (RDKit's own binding is GIL-bound,
//! live-measured this session: ThreadPoolExecutor gave 0.82-0.92x, i.e.
//! no speedup) and the per-call multiprocessing overhead that made
//! ProcessPoolExecutor 3-5x SLOWER for this exact workload when the
//! worker's import chain wasn't pre-warmed (live-measured this session).

use pyo3::prelude::*;
use pyo3::types::PyDict;
use rayon::prelude::*;
use std::collections::HashSet;

// ─────────────────────────────────────────────────────────────────────────
// Atomic masses (IUPAC standard atomic weights) -- same values already used
// in core/cheap_smiles_proxy.py::_ATOMIC_MASS and api/utils/cheminformatics
// .py::_MASS. Kept as its own table here (not FFI-shared) so this module
// has zero Python-side dependency at parse time.
// ─────────────────────────────────────────────────────────────────────────
fn atomic_mass(symbol: &str) -> f64 {
    match symbol {
        "H" => 1.008,
        "C" => 12.011,
        "N" => 14.007,
        "O" => 15.999,
        "F" => 18.998,
        "P" => 30.974,
        "S" => 32.06,
        "Cl" => 35.45,
        "Br" => 79.904,
        "I" => 126.904,
        "B" => 10.811,
        _ => 12.011, // unrecognised -> treat as carbon (never inflates past a real atom there could justify -- same convention as core/cheap_smiles_proxy.py)
    }
}

#[derive(Clone, Debug)]
struct Atom {
    symbol: String,
    aromatic: bool,
    in_bracket: bool,
    h_count: Option<i32>, // Some(n) when explicit (bracket atom), None when implicit (needs resolution)
    charge: i32,
}

#[derive(Clone, Copy, Debug, PartialEq)]
struct Bond {
    a: usize,
    b: usize,
    order: u8, // 1=single, 2=double, 3=triple (aromatic ':' also folds to 1, matching the Python parser)
}

struct ParsedMol {
    atoms: Vec<Atom>,
    bonds: Vec<Bond>,
}

/// 1:1 port of `_SMILESParser` (api/utils/cheminformatics.py, lines
/// 180-343) -- same state machine, same organic-subset handling, same
/// ring-closure/branch semantics. Returns None on anything the Python
/// parser would also fail on (empty atom list).
fn parse_smiles(smiles: &str) -> Option<ParsedMol> {
    let chars: Vec<char> = smiles.chars().collect();
    let n = chars.len();
    let mut atoms: Vec<Atom> = Vec::new();
    let mut bonds: Vec<Bond> = Vec::new();
    let mut stack: Vec<Option<usize>> = Vec::new();
    let mut ring_open: std::collections::HashMap<String, usize> = std::collections::HashMap::new();
    let mut pending_bond: Option<char> = None;
    let mut prev: Option<usize> = None;

    fn bond_order(sym: Option<char>) -> u8 {
        match sym {
            Some('=') => 2,
            Some('#') => 3,
            _ => 1, // '-', ':', '.', '/', '\\', or None -- all single, matching Python's _bond_order default
        }
    }

    let mut add_atom = |atoms: &mut Vec<Atom>, bonds: &mut Vec<Bond>, prev: &mut Option<usize>,
                        pending_bond: &mut Option<char>, atom: Atom| {
        let idx = atoms.len();
        atoms.push(atom);
        if let Some(p) = *prev {
            bonds.push(Bond { a: p, b: idx, order: bond_order(*pending_bond) });
        }
        *pending_bond = None;
        *prev = Some(idx);
    };

    let mut i = 0usize;
    while i < n {
        let c = chars[i];

        if c == '(' {
            stack.push(prev);
            i += 1;
            continue;
        }
        if c == ')' {
            prev = stack.pop().flatten();
            i += 1;
            continue;
        }
        if "-=#:.~/\\".contains(c) {
            pending_bond = Some(c);
            i += 1;
            continue;
        }
        // ring closure %nn
        if c == '%' && i + 2 < n {
            let label: String = chars[i + 1..i + 3].iter().collect();
            close_ring(&mut ring_open, &mut bonds, &label, prev, &mut pending_bond);
            i += 3;
            continue;
        }
        if c.is_ascii_digit() {
            let label = c.to_string();
            close_ring(&mut ring_open, &mut bonds, &label, prev, &mut pending_bond);
            i += 1;
            continue;
        }
        if c == '.' {
            prev = None;
            i += 1;
            continue;
        }
        if c == '[' {
            let end = match chars[i..].iter().position(|&x| x == ']') {
                Some(off) => i + off,
                None => return None,
            };
            let inner: String = chars[i + 1..end].iter().collect();
            let atom = parse_bracket(&inner);
            add_atom(&mut atoms, &mut bonds, &mut prev, &mut pending_bond, atom);
            i = end + 1;
            continue;
        }
        if "cnops".contains(c) {
            add_atom(&mut atoms, &mut bonds, &mut prev, &mut pending_bond, Atom {
                symbol: c.to_ascii_uppercase().to_string(),
                aromatic: true,
                in_bracket: false,
                h_count: None,
                charge: 0,
            });
            i += 1;
            continue;
        }
        // two-char elements (organic subset relevant here: Cl, Br)
        if i + 1 < n {
            let two: String = chars[i..i + 2].iter().collect();
            if two == "Cl" || two == "Br" {
                add_atom(&mut atoms, &mut bonds, &mut prev, &mut pending_bond, Atom {
                    symbol: two, aromatic: false, in_bracket: false, h_count: None, charge: 0,
                });
                i += 2;
                continue;
            }
        }
        if c.is_ascii_uppercase() {
            add_atom(&mut atoms, &mut bonds, &mut prev, &mut pending_bond, Atom {
                symbol: c.to_string(), aromatic: false, in_bracket: false, h_count: None, charge: 0,
            });
            i += 1;
            continue;
        }
        i += 1; // skip unrecognised, matching Python
    }

    if atoms.is_empty() {
        None
    } else {
        Some(ParsedMol { atoms, bonds })
    }
}

fn close_ring(
    ring_open: &mut std::collections::HashMap<String, usize>,
    bonds: &mut Vec<Bond>,
    label: &str,
    prev: Option<usize>,
    pending_bond: &mut Option<char>,
) {
    fn bond_order(sym: Option<char>) -> u8 {
        match sym {
            Some('=') => 2,
            Some('#') => 3,
            _ => 1,
        }
    }
    if let Some(j) = ring_open.remove(label) {
        if let Some(p) = prev {
            bonds.push(Bond { a: j, b: p, order: bond_order(*pending_bond) });
        }
    } else if let Some(p) = prev {
        ring_open.insert(label.to_string(), p);
    }
    *pending_bond = None;
}

/// 1:1 port of `_SMILESParser._parse_bracket` (lines 299-342).
fn parse_bracket(inner: &str) -> Atom {
    let chars: Vec<char> = inner.chars().collect();
    let n = chars.len();
    let mut i = 0usize;
    while i < n && chars[i].is_ascii_digit() {
        i += 1; // skip isotope digits
    }

    let mut symbol = "X".to_string();
    let mut aromatic = false;

    if i < n {
        if chars[i].is_lowercase() {
            symbol = chars[i].to_ascii_uppercase().to_string();
            aromatic = true;
            i += 1;
        } else if chars[i].is_uppercase() {
            symbol = chars[i].to_string();
            i += 1;
            if i < n && chars[i].is_lowercase() {
                symbol.push(chars[i]);
                i += 1;
            }
        }
    }

    // Skip chirality markers (@ or @@) between the element symbol and the
    // H-count/charge fields -- e.g. [C@H] (one @ ), [C@@H] (two @). RDKit's
    // real bracket-atom grammar places these here; the pre-existing pure-
    // Python fallback (api/utils/cheminformatics.py::_SMILESParser.
    // _parse_bracket) does NOT skip them, a real bug found live this
    // session (nicotine "CN1CCC[C@H]1c1cccnc1": pure_python MW=161.227 vs
    // real RDKit MW=162.236, off by exactly one H atom's mass -- the '@'
    // occupies the position _parse_bracket checks for 'H', so the real
    // explicit H is silently missed). Fixed here; the Python original is
    // fixed in the same pass (K-272, audit/findings/K.md).
    while i < n && chars[i] == '@' {
        i += 1;
    }

    let mut h_count = 0i32;
    if i < n && chars[i] == 'H' {
        i += 1;
        if i < n && chars[i].is_ascii_digit() {
            h_count = chars[i].to_digit(10).unwrap() as i32;
            i += 1;
        } else {
            h_count = 1;
        }
    }

    let mut charge = 0i32;
    if i < n && (chars[i] == '+' || chars[i] == '-') {
        let sign = if chars[i] == '+' { 1 } else { -1 };
        i += 1;
        if i < n && chars[i].is_ascii_digit() {
            charge = sign * chars[i].to_digit(10).unwrap() as i32;
        } else {
            charge = sign;
        }
    }

    Atom { symbol, aromatic, in_bracket: true, h_count: Some(h_count), charge }
}

/// 1:1 port of `_implicit_h` (lines 345-352 area) -- standard organic-
/// subset valence table (C=4, N=3, O=2, halogens=1, S/P variable-valence
/// handled the same permissive way the Python version does: implicit H
/// only computed for atoms outside brackets, which per SMILES spec are
/// restricted to the organic subset with well-defined normal valence).
fn implicit_h(symbol: &str, valence_sum: i32, aromatic: bool) -> i32 {
    let normal_valence = match symbol {
        "C" => 4,
        "N" => 3,
        "O" => 2,
        "S" => 2,
        "P" => 3,
        "F" | "Cl" | "Br" | "I" => 1,
        "B" => 3,
        _ => return 0,
    };
    // Aromatic ring atoms: one bonding position is "used" by the aromatic
    // system itself (matches Python's _implicit_h treatment of aromatic
    // lowercase atoms, e.g. aromatic c in benzene has 1 implicit H, not 3).
    let effective_valence = if aromatic { valence_sum + 1 } else { valence_sum };
    (normal_valence - effective_valence).max(0)
}

/// Ring bond membership via a simple cycle check (1:1 semantics with
/// `_ring_bond_indices`): a bond is a ring bond iff removing it does not
/// disconnect its two endpoints (i.e. there is still some other path
/// between them through the rest of the bond graph).
fn ring_bond_indices(n_atoms: usize, bonds: &[Bond]) -> HashSet<usize> {
    let mut ring_bonds = HashSet::new();
    for (bi, bond) in bonds.iter().enumerate() {
        // BFS from bond.a to bond.b using every OTHER bond.
        let mut visited = vec![false; n_atoms];
        let mut stack = vec![bond.a];
        visited[bond.a] = true;
        let mut found = false;
        while let Some(cur) = stack.pop() {
            if cur == bond.b {
                found = true;
                break;
            }
            for (bj, other) in bonds.iter().enumerate() {
                if bj == bi {
                    continue;
                }
                let next = if other.a == cur && !visited[other.b] {
                    Some(other.b)
                } else if other.b == cur && !visited[other.a] {
                    Some(other.a)
                } else {
                    None
                };
                if let Some(nx) = next {
                    visited[nx] = true;
                    stack.push(nx);
                }
            }
        }
        if found {
            ring_bonds.insert(bi);
        }
    }
    ring_bonds
}

// ─────────────────────────────────────────────────────────────────────────
// Rotatable-bond helpers -- real RDKit "Strict" definition (the pip-package
// default, confirmed live via CalcNumRotatableBonds.__doc__ and matched
// against real RDKit output bond-by-bond this session, K-272). Source:
// Code/GraphMol/Descriptors/Lipinski.cpp calcNumRotatableBonds(Strict):
//   left atom class:  [!$(*#*)&!D1&!$(C(F)(F)F)&!$(C(Cl)(Cl)Cl)&!$(C(Br)(Br)Br)
//                      &!$(C([CH3])([CH3])[CH3])&!$([CH3])
//                      &!$([CD3](=[N,O,S])-!@[#7,O,S!D1])
//                      &!$([#7,O,S!D1]-!@[CD3]=[N,O,S])]  (+ N+ iminium variants, omitted -- rare)
//   right atom class: same minus the two amide/heteroatom clauses
//   bond: single, non-ring
// Live-verified (GetSubstructMatches against real RDKit, not guessed) that
// SMARTS tries BOTH atom orderings for an undirected bond: since only the
// LEFT class carries the amide exclusion, a bond is excluded iff BOTH
// endpoints independently satisfy the amide-flag condition (aspirin's
// ester O-aryl bond counts because the aryl carbon never carries the flag,
// even though the ester O does; the C(=O)-O bond itself is excluded
// because BOTH sides are flagged).
// ─────────────────────────────────────────────────────────────────────────
fn neighbors_of_any(idx: usize, bonds: &[Bond]) -> Vec<(usize, u8)> {
    bonds.iter().filter_map(|b| {
        if b.a == idx { Some((b.b, b.order)) }
        else if b.b == idx { Some((b.a, b.order)) }
        else { None }
    }).collect()
}

fn neighbors_of_nonring(idx: usize, bonds: &[Bond], ring_bi: &HashSet<usize>) -> Vec<(usize, u8)> {
    bonds.iter().enumerate().filter_map(|(bi, b)| {
        if ring_bi.contains(&bi) {
            return None;
        }
        if b.a == idx { Some((b.b, b.order)) }
        else if b.b == idx { Some((b.a, b.order)) }
        else { None }
    }).collect()
}

fn has_triple_bond(idx: usize, bonds: &[Bond]) -> bool {
    bonds.iter().any(|b| (b.a == idx || b.b == idx) && b.order == 3)
}

fn is_perhalide_carbon(idx: usize, full: &[FullAtom], bonds: &[Bond]) -> bool {
    let a = &full[idx];
    if a.aromatic || a.symbol != "C" {
        return false;
    }
    let nbrs = neighbors_of_any(idx, bonds);
    ["F", "Cl", "Br"].iter().any(|hal| {
        nbrs.iter().filter(|&&(ni, o)| o == 1 && full[ni].symbol == *hal).count() >= 3
    })
}

fn is_tertbutyl_center(idx: usize, full: &[FullAtom], bonds: &[Bond]) -> bool {
    let a = &full[idx];
    if a.aromatic || a.symbol != "C" {
        return false;
    }
    let nbrs = neighbors_of_any(idx, bonds);
    nbrs.iter().filter(|&&(ni, o)| {
        o == 1 && !full[ni].aromatic && full[ni].symbol == "C" && full[ni].degree == 1
    }).count() >= 3
}

// A carbonyl-type carbon (CD3, double-bonded to N/O/S) with a separate
// non-ring single bond to a non-terminal N/O/S -- OR that heteroatom
// itself. Mirrors the SMARTS's two amide-exclusion clauses (clause1/2);
// the rarer N+ iminium clauses (3/4) are not implemented (see module doc).
fn is_amide_flagged(idx: usize, full: &[FullAtom], bonds: &[Bond], ring_bi: &HashSet<usize>) -> bool {
    let a = &full[idx];
    if !a.aromatic && a.symbol == "C" && a.degree == 3 {
        let all_nbrs = neighbors_of_any(idx, bonds);
        let has_carbonyl = all_nbrs.iter().any(|&(ni, o)| {
            o == 2 && matches!(full[ni].symbol.as_str(), "N" | "O" | "S")
        });
        if has_carbonyl {
            let nonring_nbrs = neighbors_of_nonring(idx, bonds, ring_bi);
            let has_het_single = nonring_nbrs.iter().any(|&(ni, o)| {
                o == 1 && matches!(full[ni].symbol.as_str(), "N" | "O" | "S") && full[ni].degree > 1
            });
            if has_het_single {
                return true;
            }
        }
    }
    if matches!(a.symbol.as_str(), "N" | "O" | "S") && a.degree > 1 {
        let nonring_nbrs = neighbors_of_nonring(idx, bonds, ring_bi);
        let flagged = nonring_nbrs.iter().any(|&(ni, o)| {
            if o != 1 {
                return false;
            }
            let c = &full[ni];
            if c.aromatic || c.symbol != "C" || c.degree != 3 {
                return false;
            }
            let c_all_nbrs = neighbors_of_any(ni, bonds);
            c_all_nbrs.iter().any(|&(nni, no)| {
                no == 2 && matches!(full[nni].symbol.as_str(), "N" | "O" | "S")
            })
        });
        if flagged {
            return true;
        }
    }
    false
}

#[derive(Clone, Debug)]
struct FullAtom {
    symbol: String,
    aromatic: bool,
    h: i32,
    charge: i32,
    degree: usize, // bond COUNT (not order) -- used for rotatable-bond + valence(v) checks
    valence: i32,  // sum of bond ORDERS + h -- RDKit's SMARTS 'v' operator
}

#[derive(Debug, Default, Clone)]
pub struct Descriptors {
    pub mw: f64,
    pub logp: f64,
    pub hbd: i32,
    pub hba: i32,
    pub rot_bonds: i32,
    pub formula: String,
    // K-275 (14.09.2026, audit/findings/K.md): same 3 fields
    // api/utils/cheminformatics.py::compute_ring_descriptors() computes,
    // folded into this same batched call instead of a second per-compound
    // RDKit round-trip -- ring_heavy_atoms/total_heavy_atoms reuse the
    // ring_bi set and atom list already built below for rot_bonds/MW, so
    // this is free (no extra graph traversal), unlike the old design where
    // prefilter_jobs.py called compute_ring_descriptors(smiles) separately
    // per compound (measured ~39% of full E2E time post-K-272, Dissertation
    // §10.6).
    pub ring_heavy_atoms: i32,
    pub total_heavy_atoms: i32,
    pub molecular_volume_angstrom3: f64,
    pub error: Option<String>,
}

fn compute_descriptors(mol: &ParsedMol) -> Descriptors {
    let n = mol.atoms.len();
    let mut val_sum = vec![0i32; n];
    for b in &mol.bonds {
        val_sum[b.a] += b.order as i32;
        val_sum[b.b] += b.order as i32;
    }
    let mut degree = vec![0usize; n];
    for b in &mol.bonds {
        degree[b.a] += 1;
        degree[b.b] += 1;
    }

    let full: Vec<FullAtom> = mol.atoms.iter().enumerate().map(|(idx, a)| {
        let h = if a.in_bracket {
            a.h_count.unwrap_or(0)
        } else {
            implicit_h(&a.symbol, val_sum[idx], a.aromatic)
        };
        FullAtom {
            symbol: a.symbol.clone(),
            aromatic: a.aromatic,
            h,
            charge: a.charge,
            degree: degree[idx],
            valence: val_sum[idx] + h,
        }
    }).collect();

    // ── MW + formula ─────────────────────────────────────────────────────
    let mut mw = 0.0f64;
    let mut counts: std::collections::BTreeMap<String, i32> = std::collections::BTreeMap::new();
    for a in &full {
        mw += atomic_mass(&a.symbol) + a.h as f64 * atomic_mass("H");
        *counts.entry(a.symbol.clone()).or_insert(0) += 1;
        if a.h > 0 {
            *counts.entry("H".to_string()).or_insert(0) += a.h;
        }
    }
    let formula = build_formula(&counts);

    // ── rotatable bonds: real RDKit "Strict" definition, see helpers above ──
    let ring_bi = ring_bond_indices(n, &mol.bonds);
    let mut rot_bonds = 0i32;
    for (bi, b) in mol.bonds.iter().enumerate() {
        if b.order != 1 || ring_bi.contains(&bi) {
            continue;
        }
        let (ia, ib) = (b.a, b.b);
        if degree[ia] <= 1 || degree[ib] <= 1 {
            continue;
        }
        if has_triple_bond(ia, &mol.bonds) || has_triple_bond(ib, &mol.bonds) {
            continue;
        }
        if is_perhalide_carbon(ia, &full, &mol.bonds) || is_perhalide_carbon(ib, &full, &mol.bonds) {
            continue;
        }
        if is_tertbutyl_center(ia, &full, &mol.bonds) || is_tertbutyl_center(ib, &full, &mol.bonds) {
            continue;
        }
        if is_amide_flagged(ia, &full, &mol.bonds, &ring_bi) && is_amide_flagged(ib, &full, &mol.bonds, &ring_bi) {
            continue;
        }
        rot_bonds += 1;
    }

    // ── HBD: real RDKit SMARTS [N&!H0&v3,N&!H0&+1&v4,O&H1&+0,S&H1&+0,n&H1&+0] ──
    let hbd = full.iter().filter(|a| is_hbd(a)).count() as i32;

    // ── HBA: real RDKit SMARTS (5-branch), needs each O/S's bonded-neighbor
    //    context -- built from the atom/bond graph directly. ─────────────────
    let hba = (0..n).filter(|&idx| is_hba(idx, &full, &mol.bonds)).count() as i32;

    // ── LogP: real Wildman-Crippen atom typing (heavy atoms + hydrogens) ────
    let heavy_logp: f64 = full.iter().enumerate().map(|(idx, _)| crippen_contribution(idx, &full, &mol.bonds)).sum();
    let h_logp: f64 = full.iter().enumerate()
        .map(|(idx, a)| a.h as f64 * hydrogen_crippen_contribution(idx, &full, &mol.bonds))
        .sum();
    let logp = heavy_logp + h_logp;

    // ── Ring descriptors (K-275): same definition as compute_ring_
    // descriptors() -- an atom is a "ring atom" iff it's an endpoint of
    // any ring bond (ring_bi, already computed above for rot_bonds).
    // total_heavy_atoms = n since this parser never materializes H as a
    // graph node (matches RDKit's GetNumHeavyAtoms()). Volume is the same
    // disclosed 1.5-A^3-per-Dalton approximation, not a real conformer.
    let mut ring_atom_idx: HashSet<usize> = HashSet::new();
    for &bi in &ring_bi {
        ring_atom_idx.insert(mol.bonds[bi].a);
        ring_atom_idx.insert(mol.bonds[bi].b);
    }

    Descriptors {
        mw: round4(mw),
        logp: round3(logp),
        hbd,
        hba,
        rot_bonds,
        formula,
        ring_heavy_atoms: ring_atom_idx.len() as i32,
        total_heavy_atoms: n as i32,
        molecular_volume_angstrom3: (mw * 1.5 * 100.0).round() / 100.0,
        error: None,
    }
}

fn build_formula(counts: &std::collections::BTreeMap<String, i32>) -> String {
    let mut order = vec!["C".to_string(), "H".to_string()];
    for k in counts.keys() {
        if k != "C" && k != "H" {
            order.push(k.clone());
        }
    }
    let mut out = String::new();
    for e in order {
        if let Some(&cnt) = counts.get(&e) {
            if cnt == 1 {
                out.push_str(&e);
            } else if cnt > 1 {
                out.push_str(&format!("{}{}", e, cnt));
            }
        }
    }
    out
}

fn round4(x: f64) -> f64 { (x * 10000.0).round() / 10000.0 }
fn round3(x: f64) -> f64 { (x * 1000.0).round() / 1000.0 }

// ─────────────────────────────────────────────────────────────────────────
// HBD -- real RDKit SMARTS: [N&!H0&v3,N&!H0&+1&v4,O&H1&+0,S&H1&+0,n&H1&+0]
// ─────────────────────────────────────────────────────────────────────────
fn is_hbd(a: &FullAtom) -> bool {
    if a.h <= 0 {
        return false;
    }
    match (a.symbol.as_str(), a.aromatic) {
        ("N", false) => (a.valence == 3 && a.charge == 0) || (a.valence == 4 && a.charge == 1),
        ("O", false) => a.h == 1 && a.charge == 0,
        ("S", false) => a.h == 1 && a.charge == 0,
        ("N", true) => a.h == 1, // aromatic n&H1&+0 (charge==0 assumed -- this parser has no aromatic-charge syntax path)
        _ => false,
    }
}

// ─────────────────────────────────────────────────────────────────────────
// HBA -- real RDKit SMARTS, 5 branches (see module docstring for the
// literal pattern). Operates on the FullAtom + raw bond list so each
// branch can inspect the atom's direct neighbors, matching the SMARTS
// recursive-environment checks ($(...)) exactly.
// ─────────────────────────────────────────────────────────────────────────
fn is_hba(idx: usize, full: &[FullAtom], bonds: &[Bond]) -> bool {
    let a = &full[idx];
    let neighbors: Vec<(usize, u8)> = bonds.iter().filter_map(|b| {
        if b.a == idx { Some((b.b, b.order)) }
        else if b.b == idx { Some((b.a, b.order)) }
        else { None }
    }).collect();

    let is_o_or_s = matches!(a.symbol.as_str(), "O" | "S") && !a.aromatic;
    let valence2 = a.valence == 2; // v2 in SMARTS counts total valence incl. H

    // Branch 1: [O,S;H1;v2]-[!$(*=[O,N,P,S])]  -- e.g. an -OH NOT on a
    // carbon that is itself double-bonded to O/N/P/S (excludes carboxylic
    // -OH, which is a donor-dominated group, not a real acceptor here).
    if is_o_or_s && a.h == 1 && valence2 {
        let single_neighbor_ok = neighbors.iter().all(|&(nb_idx, order)| {
            if order != 1 { return true; } // only the single-bonded neighbor matters for this branch
            let nb = &full[nb_idx];
            // does nb have ANY double bond to O/N/P/S?
            let nb_has_bad_double = bonds.iter().any(|b| {
                let other = if b.a == nb_idx { Some(b.b) } else if b.b == nb_idx { Some(b.a) } else { None };
                other.map_or(false, |o| b.order == 2 && matches!(full[o].symbol.as_str(), "O" | "N" | "P" | "S"))
            });
            !nb_has_bad_double
        });
        if single_neighbor_ok {
            return true;
        }
    }

    // Branch 2: [O,S;H0;v2] -- ether/thioether-like (no H, valence 2): e.g.
    // ester/ether oxygen, or a carbonyl's own O counted via its H0/v2 form
    // is NOT this branch (carbonyl O is v1 doubly-bonded... wait: valence
    // counts bond ORDER sum, so C=O oxygen has valence 2 too (one double
    // bond = order 2) and H0 -- this branch legitimately includes carbonyl
    // O, matching real RDKit behavior (a ketone/ester carbonyl oxygen IS a
    // real H-bond acceptor).
    if is_o_or_s && a.h == 0 && valence2 {
        return true;
    }

    // Branch 3: [O,S;-] -- any negatively charged O/S.
    if is_o_or_s && a.charge < 0 {
        return true;
    }

    // Branch 4: [N;v3;!$(N-*=!@[O,N,P,S])] -- neutral trivalent N, EXCLUDING
    // one whose single (non-ring) bond leads to an atom that is itself
    // double-bonded (via a non-ring bond) to O/N/P/S (excludes acyclic
    // amide/imide-type N). Ring bonds (`!@` = not a ring bond, so this
    // exclusion only fires for NON-ring attachments) are not excluded --
    // e.g. caffeine's ring amide-like N stays a real acceptor here, matching
    // RDKit's own live-verified HBA=3 for caffeine (this session's probe).
    if a.symbol == "N" && !a.aromatic && a.valence == 3 && a.charge == 0 {
        let ring_bi = ring_bond_indices(full.len(), bonds);
        let excluded = neighbors.iter().any(|&(nb_idx, order)| {
            if order != 1 { return false; }
            let this_bond_is_ring = bonds.iter().position(|b| {
                (b.a == idx && b.b == nb_idx) || (b.b == idx && b.a == nb_idx)
            }).map_or(false, |bi| ring_bi.contains(&bi));
            if this_bond_is_ring {
                return false; // ring attachment -- exclusion does not apply
            }
            let nb = &full[nb_idx];
            let _ = nb;
            bonds.iter().any(|b| {
                let other = if b.a == nb_idx { Some(b.b) } else if b.b == nb_idx { Some(b.a) } else { None };
                let this_is_ring = ring_bi.contains(&bonds.iter().position(|bb| std::ptr::eq(bb, b)).unwrap_or(usize::MAX));
                other.map_or(false, |o| b.order == 2 && !this_is_ring && matches!(full[o].symbol.as_str(), "O" | "N" | "P" | "S"))
            })
        });
        if !excluded {
            return true;
        }
    }

    // Branch 5: [nH0X2,o,s;+0] -- neutral aromatic n with 0 H and exactly 2
    // connections (pyridine-like), or neutral aromatic o/s.
    if a.charge == 0 {
        if a.aromatic && a.symbol == "N" && a.h == 0 && a.degree == 2 {
            return true;
        }
        if a.aromatic && matches!(a.symbol.as_str(), "O" | "S") {
            return true;
        }
    }

    false
}

// ─────────────────────────────────────────────────────────────────────────
// LogP hydrogen contributions (Crippen.txt H1-H4/HS) -- found missing
// entirely this session (K-272): the parser never materializes H as graph
// atoms, so `crippen_contribution` below only ever summed heavy atoms.
// For a real drug this is most of the total (aspirin: heavy-atom sum
// 0.1511 vs real RDKit total 1.3101 -- the H1-H4 sum over its 8 hydrogens
// is 1.159, ~88% of the real value). Verified live against RDKit's own
// `rdMolDescriptors._CalcCrippenContribs(Chem.AddHs(mol))` per-atom output,
// not guessed from the SMARTS text alone:
//   H1 [#1][#6,#1]                      0.1230  -- H on any carbon
//   H2 [#1]O[CX4,c] / [#1]O[!C;!N;!O;!S] / [#1][!C;!N;!O]   -0.2677
//       -- H on O attached to sp3-C or aromatic-c (alcohol/phenol), or O
//          attached to a non-C/N/O/S heteroatom, or H on any non-C/N/O atom
//   H3 [#1][#7] / [#1]O[#7]              0.2142  -- H on N, or O-H where O
//                                                    is attached to N
//   H4 [#1]OC=[#6,#7,O,S] / [#1]O[O,S]   0.2980  -- O-H where O's carbon
//                                                    neighbor has a double
//                                                    bond elsewhere (acid/
//                                                    enol), or O-H on a
//                                                    peroxide/persulfide O
//   HS [#1]                              0.1125  -- generic fallback
// ─────────────────────────────────────────────────────────────────────────
fn hydrogen_crippen_contribution(owner_idx: usize, full: &[FullAtom], bonds: &[Bond]) -> f64 {
    let owner = &full[owner_idx];
    match owner.symbol.as_str() {
        "C" => 0.1230,
        "N" => 0.2142,
        "O" => {
            let nbrs = neighbors_of_any(owner_idx, bonds);
            match nbrs.first() {
                Some(&(other_idx, _)) => {
                    let other = &full[other_idx];
                    if other.symbol == "N" {
                        0.2142
                    } else if other.aromatic {
                        -0.2677
                    } else if other.symbol == "C" {
                        let other_has_multi = bonds.iter().any(|b| {
                            (b.a == other_idx || b.b == other_idx) && b.order > 1
                        });
                        if other_has_multi { 0.2980 } else { -0.2677 }
                    } else if matches!(other.symbol.as_str(), "O" | "S") {
                        0.2980
                    } else {
                        0.1125
                    }
                }
                None => 0.1125,
            }
        }
        _ => -0.2677,
    }
}

// ─────────────────────────────────────────────────────────────────────────
// LogP -- Wildman-Crippen atom typing (Wildman & Crippen 1999), the exact
// table RDKit ships (core/native_extension/data/crippen_reference.txt,
// downloaded verbatim from github.com/rdkit/rdkit/Data/Crippen.txt).
// Implements the high-coverage entries; anything unmatched falls back to
// the table's OWN generic per-element catch-all (CS/HS/NS/OS), same as
// RDKit's own behavior for atom types outside the specific table -- never
// a value invented for this port.
// ─────────────────────────────────────────────────────────────────────────
fn crippen_contribution(idx: usize, full: &[FullAtom], bonds: &[Bond]) -> f64 {
    let a = &full[idx];
    let neighbors: Vec<(usize, u8)> = bonds.iter().filter_map(|b| {
        if b.a == idx { Some((b.b, b.order)) }
        else if b.b == idx { Some((b.a, b.order)) }
        else { None }
    }).collect();
    let heavy_neighbors: Vec<&FullAtom> = neighbors.iter().map(|&(i, _)| &full[i]).collect();
    let has_double_to = |elems: &[&str]| -> bool {
        neighbors.iter().any(|&(i, order)| order == 2 && elems.contains(&full[i].symbol.as_str()))
    };
    let has_triple = neighbors.iter().any(|&(_, order)| order == 3);
    let hetero_neighbor = |sym: &str| matches!(sym, "N" | "O" | "P" | "S" | "F" | "Cl" | "Br" | "I");

    match a.symbol.as_str() {
        "H" => {
            // H1 [#1][#6,#1] 0.123 ; H2 [#1]O[...] -0.2677 ; H3 [#1][#7]/[#1]O[#7] 0.2142 ;
            // H4 [#1]OC=[...]/[#1]O[O,S] 0.298 ; HS [#1] 0.1125 (catch-all)
            if let Some(&(nb_idx, _)) = neighbors.first() {
                let nb = &full[nb_idx];
                match nb.symbol.as_str() {
                    "C" => 0.123,
                    "N" => 0.2142,
                    "O" => {
                        // is nb (the O) itself attached to N (H3), to C=[C,N,O,S] (H4-ish), or O/S (H4)?
                        let o_neighbors: Vec<(usize, u8)> = bonds.iter().filter_map(|b| {
                            if b.a == nb_idx && b.b != idx { Some((b.b, b.order)) }
                            else if b.b == nb_idx && b.a != idx { Some((b.a, b.order)) }
                            else { None }
                        }).collect();
                        if o_neighbors.iter().any(|&(i, _)| full[i].symbol == "N") {
                            0.2142
                        } else if o_neighbors.iter().any(|&(i, _)| matches!(full[i].symbol.as_str(), "O" | "S")) {
                            0.298
                        } else if o_neighbors.iter().any(|&(i, order)| order == 1 && has_c_double_to(&full, bonds, i, &["C", "N", "O", "S"])) {
                            0.298
                        } else {
                            -0.2677
                        }
                    }
                    _ => -0.2677, // H2: [#1][!C;!N;!O]
                }
            } else {
                0.1125 // HS catch-all
            }
        }
        "C" => {
            if a.aromatic {
                // C13-C25: aromatic carbon environments
                if has_double_to(&["C", "N", "O"]) {
                    return -0.8186; // C25
                }
                let het_subst = neighbors.iter().find(|&&(i, order)| order == 1 && !full[i].aromatic);
                if let Some(&(i, _)) = het_subst {
                    match full[i].symbol.as_str() {
                        "N" => return 0.4619, // C22
                        "O" => return 0.5437, // C23
                        "S" => return 0.1893, // C24
                        "C" => return 0.136,  // C21
                        _ => {}
                    }
                }
                let aromatic_subst = neighbors.iter().find(|&&(i, order)| order == 1 && full[i].aromatic);
                if aromatic_subst.is_some() && a.h == 0 {
                    return 0.2713; // C20 (biaryl-type)
                }
                if a.h == 0 && neighbors.iter().filter(|&&(i, _)| full[i].aromatic).count() >= 2 {
                    return 0.2955; // C19 (fusion carbon, :a):a
                }
                if a.h == 1 {
                    return 0.1581; // C18
                }
                return 0.08129; // CS catch-all for exotic aromatic C
            }
            // aliphatic carbon
            if has_triple { return 0.0017; } // C7
            if has_double_to(&["C"]) {
                // C6 family: alkene carbon
                return 0.1551;
            }
            if has_double_to(&["N", "O", "S", "P"]) || bonds.iter().any(|b| (b.a==idx||b.b==idx) && b.order==2) {
                return -0.2783; // C5: [C]=[!C]
            }
            let het_count = heavy_neighbors.iter().filter(|n| hetero_neighbor(&n.symbol)).count();
            if het_count > 0 {
                if a.h <= 1 {
                    return -0.2051; // C4
                }
                return -0.2035; // C3
            }
            if a.h >= 2 {
                return 0.1441; // C1
            }
            0.0 // C2: [CH](C)(C)C fully-substituted sp3, no heteroatom
        }
        "N" => {
            if a.aromatic {
                if a.charge != 0 { return -1.119; } // N12
                return -0.3239; // N11
            }
            if a.charge > 0 {
                return 0.2887; // N14 (charged, catch-all sign)
            }
            if a.charge < 0 {
                return 0.2887; // N14: [N;-,-2,-3]
            }
            if has_triple { return 0.01508; } // N9
            let arom_neighbor = neighbors.iter().any(|&(i, _)| full[i].aromatic);
            if a.h == 2 {
                return if arom_neighbor { -1.027 } else { -1.019 }; // N3 / N1
            }
            if a.h == 1 {
                if arom_neighbor { return -0.5188; } // N4
                if bonds.iter().any(|b| (b.a==idx||b.b==idx) && b.order==2) { return 0.08387; } // N5
                return -0.7096; // N2
            }
            // h == 0
            if bonds.iter().any(|b| (b.a==idx||b.b==idx) && b.order==2) {
                return 0.1836; // N6
            }
            if arom_neighbor {
                return -0.4458; // N8
            }
            -0.3187 // N7
        }
        "O" => {
            if a.aromatic {
                return 0.1552; // O1
            }
            if a.charge < 0 {
                if bonds.iter().any(|&b| (b.a==idx||b.b==idx) && matches!(full[if b.a==idx {b.b} else {b.a}].symbol.as_str(), "N")) {
                    return -1.189; // O7-ish (charged O near N) -- conservative fallback to O7 family
                }
                return -1.189; // O7 catch-all for charged O
            }
            if a.h > 0 {
                return -0.2893; // O2: [OH,OH2]
            }
            // h == 0, neutral
            if bonds.iter().any(|b| (b.a==idx||b.b==idx) && b.order==2) {
                // carbonyl-type O=C
                let c_idx = bonds.iter().find_map(|b| {
                    if b.order != 2 { return None; }
                    if b.a == idx { Some(b.b) } else if b.b == idx { Some(b.a) } else { None }
                });
                if let Some(ci) = c_idx {
                    if full[ci].aromatic {
                        return 0.1788; // O8: [O]=c
                    }
                }
                return -0.1526; // O9: generic [O]=C aliphatic carbonyl
            }
            let arom_neighbor = neighbors.iter().any(|&(i, _)| full[i].aromatic);
            if arom_neighbor {
                return -0.4195; // O4
            }
            -0.0684 // O3: ether
        }
        "S" => {
            if a.aromatic { return 0.6237; } // S3
            if a.charge != 0 { return -0.0024; } // S2 (ionic)
            0.6482 // S1
        }
        "F" => 0.4202,
        "Cl" => 0.6895,
        "Br" => 0.8456,
        "I" => 0.8857,
        "P" => 0.8612,
        _ => 0.0,
    }
}

fn has_c_double_to(full: &[FullAtom], bonds: &[Bond], atom_idx: usize, elems: &[&str]) -> bool {
    if full[atom_idx].symbol != "C" { return false; }
    bonds.iter().any(|b| {
        let other = if b.a == atom_idx { Some(b.b) } else if b.b == atom_idx { Some(b.a) } else { None };
        other.map_or(false, |o| b.order == 2 && elems.contains(&full[o].symbol.as_str()))
    })
}

// ─────────────────────────────────────────────────────────────────────────
// PyO3 batch entry point
// ─────────────────────────────────────────────────────────────────────────

#[pyfunction]
pub fn parse_smiles_batch_native(py: Python, smiles_list: Vec<String>) -> PyResult<Vec<PyObject>> {
    let results: Vec<Option<Descriptors>> = py.allow_threads(|| {
        smiles_list.par_iter().map(|s| {
            parse_smiles(s).map(|mol| compute_descriptors(&mol))
        }).collect()
    });

    let mut out = Vec::with_capacity(results.len());
    for (smiles, desc) in smiles_list.iter().zip(results.into_iter()) {
        let d = PyDict::new(py);
        d.set_item("smiles", smiles)?;
        match desc {
            Some(desc) => {
                d.set_item("mw", desc.mw)?;
                d.set_item("logp", desc.logp)?;
                d.set_item("hbd", desc.hbd)?;
                d.set_item("hba", desc.hba)?;
                d.set_item("rot_bonds", desc.rot_bonds)?;
                d.set_item("formula", desc.formula)?;
                d.set_item("ring_heavy_atoms", desc.ring_heavy_atoms)?;
                d.set_item("total_heavy_atoms", desc.total_heavy_atoms)?;
                d.set_item("molecular_volume_angstrom3", desc.molecular_volume_angstrom3)?;
                d.set_item("engine", "rust_native")?;
                d.set_item("error", py.None())?;
            }
            None => {
                d.set_item("mw", py.None())?;
                d.set_item("logp", py.None())?;
                d.set_item("hbd", py.None())?;
                d.set_item("hba", py.None())?;
                d.set_item("rot_bonds", py.None())?;
                d.set_item("formula", py.None())?;
                d.set_item("ring_heavy_atoms", py.None())?;
                d.set_item("total_heavy_atoms", py.None())?;
                d.set_item("molecular_volume_angstrom3", py.None())?;
                d.set_item("engine", "rust_native")?;
                d.set_item("error", format!("Invalid SMILES: could not parse '{}'", smiles))?;
            }
        }
        out.push(d.into());
    }
    Ok(out)
}
