-- Removes ALL forklift data, including the supervisor password. Only the forklift schema is touched.
delete from forklift.signoffs; delete from forklift.checks; delete from forklift.passkeys;
delete from forklift.operators; delete from forklift.attempts; delete from forklift.challenges; delete from forklift.settings;
