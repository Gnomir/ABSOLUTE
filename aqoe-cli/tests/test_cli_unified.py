"""Tests for aqoe-cli `unified` subcommand (K-336) -- no network calls."""

import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent))

from aqoe_cli.main import build_parser, cmd_unified


# ---------------------------------------------------------------------------
# TestUnifiedParser -- argument parsing
# ---------------------------------------------------------------------------

class TestUnifiedParser(unittest.TestCase):
    def setUp(self):
        self.parser = build_parser()

    def test_upload_parses_file(self):
        args = self.parser.parse_args(["unified", "upload", "library.csv"])
        self.assertEqual(args.unified_command, "upload")
        self.assertEqual(args.file, "library.csv")

    def test_upload_defaults(self):
        args = self.parser.parse_args(["unified", "upload", "lib.csv"])
        self.assertEqual(args.min_score, 0.85)
        self.assertEqual(args.top_k, 100)
        self.assertEqual(args.dim_n, 78.0)
        self.assertEqual(args.pocket_volume, 250.0)
        self.assertEqual(args.qubits, 1023)
        self.assertEqual(args.structural_filter, "PAINS")
        self.assertEqual(args.cascade_depth, "full")
        self.assertIsNone(args.target)
        self.assertFalse(args.certify)
        self.assertFalse(args.no_wait)
        # K-452 (03.10.2026): the backend's own default is True
        # (K-298/K-384) -- this CLI default must match it, same as the
        # website never sending the field also gets True.
        self.assertTrue(args.soft_margin_gating)
        self.assertEqual(args.soft_margin_threshold, 0.15)

    def test_no_soft_margin_gating_disables_it(self):
        """K-452: the old `action="store_true"` (default False) could
        only ever re-affirm the backend's already-True default -- there
        was no way to reach soft_margin_gating=False from this CLI at
        all. BooleanOptionalAction's --no-soft-margin-gating fixes that."""
        args = self.parser.parse_args(["unified", "upload", "lib.csv", "--no-soft-margin-gating"])
        self.assertFalse(args.soft_margin_gating)

    def test_upload_all_flags(self):
        args = self.parser.parse_args([
            "unified", "upload", "lib.csv.gz",
            "--target", "egfr", "--min-score", "0.9", "--top-k", "50",
            "--dim-n", "50", "--pocket-volume", "300", "--qubits", "512",
            "--structural-filter", "BRENK", "--gate-on-structural-filter",
            "--cascade-depth", "stage0_1", "--detailed-rejection-log",
            "--precognition-presample", "--soft-margin-gating",
            "--soft-margin-threshold", "0.2", "--pareto-select", "--certify",
            "--no-wait", "--output", "out.csv", "--json", "--quiet",
        ])
        self.assertEqual(args.target, "egfr")
        self.assertEqual(args.min_score, 0.9)
        self.assertEqual(args.top_k, 50)
        self.assertEqual(args.qubits, 512)
        self.assertEqual(args.structural_filter, "BRENK")
        self.assertTrue(args.gate_on_structural_filter)
        self.assertEqual(args.cascade_depth, "stage0_1")
        self.assertTrue(args.detailed_rejection_log)
        self.assertTrue(args.precognition_presample)
        self.assertTrue(args.soft_margin_gating)
        self.assertEqual(args.soft_margin_threshold, 0.2)
        self.assertTrue(args.pareto_select)
        self.assertTrue(args.certify)
        self.assertTrue(args.no_wait)
        self.assertEqual(args.output, "out.csv")

    def test_jobs_parses(self):
        args = self.parser.parse_args(["unified", "jobs"])
        self.assertEqual(args.unified_command, "jobs")
        self.assertEqual(args.limit, 10)

    def test_status_parses_job_id(self):
        args = self.parser.parse_args(["unified", "status", "job-xyz"])
        self.assertEqual(args.unified_command, "status")
        self.assertEqual(args.job_id, "job-xyz")

    def test_missing_subcommand_errors(self):
        with self.assertRaises(SystemExit):
            self.parser.parse_args(["unified"])


