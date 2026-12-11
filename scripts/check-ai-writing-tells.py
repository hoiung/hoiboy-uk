#!/usr/bin/env python3
"""
Marker-driven voice guard for Hoi-voice content (CV + blog modes).

Default = SKIP. A file is scanned only if mode-specific rules match.

Modes (selected via --mode):
  cv (default): scan WHOLE_FILE_SCAN_GLOBS_CV first (precedence over markers
      per dotfiles#433 em-dash slip post-mortem 2026-04-24), then iamhoi
      region scan, otherwise SKIP. No frontmatter date filter.
  blog: scan iamhoi regions first, then PUBLIC_FACING_GLOBS_BLOG legacy
      whitelist (currently empty), otherwise SKIP. With --check-only-new
      (default ON for blog mode) COMMITTED files in content/posts/ dated <
      HOIBOY_CUTOFF_DATE are skipped (legacy voice-sacred corpus); a file
      new to git is scanned whatever its date (voice_rules.cutoff_exempt).

The mode picks WHICH lines are scanned. HOW STRICTLY they are judged is scoped
separately by path: the commercial-copy rules (effort signalling, zero-to-one
form, the Canonical clarifier) run in cv mode AND on any SERVICE_PAGE_PREFIXES
path in either mode, so the pages that sell are never judged by the leniency
written for personal blog posts (dotfiles#563).

Rules: imported from voice_rules.py (single source of truth).
Human-readable companion: dotfiles/voice/base/VOICE_PROFILE.md Section 8 / 19.

Issue: hoiung/dotfiles#404 (canonical) + hoiung/hoiboy-uk#3 (mirror, since
       merged via hoiung/dotfiles#460 --mode unification, which also fixes
       the voice-staging research-file silent-skip bug).
Exit codes:
  0 = looked, and the scanned regions are clean
  1 = looked, and found tells (block commit / fail CI)
  2 = could NOT look: the gate's own coverage failed (no files collected, a
      declared input absent, or a surface it could not read). Distinct from 0
      on purpose -- "no violations" and "no evidence" are opposite outcomes
      an exit-code check alone cannot tell apart (hoiboy-uk#56).
"""

from __future__ import annotations

import argparse
import bisect
import sys
from datetime import date
from pathlib import Path

try:
    from sst3_utils import fix_windows_console
except ImportError:  # consumer mirror without sst3_utils vendored
    def fix_windows_console() -> None:
        return None

from voice_rules import (
    GENERIC_AI_ABSTRACT,
    HTML_TAG_PATTERN,
    LIST_LINE_PATTERN,
    MD_LINK_TARGET_PATTERN,
    URL_PATTERN,
    BANNED_PHRASES_PATTERN,
    BANNED_WORDS_PATTERN,
    BOLD_BULLET_PATTERN,
    BOLD_BULLET_THRESHOLD_CV,
    BOLD_BULLET_THRESHOLD_DEFAULT,
    EM_DASH,
    Finding,
    FRONTMATTER_DATE_PATTERN,
    HOIBOY_CUTOFF_DATE,
    cutoff_exempt,
    MARKER_CLOSE_HASH,
    MARKER_CLOSE_HTML,
    MARKER_EXEMPT_HASH,
    MARKER_EXEMPT_HTML,
    MARKER_OPEN_HASH,
    MARKER_OPEN_HTML,
    MARKER_SKIP_CLOSE_HASH,
    MARKER_SKIP_CLOSE_HTML,
    MARKER_SKIP_OPEN_HASH,
    MARKER_SKIP_OPEN_HTML,
    MOTTO_PATTERN,
    motto_is_correct,
    EFFORT_SIGNALLING_PATTERN,
    ZERO_TO_ONE_PATTERN,
    zero_to_one_is_correct,
    CANONICAL_UBUNTU_PATTERN,
    canonical_ubuntu_is_correct,
    NEGATION_PATTERN,
    NUMBER_TOKEN_PATTERN,
    NUMERIC_DENSITY_MIN_NUMBERS,
    NUMERIC_DENSITY_MIN_WORDS,
    NUMERIC_DENSITY_RATIO,
    RHYTHM_UNIFORM_HIGH,
    RHYTHM_UNIFORM_LOW,
    RHYTHM_UNIFORM_MAX_STDEV,
    RHYTHM_UNIFORM_RUN,
    RULE_OF_THREE_MIN_ABSTRACT,
    RULE_OF_THREE_PATTERN,
    SENTENCE_SPLIT_PATTERN,
    SMART_QUOTE_CHARS,
    UNICODE_ARROW_CHARS,
    WORD_TOKEN_PATTERN,
)

fix_windows_console()


# ---------------------------------------------------------------------------
# Mode-specific configuration
# ---------------------------------------------------------------------------

# CV mode: whole-file scan for recruiter-facing CVs (em-dash slip
# post-mortem #433 — CV Experience bullets sit outside the Summary
# iamhoi block, so region-only scanning let em-dashes through).
WHOLE_FILE_SCAN_GLOBS_CV: tuple[str, ...] = (
    "cv-linkedin/CV_AI_TRANSFORMATION.md",
    "cv-linkedin/CV_AI_TRANSFORMATION_FULL.md",
)

# CV mode: mixed-content scaffolding around voice copy-paste blocks;
# region scan fires automatically when markers exist.
REGION_SCAN_GLOBS_CV: tuple[str, ...] = (
    "cv-linkedin/LINKEDIN_UPDATE_GUIDE.md",
    "cv-linkedin/AI_SKILLS_AND_PORTFOLIO.md",
)

