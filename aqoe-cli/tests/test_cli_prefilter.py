"""Tests for aqoe-cli `prefilter` subcommand (K-255) -- no network calls."""

import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).parent.parent))

from aqoe_cli.main import (
    build_parser,
    _encode_multipart,
    cmd_prefilter,
)


# ---------------------------------------------------------------------------
# TestPrefilterParser — argument parsing
# ---------------------------------------------------------------------------

class TestPrefilterParser(unittest.TestCase):
    def setUp(self):
        self.parser = build_parser()

    def test_upload_parses_file(self):
        args = self.parser.parse_args(["prefilter", "upload", "library.csv"])
        self.assertEqual(args.prefilter_command, "upload")
        self.assertEqual(args.file, "library.csv")

    def test_upload_defaults(self):
        args = self.parser.parse_args(["prefilter", "upload", "lib.csv"])
        self.assertEqual(args.min_score, 0.85)
        self.assertEqual(args.top_k, 100)
        self.assertEqual(args.dim_n, 78.0)
        self.assertEqual(args.pocket_volume, 250.0)
        self.assertFalse(args.no_wait)
        self.assertIsNone(args.output)

    def test_upload_all_flags(self):
        args = self.parser.parse_args([
            "prefilter", "upload", "lib.csv.gz",
            "--min-score", "0.9", "--top-k", "50", "--dim-n", "50",
            "--pocket-volume", "300", "--no-wait", "--output", "out.csv",
            "--json", "--quiet",
        ])
        self.assertEqual(args.min_score, 0.9)
        self.assertEqual(args.top_k, 50)
        self.assertEqual(args.dim_n, 50.0)
        self.assertEqual(args.pocket_volume, 300.0)
        self.assertTrue(args.no_wait)
        self.assertEqual(args.output, "out.csv")
        self.assertTrue(args.json)
        self.assertTrue(args.quiet)

    def test_jobs_parses(self):
        args = self.parser.parse_args(["prefilter", "jobs"])
        self.assertEqual(args.prefilter_command, "jobs")
        self.assertEqual(args.limit, 10)

    def test_jobs_custom_limit(self):
        args = self.parser.parse_args(["prefilter", "jobs", "--limit", "25"])
        self.assertEqual(args.limit, 25)

    def test_status_parses_job_id(self):
        args = self.parser.parse_args(["prefilter", "status", "job-abc-123"])
        self.assertEqual(args.prefilter_command, "status")
        self.assertEqual(args.job_id, "job-abc-123")

    def test_docking_export_parses_job_id_and_defaults(self):
        args = self.parser.parse_args(["prefilter", "docking-export", "job-abc-123"])
        self.assertEqual(args.prefilter_command, "docking-export")
        self.assertEqual(args.job_id, "job-abc-123")
        self.assertEqual(args.top_n, 50)
        self.assertIsNone(args.output)

    def test_docking_export_flags(self):
        args = self.parser.parse_args([
            "prefilter", "docking-export", "job-abc-123",
            "--top-n", "20", "--output", "hits.sdf",
        ])
        self.assertEqual(args.top_n, 20)
        self.assertEqual(args.output, "hits.sdf")

    def test_missing_subcommand_errors(self):
        with self.assertRaises(SystemExit):
            self.parser.parse_args(["prefilter"])


# ---------------------------------------------------------------------------
# TestEncodeMultipart — body construction
# ---------------------------------------------------------------------------

class TestEncodeMultipart(unittest.TestCase):
    def test_contains_field_values(self):
        body, content_type = _encode_multipart({"min_score": 0.85}, "batch.csv", b"id,smiles\nm1,CCO\n")
        self.assertIn(b"0.85", body)
        self.assertIn(b"id,smiles", body)

    def test_content_type_has_boundary(self):
        _, content_type = _encode_multipart({}, "batch.csv", b"x")
        self.assertTrue(content_type.startswith("multipart/form-data; boundary="))

    def test_filename_present(self):
        body, _ = _encode_multipart({}, "my_library.csv", b"data")
        self.assertIn(b'filename="my_library.csv"', body)

    def test_file_bytes_present(self):
        body, _ = _encode_multipart({}, "batch.csv", b"THE_FILE_CONTENT")
        self.assertIn(b"THE_FILE_CONTENT", body)


# ---------------------------------------------------------------------------
# TestPrefilterUploadCmd
# ---------------------------------------------------------------------------

