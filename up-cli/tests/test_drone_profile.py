"""
Drone Profile test suite — GAP-1 and GAP-2 coverage.

GAP-1: DroneFlasher multi-step sequence with ARM_PERMIT gate.
GAP-2: RP2040 UF2 flash followed by AQPU_COLLAPSE UART challenge.

All tests use simulation=True — no physical hardware required.
"""
import sys
import hashlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from drone_profile import (
    DroneChipRole,
    DroneStep,
    DroneFlashPlan,
    StepResult,
    DroneFlashReport,
    DroneFlasher,
    flash_uf2_and_verify,
    PLAN_FPV_KIT,
    PLAN_MAVIC_TYPE,
    PLAN_BAYRAKTAR_TYPE,
)

FIRMWARE_MAP = {
    "rp2040":      b"AQPU\x01" + b"\xaa" * 251,
    "stm32f103":   b"AQPU\x01" + b"\xbb" * 251,
    "stm32h743":   b"AQPU\x01" + b"\xcc" * 251,
    "stm32h743_fc": b"FC_FW" + b"\xdd" * 251,
    "stm32f765":   b"FC_FW" + b"\xee" * 251,
    "aqpu_security":    b"AQPU\x01" + b"\xff" * 251,
    "flight_controller": b"FC_FW" + b"\x00" * 251,
    "fhss_radio":       b"FHSS\x01" + b"\x11" * 251,
}


# ══════════════════════════════════════════════════════════════════════════════
# §1  DroneChipRole
# ══════════════════════════════════════════════════════════════════════════════

class TestDroneChipRole:

    def test_aqpu_security_value(self):
        assert DroneChipRole.AQPU_SECURITY.value == "aqpu_security"

    def test_flight_controller_value(self):
        assert DroneChipRole.FLIGHT_CONTROLLER.value == "flight_controller"

    def test_fhss_radio_value(self):
        assert DroneChipRole.FHSS_RADIO.value == "fhss_radio"

    def test_all_roles_are_strings(self):
        for role in DroneChipRole:
            assert isinstance(role.value, str)


# ══════════════════════════════════════════════════════════════════════════════
# §2  DroneStep / DroneFlashPlan
# ══════════════════════════════════════════════════════════════════════════════

class TestDroneStepDefaults:

    def test_verify_aqpu_default_true(self):
        step = DroneStep(
            role=DroneChipRole.AQPU_SECURITY,
            chip_id="rp2040",
            protocol="uf2",
            port="D:\\",
        )
        assert step.verify_aqpu is True

    def test_abort_on_fail_default_true(self):
        step = DroneStep(
            role=DroneChipRole.FLIGHT_CONTROLLER,
            chip_id="stm32f765",
            protocol="uart",
            port="COM4",
        )
        assert step.abort_on_fail is True

    def test_boot_wait_s_default(self):
        step = DroneStep(
            role=DroneChipRole.AQPU_SECURITY,
            chip_id="rp2040",
            protocol="uf2",
            port="D:\\",
        )
        assert step.boot_wait_s == 2.5

    def test_uart_port_default_none(self):
        step = DroneStep(
            role=DroneChipRole.AQPU_SECURITY,
            chip_id="rp2040",
            protocol="uf2",
            port="D:\\",
        )
        assert step.uart_port is None


# ══════════════════════════════════════════════════════════════════════════════
# §3  flash_uf2_and_verify — GAP-2
# ══════════════════════════════════════════════════════════════════════════════

