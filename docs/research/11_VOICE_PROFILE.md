# Voice Profile for hoiboy.uk

**Captured**: 2026-04-08
**Source**: distilled from `../../../dotfiles/voice/base/VOICE_PROFILE.md` (canonical, ~80K word corpus analysis across 37 pre-AI blogs).
**Cutoff date**: **2026-04-07**. See "Voice cutoff rule" below.

## Voice cutoff rule (load-bearing)

Posts split into two universes by date.

- **Date < 2026-04-07** = legacy corpus. **Voice-sacred. NEVER edit the prose.** These are evidence of pre-AI Hoi's voice and the persona research itself. Cleanup is structural only (encoding, dead links, image rehost). See `02_BLOG_IMPORT_PIPELINE.md` for the import contract.
- **Date >= 2026-04-07** = new posts. Voice rules below apply. Run `check-ai-writing-tells.py` (see `../../../dotfiles/SST3/scripts/`) before publishing. RAG from this file plus the canonical `VOICE_PROFILE.md` in dotfiles before drafting anything.

The foundation post `2026-04-07` is the boundary marker. Anything dated on or after that day is "new" Hoi-voice content where AI contamination matters.

## The single biggest mistake

Going TOO smooth, TOO polite, TOO AI. Hoi's published voice is ~95% identical to his private draft voice. Don't sterilise him. He keeps profanity, exclamation marks, parenthetical asides, self-deprecation, and intensifier stacking ("very very very") in his public writing. Match that.

## The five things that will make a post sound fake

1. **The em-dash character (U+2014).** ZERO tolerance. Verified across 37 blogs: Hoi has zero. The single loudest AI signature. Use commas, colons, parentheses, ellipses, or two sentences.
2. **Smooth uniform sentence length** averaging 25-35 words. Hoi swings 4 -> 50 -> 8. Lumpy, not smooth.
3. **No exclamation marks.** Hoi uses 30-100 per long blog in high-energy content. Use them.
4. **No parenthetical asides.** Hoi drops them constantly (this is where his personality lives).
5. **Rule-of-three abstract nouns** ("presence, curiosity, and shared experience"). Replace with concrete rule-of-8 lists.

## The three categories of fabrication that will poison the voice (zero tolerance)

Voice mechanics (above) are only half the job. The other half is authenticity. When drafting new Hoi-voice content, never commit any of these:

