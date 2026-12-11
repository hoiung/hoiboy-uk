#!/usr/bin/env python3
"""
Single source of truth for operator-voice guard rules.

Canonical Python copy of the rules described in the human-readable companion
`dotfiles/voice/base/VOICE_PROFILE.md` §8 (anti-vocabulary and the banned
phrases).

This module is consumed by `check-ai-writing-tells.py` — the canonical hook here,
plus a byte-identical vendored copy of BOTH files in every voice-guarded consumer.
The consumer set is NOT enumerated here: it grew with #560 and would rot again on
the next voice-guarded consumer, and this file is itself vendored to a PUBLIC
mirror, so a literal list would publish the private consumer names. Read the
`voice_rules.py` mirrors in `SST3/drift-manifest.json` for the current set — the
manifest is the authority, the same rule this file already applies further down.

Drift between canonical and vendored copies is enforced by `check-mirror-drift.py`
(manifest-driven), wired as a pre-commit hook in each consumer. There is no parsed
mirror of VOICE_PROFILE.md; the markdown is documentation, this file is the
executable canonical.

Issue: hoiung/dotfiles#404
"""

from dataclasses import dataclass
from datetime import date
from functools import lru_cache
import os
from pathlib import Path
import re
import subprocess

# ---------------------------------------------------------------------------
# Cutoff date — hoiboy-uk legacy/new boundary
# ---------------------------------------------------------------------------
# COMMITTED posts dated < this date are voice-sacred legacy and exempt from
# scanning (cutoff_exempt below); a file new to git is scanned whatever its date.
# Posts dated >= this date are eligible (default still SKIP unless tagged).
HOIBOY_CUTOFF_DATE: date = date(2026, 4, 7)


def _git(cwd: Path, *args: str) -> "subprocess.CompletedProcess[bytes] | None":
    try:
        return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, timeout=30)  # sst3-sec: justified: git argv list from this module's callers, no shell
    except (OSError, subprocess.SubprocessError):
        return None


@lru_cache(maxsize=None)
def _added_against_head(toplevel: str) -> "frozenset[str] | None":
    """Absolute paths the index ADDS against HEAD (a rename is R, not A); None if unknown."""
    r = _git(Path(toplevel), "diff", "--cached", "--name-only", "--diff-filter=A", "-M", "-z", "HEAD")
    if r is None or r.returncode != 0:
        return None
    return frozenset(os.path.join(toplevel, os.fsdecode(b)) for b in r.stdout.split(b"\0") if b)


def is_new_to_git(path: "str | Path") -> bool:
    """True when git has no committed history for `path`: untracked, or staged as
    added. When git cannot answer (no git, not a repo, no HEAD yet) it is new."""
    p = Path(path).resolve()
    top = _git(p.parent, "rev-parse", "--show-toplevel")
    tracked = _git(p.parent, "ls-files", "--error-unmatch", "--", f":(literal){p.name}")
    if top is None or top.returncode != 0 or tracked is None or tracked.returncode != 0:
        return True
    added = _added_against_head(os.fsdecode(top.stdout.strip()))
    return added is None or str(p) in added


def cutoff_exempt(path: "str | Path", post_date: "date | None") -> bool:
    """True when `path` is legacy prose the cutoff exempts: dated before the cutoff
    AND already committed. A NEW file dated before the cutoff used to skip every
    voice check, so backdating a new post's `date:` bypassed the scanners
    (#577 escalation, class C5); only committed files keep the exemption."""
    return post_date is not None and post_date < HOIBOY_CUTOFF_DATE and not is_new_to_git(path)

# ---------------------------------------------------------------------------
# Markers (greenfield convention; HTML-comment form invisible in render)
# ---------------------------------------------------------------------------
MARKER_OPEN_HTML = "<!-- iamhoi -->"
MARKER_CLOSE_HTML = "<!-- iamhoiend -->"
MARKER_EXEMPT_HTML = "<!-- iamhoi-exempt -->"
MARKER_SKIP_OPEN_HTML = "<!-- iamhoi-skip -->"
MARKER_SKIP_CLOSE_HTML = "<!-- iamhoi-skipend -->"

MARKER_OPEN_HASH = "# iamhoi"
MARKER_CLOSE_HASH = "# iamhoiend"
MARKER_EXEMPT_HASH = "# iamhoi-exempt"
MARKER_SKIP_OPEN_HASH = "# iamhoi-skip"
MARKER_SKIP_CLOSE_HASH = "# iamhoi-skipend"

# ---------------------------------------------------------------------------
# Single characters / small char sets
# ---------------------------------------------------------------------------
EM_DASH: str = "\u2014"
SMART_QUOTE_CHARS: tuple[str, ...] = ("\u201c", "\u201d", "\u2018", "\u2019")
UNICODE_ARROW_CHARS: tuple[str, ...] = ("\u2192", "\u21d2", "\u2190", "\u21d0")