_UPLOAD_RESPONSE = {"status": "ok", "job_id": "job-abc", "job_status": "queued", "total_input": 2}

_COMPLETED_JOB = {
    "status": "completed", "job_id": "job-abc",
    "total_input": 2, "stage0_survivors": 2, "stage1_survivors": 2, "total_retained": 2,
    "mean_score": 0.94,
    "results": [
        {"compound_id": "mol_1", "smiles": "CC(=O)Oc1ccccc1C(=O)O", "score_p": 0.96,
         "mw": 180.16, "logp": 1.31, "delta_g_kcal_mol": 0.024},
    ],
}


class TestPrefilterUploadCmd(unittest.TestCase):
    def setUp(self):
        self.parser = build_parser()
        self.tmp = tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="w")
        self.tmp.write("id,smiles\nmol_1,CC(=O)Oc1ccccc1C(=O)O\n")
        self.tmp.close()
        self.addCleanup(lambda: os.unlink(self.tmp.name))

    def test_missing_file_dies(self):
        args = self.parser.parse_args(["prefilter", "upload", "/nonexistent/path.csv"])
        with self.assertRaises(SystemExit):
            cmd_prefilter(args)

    def test_no_wait_prints_job_id_without_polling(self):
        args = self.parser.parse_args(["prefilter", "upload", self.tmp.name, "--no-wait", "--quiet"])
        captured = io.StringIO()
        with patch("aqoe_cli.main._api_call_multipart", return_value=_UPLOAD_RESPONSE) as mock_upload, \
             patch("aqoe_cli.main._api_call") as mock_poll, \
             patch("sys.stdout", captured):
            cmd_prefilter(args)
        mock_upload.assert_called_once()
        mock_poll.assert_not_called()
        self.assertIn("job-abc", captured.getvalue())

    def test_no_wait_json_output(self):
        args = self.parser.parse_args(["prefilter", "upload", self.tmp.name, "--no-wait", "--json", "--quiet"])
        captured = io.StringIO()
        with patch("aqoe_cli.main._api_call_multipart", return_value=_UPLOAD_RESPONSE), \
             patch("sys.stdout", captured):
            cmd_prefilter(args)
        data = json.loads(captured.getvalue())
        self.assertEqual(data["job_id"], "job-abc")

    def test_upload_polls_until_completed(self):
        args = self.parser.parse_args(["prefilter", "upload", self.tmp.name, "--quiet"])
        captured = io.StringIO()
        poll_results = iter([{"status": "queued"}, {"status": "running"}, _COMPLETED_JOB])
        with patch("aqoe_cli.main._api_call_multipart", return_value=_UPLOAD_RESPONSE), \
             patch("aqoe_cli.main._api_call", side_effect=lambda *a, **k: next(poll_results)), \
             patch("time.sleep", return_value=None), \
             patch("sys.stdout", captured):
            cmd_prefilter(args)
        out = captured.getvalue()
        self.assertIn("completed", out)
        self.assertIn("stage0_survivors", out)

    def test_upload_forwards_params(self):
        args = self.parser.parse_args([
            "prefilter", "upload", self.tmp.name,
            "--min-score", "0.9", "--top-k", "50", "--dim-n", "60", "--pocket-volume", "300",
            "--no-wait", "--quiet",
        ])
        captured = io.StringIO()
        with patch("aqoe_cli.main._api_call_multipart", return_value=_UPLOAD_RESPONSE) as mock_upload, \
             patch("sys.stdout", captured):
            cmd_prefilter(args)
        fields = mock_upload.call_args[0][3]
        self.assertEqual(fields["min_score"], 0.9)
        self.assertEqual(fields["top_k"], 50)
        self.assertEqual(fields["pharmacophore_dim_n"], 60.0)
        self.assertEqual(fields["target_pocket_volume_angstrom3"], 300.0)

    def test_output_writes_csv(self):
        args = self.parser.parse_args(["prefilter", "upload", self.tmp.name, "--quiet"])
        out_path = self.tmp.name + ".results.csv"
        args.output = out_path
        self.addCleanup(lambda: os.path.exists(out_path) and os.unlink(out_path))
        with patch("aqoe_cli.main._api_call_multipart", return_value=_UPLOAD_RESPONSE), \
             patch("aqoe_cli.main._api_call", return_value=_COMPLETED_JOB):
            cmd_prefilter(args)
        self.assertTrue(os.path.exists(out_path))
        content = Path(out_path).read_text()
        self.assertIn("mol_1", content)


