#!/usr/bin/env python3
"""
hoiboy-uk voice guard tests (5 focused cases).
Run: pytest scripts/test_voice_guard.py -q
Issue: hoiung/hoiboy-uk#3
"""

from __future__ import annotations

import importlib.util
import sys
from datetime import date
from pathlib import Path

import pytest

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import voice_rules as vr  # noqa: E402

_spec = importlib.util.spec_from_file_location("cvt", HERE / "check-ai-writing-tells.py")
cvt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cvt)


# Self-healing test samples. Pulled dynamically from the live lists so
# tests do not drift when BANNED_WORDS or KEEP_LIST are amended. Filtered
# to simple single-word entries (no hyphens, no spaces) so test strings
# can be built without regex-escape or phrase-match edge cases.
_SIMPLE_BANNED = [w for w in vr.BANNED_WORDS if "-" not in w and " " not in w]
_SIMPLE_KEEP = [w for w in vr.KEEP_LIST if "-" not in w and " " not in w]

# Hard fail if the lists ever run out of simple samples — the tests below
# need at least 2 banned samples and 1 keep sample.
assert len(_SIMPLE_BANNED) >= 2, (
    f"BANNED_WORDS needs ≥2 single-word entries for tests, found {len(_SIMPLE_BANNED)}"
)
assert len(_SIMPLE_KEEP) >= 1, (
    f"KEEP_LIST needs ≥1 single-word entry for tests, found {len(_SIMPLE_KEEP)}"
)

BANNED_SAMPLE = _SIMPLE_BANNED[0]
BANNED_SAMPLE_2 = _SIMPLE_BANNED[1]
KEEP_SAMPLE = _SIMPLE_KEEP[0]


# 1. extract_voice_regions hard fails (state machine, vendored)
class TestRegions:
    def test_happy_path(self):
        r = cvt.extract_voice_regions(
            "<!-- iamhoi -->\nA\n<!-- iamhoi-skip -->\ndelve\n<!-- iamhoi-skipend -->\nB\n<!-- iamhoiend -->"
        )
        assert r == [(2, "A"), (6, "B")]

    def test_unclosed(self):
        with pytest.raises(ValueError, match="unclosed"):
            cvt.extract_voice_regions("<!-- iamhoi -->\nfoo")

    def test_late_exempt(self):
        with pytest.raises(ValueError, match="first non-blank"):
            cvt.extract_voice_regions("hello\n<!-- iamhoi-exempt -->")

    def test_exempt_after_frontmatter_accepted(self):
        # #33 AC 6.7 — iamhoi-exempt as the first non-blank BODY line (after a
        # YAML frontmatter block) is valid; the leading --- block is skipped,
        # consistent with check-iamhoi-wrapping.py's strip_frontmatter.
        r = cvt.extract_voice_regions(
            "---\ntitle: Privacy\ndate: 2026-05-09\n---\n\n"
            "<!-- iamhoi-exempt -->\n\nI wrote this prose.\n"
        )
        assert r == []

    def test_exempt_not_first_body_line_still_fails(self):
        with pytest.raises(ValueError, match="first non-blank"):
            cvt.extract_voice_regions(
                "---\ntitle: X\n---\n\nIntro prose.\n<!-- iamhoi-exempt -->\n"
            )

    def test_backtick_html_mention_does_not_flip_syntax_mode(self):
        # #33 AC 4.3 — a hash-marked file that merely mentions the HTML marker
        # token in backticks (as the voice/tones/*.md specs do) must NOT trip
        # the mixed-syntax hard fail. Marker presence is standalone-line only.
        r = cvt.extract_voice_regions(
            "# iamhoi\nI built this myself.\n# iamhoiend\n"
            "Docs mention the `<!-- iamhoi -->` token.\n"
        )
        assert r == [(2, "I built this myself.")]


# 2. Frontmatter date parser
class TestParseDate:
    def test_valid(self, tmp_path):
        f = tmp_path / "post.md"
        f.write_text("---\ntitle: foo\ndate: 2026-04-08\n---\nbody\n", encoding="utf-8")
        assert cvt.parse_post_date(f) == date(2026, 4, 8)

    def test_no_frontmatter_returns_none(self, tmp_path):
        f = tmp_path / "x.md"
        f.write_text("just body\n", encoding="utf-8")
        assert cvt.parse_post_date(f) is None

    def test_unterminated_frontmatter_hard_fail(self, tmp_path):
        f = tmp_path / "x.md"
        f.write_text("---\ntitle: x\ndate: 2026-04-08\n", encoding="utf-8")
        with pytest.raises(ValueError, match="unterminated"):
            cvt.parse_post_date(f)

    def test_malformed_date_hard_fail(self, tmp_path):
        f = tmp_path / "x.md"
        f.write_text("---\ndate: 2026/04/08\n---\n", encoding="utf-8")
        with pytest.raises(ValueError, match="malformed"):
            cvt.parse_post_date(f)


# 3. Cutoff filter — legacy posts skipped
class TestCutoffFilter:
    def test_legacy_post_skipped(self, tmp_path):
        legacy = tmp_path / "old.md"
        legacy.write_text(
            "---\ndate: 2014-06-01\n---\nbody\n", encoding="utf-8"
        )
        d = cvt.parse_post_date(legacy)
        assert d == date(2014, 6, 1)
        assert d < vr.HOIBOY_CUTOFF_DATE

    def test_new_post_kept(self, tmp_path):
        new = tmp_path / "new.md"
        new.write_text(
            "---\ndate: 2026-05-01\n---\nbody\n", encoding="utf-8"
        )
        d = cvt.parse_post_date(new)
        assert d >= vr.HOIBOY_CUTOFF_DATE


