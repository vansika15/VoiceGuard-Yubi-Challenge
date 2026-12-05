import React, { useEffect, useState } from "react";
import { AlertOctagon, RefreshCw } from "lucide-react";
import { fetchFailures } from "../api/client";

export function FailuresView() {
  const [failures, setFailures] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const data = await fetchFailures(50, 0);
      setFailures(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 bg-[#0B1120] border border-slate-800 rounded-2xl p-5">
        <div>
          <h2 className="text-base font-bold text-white flex items-center gap-2">
            <AlertOctagon className="w-5 h-5 text-amber-400" />
            Failed Processing & Conflict Audit Log (INV-004)
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Invariant guarantee: malformed payloads, validation errors, and conflicting duplicate ingestions are always recorded and never silently dropped.
          </p>
        </div>
        <button
          onClick={load}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {failures.length === 0 ? (
        <div className="bg-[#0B1120] border border-slate-800 rounded-2xl p-8 text-center text-sm text-slate-400">
          No failed processing records logged yet. Invalid payloads or conflicting duplicates will appear here automatically.
        </div>
      ) : (
        <div className="bg-[#0B1120] border border-slate-800 rounded-2xl overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-900/80 text-slate-400 uppercase tracking-wider border-b border-slate-800">
                <tr>
                  <th className="px-4 py-3">Failure ID</th>
                  <th className="px-4 py-3">Error Code</th>
                  <th className="px-4 py-3">Conversation / External ID</th>
                  <th className="px-4 py-3">Reason</th>
                  <th className="px-4 py-3">Occurred At</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/80">
                {failures.map((f) => (
                  <tr key={f.id} className="hover:bg-slate-900/40">
                    <td className="px-4 py-3 font-mono text-slate-300">{f.id}</td>
                    <td className="px-4 py-3">
                      <span className="px-2 py-0.5 rounded bg-rose-500/15 text-rose-300 border border-rose-500/30 font-mono">
                        {f.error_code}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-mono text-slate-400">
                      {f.conversation_id || f.external_id || "unassigned"}
                    </td>
                    <td className="px-4 py-3 text-slate-300 max-w-md truncate">
                      {f.error_message}
                    </td>
                    <td className="px-4 py-3 text-slate-400 font-mono">
                      {new Date(f.occurred_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