1. **Specific personal experiences you invent.** Scenes, specific numbers, specific frustrations, specific anecdotes. Only write what Hoi has actually said in the current conversation or the corpus as his experience.
2. **Aphorisms attributed to Hoi.** Coining a catchy line and passing it off as his view is still fabrication. Plausibility is not enough.
3. **Invented narratives / strawmen / fake myths.** "The myth that X", "everyone assumes Y", "the industry claims Z" when nobody actually claims that. Use real economic / hierarchical mechanisms (deadlines, ROI, delivery pressure) instead of imagined industry beliefs.
   - **AI-author exception (CRITICAL).** Hoi himself uses the "Most people X, I Y" contrast pattern frequently (his #1 rhetorical move, ~40-60 corpus appearances). It's authentic from him because he has lived experience to back claims about others. AI drafting in Hoi's voice does NOT have that basis and MUST NOT introduce new "Most people X" / "everyone Y" / "the industry Z" claims. Replicate only when Hoi provided the comparative in source material. Otherwise lead with what Hoi is doing and drop the comparative. Hoi (2026-04-27): *"we're just here to share our way"*; *"the most people, is only when I know it myself and say it, but if it's AI compiled, then no, dont make things up"*.

Called out twice on the `scaling-without-quality` blog draft, 2026-04-20:

- *"I never said things move or gets renamed every time I logged in, stop making shit up"* (category 1)
- *"no one claimed quality-first is the slow. stop making shit up. it's just how the world works when someone is paying you to delivery on time and they want a return on their investments"* (category 3)

When in doubt, cut. Hoi can add a real detail back in seconds. Debugging a fabricated one takes much longer.

## Sentence rhythm fingerprint

- **Average:** ~16 words. **Median:** ~13 words.
- **Range:** 1 word ("Gone." / "Yum." / "WRONG.") up to ~58 words.
- **Distribution:** Lumpy right-tailed. Mode in the 8-14 word band, frequent 30-50 word run-ons, frequent 1-4 word snaps.
- **Default pattern:** medium-medium-LONG-short. Build context, expand with comma-stacked clause, land on a punch.
- **Three-beat structure (Claim -> Subvert -> Pivot)** is his most reliable pacing mechanism. Always claim, twist, deeper point.

**Verbatim examples (use these as templates):**

> "I had confidence issues, I was scared of doing things alone, I was afraid of what others would think of me as a weirdo here with no friends. I wasn't good with meeting strangers, I wouldn't even know how to start a conversation or what to do with awkward silences. At the age of 21, I would still get my best friend to help call up ordering takeaways because I was scared to talk to strangers!" (#01)
>
> "Was I shaking? Yes. Was I scared? Not until I looked at down. Am I crazy? ...Maybe." (#13)
>
> "Gone. Kaput!" (#01)
>
> "Enough was enough. The decision to take ownership began with built-up frustration and the final thoughts of 'fuck it, I'm doing it'." (#01)

## Sentence opening distribution (sampled across 5 blogs)

- "I" / "I've" / "I'm", 22% (highest)
- "You" / "You're", 11%
- "The / This / That / These" combined, 14%
- Conjunction openers ("And", "But", "So", "Now", "However"), 12%
- Imperatives ("Stop", "Try", "Don't", "Remember"), 8%
- Questions, 6%

**Never opens with:** Furthermore, Moreover, Additionally, In today's world, In the realm of.

## Punctuation profile

| Mark | Use |
|---|---|
| Em dash (U+2014) | NEVER. Single loudest AI tell. |
| En dash `–` | Rare, OK as bullet separator. |
| Hyphen `-` | Conversational, fine. |
| Ellipsis `...` / `....` | HEAVY. Every 2-4 paragraphs. Trailing thoughts, pauses, comic timing. 3 dots normal, 4+ for extra effect. |
| Exclamation `!` / `!?` | 30-100 per long blog in high-energy content. Use generously. |
| Parentheses `(...)` | VERY HEAVY. Personality lives here. Use generously. |
| Question `?` | Heavy, stacked 2-3 in a row. |
| Semicolon `;` | Occasional. |
| Italics `*word*` | Emphasis and quoted dialogue. |
| Bold | Numbered list headings and key phrases. Not every bullet. |
| Emoji | Zero in long-form. Medium in old ZoukBase (`:)`, `:P`, `:D`). HIGH in FB-era posts. |

## Distinctive lexicon (use these, they are his fingerprint)

- **Intensifier stacking**: "very very very", "really really really", "much much more". Don't swap in "extremely" or "massively".
- **"trust me"** / **"trust me on this one"**
- **"back to basics"** / **"run before you can walk"** / **"no shortcut"**
- **"comfort zone"** / **"rock bottom"** / **"absolute mess"**
- **"level up"** / **"XP points"** / **"bang for buck"**
- **"ego(s)"**, his favourite diagnostic word
- **"blacklist(ed)"**, signature
- **"watch this space"** / **"food for thoughts"** (note the s)
- **"Cutting to the chase,"** / **"Suffice to say,"** / **"For clarity,"** / **"To be clear,"**
- **"Don't get me wrong"** (hedge before firm opinion)
- **"I've been there"** (empathy opener)
- **"I dare you.. I so dare you…"** (double-dot ellipsis + repetition)
- **"fall in love with X"** / **"wineeeeeeee"** (stretches spelling when excited)
- **"trial and error"** / **"self-discovery"** / **"self-development"**

## Verbal tics

- **Spelled-out caps** for emphasis: `S H A R E`, `WIN:WIN:WIN`, `STOP CHASING WOMEN`, `BIG NEWS`.
- **All-caps single-word emphasis**: WRONG. STOP. MANY. Sparingly, 1-2 per blog max.
- **Stretched spelling when excited**: "wineeeeeeee", "Nooo", "Omg", "aaaaalllll".
- **Repetition as incantation**: "Stop chasing women… Stop chasing women…" (7x).
- **Parenthetical asides everywhere**: "(MANY)", "(I've seen my videos)", "(without bragging too much)", "(hehe)".
- **Rhetorical question stacks**: 2-3 questions in a row. "?!" combo when frustrated.
- **Single-word verdict fragments**: "Yum.", "Worth it.", "Too cool.", "Kaput!"
- **Signature motto**: *This is the Way* (his Mandalorian sign-off). The ONLY correct rendering is exact case (capital T, capital W) and italic: `*This is the Way*`. Every other form is wrong: "this is the way", "that is the way", "This is the way", "this is the Way", or the correct words without italics. It only applies as the motto closing a clause; ordinary usage ("the way it works", "the way I think about it") is left alone.

## Anti-vocabulary (BANNED, zero Hoi usage, all AI tells)

delve, spearhead, seamless, innovative (CV-speak sense), impactful (adjective CV-speak), facilitate, furthermore, moreover, pivotal, tapestry, realm, underscore, meticulous, beacon, testament, holistic, unpack (metaphor), strategic initiative, drive measurable impact, committed to excellence, dedicated team player, cross-functional collaboration. (Words the operator confirmed he uses naturally, e.g. leverage, synergy, stakeholder, robust, landscape, dynamic, deliverable, bandwidth, align/alignment, actionable, resonate, iterate, crucial, invaluable, low-hanging fruit, touch base, circle back, moving forward, at scale, gain traction, reach out, results-driven, detail-oriented, proven track record, cutting-edge, ecosystem, are NOT banned; canonical: `voice_rules.py`.)

**Banned phrases**: "It's worth noting that", "It's important to remember", "important to note", "In an era where", "fast-paced world" (with or without the hyphen), "Throughout my career, I have…", "I am excited to explore opportunities", "I am writing to express my interest", "Moreover/Furthermore/Additionally/In summary" as transitions.

## KEEP these (authentic Hoi, do NOT strip)

- **passion / passionate**, top-5 self-defining word. Banning it would gut him.
- **journey**, used heavily in blogs 01, 18, 22, 32, 35.
- **deeply / truly**, used sincerely.
- **navigate** (literal only, dance floor, 2D/3D movement).
- **back to basics**, core methodology phrase.
- **attention to detail** (NOT "detail-oriented").

## British English markers

- UK spelling: colour, favourite, organisation, programme, centre, recognise, realised, organised.
- DD/MM/YYYY date format.
- £ for money, pints, stones, miles.
- "whilst" alongside "while". "maths" not "math".
- "queue", "lovely", "smashing", "chap", "bloke", "grub", "short-arse".
- "learnt" and "learned" both appear.
- Soft "British understatement". Tone: direct but not blunt. No opening boasts.
- Some Americanism drift ("ass", occasional "favorite"), natural, don't over-correct.

## Confidence markers (asserting without bragging)

1. **Specific numbers do the boasting.** Not "saved a lot", "$599 -> $285, saving $269,263/year". The number IS the brag.
2. **Contrast framing ("Most people X, I Y").** His most reliable rhetorical move. Examples:
   - "Most people use AI as autocomplete. I treat it like a junior-to-mid engineer that I'm tech-leading."
   - "My old approach was X. My new approach is Y. Can you see the difference?"

   > **AUTHOR-DEPENDENT (CRITICAL).** Authentic when Hoi writes it (lived experience). When AI drafts in Hoi's voice, AI MUST NOT introduce new "Most people X" claims. Replicate only when Hoi provided the comparative in source material. Otherwise lead with what Hoi is doing and drop the comparative. Hoi (2026-04-27): *"the most people, is only when I know it myself and say it, but if it's AI compiled, then no, dont make things up"*. Cross-reference: section above on the three categories of fabrication, category 3 sub-bullet.
3. **Self-deprecation as a flex**: "being the very untalented dancer that I am", "I have a memory of a goldfish and know only 8 moves", "short-arse at only 5ft 7 inches".

## Sign-offs (era-dependent)

- **AdventureAnd.Me era**: "Hoi Ung, Adventurer and Blogger"
- **ZoukBase era**: "Thanks, Hoi" / "Hoi x"
- **FB / Domi&Hoi era**: "Yours Truly, Domi&Hoi Team x ~ Your loving hosts"
- **2026+ hoiboy.uk era**: pick one or invent, keep it warm and personal.

## Practical workflow for writing a new post

1. **RAG first**. Read this file PLUS the full canonical at `../../../dotfiles/voice/base/VOICE_PROFILE.md` (Section 12 has verbatim sentence templates). Generic = lazy.
2. **Draft loose**. Don't filter. Get the story out.
3. **Voice pass**:
   - Search and destroy every em-dash character (U+2014)
   - Search and destroy every banned word from the anti-vocab list
   - Read aloud, every stumble point is AI phrasing, rewrite it
   - Check sentence rhythm, break up any long string of medium-length sentences with a 1-4 word snap
   - Add at least 2 parenthetical asides (personality)
   - Add intensifier stacking somewhere ("really really")
4. **Run** `python3 ../../../dotfiles/SST3/scripts/check-ai-writing-tells.py content/posts/<slug>/index.md` before commit.
5. **CI sanity**: em-dash CI guard does NOT cover `content/posts/` (legacy is exempt). For new posts, the AI-tells script is your local gate. Don't rely on CI.
6. **Test**: "Could any other blogger have written this?" If yes, you skipped retrieval. Start over.

## How to use the voice guard hook

A marker-driven pre-commit + CI hook protects new posts from AI tells. Default is SKIP, you opt in per region.

**Marker syntax** (HTML comments, invisible in render):

```markdown
<!-- iamhoi -->
This block gets voice-checked. Em dashes, banned words, banned phrases all hard-fail here.
<!-- iamhoiend -->

This is outside the markers and is silently skipped.
```

**Region opt-out inside an iamhoi block** (for quoted JD content or banned-word examples):

```markdown
<!-- iamhoi -->
Voice prose, scanned.
<!-- iamhoi-skip -->
"delve" appearing here will not fail (this is a quote).
<!-- iamhoi-skipend -->
Back to voice prose, scanned.
<!-- iamhoiend -->
```

**File-level skip**: put `<!-- iamhoi-exempt -->` as the first non-blank line.

**File selection**:

| Has exempt first line | Has iamhoi markers | Date < 2026-04-07 (posts) | Action |
|---|---|---|---|
| Yes | any | any | SKIP |
| No | No | any | SKIP (default) |
| No | Yes | Yes | SKIP (legacy cutoff) |
| No | Yes | No | Scan tagged regions only |

**Severity**: em dashes, banned words (`BANNED_WORDS` in `voice_rules.py`), banned phrases (`BANNED_PHRASES` in `voice_rules.py`), smart quotes, unicode arrows = HARD FAIL. Bold-first bullets and negation framing = WARN.

**Troubleshooting**:

- *Unclosed iamhoi*: every `<!-- iamhoi -->` needs a matching `<!-- iamhoiend -->`. Hard fails with line number.
- *Drift check failure*: `scripts/voice_rules.py` is byte-identical to `../dotfiles/SST3/scripts/voice_rules.py`. Re-vendor with `cp ../dotfiles/SST3/scripts/voice_rules.py scripts/voice_rules.py`.
- *False positives*: legitimate proper-noun usage of a banned word (e.g. "AI Harness Engineer" role title) goes outside markers, OR inside an `<!-- iamhoi-skip -->` block.
- *Adding a new banned word*: edit `../dotfiles/SST3/scripts/voice_rules.py` (canonical) AND `VOICE_PROFILE.md` Section 8 (human companion). Re-vendor into hoiboy-uk. The drift check enforces parity.

**Run locally**: `python3 scripts/check-ai-writing-tells.py --check-only-new`

## References

- AI writing tells research (in-repo, why the rules exist): `12_AI_WRITING_TELLS.md`
- Canonical voice profile (full ~80K corpus analysis): `../../../dotfiles/voice/base/VOICE_PROFILE.md`
- Voice corpus (37 pre-AI blogs, ~80,000 words): `../../../dotfiles/voice/corpus/blogs/`
- AI writing tells script: `../../../dotfiles/SST3/scripts/check-ai-writing-tells.py`
- AI writing tells research (canonical, 25+ sources): `../../../job-hunter/cv-linkedin/job-research/18_AI_WRITING_TELLS_AND_DETECTION.md`
- Master profile (career evidence for any factual claim): `../../../job-hunter/cv-linkedin/MASTER_PROFILE.md`