# ---------------------------------------------------------------------------
# KEEP list — authentic the operator vocabulary (NEVER add to BANNED_WORDS)
# ---------------------------------------------------------------------------
# These words are used sincerely by the operator 50+ times across his pre-AI corpus.
# Documented in dotfiles/voice/base/VOICE_PROFILE.md Section 8.
KEEP_LIST: tuple[str, ...] = (
    "passion",
    "passionate",
    "journey",
    "deeply",
    "truly",
    "navigate",
    "back to basics",
    "attention to detail",
    "fundamentals",
    "fall in love",
    # align* family — the operator's natural vocabulary for project timeline /
    # expectation management. Whitelisted 2026-04-22 per meta-rule
    # "if I type it, I use it" (see memory/feedback_if_i_type_it_i_use_it.md).
    "align",
    "alignment",
    "aligned",
    "aligning",
    "aligns",
    "alignments",
    # Additional whitelist 2026-04-22 — the operator confirmed these are his natural
    # vocabulary in the same conversation (enterprise/project words he uses
    # in emails, chats, prep). Same meta-rule as align*.
    "synergy", "synergies",
    "leverage", "leveraging", "leveraged",
    "robust",
    "landscape",
    "dynamic",
    "deliverable", "deliverables",
    "bandwidth",
    "actionable",
    # Third pass same day — Operator note: "why is stakeholder there? I use that word".
    # Same meta-rule. stakeholder/stakeholders moved here.
    "stakeholder", "stakeholders",
    # Direction-reset vocabulary (2026-04-23) — enablement lane target-role
    # keywords + Knowledge Academy Coaching & Mentoring cert (2025) domain.
    # Added per direction-reset Thread 7 + meta-rule "if I type it, I use it".
    # NOTE: facilitate/facilitating/facilitated STAYS BANNED despite semantic
    # proximity to enablement vocabulary — corporate-speak the operator does not use
    # naturally. Prefer coach / enable / run / lead instead.
    "teach", "teaching", "teaches", "taught",
    "mentor", "mentoring", "mentored", "mentors",
    "coach", "coaching", "coached", "coaches",
    "enable", "enabling", "enabled", "enables", "enablement",
    "capability", "capabilities",
    "upskill", "upskilling", "upskilled",
    "knowledge transfer",
    "AI literacy",
    "AI fluency",
    "AI adoption",
    "domain expert", "domain experts",
    "subject matter expert", "subject matter experts",
    "SME", "SMEs",
    # resonate* — operator confirmed natural vocabulary 2026-06-20 ("resonate is a
    # word I use, it should be whitelisted"). Same meta-rule "if I type it, I use it".
    "resonate", "resonates", "resonating",
    # cutting-edge — operator confirmed natural vocabulary 2026-09-30, verbatim:
    # "nothing with cutting-edge. I use that word when it suits." Same meta-rule
    # "if I type it, I use it" as the 2026-04-22 batch. It was on BANNED_WORDS as a
    # recruiter cliche, which is a STYLE objection, not a truth one, and style is his
    # call. robust / leveraged / results-driven were already whitelisted in April and he
    # reconfirmed them the same day ("I use those words alot").
    # 2026-06-20 bulk sweep — operator scanned the full BANNED_WORDS list and flagged
    # these as natural vocabulary ("I use ... lol"). Same meta-rule "if I type it, I use it".
    "iterate", "iterating", "iterated",
    "crucial",
    "invaluable",
    "low-hanging fruit",
    "touch base", "touching base", "touched base",
    "circle back", "circling back", "circled back",
    "moving forward",
    "at scale",
    "gain traction", "gaining traction", "gained traction",
    "reach out", "reaching out", "reached out",
    "results-driven",
    "detail-oriented",
    "proven track record",
    # 2026-09-08 — operator: "ecosystem should not be a banned word, I use it.
    # please whitelist". Same meta-rule "if I type it, I use it". He wrote it
    # himself into his LinkedIn About ("a new localised business model and
    # community growth ecosystem") and confirmed it on being asked. Moved OUT of
    # BANNED_WORDS, where it had sat as a corporate-sense AI tell.
    # NOTE the corpus reports (voice/base/02_word_choices.md L480, L570, L793)
    # still record that he did NOT use it in the 2014-2023 corpus. Both are true:
    # the corpus is a historical finding, the KEEP_LIST is current vocabulary.
    # Do not "resolve" the two by reverting this.
    "ecosystem", "ecosystems",
)

