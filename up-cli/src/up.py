"""
UP CLI — Universal Programmer Command-Line Interface
RealityForge Ω-7 MAXIMA

Commands:
  up profile --port /dev/ttyUSB0              Auto-detect chip
  up flash   --chip stm32h7b0 --license KEY --port /dev/ttyUSB0
  up verify  --port /dev/ttyUSB0              Post-flash ISA verification
  up update  --port /dev/ttyUSB0              OTA firmware update
  up chips                                    List supported chips
  up sim     --qubits 64                      AQPU P=cos²(2εθ) simulation
  up collapse --n 64 --simulate               AQPU_COLLAPSE challenge-response
  up ring    --nodes 3 --simulate             SPI ring cluster P_c
  up export  --chip stm32h743 --out fw.c      Export compiled C firmware
  up poincare --qubits 1023                   P1: Geometric engine selection
  up ricci     --grid 10x10                   P2: Energy landscape smoothing
  up riemann   --epsilon 0.0 --theta 0.5      P2: VQE gradient stability
  up mission   [--simulate] [--profiles DIR]  ZSU Mission Profile Builder (chat)
  up mission   --list                         Show saved profiles
  up mission   --load UNIT_ID                 Load + flash existing profile
  up refdesign --test-vectors 8               AQPU Reference Chip behavioral simulation
  up dma-sim   --qubits 512                   STM32H7 DMA ping-pong + FHSS edge profile
  up drone-flash --plan FPV_KIT --simulate    Standalone multi-step drone flash

ULTRA-SECRET — do not distribute
"""
from __future__ import annotations
from omni_compiler.compiler import compile_for_chip
from verifier import AQPUVerifier
from flash_engine import FlashEngine, generate_aqpu_firmware
from chip_profiler import probe_chip, list_supported_chips

import argparse
import hashlib
import json
import math
import os
import struct
import sys
import time
from pathlib import Path

_SRC = Path(__file__).parent
sys.path.insert(0, str(_SRC))


def _banner() -> None:
    print("UP CLI -- Universal Programmer  |  RealityForge Omega-7 MAXIMA")
    print("P0+P1+P2: Mathematical Rigor . Geometric Optimization . Topological AI")
    print("60% revenue --> Come Back Alive Foundation (Ukrainian Armed Forces)")
    print("-" * 60)


# ── Command handlers ──────────────────────────────────────────────────────────

def cmd_profile(args: argparse.Namespace) -> int:
    """Detect and display chip info."""
    _banner()
    sim = args.simulate or os.environ.get(
        "SIMULATION_MODE", "").lower() == "true"
    result = probe_chip(args.port, simulation=sim)

    print(f"Port     : {result.port}")
    print(f"Protocol : {result.protocol}")
    print(f"Chip ID  : {result.chip_id}")
    print(f"Chip     : {result.chip_name}")
    print(f"Tier     : {result.tier}")
    print(f"SRAM     : {result.sram_kb} KB")
    print(f"FPU      : {'yes' if result.has_fpu else 'no'}")
    print(f"IDCODE   : 0x{result.idcode:08X}")
    if result.simulated:
        print("[SIMULATION MODE — no real hardware]")
    if result.error:
        print(f"Warning  : {result.error}", file=sys.stderr)

    if args.json:
        print(json.dumps({
            "chip_id": result.chip_id,
            "chip_name": result.chip_name,
            "tier": result.tier,
            "sram_kb": result.sram_kb,
            "has_fpu": result.has_fpu,
            "idcode": f"0x{result.idcode:08X}",
            "simulated": result.simulated,
        }, indent=2))
    return 0


