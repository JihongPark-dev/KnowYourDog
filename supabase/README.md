# Supabase (D-022, D-027)

Project region us-east-2; public URL + publishable key in `/.env` (read by `lib/config.ts`). Never commit the
service_role key or the database password.

- `migrations/`: apply in order (dashboard → SQL Editor → paste → Run, or `supabase db push`).
  `20261222000000_init.sql` = tables, triggers, row-level security; `20261222010000_grants.sql` = table privileges
  (newer projects don't grant API roles access to new tables automatically); `20261223000000_reject_stale.sql` =
  server-side last-write-wins (an older upload doesn't overwrite a newer row).
- `tests/rls_check.mjs`: 24 live checks with two confirmed test users. Re-run after every schema change:
  ```bash
  NODE_USE_ENV_PROXY=1 KYD_A_EMAIL=… KYD_A_PASSWORD=… KYD_B_EMAIL=… KYD_B_PASSWORD=… node supabase/tests/rls_check.mjs
  ```
  (`NODE_USE_ENV_PROXY=1` only matters in the sandboxed agent shell.) Each run adds one test household + dog per
  user; delete the test users afterwards to remove them.
- `tests/sync_live.mts`: two simulated phones on one test account (household adoption, upload/download,
  offline checklist merge, last-write-wins):
  `NODE_USE_ENV_PROXY=1 KYD_A_EMAIL=… KYD_A_PASSWORD=… node --import tsx supabase/tests/sync_live.mts`
