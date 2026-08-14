# -*- coding: utf-8 -*-
"""CLI entry point tests.

Found via a real live check (07.08.2026): running `pharma-assistant` with no
ANTHROPIC_API_KEY set raised the ValueError from get_provider() as a raw,
unhandled traceback instead of a clean CLI error -- exactly the kind of bug
that only shows up when you actually run the binary, not when you unit-test
the pieces in isolation. Fixed in shell/cli.py by catching ValueError around
provider construction; this test locks that fix in.
"""
from shell.cli import main


class TestCliMissingKey:

    def test_missing_api_key_prints_clean_error_not_traceback(self, monkeypatch, capsys):
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        exit_code = main(["--provider", "anthropic"])
        captured = capsys.readouterr()
        assert exit_code == 1
        assert "error: No Anthropic API key found" in captured.err
        assert "Traceback" not in captured.err
        assert "Traceback" not in captured.out

    def test_missing_api_key_does_not_start_the_repl(self, monkeypatch, capsys):
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        main(["--provider", "anthropic"])
        captured = capsys.readouterr()
        assert "ready" not in captured.out

    def test_unknown_provider_without_base_url_prints_clean_error(self, monkeypatch, capsys):
        exit_code = main(["--provider", "totally-unknown-vendor"])
        captured = capsys.readouterr()
        assert exit_code == 1
        assert "error: Unknown provider" in captured.err
