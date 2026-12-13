# SST3 Solo Workflow

## 5-Stage Solo Workflow Model

**Your Role**: Orchestrate research/review via subagent swarms; implement directly. See `../dotfiles/SST3/workflow/WORKFLOW.md` for full 5-stage workflow.

**Default: PLANNING MODE** — execute only when user says "work on #X" / "implement this". No file changes, no commits in planning mode. When unclear, ask.

**Required reading**:
1. `../dotfiles/SST3/standards/STANDARDS.md` (every session)
2. `../dotfiles/SST3/standards/ANTI-PATTERNS.md` (every session — the documented failure modes you must not repeat)
3. `{repository-name}/CLAUDE.md` (every session - replace with repo root)

**Critical behavioural rules** (full detail in STANDARDS.md + ANTI-PATTERNS.md):
- **GREP BEFORE WRITING/CODING**: before creating ANY new file, rule, memory, helper, hook, harness, function, class, component, workflow, process, design, or piece of logic — grep relevant directories with multiple synonyms. Update existing in place if found. New files only after grep confirms nothing exists. (AP #10)
- **Subagents** (AP #14): Use subagents for big, independent pieces of work and brief each one precisely; do work you can finish in a handful of tool calls yourself. A second pass from a different angle than the first stays. The main agent checks every finding against source before acting, and records how each claim was proved.
- **AP #9 Single-Source Edits**: every edit to a multi-research artefact must integrate ALL relevant sources in the same pass. Never apply one in isolation.
- **AP #11 Stopping vs Applying**: when an audit surfaces a documented violation, RUN the full process (false-positive sweep then apply). Don't stop to ask permission for fixes the standards already mandate. Don't apply without the sweep.
- **AP #12 No Observability**: every component needs structured logs, metrics, and audit trails AT WRITE TIME. Not after the first incident.
- **AP #13 "Proceed" ≠ "Bypass Process"**: when the user says okay / proceed / yes / go ahead, that means **proceed using the full standard process** — not skip the sweeps, gates, Ralph reviews, or guardrails. User authorisation never bypasses workflow.
- **AP #17 Keep Going Until Done** (STANDARDS.md "Keep Going Until Done"): do NOT stop mid-work to ask permission, wait for user confirmation, or "check in". Phase checkpoints post a comment to the Issue and CONTINUE. Stop ONLY for: (a) the context floor (**Handover at** below), (b) an irreversible destructive action needing user consent (force-push, `rm -rf`, `DROP TABLE`, branch deletion, overwrites of uncommitted work), (c) genuinely stuck after investigation, (d) task complete.
- **AP #16 Monitor, Don't Fire-and-Forget** (STANDARDS.md "Monitor, Don't Fire-and-Forget"): every script / command / subprocess / test / deployment / commit / push you launch must be verified end-to-end; "Started" is not "done". A `run_in_background` command notifies you when it exits: read its output then. Use Monitor only to wait for a condition while it runs.
- **AP #18 Sample Invocation Validates Workflow** (`../dotfiles/SST3/standards/stage-4/ap18-workflow-tier.md`): for a change to a multi-step pipeline, orchestration, CLI wiring or cross-module argument passing, run the real entry point on a small real input (the repo's recipe: `../dotfiles/SST3/reference/ap18-workflow-tier-reference.md`) BEFORE closing.
- **Rendered pages are pictured and read** (canonical: STANDARDS.md "Three-Tier Testing Framework" Run procedure step 3): a change a person sees rendered is not done until every touched page is pictured at each declared viewport, a moving page also by its film sheets and reduced-motion still (`shoot.py --film`), and each picture Read; the `sst3-page-review` hook enforces it.
- **Test only what the change touches** (operator rule 2026-11-15; canonical: STANDARDS.md "Which tests get built, and which get run"): at every gate run and wait on only the tests that cover the files the change touches. Before a test run or push of over 5 minutes, say what will run, how long, and how much of it covers the change.
- **Other live sessions** (operator rule 2026-12-13; canonical: STANDARDS.md "Other live sessions"): when your work touches another live session's work, or you add or update a general tool or harness it can use, tell that session (`SendMessage`) the same turn, and answer what it sends.
- **Per-Stage Feedback Capture** (canonical: STANDARDS.md §Per-Stage Feedback Capture). Write `dotfiles/SST3-metrics/leader-feedback/feedback-<repo>-<issue>.md` `## Stage N` block at each `/Leader` stage close. For a NEW file, copy the write-time template `dotfiles/SST3/templates/leader-feedback-template.md`; never hand-roll the structure.

**STOP if**: No GitHub Issue exists. Create Issue using `../dotfiles/SST3/templates/issue-template.md`.

### Solo Workflow Overview

**Context**: read the injected `SST3 CONTEXT GAUGE` line
**Content Budget**: `/Leader` stages load per-stage subsets via `load-stage-rules.sh`
**Handover at**: ~50% remaining — on long/multi-phase work the agent writes the handover and stops with `Needs you: /compact`, then continues after the compact; never operate below 50% remaining (near-completion exemption: ~2-3 turns from done at ~51% → finish; STANDARDS.md "Keep Going Until Done").
**Issue Header**: `## Solo Assignment (SST3 Automated)`
**Branch**: `solo/issue-{number}-{description}` (commit per file, no PR)
**Merge**: Direct merge to main after Ralph Review passes (BEFORE user review - protects work)

### Execution Guardrails (Built-in)

Pre-start read (CLAUDE.md + STANDARDS.md + Issue) → phase checkpoints (post and continue; handover per **Handover at** above) → post-compact re-read → verification loop until clean → user-review-checklist.md.

### Branch Safety (CRITICAL — DO NOT VIOLATE)

**Worktree-per-agent is the canonical Stage-4 isolation model (dotfiles#488 Fix-A).** A git clone has exactly one working dir, one HEAD, one index — so a second concurrent agent's `git checkout -b` moves the first agent's HEAD and muddles its implementation. Before any code edit, a Stage-4 implementing agent MUST **work in a worktree**: call the `EnterWorktree` tool (named `solo/issue-{N}-{desc}`) to get an isolated worktree on its own solo branch, instead of a bare `git checkout -b solo/...` in the shared clone. This instruction lives HERE (CLAUDE.md / memory) because the `EnterWorktree` tool only activates when "worktree" is explicitly directed by the user **or in CLAUDE.md / memory** — a slash-command-only instruction would leave the tool inert. `.claude/commands/Leader.md` Stage-4 step 2.5 and `.claude/commands/SST3-solo.md` "Before Starting Work" reference this anchor. **Worktree dep setup (dotfiles#516 AC 4.2):** immediately after EnterWorktree, run `bash "$HOME/DevProjects/dotfiles/scripts/setup-worktree-deps.sh"` to symlink `.venv` / `node_modules` from the parent clone (a uv repo gets its own `.venv`) and copy a gitignored `.env` (else first-commit hooks fail), and use paths inside the worktree for all file ops (absolute for Edit/Write) — canonical-clone absolute paths silently no-op when CWD is in the worktree.

- **NEVER switch branches** (`git checkout main`, `git checkout -b`, `git switch`), since a switch moves the HEAD your work sits on — this remains the in-worktree invariant: it is correct *inside* an isolated worktree (commit + push to that worktree's solo branch only).
- **Always commit and push to the CURRENT worktree's solo branch** — it gets merged later via the recursion-safe remote fast-forward procedure (NEVER a shared-tree `git checkout main`, which moves the HEAD of every agent sharing that clone — see Leader.md Gate 2 / AC 1.3).
- If you need something from main, **ask the user** — do NOT switch yourself.
- The only branch creation is the `EnterWorktree` solo branch at the START of work; `ExitWorktree action:keep` until the push is confirmed landed, then `action:remove`.
- **Runtime backstop (dotfiles#490)**: a Claude Code PreToolUse hook — canonical `claude/hooks/sst3-branch-guard.sh`, installed user-scope by `scripts/install.sh`, wired in `claude/settings.json` `hooks.PreToolUse` — deterministically intercepts a Bash branch *switch-to-existing / non-`solo/*` create* **before it executes**, so this rule is enforced, not prose-only (STANDARDS.md:30 "not honor system"). It blocks (exit 2, overrides `permissions.allow`) in a repository under `~/DevProjects` or a worktree of one and allows a throwaway one elsewhere; reversible: remove the `hooks` block or set `disableAllHooks`. Tests: `claude/hooks/tests/test_branch_guard.sh`.

### Command Interface

- `/start` — list repos, prompt selection, load CLAUDE.md, WAIT for task.
- `/SST3-solo` — load STANDARDS.md + repo CLAUDE.md, prompt for task, execute with guardrails.
- `/handover` — pre-compact: write a structured AI-to-AI handover to `~/handover/handover_<slug>_<date>.md` + point `~/handover/current-task-<repo>.txt` at it, so post-compact resume loses no context (detail: `../dotfiles/.claude/commands/handover.md`).

Handover template: `../dotfiles/SST3/templates/chat-handover.md` (post checkpoint to Issue FIRST).

## External Research References

**Location**: `docs/research/` in project root
**Check BEFORE external research**: Existing research references
**Capture AFTER research**: If 3+ external resources found, create/update research reference
See: `../dotfiles/SST3/reference/research-reference-guide.md` for complete guide

## Quality Standards

**See STANDARDS.md** — Never Assume (read source before concluding), Fix Everything (no scope/language excuses, no priority deferrals), Critical Thinking (challenge with evidence). Only valid skip reasons: a confirmed false positive (document why), or a RARE EDGE CASE recorded per the Ralph rule below.

**Voice Content Protection** — when editing operator-voice prose (CV, LinkedIn, cover letters, blogs): wrap in `<!-- iamhoi --> ... <!-- iamhoiend -->`. Canonical rules in `../dotfiles/SST3/standards/STANDARDS.md` "Voice Content Protection" + AP #15. Single source of truth for banned words: `../dotfiles/SST3/scripts/voice_rules.py`. (#406 F3.8 dedup.)

## Ralph Review Loop (required)

**Subagents are PLANNING ONLY** - they review, they do NOT write code. The one exception: the Ralph escalation fix agent (`ralph-fixer`). Roles: `../dotfiles/SST3/workflow/WORKFLOW.md` (top).

**Flow**: Implement → Verification Loop → preflight script → Sonnet → Opus → Verification Loop → **Merge to main** → User Review

| Step | Model | Purpose | Invocation |
|------|-------|---------|------------|
| Preflight | script | Mechanical checks: reviewed tree and SHA, net-new doc-lint / doc-link findings, `#<issue>` on every commit, no temp file or debug statement | `bash $SST3/ralph-preflight.sh <worktree> <sha> <issue>` (`$SST3`: Leader.md "SST3 script path") — exit 0 before Sonnet is dispatched |
| Sonnet | `sonnet` (required) | Surface and logic checks | `Agent(model=sonnet, subagent_type=ralph-review, run_in_background=false, prompt="Review per SST3/ralph/sonnet-review.md...")` |
| Opus | `opus` (required) | Deep analysis | `Agent(model=opus, subagent_type=ralph-review, run_in_background=false, prompt="Review per SST3/ralph/opus-review.md...")` |

**On FAIL any tier**: follow `../dotfiles/SST3/standards/stage-4/ralph-review.md` (what fails a tier, the fix cycles, the one fix agent, STOP, GAPs and RARE EDGE CASEs). Signal the counter: `--restart` at each fix cycle, `--escalate` when the fix agent is dispatched; unsignalled, the count stays 0.
**On PASS of both tiers**: Verification Loop (Gate 1), then merge to main (protects work), then user review

**Checklists**: `../dotfiles/SST3/ralph/`

## Quick Reference

### 5-Stage Workflow (ORDER-DEPENDENT — no skipping, no reordering)
```
Stage 1: Research — subagent swarm → main agent writes /tmp (findings + gaps + plan)
Stage 2: Issue Creation — main agent from /tmp, illustrations, phase checkpoints, quality mantras verbatim
Stage 3: Triple-Check — subagents verify scope vs audit = 100%, chat history, dead code
Stage 4: Implementation — main agent implements, Verification Loop, Ralph Review, merge, user-review-checklist
Stage 5: Post-Implementation Review — subagent swarm: wiring, goal alignment, quality scan, regression tests + completeness gate (Layer A + Layer B: `../dotfiles/SST3/standards/stage-5/post-implementation-review-procedure.md` step 7a)
```

### Solo Execution Checklist (Stage 4)
```
## Working on Issue #X
Read CLAUDE.md, STANDARDS.md, Issue
Enter isolated worktree: call EnterWorktree tool named solo/issue-{X}-{description}
Execute phase 1, commit per file, push, post checkpoint
Execute phase 2, commit per file, push, post checkpoint
...
Run verification loop until clean (overengineering, reuse, duplication, fallbacks, wiring, regression, quality, pages pictured and read)
Run Ralph Review (preflight script → Sonnet → Opus), then the verification loop again
Merge to main (BEFORE user review - protects work, check for conflicts first)
Post user-review-checklist.md (from TEMPLATE, ALL sections mandatory)
User reviews and approves
Post closing-summary comment (sentinel <!-- sst3-closing-summary --> on its own line; C18 gate — the final comment closing agents forget)
Cleanup branch, close Issue
```

### Emergency Procedures
- **Context overflow**: Create handover immediately
- **Stuck**: Re-read Issue, identify blocker, post to Issue
- **User compact**: Read the handover file in full (if `~/handover/current-task-<repo>.txt` present) + re-read the active `/Leader` stage section line-by-line + CLAUDE.md, STANDARDS.md, Issue last comment — a pre-compact read does not count; post-compact memory is diluted.

### MCP Configuration (Global)
- **Location**: `~/.claude.json` (user scope)
- **Verify**: Run `claude mcp list` or `/mcp` inside Claude Code
- **Wrapper-lane (Issue #445; #447 Phase 6+8 expansion)**: Stateless, request-scoped bash wrappers — no daemon, no SQLite, no persistent graph. Invoked via scripts in `dotfiles/SST3/scripts/`, family-prefixed plus cross-cutting. Family-prefixed: Phase A (code): `sst3-code-{status,update,search,callers,callers-transitive,callees,subclasses,impact,large,review,config,coverage,orphans,entry-points,untested-py,secrets,cross-lang,shell,recent-changes,at-ref}.sh`. Phase A-security: `sst3-sec-{subprocess,deserialize,secret-touchpoints,input-sources}.sh`. Phase A-dep: `sst3-dep-{list,usage,blast-radius,cve}.sh`. Phase B (doc): `sst3-doc-{lint,links,yaml,frontmatter,toc}.sh`. Phase C (sync): `sst3-sync-{related-code,tool-eviction,doc-to-code}.sh`. Cross-cutting: `sst3-check.sh` (Phase D Layer-2 orchestrator, also exposes the `/sync-check` skill) + `sst3-self-test.sh` (wrapper-lane regression gate) + `sst3-bash-utils.sh` (shared self-bootstrap helper) + `sst3-test-vacuity.sh` (pre-Ralph vacuous-assertion + allowlist-overreach GATE, #567). Inner engines: `ast-grep` + `ripgrep` + `git` + `coverage.py` + `jq` + `markdownlint-cli2` + `lychee` + `yamllint` + `shellcheck` + `python3` + `pip-audit` + `cargo audit` + `npm audit`. See `../dotfiles/docs/guides/code-query-playbook.md` for the operational guide. **Workflow wiring (#484 W6.1/W6.3)**: the CODE lane is `graph_applicable`-gated (code-SEED); the DOC lane (`sst3-doc-*`) is diff-triggered on `*.md`/frontmatter regardless of `graph_applicable` (the doc checks in `ralph-preflight.sh` + WORKFLOW.md Stage 1); the SYNC lane (`sst3-sync-*`) is diff-triggered on `docs/research/*` frontmatter changes (Ralph sonnet sync-lane checkbox). **SEC lane (`sst3-sec-*`) + DEP lane (`sst3-dep-*`) — WIRED, shape-gated (#507)**: `sst3-check.sh --sec/--dep --strict` (exit 2 = could not look, never clean); which shapes run, skip clean or skip as could-not-look, and where each lane fires: STANDARDS.md "Security & Dependency Audit Gate"; AP #27.
- **Guide**: `../dotfiles/docs/guides/mcp-configuration.md`
- **Tool Selection**: See `../dotfiles/SST3/reference/tool-selection-guide.md`

### MCP Tools
- **Checkboxes**: `mcp__github-checkbox__update_issue_checkbox(issue_number, checkbox_text, evidence)`
- **Frontend**: Chrome DevTools MCP — guide `../dotfiles/docs/guides/chrome-devtools-mcp.md`, screenshots → `../screenshots/`; a page review takes its pictures with `/design-fidelity shoot` (saved files, then Read: the `sst3-page-review` hook counts those, not an inline MCP screenshot)
- **Frontend fallback (no MCP)**: `playwright` Python lib — guide `../dotfiles/docs/guides/playwright-fallback.md`. Use when chrome-devtools MCP tools don't surface this session (it is on in every launch folder; when they are missing, the guide gives the fix: a `/mcp` reconnect or a restart) or it is switched off around a secret paste; or for cheap re-runnable AP #18 regression scripts; page-review pictures: `/design-fidelity shoot`
- **GitHub Issues**: issue_write, add_issue_comment, search_issues, get_file_contents, create_pull_request

### Google Drive Sync Conflicts
Edit fails with "File has been unexpectedly modified" → copy to `C:/temp/`, edit copy, copy back. See `../dotfiles/docs/guides/google-drive-sync.md`.

### Append vs Extend (authoring guidance for the project-specific section below)

> About to add a paragraph to `## Project-Specific Notes` (below the boundary) or to any other CLAUDE.md section? **First check whether an existing `docs/<area>.md` is the right home** — extend the destination and leave a one-line pointer here. Appending to CLAUDE.md is the **last resort**, not the default. (Rationale: every CLAUDE.md line costs tokens on every future session; one consumer's CLAUDE.md was trimmed 58k→28k after WHY-prose accumulation — the repo is named in dotfiles#565, not here, because this line sits ABOVE the boundary marker and is published verbatim to the public consumers. Full rule: `../dotfiles/SST3/standards/STANDARDS.md` "Append vs Extend Rule".)

---
<!-- ============================================================== -->
<!-- ⚠️ DO NOT MODIFY OR DELETE ANYTHING ABOVE THIS LINE ⚠️ -->
<!-- ============================================================== -->
<!-- All content ABOVE is SST3 standard managed by dotfiles issues -->
<!-- Modifications require dotfiles repository SST3 issue approval -->
<!-- Project-specific configuration begins BELOW this boundary -->
<!-- ============================================================== -->

# Project-Specific Configuration

## Project Overview

Personal blog at **hoiboy.uk**, owned by Senh Hoi Ung (Hoi). Republishes ~22 years of writing from various legacy platforms plus new posts. Fully managed by Claude Code as a deliberate portfolio piece for AI Agent Orchestrator job applications — the commit history is itself evidence.

**Voice rule (cutoff: 2026-04-07)**: posts split into two universes by date.

- **Date < 2026-04-07** = legacy corpus. **Voice-sacred. NEVER edit the prose.** These ARE the voice persona research. They are evidence of pre-AI Hoi's voice. Cleanup is restricted to formatting, encoding fixes, broken markdown, dead links, image rehosting. The words stay untouched.
- **Date >= 2026-04-07** = new posts. Voice rules apply.

**Conditional reading (load ONLY when writing/editing a new post in Hoi's voice; do NOT read at session start):**

1. `docs/research/11_VOICE_PROFILE.md` (in-repo distilled voice rules)
2. `docs/research/12_AI_WRITING_TELLS.md` (in-repo research, why the rules exist)
3. `../dotfiles/voice/base/VOICE_PROFILE.md` (canonical ~80K corpus analysis with verbatim sentence templates)

Then, before commit: `python3 scripts/check-ai-writing-tells.py --check-only-new content/posts/<slug>/index.md`. This is the marker-driven voice guard (default = SKIP, opt in per region with `<!-- iamhoi -->` ... `<!-- iamhoiend -->` markers). It runs as a pre-commit hook AND in CI. Legacy posts (date < 2026-04-07) and untagged sections are silently skipped. See `docs/research/11_VOICE_PROFILE.md` "How to use the voice guard hook".

If you are NOT writing a new post (e.g. fixing CI, adding a layout, importing legacy, editing config), do NOT load these voice docs. Skip them and save the tokens.

## Technology Stack

- Generator: Hugo extended, version pinned in `.hugo-version` (currently 0.160.0)
- Theme: minimal custom theme inside `layouts/` and `assets/`. No upstream theme submodule.
- Content: Markdown (page bundles in `content/posts/<slug>/index.md`)
- Hosting: Cloudflare Pages, auto-build DISABLED, deploy gated by GHA on green CI
- Domain: hoiboy.uk (registered with Cloudflare)
- CI: GitHub Actions (Hugo build, markdownlint, lychee, em-dash voice guard, frontmatter, config traceability)

## Repository Structure

```
hoiboy-uk/
├── .hugo-version            # Hugo version pinned, single source of truth
├── lychee.toml              # Link checker config + allowlist
├── config/_default/
│   ├── hugo.toml            # baseURL, taxonomies, permalinks
│   ├── menus.toml           # Sidebar nav (main, categories, social)
│   └── params.toml          # Accent colour, build provenance, params
├── assets/css/main.css      # Templated CSS (~120 lines, greyscale + warm accent)
├── layouts/
│   ├── baseof.html          # Shell, sidebar + main + footer
│   ├── index.html           # Homepage
│   ├── 404.html             # Custom 404. MUST exist: Cloudflare Pages returns a 404
│   │                        #   status only when the build emits a root 404.html;
│   │                        #   without it every dead URL soft-404s (200 + homepage)
│   ├── _partials/           # head, sidebar, breadcrumbs, footer, post-list*, post-cards*
│   └── _default/            # single, list, taxonomy (handles /tags/ AND /food/)
├── content/
│   ├── _index.md            # Homepage stub
│   ├── posts/<slug>/        # Page bundles
│   ├── {food-booze,adventure,dance,tech-ai,life,entrepreneurship,trading}/_index.md  # 7 category landings
│   └── {hire-hoi,legal,skills,private}/_index.md  # non-category sections (hire-hoi = AI/ICT consultancy + permanent roles; private = noindex)
├── functions/api/           # Cloudflare Pages Functions (server-side, NOT Hugo).
│   ├── contribute.js        #   POST /api/contribute  - AGIT story submission
│   ├── subscribe.js         #   POST /api/subscribe   - double opt-in: newsletter (footer
│   │                        #     form) or AGIT membership (audience=agit, the join page)
│   └── brevo-webhook.js     #   POST /api/brevo-webhook - operator alert on each confirm
│                            #     + the one AGIT welcome email (WhatsApp invite)
│                            #   Secrets/ids arrive as Pages env bindings, never from
│                            #   params.toml: a Function cannot read Hugo config.
├── static/                  # Copied verbatim to the site root. static/_headers carries
│                            #   the CSP + per-path X-Robots-Tag rules Cloudflare applies.
├── data/                    # Hugo data files (consulting.yaml et al)
├── tests/                   # Cross-cutting suites. Python runs via explicit file lists in
│                            #   ci.yml; JS runs via `npm test`, which names each file in
│                            #   package.json. Both lists are gated by test_gate_wiring.py,
│                            #   so a test file nobody lists fails the build rather than
│                            #   silently never running.
├── scripts/                 # 27 gate/validator scripts (frontmatter, config-traceability,
│                            #   voice: iamhoi/tells/wordcount, EXIF, secret-scan, internal-links,
│                            #   mirror-drift, lychee-expiry, social-cards, 404, pre-publish,
│                            #   subscribe-form placement, noindex sitemap/feed exclusion,
│                            #   newsletter-template contract, feed-marker/XML-validity,
│                            #   blogs-IA pre-push runner)
│                            #   + repo-authored tests + 8 helper modules (voice_rules,
│                            #   sst3_*, redirects/readnext parsers, import_aam_sql,
│                            #   newsletter_render: shared by the preview and the sender)
│                            #   + strip-exif/cloudflare-build (manual fixers). The 26 counts
│                            #   gates only: helpers, tests and manual fixers are all excluded.
│                            #   Derivation: 26 files matching check*/validate*/run-*/pre-publish
│                            #   PLUS test_404.py (a CLI gate despite the test_ prefix).
│                            #   Re-derive with:
│                            #     ls scripts/{check*.py,check*.sh,validate*.py,run-*.sh,pre-publish*.sh} | wc -l
│                            #   blog-priv#81 found this block reading 24/23 when the tree already
│                            #   held 24 matching files, so it was one stale BEFORE the newsletter
│                            #   gate landed. Re-derive rather than increment.
├── docs/research/           # Planning trail (numbered NN_TITLE.md, non-contiguous)
├── legacy/                  # Raw blog exports for Phase 1+ (gitignored)
├── .github/workflows/
│   ├── ci.yml               # Build, lint, voice, traceability, lychee
│   └── deploy.yml           # POSTs Cloudflare deploy hook on green CI
├── .pre-commit-config.yaml
├── .markdownlint.json
└── CLAUDE.md                # This file
```

## Development Setup

```bash
# Clone (no submodules, custom theme is in-tree)
git clone https://github.com/hoiung/hoiboy-uk
cd hoiboy-uk

# Install Hugo extended at the pinned version (NOT apt, which lags)
HUGO_VERSION=$(cat .hugo-version)
mkdir -p ~/.local/bin/hugo-versions/$HUGO_VERSION
cd ~/.local/bin/hugo-versions/$HUGO_VERSION
curl -sL https://github.com/gohugoio/hugo/releases/download/v$HUGO_VERSION/hugo_extended_${HUGO_VERSION}_linux-amd64.tar.gz -o hugo.tar.gz
tar -xzf hugo.tar.gz && rm hugo.tar.gz
ln -sf ~/.local/bin/hugo-versions/$HUGO_VERSION/hugo ~/.local/bin/hugo
cd -

# Local preview
hugo server
# http://localhost:1313

# Python dev dependencies (PyYAML for the frontmatter validator + pre-publish gates)
pip install -r requirements-dev.txt

# Pre-commit hooks
pip install pre-commit
pre-commit install
```

## Project Standards

### Quality Checks
- **pre-commit**: file hygiene + markdownlint + frontmatter validator + config traceability
- **GitHub Actions ci.yml**: Hugo build, markdownlint-cli2, lychee, em-dash grep guard, frontmatter validator, config traceability
- **GitHub Actions deploy.yml**: POSTs Cloudflare deploy hook ONLY on green CI (auto-build disabled in Cloudflare to prevent racing)
- **No AI tells in NEW pages** (date >= 2026-04-07) written in Hoi's voice. RAG from `docs/research/11_VOICE_PROFILE.md` first, then the canonical `../dotfiles/voice/base/VOICE_PROFILE.md`. Republished legacy posts (date < 2026-04-07) are exempt (pre-AI corpus = voice research itself, never touched).

### Adding a Post

See `docs/AUTHORING.md` for the full contract: frontmatter rules, image placement, heading hierarchy, voice rules, link rules, publish checklist. Quick version:

1. `content/posts/<slug>/index.md` with frontmatter: `title`, `date`, `description` (**required** since blog-priv#55: the gate rejects a post without one, at pre-commit and in CI), `categories: [<one of food-booze, adventure, dance, tech-ai, life, entrepreneurship, trading>]`, `tags: [...]`
2. Images in same folder as `index.md`, referenced by relative path with mandatory alt text
3. For any new prose (date >= 2026-04-07) written in Hoi's voice: RAG from `docs/research/11_VOICE_PROFILE.md` (in-repo) AND `../dotfiles/voice/base/VOICE_PROFILE.md` (canonical) BEFORE drafting (no generic outputs, ever). Loading is not checking: after drafting, run the Cite-or-cut pass as well, so every AI-drafted claim or number carries a named source and an uncitable one gets cut rather than softened. `check-ai-writing-tells.py` exits 0 on a fabricated claim, so it does not cover this. Canonical: `../dotfiles/.claude/skills/voice/SKILL.md` section 3
4. Commit, push. CI runs, then deploy hook fires, then live in ~90 seconds

### Social Cards (og:image)

**Every indexable page gets its own 1200×630 Open Graph / Twitter share card — singular pages AND section/home landings** (blog-priv#61 extended this from singular-only). Consulting + client case-study (portfolio) service pages and the **legal** pages (`content/legal/*`) get a generated text card; posts use their `hero.*`; every indexable **section-landing** (`_index.md`: the section roots `hire-hoi/`, `hire-hoi/ai-consultancy/`, `legal/`, the 7 blog categories, `skills`, `community`) gets its own landing card; and the **home page** gets a **photo composite** of `content/hoi-mug.jpg` + the `hoiboy.uk` wordmark. The branded **`content/default-card.png`** is now the fallback for **taxonomy / term pages only** (`/tags/`, `/tags/<tag>/`, `/series/` and `/series/<series>/`, all generated with no content bundle, so they cannot hold a co-located card); it replaced the old `hoi-mug.jpg` face. (This named `/categories/*` too until blog-priv#62 switched that taxonomy off — it no longer generates, and survives only as a 301 into `/blogs/*`. `tags` and `series` are the two taxonomies the fallback still serves.) A deterministic guard — `scripts/check_social_cards.py`, wired into pre-commit + pre-publish + CI (with a rendered-HTML template-regression backstop) — fails the build on: a singular page that is a flat `.md`/`.markdown`/`.html` (Check A), a singular page that would fall back to the default card (Check B), an indexable `_index.md` landing missing its own `share-card.*` (Check C — no hero fallback, because `head.html`'s hero-pick is `.IsPage`-only, so a section/home hero is never the `og:image`), or an indexable **auto-section** — a **top-level** content directory Hugo renders as a list page with no `_index.*` at all, which Check C cannot enumerate — missing its own card (Check D, blog-priv#61 2nd increment; this is how `/posts/` served the default card until blog-priv#62 gave it a `content/posts/_index.md`). Check D also covers **home** when `content/_index.md` is absent, which Check C likewise cannot see. Fix an auto-section by adding its `_index.md`, which is where `gen_card.py landings` reads the card copy from. Depth matters: Hugo makes a directory a section only when it is top-level **or** carries an `_index.*`, so a nested directory without one is not a section at all (measured on the pinned Hugo 0.160.0) and is deliberately not flagged. Text cards are generated by `scripts/social-cards/gen_card.py` from four TSV inputs — `cards.tsv` (consulting, writes under `content/hire-hoi/ai-consultancy/`), `legal-cards.tsv` (legal), `hire-hoi-cards.tsv` (top-level Hire Hoi leaf pages, e.g. `permanent-roles`), and `landing-cards.tsv` (section-landing `_index.md` pages; title + tagline are read from each landing's own frontmatter, title-only when it has no `description`) — plus the `home` photo target; style is `hoiboy` or `agit`. Reusable design + full detail: `scripts/social-cards/README.md` (brand tokens from `docs/research/07_DESIGN_TOKENS.md` + retro VT323 / IBM Plex Mono type + the square `hoiboy.uk` logo signature at a symmetric corner inset). Client case-study cards use the **same template, no client logo** (consistency with the service cards). Quick version:

1. **Singular service/legal page:** add a row to `scripts/social-cards/cards.tsv` (or `legal-cards.tsv` / `hire-hoi-cards.tsv`): `<slug><TAB><title><TAB><AI-explicit tagline>` (slug = the page-bundle dir under that set's root; **nested slugs work as-is**, e.g. `portfolio/cu-architects`). **Section landing:** add the content-relative landing path to `landing-cards.tsv` (title + tagline come from its `_index.md` frontmatter). **Home** is built by the `home` target from the mug photo — no TSV row.
2. Run `bash scripts/gen-social-cards.sh` (needs `hugo` + `rsvg-convert` + Pillow) → writes `share-card.png` at 1200×630 into each bundle (`content/share-card.png` for home). Use the wrapper, not a bare `gen_card.py`: an eyebrow is read from that page's `public/<url>/trail.json`, which exists only after Hugo renders the page, so on a NEW bundle the bare generator exits with "no trail.json for content bundle ...". The wrapper builds first, generates, rebuilds so the PNGs land in `public/`, then runs the guard. `gen_card.py <set>` (e.g. `landings` / `home`) is for regenerating one set against an already-built tree.
3. No template change needed: `layouts/_partials/head.html` auto-resolves `share-card.*` as the page's `og:image` on every page kind (page / section / home)
4. Commit the PNG + the tsv row; rebuild and confirm `og:image` is 1200×630. LinkedIn/X cache OG images hard — use their post inspector to force a re-scrape.

**Placement standard (where the card shows visibly):** `share-card.*` is social-share-only. On **service pages** it is `og:image` ONLY (hidden, never a hero or in the bottom photo-gallery). On an **individual portfolio project page** (`/hire-hoi/ai-consultancy/portfolio/<client>/`) it is the **hero** at the top (unless an explicit `hero.*` exists), and real screenshots in that bundle still gallery below. Enforced in `layouts/_partials/hero-pick.html` (share-card hero only on portfolio-project pages) + `layouts/_default/single.html` (share-card always excluded from the auto photo-gallery). Don't regress this by reintroducing share-card into the gallery.

### Importing Legacy Posts
- Raw exports go in `legacy/` (gitignored)
- Conversion scripts in `scripts/import_*.{sh,py}`
- Output: `content/posts/<slug>/index.md` page bundles
- Voice preserved verbatim. Cleanup limited to: encoding (`ftfy`), broken markdown, dead links, image rehosting
- See `docs/research/02_BLOG_IMPORT_PIPELINE.md`

### Git Workflow
- Branch: `solo/issue-{N}-description` for non-trivial work, direct to main for content drops
- Commits: small, descriptive, one logical change
- Commits authored by Claude Code — visible in history as portfolio evidence

## Common Commands

```bash
# Local preview
hugo server

# Production build
hugo --gc --minify -e production

# Run pre-commit on all files
pre-commit run --all-files

# Frontmatter validator
python3 scripts/validate_frontmatter.py

# Config traceability
python3 scripts/check_config_traceability.py

# Markdown lint manually
npx markdownlint-cli2 'content/**/*.md' 'docs/**/*.md'

# Link check
lychee --config lychee.toml './**/*.md'

# Break-glass deploy from local laptop (when GHA or Cloudflare is down)
# See docs/research/09_DEPLOYMENT.md for the full procedure.
wrangler pages deploy public --project-name=hoiboy-uk --branch=main
```

## Project-Specific Notes

- **Drafts**: use `draft: true` in frontmatter. Hugo skips them in production builds. Public repo + draft frontmatter = safe.
- **Legacy import is voice-sacred (date < 2026-04-07)**: never rewrite Hoi's prose during import. Only fix structure (encoding, dead links, image rehost). Legacy posts ARE the voice research; touching them corrupts the persona evidence.
- **Wording: "biggest" (blog) vs "largest" (professional docs) is DELIBERATE — do NOT normalize.** The Brazilian Zouk community claim is worded **"biggest"** on this blog (e.g. `content/posts/how-to-actually-build-communities/`) and **"largest"** in the job-hunter professional docs (CV, LinkedIn, capability statement, GitHub profile `hoiung/hoiung`, MASTER_PROFILE). It is the SAME fact (the #1 Brazilian Zouk community online, still the biggest/largest today), split across surfaces on purpose to cover BOTH SEO keywords without stuffing both into one document (operator decision 2026-07-13). This is NOT an inconsistency and NOT a typo. Do NOT change blog "biggest" to "largest" (or the reverse). If a concurrent agent has already normalized blog "biggest" to "largest", revert it.
- **Theme**: minimal custom theme (in-tree, ~15 files in `layouts/` + `assets/css/main.css`). Greyscale + warm terracotta accent + Source Serif 4. See `docs/research/01_STACK_AND_DESIGN.md` and `07_DESIGN_TOKENS.md`. (This bullet named the wrong face, a sans, until blog-priv#81. The body font is a SERIF and has been since the theme was built: `assets/css/main.css:27` sets `--font-body` to a Source Serif 4 ladder and `layouts/_partials/head.html:51` loads it. Load-bearing, not cosmetic: anyone building an email template reads this line for the font ladder and would build the wrong one.)
- **`check-ai-writing-tells.py`**: AVAILABLE in `../dotfiles/SST3/scripts/` but NEVER auto-wired. Run manually before publishing any new Hoi-voice content. Republished legacy posts are exempt (pre-AI corpus, false positive risk).
- **Em dashes**: ZERO in tracked files (CI hard fail). CLAUDE.md is exempt as SST3 internal doc per memory rule.

## Documentation Links

- README: `README.md`
- Research trail: `docs/research/`
- SST3 standards: `../dotfiles/SST3/standards/STANDARDS.md`
- Voice profile (in-repo, distilled): `docs/research/11_VOICE_PROFILE.md`
- Voice profile (canonical, full ~80K corpus analysis): `../dotfiles/voice/base/VOICE_PROFILE.md`

## Operator-only tools (unlisted, noindex)

- `/private/tools/meet-recorder/` — operator-only Meet capture page (consulting-ops#8). Browser File System Access API writes `.webm` + `.meta.json` to the operator-picked directory; the path-unit on NAD9 master fires the local Whisper pipeline. Chromium-only (fail-loud on Firefox/Safari). CSP scoped via `static/_headers`. Voice-guard exclusion in CI for the verbatim consent-script literal.

---

*Template Version: SST3.0.0*
*Last Updated: 2026-08-04*
