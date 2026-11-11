# -*- coding: utf-8 -*-
"""Guard: the always-imported docs must not contradict Dockerfile.prod.

ISS-096. Three files -- docs/ARCHITECTURE.md, docs/AUTH_LIMITATIONS.md,
docs/ENVIRONMENT.md -- are pulled into EVERY session through CLAUDE.md, and all
three described the production image as running `gunicorn --preload`. That flag
was removed on 2026-08-22 after it was live-diagnosed as a reproducible
post-fork deadlock: a shared WASM JIT inherited through fork() hangs every
worker on its first request, and gunicorn SIGKILLs them on its own timeout, in
an endless crash loop. ARCHITECTURE.md even contradicted itself -- its prose
forbids the flag and its project-structure listing advertised it.

A stale sentence in a doc that every agent reads is not a typo: the next agent
to "restore the lost RAM optimisation" brings the deadlock back. So the claim
is checked against the real deployment artefact rather than trusted.

What this does NOT do: it does not forbid MENTIONING --preload. The deadlock
has to be explained somewhere, or it gets rediscovered. It requires that any
line mentioning the flag also carries a negation -- "no", "not", "removed",
"without", "deliberately absent", "НЕ", "без", "видалено" -- so prose that
warns about it passes and prose that advertises it fails.
"""
import re
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DOCKERFILE = PROJECT_ROOT / "Dockerfile.prod"

# Exactly the docs CLAUDE.md imports that talk about how the image is run.
WATCHED_DOCS = [
    "docs/ARCHITECTURE.md",
    "docs/AUTH_LIMITATIONS.md",
    "docs/ENVIRONMENT.md",
]

# Every mention of the flag that these docs are ALLOWED to contain, frozen by
# content. A reviewed mention is listed here; anything else -- a new sentence,
# a reworded one, a stale line restored from an old copy -- fails and has to be
# looked at by a human.
#
# This replaces a first version that tried to read intent: it required a
# negation word near the flag. That version passed all three mutation tests,
# because "no hardcoded secrets in git" sits in the same paragraph as the
# Infrastructure claim and "no " counted as a negation. Guessing semantics from
# prose does not work; a frozen list is checkable (RULES П3). The cost is that
# rewording one of these lines fails this test on purpose -- these are exactly
# the lines that were wrong for three months.
ALLOWED_PRELOAD_MENTIONS = {
    "docs/ARCHITECTURE.md": {
        "independent WASM engine init (no `--preload`) — RAM cost measured at",
        "> **Do not enable `gunicorn --preload` for this image.** A shared WASM",
        "> `--preload` — `/health` responds in <0.4s at worker counts 1–4.",
        # Pinned without the leading comment indentation of the structure
        # listing, so re-indenting that block does not fail the test.
        "NO --preload (removed 2026-08-22",
    },
    "docs/AUTH_LIMITATIONS.md": {
        # One long line; only the part that carries the claim is pinned.
        "`--preload` was REMOVED on 2026-08-22",
    },
    "docs/ENVIRONMENT.md": {
        "# --preload is deliberately absent -- it deadlocks, "
        "see docs/ARCHITECTURE.md)",
    },
}


def _cmd_line() -> str:
    """The real CMD of the production image, comments stripped."""
    text = DOCKERFILE.read_text(encoding="utf-8", errors="replace")
    lines = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
    body = "\n".join(lines)
    m = re.search(r"CMD\s*\[(.*?)\]", body, re.S)
    assert m, "no CMD [...] found in Dockerfile.prod"
    return m.group(1)


def _mentions(path: Path, needle: str):
    """Mentions of `needle` as (line number, surrounding window).

    The window is the previous, matched and next line, not the matched line
    alone. Markdown here is hard-wrapped at ~72 columns, so a sentence's
    negation routinely sits on a different line than the flag it negates --
    ARCHITECTURE.md really does read "... in an endless crash loop. Without\\n
    `--preload` -- `/health` responds in <0.4s ...". The first version of this
    guard scanned single lines and flagged exactly that sentence as advertising
    the flag: an error in the guard, not in the document (RULES П7.4).
    """
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    out = []
    for i, line in enumerate(lines, 1):
        if needle in line:
            window = " ".join(lines[max(0, i - 2):i + 1])
            out.append((i, line.strip(), window))
    return out


def test_the_dockerfile_and_its_cmd_are_actually_found():
    """Without this the whole file could pass by finding nothing."""
    assert DOCKERFILE.exists(), DOCKERFILE
    cmd = _cmd_line()
    assert "gunicorn" in cmd, cmd
    for doc in WATCHED_DOCS:
        assert (PROJECT_ROOT / doc).exists(), doc


