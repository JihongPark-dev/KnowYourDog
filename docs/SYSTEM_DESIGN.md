# System design

_Status: agreed direction (D-022, 2026-12-21). Build in phases; check vendor limits and prices when each phase starts._

## Requirements (owner, 2026-12-21)
1. **Accounts and cloud sync**: a user's dogs, checklist history, etc. survive a new phone and can sync across devices.
2. **Content updates without an app release**: new recipes, facts, behavior tips, breed facts ship without a store
   build and review.
3. **Editors**: only the owner edits content for now; others may join later (not decided).
4. **Budget**: small. Hosting plus the developer accounts (Apple $99/yr, Google Play $25 once), nothing per user.

Kept from earlier decisions:
- Breed scan inference stays **on the phone** (D-002), so there is no per-scan cloud cost. Photos stay local unless
  the user opts in.
- The app works **without an account and offline** (local-first). An account adds backup and sync; it never gates
  free features or safety info (D-009).
- Content quality rules stay in the repo pipelines: trusted sources, word-for-word evidence checks (D-011, D-015,
  D-020, D-021).

## Overview

```
 ┌──────────────── repo (source of truth for content) ────────────────┐
 │ ml/<dataset>/*.json → python -m kyd_ml.<dataset> check/build        │
 │ → assets/data/*.json (bundled baseline)                             │
 │ → python -m kyd_ml.publish → content/<dataset>/<version>.json.gz    │
 │                              + manifest.json                        │
 └────────────────────────────────┬───────────────────────────────────┘
                                  │ upload (owner runs it, or CI)
                                  ▼
 ┌──────────── Supabase project (free tier to start) ────────────┐
 │ Storage  public bucket "content": manifest + datasets + images │
 │ Auth     email + password, Google, Apple (D-030)                │
 │ Postgres user data (row-level security), entitlements mirror    │
 │ Edge Fn  RevenueCat webhook, account deletion, push (later)     │
 └───────────────┬──────────────────────────────┬────────────────┘
                 │ HTTPS (CDN), no login         │ supabase-js, signed-in only
                 ▼                               ▼
 ┌──────────────────────────── phone app ──────────────────────────────┐
 │ content loader: bundled baseline → check manifest → download changed │
 │   datasets → verify sha256 → swap → index in local SQLite            │
 │ user data: local SQLite (primary) ⇄ sync engine ⇄ Postgres           │
 │ breed model: TFLite on device (unchanged)                            │
 └─────────────────────────────────────────────────────────────────────┘
```

Separately: **EAS Update** ships JavaScript and asset fixes without a store build (native changes still need one).
**RevenueCat** handles subscriptions on both stores.

## 1. Content delivery (no database needed)

Content is the same for every user and read-only, so **static files on a CDN** are enough: no queries, no server
code, almost no cost. "Our database" for content is git plus the pipelines. That fits a single editor, and every
change gets the evidence checks and a reviewable diff.