class TestFlashUF2AndVerify:

    def test_simulation_flash_ok(self):
        result = flash_uf2_and_verify(
            uf2_path="fw.uf2",
            drive="D:\\",
            uart_port=None,
            simulation=True,
        )
        assert result["flash_ok"] is True

    def test_simulation_no_uart_still_verified(self):
        """simulation=True + uart_port=None → verified=True (simulate success).
        Real mode (simulation=False) + uart_port=None → verified=False (no UART jig)."""
        result = flash_uf2_and_verify(
            uf2_path="fw.uf2",
            drive="D:\\",
            uart_port=None,
            simulation=True,
        )
        assert result["aqpu_verified"] is True
        assert result["oracle_hash"] is not None
        assert len(result["oracle_hash"]) == 64

    def test_oracle_hash_is_sha256(self):
        result = flash_uf2_and_verify(
            uf2_path="fw.uf2",
            drive="D:\\",
            uart_port=None,
            simulation=True,
        )
        # SHA-256 is 64 hex chars
        assert len(result["oracle_hash"]) == 64
        int(result["oracle_hash"], 16)  # must be valid hex

    def test_no_error_in_simulation(self):
        result = flash_uf2_and_verify(
            uf2_path="fw.uf2",
            drive="D:\\",
            uart_port=None,
            simulation=True,
        )
        assert result["error"] is None

    def test_log_callback_called(self):
        logs = []
        flash_uf2_and_verify(
            uf2_path="fw.uf2",
            drive="D:\\",
            uart_port=None,
            simulation=True,
            log_cb=logs.append,
        )
        assert len(logs) > 0

    def test_sim_cert_hash_present(self):
        """simulation=True produces cert_hash even without UART (sim oracle)."""
        result = flash_uf2_and_verify(
            uf2_path="fw.uf2",
            drive="D:\\",
            uart_port=None,
            simulation=True,
        )
        assert result["cert_hash"] is not None
        assert len(result["cert_hash"]) == 64


# ══════════════════════════════════════════════════════════════════════════════
# §4  DroneFlasher — single AQPU_SECURITY step
# ══════════════════════════════════════════════════════════════════════════════

class TestDroneFlasherSingleAQPU:

    def _flasher(self):
        return DroneFlasher(firmware_map=FIRMWARE_MAP, simulation=True)

    def test_single_aqpu_step_ok(self):
        plan = DroneFlashPlan(
            drone_name="test_fpv",
            steps=[
                DroneStep(
                    role=DroneChipRole.AQPU_SECURITY,
                    chip_id="stm32f103",
                    protocol="uart",
                    port="SIM",
                )
            ],
        )
        report = self._flasher().execute(plan)
        assert report.steps[0].flash_ok is True

    def test_single_aqpu_sim_verified(self):
        """Simulation must return aqpu_verified=True for AQPU_SECURITY."""
        plan = DroneFlashPlan(
            drone_name="test_sim",
            steps=[
                DroneStep(
                    role=DroneChipRole.AQPU_SECURITY,
                    chip_id="stm32f103",
                    protocol="uart",
                    port="SIM",
                )
            ],
        )
        report = self._flasher().execute(plan)
        assert report.steps[0].aqpu_verified is True

    def test_arm_permit_granted_after_aqpu_verify(self):
        plan = DroneFlashPlan(
            drone_name="test_permit",
            steps=[
                DroneStep(
                    role=DroneChipRole.AQPU_SECURITY,
                    chip_id="stm32f103",
                    protocol="uart",
                    port="SIM",
                )
            ],
        )
        report = self._flasher().execute(plan)
        assert report.arm_permit is True

    def test_cert_hash_present_after_aqpu_verify(self):
        plan = DroneFlashPlan(
            drone_name="test_cert",
            steps=[
                DroneStep(
                    role=DroneChipRole.AQPU_SECURITY,
                    chip_id="stm32h743",
                    protocol="swd",
                    port="SIM",
                )
            ],
        )
        report = self._flasher().execute(plan)
        assert report.steps[0].cert_hash is not None
        assert len(report.steps[0].cert_hash) == 64

    def test_bytes_written_matches_firmware(self):
        plan = DroneFlashPlan(
            drone_name="test_bytes",
            steps=[
                DroneStep(
                    role=DroneChipRole.AQPU_SECURITY,
                    chip_id="rp2040",
                    protocol="uf2",
                    port="D:\\",
                )
            ],
        )
        report = self._flasher().execute(plan)
        assert report.steps[0].bytes_written == len(FIRMWARE_MAP["rp2040"])


# ══════════════════════════════════════════════════════════════════════════════
# §5  DroneFlasher — abort gate
# ══════════════════════════════════════════════════════════════════════════════

