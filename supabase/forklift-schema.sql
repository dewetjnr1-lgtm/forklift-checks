-- NOTE: this is the first version. Apply supabase/migrations/002_review_fixes.sql after it (it replaces several functions). Live DB has both.
-- Snapshot of the live `forklift` backend (Supabase project lzjbfxjqalnrpurttbld), taken 2026-12-14 after the security fixes.
-- Recovery copy only: the live database is the source of truth. Touches nothing outside the `forklift` schema and the `fl_*` functions.
create schema if not exists forklift;
create extension if not exists pgcrypto with schema extensions;

create table forklift.settings   (key text primary key, value text not null);
create table forklift.operators  (name text primary key, created_at timestamptz not null default now(), signature text, pin_hash text, signed_at timestamptz);
create table forklift.checks     (check_date date primary key, operator text not null, submitted_at timestamptz not null default now(), payload jsonb not null,
                                  has_issue boolean not null default false, edits jsonb not null default '[]'::jsonb, signature text,
                                  resolved_at timestamptz, resolved_by text, resolved_note text);
create table forklift.attempts   (id bigserial primary key, at timestamptz not null default now(), scope text not null default 'admin');
create table forklift.passkeys   (id text primary key, operator text not null references forklift.operators(name) on delete cascade on update cascade,
                                  public_key text not null, counter bigint not null default 0, transports text[], created_at timestamptz not null default now());
create table forklift.challenges (sid text primary key, challenge text not null, operator text, kind text not null, created_at timestamptz not null default now());
create table forklift.signoffs   (week_start date primary key, signed_by text not null, signature text, signed_at timestamptz not null default now());
alter table forklift.settings enable row level security;  alter table forklift.operators enable row level security;
alter table forklift.checks enable row level security;    alter table forklift.attempts enable row level security;
alter table forklift.passkeys enable row level security;  alter table forklift.challenges enable row level security;
alter table forklift.signoffs enable row level security;
revoke all on schema forklift from public, anon, authenticated;
revoke all on all tables in schema forklift from public, anon, authenticated;

-- ===== internal helpers (schema forklift, never exposed) =====
create or replace function forklift.today() returns date language sql stable set search_path = pg_catalog, pg_temp
as $$ select (now() at time zone 'Australia/Perth')::date $$;
create or replace function forklift.valid_name(p_name text) returns boolean language sql immutable set search_path = pg_catalog
as $$ select p_name is not null and length(btrim(p_name)) between 1 and 40 and position('|' in p_name) = 0 $$;
create or replace function forklift.canon(p_name text) returns text language sql stable security definer set search_path = forklift, pg_temp
as $$ select coalesce((select name from forklift.operators where lower(name) = lower(btrim(p_name)) limit 1), btrim(p_name)) $$;

create or replace function forklift.secret() returns text language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare s text;
begin
  select value into s from forklift.settings where key='token_secret';
  if s is null then
    s := encode(gen_random_bytes(32),'hex');
    insert into forklift.settings(key,value) values ('token_secret', s) on conflict (key) do nothing;
    select value into s from forklift.settings where key='token_secret';
  end if;
  return s;
end $$;
create or replace function forklift.mint(p_op text) returns text language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare exp bigint := extract(epoch from now())::bigint + 600;
begin return p_op || '|' || exp || '|' || encode(hmac(p_op || '|' || exp, forklift.secret(), 'sha256'), 'hex'); end $$;
create or replace function forklift.token_ok(p_op text, p_token text) returns boolean language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare parts text[]; exp bigint;
begin
  if p_token is null or p_op is null or p_token = '' then return false; end if;
  parts := string_to_array(p_token, '|');
  if coalesce(array_length(parts,1),0) <> 3 or parts[1] is distinct from p_op then return false; end if;
  begin exp := parts[2]::bigint; exception when others then return false; end;
  if exp is null or exp < extract(epoch from now())::bigint then return false; end if;
  return coalesce(parts[3] = encode(hmac(parts[1] || '|' || parts[2], forklift.secret(), 'sha256'), 'hex'), false);
