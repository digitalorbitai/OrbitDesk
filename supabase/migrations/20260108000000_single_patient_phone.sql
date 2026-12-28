-- Collapse phone storage to one field: orbitdesk.calls.patient_phone.
--
-- patient_phone is the final callback number: the confirmed calling number
-- or a caller-supplied alternate. The original Vapi caller ID and the copy
-- formerly stored on follow_up_tasks are not retained separately.
--
-- Historical backfill preference for calls where callback retention is
-- appropriate (a task exists, follow-up is required, or separate callback
-- consent was granted):
--   1. existing calls.patient_phone
--   2. linked follow_up_tasks.caller_phone
--   3. calls.caller_phone (raw Vapi caller ID)
-- Calls with no follow-up/callback context have patient_phone cleared rather
-- than copying caller ID into a callback field.
--
-- This migration is conditional so a fresh install using the updated
-- 20260107000000 schema (which already has only patient_phone) can run it as
-- a no-op apart from the comment/drop-if-exists statements.

alter table orbitdesk.calls
  add column if not exists patient_phone text;

do $$
declare
  has_calls_caller_phone boolean;
  has_tasks_caller_phone boolean;
  source_expression text;
  eligible_expression text;
  unresolved_count bigint;
  retained_without_context_count bigint;
begin
  select exists (
    select 1
    from information_schema.columns
    where table_schema = 'orbitdesk'
      and table_name = 'calls'
      and column_name = 'caller_phone'
  ) into has_calls_caller_phone;

  select exists (
    select 1
    from information_schema.columns
    where table_schema = 'orbitdesk'
      and table_name = 'follow_up_tasks'
      and column_name = 'caller_phone'
  ) into has_tasks_caller_phone;

  eligible_expression := $eligible$
    (
      coalesce(c.requires_follow_up, false)
      or c.structured_analysis ->> 'callbackConsent' = 'granted'
      or exists (
        select 1
        from orbitdesk.follow_up_tasks t
        where t.call_id = c.id
      )
    )
  $eligible$;

  if has_calls_caller_phone or has_tasks_caller_phone then
    source_expression := 'nullif(btrim(c.patient_phone), '''')';

    if has_tasks_caller_phone then
      source_expression := source_expression || $source$
        , (
            select nullif(btrim(t.caller_phone), '')
            from orbitdesk.follow_up_tasks t
            where t.call_id = c.id
            order by t.created_at desc, t.id desc
            limit 1
          )
      $source$;
    end if;

    if has_calls_caller_phone then
      source_expression := source_expression || ', nullif(btrim(c.caller_phone), '''')';
    end if;

    execute format(
      $sql$
        update orbitdesk.calls c
        set patient_phone = case
          when %s then coalesce(%s)
          else null
        end
      $sql$,
      eligible_expression,
      source_expression
    );

    -- Verification before either legacy column is dropped: every eligible
    -- call that had any legacy phone source must now have patient_phone.
    execute format(
      $sql$
        select count(*)
        from orbitdesk.calls c
        where %s
          and coalesce(%s) is not null
          and nullif(btrim(c.patient_phone), '') is null
      $sql$,
      eligible_expression,
      source_expression
    ) into unresolved_count;

    if unresolved_count <> 0 then
      raise exception 'single patient_phone backfill left % eligible calls unresolved', unresolved_count;
    end if;
  else
    -- Fresh-schema path: still enforce the retention rule.
    execute format(
      $sql$
        update orbitdesk.calls c
        set patient_phone = case when %s then c.patient_phone else null end
      $sql$,
      eligible_expression
    );
  end if;

  execute format(
    $sql$
      select count(*)
      from orbitdesk.calls c
      where not %s
        and nullif(btrim(c.patient_phone), '') is not null
    $sql$,
    eligible_expression
  ) into retained_without_context_count;

  if retained_without_context_count <> 0 then
    raise exception 'patient_phone retained for % calls without follow-up/callback context',
      retained_without_context_count;
  end if;
end
$$;

alter table orbitdesk.calls
  drop column if exists caller_phone;

alter table orbitdesk.follow_up_tasks
  drop column if exists caller_phone;

comment on column orbitdesk.calls.patient_phone is
  'Final callback number: confirmed calling number or caller-supplied alternate. The only stored phone number; follow-up tasks obtain it through call_id.';