# ---------------------------------------------------------------------------
# Banned words — full Section 8 anti-vocabulary list (~60 entries)
# ---------------------------------------------------------------------------
# Multi-word entries are matched as whole phrases (the `\b...\b` regex around
# escaped strings handles spaces correctly). Inflections are listed explicitly
# for fail-fast behaviour rather than relying on stemming.
BANNED_WORDS: tuple[str, ...] = (
    # Single-word AI/CV-speak
    "delve", "delving", "delved",
    "spearhead", "spearheading", "spearheaded",
    "seamless", "seamlessly",
    "innovative",
    "impactful",
    "facilitate", "facilitating", "facilitated",
    "furthermore",
    "moreover",
    "pivotal",
    "tapestry",
    "realm",
    "underscore", "underscores", "underscoring",
    "meticulous", "meticulously",
    "beacon",
    "testament",
    "holistic", "holistically",
    "unpack", "unpacking",
    "utilize", "utilizing", "utilized", "utilise", "utilising", "utilised",
    "commendable",
    "noteworthy",
    # 2026-07-07 (operator-flagged): "boring" is an AI tell because AI OVERUSES
    # it, especially the trope of calling plain, dependable engineering "boring
    # but reliable" (say "simple" instead). Flagged by default to catch overuse.
    # It IS legitimate where something is GENUINELY boring in lived narrative (a
    # dull job, school, a stale dance partner): wrap those authentic uses in
    # <!-- iamhoi-skip --> ... <!-- iamhoi-skipend --> so the guard passes them.
    # Full rule: VOICE_PROFILE.md Section 8 "Context-dependent — boring".
    "boring",
    # 2026-07-08 (operator-flagged, emphatic): "ramp" / "ramp up" / "ramp on" is
    # AI filler the operator does not use ("stop using the word ramp ... I dont
    # talk like that ... it's such an AI fucking word"). Say "pick up", "get up to
    # speed", or "learn" instead. \bramp\b also catches "ramp up" and "ramp-up".
    "ramp", "ramping", "ramped",
    # Multi-word AI/CV-speak phrases
    "strategic initiative",
    "drive measurable impact",
    "committed to excellence",
    "dedicated team player",
    "cross-functional collaboration",
)

# Build-time guarantee: KEEP_LIST and BANNED_WORDS never overlap.
_keep_lower = {w.lower() for w in KEEP_LIST}
_banned_lower = {w.lower() for w in BANNED_WORDS}
_overlap = _keep_lower & _banned_lower
if _overlap:
    raise RuntimeError(
        f"voice_rules.py: KEEP_LIST and BANNED_WORDS overlap: {sorted(_overlap)}"
    )

# ---------------------------------------------------------------------------
# Banned phrases — VOICE_PROFILE §8 "BANNED phrases" (case-insensitive substring)
# ---------------------------------------------------------------------------
BANNED_PHRASES: tuple[str, ...] = (
    "It's worth noting that",
    "It is worth noting that",
    "It's important to remember",
    "It is important to remember",
    "Throughout my career, I have",
    "I am excited to explore opportunities",
    "I am writing to express my interest",
    # dotfiles#588: 0 hits in his corpus, his gated consulting copy, autoapply's queued
    # letters and CVs, and every tracked file of the 7 voice repos (2026-12-11).
    "important to note",
    "In an era where",
    "fast-paced world",
    "fast paced world",
)

# ---------------------------------------------------------------------------
# Compiled regex patterns (compiled once at module import)
# ---------------------------------------------------------------------------
# Banned words: single case-insensitive alternation, word-boundary anchored.
# Sorted longest-first so multi-word phrases match before their substrings.
_words_sorted = sorted(BANNED_WORDS, key=len, reverse=True)
BANNED_WORDS_PATTERN: re.Pattern[str] = re.compile(
    r"\b(?:" + "|".join(re.escape(w) for w in _words_sorted) + r")\b",
    re.IGNORECASE,
)

# Banned phrases: single case-insensitive alternation.
BANNED_PHRASES_PATTERN: re.Pattern[str] = re.compile(
    "(?:" + "|".join(re.escape(p) for p in BANNED_PHRASES) + ")",
    re.IGNORECASE,
)

# Bold-first bullet pattern: "- **Word:** description" or "* **Word:** description"
BOLD_BULLET_PATTERN: re.Pattern[str] = re.compile(
    r"^[\s]*[-*]\s+\*\*[^*]+\*\*:\s",
    re.MULTILINE,
)

