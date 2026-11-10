# -*- coding: utf-8 -*-
"""ISS-046: every quantitative Precognition claim must match a measurement.

Three different operations were being described with one number:

  A. the sample-size formula `int(sqrt(N))`          -- 0.0005 ms at N=1e6,
                                                        reads no compound
  B. choosing sqrt(N) phi-sampling positions         -- 0.517 ms at N=1e6,
                                                        O(sqrt(N)), reads no compound
  C. real end-to-end screening (the claimed thing)   -- 1.02 ms per compound
                                                        (84,588 compounds in 86.4 s)

"1 million compounds in 42 ms" was published for C while only A and B fit
under 42 ms. The September audit verdict went the other way with the same
confusion -- it called the claim "beaten by ~5 orders of magnitude" by
timing A. Conditions for every figure above: 10.11.2026, AC power, Windows
"Best performance", pinned P-core, live Postgres, curated library.

These tests pin the two things a future edit could silently break:
the algebraic identity between the specification's phi-fractal depth and
the sqrt(N) the code actually applies, and the absence of the withdrawn
42 ms claim from client-facing text.
"""
import math
import re
from pathlib import Path

import pytest

from api.routes.ai_pipeline import _PHI, _fractal_depth_half, _precognition_prune

REPO = Path(__file__).resolve().parents[2]


class TestFractalDepthIsSqrtN:
    """depth = ln(N)/(2 ln(1+phi))  =>  (1+phi)^-depth = 1/sqrt(N), exactly."""

    @pytest.mark.parametrize("n", [10_000, 1_000_000, 1_000_000_000, 7, 123_457])
    def test_phi_depth_shrink_equals_one_over_sqrt_n(self, n):
        shrink = (1 + _PHI) ** -_fractal_depth_half(n)
        assert shrink == pytest.approx(1 / math.sqrt(n), rel=1e-12), (
            "the specification's phi-fractal depth and the code's sqrt(N) are the "
            "same number re-parameterised; if this drifts, one of them changed")

    def test_depth_is_not_on_the_execution_path(self):
        """It is a documentation bridge, not a mechanism (ISS-046).

        If something starts calling it, that is a real behaviour change and
        this test should be rewritten deliberately -- not deleted quietly.
        """
        hits = []
        for path in sorted((REPO / "api").rglob("*.py")) + sorted((REPO / "core").rglob("*.py")):
            for i, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if "_fractal_depth_half" in line and not line.lstrip().startswith(("#", "*", '"')):
                    if "def _fractal_depth_half" in line:
                        continue
                    hits.append(f"{path.relative_to(REPO)}:{i}")
        assert not hits, f"_fractal_depth_half is documented as unused but is called at: {hits}"


class TestPruneIsSelectionNotSearch:
    def test_keeps_exactly_sqrt_n(self):
        n = 10_000
        kept = _precognition_prune(list(range(n)), [float(i) for i in range(n)])
        assert len(kept) == int(math.sqrt(n)) == 100

    def test_identical_to_a_full_sort(self):
        """heapq.nlargest must not change which candidates survive, incl. ties."""
        scores = [3.0, 1.0, 3.0, 2.0, 3.0, 0.5, 2.0, 2.0, 9.0]
        cands = [f"c{i}" for i in range(len(scores))]
        keep = max(1, int(math.sqrt(len(scores))))
        expected = [c for _, c in sorted(zip(scores, range(len(scores))), reverse=True)[:keep]]
        got = _precognition_prune(list(range(len(scores))), scores)
        assert got == expected

    def test_requires_a_score_for_every_candidate(self):
        """The O(N) evaluation is already paid before this runs -- that is the
        whole point of ISS-046: this is selection, not sublinear search."""
        with pytest.raises((IndexError, ValueError, StopIteration)):
            _precognition_prune(list(range(100)), [1.0, 2.0])


class TestWithdrawnTimingClaimStaysWithdrawn:
    """The class of problem (RULES.md P1), not just the eight instances."""

    CLIENT_FACING = [
        "cli.py",
        "CITATION.cff",
        "aqoe-sdk/README.md",
        "aqoe-sdk/pyproject.toml",
        "api/routes/pharma.py",
        "api/routes/developer.py",
        "api/routes/pharma_discovery.py",
        "aqoe-openapi/openapi.yaml",
        "docs/LAB_INTEGRATION_GUIDE.md",
    ]
    # "1M ... 42ms" in any order, with or without spaces/markdown emphasis
    BAD = re.compile(
        r"(1\s?M|1[ ,]?000[ ,]?000|million|млн)[^\n]{0,60}42\s?(ms|мс)"
        r"|42\s?(ms|мс)[^\n]{0,60}(1\s?M|1[ ,]?000[ ,]?000|million|млн)",
        re.IGNORECASE)

    @pytest.mark.parametrize("rel", CLIENT_FACING)
    def test_no_unmeasured_42ms_claim(self, rel):
        path = REPO / rel
        if not path.is_file():
            pytest.skip(f"{rel} absent")
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        # A line may quote the old claim while withdrawing it; the withdrawal
        # marker can sit a few lines away in wrapped prose, so judge a window.
        offenders = []
        for i, line in enumerate(lines):
            if not self.BAD.search(line):
                continue
            window = "\n".join(lines[max(0, i - 5):i + 6]).lower()
            if "iss-046" in window or "withdrawn" in window or "stood here" in window:
                continue
            offenders.append(line.strip()[:120])
        assert not offenders, (
            f"{rel} advertises a 42 ms / 1M-compound figure again. Real measured cost "
            f"is 1.02 ms per compound end-to-end (1e6 compounds ~= 17 min). Only index "
            f"arithmetic that reads no compound fits under 42 ms (ISS-046).\n"
            + "\n".join(offenders))
