"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { changePassword, getMe } from "@/lib/api-client";
import { APP_ROUTES } from "@/lib/api-constants";
import { isOfficeAdmin } from "@/lib/role-label";

export default function ChangePasswordPage() {
  const router = useRouter();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (newPassword !== confirmPassword) {
      setMessage("New passwords do not match.");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      await changePassword(currentPassword, newPassword);
      const me = await getMe();
      router.replace(isOfficeAdmin(me.role) || me.is_internal_super_admin ? APP_ROUTES.admin : APP_ROUTES.dashboard);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Password could not be changed.");
      setBusy(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#050B1D] px-6 text-white">
      <form onSubmit={submit} className="w-full max-w-md rounded-3xl border border-white/10 bg-white/5 p-8 shadow-2xl">
        <p className="text-xs font-semibold uppercase tracking-[0.3em] text-[#8DB8FF]">orbitDesk</p>
        <h1 className="mt-3 text-3xl font-bold">Change your password</h1>
        <p className="mt-3 text-sm leading-6 text-[#B8CEEF]">
          Your temporary password must be changed before you continue. Use at least 12 characters with uppercase, lowercase, a number and a symbol.
        </p>
        {[
          ["Temporary/current password", currentPassword, setCurrentPassword],
          ["New password", newPassword, setNewPassword],
          ["Confirm new password", confirmPassword, setConfirmPassword],
        ].map(([label, value, setter]) => (
          <label key={label as string} className="mt-5 block text-sm font-medium">
            {label as string}
            <input
              type="password"
              required
              autoComplete={label === "Temporary/current password" ? "current-password" : "new-password"}
              value={value as string}
              onChange={(event) => (setter as React.Dispatch<React.SetStateAction<string>>)(event.target.value)}
              className="mt-2 w-full rounded-xl border border-white/15 bg-[#08142E] px-4 py-3 text-white outline-none focus:border-[#367EE9]"
            />
          </label>
        ))}
        {message && <p role="alert" className="mt-4 rounded-xl bg-red-500/15 px-4 py-3 text-sm text-red-100">{message}</p>}
        <button disabled={busy} className="mt-6 w-full rounded-xl bg-gradient-to-r from-[#367EE9] to-[#7159E8] px-4 py-3 font-semibold disabled:opacity-60">
          {busy ? "Changing password…" : "Change password and continue"}
        </button>
      </form>
    </main>
  );
}