# 4. Banned word boundary parity with canonical
class TestParityWithCanonical:
    def test_banned_sample_matches_with_word_boundary(self):
        # Exact banned word matches.
        assert vr.BANNED_WORDS_PATTERN.search(BANNED_SAMPLE)
        # Same banned word with letters appended does NOT match — `\b` boundary.
        # Suffix "xxyy" chosen because it cannot form any other banned word.
        assert not vr.BANNED_WORDS_PATTERN.search(f"{BANNED_SAMPLE}xxyy")

    def test_keep_sample_not_matched(self):
        # KEEP_LIST words must never be matched by the BANNED_WORDS regex.
        # This is the lens-facing half of the overlap invariant (see
        # test_no_banned_keep_overlap for the set-theoretic half).
        assert not vr.BANNED_WORDS_PATTERN.search(KEEP_SAMPLE)

    def test_no_banned_keep_overlap(self):
        # Explicit pytest of the overlap invariant that voice_rules.py
        # enforces at import time. Duplicating it here makes the invariant
        # a discoverable, named test rather than a module-load crash that
        # readers might not know exists. Future regressions fail here with
        # a readable diagnostic instead of a cryptic import error.
        banned = {w.lower() for w in vr.BANNED_WORDS}
        keep = {w.lower() for w in vr.KEEP_LIST}
        overlap = banned & keep
        assert not overlap, (
            f"BANNED_WORDS and KEEP_LIST overlap on: {sorted(overlap)}. "
            "A word cannot be both banned and whitelisted."
        )

    def test_cutoff_constant(self):
        assert vr.HOIBOY_CUTOFF_DATE == date(2026, 4, 7)

    # dotfiles#588: one hit case per phrase added to BANNED_PHRASES, scanned
    # inside markers the way a draft is (synthetic text).
    @pytest.mark.parametrize("line", [
        "It is important to note that the new release ships on Friday.",
        "In an era where every shop sells online, the old ways fade.",
        "Teams struggle to keep up in a fast-paced world of releases.",
        "Teams struggle to keep up in a fast paced world of releases.",
    ])
    def test_new_banned_phrase_flags(self, tmp_path, line):
        assert vr.BANNED_PHRASES_PATTERN.search(line)
        f = tmp_path / "draft.md"
        f.write_text(f"<!-- iamhoi -->\n{line}\n<!-- iamhoiend -->\n", encoding="utf-8")
        assert [x.type for x in cvt.scan_file(f, tmp_path, mode="blog")] == ["AI_PHRASE"]


# 5. Decision matrix - default skip
class TestDecisionMatrix:
    def test_default_skip(self, tmp_path):
        f = tmp_path / "anything.md"
        # Two live banned-word samples. Default behaviour without iamhoi
        # markers is SKIP, so scan_file returns an empty list even when
        # the content is full of banned words.
        f.write_text(
            f"{BANNED_SAMPLE} and {BANNED_SAMPLE_2} everywhere\n",
            encoding="utf-8",
        )
        assert cvt.scan_file(f, tmp_path, mode="blog") == []

    def test_marker_scans_only_tagged(self, tmp_path):
        f = tmp_path / "x.md"
        # Content structure: outside-markers → inside-markers → outside-markers.
        # Only the region between <!-- iamhoi --> and <!-- iamhoiend --> should
        # be scanned, so only BANNED_SAMPLE_2 (inside) triggers a finding.
        f.write_text(
            f"{BANNED_SAMPLE} outside\n"
            "<!-- iamhoi -->\n"
            f"{BANNED_SAMPLE_2} inside\n"
            "<!-- iamhoiend -->\n"
            f"{BANNED_SAMPLE} after\n",
            encoding="utf-8",
        )
        findings = cvt.scan_file(f, tmp_path, mode="blog")
        assert len(findings) == 1
        assert BANNED_SAMPLE_2 in findings[0].detail


