"""Tests for `aqoe sufficiency` — the Classical Sufficiency Screen command.

No network access: the HTTP call is mocked, so what is asserted here is the
command's own contract — argument parsing, matrix loading from JSON and CSV,
the exact request body it sends, and what it prints.

Two of these tests exist because of defects that only a real run exposed:

  * the command 403'd on its first live call against the deployed container,
    because /api/v1/sufficiency was missing from `_EXEMPT_PATHS` in
    api/middleware/csrf_protection.py -- a command-line client has no browser
    Origin to send (ISS-093). The server-side class guard is
    tests/unit/test_license_path_registration.py; here the path the CLI calls
    is pinned, so a rename cannot silently drift away from the exempted one.

  * the disclaimer was written to stderr, and because stderr is unbuffered
    while piped stdout is not, it surfaced ABOVE the report it qualifies.
    It is part of the answer, so it must go to stdout.
"""
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent))

from aqoe_cli.main import build_parser, cmd_sufficiency, _load_matrix


SAMPLE_RESPONSE = {
    "n_vars": 3,
    "restarts": 300,
    "best_energy": -18.0,
    "best_solution": [1, 1, 1],
    "hit_fraction": 0.9233333333333333,
    "distinct_local_optima": 2,
    "deceptiveness": 0.0766666,
    "expected_restarts": 1.083,
    "restarts_for_99pct": 2,
    "ms_per_restart": 0.0396,
    "projected_ms_for_99pct": 0.0792,
    "optimum_confidence": "strong",
    "confidence_basis": "277/300 independent restarts converged",
    "elapsed_ms": 11.9,
    "summary": "best -18.000000 - reached by 92.3% of 300 restarts",
    "notes": ["a note about the resolution ceiling"],
    "basis": "Measured on the matrix supplied in this request: 3 variables",
    "disclaimer": "best_energy is the best value these restarts found, "
                  "not a proven global optimum.",
    "validation": "rho = 0.9865 over 103 instances",
}


def _args(**kw):
    defaults = dict(matrix="m.json", restarts=300, seed=0, solution=False,
                    json=False, quiet=True)
    defaults.update(kw)
    return type("A", (), defaults)()


class TestArgumentParsing(unittest.TestCase):
    def setUp(self):
        self.parser = build_parser()

    def test_subcommand_parses(self):
        a = self.parser.parse_args(["sufficiency", "qubo.csv"])
        self.assertEqual(a.command, "sufficiency")
        self.assertEqual(a.matrix, "qubo.csv")

    def test_default_restarts_is_the_calibrated_300(self):
        a = self.parser.parse_args(["sufficiency", "qubo.csv"])
        self.assertEqual(a.restarts, 300,
                         "300 is the restart count every published number "
                         "was calibrated at; changing the default silently "
                         "invalidates the confidence labels")

    def test_default_seed_is_fixed_so_runs_are_reproducible(self):
        self.assertEqual(
            self.parser.parse_args(["sufficiency", "q.csv"]).seed, 0)

    def test_flags(self):
        a = self.parser.parse_args(["sufficiency", "q.csv", "-r", "50",
                                    "--seed", "7", "--solution", "-j", "-q"])
        self.assertEqual(a.restarts, 50)
        self.assertEqual(a.seed, 7)
        self.assertTrue(a.solution)
        self.assertTrue(a.json)
        self.assertTrue(a.quiet)

    def test_dispatches_to_the_right_function(self):
        a = self.parser.parse_args(["sufficiency", "q.csv"])
        self.assertIs(a.func, cmd_sufficiency)