# ---------------------------------------------------------------------------
# TestUnifiedUploadCmd
# ---------------------------------------------------------------------------

_UPLOAD_RESPONSE = {"status": "ok", "job_id": "job-u1", "job_status": "queued", "total_input": 2}

_COMPLETED_JOB = {
    "status": "completed", "job_id": "job-u1",
    "total_input": 2, "stage0_survivors": 2, "stage1_survivors": 2,
    "stage2_survivors": 2, "total_retained": 2, "mean_score": 0.94,
    "holomisha_certainty": 0.999,
    "results": [
        {"compound_id": "mol_1", "smiles": "CC(=O)Oc1ccccc1C(=O)O", "score": 0.79,
         "ic50_nm": 26.1, "pic50": 7.58, "potency_class": "POTENT",
         "qed_score": 0.8, "herg_risk": "MEDIUM"},
    ],
}


class TestUnifiedUploadCmd(unittest.TestCase):
    def setUp(self):
        self.parser = build_parser()
        self.tmp = tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="w")
        self.tmp.write("id,smiles\nmol_1,CC(=O)Oc1ccccc1C(=O)O\n")
        self.tmp.close()
        self.addCleanup(lambda: os.unlink(self.tmp.name))

    def test_missing_file_dies(self):
        args = self.parser.parse_args(["unified", "upload", "/nonexistent/path.csv"])
        with self.assertRaises(SystemExit):
            cmd_unified(args)

    def test_no_wait_prints_job_id_without_polling(self):
        args = self.parser.parse_args(["unified", "upload", self.tmp.name, "--no-wait", "--quiet"])
        captured = io.StringIO()
        with patch("aqoe_cli.main._api_call_multipart", return_value=_UPLOAD_RESPONSE) as mock_upload, \
             patch("aqoe_cli.main._api_call") as mock_poll, \
             patch("sys.stdout", captured):
            cmd_unified(args)
        mock_upload.assert_called_once()
        mock_poll.assert_not_called()
        self.assertIn("job-u1", captured.getvalue())

    def test_upload_hits_unified_endpoint(self):
        args = self.parser.parse_args(["unified", "upload", self.tmp.name, "--no-wait", "--quiet"])
        with patch("aqoe_cli.main._api_call_multipart", return_value=_UPLOAD_RESPONSE) as mock_upload:
            cmd_unified(args)
        self.assertEqual(mock_upload.call_args[0][0], "/pharma/discovery/unified/upload")

    def test_upload_polls_until_completed(self):
        args = self.parser.parse_args(["unified", "upload", self.tmp.name, "--quiet"])
        captured = io.StringIO()
        poll_results = iter([{"status": "queued"}, {"status": "running"}, _COMPLETED_JOB])
        with patch("aqoe_cli.main._api_call_multipart", return_value=_UPLOAD_RESPONSE), \
             patch("aqoe_cli.main._api_call", side_effect=lambda *a, **k: next(poll_results)), \
             patch("time.sleep", return_value=None), \
             patch("sys.stdout", captured):
            cmd_unified(args)
        out = captured.getvalue()
        self.assertIn("completed", out)
        self.assertIn("holomisha_certainty", out)

    def test_upload_forwards_target_and_certify(self):
        args = self.parser.parse_args([
            "unified", "upload", self.tmp.name,
            "--target", "egfr", "--certify", "--no-wait", "--quiet",
        ])
        with patch("aqoe_cli.main._api_call_multipart", return_value=_UPLOAD_RESPONSE) as mock_upload:
            cmd_unified(args)
        fields = mock_upload.call_args[0][3]
        self.assertEqual(fields["target"], "egfr")
        self.assertEqual(fields["certify"], "true")

    def test_upload_sends_soft_margin_gating_explicitly_both_ways(self):
        """K-452: soft_margin_gating must be sent explicitly either way
        (not conditionally-omitted like the other boolean flags here),
        since the backend's own default is True -- omitting it when the
        caller wants it off would silently re-enable it."""
        args_on = self.parser.parse_args(["unified", "upload", self.tmp.name, "--no-wait", "--quiet"])
        with patch("aqoe_cli.main._api_call_multipart", return_value=_UPLOAD_RESPONSE) as mock_upload:
            cmd_unified(args_on)
        self.assertEqual(mock_upload.call_args[0][3]["soft_margin_gating"], "true")

        args_off = self.parser.parse_args([
            "unified", "upload", self.tmp.name, "--no-soft-margin-gating", "--no-wait", "--quiet",
        ])
        with patch("aqoe_cli.main._api_call_multipart", return_value=_UPLOAD_RESPONSE) as mock_upload:
            cmd_unified(args_off)
        self.assertEqual(mock_upload.call_args[0][3]["soft_margin_gating"], "false")

    def test_upload_omits_target_when_not_set(self):
        args = self.parser.parse_args(["unified", "upload", self.tmp.name, "--no-wait", "--quiet"])
        with patch("aqoe_cli.main._api_call_multipart", return_value=_UPLOAD_RESPONSE) as mock_upload:
            cmd_unified(args)
        fields = mock_upload.call_args[0][3]
        self.assertNotIn("target", fields)
        self.assertNotIn("certify", fields)

    def test_output_writes_csv(self):
        args = self.parser.parse_args(["unified", "upload", self.tmp.name, "--quiet"])
        out_path = self.tmp.name + ".results.csv"
        args.output = out_path
        self.addCleanup(lambda: os.path.exists(out_path) and os.unlink(out_path))
        with patch("aqoe_cli.main._api_call_multipart", return_value=_UPLOAD_RESPONSE), \
             patch("aqoe_cli.main._api_call", return_value=_COMPLETED_JOB):
            cmd_unified(args)
        self.assertTrue(os.path.exists(out_path))
        content = Path(out_path).read_text()
        self.assertIn("mol_1", content)


