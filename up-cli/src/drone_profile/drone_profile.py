"""
Drone Flash Profile — multi-step flash + AQPU_COLLAPSE verification.

Closes GAP-1: sequential drone flash procedure with per-step ARM_PERMIT gate.
Closes GAP-2: RP2040 UF2 path now followed by UART AQPU_COLLAPSE challenge.

Drone flash sequence for a security-hardened drone:
  Step 1 — Flash AQPU security module (RP2040/STM32F103):
              protocol=uf2|uart|swd → write firmware
              → readback verify (SWD) or UF2 copy check
              → AQPU_COLLAPSE challenge-response over UART
              → cert_hash stored in report
  Step 2 — Flash main FC (optional):
              protocol=uart|swd → write firmware
              → no AQPU_COLLAPSE (FC is not an AQPU chip)
  ARM_PERMIT = True only when ALL DroneChipRole.AQPU_SECURITY steps verified.

If any step returns abort_on_fail=True and fails → entire mission aborted.
A bricked chip never grants ARM_PERMIT.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

try:
    from flash_engine.flash import FlashEngine, FlashResult, FlashProtocol, SimulationFlashEngine
    from flash_engine.flash import generate_aqpu_firmware
except ImportError:
    from ..flash_engine.flash import FlashEngine, FlashResult, FlashProtocol, SimulationFlashEngine
    from ..flash_engine.flash import generate_aqpu_firmware


# ---------------------------------------------------------------------------
# Domain types
# ---------------------------------------------------------------------------

class DroneChipRole(str, Enum):
    AQPU_SECURITY    = "aqpu_security"       # must flash + AQPU_COLLAPSE verify
    FLIGHT_CONTROLLER = "flight_controller"  # flash only, no AQPU verify
    FHSS_RADIO       = "fhss_radio"          # RP2040 + SX1262, FHSS firmware


@dataclass
class DroneStep:
    role: DroneChipRole
    chip_id: str              # e.g. "rp2040", "stm32f103", "stm32h743"
    protocol: str             # "uf2" | "uart" | "swd" | "simulation"
    port: str                 # COM port, drive path, or "SIM"
    verify_aqpu: bool = True  # run AQPU_COLLAPSE after flash?
    uart_port: Optional[str] = None   # UF2 path: separate COM port for UART verify
    boot_wait_s: float = 2.5  # seconds before UART challenge (post-UF2)
    abort_on_fail: bool = True  # abort entire mission if this step fails


@dataclass
class DroneFlashPlan:
    drone_name: str
    steps: List[DroneStep]


@dataclass
class StepResult:
    role: DroneChipRole
    chip_id: str
    protocol: str
    flash_ok: bool = False
    verify_ok: bool = False      # readback / UF2 copy ok
    aqpu_verified: bool = False  # AQPU_COLLAPSE challenge passed
    cert_hash: Optional[str] = None
    oracle_hash: Optional[str] = None
    error: Optional[str] = None
    bytes_written: int = 0
    elapsed_ms: float = 0.0


@dataclass
class DroneFlashReport:
    drone_name: str
    steps: List[StepResult] = field(default_factory=list)
    all_ok: bool = False
    arm_permit: bool = False   # True only when ALL AQPU_SECURITY steps verified
    abort_reason: Optional[str] = None

    def _compute(self) -> None:
        security_steps = [s for s in self.steps if s.role == DroneChipRole.AQPU_SECURITY]
        all_flash_ok   = all(s.flash_ok for s in self.steps)
        all_aqpu_ok    = all(s.aqpu_verified for s in security_steps) if security_steps else False
        self.all_ok     = all_flash_ok and all_aqpu_ok
        self.arm_permit = all_aqpu_ok and all_flash_ok and not self.abort_reason


# ---------------------------------------------------------------------------
# GAP-2: RP2040 UF2 flash + post-reboot AQPU_COLLAPSE verify
# ---------------------------------------------------------------------------

def flash_uf2_and_verify(
    uf2_path: str,
    drive: str,
    uart_port: Optional[str],
    boot_wait_s: float = 2.5,
    profile_str: str = "production",
    log_cb: Optional[Callable[[str], None]] = None,
    simulation: bool = False,
) -> Dict[str, Any]:
    """
    GAP-2 fix: copy .uf2 to RP2040 drive, then send AQPU_COLLAPSE challenge.

    After copy_uf2() the board auto-resets. verify_over_uart() already waits
    _BOOT_DELAY_S (2.5 s) internally, so we skip an extra sleep here.

    If uart_port is None or simulation=True → stub verify (verified=False,
    oracle_hash present for audit log).

    Returns dict with keys: flash_ok, aqpu_verified, cert_hash, oracle_hash, error.
    """
    def _log(msg: str) -> None:
        if log_cb:
            log_cb(msg)

    result: Dict[str, Any] = {
        "flash_ok": False,
        "aqpu_verified": False,
        "cert_hash": None,
        "oracle_hash": None,
        "error": None,
    }

    # --- Step 1: copy UF2 ---
    if simulation:
        _log(f"[SIM] UF2 copy: {uf2_path} → {drive}")
        result["flash_ok"] = True
    else:
        try:
            from rp2040_uf2 import copy_uf2  # type: ignore
        except ImportError:
            try:
                import sys, pathlib
                sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] /
                                       "PATENT" / "Aqpu-flasher" / "core"))
                from rp2040_uf2 import copy_uf2  # type: ignore
            except ImportError:
                result["error"] = "rp2040_uf2 not found"
                return result

        try:
            ok = copy_uf2(uf2_path, drive,
                          progress_cb=lambda p: _log(f"UF2 copy {p:.0f}%"))
            result["flash_ok"] = bool(ok)
        except Exception as exc:
            result["error"] = f"UF2 copy error: {exc}"
            return result

        if not result["flash_ok"]:
            result["error"] = "copy_uf2 returned False"
            return result

    _log(f"UF2 copy OK — waiting {boot_wait_s:.1f}s for RP2040 reboot…")

    # --- Step 2: AQPU_COLLAPSE challenge-response ---
    if uart_port is None or simulation:
        # Stub path: no UART jig, or simulation mode (simulation=True ignores uart_port).
        # simulation=True  → verified=True  (test mode: full pipeline without hardware)
        # simulation=False → verified=False (real hardware but no UART jig attached)
        import hashlib, secrets as _sec, math as _math
        _n = _sec.randbelow(1019) + 4
        _nonce = _sec.token_hex(16)
        _theta = 2.0 ** (-_n / 2.0)
        _k = round(_math.pi / (4.0 * _theta) - 0.5)
        _eps = _k - (_math.pi / (4.0 * _theta) - 0.5)
        _p = _math.cos(2.0 * _eps * _theta) ** 2
        oracle_hash = hashlib.sha256(
            f"AQPU_HOST_ONLY:N={_n}:nonce={_nonce}:P_ref={_p:.10f}".encode()
        ).hexdigest()
        if simulation:
            cert_hash = hashlib.sha256(
                f"AQPU_SIM_UF2:N={_n}:nonce={_nonce}:P={_p:.10f}".encode()
            ).hexdigest()
            result["aqpu_verified"] = True
            result["cert_hash"]     = cert_hash
            result["oracle_hash"]   = oracle_hash
            _log(f"[SIM] UF2 AQPU_COLLAPSE OK (cert={cert_hash[:16]}…)")
        else:
            result["aqpu_verified"] = False
            result["oracle_hash"]   = oracle_hash
            result["error"]         = None
            _log(f"UART unavailable — stub oracle only (oracle_hash={oracle_hash[:16]}…)")
        return result

    # Real UART path
    try:
        import sys, pathlib
        _patent_core = str(pathlib.Path(__file__).resolve().parents[3] /
                           "PATENT" / "Aqpu-flasher" / "core")
        if _patent_core not in sys.path:
            sys.path.insert(0, _patent_core)
        from aqpu_verifier import verify_over_uart, profile_from_str, VerifyProfile  # type: ignore
    except ImportError as exc:
        result["error"] = f"aqpu_verifier import failed: {exc}"
        return result

    profile = profile_from_str(profile_str)
    verify_result = verify_over_uart(uart_port, log_cb=_log, profile=profile)

    result["aqpu_verified"] = verify_result.get("verified", False)
    result["cert_hash"]     = verify_result.get("cert_hash")
    result["oracle_hash"]   = verify_result.get("oracle_hash")
    result["error"]         = verify_result.get("error")
    return result


# ---------------------------------------------------------------------------
# GAP-1: DroneFlasher — sequential multi-chip flash with ARM_PERMIT gate
# ---------------------------------------------------------------------------

class DroneFlasher:
    """
    Execute a DroneFlashPlan step by step.

    Rules:
      - Each AQPU_SECURITY step must flash_ok AND aqpu_verified to pass.
      - Each FLIGHT_CONTROLLER / FHSS_RADIO step must flash_ok to pass.
      - If step.abort_on_fail and step fails → abort_reason set, remaining steps skipped.
      - ARM_PERMIT = True only when all AQPU_SECURITY steps are aqpu_verified.
      - Simulation mode uses SimulationFlashEngine + stub AQPU verify.
    """

    def __init__(
        self,
        firmware_map: Dict[str, bytes],
        simulation: bool = True,
        log_cb: Optional[Callable[[str], None]] = None,
    ) -> None:
        self._fw = firmware_map
        self._sim = simulation or os.environ.get("SIMULATION_MODE", "").lower() == "true"
        self._log = log_cb or (lambda msg: None)

    def execute(self, plan: DroneFlashPlan) -> DroneFlashReport:
        report = DroneFlashReport(drone_name=plan.drone_name)

        for step in plan.steps:
            step_result = self._run_step(step)
            report.steps.append(step_result)

            failed = not step_result.flash_ok or (
                step.verify_aqpu and step.role == DroneChipRole.AQPU_SECURITY
                and not step_result.aqpu_verified
            )

            if failed and step.abort_on_fail:
                report.abort_reason = (
                    f"Step {step.role.value} [{step.chip_id}] failed: "
                    f"flash_ok={step_result.flash_ok} "
                    f"aqpu_verified={step_result.aqpu_verified} "
                    f"error={step_result.error}"
                )
                self._log(f"ABORT: {report.abort_reason}")
                break

        report._compute()
        return report

    # ------------------------------------------------------------------

    def _run_step(self, step: DroneStep) -> StepResult:
        result = StepResult(
            role=step.role,
            chip_id=step.chip_id,
            protocol=step.protocol,
        )
        self._log(f"[{step.role.value}] {step.chip_id} via {step.protocol}…")

        firmware = self._fw.get(step.chip_id)
        if firmware is None:
            firmware = self._fw.get(step.role.value)
        if firmware is None:
            result.error = f"No firmware for chip_id={step.chip_id!r}"
            self._log(f"  ERROR: {result.error}")
            return result

        # --- Flash ---
        if step.protocol == "uf2":
            result = self._flash_uf2(step, result, firmware)
        else:
            result = self._flash_generic(step, result, firmware)

        if not result.flash_ok:
            return result

        # --- AQPU_COLLAPSE verify (AQPU_SECURITY role only) ---
        if step.verify_aqpu and step.role == DroneChipRole.AQPU_SECURITY:
            if step.protocol == "uf2":
                # GAP-2: post-UF2 UART verify
                v = flash_uf2_and_verify(
                    uf2_path="<already_flashed>",
                    drive=step.port,
                    uart_port=step.uart_port,
                    boot_wait_s=step.boot_wait_s,
                    simulation=self._sim,
                    log_cb=self._log,
                )
                result.aqpu_verified = v["aqpu_verified"]
                result.cert_hash     = v["cert_hash"]
                result.oracle_hash   = v["oracle_hash"]
                if v["error"]:
                    result.error = v["error"]
            else:
                v = self._aqpu_verify_uart(step)
                result.aqpu_verified = v["verified"]
                result.cert_hash     = v.get("cert_hash")
                result.oracle_hash   = v.get("oracle_hash")
                if v.get("error"):
                    result.error = v["error"]

            status = "VERIFIED ✓" if result.aqpu_verified else "FAILED ✗"
            self._log(f"  AQPU_COLLAPSE {status} cert={str(result.cert_hash)[:16]}…")

        elif step.role != DroneChipRole.AQPU_SECURITY:
            # Non-security chip: no AQPU verify required — treat as ok
            result.aqpu_verified = True

        return result

    def _flash_uf2(self, step: DroneStep, result: StepResult, firmware: bytes) -> StepResult:
        """UF2 path: simulation stores firmware in memory; real copies to drive."""
        if self._sim:
            self._log(f"  [SIM] UF2 {len(firmware)} bytes → {step.port}")
            result.flash_ok     = True
            result.verify_ok    = True
            result.bytes_written = len(firmware)
            result.elapsed_ms   = 0.5
        else:
            import tempfile, pathlib
            with tempfile.NamedTemporaryFile(suffix=".uf2", delete=False) as tmp:
                tmp.write(firmware)
                tmp_path = tmp.name
            try:
                from rp2040_uf2 import copy_uf2  # type: ignore
                ok = copy_uf2(tmp_path, step.port)
                result.flash_ok     = bool(ok)
                result.verify_ok    = bool(ok)
                result.bytes_written = len(firmware)
            except Exception as exc:
                result.error = str(exc)
            finally:
                pathlib.Path(tmp_path).unlink(missing_ok=True)
        return result

    def _flash_generic(self, step: DroneStep, result: StepResult, firmware: bytes) -> StepResult:
        """SWD / UART / simulation path."""
        engine = FlashEngine.for_chip(step.port, step.chip_id, simulation=self._sim)
        try:
            flash_result: FlashResult = engine.flash(firmware)
            result.flash_ok      = flash_result.success
            result.verify_ok     = flash_result.verified
            result.bytes_written  = flash_result.bytes_written
            result.elapsed_ms    = flash_result.elapsed_ms
            if not flash_result.success:
                result.error = flash_result.message
        except Exception as exc:
            result.error = str(exc)
        return result

    def _aqpu_verify_uart(self, step: DroneStep) -> Dict[str, Any]:
        """AQPU_COLLAPSE over UART for non-UF2 protocols."""
        if self._sim:
            import hashlib, secrets as _sec, math as _math
            _n = _sec.randbelow(1019) + 4
            _nonce = _sec.token_hex(16)
            _theta = 2.0 ** (-_n / 2.0)
            _k = round(_math.pi / (4.0 * _theta) - 0.5)
            _eps = _k - (_math.pi / (4.0 * _theta) - 0.5)
            _p = _math.cos(2.0 * _eps * _theta) ** 2
            cert_hash = hashlib.sha256(
                f"AQPU_SIM:N={_n}:nonce={_nonce}:P={_p:.10f}".encode()
            ).hexdigest()
            return {"verified": True, "cert_hash": cert_hash, "oracle_hash": cert_hash,
                    "error": None}

        try:
            import sys, pathlib
            _core = str(pathlib.Path(__file__).resolve().parents[3] /
                        "PATENT" / "Aqpu-flasher" / "core")
            if _core not in sys.path:
                sys.path.insert(0, _core)
            from aqpu_verifier import verify_over_uart, VerifyProfile  # type: ignore
            return verify_over_uart(step.port, log_cb=self._log,
                                    profile=VerifyProfile.PRODUCTION)
        except Exception as exc:
            return {"verified": False, "cert_hash": None, "oracle_hash": None,
                    "error": str(exc)}


# ---------------------------------------------------------------------------
# Pre-defined drone plans
# ---------------------------------------------------------------------------

PLAN_FPV_KIT = DroneFlashPlan(
    drone_name="fpv_kit",
    steps=[
        DroneStep(
            role=DroneChipRole.AQPU_SECURITY,
            chip_id="rp2040",
            protocol="uf2",
            port="D:\\",            # RP2040 bootloader drive — operator sets real drive
            uart_port="COM3",       # UART for post-UF2 AQPU_COLLAPSE verify
            boot_wait_s=2.5,
            abort_on_fail=True,
        ),
    ],
)

PLAN_MAVIC_TYPE = DroneFlashPlan(
    drone_name="mavic_type",
    steps=[
        DroneStep(
            role=DroneChipRole.AQPU_SECURITY,
            chip_id="stm32f103",
            protocol="uart",
            port="COM3",
            abort_on_fail=True,
        ),
        DroneStep(
            role=DroneChipRole.FLIGHT_CONTROLLER,
            chip_id="stm32f765",
            protocol="uart",
            port="COM4",
            verify_aqpu=False,
            abort_on_fail=True,
        ),
    ],
)

PLAN_BAYRAKTAR_TYPE = DroneFlashPlan(
    drone_name="bayraktar_type",
    steps=[
        DroneStep(
            role=DroneChipRole.AQPU_SECURITY,
            chip_id="stm32h743",
            protocol="swd",
            port="SWD_PROBE_1",
            abort_on_fail=True,
        ),
        DroneStep(
            role=DroneChipRole.FHSS_RADIO,
            chip_id="rp2040",
            protocol="uf2",
            port="D:\\",
            uart_port="COM5",
            abort_on_fail=True,
        ),
        DroneStep(
            role=DroneChipRole.FLIGHT_CONTROLLER,
            chip_id="stm32h743_fc",
            protocol="swd",
            port="SWD_PROBE_2",
            verify_aqpu=False,
            abort_on_fail=True,
        ),
    ],
)
