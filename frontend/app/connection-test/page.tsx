"use client";

import { useState } from "react";
import { checkApiHealth } from "@/lib/api-client";
import { API_BASE_URL } from "@/lib/api-constants";

export default function ConnectionTestPage() {
  const [message, setMessage] = useState("Not tested yet");
  const [loading, setLoading] = useState(false);

  async function testConnection() {
    setLoading(true);
    setMessage("Connecting to the backend API...");

    try {
      await checkApiHealth();
      setMessage(`Backend API reachable at ${API_BASE_URL}.`);
    } catch {
      setMessage(`Could not reach the backend API at ${API_BASE_URL}.`);
    }

    setLoading(false);
  }

  return (
    <main className="min-h-screen p-8">
      <h1 className="mb-4 text-2xl font-bold">
        Backend API Connection Test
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
