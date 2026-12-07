-- Minimal upstream tables for disposable CI only. Never apply to a hosted project.
create table public.hqm_personnel (id uuid primary key default gen_random_uuid(), auth_id uuid unique references auth.users(id), code text unique, name text, role text, username text, manager_id uuid, active boolean not null default true);
create table public.hqm_audit (id uuid primary key default gen_random_uuid(),person_id uuid,event text,details jsonb,created_at timestamptz default now());
alter table public.hqm_personnel enable row level security;
alter table public.hqm_audit enable row level security;
grant select on public.hqm_personnel to authenticated;
create policy fixture_personnel on public.hqm_personnel for select to authenticated using (auth_id=auth.uid() or auth.jwt()->'app_metadata'->>'fixture_role'='ADMIN');
grant all on public.hqm_personnel,public.hqm_audit to service_role;