end $$;
-- Failures are RECORDED, so these return a code instead of raising (a raise would roll the attempt row back).
create or replace function forklift.verify(p_pw text) returns text language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare h text;
begin
  select value into h from forklift.settings where key = 'admin_hash';
  if h is null then return 'no_password_set'; end if;
  delete from forklift.attempts where at < now() - interval '1 day';
  if (select count(*) from forklift.attempts where scope='admin' and at > now() - interval '10 minutes') >= 8 then return 'locked'; end if;
  if p_pw is null or crypt(p_pw, h) <> h then insert into forklift.attempts(scope) values ('admin'); return 'bad_password'; end if;
  return null;
end $$;
create or replace function forklift.pin_check(p_op text, p_pin text) returns text language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare h text; sc text := 'pin:' || lower(p_op);
begin
  delete from forklift.attempts where at < now() - interval '1 day';
  if (select count(*) from forklift.attempts where scope = sc and at > now() - interval '10 minutes') >= 5 then return 'locked'; end if;
  select pin_hash into h from forklift.operators where name = p_op;
  if h is null then return 'not_signed'; end if;
  if p_pin is null or crypt(p_pin, h) <> h then insert into forklift.attempts(scope) values (sc); return 'bad_pin'; end if;
  delete from forklift.attempts where scope = sc;
  return null;
end $$;
revoke execute on function forklift.mint(text), forklift.token_ok(text,text), forklift.secret(), forklift.verify(text), forklift.pin_check(text,text) from public, anon, authenticated;

-- ===== operator functions (public API) =====
create or replace function public.fl_status() returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare c forklift.checks; ops jsonb; faults jsonb;
begin
  select * into c from forklift.checks where check_date = forklift.today();
  select coalesce(jsonb_agg(jsonb_build_object('n', name, 's', pin_hash is not null) order by name), '[]'::jsonb) into ops from forklift.operators;
  select coalesce(jsonb_agg(jsonb_build_object('date', check_date, 'summary', coalesce(payload->'failure'->>'summary','Fault reported'), 'tagged', coalesce((payload->'failure'->>'tagged_out')::boolean,false)) order by check_date desc), '[]'::jsonb)
    into faults from forklift.checks where has_issue and resolved_at is null and payload->'failure' is not null and check_date > forklift.today() - 90;
  return jsonb_build_object('today', forklift.today(), 'checked', c.check_date is not null, 'operator', c.operator, 'submitted_at', c.submitted_at,
    'edited', c.check_date is not null and jsonb_array_length(c.edits) > 0, 'has_issue', coalesce(c.has_issue, false), 'operators', ops, 'open_faults', faults,
    'branch', coalesce((select value from forklift.settings where key='branch'), ''), 'forklift_id', coalesce((select value from forklift.settings where key='forklift_id'), ''),
    'password_set', exists(select 1 from forklift.settings where key='admin_hash'));
end $$;

create or replace function public.fl_enrol(p_operator text, p_signature text, p_pin text, p_old_pin text) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare v_fail text; nm text;
begin
  if not forklift.valid_name(p_operator) then raise exception 'bad_name'; end if;
  nm := forklift.canon(p_operator);
  if p_signature is null or left(p_signature, 22) <> 'data:image/png;base64,' or length(p_signature) > 80000 then raise exception 'bad_signature'; end if;
  if p_pin is null or p_pin !~ '^[0-9]{4}$' then raise exception 'bad_pin_format'; end if;
  if exists (select 1 from forklift.operators where name = nm and pin_hash is not null) then
    v_fail := forklift.pin_check(nm, p_old_pin); if v_fail is not null then return jsonb_build_object('fail', v_fail); end if;
  end if;
  insert into forklift.operators(name, signature, pin_hash, signed_at) values (nm, p_signature, crypt(p_pin, gen_salt('bf')), now())
    on conflict (name) do update set signature = excluded.signature, pin_hash = excluded.pin_hash, signed_at = excluded.signed_at;
  return jsonb_build_object('ok', true, 'name', nm, 'token', forklift.mint(nm));
end $$;

create or replace function public.fl_pin_auth(p_operator text, p_pin text) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare v_fail text; nm text;
begin
  nm := forklift.canon(p_operator);
  v_fail := forklift.pin_check(nm, p_pin); if v_fail is not null then return jsonb_build_object('fail', v_fail); end if;
  return jsonb_build_object('ok', true, 'token', forklift.mint(nm));
