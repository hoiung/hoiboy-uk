---
title: Brevo API + SMTP setup runbook (transactional email for hoiboy.uk)
purpose: Canonical recipe for setting up Brevo as the outbound email layer for hoiboy.uk, fully API-driven where possible. Captures the API key vs SMTP key distinction, Brevo's 'separate SMTP login' gotcha, the actual API endpoints (with the v3 path quirks), domain authentication two-step, sender registration requirement, transactional template push, and rotation cadence. Designed to be reproducible for paid clients.
last_verified: 2026-05-08
related:
  - docs/email-routing-setup.md (the orchestrating runbook - Cloudflare inbound + Brevo outbound)
  - docs/cloudflare-api-token-setup.md (companion, same scoped-credential discipline)
  - docs/cal-eu-setup.md (Path B Worker uses Brevo API to send transactional emails)
---

This is the runbook for setting up Brevo (formerly Sendinblue) as the outbound transactional email service for `hoiboy.uk`. **Mostly API-driven.** The only steps that genuinely require the browser are the initial signup, the first API + SMTP key generation (chicken-and-egg - the API to manage keys requires a key), and Gmail "Send mail as" (Gmail has no API for adding send-as identities).

When we set up Brevo for paid clients, this runbook is the canonical path. Everything is reproducible.

## Brevo's free tier and why we picked it

- **300 outbound emails/day, perpetual free, no card on file.** For solo consultancy reply traffic + Cal.com-driven booking emails this never bites.
- **Domain auth via DKIM (CNAME-based)** - proper deliverability, not the "via brevo.com" footer of less-hardened SaaS senders.
- **Free transactional templates** with `{{ params.X }}` substitution syntax - server-side templating means the Cloudflare Worker just sends `{template_id, params}` instead of constructing email bodies.
- **Free webhooks** for delivery / open / click events - useful for the eventual "did the prospect open the booking confirmation?" telemetry layer.
- **Generous SMTP relay** for Gmail "Send mail as" outbound.

Alternatives if Brevo's policy ever changes: Resend (3,000/month free), SendGrid (100/day free), Mailgun Flex (100/day trial). Brevo is the most generous as of 2026-05-08.

## The three credentials Brevo issues

Brevo has **three distinct credential types** that are easy to confuse. They are not interchangeable.

