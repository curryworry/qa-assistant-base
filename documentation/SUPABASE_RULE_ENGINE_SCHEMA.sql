-- Supabase schema for rule engine workspace state.
-- Run this in Supabase SQL editor before enabling RULE_STORE_BACKEND=supabase.

create table if not exists public.rule_engine_workspaces (
  workspace_id uuid primary key,
  state jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);

create index if not exists idx_rule_engine_workspaces_updated_at
  on public.rule_engine_workspaces (updated_at desc);

alter table public.rule_engine_workspaces enable row level security;

-- Service-role writes bypass RLS; this policy permits authenticated reads/writes if needed.
do $$
begin
  if not exists (
    select 1
    from pg_policies
    where schemaname = 'public'
      and tablename = 'rule_engine_workspaces'
      and policyname = 'rule_engine_workspaces_authenticated_access'
  ) then
    create policy rule_engine_workspaces_authenticated_access
      on public.rule_engine_workspaces
      for all
      to authenticated
      using (true)
      with check (true);
  end if;
end $$;
