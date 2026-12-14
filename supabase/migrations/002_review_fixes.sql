-- Apply AFTER supabase/forklift-schema.sql (these REPLACE the same-named functions). Matches the live database as of 2026-12-14.
--  * supervisor edit drops the operator signature and records was_signed in the edit trail; history returns the trail
--  * enrolment only for names the supervisor added (no anonymous names)
--  * PIN: 5 wrong per 10 minutes locks briefly; 12 wrong in a day locks ('locked_day') until the supervisor resets the person (or 24h pass)
--  * supervisor password minimum 8 characters
--  * battery 0-100 and hours >= 0 enforced in the database
--  * history refuses ranges over 400 days
create or replace function forklift.charge_ok(p jsonb) returns boolean language plpgsql immutable set search_path = pg_catalog as $$
declare pct numeric; hrs numeric;
begin
  pct := (p->'charge'->>'pct')::numeric; hrs := (p->'charge'->>'hours')::numeric;
  return pct between 0 and 100 and hrs between 0 and 1000000;
exception when others then return false;
end $$;
revoke execute on function forklift.charge_ok(jsonb) from public, anon, authenticated;

create or replace function forklift.pin_check(p_op text, p_pin text) returns text language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare h text; sc text := 'pin:' || lower(p_op);
begin
  delete from forklift.attempts where at < now() - interval '1 day';
  if (select count(*) from forklift.attempts where scope = sc) >= 12 then return 'locked_day'; end if;
  if (select count(*) from forklift.attempts where scope = sc and at > now() - interval '10 minutes') >= 5 then return 'locked'; end if;
  select pin_hash into h from forklift.operators where name = p_op;
  if h is null then return 'not_signed'; end if;
  if p_pin is null or crypt(p_pin, h) <> h then insert into forklift.attempts(scope) values (sc); return 'bad_pin'; end if;
  delete from forklift.attempts where scope = sc;
  return null;
end $$;

create or replace function public.fl_enrol(p_operator text, p_signature text, p_pin text, p_old_pin text) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare v_fail text; nm text;
begin
  if not forklift.valid_name(p_operator) then raise exception 'bad_name'; end if;
  nm := forklift.canon(p_operator);
  if not exists (select 1 from forklift.operators where name = nm) then raise exception 'unknown_name'; end if;
  if p_signature is null or left(p_signature, 22) <> 'data:image/png;base64,' or length(p_signature) > 80000 then raise exception 'bad_signature'; end if;
  if p_pin is null or p_pin !~ '^[0-9]{4}$' then raise exception 'bad_pin_format'; end if;
  if exists (select 1 from forklift.operators where name = nm and pin_hash is not null) then
    v_fail := forklift.pin_check(nm, p_old_pin); if v_fail is not null then return jsonb_build_object('fail', v_fail); end if;
  end if;
  update forklift.operators set signature = p_signature, pin_hash = crypt(p_pin, gen_salt('bf')), signed_at = now() where name = nm;
  return jsonb_build_object('ok', true, 'name', nm, 'token', forklift.mint(nm));
end $$;

create or replace function public.fl_submit(p_operator text, p_token text, p_payload jsonb, p_has_issue boolean) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare n int; nm text; ex text; sig text;
begin
  if not forklift.valid_name(p_operator) then raise exception 'bad_name'; end if;
  nm := forklift.canon(p_operator);
  if not forklift.token_ok(nm, p_token) then raise exception 'auth_required'; end if;
  if p_payload is null or length(p_payload::text) > 30000 or not forklift.charge_ok(p_payload) then raise exception 'bad_payload'; end if;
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

create or replace function public.fl_admin_save(p_pw text, p_operator text, p_payload jsonb, p_has_issue boolean, p_reason text) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare v_fail text; c forklift.checks; nm text;
begin
  v_fail := forklift.verify(p_pw); if v_fail is not null then return jsonb_build_object('fail', v_fail); end if;
  if not forklift.valid_name(p_operator) then raise exception 'bad_name'; end if;
  nm := forklift.canon(p_operator);
  if p_payload is null or length(p_payload::text) > 30000 or not forklift.charge_ok(p_payload) then raise exception 'bad_payload'; end if;
  select * into c from forklift.checks where check_date = forklift.today();
  if c.check_date is null then
    insert into forklift.checks(check_date, operator, payload, has_issue) values (forklift.today(), nm, p_payload, coalesce(p_has_issue, false));
  else
    -- an edited record never carries the operator's signature: the operator did not sign these answers
    update forklift.checks set operator = nm, payload = p_payload, has_issue = coalesce(p_has_issue, false),
      signature = null,
      resolved_at = case when coalesce(p_has_issue,false) then c.resolved_at else null end,
      edits = edits || jsonb_build_array(jsonb_build_object('at', now(), 'reason', left(coalesce(p_reason,''), 200), 'was_operator', c.operator, 'was_payload', c.payload, 'was_signed', c.signature is not null))
    where check_date = forklift.today();
  end if;
  return jsonb_build_object('ok', true);
end $$;

create or replace function public.fl_admin_history(p_pw text, p_from date, p_to date, p_sig boolean) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare v_fail text;
begin
  v_fail := forklift.verify(p_pw); if v_fail is not null then return jsonb_build_object('fail', v_fail); end if;
  if p_to - p_from > 400 then raise exception 'range_too_long'; end if;
  return coalesce((select jsonb_agg(jsonb_build_object('date', check_date, 'operator', operator, 'submitted_at', submitted_at, 'has_issue', has_issue,
      'edited', jsonb_array_length(edits) > 0, 'payload', payload, 'resolved_at', resolved_at, 'resolved_by', resolved_by, 'resolved_note', resolved_note,
      'signature', case when coalesce(p_sig,false) then signature else null end, 'signed', signature is not null,
      'edits', case when coalesce(p_sig,false) then edits else null end) order by check_date desc)
    from forklift.checks where check_date between p_from and p_to), '[]'::jsonb);
end $$;

create or replace function public.fl_admin_reset_person(p_pw text, p_name text) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare v_fail text;
begin
  v_fail := forklift.verify(p_pw); if v_fail is not null then return jsonb_build_object('fail', v_fail); end if;
  update forklift.operators set signature = null, pin_hash = null, signed_at = null where name = p_name;
  delete from forklift.passkeys where operator = p_name;
  delete from forklift.attempts where scope = 'pin:' || lower(p_name);
  return jsonb_build_object('ok', true);
end $$;

create or replace function public.fl_set_password(p_old text, p_new text) returns jsonb language plpgsql security definer set search_path = forklift, extensions, public, pg_temp as $$
declare v_fail text;
begin
  if p_new is null or length(p_new) < 8 or length(p_new) > 72 then raise exception 'weak_password'; end if;
  if exists (select 1 from forklift.settings where key = 'admin_hash') then
    v_fail := forklift.verify(p_old); if v_fail is not null then return jsonb_build_object('fail', v_fail); end if;
  end if;
  insert into forklift.settings(key, value) values ('admin_hash', crypt(p_new, gen_salt('bf'))) on conflict (key) do update set value = excluded.value;
  return jsonb_build_object('ok', true);
end $$;
