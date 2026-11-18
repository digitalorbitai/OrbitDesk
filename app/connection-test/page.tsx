
"use client";

import { useState } from "react";
import { supabase } from "@/lib/supabase";

export default function ConnectionTestPage() {
  const [message, setMessage] = useState("Not tested yet");
  const [loading, setLoading] = useState(false);

  async function testConnection() {
    setLoading(true);
    setMessage("Connecting to Supabase...");

    const { data, error } = await supabase.auth.getSession();

if (error) {
  setMessage(`Supabase responded with an error: ${error.message}`);
} else {
  setMessage(
    "Supabase connection successful. Authentication is not configured yet."
  );
}

setLoading(false);
return;

    if (error) {
      setMessage(`Request returned an error: ${error.message}`);
    } else {
      setMessage(
        "Supabase API responded successfully. The result may be empty because staff login is not configured yet."
      );
    }

    setLoading(false);
  }

  return (
    <main className="min-h-screen p-8">
      <h1 className="mb-4 text-2xl font-bold">
        Supabase Connection Test
      </h1>

      <button
        onClick={testConnection}
        disabled={loading}
        className="rounded-lg bg-blue-600 px-4 py-2 text-white disabled:opacity-50"
      >
        {loading ? "Testing..." : "Test connection"}
      </button>

      <p className="mt-4">{message}</p>
    </main>
  );
}