# ---------------------------------------------------------------------------
# TestUnifiedJobsCmd / TestUnifiedStatusCmd
# ---------------------------------------------------------------------------

class TestUnifiedJobsCmd(unittest.TestCase):
    def setUp(self):
        self.parser = build_parser()

    def test_lists_jobs_table(self):
        args = self.parser.parse_args(["unified", "jobs"])
        captured = io.StringIO()
        response = {"jobs": [
            {"job_id": "job-1", "status": "completed", "source_filename": "a.csv",
             "total_input": 5, "total_retained": 3, "created_at": "2026-09-20"},
        ]}
        with patch("aqoe_cli.main._api_call", return_value=response) as mock_call, \
             patch("sys.stdout", captured):
            cmd_unified(args)
        self.assertIn("job-1", captured.getvalue())
        self.assertIn("/pharma/discovery/unified/jobs", mock_call.call_args[0][1])

    def test_json_output(self):
        args = self.parser.parse_args(["unified", "jobs", "--json"])
        captured = io.StringIO()
        response = {"jobs": [{"job_id": "job-1", "status": "completed"}]}
        with patch("aqoe_cli.main._api_call", return_value=response), patch("sys.stdout", captured):
            cmd_unified(args)
        data = json.loads(captured.getvalue())
        self.assertEqual(data[0]["job_id"], "job-1")


class TestUnifiedStatusCmd(unittest.TestCase):
    def setUp(self):
        self.parser = build_parser()

    def test_status_prints_completed_job(self):
        args = self.parser.parse_args(["unified", "status", "job-u1"])
        captured = io.StringIO()
        with patch("aqoe_cli.main._api_call", return_value=_COMPLETED_JOB) as mock_call, \
             patch("sys.stdout", captured):
            cmd_unified(args)
        self.assertIn("completed", captured.getvalue())
        self.assertEqual(mock_call.call_args[0][1], "/pharma/discovery/unified/jobs/job-u1")

    def test_status_failed_job_shows_error(self):
        args = self.parser.parse_args(["unified", "status", "job-u1"])
        captured = io.StringIO()
        failed = {"status": "failed", "error": "bad input"}
        with patch("aqoe_cli.main._api_call", return_value=failed), patch("sys.stdout", captured):
            cmd_unified(args)
        self.assertIn("bad input", captured.getvalue())


if __name__ == "__main__":
    unittest.main()
