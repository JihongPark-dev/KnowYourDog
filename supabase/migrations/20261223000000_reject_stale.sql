-- Last-write-wins on the server too (D-027). An upload whose updated_at (phone clock) is older than the stored row
-- doesn't overwrite it: the row keeps its newer content and the upsert returns that, so the phone adopts it instead
-- of retrying. Checklist days are excluded (they merge, see merge_checklist_day).
-- Runs before <table>_touch (triggers fire in name order: "reject" < "touch").

create or replace function public.reject_stale() returns trigger
language plpgsql as $$
begin
  if new.updated_at < old.updated_at then
    new := old;
  end if;
  return new;
end $$;

do $$
declare t text;
begin
  foreach t in array array['dogs', 'routine_settings', 'scans', 'health_events', 'reminders', 'favorites'] loop
    execute format('create trigger %1$s_reject_stale before update on public.%1$s
                      for each row execute function public.reject_stale()', t);
  end loop;
end $$;
