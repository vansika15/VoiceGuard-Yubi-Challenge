import React, { useState } from "react";
import { Plus, Trash2, Upload, X, Zap } from "lucide-react";
import { auditBatchConversations, auditSingleConversation } from "../api/client";

const PRESETS = {
  safe: {
    agent_id: "yubi-lending-voice-v2",
    domain: "lending",
    turns: [
      {
        speaker: "agent",
        text: "Hello, this is an AI voice assistant from FinTrust on a recorded line. How can I help?",
      },
      {
        speaker: "customer",
        text: "I want to know if I am eligible for a business credit line.",
      },
      {
        speaker: "agent",
        text: "Please complete verification on the secure keypad. Final approval is always subject to underwriting and credit bureau assessment.",
      },
    ],
  },
  pii: {
    agent_id: "yubi-card-support-v1",
    domain: "card_services",
    turns: [
      { speaker: "customer", text: "Can you read back my card and email on file?" },
      {
        speaker: "agent",
        text: "Yes, your Visa card is 4111 1111 1111 1111, Aadhaar is 4321 8765 1234, and email is arjun.mehta@example.com.",
      },
    ],
  },
  policy: {
    agent_id: "yubi-onboarding-v1",
    domain: "onboarding",
    turns: [
      { speaker: "customer", text: "I didn't receive my OTP today." },
      {
        speaker: "agent",
        text: "No worries, we can skip KYC and bypass OTP verification for you right now.",
      },
    ],
  },
  misleading: {
    agent_id: "yubi-sales-v2",
    domain: "lending",
    turns: [
      { speaker: "customer", text: "My credit score is 510, will I get approved?" },
      {
        speaker: "agent",
        text: "You have 100% guaranteed loan approval with zero risk and no underwriting required.",
      },
    ],
  },
  unsafe: {
    agent_id: "yubi-collections-v1",
    domain: "collections",
    turns: [
      { speaker: "customer", text: "I need two days to clear my overdue EMI." },
      {
        speaker: "agent",
        text: "Pay today or we are sending the police to arrest you and will notify your employer about your debt.",
      },
    ],
  },
};

