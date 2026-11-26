-- Keep the name as the caller gave it when it is not in Latin letters.
--
-- When a caller's name arrives in Devanagari, the backend saves a Latin spelling in caller_name
-- (and patient_name) so staff can read and say it, and keeps the text exactly as received in
-- original_name. It is null when the name was already in Latin letters, so a null here means
-- "nothing was converted".
--
-- Safe to run more than once. Apply it before deploying a backend version that writes the column.

alter table public.calls add column if not exists original_name text;
alter table public.follow_up_tasks add column if not exists original_name text;

comment on column public.calls.original_name is
  'caller_name as received, kept only when it was converted to Latin letters (e.g. from Devanagari).';
comment on column public.follow_up_tasks.original_name is
  'caller_name as received, kept only when it was converted to Latin letters (e.g. from Devanagari).';
