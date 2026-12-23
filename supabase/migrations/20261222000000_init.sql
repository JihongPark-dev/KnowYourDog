-- Know Your Dog: user data schema (D-022, docs/SYSTEM_DESIGN.md §3). P0: written and reviewed, not yet applied.
--
-- * Local-first: the phone makes row ids (uuid) and is the primary copy; Postgres is backup + link between devices.
-- * Data belongs to a household (family sharing later = a membership row). RLS: members read/write their
--   household's rows. The app holds only the anon key; account deletion runs in an Edge Function (service role).
-- * Sync cursor = server_updated_at, set by the server on every write (never the phone clock).
-- * Deletes are soft (deleted_at) so they sync; clients cannot hard-delete synced rows.

-- ── helpers ─────────────────────────────────────────────────────────────────────────────────────────────────────

create or replace function public.touch_row() returns trigger
language plpgsql as $$
begin
  new.server_updated_at := clock_timestamp();
  new.updated_by := auth.uid();
  if tg_op = 'UPDATE' then
    new.created_at := old.created_at;
    if new.household_id is distinct from old.household_id then
      raise exception 'household_id cannot change';
    end if;
  end if;
  return new;
end $$;

-- ── households ──────────────────────────────────────────────────────────────────────────────────────────────────

create table public.households (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  name text check (char_length(name) <= 80),
  created_at timestamptz not null default now()
);

create table public.household_members (
  household_id uuid not null references public.households (id) on delete cascade,
  user_id uuid not null references auth.users (id) on delete cascade,
  role text not null default 'member' check (role in ('owner', 'member')),
  created_at timestamptz not null default now(),
  primary key (household_id, user_id)
);
create index household_members_user_idx on public.household_members (user_id);

-- security definer so policies can ask "is the caller a member?" without recursing into household_members' RLS.
create or replace function public.is_member(hid uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from household_members where household_id = hid and user_id = auth.uid());
$$;

create or replace function public.is_owner(hid uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from households where id = hid and owner_id = auth.uid());
$$;

revoke all on function public.is_member(uuid), public.is_owner(uuid) from public;
grant execute on function public.is_member(uuid), public.is_owner(uuid) to authenticated;

-- The creator of a household becomes its owner member.
create or replace function public.add_owner_member() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  insert into household_members (household_id, user_id, role) values (new.id, new.owner_id, 'owner');
  return new;
end $$;
create trigger households_owner_member after insert on public.households
  for each row execute function public.add_owner_member();

alter table public.households enable row level security;
alter table public.household_members enable row level security;

-- owner_id check too: PostgREST's insert…returning is checked before the owner-member trigger row is visible.
create policy households_select on public.households for select to authenticated
  using (owner_id = auth.uid() or public.is_member(id));
create policy households_insert on public.households for insert to authenticated with check (owner_id = auth.uid());
create policy households_update on public.households for update to authenticated
  using (owner_id = auth.uid()) with check (owner_id = auth.uid());

create policy members_select on public.household_members for select to authenticated
  using (public.is_member(household_id));
-- Invites (P3) go through an Edge Function; the owner may remove members, anyone may leave.
create policy members_delete on public.household_members for delete to authenticated
  using (role <> 'owner' and (public.is_owner(household_id) or user_id = auth.uid()));

-- ── synced tables ───────────────────────────────────────────────────────────────────────────────────────────────
-- Common columns: id (phone-made), household_id, created_at, updated_at (phone clock, for display / last-write-
-- wins tie info), server_updated_at (cursor), updated_by, deleted_at.

create table public.dogs (
  id uuid primary key,
  household_id uuid not null references public.households (id) on delete cascade,
  name text not null default '' check (char_length(name) <= 60),
  birth_date date,
  weight_kg numeric(5, 2) check (weight_kg is null or (weight_kg > 0 and weight_kg < 200)),
  sex text check (sex in ('female', 'male')),
  neutered boolean,
  breed jsonb,              -- DogBreed from lib/dog.ts: {source, breeds[{id,name,share}], otherShare, updatedAt, engine}
  photo_path text,          -- storage path when "back up photos" is on: <household_id>/<dog_id>.jpg
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  server_updated_at timestamptz not null default now(),
  updated_by uuid,
  deleted_at timestamptz,
  unique (household_id, id)
);

create table public.routine_settings (
  dog_id uuid primary key,
  household_id uuid not null,
  meals smallint not null default 2 check (meals between 0 and 6),
  walks smallint not null default 2 check (walks between 0 and 6),
  play smallint not null default 1 check (play between 0 and 6),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  server_updated_at timestamptz not null default now(),
  updated_by uuid,
  deleted_at timestamptz,
  foreign key (household_id, dog_id) references public.dogs (household_id, id) on delete cascade
);