# 6. Structural AI-tell detectors (dotfiles#517 Phase E) — each test is
#    NON-VACUOUS: it asserts BOTH a positive (flags a synthetic AI fixture) AND
#    a negative (passes an authentic Hoi-voice sample). Samples are inline so the
#    test is hermetic and ports byte-identical to the hoiboy-uk vendored mirror.
class TestStructuralDetectors:
    # --- authentic Hoi negatives (real-voice excerpts; must NOT flag) ---
    HOI_EVIDENCE_NUMBERS = (
        "I think I blew 30% of my account high during this period as I didn't "
        "use paper money and rather feel the pain of using real money. Then I "
        "blew nearly 80% of my account by now lol. It was bad."
    )
    HOI_CONCRETE_TRIPLE = (
        "20 years of it. Lots of pain, lots of learning, blood and sweat. "
        "We fight, we grind, we do what it takes to get things done."
    )
    HOI_LUMPY_RHYTHM = (
        "It was bad. I recall after 2 hours of constantly scalping my brain has "
        "burned out and I am dead. This obviously clear to me that scalping isn't "
        "my thing, but I gave it a shot to learn what I can from it as that was "
        "the goal. KISS. Keep it simple stupid."
    )

    # --- synthetic AI fixtures (must flag) ---
    AI_STAT_STACK = (
        "Our platform delivers 3x faster results with 40% more efficiency and "
        "10x ROI plus 200% growth, a 50% cost reduction and 5x throughput "
        "across the board."
    )
    AI_RULE_OF_THREE = (
        "We bring presence, curiosity, and clarity to every single engagement."
    )
    AI_RHYTHM = " ".join([
        "The system processes the incoming requests through a carefully designed pipeline that validates each input before passing it along.",
        "Every component communicates with the next through a well defined interface that keeps the overall architecture clean and modular.",
        "The orchestration layer coordinates the various services and ensures that each task completes successfully before the next begins.",
        "When an error occurs the framework captures the relevant context and reports it clearly so engineers can respond quickly here.",
        "The monitoring subsystem collects metrics continuously and surfaces them through dashboards that the operations team reviews each day.",
        "Each deployment goes through an automated sequence of checks that verify correctness before the change reaches the production system.",
        "The configuration management approach keeps every parameter in a central place so that nothing is hardcoded inside the application.",
        "This disciplined structure allows the whole platform to scale gracefully while remaining reliable robust and simple to maintain here.",
    ])

    def test_numeric_density_flags_ai_passes_hoi(self):
        assert cvt._check_numeric_density(self.AI_STAT_STACK, "ai"), \
            "stat-stacking AI sample MUST flag STAT_STACK"
        assert cvt._check_numeric_density(self.HOI_EVIDENCE_NUMBERS, "hoi") == [], \
            "Hoi evidence-numbers (sparse, narrative) must NOT flag"

    def test_rule_of_three_flags_ai_passes_hoi(self):
        assert cvt._check_rule_of_three(self.AI_RULE_OF_THREE, "ai"), \
            "generic abstract-noun triple MUST flag RULE_OF_THREE"
        assert cvt._check_rule_of_three(self.HOI_CONCRETE_TRIPLE, "hoi") == [], \
            "Hoi's concrete tricolon must NOT flag"

    def test_rhythm_uniform_flags_ai_passes_hoi(self):
        assert cvt._check_rhythm_uniform(self.AI_RHYTHM, "ai"), \
            "8 uniform AI sentences MUST flag RHYTHM_UNIFORM"
        assert cvt._check_rhythm_uniform(self.HOI_LUMPY_RHYTHM, "hoi") == [], \
            "Hoi's lumpy short+long rhythm must NOT flag"

    def test_rhythm_uniform_reports_line(self):
        # dotfiles#588 AC 4.1: the finding names the line of the run's first
        # sentence and its first words, so the run can be found and rewritten.
        # Lines 1-4: a heading, a blank, a short lumpy line, a blank; the uniform
        # run starts on line 5, one sentence per line (a wrapped draft).
        text = "# A heading\n\nShort one. Then done.\n\n" + "\n".join(
            s + "." for s in self.AI_RHYTHM.split(". ")
        ).replace("..", ".")
        findings = cvt._check_rhythm_uniform(text, "draft.md")
        assert len(findings) == 1, f"one uniform run, one finding; got {findings}"
        assert findings[0].line == 5, f"run starts on line 5; got {findings[0].line}"
        assert 'run starts: "The system processes the incoming requests' in findings[0].detail

    def test_run_structural_checks_aggregates_all_three(self):
        combined = "\n\n".join([self.AI_STAT_STACK, self.AI_RULE_OF_THREE, self.AI_RHYTHM])
        types = {f.type for f in cvt.run_structural_checks(combined, "ai")}
        assert types == {"STAT_STACK", "RULE_OF_THREE", "RHYTHM_UNIFORM"}, \
            f"aggregator must fire all three detectors; got {types}"


# 7. Signature motto — *This is the Way* (operator-directed, 2026-07-12)
class TestMotto:
    def _classify(self, line):
        return [
            vr.motto_is_correct(m.group(1), m.group(2), m.group(3))
            for m in vr.MOTTO_PATTERN.finditer(line)
        ]

    @pytest.mark.parametrize("line", [
        "that is the way.",
        "this is the way.",
        "This is the way.",
        "this is the Way.",
        "This is the Way.",          # correct words, but no italics
        "and that is the way...",
        "The learning never stops, that is the way.",
    ])
    def test_wrong_forms_flag(self, line):
        cls = self._classify(line)
        assert cls and all(ok is False for ok in cls), \
            f"wrong motto form must flag: {line!r} -> {cls}"

    @pytest.mark.parametrize("line", [
        "*This is the Way*.",
        "stops, *This is the Way*.",
        "goal, *This is the Way*...",
        "_This is the Way_.",
    ])
    def test_correct_form_passes(self, line):
        cls = self._classify(line)
        assert cls and all(ok is True for ok in cls), \
            f"correct motto form must pass: {line!r} -> {cls}"

    @pytest.mark.parametrize("line", [
        "What makes it worse is the way it overrides.",
        "Here is the way I think about it.",
        "That is why the rubric is the way it is.",
        "this is the way to build a harness properly",
        "wayward thistles everywhere",
        "the way we do it",
    ])
    def test_ordinary_usage_never_matches(self, line):
        assert self._classify(line) == [], \
            f"ordinary 'the way' usage must NOT match: {line!r}"

    def test_scan_flags_wrong_only_inside_markers(self, tmp_path):
        f = tmp_path / "motto.md"
        f.write_text(
            "that is the way outside.\n"          # outside markers -> ignored
            "<!-- iamhoi -->\n"
            "The learning never stops, *This is the Way*.\n"  # correct -> pass
            "But that is the way.\n"                          # wrong -> flag
            "And this is the way to build a harness.\n"       # ordinary -> ignore
            "<!-- iamhoiend -->\n",
            encoding="utf-8",
        )
        findings = cvt.scan_file(f, tmp_path, mode="blog")
        motto = [x for x in findings if x.type == "MOTTO_FORMAT"]
        assert len(motto) == 1, f"exactly one wrong motto inside markers; got {motto}"
        assert "that is the way" in motto[0].detail


