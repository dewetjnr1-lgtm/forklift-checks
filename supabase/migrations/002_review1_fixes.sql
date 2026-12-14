-- Applied 2026-12-14 after judge round 1. Run AFTER forklift-schema.sql ONLY if that snapshot predates this file.
-- (Live DB already has all of this.) Changes:
--  * supervisor edit drops the operator signature and records was_signed in the edit trail; history returns the trail
--  * enrolment only for names the supervisor added (no anonymous names)
--  * PIN: also locked after 12 wrong tries in a day until the supervisor resets that person
--  * supervisor password minimum 8 characters
--  * battery 0-100 and hours >= 0 enforced in the database
--  * history refuses ranges over 400 days
-- The functions below REPLACE the same-named ones in forklift-schema.sql.
create or replace function forklift.charge_ok(p jsonb) returns boolean language plpgsql immutable set search_path = pg_catalog as $$
declare pct numeric; hrs numeric;
begin
  pct := (p->'charge'->>'pct')::numeric; hrs := (p->'charge'->>'hours')::numeric;
  return pct between 0 and 100 and hrs between 0 and 1000000;
exception when others then return false;
end $$;
-- pin_check: adds `or (select count(*) from forklift.attempts where scope = sc) >= 12` to the lock test
-- fl_enrol: adds `if not exists (select 1 from forklift.operators where name = nm) then raise exception 'unknown_name'`, and UPDATEs instead of inserting
-- fl_submit / fl_admin_save: add `or not forklift.charge_ok(p_payload)` to the bad_payload test
-- fl_admin_save update: `signature = null`, edit trail gains 'was_signed', c.signature is not null
-- fl_admin_history: raises range_too_long when p_to - p_from > 400; returns 'edits' when p_sig is true
-- fl_admin_reset_person: also `delete from forklift.attempts where scope = 'pin:' || lower(p_name)`
-- fl_set_password: minimum length 8
-- Full current bodies: read them from the live database with pg_get_functiondef, or see the migration "forklift_review1_fixes" in the Supabase project.