# CV mode: paths NEVER scanned (#405 Phase 7 — MASTER_PROFILE.md is
# the canonical voice corpus; treating it as exempt prevents iamhoi
# whitelist from sanitising thousands of authentic Hoi vocabulary uses).
EXEMPT_PATHS_CV: tuple[str, ...] = (
    "SST3/",
    # dotfiles#513: relocated voice persona base layer (VOICE_PROFILE +
    # WRITTEN_LIFE_SUMMARY + voice-dimension/register reports) lives in
    # dotfiles/voice/base/. These analysis docs quote banned words verbatim as
    # examples, so the BASE subtree is never CV-prose to scan. Narrowed from the
    # whole "voice/" prefix to "voice/base/" (#513 Phase 6 AC6.1) so the
    # replacement dotfiles-side gate can still scan + fail on a banned word inside
    # an iamhoi region of a NON-base voice file (voice/tones/, voice/CLASSIFICATION.md,
    # future voice/ prose) — those are marker-driven per the scan_file matrix.
    "voice/base/",
    # Raw ground-truth corpus — relocated from the voice-doc consumer (the old cv-linkedin/
    # voice corpus) to dotfiles/voice/corpus/ per dotfiles#517 Phase F (operator-
    # approved override of the #513 PRIVATE-STAY). Never CV-prose to scan (may
    # contain authentic "banned" words used sincerely).
    "voice/corpus/",
    "cv-linkedin/job-research/",
    "cv-linkedin/voice-analysis-reports/",
    "cv-linkedin/MASTER_PROFILE.md",
    "cv-linkedin/METRIC_PROVENANCE.md",
    # cv-linkedin/VOICE_PROFILE.md removed (#513): relocated to dotfiles/voice/base/ (covered
    # by the "voice/base/" prefix above); the voice-doc consumer's pointer stub at the old path is iamhoi-exempt.
    "cv-linkedin/PERSONA_CONTEXT.md",
    "cv-linkedin/INTERVIEW_PREP_BANK.md",
    "cv-linkedin/HIRER_PROFILE.md",
    ".claude/",
    "docs/",
)

# File suffixes the scanner collects.
#
# Markdown was the only one until operator copy first moved into a TEMPLATE: a
# consent label rendered by a Hugo partial is public operator-facing prose that
# happens to live in a .html file, and a markdown-only collector cannot see it.
# Pointing the guard at a template directory without this reported "[OK] No files
# to scan" and exited 0 whether the copy was clean or full of tells, which is a
# gate that cannot fail.
#
# Widening the collector is cheap because the guard is marker-driven and
# default-SKIP: it reads only inside <!-- iamhoi --> regions, so an ordinary
# template is collected and then scanned for nothing. Measured on the first
# consumer to wire a template root: 35 files collected, 0 scanned, 0 flagged.
# WHY .js IS NOT HERE, recorded because it was proposed and rejected on evidence
# (hoiboy-uk#56 Ralph escalation class sweep). The sweep observed correctly that
# the em-dash guard covers functions/*.js on the stated ground that a Pages
# Function "emits strings a READER sees", while this guard does not see the same
# strings, and called the two guards inconsistent.
#
# Adding ".js" would NOT close that gap; it would open a new one. This guard is
# marker-driven and default-SKIP: it reads only inside <!-- iamhoi --> regions,
# and BOTH marker syntaxes are detected as a STANDALONE line (line.strip() == m,
# see voice_rules.py). Neither `<!-- iamhoi -->` nor `# iamhoi` is valid
# JavaScript on a line of its own, so no .js file can carry a region. Collecting
# .js would therefore scan every one of them for nothing and report OK whatever
# the copy said -- a gate that cannot fail, which is the exact defect class the
# sweep was convened to remove.
#
# The coverage that DOES apply to those strings is the em-dash zero-tolerance
# guard, which is whole-file and already scans functions/. Closing the rest of
# the gap needs a JS-comment marker syntax in voice_rules.py, which is a change
# to the marker model across every consumer, not a suffix edit here.
SCAN_SUFFIXES: tuple[str, ...] = (".md", ".html")

# Blog mode: default file selection (run by CI on the whole content/
# + docs/research/ tree).
DEFAULT_PATHS_BLOG: tuple[str, ...] = (
    "content/posts",
    "content/_index.md",
    "content/about.md",
    "docs/research",
    # The service pages are the STRICTEST surface in blog mode (see
    # SERVICE_PAGE_PREFIXES below), so leaving them out of the default set meant
    # a bare `--mode blog` run reported OK on a dirty selling page - the exact
    # surface dotfiles#563 exists to police. Entries that do not exist in a given
    # consumer are skipped by the is_dir/exists test at the call site, so this is
    # inert in the repos that have no such tree.
    "content/hire-hoi",
)


def collect_scannable(directory: Path) -> list[Path]:
    """Every scannable file under a directory, in a deterministic order.

    Sorted across the whole set rather than per suffix, so the scan order does
    not depend on which suffix was listed first in SCAN_SUFFIXES.
    """
    found: list[Path] = []
    for suffix in SCAN_SUFFIXES:
        found.extend(directory.rglob(f"*{suffix}"))
    return sorted(found)


# Blog mode: whole-file scan whitelist. Currently empty — all hoiboy-uk
# content is marker-opt-in or cutoff-filtered.
PUBLIC_FACING_GLOBS_BLOG: tuple[str, ...] = ()

# Blog mode: paths NEVER scanned regardless of markers. The voice
# guard plan / profile / AI tells docs quote banned words verbatim
# in code fences and would trip the state machine.
EXEMPT_PATHS_BLOG: tuple[str, ...] = (
    # dotfiles#513: relocated voice persona BASE layer — never scanned in either
    # mode (analysis docs quote banned words verbatim as examples). Narrowed from
    # "voice/" to "voice/base/" (#513 Phase 6 AC6.1) so non-base voice files stay
    # marker-driven-scannable by the replacement dotfiles-side gate.
    "voice/base/",
    "voice/corpus/",  # relocated raw corpus (#517 Phase F) — never scanned
    "legacy/",
    ".github/",
    "node_modules/",
    "public/",
    "docs/research/11_VOICE_PROFILE.md",
    "docs/research/12_AI_WRITING_TELLS.md",
    "docs/research/13_VOICE_GUARD_PLAN.md",
)