# ---------------------------------------------------------------------------
# 8. Canonical career phrase — "zero to one (0-to-1)" (operator-directed 2026-07-13)
# Commercial copy only. The `blog` assertions below are BLOG POSTS, which must
# never flag (casual voice + voice-sacred posts use the bare forms freely); since
# dotfiles#563 a service page in blog mode DOES flag - see TestServicePageScoping.
class TestZeroToOne:
    def _classify(self, line):
        return [
            vr.zero_to_one_is_correct(m.group(0))
            for m in vr.ZERO_TO_ONE_PATTERN.finditer(line)
        ]

    @pytest.mark.parametrize("line", [
        "I took the product 0-to-1.",
        "gone from zero to one on my own",
        "built it from 0 to 1 last year",
        "a zero-to-one build",
        "products 0-to-1, owning the bar",
    ])
    def test_wrong_forms_flag(self, line):
        cls = self._classify(line)
        assert cls and all(ok is False for ok in cls), \
            f"bare form must flag: {line!r} -> {cls}"

    @pytest.mark.parametrize("line", [
        "I took four businesses from zero to one (0-to-1).",
        "building products zero to one (0-to-1), owning the outcome",
        "Zero to one (0-to-1) is the work I love.",   # sentence-start cap OK
    ])
    def test_correct_form_passes(self, line):
        cls = self._classify(line)
        assert cls and all(ok is True for ok in cls), \
            f"canonical form must pass: {line!r} -> {cls}"

    @pytest.mark.parametrize("line", [
        "real capital on it, so the evals are not for show",
        "I have handed over to a fair few people",
        "nothing to see here",
    ])
    def test_ordinary_usage_never_matches(self, line):
        assert self._classify(line) == [], \
            f"ordinary text must NOT match: {line!r}"

    def test_cv_mode_flags_but_blog_mode_ignores(self, tmp_path):
        f = tmp_path / "cv_block.md"
        f.write_text(
            "<!-- iamhoi -->\n"
            "I took the product 0-to-1 and it runs today.\n"   # bare -> flag in cv ONLY
            "<!-- iamhoiend -->\n",
            encoding="utf-8",
        )
        cv = [x for x in cvt.scan_file(f, tmp_path, mode="cv")
              if x.type == "ZERO_TO_ONE_FORMAT"]
        blog = [x for x in cvt.scan_file(f, tmp_path, mode="blog")
                if x.type == "ZERO_TO_ONE_FORMAT"]
        assert len(cv) == 1, f"cv mode must flag the bare form; got {cv}"
        assert blog == [], f"blog mode must NEVER flag zero-to-one; got {blog}"

    def test_canonical_form_passes_scan_in_cv_mode(self, tmp_path):
        f = tmp_path / "cv_ok.md"
        f.write_text(
            "<!-- iamhoi -->\n"
            "I took four businesses from zero to one (0-to-1).\n"
            "<!-- iamhoiend -->\n",
            encoding="utf-8",
        )
        z = [x for x in cvt.scan_file(f, tmp_path, mode="cv")
             if x.type == "ZERO_TO_ONE_FORMAT"]
        assert z == [], f"canonical form must pass cv-mode scan; got {z}"


# ---------------------------------------------------------------------------
# 9. Employer clarifier — "Canonical (Ubuntu)" (operator-directed 2026-07-13)
# Commercial copy only; case-sensitive (the lowercase adjective "canonical" is
# untouched). The `blog` assertions below are BLOG POSTS; since dotfiles#563 a
# service page in blog mode DOES flag - see TestServicePageScoping.
class TestCanonicalUbuntu:
    def _classify(self, line):
        return [
            vr.canonical_ubuntu_is_correct(m.group(0))
            for m in vr.CANONICAL_UBUNTU_PATTERN.finditer(line)
        ]

    # A mention with NO bracket, or a bracket that never lands the word the rule
    # exists to land, still flags.
    @pytest.mark.parametrize("line", [
        "8 years at Canonical delivering infrastructure",
        "Ex-Canonical.",
        "I left Canonical in November 2024",
        "8 years at Canonical (the company) delivering infrastructure",
        "Ex-Canonical (my old employer).",
    ])
    def test_unclarified_forms_flag(self, line):
        cls = self._classify(line)
        assert cls and all(ok is False for ok in cls), \
            f"'Canonical' with no Ubuntu clarifier must flag: {line!r} -> {cls}"

    # Any bracket naming Ubuntu satisfies the rule — the WHY is reader
    # recognition, not a fixed string. Operator-directed 2026-08-07: "as long as
    # within the bracket it says Ubuntu". The third case is live copy at
    # hoiboy-uk work-with-hoi/index.md:28, which the old exact-string rule
    # flagged as a false positive.
    @pytest.mark.parametrize("line", [
        "8 years at Canonical (Ubuntu Linux) delivering infrastructure",
        "Ex-Canonical (Ubuntu Linux).",
        "Data Centre Engineer, Canonical (Ubuntu Linux)",
        "8 years at Canonical (Ubuntu) delivering infrastructure",
        "Ex-Canonical (Ubuntu).",
        "8 years at Canonical (the company behind Ubuntu), where I spent my days",
    ])
    def test_any_ubuntu_bearing_clarifier_passes(self, line):
        cls = self._classify(line)
        assert cls and all(ok is True for ok in cls), \
            f"a bracket naming Ubuntu must pass: {line!r} -> {cls}"

    # The lowercase adjective is used constantly in the harness docs and must
    # never be touched, bracket or no bracket.
    @pytest.mark.parametrize("line", [
        "the canonical source of truth",
        "a canonical (lowercase) phrase",
        "edit the canonical then propagate",
    ])
    def test_lowercase_adjective_never_matches(self, line):
        assert self._classify(line) == [], \
            f"lowercase 'canonical' must never match: {line!r}"

    @pytest.mark.parametrize("line", [
        "the canonical source of truth",
        "use the canonical form of the phrase",
        "MASTER is the canonical fact store",
    ])
    def test_lowercase_adjective_never_matches(self, line):
        assert self._classify(line) == [], \
            f"lowercase adjective 'canonical' must NOT match: {line!r}"

    def test_cv_mode_flags_but_blog_mode_ignores(self, tmp_path):
        f = tmp_path / "cv_block.md"
        f.write_text(
            "<!-- iamhoi -->\n"
            "8 years at Canonical, translating tech for stakeholders.\n"
            "<!-- iamhoiend -->\n",
            encoding="utf-8",
        )
        cv = [x for x in cvt.scan_file(f, tmp_path, mode="cv")
              if x.type == "CANONICAL_UBUNTU"]
        blog = [x for x in cvt.scan_file(f, tmp_path, mode="blog")
                if x.type == "CANONICAL_UBUNTU"]
        assert len(cv) == 1, f"cv mode must flag bare Canonical; got {cv}"
        assert blog == [], f"blog mode must NEVER flag Canonical; got {blog}"