# ---------------------------------------------------------------------------
# TestPrefilterJobsCmd / TestPrefilterStatusCmd
# ---------------------------------------------------------------------------

class TestPrefilterJobsCmd(unittest.TestCase):
    def setUp(self):
        self.parser = build_parser()

    def test_lists_jobs_table(self):
        args = self.parser.parse_args(["prefilter", "jobs"])
        captured = io.StringIO()
        response = {"jobs": [
            {"job_id": "job-1", "status": "completed", "source_filename": "a.csv",
             "total_input": 5, "total_retained": 3, "created_at": "2026-09-12"},
        ]}
        with patch("aqoe_cli.main._api_call", return_value=response), patch("sys.stdout", captured):
            cmd_prefilter(args)
        self.assertIn("job-1", captured.getvalue())

    def test_json_output(self):
        args = self.parser.parse_args(["prefilter", "jobs", "--json"])
        captured = io.StringIO()
        response = {"jobs": [{"job_id": "job-1", "status": "completed"}]}
        with patch("aqoe_cli.main._api_call", return_value=response), patch("sys.stdout", captured):
            cmd_prefilter(args)
        data = json.loads(captured.getvalue())
        self.assertEqual(data[0]["job_id"], "job-1")


class TestPrefilterStatusCmd(unittest.TestCase):
    def setUp(self):
        self.parser = build_parser()

    def test_completed_job_shows_funnel(self):
        args = self.parser.parse_args(["prefilter", "status", "job-abc"])
        captured = io.StringIO()
        with patch("aqoe_cli.main._api_call", return_value=_COMPLETED_JOB), patch("sys.stdout", captured):
            cmd_prefilter(args)
        out = captured.getvalue()
        self.assertIn("stage0_survivors", out)
        self.assertIn("stage1_survivors", out)

    def test_failed_job_shows_error(self):
        args = self.parser.parse_args(["prefilter", "status", "job-abc"])
        captured = io.StringIO()
        job = {"status": "failed", "job_id": "job-abc", "error": "boom"}
        with patch("aqoe_cli.main._api_call", return_value=job), patch("sys.stdout", captured):
            cmd_prefilter(args)
        self.assertIn("boom", captured.getvalue())

    def test_running_job_shows_pending_message(self):
        args = self.parser.parse_args(["prefilter", "status", "job-abc"])
        captured = io.StringIO()
        job = {"status": "running", "job_id": "job-abc"}
        with patch("aqoe_cli.main._api_call", return_value=job), patch("sys.stdout", captured):
            cmd_prefilter(args)
        self.assertIn("still running", captured.getvalue())

    def test_json_output(self):
        args = self.parser.parse_args(["prefilter", "status", "job-abc", "--json"])
        captured = io.StringIO()
        with patch("aqoe_cli.main._api_call", return_value=_COMPLETED_JOB), patch("sys.stdout", captured):
            cmd_prefilter(args)
        data = json.loads(captured.getvalue())
        self.assertEqual(data["job_id"], "job-abc")


# ── K-257: Target-Aware Tanimoto boost flags ──────────────────────────────────