def test_preload_is_still_absent_from_the_production_cmd():
    """The premise of this guard. If the flag comes back, re-read ISS-096."""
    assert "--preload" not in _cmd_line(), (
        "--preload is back in Dockerfile.prod. It was removed on 2026-08-22 "
        "for a reproducible post-fork deadlock; if it was restored "
        "deliberately, that needs the Inventor's decision and the docs "
        "(and this test) updated with the measurement that justified it.")


@pytest.mark.parametrize("doc", WATCHED_DOCS)
def test_every_preload_mention_is_one_that_was_reviewed(doc):
    allowed = ALLOWED_PRELOAD_MENTIONS[doc]
    unknown = [
        (n, line) for n, line, _ in _mentions(PROJECT_ROOT / doc, "--preload")
        if not any(a in line for a in allowed)
    ]
    assert not unknown, (
        f"{doc} contains a mention of --preload that is not in this test's "
        f"reviewed list: {unknown}. The production image does NOT pass that "
        f"flag (removed 2026-08-22 for a reproducible post-fork deadlock), so "
        f"check whether the new line states the flag as present. If the "
        f"wording is correct, add it to ALLOWED_PRELOAD_MENTIONS (ISS-096).")


# How many times the flag may appear in each document. Pinned separately from
# the content list because the Infrastructure section of AUTH_LIMITATIONS.md is
# a SINGLE long line: a stale advertisement inserted into that same line leaves
# the reviewed fragment intact, so a per-line content check passes it. Measured
# by mutation -- that is exactly the case the first two checks let through.
PRELOAD_OCCURRENCES = {
    "docs/ARCHITECTURE.md": 4,
    "docs/AUTH_LIMITATIONS.md": 1,
    "docs/ENVIRONMENT.md": 1,
}


@pytest.mark.parametrize("doc", WATCHED_DOCS)
def test_the_flag_appears_exactly_as_often_as_reviewed(doc):
    text = (PROJECT_ROOT / doc).read_text(encoding="utf-8", errors="replace")
    got = text.count("--preload")
    want = PRELOAD_OCCURRENCES[doc]
    assert got == want, (
        f"{doc} mentions --preload {got} times, {want} were reviewed. A new "
        f"mention can sit inside an existing line, so read the diff rather "
        f"than only the line numbers; the production image does not pass that "
        f"flag (ISS-096).")


@pytest.mark.parametrize("doc", WATCHED_DOCS)
def test_the_reviewed_mentions_are_all_still_there(doc):
    """The other direction: a pinned line that vanished was reworded.

    Without this the frozen list silently decays into a list of strings that
    match nothing, and the guard above passes any document at all.
    """
    text = (PROJECT_ROOT / doc).read_text(encoding="utf-8", errors="replace")
    missing = [a for a in ALLOWED_PRELOAD_MENTIONS[doc] if a not in text]
    assert not missing, (
        f"{doc} no longer contains these reviewed lines: {missing}. If they "
        f"were reworded, re-read them and update ALLOWED_PRELOAD_MENTIONS; if "
        f"they were deleted, the deadlock explanation left the docs and will "
        f"be rediscovered the hard way (ISS-096).")


@pytest.mark.parametrize("doc", WATCHED_DOCS)
def test_worker_count_in_the_docs_matches_the_cmd(doc):
    """The same class, one number over: '4 workers' is load-bearing.

    The RAM figure in ARCHITECTURE.md (~1.85GB at idle, under a 4GB limit) is
    only true for this worker count, so a doc that says a different number is
    quoting a RAM budget that does not hold.
    """
    m = re.search(r'"--workers",\s*"(\d+)"', _cmd_line())
    assert m, "could not read --workers from the CMD"
    real = int(m.group(1))
    text = (PROJECT_ROOT / doc).read_text(encoding="utf-8", errors="replace")
    claimed = {int(v) for v in re.findall(
        r"(\d+)\s+(?:gunicorn\s+)?(?:uvicorn\s+)?workers?\b", text)}
    # "worker counts 1-4" style ranges are descriptions of an experiment, not
    # claims about the deployed count, so only disagreeing SINGLE claims fail.
    wrong = {c for c in claimed if c != real and c != 1}
    assert not wrong, (
        f"{doc} claims {sorted(wrong)} gunicorn workers; Dockerfile.prod runs "
        f"{real}. The measured RAM budget depends on this number.")