# Negation framing: "It's not X, it's Y"
NEGATION_PATTERN: re.Pattern[str] = re.compile(
    r"[Ii]t'?s not .{3,30}, it'?s",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Signature motto — "This is the Way" (operator-directed, 2026-07-12)
# ---------------------------------------------------------------------------
# The operator's signature Mandalorian motto. The ONE correct rendering is the
# exact-case, italic *This is the Way* (capital T, capital W). Every other form
# is a violation the guard flags: wrong case ("this is the way", "This is the
# way", "this is the Way"), the "that" variant ("that is the way"), or the right
# words without italics ("This is the Way").
#
# Fires ONLY in motto position — the phrase closing a clause (followed by
# sentence/clause punctuation or end-of-line). Ordinary speech never trips it,
# because it is never the literal 4-word phrase "this/that is the way" AT a
# clause boundary:
#   "the way it overrides"        -> "is the way" + a word, not "this/that is the way"
#   "Here is the way I think"     -> "Here is the way", not "this/that is the way"
#   "the rubric is the way it is" -> "is the way it is", trailing words
#   "this is the way to build X"  -> followed by "to ...", not a clause end
# The explicit this|that prefix + the clause-end lookahead keep the rule from
# false-positiving on natural language (which would otherwise break commits in
# the vendored consumer repos: hoiboy-uk + the voice-guarded private ones —
# see this file's mirrors in drift-manifest.json rather than a count here,
# which #560 grew and would rot again on the next voice-guarded consumer).
MOTTO_CANONICAL: str = "This is the Way"
# group(1)=leading italic marker, group(2)=the phrase (any case), group(3)=trailing
# italic marker; the lookahead requires a clause boundary right after the phrase.
MOTTO_PATTERN: re.Pattern[str] = re.compile(
    r"(?<![A-Za-z0-9])([*_]?)((?:this|that) is the way)([*_]?)(?![A-Za-z0-9])"
    r"(?=\s*(?:[.,!?;:)\]]|$))",
    re.IGNORECASE,
)


def motto_is_correct(open_marker: str, phrase: str, close_marker: str) -> bool:
    """True iff a MOTTO_PATTERN match is the ONE allowed form: the exact-case
    phrase 'This is the Way' wrapped in a matching italic marker (*...* or _..._)."""
    return (
        phrase == MOTTO_CANONICAL
        and open_marker in ("*", "_")
        and open_marker == close_marker
    )

# ---------------------------------------------------------------------------
# Canonical "zero to one (0-to-1)" phrase (operator-directed, 2026-07-13)
# ---------------------------------------------------------------------------
# When Hoi describes taking a product OR a business from nothing to
# production/launch, the ONE correct rendering is the exact string
# `zero to one (0-to-1)` — the spelled words "zero to one" immediately
# followed by "(0-to-1)". Every bare variant is a violation the guard flags:
# "0-to-1" alone, "zero to one" alone, "0 to 1", or "zero-to-one".
# WHY: ATS keyword scanners must hit BOTH the spelled AND the digit form in one
# phrase. The operator repeatedly had it stripped/collapsed by agents and was
# emphatic ("I will not accept any other way of writing it", "everywhere").
#
# SCOPE: this is a COMMERCIAL-COPY check (dotfiles#563) — it runs in CV mode, and
# on the service-page paths listed in check-ai-writing-tells.py
# SERVICE_PAGE_PREFIXES whatever the mode. The blog casual voice (hoiboy-uk +
# the private blog-staging consumer) legitimately uses the bare forms and has
# voice-sacred legacy posts, so a blog post is never scanned for it.
# See scan_file / _check_lines(commercial_copy_rules=...).
#
# The pattern lists the canonical form FIRST so leftmost-first alternation
# consumes the whole `zero to one (0-to-1)` as ONE match (never double-flagging
# the inner "0-to-1"). zero_to_one_is_correct() then accepts only that exact
# string (case-insensitive, so sentence-start capitalisation is allowed).
ZERO_TO_ONE_CANONICAL: str = "zero to one (0-to-1)"
ZERO_TO_ONE_PATTERN: re.Pattern[str] = re.compile(
    r"zero to one \(0-to-1\)"                    # 1. canonical (longest — MUST be first)
    r"|zero[\s-]+to[\s-]+one(?:\s*\(0-to-1\))?"  # 2. spelled variants (with/without paren)
    r"|\b0[\s-]*to[\s-]*1\b",                    # 3. digit variants: 0-to-1, 0 to 1
    re.IGNORECASE,
)


def zero_to_one_is_correct(matched_text: str) -> bool:
    """True iff a ZERO_TO_ONE_PATTERN match is the ONE canonical rendering:
    the spelled words 'zero to one' immediately followed by ' (0-to-1)'.
    Case-insensitive so a sentence-start 'Zero to one (0-to-1)' also passes."""
    return matched_text.lower() == ZERO_TO_ONE_CANONICAL

# ---------------------------------------------------------------------------
# Company clarifier — "Canonical (Ubuntu Linux)" (operator-directed, 2026-07-13)
# ---------------------------------------------------------------------------
# Every mention of the EMPLOYER Canonical in recruiter/client-facing copy must
# read EXACTLY "Canonical (Ubuntu Linux)" — one consistent form. Many readers
# know Ubuntu/Linux, fewer recognise the company name, and "Linux" is itself an
# ATS keyword. Both bare "Canonical" (incl. "Ex-Canonical") AND the shorter
# "Canonical (Ubuntu)" are flagged — the operator chose "(Ubuntu Linux)" for
# consistency + clarity + keyword reach (2026-07-13), matching the established
# LinkedIn Experience entries.
#
# CASE-SENSITIVE on purpose: only the capitalised proper noun "Canonical" (the
# company) is checked. The lowercase adjective "canonical" (canonical phrase /
# canonical source / canonical form) is used heavily across the harness docs and
# must NEVER be flagged — so no re.IGNORECASE here.
#
# SCOPE: COMMERCIAL-COPY, the same gate as the zero-to-one rule — CV mode plus
# the service-page paths (dotfiles#563). Not run on blog posts.
#
# The pattern greedily grabs the " (Ubuntu[ Linux])" suffix when present, so a
# fully-clarified occurrence matches "Canonical (Ubuntu Linux)" (is_correct True)
# while "Canonical (Ubuntu)" and bare "Canonical" match shorter and fail.
# Capture the employer name plus ANY parenthetical that immediately follows it,
# not just the two renderings the rule used to allow - otherwise a clarifier that
# does its job in different words ("Canonical (the company behind Ubuntu)") is
# read as a BARE mention and flagged, which is a false positive on copy that is
# already correct. Operator-directed 2026-08-07 (dotfiles#563 Stage 5):
# "as long as within the bracket it says Ubuntu".
CANONICAL_UBUNTU_PATTERN: re.Pattern[str] = re.compile(
    r"Canonical(?:\s*\([^)]*\))?"
)


def canonical_ubuntu_is_correct(matched_text: str) -> bool:
    """True iff the employer mention carries a parenthetical naming Ubuntu.

    The WHY is reader recognition, not a fixed string: many readers know Ubuntu
    and not the company name, and "Ubuntu" is itself an ATS keyword. Any bracket
    that lands that word does the job, so "Canonical (Ubuntu Linux)",
    "Canonical (Ubuntu)" and "Canonical (the company behind Ubuntu)" all pass.
    A bare "Canonical" with no bracket, or a bracket that never says Ubuntu,
    still fails. Case-sensitivity is handled by the pattern: only the
    capitalised proper noun is matched, so the lowercase adjective "canonical"
    used throughout the harness docs is never touched.
    """
    body = matched_text.partition("(")[2]
    return "Ubuntu" in body

# ---------------------------------------------------------------------------
# Effort signalling — hours-per-day / FTE (operator-directed; dotfiles#563)
# ---------------------------------------------------------------------------
# Selling copy states OUTCOMES, never how many hours they cost to produce. The
# rule was written down long before it was implemented ("No effort signalling.
# NEVER write '12-15 hrs/day' or '2-2.5 yrs FTE' ... Outcomes only." — the
# operator's MASTER_PROFILE), so the guard had no pattern for it and the banned
# form shipped live on a client-facing service page. Found by grep, not by the
# gate — which is why it is a pattern here now rather than prose in a skill.
#
# Unlike the motto / zero-to-one / Canonical rules there is NO correct rendering
# to fall back to, so there is no *_is_correct() companion: every match is a
# violation. Move the figure into private factual context, or cut it.
#
# SCOPE: COMMERCIAL-COPY, the same gate as the two rules above — CV mode plus
# the service-page paths. Blog posts are DELIBERATELY exempt: they are personal
# experience, where "12 to 15 hours a day, every day" is the lived story rather
# than a sales claim, and the corpus uses it freely (operator, 2026-08-05: "in
# blogs is fine, but not when selling service pages").
#
# The hours figure MUST bind directly to a per-day unit. Service pages are dense
# with legitimate day-priced language — "£1,500 per day", "£1,500/extra day",
# "8 hours of my time", "£1,500 / 10 hours", "2.5 hours per harness per month" —
# and a looser "number near day" rule would flag the price list instead of the
# effort claim. Requiring an hours token IMMEDIATELY before the day unit is what
# separates "how hard I worked" from "what it costs".
#
# The number is matched in BOTH digit and spelled form: the operator writes it
# both ways ("12-15 hrs/day", "about six hours a day"), so a digits-only rule
# would read as complete while silently passing half of his vocabulary.
#
# DELIBERATELY NOT COVERED - the compact adjectival form "N-hour day(s)"
# ("12-15 hour days", "fifteen-hour days"). Do not add it back without asking.
# It is genuinely ambiguous: the same surface form carries a grind claim AND a
# day-rate contract defining its own billing unit ("billed days are 7.5-hour
# days"), and no lexical rule separates the two - a plural-only variant was
# tried and still flagged the pricing register. Operator decision (2026-08-07),
# choosing the miss over the nag on his own commercial pages. The consequence is
# accepted and known: "Nine months of 12-15 hour days" pasted onto a service
# page passes silently.
_EFFORT_DIGIT = r"\d[\d.,]*\+?"
_EFFORT_WORD = (
    r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty)"
)
_EFFORT_NUM = rf"(?:{_EFFORT_DIGIT}|{_EFFORT_WORD})"
# "12", "12-15", "12 to 15", "twelve-to-fifteen", "Twelve to fifteen"
_EFFORT_DASH = "\u2013\u2014-"
_EFFORT_RANGE = (
    rf"{_EFFORT_NUM}"
    rf"(?:(?:\s*[{_EFFORT_DASH}]\s*|\s+to\s+|-to-|\s+and\s+){_EFFORT_NUM})?"
)
# Availability is not effort. "the harness runs 24 hours a day" is a claim about
# the PRODUCT being always-on, which is exactly what a service page is for, and
# the operator sells an always-on harness. Excused by operator decision
# (2026-08-07) under the same miss-over-nag preference as the withdrawn compact
# form. Only a bare 24 is excused - "12 to 24 hours a day" still flags, because
# the leftmost match starts at the 12. The excusal does NOT read the subject, so
# a first-person claim at this magnitude is excused too; see the accepted-gap
# note on EFFORT_SIGNALLING_PATTERN below for why that is deliberate.
_EFFORT_ALWAYS_ON = r"(?!(?:24|twenty[-\s]*four)\s*(?:hours?|hrs?|h)\b)"
# A match may not START mid-token, or the engine simply re-matches on the tail
# of an excused number: blocking "twenty-four" at the "twenty" still left
# "four hours a day" matching one character later.
#
# The tail guard is tied to the "four" it exists to block. A blanket
# `(?<!twenty[-\s])` was tried first and was too broad in the other direction -
# it suppressed EVERY spelled number one separator after "twenty", so a real
# claim ("twenty six hours a day") stopped flagging entirely. Python lookbehind
# is fixed-width, so the separator run is enumerated at one and two characters:
# that covers "twenty-four", "twenty four", and the double-space typo. Three or
# more separators between the two words is not prose and is not covered.
_EFFORT_START = (
    r"(?<![\w-])"
    r"(?!(?<=twenty[-\s])four\b)"
    r"(?!(?<=twenty[-\s]{2})four\b)"
)
# "hours a day", "hrs/day", "h per day", "hours daily".
_EFFORT_DAY_UNIT = r"\s*(?:hours?|hrs?|h)\b\s*(?:(?:/\s*|per\s+|an?\s+)day|daily)\b"
#
# THE 24 MAGNITUDE IS THE ONLY AMBIGUOUS ONE, AND IT IS EXCUSED. Every other
# magnitude - 1 to 23, ranges, spelled forms - means the same thing whoever the
# subject is, so the rule decides them without knowing the subject. 24 does not:
# it is simultaneously the natural always-on number ("the harness runs 24 hours
# a day") and a plausible hyperbolic effort claim ("I work 24 hours a day"). The
# two are separated only by the SUBJECT of the sentence, which a regex cannot
# read.
#
# A first-person discriminator was built and measured against a 56-line
# adversarial corpus, and it was DOMINATED: it added 4 false positives - it
# stitched "I worked at a bank whose systems run 24 hours a day" into a hit -
# while still missing 5 of 8 first-person forms ("I clock", "I grind", "I am
# up", "I've been putting in", "I log"). Widening the verb set cannot close that
# without widening the stitching too; both errors come from the same missing
# subject. The blanket excusal is the only shape with ZERO false positives on
# the operator's own copy.
#
# ACCEPTED CONSEQUENCE, operator decision 2026-08-07 under the miss-over-nag
# preference already applied to the withdrawn compact form: a first-person
# 24-hour claim on a service page passes silently. Pinned by
# test_first_person_24_hour_claims_are_the_accepted_gap. Do not "fix" it with a
# verb list - that path was measured and is worse.
EFFORT_SIGNALLING_PATTERN: re.Pattern[str] = re.compile(
    # Explicit day unit: "12 to 15 hours a day", "12-15 hrs/day",
    # "10 hours per day", "16h/day", "14+ hours daily"
    rf"{_EFFORT_START}{_EFFORT_ALWAYS_ON}{_EFFORT_RANGE}{_EFFORT_DAY_UNIT}"
    # "2-2.5 yrs FTE" - the acronym alone is the effort claim.
    r"|\bFTEs?\b",
    re.IGNORECASE,
)