end $$;

create or replace function public.fl_submit(p_operator text, p_token text, p_payload jsonb, p_has_issue boolean) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare n int; nm text; ex text; sig text;
begin
  if not forklift.valid_name(p_operator) then raise exception 'bad_name'; end if;
  nm := forklift.canon(p_operator);
  if not forklift.token_ok(nm, p_token) then raise exception 'auth_required'; end if;
  if p_payload is null or length(p_payload::text) > 30000 then raise exception 'bad_payload'; end if;
  select signature into sig from forklift.operators where name = nm;
  insert into forklift.checks(check_date, operator, payload, has_issue, signature) values (forklift.today(), nm, p_payload, coalesce(p_has_issue, false), sig)
    on conflict (check_date) do nothing;
  get diagnostics n = row_count;
  if n = 0 then
    select operator into ex from forklift.checks where check_date = forklift.today();
    return jsonb_build_object('ok', false, 'error', 'already_checked', 'operator', ex);
  end if;
  return jsonb_build_object('ok', true, 'operator', nm);
end $$;

-- ===== supervisor functions (all start with the password check; a failure returns {"fail": code}) =====
create or replace function public.fl_set_password(p_old text, p_new text) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare v_fail text;
begin
  if p_new is null or length(p_new) < 4 or length(p_new) > 72 then raise exception 'weak_password'; end if;
  if exists (select 1 from forklift.settings where key = 'admin_hash') then
    v_fail := forklift.verify(p_old); if v_fail is not null then return jsonb_build_object('fail', v_fail); end if;
  end if;
  insert into forklift.settings(key, value) values ('admin_hash', crypt(p_new, gen_salt('bf'))) on conflict (key) do update set value = excluded.value;
  return jsonb_build_object('ok', true);
end $$;
create or replace function public.fl_admin_login(p_pw text) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare v_fail text;
begin
  v_fail := forklift.verify(p_pw); if v_fail is not null then return jsonb_build_object('fail', v_fail); end if;
  return jsonb_build_object('ok', true, 'sup_name', coalesce((select value from forklift.settings where key='sup_name'), ''), 'sup_sig', (select value from forklift.settings where key='sup_sig'));
end $$;
create or replace function public.fl_admin_today(p_pw text) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare v_fail text; c forklift.checks;
begin
  v_fail := forklift.verify(p_pw); if v_fail is not null then return jsonb_build_object('fail', v_fail); end if;
  select * into c from forklift.checks where check_date = forklift.today();
  if c.check_date is null then return null; end if;
  return jsonb_build_object('operator', c.operator, 'payload', c.payload, 'submitted_at', c.submitted_at);
end $$;
create or replace function public.fl_admin_save(p_pw text, p_operator text, p_payload jsonb, p_has_issue boolean, p_reason text) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare v_fail text; c forklift.checks; nm text;
begin
  v_fail := forklift.verify(p_pw); if v_fail is not null then return jsonb_build_object('fail', v_fail); end if;
  if not forklift.valid_name(p_operator) then raise exception 'bad_name'; end if;
  nm := forklift.canon(p_operator);
  if p_payload is null or length(p_payload::text) > 30000 then raise exception 'bad_payload'; end if;
  select * into c from forklift.checks where check_date = forklift.today();
  if c.check_date is null then
    insert into forklift.checks(check_date, operator, payload, has_issue) values (forklift.today(), nm, p_payload, coalesce(p_has_issue, false));
  else
    update forklift.checks set operator = nm, payload = p_payload, has_issue = coalesce(p_has_issue, false),
      signature = case when c.operator = nm then c.signature else null end,
      resolved_at = case when coalesce(p_has_issue,false) then c.resolved_at else null end,
      edits = edits || jsonb_build_array(jsonb_build_object('at', now(), 'reason', left(coalesce(p_reason,''), 200), 'was_operator', c.operator, 'was_payload', c.payload))
    where check_date = forklift.today();
  end if;
  return jsonb_build_object('ok', true);