class TestMatrixLoading(unittest.TestCase):
    def _write(self, name, text):
        d = Path(tempfile.mkdtemp())
        p = d / name
        p.write_text(text, encoding="utf-8")
        return str(p)

    def test_bare_json_array(self):
        m = _load_matrix(self._write("m.json", "[[2,-1],[-1,2]]"))
        self.assertEqual(m, [[2.0, -1.0], [-1.0, 2.0]])

    def test_json_object_with_matrix_key_and_extra_keys(self):
        m = _load_matrix(self._write(
            "m.json", '{"matrix": [[1,0],[0,1]], "note": "ignored"}'))
        self.assertEqual(m, [[1.0, 0.0], [0.0, 1.0]])

    def test_json_object_with_q_key(self):
        m = _load_matrix(self._write("m.json", '{"Q": [[3]]}'))
        self.assertEqual(m, [[3.0]])

    def test_csv_without_header(self):
        m = _load_matrix(self._write("m.csv", "2,-1\n-1,2\n"))
        self.assertEqual(m, [[2.0, -1.0], [-1.0, 2.0]])

    def test_csv_with_a_label_header_row(self):
        """A lab's CSV normally carries column names; they are not data."""
        m = _load_matrix(self._write("m.csv", "v1,v2\n2,-1\n-1,2\n"))
        self.assertEqual(m, [[2.0, -1.0], [-1.0, 2.0]])

    def test_blank_lines_are_skipped(self):
        m = _load_matrix(self._write("m.csv", "2,-1\n\n-1,2\n\n"))
        self.assertEqual(len(m), 2)

    def test_non_square_is_rejected_locally_with_the_row_named(self):
        """A local error can name the offending row; a server 422 cannot."""
        with self.assertRaises(SystemExit):
            _load_matrix(self._write("m.csv", "1,2,3\n4,5\n"))

    def test_missing_file_is_rejected(self):
        with self.assertRaises(SystemExit):
            _load_matrix("definitely/not/here.csv")

    def test_non_numeric_body_is_rejected(self):
        with self.assertRaises(SystemExit):
            _load_matrix(self._write("m.csv", "a,b\nx,y\n"))

    def test_invalid_json_is_rejected(self):
        with self.assertRaises(SystemExit):
            _load_matrix(self._write("m.json", "{not json"))

    def test_json_object_without_a_matrix_key_is_rejected(self):
        with self.assertRaises(SystemExit):
            _load_matrix(self._write("m.json", '{"restarts": 300}'))


class TestRequest(unittest.TestCase):
    def _run(self, matrix_text, **kw):
        d = Path(tempfile.mkdtemp())
        p = d / "m.json"
        p.write_text(matrix_text, encoding="utf-8")
        with patch("aqoe_cli.main._api_call",
                   return_value=SAMPLE_RESPONSE) as call:
            buf = io.StringIO()
            with patch("sys.stdout", buf):
                cmd_sufficiency(_args(matrix=str(p), **kw))
            return call, buf.getvalue()

    def test_posts_to_the_exempted_path(self):
        """ISS-090/ISS-093: this exact prefix is the one registered in both
        _OPTIONAL_LICENSE_PATHS and _EXEMPT_PATHS. A rename here without a
        matching change there brings back the 402/403 pair."""
        call, _ = self._run("[[2,-1],[-1,2]]")
        method, path = call.call_args[0][0], call.call_args[0][1]
        self.assertEqual(method, "POST")
        self.assertEqual(path, "/sufficiency/screen")

    def test_body_carries_matrix_restarts_and_seed(self):
        call, _ = self._run("[[2,-1],[-1,2]]", restarts=77, seed=5)
        body = call.call_args[0][2]
        self.assertEqual(body["matrix"], [[2.0, -1.0], [-1.0, 2.0]])
        self.assertEqual(body["restarts"], 77)
        self.assertEqual(body["seed"], 5)

    def test_matrix_is_sent_as_plain_floats(self):
        """The body is JSON-encoded by _api_call; numpy or Decimal values
        would raise there, so loading must normalise to float."""
        call, _ = self._run("[[1,2],[3,4]]")
        for row in call.call_args[0][2]["matrix"]:
            for v in row:
                self.assertIsInstance(v, float)