def _check_chip_slot_license(license_key: str, chip_tier: str = "A") -> bool:
    """
    INT-04.3: Verify chip slot quota via A.B.S.O.L.U.T.E. API before flashing.

    Calls POST /api/v1/license/consume-chip-slot.
    Returns True if allowed, False if quota exceeded or no license.
    No-op if ABSOLUTE_API_URL not set (dev/offline mode).
    """
    api_url = os.environ.get("ABSOLUTE_API_URL", "").strip()
    if not api_url or not license_key:
        return True  # offline / dev mode — allow

    import urllib.request
    import urllib.error

    url = f"{api_url.rstrip('/')}/api/v1/license/consume-chip-slot"
    payload = json.dumps({"chip_tier": chip_tier}).encode("utf-8")
    headers = {
        "Content-Type":  "application/json",
        "X-License-Key": license_key,
    }
    req = urllib.request.Request(
        url, data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = json.loads(resp.read())
            remaining = body.get("chip_slots_remaining", -1)
            print(
                f"  Chip slots remaining: {remaining if remaining != -1 else 'unlimited'}")
            return body.get("allowed", False)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            print("ERROR: Chip slot quota exhausted. Upgrade license.",
                  file=sys.stderr)
        else:
            print(
                f"WARNING: License API error {e.code} — proceeding offline", file=sys.stderr)
        return e.code != 429  # 429 = hard block; other errors = fail-open
    except Exception as exc:
        print(
            f"WARNING: License check failed ({exc}) — proceeding offline", file=sys.stderr)
        return True  # fail-open for network issues


def cmd_flash(args: argparse.Namespace) -> int:
    """Compile and flash AQPU firmware to chip."""
    _banner()
    sim = args.simulate or os.environ.get(
        "SIMULATION_MODE", "").lower() == "true"

    chip_id = args.chip.lower().replace("-", "")
    task = getattr(args, "task", "search")

    # INT-04.3: check chip_slot quota before flashing
    license_key = getattr(args, "license", "") or os.environ.get(
        "ABSOLUTE_LICENSE_KEY", "")
    chip_tier = getattr(args, "chip_tier", "A") or "A"
    if not _check_chip_slot_license(license_key, chip_tier):
        print("ERROR: Flash blocked — chip slot quota exceeded.", file=sys.stderr)
        return 1

    print(
        f"Compiling AQPU firmware for {chip_id} (branch: auto, task: {task})...")
    try:
        compiled = compile_for_chip(
            chip_id, qubits=args.qubits, task_description=task)
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    print(f"  Branch   : {compiled.branch.upper()}")
    print(f"  Engine   : {compiled.engine}")
    print(f"  C lines  : {len(compiled.c_code.splitlines())}")

    firmware = generate_aqpu_firmware(chip_id, compiled.c_code)
    engine = FlashEngine.for_chip(args.port, chip_id, simulation=sim)

    print(f"Flashing {len(firmware)} bytes via {engine.protocol.value}...")
    result = engine.flash(firmware)

    if result.success:
        print(
            f"  OK — {result.bytes_written} bytes, sha256: {result.sha256[:16]}...")
        print(f"  Elapsed: {result.elapsed_ms:.1f} ms")
    else:
        print(f"FAILED: {result.message}", file=sys.stderr)
        return 1

    if args.verify:
        print("Running post-flash verification...")
        verifier = AQPUVerifier(engine)
        vr = verifier.run(chip_id)
        print(f"  Verdict  : {vr.verdict}  (score {vr.score:.0%})")
        if vr.verdict != "VERIFIED":
            return 2

    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    """Post-flash AQPU ISA verification."""
    _banner()
    sim = args.simulate or os.environ.get(
        "SIMULATION_MODE", "").lower() == "true"

    # Detect chip first
    detection = probe_chip(args.port, simulation=sim)
    chip_id = args.chip or detection.chip_id
    print(f"Verifying AQPU ISA on {chip_id} ({detection.protocol})...")

    engine = FlashEngine.for_chip(args.port, chip_id, simulation=sim)
    verifier = AQPUVerifier(engine)
    vr = verifier.run(chip_id)

    tests = [
        ("AQPU_COLLAPSE",    vr.collapse_ok),
        ("AQPU_FMA_CPLX",    vr.fma_cplx_ok),
        ("AQPU_BITREV_SWAP",  vr.bitrev_ok),
        ("AQPU_LOG_REDUCE",  vr.log_reduce_ok),
        ("AQPU_DAC_OUT",     vr.dac_out_ok),
        ("PUF binding",      vr.puf_ok),
        ("Morton Z-curve",   vr.morton_ok),
    ]
    for name, ok in tests:
        mark = "✓" if ok else "✗"
        print(f"  [{mark}] {name}")

    print(f"\nVerdict: {vr.verdict}  (score {vr.score:.0%})")

    if args.json:
        print(json.dumps({
            "chip": vr.chip,
            "verdict": vr.verdict,
            "score": vr.score,
            "aqpu_version": vr.aqpu_version,
            "details": vr.details,
        }, indent=2))

    return 0 if vr.verdict in ("VERIFIED", "PARTIAL") else 1


def cmd_update(args: argparse.Namespace) -> int:
    """OTA firmware update: re-flash with latest compiled kernel."""
    _banner()
    print(f"Updating AQPU firmware on {args.port}...")
    # Reuse flash with latest kernel
    args.verify = True
    return cmd_flash(args)


def cmd_chips(_args: argparse.Namespace) -> int:
    """List all supported chip profiles."""
    _banner()
    chips = list_supported_chips()
    print(f"Supported chips ({len(chips)}):")
    for c in chips:
        print(f"  {c}")
    return 0


# ── P0+P1+P2 Mathematical Tools ─────────────────────────────────────────────

def cmd_poincare(args: argparse.Namespace) -> int:
    """P1: Poincaré disk geometric engine selection."""
    _banner()

    try:
        # Import from main A.B.S.O.L.U.T.E. project
        # up-cli/src -> up-cli -> A.B.S.O.L.U.T.E.
        abs_path = _SRC.parent.parent
        sys.path.insert(0, str(abs_path))
        from core.poincare_disk_metric import PoincareDiskMetric

        metric = PoincareDiskMetric()

        if args.qubits:
            R = metric.hyperbolic_radius(args.qubits)
            regime, _ = metric.regime_classification(args.qubits)

            print(f"Qubits        : {args.qubits}")
            print(f"Hyperbolic R  : {R:.6f}")
            print(f"Regime        : {regime}")
            print(f"Formula       : R(N) = tanh(log₂(N+1)/10)")
            print(f"\nRegime Selection (Paper 09, §4.4, Algorithm 4):")
            print(f"  R < 0.588579        -> rust_native (N < 107)")
            print(f"  0.588579-0.761594   -> asymptotic (107-1023)")
            print(f"  0.761594-0.996829   -> wasm_log_scalar (1024-5e9)")
            print(f"  R >= 0.996829       -> wasm_unlimited (N > 5e9)")
        else:
            print("Poincaré Disk Metric — Geometric Engine Selection")
            print(f"  Formula: R(N) = tanh(log₂(N+1)/10)")
            print(f"  Cache size: {len(metric._cache)} entries")

        if args.json:
            result = {
                "formula": "R(N) = tanh(N/1023)",
                "qubits": args.qubits,
            }
            if args.qubits:
                result["hyperbolic_radius"] = R
                result["regime"] = regime
            print(json.dumps(result, indent=2))

        return 0
    except ImportError:
        print("ERROR: A.B.S.O.L.U.T.E. core not found. Run from project root.", file=sys.stderr)
        return 1


def cmd_ricci(args: argparse.Namespace) -> int:
    """P2: Ricci flow energy landscape smoothing."""
    _banner()

    try:
        import numpy as np
        abs_path = _SRC.parent.parent
        sys.path.insert(0, str(abs_path))
        from core.ricci_flow import ricci_flow_smooth

        # Parse grid size
        if args.grid:
            dims = args.grid.lower().split('x')
            if len(dims) == 1:
                size = (int(dims[0]),)
            elif len(dims) == 2:
                size = (int(dims[0]), int(dims[1]))
            else:
                size = tuple(int(d) for d in dims)
        else:
            size = (10, 10)

        print(f"Ricci Flow — Energy Landscape Smoothing")
        print(f"Grid size     : {'x'.join(str(d) for d in size)}")
        print(f"Max iterations: {args.max_iter}")
        print(f"Convergence   : {args.tol}")
        print(f"Learning rate : {args.lr}")
        print()

        # Generate random energy landscape
        np.random.seed(args.seed)
        E = np.random.randn(*size)
        print(f"Initial energy:")
        print(f"  Mean: {E.mean():.6f}")
        print(f"  Std:  {E.std():.6f}")
        print(f"  Min:  {E.min():.6f}")
        print(f"  Max:  {E.max():.6f}")
        print()

        # Apply Ricci flow
        smoothed, iterations, history = ricci_flow_smooth(
            E,
            max_iterations=args.max_iter,
            convergence_tol=args.tol,
            learning_rate=args.lr,
            verbose=args.verbose
        )

        print(f"Ricci flow results:")
        print(f"  Iterations  : {iterations}")
        print(f"  Final mean  : {smoothed.mean():.6f}")
        print(f"  Final std   : {smoothed.std():.6f}")
        print(f"  Variance reduction: {(1 - smoothed.std()/E.std())*100:.1f}%")
        print()
        print(f"Hamilton's Ricci flow: ∂g/∂t = -2·Ric(g)")
        print(f"Curvature interpretation:")
        print(f"  Ric > 0 → Local minimum (stable)")
        print(f"  Ric < 0 → Saddle point (transition)")
        print(f"  Ric ≈ 0 → Flat region (random coil)")

        if args.json:
            print(json.dumps({
                "grid_size": list(size),
                "iterations": iterations,
                "initial_std": float(E.std()),
                "final_std": float(smoothed.std()),
                "variance_reduction": float(1 - smoothed.std()/E.std()),
                "formula": "∂g/∂t = -2·Ric(g)",
            }, indent=2))

        return 0
    except ImportError:
        print("ERROR: A.B.S.O.L.U.T.E. core not found. Run from project root.", file=sys.stderr)
        return 1


def cmd_riemann(args: argparse.Namespace) -> int:
    """P2: Riemann sphere atlas for stable VQE gradients."""
    _banner()

    try:
        abs_path = _SRC.parent.parent
        sys.path.insert(0, str(abs_path))
        from core.riemann_sphere import (
            vqe_gradient_atlas,
            vqe_gradient_chain_rule,
            check_gradient_stability
        )

        epsilon = args.epsilon
        theta = args.theta

        print(f"Riemann Sphere Atlas — VQE Gradient Stability")
        print(f"Epsilon (ε)   : {epsilon:.2e}")
        print(f"Theta (θ)     : {theta:.4f}")
        print()

        # Compute gradient
        gradient = vqe_gradient_atlas(epsilon, theta)

        print(f"Gradient computation:")
        print(f"  ∂P_fail/∂ε = {gradient:.6e}")
        print()

        # Chart selection
        if abs(epsilon) >= 1e-7:
            chart = "Chart 1 (standard gradient)"
            formula = "16εθ·sin(4εθ)"
        else:
            chart = "Chart 2 (Taylor expansion)"
            formula = "16εθ² - (64/3)ε³θ⁴"

        print(f"Chart selection:")
        print(f"  Active chart: {chart}")
        print(f"  Formula     : {formula}")
        print(f"  Boundary    : |ε| = 10⁻⁷")
        print()

        # Chain rule (if d_epsilon_d_omega provided)
        if args.d_eps_d_omega is not None:
            full_gradient = vqe_gradient_chain_rule(
                epsilon, theta, args.d_eps_d_omega
            )
            print(f"Full VQE gradient (chain rule):")
            print(f"  ∇_ω P_fail = {full_gradient:.6e}")
            print(f"  Formula: (∂P_fail/∂ε) · (∇_ω ε)")
            print()

        # Stability analysis
        if args.stability:
            print(f"Gradient stability analysis (ε ∈ [-1e-6, 1e-6]):")
            stability = check_gradient_stability(
                epsilon_range=(-1e-6, 1e-6),
                num_points=1000,
                theta=theta
            )
            print(f"  Max gradient     : {stability['max_gradient']:.6e}")
            print(f"  Min gradient     : {stability['min_gradient']:.6e}")
            print(f"  Continuity error : {stability['continuity_error']:.6e}")
            print(f"  At ε=0           : {stability['at_zero']:.6e}")
            print()

        print(f"Riemann sphere: S² ≅ ℂ ∪ {{∞}}")
        print(f"C^1 continuity via cubic Hermite blending")
        print(f"  w(t) = 3t² - 2t³")

        if args.json:
            result = {
                "epsilon": epsilon,
                "theta": theta,
                "gradient": gradient,
                "chart": chart,
                "formula": formula,
            }
            if args.d_eps_d_omega is not None:
                result["full_gradient"] = full_gradient
            if args.stability:
                result["stability"] = stability
            print(json.dumps(result, indent=2))

        return 0
    except ImportError:
        print("ERROR: A.B.S.O.L.U.T.E. core not found. Run from project root.", file=sys.stderr)
        return 1


def cmd_mission(args: argparse.Namespace) -> int:
    """ZSU Mission Profile Builder — interactive terminal chat."""
    try:
        from mission_builder import run_chat, MissionProfile
        from mission_builder.chat import _flash_single_drone, _show_profile, _con
    except ImportError as exc:
        print(f"ERROR: mission_builder module not found: {exc}", file=sys.stderr)
        return 1

    profiles_dir = Path(args.profiles) if args.profiles else (
        Path(__file__).parent.parent / "profiles"
    )
    simulation = not args.real  # --real disables simulation

    # ── --list: show saved profiles ──────────────────────────────────────────
    if args.list:
        profiles = MissionProfile.list_profiles(profiles_dir)
        if not profiles:
            print("  Збережених профілів не знайдено.")
            print(f"  Директорія: {profiles_dir}")
            return 0
        print(f"\n  Збережені профілі місій ({profiles_dir}):")
        print("  " + "─" * 50)
        for path in profiles:
            try:
                p = MissionProfile.load(path)
                arm = "СТРОГИЙ" if p.arm_permit_strict else "ТЕСТ"
                print(f"  {p.unit_id:<24} {p.mission_ua:<14} {p.sector:<6} "
                      f"FHSS={p.fhss_band_mhz:.0f}МГц  x{p.swarm_size}  ARM={arm}")
            except Exception:
                print(f"  {path.name}  (помилка завантаження)")
        print()
        return 0

    # ── --load UNIT_ID: load + flash existing profile ─────────────────────────
    if args.load:
        unit_id = args.load
        candidates = [
            profiles_dir / f"{unit_id}.yaml",
            profiles_dir / f"{unit_id}.yml",
            profiles_dir / f"{unit_id}.json",
        ]
        path = next((c for c in candidates if c.exists()), None)
        if not path:
            print(f"  ERROR: профіль '{unit_id}' не знайдено в {profiles_dir}",
                  file=sys.stderr)
            return 1
        try:
            profile = MissionProfile.load(path)
        except Exception as exc:
            print(f"  ERROR: не вдалося завантажити профіль: {exc}", file=sys.stderr)
            return 1

        con = _con()
        _show_profile(con, profile)
        mode = "[SIM]" if simulation else "[REAL]"
        print(f"\n  Прошивка {mode}  план={profile.drone_plan}  x{profile.swarm_size} дронів")

        success = 0
        for i in range(1, profile.swarm_size + 1):
            if profile.swarm_size > 1:
                input(f"\n  Підключіть дрон {i}/{profile.swarm_size} → Enter...")
            ok = _flash_single_drone(con, profile.drone_plan, i, profile.swarm_size, simulation)
            if ok:
                success += 1
        print(f"\n  Результат: {success}/{profile.swarm_size} успішно")
        return 0 if success == profile.swarm_size else 1

    # ── Default: interactive chat ─────────────────────────────────────────────
    run_chat(profiles_dir=profiles_dir, simulation=simulation)
    return 0


# ── AQPU math (standalone, no dependency on main project) ────────────────────

_EXACT_THRESHOLD = 53   # Regime I / II boundary (matches aqpu_core.h)
_REGIME_III_N    = 1023  # Regime II / III boundary


def _aqpu_compute_p(N: int) -> tuple:
    """Returns (P: float, regime: str, theta: float, epsilon: float)."""
    if N > _REGIME_III_N:
        return 1.0, "III  (N>1023 → P=1.0 analytically)", 0.0, 0.0
    # θ = 2^(−N/2) via ldexp (exact for any integer N)
    theta = math.ldexp(1.0, -(N // 2))
    if N & 1:
        theta *= math.sqrt(0.5)          # √½ = 2^(−0.5)
    k_raw   = math.pi / (4.0 * theta) - 0.5
    k_opt   = round(k_raw)
    epsilon = k_opt - k_raw              # ε ∈ [−½, ½]
    P       = math.cos(2.0 * epsilon * theta) ** 2
    regime  = ("I  (N≤53,  bit-trick exact)"
               if N <= _EXACT_THRESHOLD
               else "II (54≤N≤1023, log-scale)")
    return P, regime, theta, epsilon


def _nines(p: float) -> str:
    """Return reliability expressed as 'N nines' string."""
    if p >= 1.0:
        return "∞"
    digits = -math.log10(max(1.0 - p, 1e-15))
    return f"{digits:.1f} nines"


# ── New commands ──────────────────────────────────────────────────────────────

def cmd_sim(args: argparse.Namespace) -> int:
    """AQPU simulation: compute P = cos²(2εθ) for any N."""
    if not getattr(args, "json", False):
        _banner()

    if args.batch:
        ns = [int(x.strip()) for x in args.batch.split(",")]
    elif args.qubits is not None:
        ns = [args.qubits]
    else:
        print("ERROR: provide --qubits N or --batch N1,N2,...", file=sys.stderr)
        return 1

    rows = []
    for N in ns:
        t0 = time.perf_counter()
        P, regime, theta, epsilon = _aqpu_compute_p(N)
        elapsed_us = (time.perf_counter() - t0) * 1e6

        rows.append({
            "N": N, "P": P, "regime": regime,
            "theta": theta, "epsilon": epsilon,
            "elapsed_us": elapsed_us,
        })

        if not args.json:
            print(f"N = {N}")
            print(f"  P        = {P:.10f}")
            print(f"  θ        = {theta:.6e}")
            print(f"  ε        = {epsilon:+.6f}")
            print(f"  Regime   : {regime}")
            print(f"  Elapsed  : {elapsed_us:.3f} µs")
            print(f"  Formula  : P = cos²(2εθ)  [Grover O(1) closed form]")
            print()

    if args.json:
        print(json.dumps(rows if len(rows) > 1 else rows[0], indent=2))

    return 0


def cmd_collapse(args: argparse.Namespace) -> int:
    """AQPU_COLLAPSE challenge-response verification."""
    if not getattr(args, "json", False):
        _banner()

    N   = args.n
    tau = args.tau

    P_ref, regime, theta, epsilon = _aqpu_compute_p(N)

    sim = args.simulate or os.environ.get("SIMULATION_MODE", "").lower() == "true"

    if not args.json:
        print(f"AQPU_COLLAPSE challenge  N = {N}")
        print(f"  P_ref    = {P_ref:.10f}  ({regime.strip()})")
        print(f"  τ        = {tau:.0e}")
        print()

    if sim:
        p_bytes = struct.pack(">f", P_ref)         # encode as float32
        P_chip  = struct.unpack(">f", p_bytes)[0]  # decode → float32 round-trip
        hmac_ok = True
        source  = "SIMULATION (float32 round-trip)"
    else:
        engine = FlashEngine.for_chip(args.port, args.chip or "stm32h743")
        try:
            resp   = engine.send_command({"cmd": "aqpu_collapse", "N": N})
            P_chip = float(resp["P"])
            hmac_ok = bool(resp.get("hmac_ok", True))
            source  = f"CHIP via {engine.protocol.value}"
        except Exception as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

    delta    = abs(P_chip - P_ref)
    math_ok  = delta <= tau
    verified = math_ok and hmac_ok
    verdict  = "VERIFIED" if verified else ("MATH_FAIL" if not math_ok else "HMAC_FAIL")

    cert_input = f"AQPU_VERIFIED:N={N}:P_chip={P_chip!r}:P_ref={P_ref!r}:delta={delta!r}"
    cert_hash  = hashlib.sha256(cert_input.encode()).hexdigest()

    if not args.json:
        print(f"  P_chip   = {P_chip:.10f}  [{source}]")
        print(f"  δ        = {delta:.3e}  (τ = {tau:.0e})")
        print(f"  math_ok  : {'✓' if math_ok  else '✗'}")
        print(f"  hmac_ok  : {'✓' if hmac_ok  else '✗'}")
        print()
        print(f"Verdict  : {verdict}")
        print(f"Cert hash: {cert_hash[:32]}...")

    if args.json:
        print(json.dumps({
            "N": N, "P_ref": P_ref, "P_chip": P_chip,
            "delta": delta, "tau": tau,
            "math_ok": math_ok, "hmac_ok": hmac_ok,
            "verdict": verdict, "cert_hash": cert_hash,
        }, indent=2))

    return 0 if verified else 1


def cmd_ring(args: argparse.Namespace) -> int:
    """SPI ring cluster: compute P_c = 1 − ∏(1−P_i)."""
    if not getattr(args, "json", False):
        _banner()

    M = args.nodes

    # Parse per-node N values
    if args.qubits:
        ns = [int(x.strip()) for x in args.qubits.split(",")]
        if len(ns) < M:
            # pad last value
            ns += [ns[-1]] * (M - len(ns))
        ns = ns[:M]
    else:
        # Default: distribute across regimes for demo
        defaults = [4, 53, 64, 256, 512, 1023, 1024]
        ns = [defaults[i % len(defaults)] for i in range(M)]

    Ps = []
    node_data = []
    for i, N in enumerate(ns):
        P, regime, theta, _ = _aqpu_compute_p(N)
        Ps.append(P)
        nines = _nines(P)
        node_data.append({"node": i, "N": N, "P": P, "regime": regime.strip(),
                          "reliability": nines})

    P_c = 1.0 - math.prod(1.0 - p for p in Ps)
    nines_c = _nines(P_c)
    cert_input   = "|".join(f"N={n['N']},P={n['P']!r}" for n in node_data)
    cert_input  += f"|ts={int(time.time())}"
    cluster_cert = hashlib.sha256(cert_input.encode()).hexdigest()

    if not args.json:
        print(f"SPI Ring Cluster — {M} nodes")
        print(f"{'Node':<6} {'N':>6} {'P_i':>14} {'Regime':<32} {'Reliability'}")
        print("-" * 80)
        for nd in node_data:
            print(f"  {nd['node']:<4} {nd['N']:>6} {nd['P']:>14.10f} "
                  f"{nd['regime']:<32} {nd['reliability']}")
        print("-" * 80)
        print(f"  P_c = 1 − ∏(1−P_i) = {P_c:.12f}  [{nines_c}]")
        print()
        print(f"  Formula (Theorem 6): independent failure complement")
        print(f"  i.i.d. assumption: nodes must have independent power/thermal domains")
        print(f"\nCluster cert: {cluster_cert[:32]}...")

    if args.json:
        print(json.dumps({
            "nodes": node_data,
            "P_c": P_c,
            "reliability": nines_c,
            "cluster_cert": cluster_cert,
            "formula": "P_c = 1 - prod(1 - P_i)",
        }, indent=2))

    return 0


def cmd_export(args: argparse.Namespace) -> int:
    """Export compiled AQPU C firmware to file or stdout."""
    _banner()

    chip_id = args.chip.lower().replace("-", "")
    task    = args.task

    print(f"Compiling AQPU firmware for {chip_id} (task: {task}, qubits: {args.qubits})...")
    try:
        compiled = compile_for_chip(chip_id, qubits=args.qubits, task_description=task)
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    c_code = compiled.c_code
    lines  = c_code.splitlines()

    print(f"  Branch : {compiled.branch.upper()}")
    print(f"  Engine : {compiled.engine}")
    print(f"  Lines  : {len(lines)}")

    if args.out:
        out_path = Path(args.out)
        out_path.write_text(c_code, encoding="utf-8")
        size_kb = out_path.stat().st_size / 1024
        print(f"  Written: {out_path}  ({size_kb:.1f} KB)")
    else:
        print()
        print(c_code)

    return 0


def cmd_refdesign(args: argparse.Namespace) -> int:
    """AQPU Reference Chip — behavioral simulation (RISC-V RV32IMFC + AQPU ext)."""
    if not getattr(args, "json", False):
        _banner()

    try:
        from aqpu_refdesign import ReferenceChip
    except ImportError as exc:
        print(f"ERROR: aqpu_refdesign module not found: {exc}", file=sys.stderr)
        return 1

    chip = ReferenceChip()
    vectors = chip.generate_test_vectors(n_tests=args.test_vectors)
    status = chip.status()
    passport = chip.mathematical_passport()

    if not args.json:
        print(f"AQPU Reference Chip — {status['chip_id']}  (ISA v{status['isa_version']})")
        print(f"  Clock    : {status['clock_mhz']} MHz")
        print(f"  SRAM     : {status['sram_mb']} MB   Flash: {status['flash_mb']} MB")
        print(f"  DAC      : {status['dac_bits']}-bit   Tier: {status['tier']}")
        print(f"  FPU      : {'yes' if status['fpu'] else 'no'}   PQC (Kyber-768): {'yes' if status['pqc_hw'] else 'no'}")
        print(f"  PUF seed : {status['puf_seed_hint']}")
        print()
        print(f"Test vectors ({len(vectors)}):")
        for v in vectors:
            print(f"  {v['mnemonic']:<10} {v['encoding_hex']}  inputs={v['inputs']}  expected_rd={v['expected_rd']}")
        print()
        print(f"Cycles executed : {status['cycles_executed']}")
        print(f"Power estimate  : {status['power_mw']} mW")
        print(f"Passport hash   : {passport['passport_hash'][:32]}...")

    if args.json:
        print(json.dumps({
            "status": status,
            "passport": passport,
            "test_vectors": vectors,
        }, indent=2))

    return 0


def cmd_dma_sim(args: argparse.Namespace) -> int:
    """STM32H7 DMA ping-pong + DTCM layout + FHSS MAC filter edge profile."""
    if not getattr(args, "json", False):
        _banner()

    try:
        from stm32_edge import build_edge_profile
    except ImportError as exc:
        print(f"ERROR: stm32_edge module not found: {exc}", file=sys.stderr)
        return 1

    profile = build_edge_profile(
        n_qubits=args.qubits,
        packet_size=args.packet_size,
        n_fhss_channels=args.fhss_channels,
        hop_interval_ms=args.hop_interval,
        target_ms=args.target_ms,
    )
    summary = profile.summary()

    if not args.json:
        print(f"STM32H7 Edge AI Profile — DMA Ping-Pong + FHSS")
        print(f"  Qubits (N)          : {summary['n_qubits']}")
        print(f"  CPU clock           : {summary['cpu_clock_mhz']} MHz")
        print(f"  DMA transfer        : {summary['dma_transfer_us']} µs")
        print(f"  AQPU inference      : {summary['inference_latency_ms']} ms")
        print(f"  Total pipeline      : {summary['total_pipeline_ms']} ms")
        print(f"  Target              : {summary['target_latency_ms']} ms")
        print(f"  Target met          : {'yes' if summary['target_met'] else 'NO'}")
        print()
        dtcm = summary["dtcm_layout"]
        print(f"DTCM ping-pong layout:")
        print(f"  Ping buffer  : {dtcm['ping_buffer_addr']}")
        print(f"  Pong buffer  : {dtcm['pong_buffer_addr']}")
        print(f"  DTCM remaining: {dtcm['dtcm_remaining_kb']} KB")
        print()
        fhss = summary["fhss_spec"]
        print(f"FHSS MAC filter:")
        print(f"  Channels     : {fhss['n_channels']}   Hop interval: {fhss['hop_interval_ms']} ms")
        print(f"  Filter mode  : {fhss['filter_mode']}")

    if args.json:
        print(json.dumps(summary, indent=2))

    return 0 if summary["target_met"] else 1


_DRONE_PLANS = ("FPV_KIT", "MAVIC_TYPE", "BAYRAKTAR_TYPE")


def cmd_drone_flash(args: argparse.Namespace) -> int:
    """Standalone multi-step drone flash + AQPU_COLLAPSE verification (no chat)."""
    if not getattr(args, "json", False):
        _banner()

    try:
        from drone_profile import (
            DroneFlasher, PLAN_FPV_KIT, PLAN_MAVIC_TYPE, PLAN_BAYRAKTAR_TYPE,
        )
    except ImportError as exc:
        print(f"ERROR: drone_profile module not found: {exc}", file=sys.stderr)
        return 1

    plans = {
        "FPV_KIT":        PLAN_FPV_KIT,
        "MAVIC_TYPE":     PLAN_MAVIC_TYPE,
        "BAYRAKTAR_TYPE": PLAN_BAYRAKTAR_TYPE,
    }
    plan = plans[args.plan]
    sim = not args.real

    if not args.json:
        print(f"Drone flash plan: {plan.drone_name}  ({len(plan.steps)} steps, {'SIMULATION' if sim else 'REAL HARDWARE'})")

    fw_map = {s.chip_id: b"AQPU\x01" + b"\xaa" * 251 for s in plan.steps}
    flasher = DroneFlasher(firmware_map=fw_map, simulation=sim)
    report = flasher.execute(plan)

    if not args.json:
        for step in report.steps:
            mark = "✓" if step.flash_ok else "✗"
            aqpu_mark = "✓" if step.aqpu_verified else ("-" if step.role.value != "aqpu_security" else "✗")
            print(f"  [{mark}] {step.role.value:<18} {step.chip_id:<12} flash_ok={step.flash_ok} aqpu_verified[{aqpu_mark}]"
                  + (f"  error={step.error}" if step.error else ""))
        print()
        print(f"ARM_PERMIT: {report.arm_permit}   all_ok: {report.all_ok}")
        if report.abort_reason:
            print(f"Abort reason: {report.abort_reason}", file=sys.stderr)

    if args.json:
        print(json.dumps({
            "drone_name": report.drone_name,
            "all_ok": report.all_ok,
            "arm_permit": report.arm_permit,
            "abort_reason": report.abort_reason,
            "steps": [
                {
                    "role": s.role.value, "chip_id": s.chip_id, "protocol": s.protocol,
                    "flash_ok": s.flash_ok, "verify_ok": s.verify_ok,
                    "aqpu_verified": s.aqpu_verified, "cert_hash": s.cert_hash,
                    "error": s.error,
                }
                for s in report.steps
            ],
        }, indent=2))

    return 0 if report.arm_permit else 1


# ── Entry point ───────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="up",
        description="Universal Programmer CLI — RealityForge Ω-7 MAXIMA",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # profile
    p = sub.add_parser("profile", help="Auto-detect chip via SWD/JTAG")
    p.add_argument("--port", default="SIM", help="Serial/USB port")
    p.add_argument("--json", action="store_true", help="Emit machine-readable JSON instead of text")
    p.add_argument("--simulate", action="store_true", help="Simulate detection instead of probing real hardware")

    # flash
    p = sub.add_parser("flash", help="Compile and flash AQPU firmware")
    p.add_argument("--chip", required=True, help="Chip ID (e.g. stm32h743)")
    p.add_argument("--port", default="SIM", help="Serial/USB port")
    p.add_argument("--license", default="", help="License key")
    p.add_argument("--qubits", type=int, default=100, help="Number of qubits N to compile for")
    p.add_argument("--task", default="search", help="Task description passed to O.M.N.I. Compiler")
    p.add_argument("--verify", action="store_true", default=True, help="Run post-flash AQPU ISA verification (default: on)")
    p.add_argument("--json", action="store_true", help="Emit machine-readable JSON instead of text")
    p.add_argument("--simulate", action="store_true", help="Simulate flashing instead of using real hardware")

    # verify
    p = sub.add_parser("verify", help="Post-flash AQPU ISA verification")
    p.add_argument("--port", default="SIM", help="Serial/USB port")
    p.add_argument("--chip", default=None, help="Chip ID (default: auto-detected from --port)")
    p.add_argument("--json", action="store_true", help="Emit machine-readable JSON instead of text")
    p.add_argument("--simulate", action="store_true", help="Simulate verification instead of using real hardware")

    # update
    p = sub.add_parser("update", help="OTA firmware update")
    p.add_argument("--port", default="SIM", help="Serial/USB port")
    p.add_argument("--chip", default="stm32h743", help="Chip ID (e.g. stm32h743)")
    p.add_argument("--qubits", type=int, default=100, help="Number of qubits N to compile for")
    p.add_argument("--task", default="search", help="Task description passed to O.M.N.I. Compiler")
    p.add_argument("--simulate", action="store_true", help="Simulate the update instead of using real hardware")

    # chips
    sub.add_parser("chips", help="List supported chip profiles")

    # sim
    p = sub.add_parser("sim", help="AQPU simulation: P = cos²(2εθ) for any N")
    p.add_argument("--qubits", type=int, help="Number of qubits N")
    p.add_argument("--batch", help="Comma-separated N values (e.g. 4,16,64,1024)")
    p.add_argument("--json", action="store_true", help="Emit machine-readable JSON instead of text")

    # collapse
    p = sub.add_parser("collapse", help="AQPU_COLLAPSE challenge-response verification")
    p.add_argument("--n", type=int, default=64, help="Challenge N (4..1023)")
    p.add_argument("--port", default="SIM", help="Serial/USB port")
    p.add_argument("--chip", default="stm32h743", help="Chip ID (e.g. stm32h743)")
    p.add_argument("--tau", type=float, default=1e-4, help="Verification threshold")
    p.add_argument("--simulate", action="store_true", help="Simulate the chip response instead of using real hardware")
    p.add_argument("--json", action="store_true", help="Emit machine-readable JSON instead of text")

    # ring
    p = sub.add_parser("ring", help="SPI ring cluster: P_c = 1 − ∏(1−P_i)")
    p.add_argument("--nodes", type=int, default=3, help="Number of cluster nodes")
    p.add_argument("--qubits", help="Comma-separated N per node (e.g. 4,64,1023)")
    p.add_argument("--simulate", action="store_true", help="Simulate cluster nodes instead of using real hardware")
    p.add_argument("--json", action="store_true", help="Emit machine-readable JSON instead of text")

    # export
    p = sub.add_parser("export", help="Export compiled C firmware to file or stdout")
    p.add_argument("--chip", required=True, help="Chip ID (e.g. stm32h743)")
    p.add_argument("--qubits", type=int, default=100, help="Number of qubits N to compile for")
    p.add_argument("--task", default="search", help="Task description passed to O.M.N.I. Compiler")
    p.add_argument("--out", help="Output file path (omit for stdout)")

    # refdesign
    p = sub.add_parser("refdesign", help="AQPU Reference Chip behavioral simulation (RISC-V RV32IMFC + AQPU ext)")
    p.add_argument("--test-vectors", type=int, default=8, help="Number of ISA test vectors to generate (max 8)")
    p.add_argument("--json", action="store_true", help="Emit machine-readable JSON instead of text")

    # dma-sim
    p = sub.add_parser("dma-sim", help="STM32H7 DMA ping-pong + DTCM layout + FHSS MAC filter edge profile")
    p.add_argument("--qubits", type=int, default=512, help="AQPU dimensionality N for the edge inference profile")
    p.add_argument("--packet-size", type=int, default=14, dest="packet_size", help="Radio packet size in bytes")
    p.add_argument("--fhss-channels", type=int, default=64, dest="fhss_channels", help="Number of FHSS hop channels")
    p.add_argument("--hop-interval", type=float, default=10.0, dest="hop_interval", help="Frequency hop period in ms")
    p.add_argument("--target-ms", type=float, default=17.0, dest="target_ms", help="End-to-end latency target in ms")
    p.add_argument("--json", action="store_true", help="Emit machine-readable JSON instead of text")

    # drone-flash
    p = sub.add_parser("drone-flash", help="Standalone multi-step drone flash + AQPU_COLLAPSE verification (no chat)")
    p.add_argument("--plan", choices=_DRONE_PLANS, default="FPV_KIT", help="Drone hardware plan to flash")
    p.add_argument("--real", action="store_true", help="Flash real hardware (default: simulation)")
    p.add_argument("--json", action="store_true", help="Emit machine-readable JSON instead of text")

    # P0+P1+P2 mathematical tools
    # poincare
    p = sub.add_parser(
        "poincare", help="P1: Geometric engine selection via Poincaré disk")
    p.add_argument("--qubits", type=int, help="Number of qubits")
    p.add_argument("--json", action="store_true", help="Emit machine-readable JSON instead of text")

    # ricci
    p = sub.add_parser(
        "ricci", help="P2: Ricci flow energy landscape smoothing")
    p.add_argument("--grid", default="10x10",
                   help="Grid size (e.g., 10x10 or 5)")
    p.add_argument("--max-iter", type=int, default=100,
                   help="Maximum iterations")
    p.add_argument("--tol", type=float, default=1e-6,
                   help="Convergence tolerance")
    p.add_argument("--lr", type=float, default=0.01, help="Learning rate")
    p.add_argument("--seed", type=int, default=42, help="Random seed")
    p.add_argument("--verbose", action="store_true", help="Print per-iteration convergence detail")
    p.add_argument("--json", action="store_true", help="Emit machine-readable JSON instead of text")

    # riemann
    p = sub.add_parser(
        "riemann", help="P2: Riemann sphere atlas for VQE gradients")
    p.add_argument("--epsilon", type=float, default=0.0,
                   help="Epsilon parameter")
    p.add_argument("--theta", type=float, default=0.5, help="Theta parameter")
    p.add_argument("--d-eps-d-omega", type=float, help="dε/dω for chain rule")
    p.add_argument("--stability", action="store_true",
                   help="Run stability analysis")
    p.add_argument("--json", action="store_true", help="Emit machine-readable JSON instead of text")

    # mission — ZSU Mission Profile Builder (chat)
    p = sub.add_parser(
        "mission",
        help="ZSU Mission Profile Builder — interactive chat for drone firmware",
    )
    p.add_argument("--simulate", action="store_true", default=True,
                   help="Simulation mode (no hardware needed, default: on)")
    p.add_argument("--real", action="store_true",
                   help="Real hardware flash (disables simulation)")
    p.add_argument("--profiles", default=None,
                   help="Directory for profile YAML files (default: up-cli/profiles/)")
    p.add_argument("--list", action="store_true",
                   help="List all saved mission profiles and exit")
    p.add_argument("--load", default=None, metavar="UNIT_ID",
                   help="Load existing profile by unit_id and flash immediately")

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    handlers = {
        "profile":  cmd_profile,
        "flash":    cmd_flash,
        "verify":   cmd_verify,
        "update":   cmd_update,
        "chips":    cmd_chips,
        "sim":      cmd_sim,
        "collapse": cmd_collapse,
        "ring":     cmd_ring,
        "export":   cmd_export,
        "poincare": cmd_poincare,
        "ricci":    cmd_ricci,
        "riemann":  cmd_riemann,
        "mission":  cmd_mission,
        "refdesign":   cmd_refdesign,
        "dma-sim":     cmd_dma_sim,
        "drone-flash": cmd_drone_flash,
    }
    return handlers[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