class TestDroneFlasherAbortGate:

    def test_missing_firmware_aborts(self):
        flasher = DroneFlasher(firmware_map={}, simulation=True)
        plan = DroneFlashPlan(
            drone_name="test_abort",
            steps=[
                DroneStep(
                    role=DroneChipRole.AQPU_SECURITY,
                    chip_id="stm32h743",
                    protocol="swd",
                    port="SIM",
                    abort_on_fail=True,
                ),
                DroneStep(
                    role=DroneChipRole.FLIGHT_CONTROLLER,
                    chip_id="stm32f765",
                    protocol="uart",
                    port="SIM",
                    abort_on_fail=True,
                ),
            ],
        )
        report = flasher.execute(plan)
        assert report.abort_reason is not None
        # Second step must be skipped
        assert len(report.steps) == 1

    def test_arm_permit_denied_after_abort(self):
        flasher = DroneFlasher(firmware_map={}, simulation=True)
        plan = DroneFlashPlan(
            drone_name="test_no_permit",
            steps=[
                DroneStep(
                    role=DroneChipRole.AQPU_SECURITY,
                    chip_id="missing_chip",
                    protocol="swd",
                    port="SIM",
                    abort_on_fail=True,
                ),
            ],
        )
        report = flasher.execute(plan)
        assert report.arm_permit is False

    def test_non_abort_step_continues_on_failure(self):
        flasher = DroneFlasher(firmware_map={"rp2040": FIRMWARE_MAP["rp2040"]},
                                simulation=True)
        plan = DroneFlashPlan(
            drone_name="test_continue",
            steps=[
                DroneStep(
                    role=DroneChipRole.AQPU_SECURITY,
                    chip_id="missing_security",
                    protocol="uart",
                    port="SIM",
                    abort_on_fail=False,  # don't abort
                ),
                DroneStep(
                    role=DroneChipRole.FHSS_RADIO,
                    chip_id="rp2040",
                    protocol="uf2",
                    port="SIM",
                    abort_on_fail=False,
                ),
            ],
        )
        report = flasher.execute(plan)
        assert len(report.steps) == 2  # both steps ran


# ══════════════════════════════════════════════════════════════════════════════
# §6  DroneFlasher — multi-step plans
# ══════════════════════════════════════════════════════════════════════════════

class TestDroneFlasherMultiStep:

    def test_mavic_type_all_steps_run(self):
        flasher = DroneFlasher(firmware_map=FIRMWARE_MAP, simulation=True)
        report = flasher.execute(PLAN_MAVIC_TYPE)
        assert len(report.steps) == 2

    def test_mavic_type_arm_permit(self):
        flasher = DroneFlasher(firmware_map=FIRMWARE_MAP, simulation=True)
        report = flasher.execute(PLAN_MAVIC_TYPE)
        assert report.arm_permit is True

    def test_mavic_type_aqpu_step_verified(self):
        flasher = DroneFlasher(firmware_map=FIRMWARE_MAP, simulation=True)
        report = flasher.execute(PLAN_MAVIC_TYPE)
        aqpu_steps = [s for s in report.steps if s.role == DroneChipRole.AQPU_SECURITY]
        assert all(s.aqpu_verified for s in aqpu_steps)

    def test_mavic_type_fc_step_flash_ok(self):
        flasher = DroneFlasher(firmware_map=FIRMWARE_MAP, simulation=True)
        report = flasher.execute(PLAN_MAVIC_TYPE)
        fc_steps = [s for s in report.steps if s.role == DroneChipRole.FLIGHT_CONTROLLER]
        assert all(s.flash_ok for s in fc_steps)

    def test_bayraktar_three_steps(self):
        flasher = DroneFlasher(firmware_map=FIRMWARE_MAP, simulation=True)
        report = flasher.execute(PLAN_BAYRAKTAR_TYPE)
        assert len(report.steps) == 3

    def test_bayraktar_arm_permit(self):
        flasher = DroneFlasher(firmware_map=FIRMWARE_MAP, simulation=True)
        report = flasher.execute(PLAN_BAYRAKTAR_TYPE)
        assert report.arm_permit is True

    def test_fpv_kit_uf2_flash_ok(self):
        flasher = DroneFlasher(firmware_map=FIRMWARE_MAP, simulation=True)
        report = flasher.execute(PLAN_FPV_KIT)
        assert report.steps[0].flash_ok is True

    def test_fpv_kit_uf2_role_is_aqpu_security(self):
        assert PLAN_FPV_KIT.steps[0].role == DroneChipRole.AQPU_SECURITY

    def test_fpv_kit_protocol_is_uf2(self):
        assert PLAN_FPV_KIT.steps[0].protocol == "uf2"


# ══════════════════════════════════════════════════════════════════════════════
# §7  ARM_PERMIT gate — security invariants
# ══════════════════════════════════════════════════════════════════════════════