# ---------------------------------------------------------------------------
# 10. Effort signalling — hours/day + FTE (operator-directed 2026-08-05, #563)
# Commercial copy states outcomes, not hours. Service pages STRICT, blog posts
# exempt (they are personal experience, and the corpus uses the form freely).
class TestEffortSignalling:
    # Every one of these is a real form from the operator's own corpus or the
    # MASTER_PROFILE rule text — not invented samples.
    @pytest.mark.parametrize("line", [
        "I have been at it 12 to 15 hours a day every day for the last year.",
        "AI-Augmented Development (1 year, 12-15 hrs/day)",
        "a year of intensive (12-15 hrs/day) AI-augmented development",
        "Total intensive phase: ~9 months, 12-15 hours/day.",
        "9 months of intensive building at 12-15 hours a day, 7 days a week",
        "10 to 12 hours a day, every day, just trying to understand the market",
        "working 12 hours per day",
        "roughly 2-2.5 yrs FTE of work",
    ])
    def test_effort_forms_flag(self, line):
        assert vr.EFFORT_SIGNALLING_PATTERN.findall(line), \
            f"effort signalling must match: {line!r}"

    # Other renderings of the SAME rate claim, all on the explicit-day-unit
    # branch. The spelled number is corpus-backed ("about six hours a day"), so
    # a digits-only rule would pass half the operator's vocabulary.
    @pytest.mark.parametrize("line", [
        "16h/day",
        "grinding 14+ hours daily",
        "Teenagers are online about six hours a day.",
        "12-15 hours/day",
    ])
    def test_other_rate_renderings_flag(self, line):
        assert vr.EFFORT_SIGNALLING_PATTERN.findall(line), \
            f"same-class effort form must match: {line!r}"

    # The service pages price work BY THE DAY and BY THE HOUR. A looser
    # "number near day" rule would flag the price list instead of the effort
    # claim, so these live pricing lines are the false-positive guard.
    @pytest.mark.parametrize("line", [
        "Pricing starts at £1,500 per day + VAT for the company audit (typically 1 to 3 days).",
        "£3,000 + VAT for 2 days fixed; overflow at £1,500/extra day, hard-capped at 4 days",
        "free, capped at 8 hours of my time across the first month post-workshop",
        "Tier 2 hourly pack: £1,500 / 10 hours + VAT.",
        "Effort cap (my side, internal): up to 2.5 hours per harness per month",
        "£1,000 per day, billed by the half day",
        "Typically 1 day for 5 to 10 employees, 2 to 3 days for 10 to 50 employees",
        "Monthly Maintenance Package from £200/mo per harness",
        "I worked 8 hours. A day later it shipped.",
        "and 24-hour stints building a trading system",
        "a 3-hour workshop, run on site",
    ])
    def test_pricing_language_never_matches(self, line):
        assert vr.EFFORT_SIGNALLING_PATTERN.findall(line) == [], \
            f"day-priced / hour-priced copy must NOT match: {line!r}"

    # The compact adjectival form "N-hour day(s)" is DELIBERATELY not matched.
    #
    # It was implemented, then withdrawn: the same surface form carries a grind
    # claim ("Nine months of 12-15 hour days") AND a day-rate contract defining
    # its own billing unit ("billed days are 7.5-hour days"), and no lexical
    # rule separates them — a plural-only variant was tried and still flagged
    # the pricing register. Operator decision (2026-08-07) took the miss over
    # the nag on his own commercial pages.
    #
    # This test exists so the decision is enforced rather than remembered: the
    # first four lines are real published corpus text, so a future agent that
    # "helpfully" re-adds the branch turns this suite red instead of quietly
    # reversing a call that was made deliberately.
    @pytest.mark.parametrize("line", [
        # real corpus — accepted misses
        "Nine months of 12-15 hour days, 8 orchestrator chats, and 24-hour stints",
        "Three years of AI. Nine months of 15-hour days.",
        "Nine months of twelve-to-fifteen-hour days, one harness later.",
        "even doing fifteen-hour days I cannot keep up",
        # the commercial register the withdrawal protects
        "billed days are 7.5-hour days",
        "we work 8-hour days",
        "a billed day is a 7.5-hour day",
        # live corpus, content/posts/ai-burnout-is-no-joke/index.md:55 — a
        # yardstick, not a claim about grind
        "The experience I gained in this one year alone, if counting a normal "
        "8 hour day, is equivalent to 3 to 4 years of working life.",
    ])
    def test_compact_hour_day_form_is_deliberately_not_matched(self, line):
        assert vr.EFFORT_SIGNALLING_PATTERN.findall(line) == [], \
            f"compact N-hour day(s) form is withdrawn by operator decision; " \
            f"must NOT match: {line!r}"

    # Availability is not effort. The operator sells an always-on harness, so
    # "runs 24 hours a day" is a claim about the PRODUCT, which is what a
    # service page is for. Excused by operator decision (2026-08-07), same
    # miss-over-nag preference as the withdrawn compact form.
    @pytest.mark.parametrize("line", [
        "the harness runs 24 hours a day",
        "the agent works 24h/day so you do not have to",
        "monitoring 24 hrs/day",
        "available twenty-four hours a day",
        "available twenty four hours a day",   # engine must not re-match on "four"
        "available twenty  four hours a day",  # ...nor on a double-space typo
        "runs 24 hours per day",
        "support 24 hours daily",
    ])
    def test_always_on_availability_is_excused(self, line):
        assert vr.EFFORT_SIGNALLING_PATTERN.findall(line) == [], \
            f"24-hour availability claim must NOT match: {line!r}"

    # ...but only a BARE 24 is excused. A range that merely ends at 24 is still
    # an effort claim, and the leftmost match starts at the lower bound.
    def test_range_ending_at_24_still_flags(self):
        assert vr.EFFORT_SIGNALLING_PATTERN.findall(
            "anywhere from 12 to 24 hours a day"
        ), "a range ending at 24 is still an effort claim"

    # The tail guard exists to stop the engine re-matching on the "four" of an
    # excused "twenty-four". It must not suppress any OTHER spelled number that
    # happens to follow "twenty" - a blanket lookbehind did exactly that and
    # silently killed the whole spelled-number branch one separator after
    # "twenty" (Ralph round 5 Tier 2).
    @pytest.mark.parametrize("line,expected", [
        ("logs show twenty six hours a day", "six hours a day"),
        ("about twenty eight hours a day", "eight hours a day"),
        ("twenty-six hours a day", "twenty-six hours a day"),
        ("twenty hours a day", "twenty hours a day"),
    ])
    def test_only_the_four_of_twenty_four_is_suppressed(self, line, expected):
        assert vr.EFFORT_SIGNALLING_PATTERN.findall(line) == [expected], \
            f"tail guard must block only 'four' after 'twenty': {line!r}"

    # THE ACCEPTED GAP. The excusal is blanket because 24 is the only magnitude
    # whose meaning depends on the SUBJECT, which a regex cannot read. A
    # first-person discriminator was built and measured against a 56-line
    # adversarial corpus and was DOMINATED - it added 4 false positives on real
    # bio prose while still missing 5 of these 8 forms. Operator decision
    # (2026-08-07), miss over nag. Do not "fix" this with a verb list.
    @pytest.mark.parametrize("line", [
        "I work 24 hours a day for my clients",
        "I worked 24 hours a day on that build",
        "we spend 24 hours a day keeping it green",
        "I clock 24 hours a day on this business.",
        "I grind 24 hours a day some weeks.",
        "I am up 24 hours a day chasing this.",
        "I've been putting in 24 hours a day lately.",
        "I log 24 hours a day on calls.",
    ])
    def test_first_person_24_hour_claims_are_the_accepted_gap(self, line):
        assert vr.EFFORT_SIGNALLING_PATTERN.findall(line) == [], \
            f"accepted gap - first-person 24h passes by decision: {line!r}"

    # The flip side of that decision, and the reason it was taken: real bio and
    # case-study prose puts a third-party system's 24-hour claim after a
    # first-person clause. Any subject-guessing variant flags these.
    @pytest.mark.parametrize("line", [
        "I worked at a bank whose trading systems run 24 hours a day.",
        "I worked with a SaaS team whose alerting runs 24 hours a day.",
        "we work 24 hours a day so you do not have to",
    ])
    def test_third_party_24_hour_claims_stay_quiet(self, line):
        assert vr.EFFORT_SIGNALLING_PATTERN.findall(line) == [], \
            f"availability claim after a first-person clause: {line!r}"

    # Ordinary "I work" copy is dense on the service pages and must stay quiet
    # whatever the excusal does.
    @pytest.mark.parametrize("line", [
        "I work alongside them as an extension",
        "I work best on full autonomy",
        "Who I work best with",
        "I work the other way",
        "the 1 to 3 or more days I spend inside your business",
    ])
    def test_ordinary_first_person_copy_stays_quiet(self, line):
        assert vr.EFFORT_SIGNALLING_PATTERN.findall(line) == [], \
            f"ordinary first-person copy must not match: {line!r}"