end $$;
create or replace function public.fl_admin_history(p_pw text, p_from date, p_to date, p_sig boolean) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare v_fail text;
begin
  v_fail := forklift.verify(p_pw); if v_fail is not null then return jsonb_build_object('fail', v_fail); end if;
  return coalesce((select jsonb_agg(jsonb_build_object('date', check_date, 'operator', operator, 'submitted_at', submitted_at, 'has_issue', has_issue,
      'edited', jsonb_array_length(edits) > 0, 'payload', payload, 'resolved_at', resolved_at, 'resolved_by', resolved_by, 'resolved_note', resolved_note,
      'signature', case when coalesce(p_sig,false) then signature else null end, 'signed', signature is not null) order by check_date desc)
    from forklift.checks where check_date between p_from and p_to and p_to - p_from <= 400), '[]'::jsonb);
end $$;
create or replace function public.fl_admin_resolve(p_pw text, p_date date, p_by text, p_note text) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare v_fail text;
begin
  v_fail := forklift.verify(p_pw); if v_fail is not null then return jsonb_build_object('fail', v_fail); end if;
  if length(btrim(coalesce(p_by,''))) < 1 then raise exception 'bad_name'; end if;
  update forklift.checks set resolved_at = now(), resolved_by = left(btrim(p_by),40), resolved_note = left(coalesce(p_note,''),300) where check_date = p_date and has_issue;
  return jsonb_build_object('ok', true);
end $$;
create or replace function public.fl_admin_signoff(p_pw text, p_week date) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare v_fail text; nm text; sg text;
begin
  v_fail := forklift.verify(p_pw); if v_fail is not null then return jsonb_build_object('fail', v_fail); end if;
  select value into nm from forklift.settings where key='sup_name';  select value into sg from forklift.settings where key='sup_sig';
  if nm is null or sg is null then raise exception 'no_supervisor'; end if;
  if extract(isodow from p_week) <> 1 then raise exception 'bad_week'; end if;
  insert into forklift.signoffs(week_start, signed_by, signature) values (p_week, nm, sg)
    on conflict (week_start) do update set signed_by = excluded.signed_by, signature = excluded.signature, signed_at = now();
  return jsonb_build_object('ok', true);
end $$;
create or replace function public.fl_admin_signoffs(p_pw text, p_from date, p_to date, p_sig boolean) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare v_fail text;
begin
  v_fail := forklift.verify(p_pw); if v_fail is not null then return jsonb_build_object('fail', v_fail); end if;
  return coalesce((select jsonb_agg(jsonb_build_object('week_start', week_start, 'signed_by', signed_by, 'signed_at', signed_at, 'signature', case when coalesce(p_sig,false) then signature else null end))
    from forklift.signoffs where week_start between p_from - 7 and p_to), '[]'::jsonb);
end $$;
create or replace function public.fl_admin_set_supervisor(p_pw text, p_name text, p_sig text) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare v_fail text;
begin
  v_fail := forklift.verify(p_pw); if v_fail is not null then return jsonb_build_object('fail', v_fail); end if;
  if length(btrim(coalesce(p_name,''))) < 1 then raise exception 'bad_name'; end if;
  insert into forklift.settings(key,value) values ('sup_name', left(btrim(p_name),40)) on conflict (key) do update set value = excluded.value;
  if p_sig is not null and p_sig <> '' then
    if left(p_sig,22) <> 'data:image/png;base64,' or length(p_sig) > 80000 then raise exception 'bad_signature'; end if;
    insert into forklift.settings(key,value) values ('sup_sig', p_sig) on conflict (key) do update set value = excluded.value;
  end if;
  return jsonb_build_object('ok', true);
end $$;
create or replace function public.fl_admin_set_details(p_pw text, p_branch text, p_forklift_id text) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare v_fail text;
begin
  v_fail := forklift.verify(p_pw); if v_fail is not null then return jsonb_build_object('fail', v_fail); end if;
  insert into forklift.settings(key, value) values ('branch', left(coalesce(p_branch,''), 60)) on conflict (key) do update set value = excluded.value;
  insert into forklift.settings(key, value) values ('forklift_id', left(coalesce(p_forklift_id,''), 60)) on conflict (key) do update set value = excluded.value;
  return jsonb_build_object('ok', true);
