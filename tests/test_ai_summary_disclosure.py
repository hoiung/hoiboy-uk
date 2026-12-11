#!/usr/bin/env python3
"""The legal pages say what MSA §13 says about AI call summaries.

dotfiles#588 (AC 4.6 and Stage 5). MSA §13 tells clients that call summaries are
made with an AI service after the transcript is cleaned on the operator's
computer, and sends them to the Privacy Notice for the technical detail. The
notice's §3 still said the summaries were made "locally with AI assistance", and
the sub-processors page said "nothing leaves the workstation". Each contradicted
the contract the client signs. This test fails if either claim comes back on any
legal page, or if §3 loses the approved MSA sentence.
"""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LEGAL = REPO / "content" / "legal"
NOTICE = LEGAL / "privacy" / "index.md"

# Hoi's approved MSA §13 sentence (consulting-ops templates/legal/msa.md), reused
# verbatim in the notice's §3.
APPROVED_SENTENCE = "I use AI tools in the work, including to summarise our calls."

# The superseded claims. Lower-case, matched against lower-cased page text.
SUPERSEDED = (
    "summarise locally",
    "summarised locally",
    "locally with ai assistance",
    "nothing leaves the workstation",
)


def test_the_notice_section_3_carries_the_approved_msa_sentence():
    text = NOTICE.read_text(encoding="utf-8")
    section_3 = text.split("## 3.", 1)[1].split("\n## ", 1)[0]
    assert APPROVED_SENTENCE in section_3


def test_no_legal_page_says_the_summaries_stay_local():
    hits = []
    for page in sorted(LEGAL.rglob("*.md")):
        body = page.read_text(encoding="utf-8").lower()
        hits += [f"{page.relative_to(REPO)}: {claim!r}" for claim in SUPERSEDED if claim in body]
    assert not hits, "superseded AI-summary claim on a legal page:\n" + "\n".join(hits)