# ---------------------------------------------------------------------------
# 11. Commercial-copy path scoping (#563). The mode picks WHICH lines are
# scanned; the path decides HOW STRICTLY. A service page inside a blog-mode
# repo is selling copy and must be judged as such.
#
# The prose in SHIPPED_EFFORT_LINE is the exact line that reached a live
# service page and was never flagged, in any mode — the defect this closes.
SHIPPED_EFFORT_LINE = (
    "I have been at it 12 to 15 hours a day every day for the last year, "
    "on top of two years of \"normal\" daily use before that."
)
SERVICE_PAGE_REL = "content/hire-hoi/ai-consultancy/claude-code-harness-architect/index.md"
BLOG_POST_REL = "content/posts/ai-burnout-is-no-joke/index.md"


def _write_marked(root, relpath, body):
    p = root / relpath
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        f"<!-- iamhoi -->\n{body}\n<!-- iamhoiend -->\n", encoding="utf-8"
    )
    return p


class TestServicePageScoping:
    def test_service_page_flags_effort_in_blog_mode(self, tmp_path):
        """The shipped defect: blog mode, service-page path -> FLAGGED."""
        f = _write_marked(tmp_path, SERVICE_PAGE_REL, SHIPPED_EFFORT_LINE)
        hits = [x for x in cvt.scan_file(f, tmp_path, mode="blog")
                if x.type == "EFFORT_SIGNALLING"]
        assert len(hits) == 1, f"service page must flag effort signalling; got {hits}"
        assert "12 to 15 hours a day" in hits[0].detail

    def test_blog_post_ignores_effort_in_blog_mode(self, tmp_path):
        """Same prose, content/posts/ path -> NOT flagged. Personal experience
        is legitimate; this is the half of the rule that must stay lenient."""
        f = _write_marked(tmp_path, BLOG_POST_REL, SHIPPED_EFFORT_LINE)
        hits = [x for x in cvt.scan_file(f, tmp_path, mode="blog")
                if x.type == "EFFORT_SIGNALLING"]
        assert hits == [], f"blog posts must NEVER flag effort signalling; got {hits}"

    def test_cv_mode_still_flags_effort(self, tmp_path):
        """CV mode keeps the rule whatever the path (MASTER_PROFILE: never on
        CV / LinkedIn / cover letter)."""
        f = _write_marked(tmp_path, "cv_block.md", SHIPPED_EFFORT_LINE)
        hits = [x for x in cvt.scan_file(f, tmp_path, mode="cv")
                if x.type == "EFFORT_SIGNALLING"]
        assert len(hits) == 1, f"cv mode must flag effort signalling; got {hits}"

    def test_service_page_inherits_the_other_commercial_rules(self, tmp_path):
        """#563 re-scoped the WHOLE commercial-copy block, not just the new
        rule: zero-to-one and the Canonical clarifier now fire on service pages
        too. Asserting only the new rule would leave that half unproven."""
        f = _write_marked(
            tmp_path, SERVICE_PAGE_REL,
            "I took the product 0-to-1 during 8 years at Canonical.",
        )
        types = {x.type for x in cvt.scan_file(f, tmp_path, mode="blog")}
        assert "ZERO_TO_ONE_FORMAT" in types, types
        assert "CANONICAL_UBUNTU" in types, types

    def test_blog_post_still_exempt_from_the_other_commercial_rules(self, tmp_path):
        """The mirror of the test above — the leniency survives for posts."""
        f = _write_marked(
            tmp_path, BLOG_POST_REL,
            "I took the product 0-to-1 during 8 years at Canonical.",
        )
        types = {x.type for x in cvt.scan_file(f, tmp_path, mode="blog")}
        assert "ZERO_TO_ONE_FORMAT" not in types, types
        assert "CANONICAL_UBUNTU" not in types, types

    def test_banned_words_unaffected_by_path(self, tmp_path):
        """Scoping changed the COMMERCIAL rules only. The always-on checks must
        still fire on a blog post, or the re-scoping quietly widened the exempt
        set from three rules to the whole guard."""
        f = _write_marked(tmp_path, BLOG_POST_REL, f"This is a {BANNED_SAMPLE} sentence.")
        types = {x.type for x in cvt.scan_file(f, tmp_path, mode="blog")}
        assert "AI_WORD" in types, types

    def test_is_service_page_outside_repo_root_is_false(self, tmp_path):
        """Same convention as is_exempt: an unrelatable path is not a match,
        not a crash."""
        assert cvt.is_service_page(Path("/elsewhere/content/hire-hoi/x.md"), tmp_path) is False

    def test_service_page_prefixes_are_directory_anchored(self):
        """Every prefix ends in "/" so it cannot half-match a sibling directory
        (`content/hire-hoi-archive/` must not inherit the strict rules)."""
        for p in cvt.SERVICE_PAGE_PREFIXES:
            assert p.endswith("/"), f"prefix must be directory-anchored: {p!r}"


