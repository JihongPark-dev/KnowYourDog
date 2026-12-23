-- Table privileges for signed-in users (D-027). Newer Supabase projects don't grant API roles access to new
-- tables automatically, so every privilege is explicit. Row-level security (init migration) still decides WHICH
-- rows; these grants decide which operations exist at all. No DELETE on synced tables: deletes are soft.

grant usage on schema public to authenticated;

grant select, insert, update on public.households to authenticated;
grant select, delete on public.household_members to authenticated;   -- delete = leave / remove (policy-limited)

grant select, insert, update on
  public.dogs, public.routine_settings, public.checklist_days, public.scans,
  public.health_events, public.reminders, public.favorites
to authenticated;

grant select on public.entitlements to authenticated;

-- Signed-out (anon) callers get nothing.
revoke all on all tables in schema public from anon;