# Bold-first bullet thresholds. CV documents legitimately use bold-first
# bullets in Core Competencies sections; non-CV docs should not.
BOLD_BULLET_THRESHOLD_CV: int = 20
BOLD_BULLET_THRESHOLD_DEFAULT: int = 3

# Frontmatter date: stdlib regex, NOT PyYAML.
# Captures the YYYY-MM-DD prefix for date.fromisoformat() downstream.
# An optional RFC3339 time component (THH:MM:SS, fractional seconds, timezone)
# is allowed and silently ignored: Hugo accepts time-bearing dates natively and
# the site templates only render the calendar date, so authors can include a
# time component when they need to control same-day sort order without it
# leaking into the rendered display. The capture group stays YYYY-MM-DD only
# so the downstream date.fromisoformat() call is unchanged.
FRONTMATTER_DATE_PATTERN: re.Pattern[str] = re.compile(
    r"^date:\s*(\d{4}-\d{2}-\d{2})(?:T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)?\s*$",
    re.MULTILINE,
)

# ---------------------------------------------------------------------------
# Structural AI-tell detectors (dotfiles#517 Phase E)
# ---------------------------------------------------------------------------
# These three detectors target STRUCTURE, not vocabulary. They are tuned
# (thresholds below) so the authentic Hoi corpus (62 raws + 2 near-publish
# blogs + 3 drafts) produces ZERO flags, while an AI-structured sample is
# flagged. The load-bearing rule (dotfiles#517): "over-factual" is NOT
# "no numbers" — Hoi uses numbers as EVIDENCE; only stat-stacking is the tell.
# The fixture gate `sample_invocation_voice_detectors.py` (AC E.5) is the
# regression guard that keeps these tuned. If a detector cannot be tuned to
# 0 authentic-flags it must fall back to prose-only (documented), NOT ship
# false positives.