class TestScannableCollection:
    """The collector reaches TEMPLATE files, not markdown alone.

    Operator copy first moved into a Hugo partial when a consent label had to be
    rendered on every page. A markdown-only collector reported "No files to scan"
    and exited 0 whether that label was clean or full of tells, so the widening
    below is what makes the guard able to fail on template copy at all.
    """

    def test_html_and_markdown_are_both_scanned_suffixes(self):
        assert ".md" in cvt.SCAN_SUFFIXES
        assert ".html" in cvt.SCAN_SUFFIXES

    def test_collect_scannable_reaches_a_template_and_ignores_other_files(self, tmp_path):
        layouts = tmp_path / "layouts" / "_partials"
        layouts.mkdir(parents=True)
        partial = layouts / "subscribe-form.html"
        partial.write_text("<div></div>\n", encoding="utf-8")
        note = tmp_path / "layouts" / "notes.md"
        note.write_text("a note\n", encoding="utf-8")
        style = tmp_path / "layouts" / "main.css"
        style.write_text("a{}\n", encoding="utf-8")

        found = cvt.collect_scannable(tmp_path / "layouts")

        assert partial in found, "a template under the scan root must be collected"
        assert note in found, "markdown collection must not regress"
        assert style not in found, "only the declared suffixes are collected"
        assert found == sorted(found), "collection order must be deterministic"

    def test_a_template_is_skipped_by_default_and_scanned_inside_markers(self, tmp_path):
        # Default SKIP: an ordinary template collects and then scans nothing,
        # which is why widening the collector cannot flood the guard with noise.
        plain = tmp_path / "plain.html"
        plain.write_text(
            '<div class="wrap"><p>Ordinary template copy.</p></div>\n', encoding="utf-8"
        )
        assert cvt.scan_file(plain, tmp_path, mode="blog") == []

        # ...and the marker region IS read, so the label is genuinely guarded.
        tagged = tmp_path / "tagged.html"
        tagged.write_text(
            "<!-- iamhoi -->\n"
            f"<label for=\"x\">A {BANNED_SAMPLE} label for readers.</label>\n"
            "<!-- iamhoiend -->\n",
            encoding="utf-8",
        )
        findings = cvt.scan_file(tagged, tmp_path, mode="blog")
        assert findings, (
            "a banned word inside iamhoi markers in a TEMPLATE must flag; without "
            "the .html collection branch this file is never even opened"
        )


