begin;
create schema if not exists hqm_private;
create table hqm_private.email_operations (
  id uuid primary key default gen_random_uuid(),
  actor uuid not null references public.hqm_personnel(id),
  target uuid not null references public.hqm_personnel(id),
  expected_auth uuid,
  email text not null,
  expires_at timestamptz not null default now()+interval '5 minutes'
);
create unique index hqm_email_one_pending on hqm_private.email_operations(target);
revoke all on hqm_private.email_operations from public,anon,authenticated;

create function public.hqm_prepare_email(caller uuid, person uuid, address text)
returns jsonb language plpgsql security definer set search_path='' as $$
declare actor_id uuid; target_row public.hqm_personnel; operation uuid; current_email text;
begin
  select id into actor_id from public.hqm_personnel where auth_id=caller and role='ADMIN' and active;
  if actor_id is null then raise exception 'forbidden'; end if;
  select * into strict target_row from public.hqm_personnel where id=person for update;
  select email into current_email from auth.users where id=target_row.auth_id;
  if address is null then return jsonb_build_object('email',current_email); end if;
  if length(address)>254 or address !~ '^[^[:space:]@]+@[^[:space:]@]+[.][^[:space:]@]+$' then raise exception 'invalid_email'; end if;
  if lower(current_email)=address then return jsonb_build_object('unchanged',true); end if;
  if exists(select 1 from auth.users where lower(email)=address) then raise exception 'duplicate_email'; end if;
  delete from hqm_private.email_operations where expires_at<=now();
  insert into hqm_private.email_operations(actor,target,expected_auth,email) values(actor_id,person,target_row.auth_id,address) returning id into operation;
  return jsonb_build_object('id',operation,'auth_id',target_row.auth_id);
end $$;
create function public.hqm_cancel_email(operation uuid, caller uuid)
returns void language sql security definer set search_path='' as $$
 delete from hqm_private.email_operations o using public.hqm_personnel a
 where o.id=operation and a.id=o.actor and a.auth_id=caller;
$$;
revoke all on function public.hqm_prepare_email(uuid,uuid,text), public.hqm_cancel_email(uuid,uuid) from public,anon,authenticated;
grant execute on function public.hqm_prepare_email(uuid,uuid,text), public.hqm_cancel_email(uuid,uuid) to service_role;

-- The Auth change, personnel link and audit record commit or roll back together.
create function hqm_private.finish_email() returns trigger language plpgsql security definer set search_path='' as $$
declare op hqm_private.email_operations; marker text:=new.raw_app_meta_data->>'hqm_email_operation';
begin
 if marker is null then return new; end if;
 if tg_op='UPDATE' and marker is not distinct from (old.raw_app_meta_data->>'hqm_email_operation') then return new; end if;
 delete from hqm_private.email_operations where id=marker::uuid and expires_at>now() returning * into strict op;
 perform 1 from public.hqm_personnel where id=op.actor and role='ADMIN' and active for share;
 if not found or lower(new.email) is distinct from op.email then raise exception 'email_operation_rejected'; end if;
 if (tg_op='INSERT' and op.expected_auth is not null) or (tg_op='UPDATE' and new.id is distinct from op.expected_auth) then raise exception 'auth_link_changed'; end if;
 update public.hqm_personnel set auth_id=new.id where id=op.target and auth_id is not distinct from op.expected_auth;
 if not found then raise exception 'auth_link_changed'; end if;
 insert into public.hqm_audit(person_id,event,details) values(op.actor,case when tg_op='INSERT' then 'auth_email_added' else 'auth_email_changed' end,
 jsonb_build_object('personnel_id',op.target,'auth_id',new.id,'operation_id',op.id,'previous_email',case when tg_op='UPDATE' then old.email end,'new_email',new.email));
 return new;
end $$;
revoke all on function hqm_private.finish_email() from public,anon,authenticated;
create trigger hqm_finish_email after insert or update of raw_app_meta_data,email on auth.users for each row execute function hqm_private.finish_email();

create table public.hqm_brand (
 id smallint primary key check(id=1), logo text check(length(logo)<=350000 and logo ~ '^data:image/png;base64,iVBORw0KGgo[A-Za-z0-9+/]*={0,2}$')
);
insert into public.hqm_brand values(1,null);
alter table public.hqm_brand enable row level security;
revoke all on public.hqm_brand from public,anon,authenticated;
grant select on public.hqm_brand to anon,authenticated;
grant update(logo) on public.hqm_brand to authenticated;
create policy brand_read on public.hqm_brand for select to anon,authenticated using(true);
create policy brand_edit on public.hqm_brand for update to authenticated using(exists(
 select 1 from public.hqm_personnel p where p.auth_id=(select auth.uid()) and p.active and p.role='ADMIN'
)) with check(id=1);
commit;
