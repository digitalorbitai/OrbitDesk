-- Tests for the follow-up task audit trail (migration 20260102000000_task_audit_trail.sql).
-- Run with: npx supabase test db   (needs the local stack running; changes are rolled back)
begin;
select plan(14);

-- Synthetic staff member, a second user with no staff profile, and one call with one task.
insert into auth.users (id, instance_id, aud, role, email)
values
  ('aaaaaaaa-0000-0000-0000-000000000001', '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated', 'audit_staff@example.com'),
  ('aaaaaaaa-0000-0000-0000-000000000002', '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated', 'audit_outsider@example.com');
insert into public.profiles (id, full_name, role)
values ('aaaaaaaa-0000-0000-0000-000000000001', 'Audit Staff', 'receptionist');
insert into public.calls (vapi_call_id) values ('audit_call_001');
insert into public.follow_up_tasks (call_id, title)
select id, 'Audit task' from public.calls where vapi_call_id = 'audit_call_001';

-- A task created with the service role has no modifier and no history.
select is(
  (select updated_by from public.follow_up_tasks where title = 'Audit task'), null,
  'a new task has no modifier');
select is(
  (select count(*) from public.task_status_history where task_id = (select id from public.follow_up_tasks where title = 'Audit task')), 0::bigint,
  'a new task has no history');

-- Staff change the status (and try to forge the modifier).
set local role authenticated;
select set_config('request.jwt.claims',
  '{"sub":"aaaaaaaa-0000-0000-0000-000000000001","role":"authenticated"}', true);

update public.follow_up_tasks
set status = 'In Progress', updated_by = 'aaaaaaaa-0000-0000-0000-000000000002', updated_by_name = 'Someone Else'
where title = 'Audit task';

select is(
  (select updated_by from public.follow_up_tasks where title = 'Audit task'),
  'aaaaaaaa-0000-0000-0000-000000000001'::uuid,
  'the modifier is the signed-in user, not a value sent by the client');
select is(
  (select updated_by_name from public.follow_up_tasks where title = 'Audit task'), 'Audit Staff',
  'the modifier name comes from the staff profile');
select is(
  (select count(*) from public.task_status_history), 1::bigint,
  'a status change writes one history row');
select results_eq(
  $$ select from_status, to_status, changed_by, changed_by_name from public.task_status_history $$,
  $$ values ('To-Do'::text, 'In Progress'::text, 'aaaaaaaa-0000-0000-0000-000000000001'::uuid, 'Audit Staff'::text) $$,
  'the history row records old status, new status and who');

-- Editing something other than the status does not add history.
update public.follow_up_tasks set description = 'Edited' where title = 'Audit task';
select is(
  (select count(*) from public.task_status_history), 1::bigint,
  'a change that leaves the status alone adds no history');

-- Staff can read the history but cannot write it.
select is(
  (select count(*) from public.task_status_history), 1::bigint,
  'staff can read the history');
select throws_ok(
  $$ insert into public.task_status_history (task_id, to_status)
     select id, 'Complete' from public.follow_up_tasks where title = 'Audit task' $$,
  '42501', null, 'staff cannot insert history directly');
select throws_ok(
  $$ delete from public.task_status_history $$,
  '42501', null, 'staff cannot delete history');

-- A signed-in user without a staff profile sees no history.
select set_config('request.jwt.claims',
  '{"sub":"aaaaaaaa-0000-0000-0000-000000000002","role":"authenticated"}', true);
select is(
  (select count(*) from public.task_status_history), 0::bigint,
  'a user without a staff profile cannot read the history');

-- The service role (the Vapi webhook) has no signed-in user.
reset role;
select set_config('request.jwt.claims', '', true);

update public.follow_up_tasks set description = 'Refreshed by the webhook' where title = 'Audit task';
select is(
  (select updated_by from public.follow_up_tasks where title = 'Audit task'),
  'aaaaaaaa-0000-0000-0000-000000000001'::uuid,
  'a system update does not erase who last changed the task');

update public.follow_up_tasks set status = 'Complete' where title = 'Audit task';
select results_eq(
  $$ select to_status, changed_by from public.task_status_history order by id desc limit 1 $$,
  $$ values ('Complete'::text, null::uuid) $$,
  'a status change with no signed-in user is recorded without an actor');
select is(
  (select updated_by from public.follow_up_tasks where title = 'Audit task'),
  'aaaaaaaa-0000-0000-0000-000000000001'::uuid,
  'and the task keeps its last staff modifier');

select * from finish();
rollback;
