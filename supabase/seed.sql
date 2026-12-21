-- LOCAL DEVELOPMENT SEED. Synthetic data only; never use these credentials anywhere real.
--   Dashboard login:  staff_001@example.com / QBXT5UkkY2Mble
--   Office admin login: admin_001@example.com, same password as staff_001.

insert into auth.users (
  instance_id, id, aud, role, email, encrypted_password, email_confirmed_at,
  raw_app_meta_data, raw_user_meta_data, created_at, updated_at,
  confirmation_token, recovery_token, email_change, email_change_token_new, email_change_token_current
) values (
  '00000000-0000-0000-0000-000000000000', '11111111-1111-1111-1111-111111111111',
  'authenticated', 'authenticated', 'staff_001@example.com',
  crypt('QBXT5UkkY2Mble', gen_salt('bf')), now(),
  '{"provider":"email","providers":["email"]}', '{}', now(), now(), '', '', '', '', ''
);
insert into auth.identities (id, user_id, provider_id, identity_data, provider, created_at, updated_at, last_sign_in_at)
values (
  gen_random_uuid(), '11111111-1111-1111-1111-111111111111', '11111111-1111-1111-1111-111111111111',
  '{"sub":"11111111-1111-1111-1111-111111111111","email":"staff_001@example.com","email_verified":true}',
  'email', now(), now(), now()
);

insert into orbitdesk.profiles (id, email, full_name, role)
values ('11111111-1111-1111-1111-111111111111', 'staff_001@example.com', 'Staff One', 'Front_Desk');

-- Office admin, to try the admin overview. It copies the password of staff_001, so
-- there is no second credential to look after.
insert into auth.users (
  instance_id, id, aud, role, email, encrypted_password, email_confirmed_at,
  raw_app_meta_data, raw_user_meta_data, created_at, updated_at,
  confirmation_token, recovery_token, email_change, email_change_token_new, email_change_token_current
)
select
  instance_id, '22222222-2222-2222-2222-222222222222', aud, role, 'admin_001@example.com',
  encrypted_password, now(), raw_app_meta_data, '{}', now(), now(), '', '', '', '', ''
from auth.users where id = '11111111-1111-1111-1111-111111111111';
insert into auth.identities (id, user_id, provider_id, identity_data, provider, created_at, updated_at, last_sign_in_at)
values (
  gen_random_uuid(), '22222222-2222-2222-2222-222222222222', '22222222-2222-2222-2222-222222222222',
  '{"sub":"22222222-2222-2222-2222-222222222222","email":"admin_001@example.com","email_verified":true}',
  'email', now(), now(), now()
);
insert into orbitdesk.profiles (id, email, full_name, role)
values ('22222222-2222-2222-2222-222222222222', 'admin_001@example.com', 'Admin One', 'Office_Admin');

insert into orbitdesk.office_settings (practice_name) values ('Demo Dental Clinic');

insert into orbitdesk.calls (
  vapi_call_id, caller_phone, caller_name, patient_name, patient_phone, patient_type,
  consent_status, call_started_at, call_duration_seconds, call_status, call_type, summary,
  transcript, follow_up_status, call_purpose, service_requested, reason_for_visit,
  preferred_appointment_datetime, requires_follow_up, follow_up_reason, priority,
  suggested_action, created_at
) values
('call_001', '+10000000001', 'participant_001', 'participant_001', '+10000000011', 'new_patient',
  'granted', now() - interval '2 hours', 184, 'completed', 'inbound',
  'New patient looking to book an appointment.', 'Synthetic transcript 001.', 'New',
  'appointment_request', 'Cleaning', 'Routine check-up', (now() + interval '1 day')::text,
  true, 'Patient requested an appointment', 'high',
  'Contact the patient promptly regarding the appointment within 48 hours', now() - interval '2 hours'),
('call_002', '+10000000002', 'participant_002', 'participant_002', null, 'existing_patient',
  'granted', now() - interval '5 hours', 95, 'completed', 'inbound',
  'Patient reporting a dental emergency.', 'Synthetic transcript 002.', 'In Progress',
  'emergency', null, 'Severe tooth pain', null,
  true, 'Dental emergency requiring clinic attention', 'high',
  'Review the emergency request and contact the caller promptly', now() - interval '5 hours'),
('call_003', '+10000000003', 'participant_003', 'participant_003', null, 'existing_patient',
  'granted', now() - interval '20 hours', 60, 'completed', 'inbound',
  'Caller enquiring about billing.', 'Synthetic transcript 003.', 'Resolved',
  'billing', null, null, null,
  true, 'Billing inquiry requires staff review', 'low',
  'Review the billing inquiry and respond if necessary', now() - interval '20 hours'),
('call_004', '+10000000004', 'Not provided', 'Not provided', null, null,
  'declined', now() - interval '3 hours', 20, null, null, null,
  null, 'Not applicable', null, null, null, null,
  null, null, null, null, now() - interval '3 hours'),
('call_005', '+10000000005', 'participant_005', 'participant_005', '+10000000055', 'new_patient',
  'granted', now() - interval '3 days', 140, 'completed', 'inbound',
  'Patient looking to cancel an appointment.', 'Synthetic transcript 005.', 'New',
  'cancellation', null, null, null,
  true, 'Patient requested appointment cancellation', 'medium',
  'Review and process the cancellation request', now() - interval '3 days'),
('call_006', '+10000000006', 'participant_006', 'participant_006', null, 'unknown',
  'granted', now() - interval '6 hours', 30, 'completed', 'inbound',
  'Caller contacted the clinic with a general inquiry.', 'Synthetic transcript 006.', 'Not applicable',
  'general_inquiry', null, null, null,
  false, null, 'low', 'No staff follow-up indicated by the call purpose', now() - interval '6 hours');

insert into orbitdesk.follow_up_tasks (call_id, title, description, caller_name, caller_phone, priority, status, completed_at)
select c.id, t.title, t.description, c.patient_name, coalesce(c.patient_phone, c.caller_phone), t.priority, t.status,
       case when t.status = 'Complete' then now() - interval '1 hour' end
from (values
  ('call_001', 'Follow up: appointment_request', 'Contact the patient to arrange a cleaning appointment for tomorrow.', 'High', 'To-Do'),
  ('call_002', 'Follow up: emergency', 'Contact the patient promptly regarding their reported dental emergency.', 'High', 'In Progress'),
  ('call_003', 'Follow up: billing', 'Contact the patient to address their billing inquiry.', 'Low', 'Complete'),
  ('call_005', 'Follow up: cancellation', 'Contact the patient to process cancellation of their existing appointment.', 'Normal', 'To-Do')
) as t(vapi_call_id, title, description, priority, status)
join orbitdesk.calls c on c.vapi_call_id = t.vapi_call_id;