# Service pages — commercial copy, scanned STRICTLY whatever the mode (dotfiles#563).
#
# The commercial copy rules (effort signalling, zero-to-one form, the Canonical
# clarifier) used to be gated on `--mode cv` alone. A Hugo blog repo runs the
# guard as `--mode blog` across its whole content tree, so the pages that SELL
# inherited the leniency written for personal blog posts — backwards, since the
# leniency exists precisely because a blog post is personal experience. The
# banned "12 to 15 hours a day every day" reached a live service page that way.
#
# Path-scoped rather than mode-scoped: one repo serves both registers, so the
# mode flag cannot tell them apart. Kept to the paths the operator named — a
# prefix that matches nothing in a given consumer simply never fires there.
SERVICE_PAGE_PREFIXES: tuple[str, ...] = (
    "content/hire-hoi/",
)


def detect_repo_root(start: Path) -> Path:
    """Walk up from `start` looking for the nearest .git directory.

    Mirror-portable: works whether the script lives at SST3/scripts/
    (dotfiles canonical, parents[2] = repo root) or scripts/ (consumer
    mirror, parents[1] = repo root).
    """
    cur = start.resolve()
    if cur.is_file():
        cur = cur.parent
    while cur != cur.parent:
        if (cur / ".git").exists():
            return cur
        cur = cur.parent
    raise RuntimeError(f"could not detect repo root from {start}")


# ---------------------------------------------------------------------------
# Region extraction (single-pass state machine)
# ---------------------------------------------------------------------------
def extract_voice_regions(text: str) -> list[tuple[int, str]]:
    """
    Parse text line-by-line, return list of (lineno, line_text) tuples for
    every line inside <!-- iamhoi --> ... <!-- iamhoiend --> regions, with
    any <!-- iamhoi-skip --> ... <!-- iamhoi-skipend --> sub-regions excluded.
    Line numbers are 1-indexed and reference the original file (so checker
    findings cite the real line, even across skip-holes).

    Hard-fails (raises ValueError) on:
      - unclosed iamhoi marker
      - nested iamhoi marker
      - orphan iamhoi-skip
      - iamhoi-exempt after first non-blank line
      - multiple iamhoi-exempt markers
      - mixed HTML and `# ` syntax in one file

    Returns [] if file is exempt or has no markers.
    """
    lines = text.split("\n")

    # Detect syntax mixing.
    html_markers = (
        MARKER_OPEN_HTML, MARKER_CLOSE_HTML, MARKER_EXEMPT_HTML,
        MARKER_SKIP_OPEN_HTML, MARKER_SKIP_CLOSE_HTML,
    )
    hash_markers = (
        MARKER_OPEN_HASH, MARKER_CLOSE_HASH, MARKER_EXEMPT_HASH,
        MARKER_SKIP_OPEN_HASH, MARKER_SKIP_CLOSE_HASH,
    )
    # Both syntaxes detect a marker only as a STANDALONE line (line.strip() == m),
    # never a bare substring. A backtick mention of `<!-- iamhoi -->` in prose
    # (as the voice/tones/*.md specs carry) must NOT flip the file into HTML
    # syntax mode — otherwise a hash-marked file that merely documents the HTML
    # token falsely trips the mixed-syntax hard fail (#33 AC 4.3).
    has_html = any(
        any(line.strip() == m for line in lines) for m in html_markers
    )
    has_hash = any(
        any(line.strip() == m for line in lines) for m in hash_markers
    )
    if has_html and has_hash:
        raise ValueError(
            "mixed HTML <!-- iamhoi --> and # iamhoi syntax in one file (hard fail)"
        )

    if not has_html and not has_hash:
        return []

    if has_html:
        OPEN, CLOSE, EXEMPT = MARKER_OPEN_HTML, MARKER_CLOSE_HTML, MARKER_EXEMPT_HTML
        SKIP_OPEN, SKIP_CLOSE = MARKER_SKIP_OPEN_HTML, MARKER_SKIP_CLOSE_HTML
    else:
        OPEN, CLOSE, EXEMPT = MARKER_OPEN_HASH, MARKER_CLOSE_HASH, MARKER_EXEMPT_HASH
        SKIP_OPEN, SKIP_CLOSE = MARKER_SKIP_OPEN_HASH, MARKER_SKIP_CLOSE_HASH

    # Exempt validation: first non-blank line only, exactly once.
    exempt_lines = [i for i, line in enumerate(lines) if line.strip() == EXEMPT]
    if exempt_lines:
        if len(exempt_lines) > 1:
            raise ValueError(
                f"multiple iamhoi-exempt markers (lines {[n+1 for n in exempt_lines]}) (hard fail)"
            )
        # Skip a leading YAML frontmatter block (---…---) so an iamhoi-exempt
        # placed as the first non-blank BODY line is accepted — consistent with
        # check-iamhoi-wrapping.py's strip_frontmatter. Without this, the file's
        # first non-blank line is the frontmatter `---`, so a content page (legal
        # boilerplate etc.) could never carry a valid iamhoi-exempt (#33 AC 6.7).
        body_start = 0
        if lines and lines[0].strip() == "---":
            for j in range(1, len(lines)):
                if lines[j].strip() == "---":
                    body_start = j + 1
                    break
        first_nonblank = next(
            (i for i in range(body_start, len(lines)) if lines[i].strip()), None
        )
        if exempt_lines[0] != first_nonblank:
            raise ValueError(
                f"iamhoi-exempt must be the first non-blank line (found at line {exempt_lines[0]+1}) (hard fail)"
            )
        return []

    out: list[tuple[int, str]] = []
    in_region = False
    in_skip = False
    region_start = 0
    skip_start = 0

    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped == OPEN:
            if in_region:
                raise ValueError(
                    f"nested iamhoi marker at line {i+1} (hard fail)"
                )
            in_region = True
            region_start = i + 1
            continue
        if stripped == CLOSE:
            if not in_region:
                raise ValueError(
                    f"iamhoiend without matching iamhoi at line {i+1} (hard fail)"
                )
            if in_skip:
                raise ValueError(
                    f"iamhoiend inside iamhoi-skip block at line {i+1} (hard fail)"
                )
            in_region = False
            continue
        if stripped == SKIP_OPEN:
            if not in_region:
                raise ValueError(
                    f"orphan iamhoi-skip at line {i+1} (must be inside an iamhoi block) (hard fail)"
                )
            if in_skip:
                raise ValueError(
                    f"nested iamhoi-skip at line {i+1} (hard fail)"
                )
            in_skip = True
            skip_start = i + 1
            continue
        if stripped == SKIP_CLOSE:
            if not in_skip:
                raise ValueError(
                    f"iamhoi-skipend without matching iamhoi-skip at line {i+1} (hard fail)"
                )
            in_skip = False
            continue
        if in_region and not in_skip:
            out.append((i + 1, line))

    if in_region:
        raise ValueError(
            f"unclosed iamhoi marker (opened at line {region_start}) (hard fail)"
        )
    if in_skip:
        raise ValueError(
            f"unclosed iamhoi-skip (opened at line {skip_start}) (hard fail)"
        )

    return out