_wc_spec = importlib.util.spec_from_file_location("cwc", HERE / "check_wordcount.py")
cwc = importlib.util.module_from_spec(_wc_spec)
_wc_spec.loader.exec_module(cwc)

_iw_spec = importlib.util.spec_from_file_location("ciw", HERE / "check-iamhoi-wrapping.py")
ciw = importlib.util.module_from_spec(_iw_spec)
_iw_spec.loader.exec_module(ciw)

_FM = "---\ntitle: t\ndate: 2026-05-01\n---\n"


def _words(doc: str) -> int:
    return len(cwc._WORD_RE.findall(cwc.strip_markup(doc)))


class TestFencedCodeStripping:
    """The fence regex must not eat prose (fail-OPEN on a word-count ceiling).

    The old pattern had no line anchor, so it paired ANY two backtick runs.
    Same class the sibling _HTML_COMMENT_RE was already fixed for; the
    correctly-anchored _FRONTMATTER_RE next to it was the asymmetry tell.
    """

    def test_stray_fence_in_prose_does_not_eat_words(self):
        prose = " ".join(f"word{i}" for i in range(400))
        doc = (_FM + "To open a code block you type ``` at the start.\n\n"
               + prose + "\n\n```py\nx = 1\n```\n")
        assert _words(doc) >= 400, (
            "a stray ``` mentioned in prose shifted the pairing and deleted "
            "real prose; the post measures shorter than it is"
        )

    def test_ordinary_code_block_still_stripped(self):
        doc = _FM + "alpha beta gamma\n\n```py\nzzz_code_one zzz_code_two\n```\n"
        assert _words(doc) == 3

    def test_two_blocks_both_stripped(self):
        doc = _FM + "alpha beta\n\n```py\ncodeA\n```\n\ngamma\n\n```js\ncodeB\n```\n"
        assert _words(doc) == 3

    def test_tilde_fences_stripped(self):
        doc = _FM + "alpha beta\n\n~~~py\ncodeA codeB codeC\n~~~\n"
        assert _words(doc) == 2

    def test_unterminated_fence_counts_as_prose(self):
        """Fail-CLOSED: over-counting is the safe direction for a ceiling."""
        doc = _FM + "alpha\n\n```py\nleftover words here\n"
        assert _words(doc) >= 4

    def test_inline_code_not_treated_as_a_fence(self):
        assert _words(_FM + "alpha `inline` beta\n") == 2


class TestIamhoiDefaultScope:
    """The CI step calls itself the 'CI mirror of pre-commit hook'.

    Its default scope was `content/posts` while pre-commit selects a wider
    set, so `content/hire-hoi/**/*.md` was examined by no CI step and a green
    run asserted a property of pages nothing had opened.
    """

    def _tree(self, tmp_path):
        scripts = tmp_path / "scripts"
        scripts.mkdir()
        for rel in ("content/posts/p/index.md", "content/hire-hoi/h/index.md",
                    "content/legal/l/index.md", "content/skills/_index.md"):
            f = tmp_path / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(_FM + "body\n", encoding="utf-8")
        return tmp_path

    def test_default_scope_reaches_beyond_posts(self, tmp_path, monkeypatch):
        root = self._tree(tmp_path)
        monkeypatch.setattr(ciw, "__file__", str(root / "scripts" / "x.py"))
        found = {p.relative_to(root).as_posix() for p in ciw.gather_files([], True)}
        assert "content/hire-hoi/h/index.md" in found, (
            "hire-hoi is covered by pre-commit and must be covered by the CI mirror"
        )
        assert "content/posts/p/index.md" in found
        assert "content/skills/_index.md" in found

    def test_explicit_paths_still_honoured(self, tmp_path, monkeypatch):
        root = self._tree(tmp_path)
        monkeypatch.setattr(ciw, "__file__", str(root / "scripts" / "x.py"))
        found = ciw.gather_files([str(root / "content" / "legal")], True)
        assert [p.name for p in found] == ["index.md"]
