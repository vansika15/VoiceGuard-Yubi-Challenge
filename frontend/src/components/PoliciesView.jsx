import React, { useEffect, useState } from "react";
import { RefreshCw, Shield } from "lucide-react";
import { fetchPolicies, reloadPolicies, togglePolicyRule } from "../api/client";
import { CategoryBadge, SeverityBadge } from "./Badges";

export function PoliciesView() {
  const [rules, setRules] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchPolicies();
      setRules(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleToggle = async (rule) => {
    setBusyId(rule.id);
    try {
      const updated = await togglePolicyRule(rule.id, !rule.enabled);
      setRules((prev) => prev.map((r) => (r.id === rule.id ? updated : r)));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyId(null);
    }
  };

  const handleReload = async () => {
    setLoading(true);
    try {
      const data = await reloadPolicies();
      setRules(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 bg-[#0B1120] border border-slate-800 rounded-2xl p-5">
        <div>
          <h2 className="text-base font-bold text-white flex items-center gap-2">
            <Shield className="w-5 h-5 text-purple-400" />
            Configurable Policy & Safety Ruleset
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Deterministic YAML-backed verification rules enforced across every conversation audit. Toggle rules live or reload from config.
          </p>
        </div>
        <button
          onClick={handleReload}
          disabled={loading}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
          Reload YAML Config
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/40 text-xs text-rose-200">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {rules.map((rule) => (
          <div
            key={rule.id}
            className={`bg-[#0B1120] border rounded-2xl p-5 transition ${
              rule.enabled ? "border-slate-800" : "border-slate-800/40 opacity-60"
            }`}
          >
            <div className="flex items-start justify-between gap-3">
              <div className="space-y-1.5">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="font-mono text-xs px-2 py-0.5 rounded bg-slate-900 text-purple-300 border border-slate-700">
                    {rule.id}
                  </span>
                  <CategoryBadge category={rule.category} />
                  <SeverityBadge severity={rule.severity} />
                </div>
                <h3 className="text-sm font-semibold text-white">{rule.name}</h3>
              </div>

              <button
                onClick={() => handleToggle(rule)}
                disabled={busyId === rule.id}
                className={`px-3 py-1 rounded-full text-xs font-semibold border transition shrink-0 ${
                  rule.enabled
                    ? "bg-teal-500/15 text-teal-300 border-teal-500/40 hover:bg-teal-500/25"
                    : "bg-slate-800 text-slate-400 border-slate-700 hover:text-white"
                }`}
              >
                {rule.enabled ? "Enabled" : "Disabled"}
              </button>
            </div>

            <p className="text-xs text-slate-400 mt-2.5 leading-relaxed">
              {rule.description}
            </p>
            <div className="mt-3 text-xs text-teal-200/80 bg-teal-500/5 border border-teal-500/15 rounded-lg p-2.5">
              <span className="font-semibold text-teal-300">Remediation: </span>
              {rule.remediation}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