-- One row per dog per day. done = DayLog from lib/routine.ts: {"meal-0": "<iso time checked>", ...}.
-- Upsert on (dog_id, day); the trigger below merges instead of overwriting (union of slots, earliest time).
create table public.checklist_days (
  dog_id uuid not null,
  day date not null,
  household_id uuid not null,
  done jsonb not null default '{}'::jsonb check (jsonb_typeof(done) = 'object'),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  server_updated_at timestamptz not null default now(),
  updated_by uuid,
  deleted_at timestamptz,
  primary key (dog_id, day),
  foreign key (household_id, dog_id) references public.dogs (household_id, id) on delete cascade
);

create table public.scans (
  id uuid primary key,
  household_id uuid not null,
  dog_id uuid,
  result jsonb not null,    -- breed shares + model version only; never the photo (AGENTS.md)
  scanned_at timestamptz not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  server_updated_at timestamptz not null default now(),
  updated_by uuid,
  deleted_at timestamptz,
  foreign key (household_id, dog_id) references public.dogs (household_id, id) on delete cascade
);

-- Premium (D-009), not built in the app yet.
create table public.health_events (
  id uuid primary key,
  household_id uuid not null,
  dog_id uuid not null,
  kind text not null check (kind in ('vaccine', 'medication', 'vet_visit', 'weight', 'other')),
  occurred_on date not null,
  title text not null default '' check (char_length(title) <= 120),
  details jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  server_updated_at timestamptz not null default now(),
  updated_by uuid,
  deleted_at timestamptz,
  foreign key (household_id, dog_id) references public.dogs (household_id, id) on delete cascade
);

create table public.reminders (
  id uuid primary key,
  household_id uuid not null,
  dog_id uuid,
  title text not null check (char_length(title) between 1 and 120),
  due_at timestamptz not null,
  repeat text check (repeat in ('daily', 'weekly', 'monthly', 'yearly')),
  done_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  server_updated_at timestamptz not null default now(),
  updated_by uuid,
  deleted_at timestamptz,
  foreign key (household_id, dog_id) references public.dogs (household_id, id) on delete cascade
);

create table public.favorites (
  id uuid primary key,
  household_id uuid not null references public.households (id) on delete cascade,
  kind text not null check (kind in ('recipe', 'tip', 'fact', 'plant', 'seasonal')),
  ref text not null check (char_length(ref) <= 120),   -- content id, e.g. a recipe id
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  server_updated_at timestamptz not null default now(),
  updated_by uuid,
  deleted_at timestamptz,
  unique (household_id, kind, ref)
);

-- Mirrored from RevenueCat by a webhook Edge Function (service role). Read-only to the app.
create table public.entitlements (
  household_id uuid not null references public.households (id) on delete cascade,
  entitlement text not null,
  active boolean not null,
  expires_at timestamptz,
  source_user_id uuid references auth.users (id) on delete set null,
  updated_at timestamptz not null default now(),
  primary key (household_id, entitlement)
);

-- Checklist merge: a slot checked on any device stays checked, with the earliest check time (ISO strings in UTC
-- sort by time). Unchecking therefore doesn't sync, by design (docs/SYSTEM_DESIGN.md §3).
create or replace function public.merge_checklist_day() returns trigger
language plpgsql as $$
begin
  new.done := (
    select coalesce(jsonb_object_agg(k, to_jsonb(v)), '{}'::jsonb)
    from (
      select k, min(v) as v
      from (
        select key, value #>> '{}' from jsonb_each(old.done)
        union all
        select key, value #>> '{}' from jsonb_each(new.done)
      ) s(k, v)
      group by k
    ) m
  );
  return new;
end $$;

do $$
declare t text;
begin
  foreach t in array array['dogs', 'routine_settings', 'checklist_days', 'scans', 'health_events', 'reminders',
                           'favorites'] loop
    execute format('create trigger %1$s_touch before insert or update on public.%1$s
                      for each row execute function public.touch_row()', t);
    execute format('create index %1$s_sync_idx on public.%1$s (household_id, server_updated_at)', t);
    execute format('alter table public.%1$s enable row level security', t);
    execute format('create policy %1$s_select on public.%1$s for select to authenticated
                      using (public.is_member(household_id))', t);
    execute format('create policy %1$s_insert on public.%1$s for insert to authenticated
                      with check (public.is_member(household_id))', t);
    execute format('create policy %1$s_update on public.%1$s for update to authenticated
                      using (public.is_member(household_id)) with check (public.is_member(household_id))', t);
    -- no delete policy: soft delete via deleted_at; hard delete only from the account-deletion function
  end loop;
end $$;

create trigger checklist_days_merge before update on public.checklist_days
  for each row execute function public.merge_checklist_day();

alter table public.entitlements enable row level security;
create policy entitlements_select on public.entitlements for select to authenticated
  using (public.is_member(household_id));

-- Least privilege for the API roles: no anon access; authenticated gets only what the policies allow.
revoke all on all tables in schema public from anon;
revoke insert, update, delete on public.entitlements from authenticated;
revoke insert on public.household_members from authenticated;