# ---------------------------------------------------------------------------
# Per-line checks
# ---------------------------------------------------------------------------
def _check_lines(
    numbered_lines: list[tuple[int, str]], file: str,
    commercial_copy_rules: bool = False,
) -> list[Finding]:
    findings: list[Finding] = []
    for ln, line in numbered_lines:
        if EM_DASH in line:
            findings.append(Finding(file, ln, "EM_DASH", line.strip()[:100]))
        for m in BANNED_WORDS_PATTERN.finditer(line):
            findings.append(
                Finding(file, ln, "AI_WORD", f'"{m.group(0)}": {line.strip()[:80]}')
            )
        for m in BANNED_PHRASES_PATTERN.finditer(line):
            findings.append(
                Finding(file, ln, "AI_PHRASE", f'"{m.group(0)}": {line.strip()[:80]}')
            )
        for ch in SMART_QUOTE_CHARS:
            if ch in line:
                findings.append(
                    Finding(file, ln, "SMART_QUOTE", line.strip()[:100])
                )
                break
        for ch in UNICODE_ARROW_CHARS:
            if ch in line:
                findings.append(
                    Finding(file, ln, "UNICODE_ARROW", line.strip()[:100])
                )
                break
        if NEGATION_PATTERN.search(line):
            findings.append(
                Finding(file, ln, "NEGATION_FRAME", line.strip()[:100])
            )
        for m in MOTTO_PATTERN.finditer(line):
            if not motto_is_correct(m.group(1), m.group(2), m.group(3)):
                findings.append(Finding(
                    file, ln, "MOTTO_FORMAT",
                    f'"{m.group(0)}" -> must be *This is the Way* '
                    f'(exact case, italic): {line.strip()[:80]}'
                ))
        # Commercial-copy rules (operator 2026-07-13; re-scoped dotfiles#563).
        # ON for CV mode and for the service pages that sell; OFF for blog
        # posts, whose casual voice uses these bare forms freely.
        if commercial_copy_rules:
            # (0) no effort signalling — outcomes only. Every match is a
            # violation; there is no correct rendering to fall back to.
            for m in EFFORT_SIGNALLING_PATTERN.finditer(line):
                findings.append(Finding(
                    file, ln, "EFFORT_SIGNALLING",
                    f'"{m.group(0)}" -> selling copy states outcomes, not hours: '
                    f'{line.strip()[:80]}'
                ))
            # (1) the "zero to one" concept must be written EXACTLY as
            # `zero to one (0-to-1)`. Flag every bare form.
            for m in ZERO_TO_ONE_PATTERN.finditer(line):
                if not zero_to_one_is_correct(m.group(0)):
                    findings.append(Finding(
                        file, ln, "ZERO_TO_ONE_FORMAT",
                        f'"{m.group(0)}" -> must be the exact phrase '
                        f'"zero to one (0-to-1)": {line.strip()[:80]}'
                    ))
            # (2) the employer "Canonical" must read exactly
            # "Canonical (Ubuntu Linux)". Flag bare "Canonical", "Ex-Canonical"
            # AND the shorter "Canonical (Ubuntu)".
            for m in CANONICAL_UBUNTU_PATTERN.finditer(line):
                if not canonical_ubuntu_is_correct(m.group(0)):
                    findings.append(Finding(
                        file, ln, "CANONICAL_UBUNTU",
                        f'"{m.group(0)}" -> must be "Canonical (Ubuntu Linux)": '
                        f'{line.strip()[:80]}'
                    ))
    return findings