# --- markup-stripping (shared) ---
# Strip HTML tags, URLs, and markdown link targets BEFORE structural analysis —
# they carry incidental digits/short-lines that are not prose AI tells (the
# false-positive class found in the corpus: Amazon affiliate links, addresses).
HTML_TAG_PATTERN: re.Pattern[str] = re.compile(r"<[^>]+>")
URL_PATTERN: re.Pattern[str] = re.compile(r"https?://\S+|www\.\S+")
MD_LINK_TARGET_PATTERN: re.Pattern[str] = re.compile(r"\]\([^)]*\)")
# Lines that are list/inventory/reference content (not prose) — skipped by the
# paragraph splitter so packing lists / address blocks do not register as
# stat-stacking. Leading list marker OR a "N x item" quantity pattern.
LIST_LINE_PATTERN: re.Pattern[str] = re.compile(r"^\s*(?:[-*+]\s|\d+[.)]\s|\d+\s*x\s)")

# --- NUMERIC_DENSITY / STAT_STACK ---
# A "word" token: alphabetic run (for the density denominator).
WORD_TOKEN_PATTERN: re.Pattern[str] = re.compile(r"\b[A-Za-z][A-Za-z'-]*\b")
# STAT_STACK counts only UNIT-BEARING / hype-flavoured numbers: a figure with a
# %, x, or $ unit ("40%", "10x", "$200", "200-500%", "3x"). Bare integers
# (years, counts, addresses, postcodes) are NOT counted — that is what made the
# first pass false-positive on addresses + packing lists. Multiplier-hype
# ("3x faster, 40% more efficient, 10x ROI, 200% growth") is exactly unit-bearing.
NUMBER_TOKEN_PATTERN: re.Pattern[str] = re.compile(r"\$\d[\d.,]*|\b\d[\d.,]*\s?(?:%|x\b)")
# A paragraph is flagged ONLY if it is substantial prose (>= MIN_WORDS) AND
# carries several hype-numbers (>= MIN_NUMBERS) that are dense (ratio >= RATIO).
# Evidence-numbers in Hoi's narrative are sparse + bare; hype stat-stacks pile
# unit-numbers. Tuned to 0 flags on the 64-file authentic corpus.
# MIN_NUMBERS=5 (raised from 4, #517 Stage 5): a terse first-person trading recap
# ("I put 25% in, made 30%, lost 40%, then recovered 35%") carries 4 unit-numbers
# as AUTHENTIC evidence, not hype — the HARD constraint is over-factual != no-
# numbers. Marketing stat-stacks pile 5+ ("3x faster, 40% more, 10x ROI, 200%
# growth, 50% cheaper"). Requiring 5 keeps the AI signal while not punishing a
# 4-number evidence sentence. Corpus max is 3 unit-numbers, so 0-FP is preserved.
NUMERIC_DENSITY_MIN_WORDS: int = 8
NUMERIC_DENSITY_MIN_NUMBERS: int = 5
NUMERIC_DENSITY_RATIO: float = 0.10