**Publish step (`python -m kyd_ml.publish`, built in P0):**
- Runs every dataset's `check` and `build`; refuses to publish if any check fails.
- Datasets and their `format` / `min_app` live in `lib/content/formats.json` (shared by the app and the publisher).
- Writes `content/<dataset>/<version>.json` (immutable, version = first 12 hex of the file's sha256) and
  `manifest.json` to `ml/dist/content/` (dry run; upload in P1). Plain JSON: the CDN compresses in transit, and the
  app checks the sha256 of exactly the bytes it stores. The manifest is rewritten only when something changed and
  records the git commit (and whether content files were uncommitted):
  ```json
  {
    "schema": 1,
    "published_at": "2026-12-21T00:00:00Z",
    "datasets": {
      "recipes": {"version": "a1b2c3d4e5f6", "url": "content/recipes/a1b2c3d4e5f6.json",
                  "sha256": "…", "bytes": 123456, "min_app": "1.0.0", "format": 1}
    }
  }
  ```
- Uploads changed files, then the manifest last, so a reader never sees a manifest pointing at a missing file.
- Images (D-036): `content/images/<set>/<id>.<sha12>.webp`, one 640 px size (~30 KB), immutable names, long cache
  headers. Sets: `recipes` (405, record in each recipe), `food` (104, `assets/data/food_images.json`), `quiz` (52,
  `assets/data/quiz_images.json`). Made by `python -m kyd_ml.content_images build --set <set> --records` into
  `ml/dist/content/images/`; the image `url` is relative to the content base URL.
- Content base URL: `EXPO_PUBLIC_CONTENT_BASE_URL` (`lib/config.ts`), empty until the domain + hosting exist; while
  empty the app shows no pictures (everything else works).

**App side (`lib/content/`, pure logic built in P0; wiring to expo-file-system in P1):**
- The app bundles a baseline of every dataset (today's `assets/data/*.json`), so first launch and offline work.
- On launch (at most every ~6 h) and on pull-to-refresh, fetch `manifest.json` with `If-None-Match`.
  For each dataset whose version changed and whose `min_app` ≤ app version: download, check sha256, write to a
  temp file, then switch atomically. A failed download leaves the old version in place.
- Datasets that need search or filtering (recipes, foods, breed facts) are imported into local SQLite tables;
  small ones are read as JSON.
- `format` lets the data shape change: an old app ignores a dataset whose format it does not know and keeps its
  bundled copy.
- After an app update, downloaded copies are dropped (the new build's bundled data is the baseline) and the next
  check downloads whatever is newer. sha256 is plain TypeScript (no native module). Manifest URLs must be
  `content/<dataset>/<hex>.json` under the same base URL, so a bad manifest can't point the app elsewhere.

**If other editors join later:** first option is still git (a pull request per change, run `check` in CI).
If non-technical editors need a UI, move content into Postgres tables and edit them in Supabase Studio (or a small
admin page). A publish job then exports the same files, so the app side does not change.

## 2. Accounts

- **Optional.** Guest mode is the default; "Sign in to back up and sync" appears in settings and after a
  meaningful moment (e.g. a second dog, a new phone).
- **Providers (D-030, replaces "magic link only"):**
  - **Email + password** (our own accounts, Supabase Auth). Supabase stores only password hashes; the app and our
    tables never see a password. Minimum 8 characters; sign-up needs email confirmation before sync turns on.
  - **Google** ("Continue with Google"): native sign-in (`@react-native-google-signin/google-signin`, dev build)
    → ID token → `supabase.auth.signInWithIdToken`. Needs OAuth client ids (iOS, Android with the signing SHA-1,
    Web) in Google Cloud Console.
  - **Apple** ("Sign in with Apple", `expo-apple-authentication` → `signInWithIdToken`): required on iOS once
    Google sign-in is offered (App Store guideline 4.8). Shown on iOS only.
  - Same verified email from Google and from a password account = one user (Supabase links identities).
- **Account screens (UI last):** sign up, sign in, forgot password (email link → set new password), change
  password (asks for the current session to be recent), change email (confirmation sent to both old and new
  address, Supabase "secure email change"), sign out, delete account. Leaked-password check (Supabase setting,
  check which plan has it) turned on at launch.
- **Guest → account:** on first sign-in, the local data is uploaded and tagged with the new user id. If the account
  already has data (second phone), merge by row id with the sync rules below.
- **Account deletion in the app** (Apple 5.1.1(v); Google Play also requires a web deletion link): an Edge Function
  deletes the user's rows, photos and auth user. Also data export (JSON) and a privacy policy page.

## 3. User data and sync

The phone stays the primary copy (local-first); Postgres is the backup and the link between devices.

**Tables** (each row: `id uuid` made on the phone, `household_id`, `updated_at`, `deleted_at`, `updated_by`):

| Table | Holds | Today in the app |
|---|---|---|
| `households`, `household_members` | owner + family members (family sharing later) | n/a |
| `dogs` | name, breed (scan/manual), birth date, weight, sex, neutered, photo ref | `kyd.v1.dog` (one dog) |
| `routine_settings` | per dog: meals/walks/play targets | `kyd.v1.routine` |
| `checklist_days` | per dog per date: what was done | `kyd.v1.day.<iso>` |
| `scans` | results only (breed %s, model version), no photo by default | `kyd.v1.scans` |
| `health_events`, `reminders` | vaccines, meds, vet visits, weight log (premium, D-009) | not built |
| `favorites` | saved recipes / tips | not built |
| `entitlements` | mirrored from RevenueCat (read-only to the app) | n/a |

- Data belongs to a **household**, not a user, so family sharing later is a membership row, not a migration.
  Row-level security: a user may read and write rows whose `household_id` is in their memberships.
- **Schema:** `supabase/migrations/20261222000000_init.sql` (P0: parsed with the Postgres 18 parser, not applied yet).
- **Sync:** each table has a local copy plus a "dirty" flag. Push dirty rows (upsert), then pull rows with
  `server_updated_at > last_cursor` (cursor set by the server, not the phone clock). Conflicts: last write wins
  per row; checklist days merge by OR-ing done items (a server trigger keeps the union of slots with the earliest time), because "done" never needs to be undone remotely.
  Deletes are soft (`deleted_at`) so they sync. Runs on app foreground, after a change (debounced), and on sign-in.
- **Photos:** dog profile photos upload only if the user turns on "back up photos"; EXIF/GPS stripped first;
  private bucket, path `<household_id>/<dog_id>.jpg`, signed URLs. Scan photos are never uploaded except under the
  separate opt-in training program (AGENTS.md rule).
- **Local storage migration:** done (D-037): `lib/db/sqliteStore.ts` keeps the rows in `kyd.db`, `lib/db/userData.ts`
  copies the old `kyd.v1.*` blobs in once at start-up, screens use `lib/db/hooks.ts`.

No paid sync service (PowerSync, etc.): the tables are few and conflicts are simple. Revisit if that changes.

## 4. Subscriptions (D-009)

- **RevenueCat** (free below a revenue threshold; check at setup) wraps StoreKit and Play Billing, handles
  receipts, restores and family sharing on the store side.
- App reads entitlements from the RevenueCat SDK (works without our account system). With an account, the
  RevenueCat app user id = Supabase user id, and a webhook → Edge Function writes `entitlements` so the household
  can share premium.
- Premium features still run on the device (D-009). Safety content is never behind the paywall.
- **Setup order** (owner accounts, see PROGRESS "Launch setup checklist"):
  1. Apple Paid Applications agreement + tax forms + bank account; Google Play payments profile.
  2. Products in both stores: monthly + yearly subscription in one group, 7-day free trial. The stores collect
     sales tax / VAT. Apply for Apple's Small Business Program (15% fee); Google's subscription fee is 15%.
  3. RevenueCat project: connect both stores, entitlement `premium`, offering with the two products. Public SDK
     keys go in `.env`; the webhook secret only in Supabase Edge Function secrets.
  4. App: `react-native-purchases` (new dev build), paywall screen, **Restore purchases** button (Apple requires
     it), premium checks via the entitlement, works without an account (guest purchases restore by store id).
  5. Test with sandbox / license-tester accounts before review; App Review needs a working purchase path.
- **Stripe (owner idea, 2026-12-23; open):** the stores require their own in-app purchase for digital
  subscriptions that unlock app features (Apple 3.1.1, Google Play billing policy), so Stripe can't replace them.
  Possible later as an *extra* web checkout where rules allow linking out (e.g. US storefront after the 2025 Epic
  rulings; EU under the DMA, with fees): RevenueCat can take Stripe purchases into the same `premium` entitlement.
  Needs accounts (to tie a web purchase to the user). Verify current store rules before building.
- **Where content goes:** content files are served from Cloudflare under our own domain (see "Domain and web
  pages"), not Supabase Storage, to avoid egress limits and keep hosting swappable.

## 5. Notifications

Local notifications first (`expo-notifications`, no server): reminders, daily fact or meal. Remote push later from
an Edge Function via Expo Push (needs an FCM credential for Android; see D-018) for family activity and new content.

## 6. Security and privacy

- The app holds only the Supabase **anon key**; every table has row-level security, tested with a second account.
- Service-role key only in Edge Functions and the owner's publish environment, never in the app or repo.
- Content files are public and checked by sha256 from the manifest. Signing the manifest can come later if needed.
- Store privacy labels: account email, dog profile, usage history; no location, no ads tracking.

## 7. Cost (verify at setup)

| Item | Cost |
|---|---|
| Apple Developer | $99 / year |
| Google Play | $25 once |
| Supabase | free tier (note: free projects pause after a period of inactivity; Pro ~$25/mo when there are real users) |
| Expo EAS Build / Update | free tier |
| RevenueCat | free until a revenue threshold |
| Cloudflare R2 | fallback for images if Supabase egress costs grow (no egress fees) |

## 8. Phases

| Phase | What | Needs from the owner |
|---|---|---|
| **P0** (done 2026-12-22, $0) | `kyd_ml.publish` (manifest + versioned files, dry-run to a local folder); `lib/content` loader with bundled baseline and tests; SQL schema + RLS policies in `supabase/migrations/` | nothing |
| **P1** | Create the Supabase project (done: us-east-2, public config in `.env`); content bucket; app checks the manifest; EAS Update | Supabase account |
| **P2** | Auth (email + password, Google, Apple; D-030), auth + welcome emails, support inbox, kv → SQLite migration, sync for dogs/routine/checklist/scans, account deletion, privacy policy | Apple + Google developer accounts, bundle ids |
| **P3** | RevenueCat + entitlements, households / family sharing, photo backup, remote push | store products, prices |

## Domain and web pages (owner, 2026-12-23: "eventually")
One domain (~$10–15/yr, e.g. via Cloudflare Registrar at cost), all on Cloudflare free tiers:
- `content.<domain>` → content files + manifest (R2 or Pages). The app's content base URL uses our own domain, so
  hosting can change later without an app update.
- `<domain>` → small static site (Cloudflare Pages): privacy policy and support page (both stores require URLs),
  account-deletion page (Google Play requires a web link), terms.
- Auth emails: Supabase's built-in mailer is rate-limited (testing only); production needs custom SMTP (e.g. a free
  transactional-mail tier), which needs a domain to send from. Full plan: "Email" below.
- Needed by: the first build that ships the content URL (P1 wiring) and store submission. Pick after the app name
  is final if possible.

## Email (D-030, owner 2026-12-23)
All mail uses our domain; nothing is sent from or to a personal address in the app or repo.

| Address | Direction | Used for | How |
|---|---|---|---|
| `no-reply@<domain>` | send | account emails (below) + welcome email | Supabase Auth custom SMTP + an Edge Function, through one transactional-mail provider |
| `support@<domain>` | receive (+ reply) | user questions, account-deletion requests, store review contact | **Cloudflare Email Routing** (free) forwards to the owner's inbox; replies go out as `support@` via the provider's SMTP ("Send mail as" in Gmail) |
| `privacy@<domain>` | receive | privacy / data requests named in the privacy policy | same forwarding (may point to the same inbox) |

**Emails the system sends:**
| Email | When | Sent by |
|---|---|---|
| Confirm your email | password sign-up | Supabase Auth template |
| Reset password | "Forgot password" | Supabase Auth template |
| Confirm email change | change email (to old + new address) | Supabase Auth template |
| Reauthentication code | sensitive change if required | Supabase Auth template |
| **Welcome** | once, when an account first has a confirmed email (password sign-up confirmed, or first Google/Apple sign-in) | Edge Function `welcome-email`, called by a database trigger/webhook; a `welcome_sent_at` column makes it send once |
| Account deleted | after the deletion Edge Function finishes | same deletion function |
| Support auto-reply (optional) | after an in-app support message | Edge Function `support` |

- **Templates:** short, plain, app-branded; same wording rules as the app (no DNA claims, safety info free). Kept in
  the repo (`supabase/templates/`) and pasted into Supabase Auth settings; the welcome email can point to the
  daily card and the free safety guides. No marketing mail without a separate opt-in + unsubscribe link (CAN-SPAM,
  GDPR); account emails are transactional only.
- **In-app "Contact support":** a form (topic, message, optional email for guests) → Edge Function `support` → mail
  to `support@` with reply-to = the user's email, plus app version, platform and user id (no photos, no location).
  Rate-limited per user/device. Fallback: a `mailto:support@<domain>` link. The web support page shows the same
  address (both stores require a support URL).
- **Provider:** one transactional-mail service with SMTP + HTTP API and a free tier (e.g. Resend, Brevo or Amazon
  SES; compare limits and price at setup). API key only in Supabase secrets, never in the app or repo.
- **DNS (Cloudflare):** SPF, DKIM (from the provider) and DMARC for the domain, MX records from Email Routing.
  Without these, account emails land in spam.

## Open questions
- Whether to sync scan photos at all (default: no).
- Analytics / crash reporting (Sentry free tier?), decided with P2.
- Whether other content editors join (decides git-only vs Postgres + Studio).