def _check_bold_bullets(text: str, file: str, is_cv: bool) -> list[Finding]:
    # Whole-file scan only. Marker regions are short prose and never need this
    # check; skipping them avoids 99% of false positives. Threshold imported
    # from voice_rules.py (single source) — fixes #460 AC 1.4 hardcoded literal.
    threshold = BOLD_BULLET_THRESHOLD_CV if is_cv else BOLD_BULLET_THRESHOLD_DEFAULT
    matches = BOLD_BULLET_PATTERN.findall(text)
    if len(matches) > threshold:
        return [Finding(
            file, 0, "BOLD_BULLET",
            f"{len(matches)} bold-first bullets (threshold: {threshold})",
        )]
    return []


# ---------------------------------------------------------------------------
# Structural AI-tell detectors (dotfiles#517 Phase E)
#
# Whole-text checks (like _check_bold_bullets), NOT per-line. They are NOT run
# in the default marker-gated CV/blog scan (which would risk false positives on
# metric-dense CVs); they fire only via run_structural_checks(), invoked by the
# --structural CLI flag and by the test/sample-invocation harness. Each is tuned
# (thresholds in voice_rules.py) so the authentic Hoi corpus yields ZERO flags.
# ---------------------------------------------------------------------------
def _strip_markup(s: str) -> str:
    """Remove URLs, HTML tags, and markdown link targets — incidental digit
    sources that are not prose."""
    s = URL_PATTERN.sub(" ", s)
    s = MD_LINK_TARGET_PATTERN.sub(" ", s)
    s = HTML_TAG_PATTERN.sub(" ", s)
    return s


def _split_paragraphs(text: str) -> list[tuple[int, str]]:
    """Return (start_line_no, paragraph_text) for blank-line-separated PROSE
    blocks. Skips code fences, markdown table rows, list/inventory lines, and
    strips URLs/HTML/markdown — all incidental-number sources that are not prose
    AI tells (the false-positive class: affiliate links, addresses, packing lists).
    """
    out: list[tuple[int, str]] = []
    lines = text.split("\n")
    buf: list[str] = []
    start = 1
    in_fence = False

    def flush() -> None:
        nonlocal buf
        if buf:
            out.append((start, " ".join(buf)))
            buf = []

    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        # Blank, table row, or list/inventory line ends the current paragraph
        # and is itself NOT prose to analyse.
        if (not stripped) or stripped.startswith("|") or LIST_LINE_PATTERN.match(line):
            flush()
            continue
        cleaned = _strip_markup(stripped).strip()
        if not cleaned:
            flush()
            continue
        if not buf:
            start = i
        buf.append(cleaned)
    flush()
    return out


def _check_numeric_density(text: str, file: str) -> list[Finding]:
    """STAT_STACK: a substantial prose paragraph where numbers are dense.

    Evidence-numbers in narrative sit well below the ratio; AI stat-stacks
    ("3x faster, 40% more efficient, 10x ROI, 200% growth") sit far above it.
    """
    findings: list[Finding] = []
    for ln, para in _split_paragraphs(text):
        n_numbers = len(NUMBER_TOKEN_PATTERN.findall(para))
        n_words = len(WORD_TOKEN_PATTERN.findall(para))
        if n_words < NUMERIC_DENSITY_MIN_WORDS or n_numbers < NUMERIC_DENSITY_MIN_NUMBERS:
            continue
        ratio = n_numbers / (n_words + n_numbers)
        if ratio >= NUMERIC_DENSITY_RATIO:
            findings.append(Finding(
                file, ln, "STAT_STACK",
                f"{n_numbers} numbers / {n_words} words (ratio {ratio:.2f} >= "
                f"{NUMERIC_DENSITY_RATIO}): {para[:70]}",
            ))
    return findings


def _check_rule_of_three(text: str, file: str) -> list[Finding]:
    """RULE_OF_THREE: the AI 'X, Y, and Z' triple where ALL THREE items are
    GENERIC AI-cliché abstract nouns. Hoi writes tricolons too, including
    domain-abstract ones, so the detector flags ONLY the curated-generic set
    (deliberately excludes Hoi's domain words) — minimal recall, ~0 FPs.
    """
    findings: list[Finding] = []
    for m in RULE_OF_THREE_PATTERN.finditer(text):
        items = [m.group(1), m.group(2), m.group(3)]
        n_generic = sum(w.lower() in GENERIC_AI_ABSTRACT for w in items)
        if n_generic >= RULE_OF_THREE_MIN_ABSTRACT:
            ln = text[: m.start()].count("\n") + 1
            findings.append(Finding(
                file, ln, "RULE_OF_THREE",
                f"generic AI abstract-noun triple: {', '.join(items)}",
            ))
    return findings


def _sentences_with_lines(text: str) -> list[tuple[int, str, int]]:
    """(line_no, sentence, word_count) for each prose sentence, in order.

    Prose lines (no fences, table rows, headings or list lines) are joined into one
    string so a sentence may wrap across lines, as before; each sentence keeps the
    line it STARTS on (1-based, in `text`), so a finding can name where to look
    (dotfiles#588 AC 4.1). Sentences with no words are dropped.
    """
    prose_parts: list[str] = []
    part_starts: list[int] = []   # offset of each part in the joined prose
    part_lines: list[int] = []    # its line number in `text`
    offset = 0
    in_fence = False
    for line_no, line in enumerate(text.split("\n"), 1):
        s = line.strip()
        if s.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or s.startswith("|") or s.startswith("#") or LIST_LINE_PATTERN.match(line):
            continue
        part = _strip_markup(line)
        part_starts.append(offset)
        part_lines.append(line_no)
        prose_parts.append(part)
        offset += len(part) + 1   # the " " the join adds
    prose = " ".join(prose_parts)
    out: list[tuple[int, str, int]] = []
    splits = list(SENTENCE_SPLIT_PATTERN.finditer(prose))
    starts = [0] + [m.end() for m in splits]
    ends = [m.start() for m in splits] + [len(prose)]
    for start, end in zip(starts, ends):
        sent = prose[start:end]
        n = len(WORD_TOKEN_PATTERN.findall(sent))
        if n == 0:
            continue
        first_char = start + (len(sent) - len(sent.lstrip()))
        line_no = part_lines[bisect.bisect_right(part_starts, first_char) - 1]
        out.append((line_no, sent.strip(), n))
    return out