class TestPrefilterTargetAwareFlags(unittest.TestCase):
    def setUp(self):
        self.parser = build_parser()
        self.tmp = tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="w")
        self.tmp.write("id,smiles\nmol_1,CC(=O)Oc1ccccc1C(=O)O\n")
        self.tmp.close()
        self.addCleanup(lambda: os.unlink(self.tmp.name))

    def test_reference_actives_parses(self):
        args = self.parser.parse_args([
            "prefilter", "upload", self.tmp.name,
            "--reference-actives", "CC(=O)Oc1ccccc1C(=O)O", "OC(=O)c1ccccc1O",
        ])
        self.assertEqual(args.reference_actives, ["CC(=O)Oc1ccccc1C(=O)O", "OC(=O)c1ccccc1O"])
        self.assertEqual(args.target_similarity_weight, 0.5)

    def test_no_reference_actives_is_none_by_default(self):
        args = self.parser.parse_args(["prefilter", "upload", self.tmp.name])
        self.assertIsNone(args.reference_actives)

    def test_reference_actives_forwarded_as_newline_text(self):
        args = self.parser.parse_args([
            "prefilter", "upload", self.tmp.name, "--no-wait", "--quiet",
            "--reference-actives", "CC(=O)Oc1ccccc1C(=O)O", "OC(=O)c1ccccc1O",
            "--target-similarity-weight", "0.7",
        ])
        captured = io.StringIO()
        with patch("aqoe_cli.main._api_call_multipart",
                   return_value={"job_id": "job-abc", "job_status": "queued"}) as mock_upload, \
             patch("sys.stdout", captured):
            cmd_prefilter(args)
        fields = mock_upload.call_args[0][3]
        self.assertEqual(fields["reference_active_smiles"], "CC(=O)Oc1ccccc1C(=O)O\nOC(=O)c1ccccc1O")
        self.assertEqual(fields["target_similarity_weight"], 0.7)

    def test_no_reference_actives_omits_boost_fields(self):
        args = self.parser.parse_args(["prefilter", "upload", self.tmp.name, "--no-wait", "--quiet"])
        captured = io.StringIO()
        with patch("aqoe_cli.main._api_call_multipart",
                   return_value={"job_id": "job-abc", "job_status": "queued"}) as mock_upload, \
             patch("sys.stdout", captured):
            cmd_prefilter(args)
        fields = mock_upload.call_args[0][3]
        self.assertNotIn("reference_active_smiles", fields)
        self.assertNotIn("target_similarity_weight", fields)

    def test_target_similarity_column_shown_when_present(self):
        args = self.parser.parse_args(["prefilter", "status", "job-abc"])
        job = dict(_COMPLETED_JOB)
        job["results"] = [dict(_COMPLETED_JOB["results"][0], target_similarity=0.4483)]
        captured = io.StringIO()
        with patch("aqoe_cli.main._api_call", return_value=job), patch("sys.stdout", captured):
            cmd_prefilter(args)
        self.assertIn("target_similarity", captured.getvalue())


class TestPrefilterK260K262K265Flags(unittest.TestCase):
    """K-260 (curated_target)/K-262 (detailed_rejection_log)/K-265
    (structural_filter/gate_on_structural_filter/cascade_depth) -- these
    were added to the API in earlier rounds this session but never wired
    into the CLI's argparse flags (a real, confirmed gap: unlike MCP,
    which forwards the whole results dict transparently, the CLI builds
    upload_fields from explicit --flag values, so a new API param needs
    its own flag here to actually be reachable from the CLI)."""

    def setUp(self):
        self.parser = build_parser()
        self.tmp = tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="w")
        self.tmp.write("id,smiles\nmol_1,CC(=O)Oc1ccccc1C(=O)O\n")
        self.tmp.close()
        self.addCleanup(lambda: os.unlink(self.tmp.name))

    def _upload(self, extra_args):
        args = self.parser.parse_args(
            ["prefilter", "upload", self.tmp.name, "--no-wait", "--quiet"] + extra_args,
        )
        with patch("aqoe_cli.main._api_call_multipart",
                   return_value={"job_id": "job-abc", "job_status": "queued"}) as mock_upload, \
             patch("sys.stdout", io.StringIO()):
            cmd_prefilter(args)
        return mock_upload.call_args[0][3]

    def test_curated_target_forwarded(self):
        fields = self._upload(["--curated-target", "egfr"])
        self.assertEqual(fields["curated_target"], "egfr")
        self.assertEqual(fields["target_similarity_weight"], 0.5)

    def test_detailed_rejection_log_forwarded_only_when_set(self):
        fields_off = self._upload([])
        self.assertNotIn("detailed_rejection_log", fields_off)
        fields_on = self._upload(["--detailed-rejection-log"])
        self.assertEqual(fields_on["detailed_rejection_log"], "true")

    def test_structural_filter_defaults_to_pains(self):
        fields = self._upload([])
        self.assertEqual(fields["structural_filter"], "PAINS")
        self.assertNotIn("gate_on_structural_filter", fields)

    def test_structural_filter_and_gate_forwarded(self):
        fields = self._upload(["--structural-filter", "BRENK", "--gate-on-structural-filter"])
        self.assertEqual(fields["structural_filter"], "BRENK")
        self.assertEqual(fields["gate_on_structural_filter"], "true")

    def test_cascade_depth_defaults_to_full_and_forwarded(self):
        fields = self._upload([])
        self.assertEqual(fields["cascade_depth"], "full")
        fields2 = self._upload(["--cascade-depth", "stage0_only"])
        self.assertEqual(fields2["cascade_depth"], "stage0_only")

    def test_invalid_cascade_depth_rejected_by_argparse(self):
        with self.assertRaises(SystemExit):
            self.parser.parse_args([
                "prefilter", "upload", self.tmp.name, "--cascade-depth", "not_a_real_depth",
            ])

    def test_certify_forwarded_only_when_set(self):
        """K-276: EU AI Act Article 9 assessment/certificate flag."""
        fields_off = self._upload([])
        self.assertNotIn("certify", fields_off)
        fields_on = self._upload(["--certify"])
        self.assertEqual(fields_on["certify"], "true")


