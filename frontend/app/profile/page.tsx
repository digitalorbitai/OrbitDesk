"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  changePassword,
  clearSession,
  getMe,
  hasStoredSession,
} from "@/lib/api-client";
import { APP_ROUTES, LOGIN_URL_PASSWORD_UPDATED } from "@/lib/api-constants";
import type { Profile } from "@/lib/api-types";
import { formatRoleLabel, isOfficeAdmin } from "@/lib/role-label";

export default function ProfilePage() {
  const router = useRouter();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [message, setMessage] = useState("");
  const [success, setSuccess] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!hasStoredSession()) {
      router.replace(APP_ROUTES.login);
      return;
    }
    getMe()
      .then((me) => {
        if (me.must_change_password) {
          router.replace(APP_ROUTES.changePassword);
          return;
        }
        setProfile(me);
      })
      .catch(() => router.replace(APP_ROUTES.login));
  }, [router]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setMessage("");
    setSuccess("");
    if (newPassword !== confirmPassword) {
      setMessage("New passwords do not match.");
      return;
    }
    if (newPassword === currentPassword) {
      setMessage("Your new password must be different from your current password.");
      return;
    }
    setBusy(true);
    try {
      await changePassword(currentPassword, newPassword);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      clearSession();
      router.replace(LOGIN_URL_PASSWORD_UPDATED);
      return;
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Password could not be changed.");
    } finally {
      setBusy(false);
    }
  }

  const backRoute =
    profile && (isOfficeAdmin(profile.role) || profile.is_internal_super_admin)
      ? APP_ROUTES.admin
      : APP_ROUTES.dashboard;

  return (
    <main className="min-h-screen bg-[#050B1D] px-6 py-10 text-white">
      <div className="mx-auto w-full max-w-2xl">
        <button
          onClick={() => router.push(backRoute)}
          className="text-sm font-medium text-[#8DB8FF] hover:underline"
        >
          ← Back
        </button>
        <p className="mt-8 text-xs font-semibold uppercase tracking-[0.3em] text-[#8DB8FF]">orbitDesk</p>
        <h1 className="mt-3 text-3xl font-bold">Your profile</h1>

        <section className="mt-8 rounded-3xl border border-white/10 bg-white/5 p-8 shadow-2xl">
          <dl className="grid gap-4 text-sm sm:grid-cols-3">
            <div>
              <dt className="text-[#B8CEEF]">Name</dt>
              <dd className="mt-1 font-semibold">{profile?.full_name || "—"}</dd>
            </div>
            <div>
              <dt className="text-[#B8CEEF]">Username</dt>
              <dd className="mt-1 break-all font-semibold">{profile?.email || "—"}</dd>
            </div>
            <div>
              <dt className="text-[#B8CEEF]">Role</dt>
              <dd className="mt-1 font-semibold">
                {profile?.is_internal_super_admin ? "Internal super-admin" : formatRoleLabel(profile?.role)}
              </dd>
            </div>
          </dl>
        </section>

        <form onSubmit={submit} className="mt-6 rounded-3xl border border-white/10 bg-white/5 p-8 shadow-2xl">
          <h2 className="text-xl font-bold">Update password</h2>
          <p className="mt-3 text-sm leading-6 text-[#B8CEEF]">
            You can update your password at any time. Enter your current password, then choose a new
            password of at least 12 characters with uppercase, lowercase, a number and a symbol.
          </p>
          {[
            ["Current password", currentPassword, setCurrentPassword, "current-password"],
            ["New password", newPassword, setNewPassword, "new-password"],
            ["Confirm new password", confirmPassword, setConfirmPassword, "new-password"],
          ].map(([label, value, setter, autoComplete]) => (
            <label key={label as string} className="mt-5 block text-sm font-medium">
              {label as string}
              <input
                type="password"
                required
                autoComplete={autoComplete as string}
                value={value as string}
                onChange={(event) =>
                  (setter as React.Dispatch<React.SetStateAction<string>>)(event.target.value)
                }
                className="mt-2 w-full rounded-xl border border-white/15 bg-[#08142E] px-4 py-3 text-white outline-none focus:border-[#367EE9]"
              />
            </label>
          ))}
          {message && (
            <p role="alert" className="mt-4 rounded-xl bg-red-500/15 px-4 py-3 text-sm text-red-100">
              {message}
            </p>
          )}
          {success && (
            <p role="status" className="mt-4 rounded-xl bg-emerald-500/15 px-4 py-3 text-sm text-emerald-100">
              {success}
            </p>
          )}
          <button
            disabled={busy || !profile}
            className="mt-6 w-full rounded-xl bg-gradient-to-r from-[#367EE9] to-[#7159E8] px-4 py-3 font-semibold disabled:opacity-60"
          >
            {busy ? "Updating password…" : "Update password"}
          </button>
        </form>
      </div>
    </main>
  );
}