def _pop_stdev(xs: list[int]) -> float:
    n = len(xs)
    if n == 0:
        return 0.0
    mean = sum(xs) / n
    return (sum((x - mean) ** 2 for x in xs) / n) ** 0.5


def _check_rhythm_uniform(text: str, file: str) -> list[Finding]:
    """RHYTHM_UNIFORM: a run of K+ consecutive sentences all in the AI smooth
    band (LOW..HIGH words) with low variance. Hoi's rhythm is lumpy.

    The finding carries the line of the run's first sentence and its first words,
    so the agent rewriting the draft can find the run (dotfiles#588 AC 4.1)."""
    sentences = _sentences_with_lines(text)
    counts = [n for _, _, n in sentences]
    findings: list[Finding] = []
    run_start = None
    for i, n in enumerate(counts):
        if RHYTHM_UNIFORM_LOW <= n <= RHYTHM_UNIFORM_HIGH:
            if run_start is None:
                run_start = i
        else:
            run_start = None
        if run_start is not None:
            run = counts[run_start : i + 1]
            if len(run) >= RHYTHM_UNIFORM_RUN and _pop_stdev(run) <= RHYTHM_UNIFORM_MAX_STDEV:
                first_line, first_sentence, _ = sentences[run_start]
                first_words = " ".join(first_sentence.split()[:8])
                findings.append(Finding(
                    file, first_line, "RHYTHM_UNIFORM",
                    f"{len(run)} consecutive sentences in {RHYTHM_UNIFORM_LOW}-"
                    f"{RHYTHM_UNIFORM_HIGH} word band, stdev {_pop_stdev(run):.1f}; "
                    f'run starts: "{first_words}..."',
                ))
                run_start = None  # report once per run, then reset
    return findings


def run_structural_checks(text: str, file: str) -> list[Finding]:
    """Aggregate the 3 structural detectors. The single entry point used by the
    --structural CLI flag, the test suite, and the sample-invocation gate."""
    findings: list[Finding] = []
    findings.extend(_check_numeric_density(text, file))
    findings.extend(_check_rule_of_three(text, file))
    findings.extend(_check_rhythm_uniform(text, file))
    return findings


# ---------------------------------------------------------------------------
# File scan dispatcher (mode-aware)
# ---------------------------------------------------------------------------
def is_exempt(file_path: Path, repo_root: Path, exempt_paths: tuple[str, ...]) -> bool:
    # A file outside repo_root cannot match a repo-relative exempt prefix, so it
    # is simply not exempt (e.g. --structural scanning a sibling-repo corpus path
    # before #517 Phase F relocates it into dotfiles/voice/corpus/).
    try:
        rel = str(file_path.relative_to(repo_root))
    except ValueError:
        return False
    return any(rel.startswith(p) for p in exempt_paths)


def is_whitelisted(file_path: Path, repo_root: Path, whitelist: tuple[str, ...]) -> bool:
    """Whole-file scan whitelist."""
    try:
        rel = str(file_path.relative_to(repo_root))
    except ValueError:
        return False
    return rel in whitelist


def is_service_page(file_path: Path, repo_root: Path) -> bool:
    """True for a commercial service page (SERVICE_PAGE_PREFIXES, dotfiles#563).

    A file outside repo_root cannot match a repo-relative prefix, so it is
    simply not a service page — same convention as is_exempt().
    """
    try:
        rel = str(file_path.relative_to(repo_root))
    except ValueError:
        return False
    return rel.startswith(SERVICE_PAGE_PREFIXES)