# ---------------------------------------------------------------------------
# TestPrefilterDockingExportCmd — K-270
# ---------------------------------------------------------------------------

class TestPrefilterDockingExportCmd(unittest.TestCase):
    def setUp(self):
        self.parser = build_parser()
        self.out_path = tempfile.mktemp(suffix=".sdf")
        self.addCleanup(lambda: os.path.exists(self.out_path) and os.unlink(self.out_path))

    def _fake_response(self, body: bytes, headers: dict):
        resp = MagicMock()
        resp.read.return_value = body
        resp.headers.get.side_effect = lambda k, default=None: headers.get(k, default)
        resp.__enter__.return_value = resp
        resp.__exit__.return_value = False
        return resp

    def test_missing_api_key_dies(self):
        args = self.parser.parse_args(["prefilter", "docking-export", "job-1"])
        with patch("aqoe_cli.main._get_key", return_value=None):
            with self.assertRaises(SystemExit):
                cmd_prefilter(args)

    def test_successful_export_writes_file_and_reports_counts(self):
        args = self.parser.parse_args([
            "prefilter", "docking-export", "job-1", "--output", self.out_path,
        ])
        sdf_body = b"aspirin\n     RDKit          3D\n...\n$$$$\n"
        fake_resp = self._fake_response(sdf_body, {
            "X-Docking-Attempted": "2", "X-Docking-Succeeded": "2",
            "X-Docking-Failed": "0", "X-Docking-Failed-Ids": "",
        })
        captured = io.StringIO()
        with patch("aqoe_cli.main._get_key", return_value="aqoe_live_test"), \
             patch("urllib.request.urlopen", return_value=fake_resp), \
             patch("sys.stderr", captured):
            cmd_prefilter(args)
        self.assertTrue(os.path.exists(self.out_path))
        self.assertEqual(Path(self.out_path).read_bytes(), sdf_body)
        self.assertIn("Succeeded: 2", captured.getvalue())
        self.assertIn("PDBQT", captured.getvalue())

    def test_failed_embeddings_reported_to_stderr(self):
        args = self.parser.parse_args([
            "prefilter", "docking-export", "job-1", "--output", self.out_path,
        ])
        fake_resp = self._fake_response(b"...", {
            "X-Docking-Attempted": "2", "X-Docking-Succeeded": "1",
            "X-Docking-Failed": "1", "X-Docking-Failed-Ids": "garbage",
        })
        captured = io.StringIO()
        with patch("aqoe_cli.main._get_key", return_value="aqoe_live_test"), \
             patch("urllib.request.urlopen", return_value=fake_resp), \
             patch("sys.stderr", captured):
            cmd_prefilter(args)
        self.assertIn("garbage", captured.getvalue())

    def test_top_n_forwarded_in_url(self):
        args = self.parser.parse_args([
            "prefilter", "docking-export", "job-1", "--top-n", "10", "--output", self.out_path,
        ])
        fake_resp = self._fake_response(b"...", {
            "X-Docking-Attempted": "10", "X-Docking-Succeeded": "10", "X-Docking-Failed": "0",
        })
        with patch("aqoe_cli.main._get_key", return_value="aqoe_live_test"), \
             patch("urllib.request.urlopen", return_value=fake_resp) as mock_urlopen, \
             patch("sys.stderr", io.StringIO()):
            cmd_prefilter(args)
        request_obj = mock_urlopen.call_args[0][0]
        self.assertIn("top_n=10", request_obj.full_url)


if __name__ == "__main__":
    unittest.main()