class TestOutput(unittest.TestCase):
    def _out(self, **kw):
        d = Path(tempfile.mkdtemp())
        p = d / "m.json"
        p.write_text("[[2,-1],[-1,2]]", encoding="utf-8")
        with patch("aqoe_cli.main._api_call", return_value=SAMPLE_RESPONSE):
            buf = io.StringIO()
            with patch("sys.stdout", buf):
                cmd_sufficiency(_args(matrix=str(p), **kw))
            return buf.getvalue()

    def test_prints_the_measurements(self):
        out = self._out()
        for token in ("-18.0", "92.3%", "distinct optima", "restarts for 99%",
                      "cost per restart", "optimum confidence", "strong"):
            self.assertIn(token, out, f"{token!r} missing from the report")

    def test_prints_the_notes(self):
        self.assertIn("resolution ceiling", self._out())

    def test_disclaimer_goes_to_stdout_and_comes_last(self):
        """stderr is unbuffered while piped stdout is not, so a disclaimer on
        stderr surfaced above the numbers it qualifies."""
        out = self._out()
        self.assertIn("not a proven global optimum", out)
        tail = out[out.index("not a proven global optimum"):]
        self.assertNotIn("best energy", tail,
                         "the disclaimer must come after the report")

    def test_prints_no_verdict_vocabulary(self):
        """The screen reports measurements. ISS-087/088 measured that an
        index-plus-verdict does not predict observed hardness, so no client
        surface may reintroduce one -- including this one."""
        out = self._out().lower()
        # 'quantum-advantage' and 'quantum hardware' appear only inside the
        # server's disclaimer, as denials; strip it before checking.
        body = out.split("measures the sufficiency")[0]
        for word in ("verdict", "quantum", "entangle", "feynman",
                     "advantage", "qubit"):
            self.assertNotIn(word, body,
                             f"the report reintroduced {word!r}")

    def test_solution_is_printed_only_when_asked(self):
        self.assertNotIn("best solution", self._out())
        self.assertIn("best solution", self._out(solution=True))

    def test_json_mode_emits_the_raw_response(self):
        parsed = json.loads(self._out(json=True))
        self.assertEqual(parsed, SAMPLE_RESPONSE)

    def test_json_mode_prints_nothing_but_json(self):
        """A machine-readable mode polluted with prose is not parseable."""
        out = self._out(json=True)
        self.assertEqual(out.strip()[0], "{")
        json.loads(out)


class TestExactRouteOutput(unittest.TestCase):
    """ISS-101 at level 3: the terminal must distinguish a PROOF from a find.

    The existing SAMPLE_RESPONSE predates the exact route, so every other test
    in this file exercises the sampled branch only -- a branch nobody renders
    is a branch that breaks unnoticed.
    """

    def _out(self, payload, **kw):
        d = Path(tempfile.mkdtemp())
        p = d / "m.json"
        p.write_text("[[2,-1],[-1,2]]", encoding="utf-8")
        with patch("aqoe_cli.main._api_call", return_value=payload):
            buf = io.StringIO()
            with patch("sys.stdout", buf):
                cmd_sufficiency(_args(matrix=str(p), **kw))
            return buf.getvalue()

    @staticmethod
    def _exact(**over):
        r = dict(SAMPLE_RESPONSE)
        r.update({"is_exact": True, "exact_ms": 12.5, "n_vars": 12,
                  "confidence_code": "exact_enumerated",
                  "optimum_confidence": "strong"})
        r.update(over)
        return r

    def test_a_proven_optimum_is_labelled_as_proven(self):
        out = self._out(self._exact())
        self.assertIn("PROVEN optimum", out)
        self.assertIn("proved in", out)
        self.assertIn("2^12", out)

    def test_a_sampled_answer_says_it_is_not_proven(self):
        out = self._out(dict(SAMPLE_RESPONSE))
        self.assertIn("best FOUND", out)
        self.assertNotIn("PROVEN", out)

    def test_a_null_budget_is_rendered_as_na_not_as_none(self):
        """The server sends null when no restart reached the proven optimum.
        Printing the word "None" would read as a number to nobody."""
        out = self._out(self._exact(restarts_for_99pct=None,
                                    projected_ms_for_99pct=None,
                                    expected_restarts=None, hits=0,
                                    hit_fraction=0.0))
        self.assertIn("n/a (no restart reached it)", out)
        self.assertNotIn("None", out)

    def test_a_low_treewidth_instance_points_at_the_cheaper_route(self):
        out = self._out(dict(SAMPLE_RESPONSE, treewidth_upper_bound=7))
        self.assertIn("treewidth <=", out)
        self.assertIn("exact contraction route exists", out)

    def test_a_high_treewidth_instance_makes_no_such_claim(self):
        out = self._out(dict(SAMPLE_RESPONSE, treewidth_upper_bound=58))
        self.assertIn("treewidth <=", out)
        self.assertNotIn("exact contraction route exists", out)

    def test_an_older_server_without_the_fields_still_renders(self):
        """A CLI newer than the API it talks to must not crash on a missing
        key -- the SDK/CLI pairs are versioned independently."""
        bare = {k: v for k, v in SAMPLE_RESPONSE.items()
                if k not in ("is_exact", "exact_ms", "treewidth_upper_bound")}
        out = self._out(bare)
        self.assertIn("best energy", out)


if __name__ == "__main__":
    unittest.main()