class TestArmPermitGate:

    def test_arm_permit_false_without_aqpu_security_step(self):
        """A plan with only FC steps must NOT grant ARM_PERMIT."""
        flasher = DroneFlasher(firmware_map=FIRMWARE_MAP, simulation=True)
        plan = DroneFlashPlan(
            drone_name="fc_only",
            steps=[
                DroneStep(
                    role=DroneChipRole.FLIGHT_CONTROLLER,
                    chip_id="stm32f765",
                    protocol="uart",
                    port="SIM",
                    verify_aqpu=False,
                )
            ],
        )
        report = flasher.execute(plan)
        assert report.arm_permit is False

    def test_arm_permit_requires_all_aqpu_steps_verified(self):
        """Two AQPU_SECURITY steps — both must verify."""
        flasher = DroneFlasher(firmware_map=FIRMWARE_MAP, simulation=True)
        plan = DroneFlashPlan(
            drone_name="dual_aqpu",
            steps=[
                DroneStep(
                    role=DroneChipRole.AQPU_SECURITY,
                    chip_id="stm32h743",
                    protocol="swd",
                    port="SIM",
                ),
                DroneStep(
                    role=DroneChipRole.AQPU_SECURITY,
                    chip_id="rp2040",
                    protocol="uf2",
                    port="SIM",
                ),
            ],
        )
        report = flasher.execute(plan)
        aqpu_steps = [s for s in report.steps if s.role == DroneChipRole.AQPU_SECURITY]
        assert all(s.aqpu_verified for s in aqpu_steps)
        assert report.arm_permit is True

    def test_arm_permit_false_on_missing_firmware(self):
        flasher = DroneFlasher(firmware_map={}, simulation=True)
        plan = DroneFlashPlan(
            drone_name="no_fw",
            steps=[
                DroneStep(
                    role=DroneChipRole.AQPU_SECURITY,
                    chip_id="stm32h743",
                    protocol="swd",
                    port="SIM",
                )
            ],
        )
        report = flasher.execute(plan)
        assert report.arm_permit is False

    def test_drone_name_in_report(self):
        flasher = DroneFlasher(firmware_map=FIRMWARE_MAP, simulation=True)
        report = flasher.execute(PLAN_FPV_KIT)
        assert report.drone_name == "fpv_kit"

    def test_no_abort_reason_on_success(self):
        flasher = DroneFlasher(firmware_map=FIRMWARE_MAP, simulation=True)
        report = flasher.execute(PLAN_MAVIC_TYPE)
        assert report.abort_reason is None

    def test_all_ok_true_on_success(self):
        flasher = DroneFlasher(firmware_map=FIRMWARE_MAP, simulation=True)
        report = flasher.execute(PLAN_MAVIC_TYPE)
        assert report.all_ok is True


# ══════════════════════════════════════════════════════════════════════════════
# §8  DroneFlashReport._compute()
# ══════════════════════════════════════════════════════════════════════════════

class TestDroneFlashReportCompute:

    def _report_with(self, steps):
        r = DroneFlashReport(drone_name="test")
        r.steps = steps
        r._compute()
        return r

    def test_all_ok_false_if_flash_failed(self):
        steps = [
            StepResult(role=DroneChipRole.AQPU_SECURITY, chip_id="rp2040",
                       protocol="uf2", flash_ok=False, aqpu_verified=False),
        ]
        r = self._report_with(steps)
        assert r.all_ok is False

    def test_arm_permit_false_if_aqpu_not_verified(self):
        steps = [
            StepResult(role=DroneChipRole.AQPU_SECURITY, chip_id="rp2040",
                       protocol="uf2", flash_ok=True, aqpu_verified=False),
        ]
        r = self._report_with(steps)
        assert r.arm_permit is False

    def test_arm_permit_true_all_aqpu_verified(self):
        steps = [
            StepResult(role=DroneChipRole.AQPU_SECURITY, chip_id="stm32f103",
                       protocol="uart", flash_ok=True, aqpu_verified=True),
            StepResult(role=DroneChipRole.FLIGHT_CONTROLLER, chip_id="stm32f765",
                       protocol="uart", flash_ok=True, aqpu_verified=True),
        ]
        r = self._report_with(steps)
        assert r.arm_permit is True

    def test_arm_permit_false_with_abort_reason(self):
        steps = [
            StepResult(role=DroneChipRole.AQPU_SECURITY, chip_id="stm32h743",
                       protocol="swd", flash_ok=True, aqpu_verified=True),
        ]
        r = self._report_with(steps)
        r.abort_reason = "Unexpected error"
        r._compute()
        assert r.arm_permit is False
