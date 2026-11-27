// Display labels for the staff roles stored on the profile.
//
// Stored values never change here: Front_Desk renders as "Front Desk" and
// Office_Admin keeps its underscore, exactly as Saket wrote them. Unknown
// values render as-is so a future role is never silently renamed.

export function formatRoleLabel(role: string | null | undefined): string {
  if (role === "Front_Desk") return "Front Desk";
  if (role === "Office_Admin") return "Office_Admin";
  if (!role) return "Team member";
  return role;
}

export function isOfficeAdmin(role: string | null | undefined): boolean {
  return role === "Office_Admin";
}