def scan_file(file_path: Path, repo_root: Path, mode: str) -> list[Finding]:
    """
    Mode-aware decision matrix (default = SKIP):

    CV mode (recruiter-facing CVs — whitelist takes precedence over markers
    so em-dashes in CV Experience bullets outside the Summary iamhoi block
    are caught — see #433 post-mortem):
      iamhoi-exempt path        -> SKIP
      whole-file-scan whitelist -> scan whole file
      iamhoi markers present    -> scan tagged regions only
      otherwise                 -> SKIP

    Blog mode (Hugo blog content — region-first matches the legacy
    hoiboy-uk variant's behaviour; whitelist is currently empty):
      iamhoi-exempt path        -> SKIP
      iamhoi markers present    -> scan tagged regions only
      whole-file-scan whitelist -> scan whole file (back-compat, empty for now)
      otherwise                 -> SKIP

    WHICH lines get scanned is the matrix above and is unchanged by mode-vs-path.
    HOW STRICTLY they are judged is separate: the commercial-copy rules are ON in
    CV mode and on any SERVICE_PAGE_PREFIXES path, so a service page inside a
    blog-mode repo is judged as the selling copy it is (dotfiles#563).
    """
    commercial = (mode == "cv") or is_service_page(file_path, repo_root)

    if mode == "cv":
        exempt = EXEMPT_PATHS_CV
        whitelist = WHOLE_FILE_SCAN_GLOBS_CV
    else:
        exempt = EXEMPT_PATHS_BLOG
        whitelist = PUBLIC_FACING_GLOBS_BLOG

    if is_exempt(file_path, repo_root, exempt):
        return []

    try:
        # utf-8-sig transparently strips BOM. Normalise CRLF/CR to LF
        # so line offsets are stable on Windows-authored files.
        raw = file_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        return [Finding(str(file_path), 0, "READ_ERROR", str(e))]
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    file_str = str(file_path)

    if mode == "cv":
        if is_whitelisted(file_path, repo_root, whitelist):
            is_cv = file_path.name.startswith("CV_AI_TRANSFORMATION")
            numbered = list(enumerate(text.split("\n"), 1))
            findings = _check_lines(numbered, file_str, commercial_copy_rules=commercial)
            findings.extend(_check_bold_bullets(text, file_str, is_cv))
            return findings
        try:
            regions = extract_voice_regions(text)
        except ValueError as e:
            return [Finding(file_str, 0, "MARKER_ERROR", str(e))]
        if regions:
            return _check_lines(regions, file_str, commercial_copy_rules=commercial)
        return []

    # blog mode: region-first, then legacy whitelist (currently empty).
    try:
        regions = extract_voice_regions(text)
    except ValueError as e:
        return [Finding(file_str, 0, "MARKER_ERROR", str(e))]
    if regions:
        return _check_lines(regions, file_str, commercial_copy_rules=commercial)
    if is_whitelisted(file_path, repo_root, whitelist):
        is_cv = "CV_AI_TRANSFORMATION" in file_str
        numbered = list(enumerate(text.split("\n"), 1))
        findings = _check_lines(numbered, file_str, commercial_copy_rules=commercial)
        findings.extend(_check_bold_bullets(text, file_str, is_cv))
        return findings
    return []


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
TYPE_LABELS = {
    "EM_DASH": "Em Dashes (AI punctuation tell)",
    "AI_WORD": "AI-Flagged Words",
    "AI_PHRASE": "AI-Flagged Phrases",
    "SMART_QUOTE": "Smart Quotes (use ASCII quotes)",
    "UNICODE_ARROW": "Unicode Arrows (use plain text)",
    "BOLD_BULLET": "Bold-First Bullet Pattern",
    "NEGATION_FRAME": "Negation Framing (\"It's not X, it's Y\")",
    "EFFORT_SIGNALLING": "Effort Signalling (hours/day, FTE — outcomes only in selling copy)",
    # The three commercial-copy rules below predate this table and were never
    # added to it, so they printed as raw keys in the report the operator reads
    # to decide what to fix. Added with EFFORT_SIGNALLING rather than left as
    # the odd ones out (#563).
    "MOTTO_FORMAT": "Motto Format (must be the exact italic *This is the Way*)",
    "ZERO_TO_ONE_FORMAT": "Zero-to-One Format (must be the exact \"zero to one (0-to-1)\")",
    "CANONICAL_UBUNTU": "Canonical Clarifier (must read \"Canonical (Ubuntu Linux)\")",
    "STAT_STACK": "Numeric Density / Stat-Stacking (numbers-as-hype, not evidence)",
    "RULE_OF_THREE": "Rule-of-Three Abstract-Noun Triple (AI scaffold)",
    "RHYTHM_UNIFORM": "Rhythm Uniformity (smooth AI sentence band)",
    "MARKER_ERROR": "Voice Guard Marker Error (hard fail)",
    "READ_ERROR": "File Read Error",
}