end $$;
create or replace function public.fl_admin_set_operators(p_pw text, p_names text[]) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare v_fail text; n text;
begin
  v_fail := forklift.verify(p_pw); if v_fail is not null then return jsonb_build_object('fail', v_fail); end if;
  delete from forklift.operators where lower(name) <> all (select lower(btrim(x)) from unnest(coalesce(p_names,'{}')) x);
  foreach n in array coalesce(p_names, '{}') loop
    n := btrim(n);
    if forklift.valid_name(n) and not exists (select 1 from forklift.operators where lower(name) = lower(n)) then insert into forklift.operators(name) values (n); end if;
  end loop;
  return (select coalesce(jsonb_agg(jsonb_build_object('n', name, 's', pin_hash is not null) order by name), '[]'::jsonb) from forklift.operators);
end $$;
create or replace function public.fl_admin_reset_person(p_pw text, p_name text) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare v_fail text;
begin
  v_fail := forklift.verify(p_pw); if v_fail is not null then return jsonb_build_object('fail', v_fail); end if;
  update forklift.operators set signature = null, pin_hash = null, signed_at = null where name = p_name;
  delete from forklift.passkeys where operator = p_name;
  return jsonb_build_object('ok', true);
end $$;

-- ===== service-role-only helpers for the fl-passkey edge function (anon cannot call these) =====
create or replace function public.fl_sv_token_ok(p_op text, p_token text) returns boolean language sql security definer set search_path = forklift, extensions, public, pg_temp as $$ select forklift.token_ok(p_op, p_token) $$;
create or replace function public.fl_sv_mint(p_op text) returns text language sql security definer set search_path = forklift, extensions, public, pg_temp as $$ select forklift.mint(p_op) $$;
create or replace function public.fl_sv_pk_list(p_op text) returns jsonb language sql security definer set search_path = forklift, extensions, public, pg_temp as $$
  select coalesce(jsonb_agg(jsonb_build_object('id', id, 'public_key', public_key, 'counter', counter, 'transports', coalesce(to_jsonb(transports),'[]'::jsonb))), '[]'::jsonb) from forklift.passkeys where operator = p_op $$;
create or replace function public.fl_sv_pk_add(p_op text, p_id text, p_key text, p_counter bigint, p_transports text[]) returns void language sql security definer set search_path = forklift, extensions, public, pg_temp as $$
  insert into forklift.passkeys(id, operator, public_key, counter, transports) values (p_id, p_op, p_key, p_counter, p_transports) on conflict (id) do nothing $$;
create or replace function public.fl_sv_pk_counter(p_id text, p_counter bigint) returns void language sql security definer set search_path = forklift, extensions, public, pg_temp as $$ update forklift.passkeys set counter = p_counter where id = p_id $$;
create or replace function public.fl_sv_chal_put(p_sid text, p_challenge text, p_op text, p_kind text) returns void language sql security definer set search_path = forklift, extensions, public, pg_temp as $$
  with d as (delete from forklift.challenges where created_at < now() - interval '10 minutes')
  insert into forklift.challenges(sid, challenge, operator, kind) values (p_sid, p_challenge, p_op, p_kind) $$;
create or replace function public.fl_sv_chal_take(p_sid text, p_kind text) returns jsonb language sql security definer set search_path = forklift, extensions, public, pg_temp as $$
  with d as (delete from forklift.challenges where sid = p_sid and kind = p_kind and created_at > now() - interval '5 minutes' returning challenge, operator) select to_jsonb(d) from d $$;
revoke execute on function public.fl_sv_token_ok(text,text), public.fl_sv_mint(text), public.fl_sv_pk_list(text), public.fl_sv_pk_add(text,text,text,bigint,text[]),
  public.fl_sv_pk_counter(text,bigint), public.fl_sv_chal_put(text,text,text,text), public.fl_sv_chal_take(text,text) from public, anon, authenticated;
grant execute on function public.fl_sv_token_ok(text,text), public.fl_sv_mint(text), public.fl_sv_pk_list(text), public.fl_sv_pk_add(text,text,text,bigint,text[]),
  public.fl_sv_pk_counter(text,bigint), public.fl_sv_chal_put(text,text,text,text), public.fl_sv_chal_take(text,text) to service_role;
