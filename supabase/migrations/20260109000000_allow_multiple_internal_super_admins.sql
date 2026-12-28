-- Digital Orbit may have more than one internal super-admin (for example,
-- Saket and Dhiraj). Clinic roles remain restricted by profiles_role_check,
-- and clinic user queries continue to exclude internal super-admins.
drop index if exists orbitdesk.profiles_one_internal_super_admin;