def parse_post_date(file_path: Path) -> date | None:
    """
    Parse the frontmatter `date:` field via stdlib regex (NOT PyYAML).
    Returns date or None if file has no frontmatter date field.
    Hard-fails (raises ValueError) on malformed `date:` lines.
    """
    try:
        text = file_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return None
    # Look only inside the first YAML frontmatter block (between --- markers)
    # to avoid matching `date:` strings deeper in the body.
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        raise ValueError(f"{file_path}: unterminated frontmatter")
    front = text[3:end]
    if "date:" not in front:
        return None
    m = FRONTMATTER_DATE_PATTERN.search(front)
    if not m:
        raise ValueError(
            f"{file_path}: malformed frontmatter `date:` (must be YYYY-MM-DD)"
        )
    return date.fromisoformat(m.group(1))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Marker-driven voice guard (CV / blog modes).",
    )
    parser.add_argument(
        "--mode", choices=["cv", "blog"], default="cv",
        help="Scan mode: cv (recruiter-facing CV repos, default) or blog (Hugo blog).",
    )
    parser.add_argument(
        "--check-only-new", dest="check_only_new",
        action="store_true", default=None,
        help="(blog mode) Skip committed posts dated < HOIBOY_CUTOFF_DATE (a post new to git "
             "is scanned whatever its date). Default ON in blog mode.",
    )
    parser.add_argument(
        "--no-check-only-new", dest="check_only_new", action="store_false",
        help="(blog mode) Disable cutoff filter; scan all dated posts (e.g. voice-staging research files).",
    )
    parser.add_argument(
        "--structural", action="store_true",
        help="(dotfiles#517 Phase E) ALSO run the structural AI-tell detectors "
             "(STAT_STACK / RULE_OF_THREE / RHYTHM_UNIFORM) on each passed file's "
             "whole text, bypassing marker-gating. Off by default (no CV-scan regression).",
    )
    parser.add_argument("paths", nargs="*", help="Files / dirs to scan; uses mode defaults if empty.")
    args = parser.parse_args()

    # Default check_only_new = True in blog mode (back-compat with hoiboy-uk
    # pre-commit hook); ignored in cv mode.
    if args.check_only_new is None:
        args.check_only_new = (args.mode == "blog")

    repo_root = detect_repo_root(Path(__file__).resolve())
    files_to_scan: list[Path] = []

    unscannable: list[str] = []
    if args.paths:
        for arg in args.paths:
            p = Path(arg).resolve()
            if p.is_dir():
                files_to_scan.extend(collect_scannable(p))
            elif p.exists() and p.suffix in SCAN_SUFFIXES:
                files_to_scan.append(p)
            elif p.exists():
                # An explicitly-named file this guard cannot open used to be
                # dropped in silence, and the run then printed "[OK] No files to
                # scan" and exited 0. Asking "is this file voice-clean?" and
                # being told OK, when the answer is "I did not look", is the same
                # fail-open shape as a gate that skips what it cannot resolve.
                #
                # A caller passing a DIRECTORY is unaffected: an unscannable file
                # inside it was never selected in the first place, which is the
                # collector working as designed rather than a refusal.
                #
                # No hook can reach this: every consumer's check-voice-tells
                # `files:` filter is .md (hoiboy-uk adds .html), surveyed across
                # all five mirrors at the time of the change. It fires only on a
                # hand-written or agent-written invocation, which is exactly the
                # case that must not come back green.
                unscannable.append(f"{arg} (suffix {p.suffix or 'none'!r})")
            else:
                # The branch this if/elif/elif was missing. A path that does not
                # exist matched NONE of the three tests above and fell out of the
                # loop entirely: not scanned, not reported, not counted. The run
                # then printed "[OK] No files to scan" and exited 0 -- the exact
                # symptom the comment above quotes, reproduced one branch below
                # its own fix, because that fix enumerated the shapes a file can
                # have and not the case where there is no file.
                unscannable.append(f"{arg} (does not exist)")
    else:
        if args.mode == "cv":
            for glob_pattern in (*WHOLE_FILE_SCAN_GLOBS_CV, *REGION_SCAN_GLOBS_CV):
                for p in repo_root.glob(glob_pattern):
                    if p.exists():
                        files_to_scan.append(p)
        else:
            for rel in DEFAULT_PATHS_BLOG:
                p = repo_root / rel
                if p.is_dir():
                    files_to_scan.extend(collect_scannable(p))
                elif p.exists():
                    files_to_scan.append(p)

    if unscannable:
        print(
            "[ERROR] asked to scan file(s) this guard cannot read, so no verdict "
            "was reached for them:\n  " + "\n  ".join(unscannable) +
            f"\nScannable suffixes: {', '.join(SCAN_SUFFIXES)}. Passing them "
            "silently would report OK for a file that was never opened.",
            file=sys.stderr,
        )
        return 2

    # COVERAGE FLOOR, applied to the COLLECTED set, before the cutoff filter.
    # The two emptiness cases are not the same and must not share an exit code:
    # collecting nothing means the scan roots are wrong or the tree is not
    # checked out, while a collected set the cutoff filter then empties means
    # every candidate was legacy prose, which is this guard working as designed.
    # Reporting both as "[OK] No files to scan" is what let a whole run examine
    # zero files and call it a pass.
    if not files_to_scan:
        print(
            f"[FAIL] [vacuous-gate] check-ai-writing-tells: collected 0 files from "
            f"{'the given paths' if args.paths else 'the default scan roots'} under "
            f"{repo_root}, so every voice assertion below held vacuously. Check the "
            f"path arguments, or that this is a checkout of the repo you meant.",
            file=sys.stderr,
        )
        return 2

    collected = len(files_to_scan)

    # Cutoff-date filter (blog mode + check_only_new only).
    if args.mode == "blog" and args.check_only_new:
        kept: list[Path] = []
        for f in files_to_scan:
            try:
                rel = f.relative_to(repo_root)
            except ValueError:
                rel = f
            if str(rel).startswith("content/posts"):
                try:
                    d = parse_post_date(f)
                except ValueError as e:
                    print(f"[ERROR] {e}", file=sys.stderr)
                    return 1
                if cutoff_exempt(f, d):
                    continue
            kept.append(f)
        files_to_scan = kept

    if not files_to_scan:
        # Legitimate: candidates existed, and the cutoff ruled every one of them
        # out as legacy. Named as such, with the count, so it cannot be misread
        # as the collection having failed.
        print(
            f"[OK] {collected} file(s) collected, all committed and dated before the "
            f"{HOIBOY_CUTOFF_DATE} cutoff; nothing in scope to scan."
        )
        return 0

    all_findings: list[Finding] = []
    for f in files_to_scan:
        all_findings.extend(scan_file(f, repo_root, args.mode))
        if args.structural:
            try:
                raw = f.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeDecodeError) as e:
                all_findings.append(Finding(str(f), 0, "READ_ERROR", str(e)))
                continue
            text = raw.replace("\r\n", "\n").replace("\r", "\n")
            all_findings.extend(run_structural_checks(text, str(f)))

    if not all_findings:
        print(f"[OK] No voice tells found in {len(files_to_scan)} files")
        return 0

    print("=" * 60)
    print("VOICE GUARD: TELLS DETECTED")
    print("=" * 60)
    print()

    by_type: dict[str, list[Finding]] = {}
    for f in all_findings:
        by_type.setdefault(f.type, []).append(f)

    for tell_type, findings in by_type.items():
        label = TYPE_LABELS.get(tell_type, tell_type)
        print(f"[{label}] ({len(findings)} occurrences)")
        for f in findings[:10]:
            loc = f"{Path(f.file).name}:{f.line}" if f.line else Path(f.file).name
            print(f"  {loc}: {f.detail}")
        if len(findings) > 10:
            print(f"  ... and {len(findings) - 10} more")
        print()

    print(f"TOTAL: {len(all_findings)} tells in {len(files_to_scan)} files")
    print()
    print("Fix: dotfiles/voice/base/VOICE_PROFILE.md Sections 8 + 19")
    if set(by_type) - {"STAT_STACK", "RULE_OF_THREE", "RHYTHM_UNIFORM"}:
        print("Wrap quoted/example prose in <!-- iamhoi-skip --> ... <!-- iamhoi-skipend -->")
    return 1


if __name__ == "__main__":
    sys.exit(main())
