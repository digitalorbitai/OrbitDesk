-- Audit trail for follow-up tasks: who last changed a task, and a history of status changes.
--
-- The database records this itself (triggers read the signed-in user from the request token), so
-- it cannot be skipped or forged by a client, whether the change comes through the backend API or
-- straight to Supabase. Changes made with the service-role key (the Vapi webhook) have no signed-in
-- user, so they never overwrite who last changed a task and are not attributed to anyone.
--
-- The user id is stored without a foreign key and the display name is copied at the time of the
-- change, so the trail stays readable even if the staff account is later removed or renamed.

alter table public.follow_up_tasks
  add column updated_by uuid,
  add column updated_by_name text;

create table public.task_status_history (
  id bigint generated always as identity primary key,
  task_id bigint not null references public.follow_up_tasks (id) on delete cascade,
  from_status text,
  to_status text not null,
  changed_by uuid,
  changed_by_name text,
  changed_at timestamptz not null default now()
);

create index task_status_history_task_id_changed_at_idx
  on public.task_status_history (task_id, changed_at desc);

-- Staff can read the history (public.is_practice_staff() is the same check the other tables use).
-- Nobody writes it directly: only the trigger below does.
alter table public.task_status_history enable row level security;
create policy "staff read task history" on public.task_status_history
  for select to authenticated using (public.is_practice_staff());
revoke insert, update, delete, truncate on public.task_status_history from anon, authenticated;

-- Sets updated_by / updated_by_name from the signed-in user, ignoring any value the client sent.
create function public.stamp_task_modifier() returns trigger
language plpgsql security definer set search_path = public as $$
declare
  actor uuid := auth.uid();
begin
  if actor is not null then
    new.updated_by := actor;
    new.updated_by_name := (select full_name from public.profiles where id = actor);
  elsif tg_op = 'UPDATE' then
    new.updated_by := old.updated_by;
    new.updated_by_name := old.updated_by_name;
  else
    new.updated_by := null;
    new.updated_by_name := null;
  end if;
  return new;
end;
$$;

create trigger follow_up_tasks_stamp_modifier
  before insert or update on public.follow_up_tasks
  for each row execute function public.stamp_task_modifier();

-- Writes one history row each time a task's status changes.
create function public.log_task_status_change() returns trigger
language plpgsql security definer set search_path = public as $$
declare
  actor uuid := auth.uid();
begin
  if new.status is distinct from old.status then
    insert into public.task_status_history (task_id, from_status, to_status, changed_by, changed_by_name)
    values (
      new.id, old.status, new.status, actor,
      case when actor is not null then (select full_name from public.profiles where id = actor) end
    );
  end if;
  return null;
end;
$$;

create trigger follow_up_tasks_log_status_change
  after update on public.follow_up_tasks
  for each row execute function public.log_task_status_change();