# --- RULE_OF_THREE (abstract-noun triple) ---
# The AI scaffold "X, Y, and Z" where ALL THREE items are GENERIC AI-cliché
# abstract nouns ("presence, curiosity, and clarity"). Hoi DOES write tricolons,
# including domain-abstract ones ("sensitivity, awareness, perception" in dance;
# "radiation, evaporation, respiration" in bushcraft) — so a generic abstract-
# suffix rule over-fires on authentic Hoi. The detector therefore requires all 3
# items to be in a CURATED generic-AI-cliché set that deliberately EXCLUDES the
# domain-grounded abstract words Hoi actually uses. Lower recall, ~0 FPs — the
# JBGE trade the operator approved (build minimal, do not punish authentic).
GENERIC_AI_ABSTRACT: frozenset[str] = frozenset({
    "presence", "curiosity", "clarity", "authenticity",
    "mindfulness", "intentionality", "scalability", "efficiency",
    "connection", "empowerment", "resilience", "gratitude",
    "abundance", "transformation", "innovation", "creativity", "positivity",
    "wellness", "wholeness", "purpose", "serenity", "harmony",
    "engagement", "belonging", "fulfilment",
    "fulfillment", "mindset", "wellbeing",
})
# Build-time guarantee: GENERIC_AI_ABSTRACT never overlaps KEEP_LIST. An operator-
# authentic word (alignment / synergy / synergies live in KEEP_LIST per the
# 2026-04-22 whitelist) must NOT also sit in the AI-cliche set, or RULE_OF_THREE
# would false-positive on Hoi's natural vocab (e.g. "connection, alignment, and
# resilience"). Mirrors the KEEP_LIST/BANNED_WORDS guard above. (#517 Stage 5.)
_generic_lower = {w.lower() for w in GENERIC_AI_ABSTRACT}
_keep_generic_overlap = _keep_lower & _generic_lower
if _keep_generic_overlap:
    raise RuntimeError(
        "voice_rules.py: KEEP_LIST and GENERIC_AI_ABSTRACT overlap: "
        f"{sorted(_keep_generic_overlap)}"
    )