| Credential | Format | Used by | Where to find / generate |
|---|---|---|---|
| **API key** (HTTP) | `xkeysib-<88 chars>` (89 total) | The Cloudflare Worker. Anything calling Brevo's HTTP REST API. | Brevo dashboard → SMTP & API → **API Keys** tab |
| **SMTP key** | `xsmtpsib-<82 chars>` (90 total - Standard variant) | Gmail "Send mail as". Anything sending via Brevo's SMTP relay. | Brevo dashboard → SMTP & API → **SMTP** tab |
| **MCP server API key** | (variable; Brevo's MCP transport) | Claude Code / Claude Desktop registering Brevo as an MCP server | Same API Keys tab; "Generate MCP server API key" button |

**Cloudflare Workers cannot speak SMTP** (no raw socket support in the Workers runtime), so they must use the HTTP API key. **Gmail Send-as cannot speak HTTP** (it's an SMTP client by design), so it needs the SMTP key. We need both for Path B.

**MCP key**: skip unless you're integrating Brevo into a steady-state Claude Code workflow (frequent ongoing email management). For one-off setup or production Worker use, regular API key is sufficient.

### Standard vs Short SMTP key variant

When generating the SMTP key, Brevo offers two variants:

| Variant | Length | Use when |
|---|---|---|
| Standard | 64 chars | Always. Production-grade entropy, paste from password manager. |
| Short | 15 chars | Legacy systems with credential-length limits. None of our consumers have this. |

**Always pick Standard.** Short exists for compatibility, not for security.

## Setup procedure

### Phase A - Browser-only (≤2 min, cannot be automated)

1. Sign up at https://www.brevo.com with your account email (free tier, no card).
2. During onboarding, pick:
   - Industry: closest match (not load-bearing)
   - Monthly volume: <500 / "just getting started"
   - Goal: "Send transactional emails"
3. Skip any paid-tier upsell prompts.

### Phase B - Domain authentication (browser + DNS)

This step requires DNS records. The DNS half is API-driven via Cloudflare; only the Brevo "Add domain" + "Authenticate" clicks are browser. See `docs/cloudflare-api-token-setup.md` for the Cloudflare API token + DNS API procedure.

1. Brevo dashboard → top-right account name → **Senders, Domains & Dedicated IPs** → **Domains** tab → **Add a domain** → `hoiboy.uk`.
2. Pick **Authenticate the domain yourself** (not the auto-add option - gives full control + audit trail).
3. Brevo shows 4 DNS records to add:

| Record | Type | Name | Content |
|---|---|---|---|
| Brevo verification | TXT | `@` (root) | `brevo-code:<32-hex-chars>` (specific to your account) |
| DKIM 1 | CNAME | `brevo1._domainkey` | `b1.<zone>.dkim.brevo.com` |
| DKIM 2 | CNAME | `brevo2._domainkey` | `b2.<zone>.dkim.brevo.com` |
| DMARC | TXT | `_dmarc` | `v=DMARC1; p=none; rua=mailto:rua@dmarc.brevo.com` |

   Note: **Brevo uses CNAME-based DKIM**, NOT TXT-based DKIM. CNAME-based is better practice - Brevo can rotate the actual signing key without forcing you to update DNS again.

   Note: the DMARC `rua=` value points to `rua@dmarc.brevo.com` (Brevo aggregates DMARC reports for you in the dashboard). If you want raw DMARC reports yourself, set `rua=mailto:dmarc@hoiboy.uk` instead - but Brevo's aggregation is more useful than reading raw XML.

4. **Also edit the existing SPF record** (Cloudflare Email Routing already created one; do NOT add a second). Append Brevo's include:

   ```
   v=spf1 include:_spf.mx.cloudflare.net include:spf.brevo.com ~all
   ```

   Multiple SPF records on the same name break SPF validation entirely. Edit the existing one.

5. After DNS records are live (verify via DoH lookup - see `docs/cloudflare-api-token-setup.md` for the exact curl), trigger Brevo's verification:

   - **UI path**: Brevo dashboard → Domains → click **Authenticate this email domain** for `hoiboy.uk`.
   - **API path** (recommended for automation):
     ```bash
     curl -s -X PUT -H "api-key: $BREVO_API_KEY" -H "content-type: application/json" \
       "https://api.brevo.com/v3/senders/domains/hoiboy.uk/authenticate"
     ```
     Returns `{"domain_name":"hoiboy.uk","message":"Domain has been authenticated successfully."}` on success.

6. Verify domain status:

   ```bash
   curl -s -H "api-key: $BREVO_API_KEY" "https://api.brevo.com/v3/senders/domains" | jq
   ```

   Look for `authenticated: true` and `verified: true` on `hoiboy.uk`.

### Phase C - Generate API key + SMTP key (browser, ≤2 min)

1. Brevo dashboard → top-right account name → **SMTP & API**.
2. **API Keys** tab → **Generate a new API key** → name `hoiboy-uk-worker` → copy the `xkeysib-...` value.
3. **SMTP** tab → **Generate a new SMTP key** → name `gmail-send-as` → variant **Standard** → copy the `xsmtpsib-...` value.
4. Note the **SMTP login** shown on the SMTP page. It is **NOT your Brevo account email**. It is a Brevo-issued address like `aaa99a001@smtp-brevo.com`. This is critical - using your Brevo account email as SMTP login fails with `5.7.8 Authentication failed` (we hit this 2026-05-08).

### Phase D - Store both in Bitwarden

Same pattern as `docs/cloudflare-api-token-setup.md`:

| Field | API key item | SMTP key item |
|---|---|---|
| Item type | Login | Login |
| Name | `brevo-hoiboy-uk-worker-api` | `brevo-hoiboy-uk-smtp` |
| Username | `hoiboyuk@gmail.com` (Brevo account login - identifies which Brevo account owns this key) | `aaa99a001@smtp-brevo.com` (the actual SMTP relay login Brevo issued) |
| Password | `xkeysib-...` | `xsmtpsib-...` |
| URI | `https://app.brevo.com/settings/keys/api` | `https://app.brevo.com/settings/keys/smtp` |
| Notes | Key name, scope, creation date, expiry target, list of consumers | Same shape |

Username field meaning is consistent across both: "the login you'd use against the corresponding system". For HTTP API there's no username (key is a header); we use the Brevo account email as identifier-of-ownership.

### Phase E - Retrieve from BW + verify (API-driven)

```bash
# In your terminal (not Claude's), unlock Bitwarden:
bw unlock --raw
# Paste BW_SESSION token to agent. Agent persists it:
echo -n "<BW_SESSION>" > /tmp/.bw-session
chmod 600 /tmp/.bw-session

# Agent retrieves both:
export BW_SESSION="$(cat /tmp/.bw-session)"
source ~/DevProjects/lab-ops/scripts/utils/bw-helpers.sh
bw sync >/dev/null 2>&1  # MANDATORY for fresh items
export BREVO_API_KEY="$(bw_get brevo-hoiboy-uk-worker-api)"  # secret-allow (BW retrieval, not a literal secret)
export BREVO_SMTP_KEY="$(bw_get brevo-hoiboy-uk-smtp)"
export BREVO_SMTP_LOGIN="$(bw get item brevo-hoiboy-uk-smtp | python3 -c \
  'import json,sys; print(json.load(sys.stdin)[\"login\"][\"username\"])')"

# Verify API key:
curl -s -H "api-key: $BREVO_API_KEY" "https://api.brevo.com/v3/account" | jq '.email'
# Should return your Brevo account email.

# Verify SMTP key (TLS + AUTH probe, no actual send):
python3 -c "
import os, smtplib
s = smtplib.SMTP('smtp-relay.brevo.com', 587, timeout=10)
s.ehlo(); s.starttls(); s.ehlo()
s.login(os.environ['BREVO_SMTP_LOGIN'], os.environ['BREVO_SMTP_KEY'])
print('OK')
s.quit()
"
# Should print 'OK' and exit 0.
```

### Phase F - Register the sender address

**Domain auth is necessary but not sufficient.** Brevo requires individual sender addresses to also be registered, even on authenticated domains. Without this step, Brevo rejects template creation and email sends with `Sender is invalid / inactive`.

```bash
curl -s -X POST -H "api-key: $BREVO_API_KEY" -H "content-type: application/json" \
  -d '{"name":"Hoi Boy","email":"hello@hoiboy.uk"}' \
  "https://api.brevo.com/v3/senders"
```

Returns `{"id": <number>, "spfError": false, "dkimError": false}` on success. The `spfError`/`dkimError` flags come back `false` ONLY if domain authentication is in place - useful sanity check.

If you skip domain auth and try to register a sender, Brevo sends a verification email to that address and you must click the link. With domain auth, registration is silent and immediate.

### Phase G - Push transactional templates

The Hoi-voice templates live as canonical text in `docs/cal-eu-setup.md`. Push them as Brevo templates so the Cloudflare Worker can reference them by ID instead of hardcoding bodies.

**Endpoint**: `POST /v3/smtp/templates` (with slash, NOT `/smtpTemplates` camelCase - that path returns 404, we hit this 2026-05-08).

```bash
curl -s -X POST -H "api-key: $BREVO_API_KEY" -H "content-type: application/json" \
  -d '{
    "templateName": "C - 1h reminder",
    "subject": "In an hour - Google Meet link inside",
    "sender": {"name": "Hoi Ung", "email": "hello@hoiboy.uk"},
    "htmlContent": "<p>Hi {{ params.attendee }},</p><p>We are on in an hour ({{ params.event_time }} UK).</p><p>Google Meet: {{ params.meeting_url }}</p><p>Hoi</p>",
    "isActive": true
  }' \
  "https://api.brevo.com/v3/smtp/templates"
```

Returns `{"id": <number>}` - capture this; the Worker will reference the template by ID.

**Brevo placeholder syntax**: `{{ params.<key> }}`. The Worker passes `params: {attendee: "...", event_time: "...", ...}` in the send call; Brevo substitutes server-side. Don't double-substitute on the Worker side - pass raw user data, let Brevo handle templating.

For the canonical Hoi-voice template texts (subjects + bodies + which params each one consumes), see `docs/cal-eu-setup.md` § "The 5 Hoi-voice email templates".

### Phase H - Send a test email (proves end-to-end)

```bash
curl -s -X POST -H "api-key: $BREVO_API_KEY" -H "content-type: application/json" \
  -d '{
    "templateId": <id-from-phase-G>,
    "to": [{"email": "hoiboyuk@gmail.com", "name": "Test recipient"}],
    "params": {
      "attendee": "Test recipient",
      "event_time": "now (test)",
      "meeting_url": "https://meet.google.com/test-link"
    }
  }' \
  "https://api.brevo.com/v3/smtp/email"
```

Returns `{"messageId": "<...>"}` on accept. Email arrives in `hoiboyuk@gmail.com` within seconds.

**Verify in Gmail**: open the email, "Show original" (3-dot menu), confirm:
- `SPF: PASS` (with `mailfrom=spf.brevo.com`)
- `DKIM: PASS` with `d=hoiboy.uk` (proves CNAME-based DKIM is signing as our domain, not Brevo's)
- `DMARC: PASS`

If any of these fail, the email layer is not production-ready. SPF can be debugged at https://www.mail-tester.com - send a test, get a 9/10 or higher score.

### Phase I - Gmail "Send mail as" (browser only, ~5 min)

Gmail has no API for adding a send-as identity. UI required. Multiple gotchas where Gmail auto-fills the wrong values from your MX records - read each step carefully.

#### Step I-1 - Open Send-as setup

1. Go to https://mail.google.com (logged in as `hoiboyuk@gmail.com`)
2. Top-right **cog** ⚙ → **See all settings**
3. **Accounts and Import** tab
4. **Send mail as:** section → **Add another email address**

#### Step I-2 - Identity

A popup opens with three fields:

- **Name:** `Senh Hoi Ung` (or `Hoi`, your call - appears in recipients' From: dropdown)
- **Email address:** `hello@hoiboy.uk`
- **Treat as an alias:** ✅ **TICK**

##### "Treat as an alias" - what it actually means

Gmail's documentation is sparse here. The actual semantics:

| State | Meaning | Use when |
|---|---|---|
| ✅ Ticked (alias) | Gmail treats `hello@hoiboy.uk` as the SAME PERSON as the Gmail account. Replies thread normally; no `Sender:` header added. | The send-as address is YOU (different brand/domain, same person). This is our case. |
| ❌ Unticked (separate identity) | Gmail adds a `Sender: hoiboyuk@gmail.com` header revealing your actual Gmail account, then displays "via gmail.com" in some clients. Use for delegated sending (assistant on behalf of CEO, service account on behalf of role). | The send-as address is SOMEONE ELSE you have permission to send for. |

For solo consultancy where `hello@hoiboy.uk` IS you: **TICK**. Untick is a delegation pattern, not a deliverability pattern. The "via brevo.com" annotation people sometimes worry about is controlled by **DKIM signing alignment** (handled at Brevo domain auth level), NOT by this checkbox. With proper DKIM (which we have), there's no "via" annotation regardless of this setting.

Click **Next Step**.

#### Step I-3 - SMTP credentials

⚠️ **Gmail auto-fills the WRONG values** because it reads your MX records to pre-populate. You must override all three.

| Field | Gmail auto-fill (WRONG) | Correct value | Source |
|---|---|---|---|
| SMTP Server | `route3.mx.cloudflare.net` (or similar `route1/2/3.mx.cloudflare.net`) | `smtp-relay.brevo.com` | Hardcoded - Brevo's relay |
| Port | `587` ✅ | `587` | Hardcoded - leave as-is |
| Username | `hello` (just the local part) | `aaa99a001@smtp-brevo.com` (your specific value differs) | BW item `brevo-hoiboy-uk-smtp` → **username field** |
| Password | (empty) | The SMTP key (`xsmtpsib-...`) | BW item `brevo-hoiboy-uk-smtp` → **password field** |
| Secured connection | TLS ✅ | TLS | Leave as-is |

Why Gmail's auto-fill is wrong: Cloudflare Email Routing's MX records (`route1/2/3.mx.cloudflare.net`) are **inbound-only servers** - they accept incoming mail for forwarding but do NOT accept SMTP connections for outbound. Gmail can't tell from DNS alone. We override with the actual outbound SMTP relay.

⚠️ **The Username gotcha:** Brevo issues a separate SMTP login (`aaaXXXXXX@smtp-brevo.com`) shown on the SMTP page in your Brevo dashboard. Using your Brevo account email (`hoiboyuk@gmail.com`) returns `5.7.8 Authentication failed`. The BW item we created in Phase D already has the correct value in the username field - paste from there.

⚠️ **There's also an optional "Specify a different reply-to address" field** in the identity step. **LEAVE BLANK.** With it blank, replies go to the From: address (`hello@hoiboy.uk`) which routes through Cloudflare → Gmail anyway. Putting `hoiboyuk@gmail.com` here would defeat the Reply-To leak fix we applied at the Brevo template layer. Three concepts to distinguish:

- **Treat as alias** (Gmail) - same-person flag, controls the `Sender:` header
- **Reply-to field** (Gmail Send-as) - overrides Reply-To header for compose-time sends from Gmail
- **Brevo template `replyTo`** - overrides Reply-To for transactional sends from the Worker

All three must point to `hello@hoiboy.uk` (or be left blank where blank means "use From"). Never put the personal Gmail in any of them.

Click **Add Account**.

#### Step I-4 - Verify ownership

Gmail sends a verification email to `hello@hoiboy.uk`. Path:

1. Brevo doesn't see this email - it goes via Google's outbound to Cloudflare's MX
2. Cloudflare Email Routing forwards it to `hoiboyuk@gmail.com`
3. You see a Gmail message from `Gmail Team` titled "Gmail Confirmation - Send Mail as hello@hoiboy.uk"
4. Click the verification link inside (or copy the confirmation code into the popup)

This step doubles as an **end-to-end inbound test**: if the verification email lands, the Cloudflare Email Routing layer is healthy.

#### Step I-5 - Set as default + reply behaviour

After verification, Gmail returns you to **Settings → Accounts and Import**.

1. Under **Send mail as:** - find `Senh Hoi Ung <hello@hoiboy.uk>` → click **make default**
2. Under **When replying to a message:** - pick **Reply from the same address the message was sent to**

The default-default ensures any new compose starts From: `hello@hoiboy.uk` (no dropdown click needed each time). The reply-from-same-address ensures replies to mail received at `hello@hoiboy.uk` go out From: `hello@hoiboy.uk` automatically.

Optional but recommended:

3. Under **Sender information** (if shown) - pick **Show this address only (hello@hoiboy.uk)** to suppress any "sent by hoiboyuk@gmail.com" annotation in clients that respect it.

#### Step I-6 - Round-trip test

This proves the entire stack - inbound + outbound + DKIM signing - under real-world load.

1. From your phone or any non-Gmail account, send TO `hello@hoiboy.uk` (subject and body anything)
2. Wait ~30 sec - should arrive in `hoiboyuk@gmail.com` Gmail inbox
3. **Reply** from Gmail. The From: dropdown should auto-show `hello@hoiboy.uk` (default + reply-from-same-address combined)
4. **Send** the reply
5. **Check** the external account - reply should appear From: `hello@hoiboy.uk`, no "via gmail.com" or "via brevo.com" annotations

For full verification, "Show original" the received reply on the external side and confirm:
- `signed-by: hoiboy.uk` (DKIM PASS - proves outbound DKIM signing works)
- `mailed-by: smtp-relay.brevo.com` (proves it went through Brevo, not via Gmail's own SMTP)
- TLS encrypted in transit
- No `Sender:` header revealing `hoiboyuk@gmail.com`

If any check fails, debug at https://www.mail-tester.com - send a test, get a 9/10+ score, fix anything that drops points (typically SPF alignment if you forgot to merge include:spf.brevo.com into the existing record, or DKIM if the CNAMEs aren't propagating).

## Newsletter / marketing lane (issue #56)

Everything above this section is the TRANSACTIONAL lane (`/v3/smtp/*`). The blog's
footer subscribe form uses the MARKETING lane (`/v3/contacts/*`) instead. Same
account, same daily allowance: two separate APIs, one budget.

### Recorded ids

Filled in during Phase 0 of issue #56. **Nothing in this table is read by any code.**
A value recorded here is documentation; the runtime gets its own copies as Pages
variables (next subsection). Recording an id here and stopping is the exact defect
that would make every submission fail.

| Field | Value |
|---|---|
| newsletter list id | `4` |
| newsletter folder id | `3` |
| DOI template id | `7` |
| Bitwarden item (API key) | `brevo-hoiboy-uk-pages-api` |
| unsubscribe page id (blog-priv#81) | `69fde04c25095576dc311f46` |
| Bitwarden item (campaign key, blog-priv#81) | `brevo-hoiboy-uk-campaign-api` |

Unlike the rest of this table, the unsubscribe page id IS read by code:
`scripts/send_newsletter.py` sets it on every campaign as `unsubscriptionPageId`. It
is not a credential (it grants nothing without the API key) and it is validated by
the API, so a page deleted in the dashboard fails the send loudly rather than
reverting to a provider default. Measured: a real id returns 201, a well-formed but
non-existent one returns 400 `invalid_parameter` "Unsubscription page id does not
exist". Read it from the dashboard URL when editing the page.

`unsubscriptionPageId` is **request-only**: the live spec carries it in the POST and
PUT `requestBody` and in no response schema at all, so `GET /v3/emailCampaigns/{id}`
omits it for every campaign, set or unset. A read-back therefore cannot confirm the
pin took, and a check written as `campaign["unsubscriptionPageId"] == PAGE_ID` fails
permanently while looking like a genuine defect. The create-time 400 described above
is what proves the id was accepted; the unsubscribe URL in a delivered email is the
only end-to-end oracle.

**Brevo's default unsubscribe page shipped with a duplicated merge field**, rendering
the contact address twice as `<address><address>`. Its source read
`<strong>{email}</strong>{email}`, with the tags showing as literal text. The page
body is editable in the dashboard, so it was fixed there rather than worked around.
Worth knowing that this is the page a leaving reader sees, and that it is content the
operator owns rather than provider chrome that has to be tolerated.

The list is named `hoiboy.uk newsletter`. `POST /v3/contacts/lists` requires both
`name` and `folderId`, so the folder is created first.

The operator's new-subscriber email comes from the `listAddition` webhook
(`functions/api/brevo-webhook.js`, see "The new-subscriber alert is a WEBHOOK" below),
not from a dashboard automation. Measured 2026-10-15: six list additions on probe
aliases each produced exactly one email to `hoiboyuk@gmail.com`, every one the
webhook's alert, and no other email arrived.

### Runtime bindings (Cloudflare Pages, hoiboy-uk project)

`functions/api/subscribe.js` fails loud with a 500 if any of these three is absent,
and it checks them per name, so a deploy carrying two of three does not pass.

| Variable | Kind | Source |
|---|---|---|
| `BREVO_API_KEY` | secret | the Bitwarden item above |
| `BREVO_LIST_ID` | plaintext | newsletter list id |
| `BREVO_DOI_TEMPLATE_ID` | plaintext | DOI template id |

### The DOI call

`POST /v3/contacts/doubleOptinConfirmation` takes `email`, `includeListIds`,
`templateId` and `redirectionUrl`. Brevo sends the confirmation email and only adds
the contact to the list once the link is clicked, so the call creates no confirmed
subscriber on its own. `redirectionUrl` is `/newsletter/confirmed/`; the form's own
303 goes to `/newsletter/check-inbox/`, because at that point the address is still
unverified.

The Function also sends `CONSENT_VERSION` and `CONSENT_TIMESTAMP` as contact
attributes. The Privacy Notice states that pair is stored, so they are what make the
claim true and what discharges the Article 7(1) burden of proving consent.

**Both attributes must be CREATED on the account before the first signup, or Brevo
silently discards them.** Brevo does not reject a contact carrying an attribute the
account has never defined. It accepts the write, answers `201`, and stores only the
attributes it already knows. Measured on this account on 2026-08-05: posting
`{FIRSTNAME, CONSENT_VERSION, CONSENT_TIMESTAMP}` returned `201` and read back as
`{"FIRSTNAME":"Probe"}` alone. Nothing in the Function logs would have shown it, so
every subscriber would have looked correctly recorded while the consent evidence the
Privacy Notice promises went nowhere.

Create them once, as `text`:

```bash
for a in CONSENT_VERSION CONSENT_TIMESTAMP; do
  curl -sS -X POST "https://api.brevo.com/v3/contacts/attributes/normal/$a" \
    -H "api-key: $BREVO_API_KEY" -H 'content-type: application/json' \
    -d '{"type":"text"}'
done
```

`text`, not `date`. Brevo's `date` type is `YYYY-MM-DD`, and `subscribe.js` sends a
full `toISOString()` instant, so a `date` attribute would drop the time and leave the
consent record accurate only to the day. Verify with a round trip, not with the `201`:

```bash
curl -sS "https://api.brevo.com/v3/contacts/<address>" -H "api-key: $BREVO_API_KEY" | jq .attributes
```

### A DOI template needs TWO things the API docs never put side by side

`POST /v3/smtp/templates` creates the DOI template fine. What it will not tell you is
that a DOI template is defined by two properties at once, and missing either one
produces the same unhelpful error:

```
POST /v3/contacts/doubleOptinConfirmation  ->  400
{"code":"invalid_parameter","message":"An active DOI template does not exist"}
```

The two properties:

1. **`"tag": "optin"`** on the template. This is what registers it as the account's
   DOI template. Nothing in the v3 spec's `createSmtpTemplate` body mentions it, and
   the `tag` field's own description is the generic "Tag of the template".
2. **`{{ doubleoptin }}`** as the confirmation link. Lowercase, one word, no `Url`
   suffix, and NOT `{{ params.DOIurl }}`.

`{{ params.DOIurl }}` is a different tag for a different job: it is the page the
reader lands on AFTER clicking, which the API call supplies as `redirectionUrl`.
Using it as the button href produces a template that looks correct, that the API
reports as `doiTemplate: true`, and that the DOI endpoint still rejects.

Measured 2026-08-05, in this order:

| Template state | `doiTemplate` | DOI call |
|---|---|---|
| `{{ params.DOIurl }}`, no tag | false | 400 |
| `{{ doubleOptinUrl }}`, no tag | true | 400 |
| created new with `{{ doubleOptinUrl }}`, no tag | true | 400 |
| **`{{ doubleoptin }}` + `"tag": "optin"`** | **true** | **201** |

The third row is the important one: `doiTemplate: true` is NOT sufficient, so that
flag cannot be used to check your own work. The only trustworthy check is firing the
call and getting a `201`.

**UNVERIFIED until the issue #56 AC 0.5 live probe**: the exact `code` string Brevo
returns when the contact is already on the list. The Function matches it loosely and
logs the raw code on every non-2xx, so the probe will show the real value in the
Function logs. Record it here once observed.

### The new-subscriber alert is a WEBHOOK, and Automations is a dead end

The operator wanted an email whenever someone subscribes. Brevo's Automations product
does that in the dashboard, but it has **no API at all**: the v3 spec mentions
"automation" 37 times and "workflow" 27, and not one of them is an endpoint. They are
all read-only account metadata (`marketingAutomation` status and tracker id). A
dashboard workflow is also un-reviewable, un-testable, and cannot be handed to a
client as a script, which is what this runbook exists to be.

Webhooks DO have endpoints, so the alert is ordinary code:
`functions/api/brevo-webhook.js`, registered with:

```bash
curl -sS -X POST "https://api.brevo.com/v3/webhooks" \
  -H "api-key: $BREVO_API_KEY" -H 'content-type: application/json' \
  -d '{"url":"https://hoiboy.uk/api/brevo-webhook?token=<BREVO_WEBHOOK_TOKEN>",
       "description":"new-subscriber alert","events":["listAddition"],"type":"marketing"}'
```

It also fires on the right event. `listAddition` happens when Brevo ADDS the contact,
which under double opt-in is the confirmation click, so form-spam bots that never open
a mailbox raise nothing. Alerting from inside `subscribe.js` instead would fire at
submission and count exactly those bots.

#### The trap: the enum you subscribe with is not the name you receive

`POST /v3/webhooks` takes camelCase **`listAddition`**. The payload Brevo then
DELIVERS carries snake_case:

```json
{"id":"xxxxxx","email":"a@example.com","event":"list_addition",
 "key":"xxxx","list_id":[4],"date":"2020-10-09 00:00:00","ts":1604937111}
```

Match only the name you subscribed with and every real delivery is silently ignored.
That shipped here and swallowed the first live signup: the contact confirmed, landed
on the list, and the operator got nothing, because the handler answered `200 Ignored`.
Watch BOTH spellings, and log the event name on the ignore path so a future rename is
diagnosable from the logs rather than from an absence of alerts.

#### Authentication, and why the endpoint is deliberately boring

Brevo does not sign webhook calls. There is no HMAC header, so the URL itself is the
credential and carries a token checked against `BREVO_WEBHOOK_TOKEN` in
length-then-constant-time. Anyone who learns the URL can forge an alert, which is why
the endpoint does little: send a fixed-shape email to one hard-coded address, and,
for an AGIT delivery (#65), read that contact, write `AGIT_WELCOME_SENT` and send the
welcome email. A forged call can therefore at most alert the operator, or send the
welcome to a contact that signed up for it and has not had it: the contact read, not
the payload, decides who gets an invite (see "AGIT membership lane" below). It never
echoes attacker-supplied text anywhere but into the alert, HTML-escaped.

#### The unsubscribe footgun, and the self-heal

Brevo attaches an unsubscribe link to these alerts and Gmail renders it beside the
sender name. One click puts the OPERATOR's address on the transactional blocklist and
every future alert is refused. Since the endpoint answers `200` regardless (so Brevo
does not retry against the shared cap), the alerts would just stop: no error, nothing
to notice except an eventual suspicion that nobody has subscribed lately.

On any non-2xx the handler now unblocks the operator address and retries once:

```
DELETE /v3/smtp/blockedContacts/{email}   # idempotent; 404 = was not blocked
```

Deliberately NOT gated on matching Brevo's blocked-recipient error string, because
that string is unverified and pattern-matching an unverified message already cost this
Issue an afternoon. A recovered send logs `alert-recover`, not `alert-send`.

Root cause of the link itself is unfixed: `hoiboyuk@gmail.com` is Brevo contact id 1
on list 2, a May onboarding artefact. Removing it from that list would probably stop
the link, but that is operator data and it is UNVERIFIED that contact membership is
what triggers it.

### The 300/day cap is shared, and this lane spends it two at a time

The free tier's 300 outbound emails/day covers every lane. Each newsletter signup
costs two sends: one double opt-in email, one operator alert. An AGIT signup costs
three: the confirmation, the welcome and one alert (one webhook delivery per confirm,
measured in "What the probes measured" below). So the cap is exhausted at roughly
**150 newsletter signups, or 100 AGIT signups, in a day**, and that is the point where the Cal.com
transactional path starts competing for the same allowance rather than the newsletter
simply throttling itself.

At the volume a personal blog gets this never bites. It is written down because the
failure mode is silent from the reader's side: they submit, and the confirmation email
they are waiting for is the one that does not send. The Function answers a Brevo 429
with a 503 and no retry loop, deliberately, because retrying against a shared cap is
the worse failure.

### Campaign template voice guard, and the vacuity that made a gate necessary

The campaign email template lives at `layouts/_partials/newsletter/email.html` (blog-priv#81
D-3 puts it under `layouts/` so the em-dash sweep covers it). Its operator-facing copy is
wrapped in `<!-- iamhoi -->` regions so the marker-driven voice guard reads it.

That guard alone is not enough, and the reason is worth writing down because the failure is
invisible. `check-ai-writing-tells.py` does open the file (`.pre-commit-config.yaml` selects
`layouts/.*\.html`, and its scan suffixes include `.html`), but it is marker-driven and
**default-SKIP**. Measured by mutation, both directions: a banned word placed inside a marker
region exits 1, and the same word placed outside one exits 0. So deleting the markers does not
make the guard object that the copy is now unprotected. It makes the guard scan nothing and
print OK. The gate goes vacuous rather than absent, which is harder to notice, because the
green tick still appears.

`check-iamhoi-wrapping.py` cannot cover the gap either: it accepts only `.md` files and raises
`SystemExit(2)` on anything else, and its pre-commit selector is scoped to `content/`.

So **iamhoi marker enforcement** for this template is carried by its own gate,
`scripts/check_newsletter_template.py`, wired as the `check-newsletter-template` pre-commit
hook and unit-tested in CI. It asserts the markers are present and balanced, and floors the
rest of the template's construction contract (table layout, 600px column, literal accent, every
`font-family` ending in a generic family, no CSS custom properties or flex/grid, and no
Go-template action, since Hugo parses this file and a raw double-curly Brevo merge tag in it
fails the whole site build).

### NEVER delete a campaign that has sent anything, including a test

**Deleting a campaign breaks the unsubscribe link in every email already delivered from
it.** The unsubscribe URL Brevo generates is bound to the campaign id. Delete the
campaign and the link 404s on a "SendinBlue email error" page whose error text reads
`campaign not found`.

Learned the hard way during blog-priv#81, at zero cost because the only recipient was
the operator. Four superseded DRAFTS (13 to 16) were deleted to keep the account tidy
after each round of layout review. Every one of them had already test-sent a copy that
was still sitting in the operator's inbox, and every one of those copies lost its
unsubscribe link the moment its campaign went. Clicking one is how it surfaced.

The mistake was reasoning about the drafts and forgetting the mail. A campaign is not
just a record in the dashboard; it is the thing a delivered email keeps pointing back
to, for as long as that email exists in someone's mailbox. "Superseded" describes the
draft. It does not describe the mail.

On a real send this is not tidiness, it is a compliance breach:
`content/legal/privacy/index.md, the newsletter How to withdraw bullet` promises subscribers an unsubscribe link, and UK
PECR requires the mechanism to keep working. Deleting a sent campaign silently revokes
it for every recipient at once, with nothing turning red.

**The rule: a campaign that has sent anything is permanent.** Delete only a draft that
has never had `sendTest` or `sendNow` called on it. When a review round supersedes a
draft, leave the old one alone and let it accumulate; a stale draft costs nothing, and
the API's own listing makes them easy to tell apart. `scripts/send_newsletter.py` never
deletes a campaign and must not learn how.

### `sendNow` is assumed to have no recall path, and that assumption is deliberate

`scripts/send_newsletter.py` treats `POST /v3/emailCampaigns/{id}/sendNow` as **irreversible**.
**No recall path is assumed to exist.** Once that call returns 204 the campaign is gone to the
list, and nothing in this repo will try to pull it back.

A `cancel` value does exist in the `PUT /v3/emailCampaigns/{id}/status` enum, alongside
`suspended`, `archive`, `sent`, `queued` and the rest. What the spec does not say anywhere is
that it stops a send already in flight. It reads as a state transition for a campaign that is
scheduled or queued, which is a different thing from one that has fired.

The gap was left unmeasured on purpose. Establishing whether `cancel` intercepts a live send
means firing the exact irreversible send the whole approval gate exists to prevent, at a real
list, and then racing it. The cost of being wrong is subscribers receiving something the
operator had not approved. Assuming there is no undo is both the safe reading and the cheap
one, and it costs nothing: the recall mechanism is everything that happens *before* the call.
The draft, the review copy, the confirmation value and the content fingerprint are the undo.

Trigger to revisit: Brevo documenting the semantics explicitly, or a throwaway list built for
the purpose (its own contacts, none of them real) where the experiment can be run without
anyone receiving anything they did not ask for.

## AGIT membership lane

The AGIT Events Signup page (`/community/asians-gingers-in-tech/join/`, issue #65) posts to
the same `subscribe.js` with `audience=agit`. Brevo sends the AGIT confirmation email;
on the confirm click it adds the contact to the AGIT list and fires the same
`listAddition` webhook, and `brevo-webhook.js` sends the welcome email with the
WhatsApp invite once. Same account, same 300/day allowance as the other lanes.

### Recorded ids (AGIT)

Like the newsletter table above, nothing here is read by code; the runtime has its own
copies as Pages bindings.

| Field | Value |
|---|---|
| AGIT members list id | `6` |
| AGIT confirmation (DOI) template id | `27` |
| AGIT welcome template id | `28` |

The four contact attributes, created as `text` before the first signup (Brevo silently
drops an attribute the account has never defined, see "The DOI call" above):
`AGIT_CONSENT_VERSION`, `AGIT_CONSENT_TIMESTAMP` (written by the form),
`AGIT_WELCOME_SENT` (written by the webhook just before the welcome send) and
`AGIT_LEFT` (the date a member left; the note that they left).

Both templates are built from committed sources, `docs/email-templates/agit-confirm.html`
and `docs/email-templates/agit-welcome.html`, uploaded with every html comment removed
by `scripts/newsletter_render.py` `strip_comments`. Brevo trims leading and trailing
whitespace and otherwise stores the HTML as sent: on the 2026-10-15 re-upload the read-back
`htmlContent` equalled `strip_comments(<source>).strip()` for both, and was two bytes
shorter than the untrimmed source (one newline at each end). Compare with `.strip()`
on both sides. Edit the source, re-upload it with `PUT /v3/smtp/templates/<id>`,
and read it back. Brevo deletes a template only after `PUT isActive:false` (a DELETE on
an active one answers 405 "Only inactive templates can be deleted").

### Bindings (Cloudflare Pages, Production)

| Variable | Kind | Read by | Value |
|---|---|---|---|
| `AGIT_LIST_ID` | plaintext | `subscribe.js`, `brevo-webhook.js` | AGIT members list id; must differ from `BREVO_LIST_ID` |
| `AGIT_DOI_TEMPLATE_ID` | plaintext | `subscribe.js` | AGIT confirmation template id; must differ from `BREVO_DOI_TEMPLATE_ID` |
| `AGIT_WELCOME_TEMPLATE_ID` | plaintext | `brevo-webhook.js` | AGIT welcome template id |
| `AGIT_WHATSAPP_INVITE_URL` | secret | `brevo-webhook.js` | the WhatsApp community invite link |

`subscribe.js` checks the first two only for an AGIT signup, so a missing one fails
AGIT signups loudly and leaves the newsletter working. An `AGIT_LIST_ID` equal to the
newsletter list is refused, because it would put every member on the newsletter
without consent.

### Why the invite link is a secret passed as a template param

The public link is how the spam bots got in, so it lives in exactly one place: the
`AGIT_WHATSAPP_INVITE_URL` Pages secret. The webhook passes it as the welcome
template's one param, `params.INVITE_URL`. It is never in the repo
(`tests/test_no_whatsapp_invite_links.py` fails the build on one), a Brevo template, a
contact attribute, a log line or the operator alert. Brevo's own send logs see it, as
they see every email body, and so does its click tracking when links are tracked (see
the href result below).

### What the probes measured

Stage 1 (2026-10-14): a double opt-in for a contact ALREADY on the newsletter list
answers 201 with `includeListIds [4]` and 204 with `[4, <new list>]`, and the
confirmation email is delivered in both cases; a second `optin`-tagged template works
when named by `templateId`, and template 7 keeps working beside it; an unconfirmed
DOI address is not a contact (GET answers 404) until the click.

Phase 0 (2026-10-15), with plus-aliases of the operator's inbox:

existing-contact DOI attributes: applied on the confirm click, existing subscribers
included. Aliases 1 and 2, already on list 4, got the AGIT DOI with `includeListIds`
[AGIT] and [4, AGIT] plus the two AGIT attributes. Before the click both read back
`listIds` [4] with no AGIT attributes; after it, [4, 6] with both. So the DOI payload
alone carries the record and `subscribe.js` makes no extra call.

deliveries per two-list confirm: one. Alias 3 (never a contact) confirmed a [4, AGIT]
DOI and produced exactly one webhook alert, its `List:` line reading `4, 6`; aliases 1
and 2 produced one each too. So the webhook has no settle step.

Welcome button href: a Brevo click-tracking redirect (`*.r.bh.d.sendibt3.com`, a 302 to
the real URL), not the direct link. Clicking it opened the stand-in page, and Brevo's
click log records the destination, so Brevo's click tracking does see the invite link.

Attribute write and clear: a `PUT` of `AGIT_WELCOME_SENT` reads back at once and again
2 s later. A `PUT` of `""` removes the attribute (the next GET no longer lists it).
The webhook's exact marker body, `AGIT_WELCOME_SENT` plus `AGIT_LEFT: ""`, returns 204
on a contact that never had `AGIT_LEFT` (a first-time member: the marker is set) and on
one that has it (a member re-joining: `AGIT_LEFT` is gone on the next GET). Measured
2026-10-15 on a throwaway contact on no list, deleted afterwards (404).
Removing a contact from the AGIT list and adding it back by API fires `listAddition`
(one more alert). That event carries `email` as an array of address strings, not the
string a confirm click sends (Brevo's sample shows a string): measured 2026-10-16, when
the re-add made the webhook fail with `FAILED (TypeError)` until 5f6065f took the
addresses one by one. After the fix the same re-add reads "already sent (skipped)" and
sends no second welcome.

### Resend a welcome

When an alert says `AGIT welcome email: FAILED (...)` or `NOT sent (...)`:

1. For `NOT sent (missing <name>)`, fix that binding and redeploy first (see "Bindings"
   above). With `AGIT_LIST_ID` missing, every member confirmed meanwhile is on the AGIT
   list without `AGIT_WELCOME_SENT`; resend to each.
2. Check they did not get it already: `GET /v3/contacts/<email>`. If `AGIT_WELCOME_SENT`
   is set, look for a delivered welcome (template id above) in
   `GET /v3/smtp/statistics/events?email=<email>`. If one was delivered, stop: a FAILED
   contact read on a later delivery says nothing about the first welcome.
3. Clear the member's `AGIT_WELCOME_SENT`: `PUT /v3/contacts/<email>` with
   `{"attributes":{"AGIT_WELCOME_SENT":""}}` (an empty string removes it).
4. Remove the contact from the AGIT list, then add it back (`POST
   /v3/contacts/lists/<AGIT list id>/contacts/remove`, then `.../contacts/add`). The
   re-add fires `listAddition`, and the webhook sends the welcome. Add one contact per
   call, even when resending to several: the webhook does all of one event's work inside
   Cloudflare's 30 s `waitUntil` limit, and each address can take up to three 5 s Brevo
   calls, so a many-address add in one call can be cut off before every welcome is sent.
5. Check the next alert says `AGIT welcome email: sent`.

A member who clicked Brevo's unsubscribe link on an AGIT email is on the transactional
blocklist and cannot be resent to. Ask them to email `hello@hoiboy.uk`; never unblock
them from here (the webhook's self-heal unblocks only the operator's own alert address).

Leaving AGIT is documented once, in `docs/runbooks/agit-erasure.md` "Member leaves AGIT".

### Invite-link reset

Every invite-link reset = reset the link in WhatsApp, update the
`AGIT_WHATSAPP_INVITE_URL` secret in Cloudflare Pages, then redeploy, because a secret
change only takes effect on the next deployment. Until the redeploy, new members get
the old (dead) link. Send one test signup afterwards and check the button opens the
community.

## Campaign lane (blog-priv#81)

The lane that sends a published blog post to the newsletter list. Separate from the
transactional lane above, and separate again from the double-opt-in lane, though all
three spend the same daily allowance.

### The key

`scripts/send_newsletter.py` reads `BREVO_CAMPAIGN_API_KEY` from the environment and
nowhere else. It lives in Bitwarden item `brevo-hoiboy-uk-campaign-api`. It never goes
in a tracked file, a commit message, or `params.toml`: a Pages Function can read an env
binding, but this script is run by hand from a laptop, so the environment is the whole
story.

The name is chosen, not incidental. `scripts/check-public-repo-secrets.py:181` matches
on `password|passwd|secret|token|api_?key|auth_?key|credential|seller_id|account_id`, so
a shorter `BREVO_CAMPAIGN_KEY` would match none of them and create a scanner blind spot
in a public repo.

### The sender and the review inbox

Since #67 (2026-11-28) every bulk email, the blog newsletter and AGIT updates alike, goes
from `Hoi Boy <newsletter@hoiboy.uk>`, Brevo sender 3, with reply-to the same address. The
Fastmail catch-all delivers replies to the hello@hoiboy.uk inbox. hello@ (sender 2) stays
for one-to-one mail and the AGIT sign-up welcome.

Since #68 (2026-11-28) every email from this Brevo account shows the name "Hoi Boy":
senders 2 and 3, the double opt-in and AGIT welcome templates (7, 27, 28), the operator's
pre-call brief (template 6) and the operator alert in `functions/api/brevo-webhook.js`. The
blog sender passes sender 3 by id, so Brevo fills in the stored name. A new sender, template
or campaign uses "Hoi Boy" too.

The one exception is consulting clients: they hear from "Hoi Ung". Templates 1 to 5 (the
Cal.com booking confirmation, 24 hour and 1 hour reminders, reschedule and cancellation)
carry that name in their own sender, and so does any new email to a consulting client.

The review copy goes to the operator's own test inbox. That address is private and this
repo is public, so `--prepare` reads it from `NEWSLETTER_REVIEW_ADDRESS` and accepts it
only when its SHA-256 matches `REVIEW_ADDRESS_SHA256` in the script; unset or different
stops the run before any Brevo call. On the operator's machine the value lives in
`~/.config/hoiboy-uk/newsletter.env` (mode 600). Export it for the command, beside the key:

```bash
set -a; . ~/.config/hoiboy-uk/newsletter.env; set +a
export BREVO_CAMPAIGN_API_KEY="$(bw_get brevo-hoiboy-uk-campaign-api)"  # secret-allow (BW retrieval)
python3 scripts/send_newsletter.py --slug <slug> --prepare
```

A new review inbox is a reviewed change: its digest replaces `REVIEW_ADDRESS_SHA256`, and
the pinned-literals test in `tests/test_send_newsletter.py` moves with it.

### The sequence

1. `--prepare` renders the post, creates the campaign as a **draft**, sends a review
   copy to the review address only, and mints a one-time confirmation value.
2. The operator reads that copy in a real mail client.
3. `--send --confirm <value>` re-reads the live campaign, checks it is still a draft and
   still matches what was reviewed, and only then calls `sendNow`.

Two fingerprints guard the gap between review and send, because they catch different
things. One compares the re-rendered post, catching an edited POST. The other compares
what the provider stored, catching an edited CAMPAIGN. The second was added after
writing a subject marker straight onto a draft through the API and watching the gate
raise no objection: the post still matched, so the post fingerprint still matched, and
the campaign that would have gone out carried a subject nobody had approved.

### Where the gate keeps its memory

The sequence above spans three separate runs of the script, so something has to remember
what happened between them. That something is `.newsletter-state.json` at the repo root
(`scripts/send_newsletter.py:70`). It is gitignored (`.gitignore:68`), which is correct,
because it holds a live confirmation value and a record of who has been mailed.

It carries four keys: `version`, `pending`, `sent`, and `audit`. `pending` holds the
minted confirmation and both fingerprints between `--prepare` and `--send`. `sent` is the
send-once record, and it is checked twice, once in `prepare` (line 659) and again in
`send` (line 730), so a post that has gone out cannot be queued or sent a second time.
`audit` is the append-only trail of what the script did and when.

Two consequences worth knowing before you rely on it.

A version mismatch makes the script refuse rather than guess (line 267). The reasoning is
in the code: the record of which posts have already gone out is the one thing you cannot
reconstruct by looking at the repo, so a wrong guess mails somebody twice.

More importantly, **send-once lives entirely in this one untracked file on one laptop**.
Delete it and the script no longer knows that anything was ever sent. `--send` still fails
safe after the loss, because the confirmation it needs is gone with it. `--prepare` does
not: it will happily mint a fresh token for a post that already went out. Making
send-once independent of a single machine needs a server-side check against the campaign
names Brevo already holds, which is a recorded follow-up rather than something this lane
does today. Until then, treat the file as the operational record it is.

### Two different meters, and neither is the one you would guess

**Test sends are capped at 50 per day.** The spec states it in an easy place to miss,
inside the `emailTo` field description of the `sendTestEmail` schema rather than on the
endpoint: "You can not send more than 50 test emails per day".

**A test send costs zero credits.** Measured across roughly a dozen of them on the free
plan, `GET /v3/account` reported `credits: 300` immediately before and `300` immediately
after, every time. So the two limits are genuinely independent: review copies are
throttled by a daily count, not by the send allowance, and iterating on a template
during one session costs nothing from the 300/day that real subscriber mail draws on.

Worth pairing with the fact that `testSent` is **not** a delivery signal (it read `false`
on campaigns that had demonstrably arrived), and campaign test sends do not appear in
`/v3/smtp/statistics/events` at all. There is no API-side confirmation that a review copy
landed. The inbox is the only oracle, which is why the acceptance criteria demand a real
screenshot rather than a status code.

### The free plan appends no footer at all

Measured, not assumed, because the answer decided whether the registered postal address
had to be published. A real `sendTest` on the free plan arrived carrying **no provider
footer whatsoever**: no Brevo branding, no "sent with", no injected postal address. The
only footer is the one the template sets explicitly.

That matters twice. It means the campaign controls its own legal footer, and it means
the earlier worry about a free-plan Brevo badge forcing an upgrade was unfounded.

Note that an empty string is not the way to express "no footer". `"header": ""` is
rejected with `400 missing_parameter`, symmetrically for `footer`. A zero-height `<div>`
is what actually works.

### `sendNow` cancellability

Assumed to have no recall path, deliberately unmeasured. Full reasoning in "`sendNow` is
assumed to have no recall path, and that assumption is deliberate" above; it is not
repeated here.

## Rotation cadence

Brevo does **not** offer built-in TTL on API or SMTP keys (Cloudflare does; Brevo doesn't). Rotation is calendar-driven.

| Credential | Default rotation | Rotation procedure |
|---|---|---|
| API key | 90 days | Generate new key in Brevo UI → update BW item → update Worker secret binding (`wrangler secret put BREVO_API_KEY`) → revoke old key |
| SMTP key | 90 days | Generate new key → update BW item → update Gmail Send-as SMTP password (UI: Settings → Accounts → Send mail as → edit) → revoke old key |
| MCP key | n/a (not currently used) | If activated later, same 90-day cadence |

**Calendar reminders are mandatory** - Brevo won't email you about expiring keys. Set 90-day calendar reminder when a key is generated.

**On rotation: 10-day buffer.** Generate new key, update consumers, verify everything works, THEN revoke old. Don't revoke first and risk email outage during cutover.

## Bitwarden retrieval pattern (consistent across all our credential runbooks)

```bash
# Once per session:
echo -n "<BW_SESSION token from `bw unlock --raw`>" > /tmp/.bw-session
chmod 600 /tmp/.bw-session

# Per command:
export BW_SESSION="$(cat /tmp/.bw-session)"
source ~/DevProjects/lab-ops/scripts/utils/bw-helpers.sh
bw sync >/dev/null 2>&1  # MANDATORY for fresh items (Bitwarden cache invalidation)
export BREVO_API_KEY="$(bw_get brevo-hoiboy-uk-worker-api)"  # secret-allow (BW retrieval, not a literal secret)
```

The `bw sync` is non-optional for items created in the same session - without it, `bw_get` returns "item not found" misleadingly. Captured as auto-memory `feedback_bw_sync_required_for_fresh_items.md`.

## Execution evidence - 2026-05-08

| What | Value |
|---|---|
| Brevo account | `hoiboyuk@gmail.com` (free tier) |
| Domain | `hoiboy.uk` - authenticated + verified via API |
| Sender | `Hoi <hello@hoiboy.uk>` - id 2, active, SPF + DKIM passing |
| API key | `xkeysib-...` (89 chars) - BW: `brevo-hoiboy-uk-worker-api` |
| SMTP key | `xsmtpsib-...` (90 chars, Standard variant) - BW: `brevo-hoiboy-uk-smtp` |
| SMTP login | `aaa99a001@smtp-brevo.com` (Brevo-issued, NOT account email) |
| Templates pushed | 6 transactional templates (IDs 1-6) - Hoi-voice, mapped to Cal.com booking lifecycle. Saved at `/tmp/brevo-template-ids.json` |
| First test send | 2026-05-08 13:49 UTC - `messageId: <202605081349.74248579397@smtp-relay.mailin.fr>` - delivered to `hoiboyuk@gmail.com` From `Hoi <hello@hoiboy.uk>` |
| Rotation reminder | 2026-08-06 (90 days, both keys rotate together) |

### The 6 templates pushed

| ID | Name | Trigger (Cal.com event) | Recipient |
|---|---|---|---|
| 1 | A - Booking confirmation | `BOOKING_CREATED` | Attendee |
| 2 | B - 24h reminder | cron: 24h before event | Attendee |
| 3 | C - 1h reminder | (dormant - Worker does NOT fire) | Attendee |
| 4 | D - Reschedule confirmation | `BOOKING_RESCHEDULED` | Attendee |
| 5 | E - Cancellation acknowledgement | `BOOKING_CANCELLED` | Attendee |
| 6 | Operator - 2 hour pre-call brief | cron: 2 hours before event | Operator (`hello@hoiboy.uk`) |

**Note on cadence iteration**: template 6 was originally drafted at T-15min ("starting in 15 min" framing), bumped to T-30min, then T-1h, settled at **T-2h** (2026-05-08 design iteration with the host). Template subject + body were PUT-updated each time via `PUT /v3/smtp/templates/6` with `{subject, htmlContent}` in body - confirms Brevo's PUT endpoint accepts partial updates (other fields like `replyTo`, `sender`, `templateName` preserved). Template 6 also gained a `distinct_roles` line in body when the Cal.com event-type added the matching booking field 2026-05-08.

The Worker (Path B in `docs/cal-eu-setup.md`) will consume these template IDs.

## Lessons learned (the things that cost real time)

1. **`/v3/smtpTemplates` does NOT exist.** The correct path is `/v3/smtp/templates` (with slash). Brevo's older Sendinblue v3 API used the camelCase path; v3 in 2026 uses slash-separated. Sweep with multiple variants when in doubt - `404 Invalid route/ method passed` is the diagnostic signal that you have the wrong path.
2. **Domain authentication does NOT auto-validate just because DNS records exist.** Brevo needs the explicit "authenticate" trigger (UI button OR `PUT /v3/senders/domains/{domain}/authenticate`). DNS is necessary but not sufficient.
3. **Sender registration is required even with domain auth.** `POST /v3/senders` is non-optional. Without it: `Sender is invalid / inactive` on every send.
4. **Brevo SMTP login is NOT your account email.** It's a Brevo-issued generated address `aaaXXXXXX@smtp-brevo.com` shown on the SMTP tab. The runbook in `docs/email-routing-setup.md` originally said "your Brevo account email" - that was wrong (or Brevo changed it), corrected 2026-05-08.
5. **API key vs SMTP key vs MCP key are three different credentials.** The dashboard offers all three on adjacent buttons. Be deliberate about which you generate. Length: API key ≈ 89 chars, SMTP key (Standard) ≈ 90 chars - close enough to be confused on visual inspection.
6. **MCP server keys are for steady-state Claude Code integration**, not one-shot setup. Skip them unless you're actively using Brevo from Claude Code on a recurring basis.
7. **`bw sync` after creating fresh BW items is non-optional.** Otherwise `bw_get` returns "item not found" misleadingly even though the item exists.
8. **Cloudflare Workers cannot speak SMTP.** No raw socket support in the runtime. Workers use the HTTP API; Gmail Send-as uses SMTP. We need both keys for Path B.
9. **Brevo templates use `{{ params.X }}` substitution on the server.** Don't double-substitute on the Worker side. Pass raw user data, let Brevo render.
10. **Empty params render as blank, not error.** During the first test send, `meeting_url` was not passed and the line "Google Meet:" rendered with nothing after the colon. Brevo doesn't fail the send; it just leaves the placeholder empty. Worker must always pass all expected params, or templates need defensive defaults.
11. **Reply-To defaults to the Brevo account email, NOT the From: address.** Hit this 2026-05-08: first test send had `from: Hoi <hello@hoiboy.uk>` but `reply-to: hoiboyuk@gmail.com`. For brand-grade outbound, Reply-To MUST match From - leaks the operator's personal Gmail otherwise. Fix: either set `replyTo` per-template via `PUT /v3/smtp/templates/{id}` body `{"replyTo":"hello@hoiboy.uk"}`, or set `replyTo` per-send in `POST /v3/smtp/email`. We patched all 6 templates with the correct Reply-To. Worker should also set `replyTo` defensively in case template defaults change.

12. **Gmail Send-as auto-fills the WRONG SMTP server.** It reads MX records and pre-populates `route3.mx.cloudflare.net` (Cloudflare Email Routing's inbound MX). Cloudflare's MX is inbound-only - it cannot send. You MUST override to `smtp-relay.brevo.com`. Same gotcha for Username field: Gmail pre-fills just `hello` (local part of address being added), not the actual SMTP login.
13. **Gmail "Treat as alias" semantics are widely misunderstood.** The right value depends on whether the send-as address represents the SAME PERSON or a delegated identity. For solo-operator brand emails (`hello@hoiboy.uk` IS Hoi): TICK. For "assistant sends on behalf of CEO" patterns: untick. The "via" annotation is controlled by DKIM alignment, NOT by this checkbox - earlier draft of this runbook had this wrong, corrected 2026-05-08.
14. **Three Reply-To controls exist, all need consistent values.** (a) Gmail Send-as Reply-To field, (b) Brevo template `replyTo` field, (c) Brevo per-send `replyTo` override. All three must point to `hello@hoiboy.uk` (or be left blank where blank means "use From"). Putting the personal Gmail in any of them leaks the operator address. Document explicitly when teaching this pattern to clients - it's the single most error-prone deliverability config.

### Reply-To override pattern

Template-level (sets default Reply-To for all sends using this template):

```bash
curl -s -X PUT -H "api-key: $BREVO_API_KEY" -H "content-type: application/json" \
  -d '{"replyTo":"hello@hoiboy.uk"}' \
  "https://api.brevo.com/v3/smtp/templates/$TEMPLATE_ID"
```

Returns HTTP 204 (no body) on success. Confirm via `GET /v3/smtp/templates/{id}` - look for `"replyTo": "hello@hoiboy.uk"` in response.

Per-send override (overrides template default for a specific send):

```bash
curl -s -X POST -H "api-key: $BREVO_API_KEY" -H "content-type: application/json" \
  -d '{
    "templateId": 3,
    "to": [...],
    "replyTo": {"email": "hello@hoiboy.uk", "name": "Hoi Ung"},
    "params": {...}
  }' \
  "https://api.brevo.com/v3/smtp/email"
```

## Reproduction checklist (for the next client / instance)

- [ ] Phase A: Brevo signup with destination email
- [ ] Phase B: Add domain → choose "Authenticate yourself" → 4 DNS records added in registrar (use Cloudflare API token if registrar is Cloudflare; see `docs/cloudflare-api-token-setup.md`) → existing SPF appended (don't duplicate) → DoH propagation verified → `PUT /senders/domains/{name}/authenticate` returns success → `GET /senders/domains` shows `authenticated: true`
- [ ] Phase C: API key + SMTP key (Standard variant) generated; SMTP login noted
- [ ] Phase D: Both stored in BW with the documented item structure
- [ ] Phase E: Retrieved from BW; both verified via curl + Python smtplib probe
- [ ] Phase F: Sender address registered (`POST /senders`); `spfError: false, dkimError: false`
- [ ] Phase G: Templates pushed; IDs captured to `/tmp/brevo-template-ids.json` or equivalent
- [ ] Phase H: Test send delivered; SPF/DKIM/DMARC PASS confirmed in raw headers
- [ ] Phase I: Gmail Send-as configured with the Brevo SMTP login (NOT account email); reply-from-same-address default set; round-trip test passed
- [ ] 90-day rotation reminder set in calendar
- [ ] Worker (Path B) deployed (separate runbook - `docs/cal-eu-setup.md` § Path B)

## Cross-references

- `docs/email-routing-setup.md` - orchestrating runbook (Cloudflare inbound + Brevo outbound)
- `docs/cloudflare-api-token-setup.md` - companion runbook, same scoped-credential discipline
- `docs/cal-eu-setup.md` - § "Path B" consumes Brevo API key for Worker-driven transactional sends
- Brevo developer hub: https://developers.brevo.com/
- Brevo API reference index: https://developers.brevo.com/reference