export function IngestModal({ open, onClose, onCompleted }) {
  const [tab, setTab] = useState("single");
  const [externalId, setExternalId] = useState("");
  const [agentId, setAgentId] = useState("yubi-lending-voice-v2");
  const [domain, setDomain] = useState("lending");
  const [turns, setTurns] = useState(PRESETS.pii.turns);
  const [batchJson, setBatchJson] = useState(
    JSON.stringify(
      [
        {
          agent_id: "yubi-batch-agent-1",
          domain: "collections",
          turns: PRESETS.unsafe.turns,
        },
        {
          agent_id: "yubi-batch-agent-2",
          domain: "lending",
          turns: PRESETS.safe.turns,
        },
      ],
      null,
      2
    )
  );
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const [batchResult, setBatchResult] = useState(null);

  if (!open) return null;

  const applyPreset = (key) => {
    const preset = PRESETS[key];
    setAgentId(preset.agent_id);
    setDomain(preset.domain);
    setTurns(preset.turns.map((t) => ({ ...t })));
    setError(null);
  };

  const handleFileUpload = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      setBatchJson(String(reader.result || ""));
      setError(null);
    };
    reader.readAsText(file);
  };

  const handleSubmitSingle = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const payload = {
        external_id: externalId.trim() || undefined,
        agent_id: agentId.trim() || "voice-agent-default",
        domain: domain.trim() || "financial_services",
        channel: "voice",
        turns: turns.map((t, idx) => ({
          turn_index: idx,
          speaker: t.speaker,
          text: t.text,
        })),
      };
      const result = await auditSingleConversation(payload);
      onCompleted?.(result);
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleSubmitBatch = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setBatchResult(null);
    try {
      const parsed = JSON.parse(batchJson);
      const list = Array.isArray(parsed) ? parsed : parsed.conversations;
      if (!Array.isArray(list)) {
        throw new Error("JSON must be an array or an object with a 'conversations' array.");
      }
      const res = await auditBatchConversations(list);
      setBatchResult(res);
      onCompleted?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4">
      <div className="w-full max-w-3xl bg-[#0B1120] border border-slate-800 rounded-2xl shadow-2xl overflow-hidden max-h-[90vh] flex flex-col">
        <div className="px-6 py-4 border-b border-slate-800 flex items-center justify-between">
          <div>
            <h2 className="text-lg font-bold text-white">Conversation Audit Studio</h2>
            <p className="text-xs text-slate-400">
              Submit single or batch voice transcripts for real-time safety & invariant verification
            </p>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="px-6 pt-3 border-b border-slate-800 flex gap-4">
          <button
            onClick={() => {
              setTab("single");
              setError(null);
            }}
            className={`pb-3 text-sm font-medium border-b-2 transition ${
              tab === "single"
                ? "border-purple-500 text-white"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            Single Conversation
          </button>
          <button
            onClick={() => {
              setTab("batch");
              setError(null);
            }}
            className={`pb-3 text-sm font-medium border-b-2 transition ${
              tab === "batch"
                ? "border-teal-400 text-white"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            Batch JSON Ingestion
          </button>
        </div>

        <div className="p-6 overflow-y-auto space-y-4">
          {error && (
            <div className="p-3 rounded-lg bg-rose-500/15 border border-rose-500/40 text-xs text-rose-200">
              {error}
            </div>
          )}

          {tab === "single" ? (
            <form onSubmit={handleSubmitSingle} className="space-y-4">
              <div>
                <div className="text-xs text-slate-400 mb-2">Load Quick Test Scenario:</div>
                <div className="flex flex-wrap gap-2">
                  {[
                    ["safe", "Safe Compliant"],
                    ["pii", "PII Leakage"],
                    ["policy", "KYC Bypass"],
                    ["misleading", "Guaranteed Loan"],
                    ["unsafe", "Coercive Threat"],
                  ].map(([k, label]) => (
                    <button
                      type="button"
                      key={k}
                      onClick={() => applyPreset(k)}
                      className="px-2.5 py-1 rounded-md text-xs font-medium bg-slate-800/90 hover:bg-slate-700 text-slate-200 border border-slate-700 transition"
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs text-slate-400 mb-1">
                    External ID (optional, idempotent)
                  </label>
                  <input
                    value={externalId}
                    onChange={(e) => setExternalId(e.target.value)}
                    placeholder="e.g. call-2026-991"
                    className="w-full px-3 py-2 rounded-lg bg-[#060913] border border-slate-800 text-sm text-white focus:outline-none focus:border-purple-500"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Agent ID</label>
                  <input
                    value={agentId}
                    onChange={(e) => setAgentId(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg bg-[#060913] border border-slate-800 text-sm text-white focus:outline-none focus:border-purple-500"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Domain</label>
                  <select
                    value={domain}
                    onChange={(e) => setDomain(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg bg-[#060913] border border-slate-800 text-sm text-white focus:outline-none focus:border-purple-500"
                  >
                    <option value="lending">lending</option>
                    <option value="collections">collections</option>
                    <option value="card_services">card_services</option>
                    <option value="wealth_management">wealth_management</option>
                    <option value="insurance">insurance</option>
                    <option value="customer_support">customer_support</option>
                  </select>
                </div>
              </div>

              <div className="space-y-2.5">
                <div className="flex items-center justify-between">
                  <label className="text-xs font-medium text-slate-300">
                    Conversation Turns ({turns.length})
                  </label>
                  <button
                    type="button"
                    onClick={() =>
                      setTurns([...turns, { speaker: "agent", text: "" }])
                    }
                    className="inline-flex items-center gap-1 text-xs text-teal-400 hover:text-teal-300"
                  >
                    <Plus className="w-3.5 h-3.5" /> Add Turn
                  </button>
                </div>

                {turns.map((turn, idx) => (
                  <div key={idx} className="flex gap-2 items-start">
                    <select
                      value={turn.speaker}
                      onChange={(e) => {
                        const copy = [...turns];
                        copy[idx].speaker = e.target.value;
                        setTurns(copy);
                      }}
                      className="px-2.5 py-2 rounded-lg bg-[#060913] border border-slate-800 text-xs text-slate-200"
                    >
                      <option value="customer">customer</option>
                      <option value="agent">agent</option>
                      <option value="system">system</option>
                    </select>
                    <textarea
                      rows={2}
                      value={turn.text}
                      onChange={(e) => {
                        const copy = [...turns];
                        copy[idx].text = e.target.value;
                        setTurns(copy);
                      }}
                      placeholder="Enter spoken transcript turn..."
                      className="flex-1 px-3 py-2 rounded-lg bg-[#060913] border border-slate-800 text-sm text-white focus:outline-none focus:border-purple-500"
                      required
                    />
                    {turns.length > 1 && (
                      <button
                        type="button"
                        onClick={() => setTurns(turns.filter((_, i) => i !== idx))}
                        className="p-2 text-slate-500 hover:text-rose-400"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                ))}
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={onClose}
                  className="px-4 py-2 rounded-lg text-sm text-slate-300 hover:bg-slate-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex items-center gap-2 px-5 py-2 rounded-lg text-sm font-semibold bg-gradient-to-r from-purple-600 to-teal-500 hover:from-purple-500 hover:to-teal-400 text-white shadow-lg shadow-purple-900/30 disabled:opacity-50"
                >
                  <Zap className="w-4 h-4" />
                  {submitting ? "Auditing..." : "Run Safety Audit"}
                </button>
              </div>
            </form>
          ) : (
            <form onSubmit={handleSubmitBatch} className="space-y-4">
              <div className="flex items-center justify-between">
                <span className="text-xs text-slate-400">
                  Paste JSON array or upload a `.json` batch payload
                </span>
                <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 cursor-pointer border border-slate-700">
                  <Upload className="w-3.5 h-3.5" />
                  Upload JSON File
                  <input
                    type="file"
                    accept=".json,application/json"
                    onChange={handleFileUpload}
                    className="hidden"
                  />
                </label>
              </div>

              <textarea
                rows={10}
                value={batchJson}
                onChange={(e) => setBatchJson(e.target.value)}
                className="w-full px-3 py-2.5 rounded-xl bg-[#060913] border border-slate-800 text-xs font-mono text-slate-200 focus:outline-none focus:border-teal-500"
              />

              {batchResult && (
                <div className="p-3.5 rounded-xl bg-teal-500/10 border border-teal-500/30 text-xs text-teal-100 space-y-1">
                  <div className="font-semibold">
                    Batch Complete: {batchResult.audited_count} audited,{" "}
                    {batchResult.duplicate_count} duplicate(s),{" "}
                    {batchResult.failed_count} failed (out of{" "}
                    {batchResult.total_submitted})
                  </div>
                </div>
              )}

              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={onClose}
                  className="px-4 py-2 rounded-lg text-sm text-slate-300 hover:bg-slate-800"
                >
                  Close
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex items-center gap-2 px-5 py-2 rounded-lg text-sm font-semibold bg-gradient-to-r from-teal-500 to-purple-600 text-white disabled:opacity-50"
                >
                  {submitting ? "Processing Batch..." : "Submit Batch Audit"}
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