# Matches "word, word, and word" / "word, word and word" (3 single-word items).
RULE_OF_THREE_PATTERN: re.Pattern[str] = re.compile(
    r"\b([A-Za-z][A-Za-z'-]+),\s+([A-Za-z][A-Za-z'-]+),?\s+and\s+([A-Za-z][A-Za-z'-]+)\b"
)
# How many of the 3 items must be in GENERIC_AI_ABSTRACT to flag (all 3 = strict).
RULE_OF_THREE_MIN_ABSTRACT: int = 3

# --- RHYTHM_UNIFORM (smooth uniform sentence run) ---
# Flags a run of K+ CONSECUTIVE sentences all in the AI "smooth band"
# (LOW..HIGH words) with low length variance. Hoi's rhythm is lumpy. Tightened
# after the first pass FP'd on legitimate 6-sentence runs: longer run (8),
# narrower band (18-25), lower variance ceiling (2.0). AI text produces much
# longer, much flatter runs than authentic Hoi ever does.
SENTENCE_SPLIT_PATTERN: re.Pattern[str] = re.compile(r"(?<=[.!?])\s+")
RHYTHM_UNIFORM_RUN: int = 8           # consecutive sentences
RHYTHM_UNIFORM_LOW: int = 18          # words (inclusive band lower bound)
RHYTHM_UNIFORM_HIGH: int = 25         # words (inclusive band upper bound)
RHYTHM_UNIFORM_MAX_STDEV: float = 2.0  # population stdev of the run's lengths


# ---------------------------------------------------------------------------
# Finding dataclass — used by all checkers
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Finding:
    file: str
    line: int
    type: str
    detail: str


__all__ = [
    "HOIBOY_CUTOFF_DATE", "cutoff_exempt", "is_new_to_git",
    "MARKER_OPEN_HTML", "MARKER_CLOSE_HTML", "MARKER_EXEMPT_HTML",
    "MARKER_SKIP_OPEN_HTML", "MARKER_SKIP_CLOSE_HTML",
    "MARKER_OPEN_HASH", "MARKER_CLOSE_HASH", "MARKER_EXEMPT_HASH",
    "MARKER_SKIP_OPEN_HASH", "MARKER_SKIP_CLOSE_HASH",
    "EM_DASH", "SMART_QUOTE_CHARS", "UNICODE_ARROW_CHARS",
    "KEEP_LIST", "BANNED_WORDS", "BANNED_PHRASES",
    "BANNED_WORDS_PATTERN", "BANNED_PHRASES_PATTERN",
    "BOLD_BULLET_PATTERN", "NEGATION_PATTERN", "FRONTMATTER_DATE_PATTERN",
    "MOTTO_CANONICAL", "MOTTO_PATTERN", "motto_is_correct",
    # Commercial-copy rules — CV mode + service-page paths (see
    # check-ai-writing-tells.py SERVICE_PAGE_PREFIXES). The first two were
    # omitted when they landed; listed here so __all__ describes the real
    # public surface rather than a stale subset of it.
    "ZERO_TO_ONE_CANONICAL", "ZERO_TO_ONE_PATTERN", "zero_to_one_is_correct",
    "CANONICAL_UBUNTU_PATTERN", "canonical_ubuntu_is_correct",
    "EFFORT_SIGNALLING_PATTERN",
    "BOLD_BULLET_THRESHOLD_CV", "BOLD_BULLET_THRESHOLD_DEFAULT",
    # Structural AI-tell detectors (dotfiles#517 Phase E)
    "HTML_TAG_PATTERN", "URL_PATTERN", "MD_LINK_TARGET_PATTERN", "LIST_LINE_PATTERN",
    "NUMBER_TOKEN_PATTERN", "WORD_TOKEN_PATTERN",
    "NUMERIC_DENSITY_MIN_WORDS", "NUMERIC_DENSITY_MIN_NUMBERS", "NUMERIC_DENSITY_RATIO",
    "GENERIC_AI_ABSTRACT",
    "RULE_OF_THREE_PATTERN", "RULE_OF_THREE_MIN_ABSTRACT",
    "SENTENCE_SPLIT_PATTERN", "RHYTHM_UNIFORM_RUN",
    "RHYTHM_UNIFORM_LOW", "RHYTHM_UNIFORM_HIGH", "RHYTHM_UNIFORM_MAX_STDEV",
    "Finding",
]
