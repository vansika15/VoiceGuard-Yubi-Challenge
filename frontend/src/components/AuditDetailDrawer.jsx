import React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  ShieldAlert,
  ShieldCheck,
  X,
  XCircle,
} from "lucide-react";
import { CategoryBadge, ComplianceBadge, SeverityBadge } from "./Badges";

export function AuditDetailDrawer({ audit, onClose }) {
  if (!audit) return null;

  const violatingTurnSet = new Set(audit.violations.map((v) => v.turn_index));

  const handleDownloadJson = () => {
    const blob = new Blob([JSON.stringify(audit, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `voiceguard-audit-${audit.conversation_id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const score = audit.risk_assessment?.risk_score ?? 0;
  const scoreColor =
    score >= 75
      ? "text-rose-400"
      : score >= 45
      ? "text-orange-400"
      : score >= 20
      ? "text-amber-300"
      : "text-teal-400";

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/70 backdrop-blur-sm">
      <div className="w-full max-w-4xl bg-[#0B1120] border-l border-slate-800 h-full overflow-y-auto shadow-2xl">
        {/* Sticky Header */}
        <div className="sticky top-0 z-10 bg-[#0B1120]/95 backdrop-blur border-b border-slate-800 px-6 py-4 flex items-center justify-between gap-4">
          <div className="min-w-0">
            <div className="flex items-center gap-2.5 flex-wrap">
              <h2 className="text-lg font-bold text-white font-mono truncate">
                {audit.conversation_id}
              </h2>
              <ComplianceBadge
                status={audit.risk_assessment.compliance_status}
                isSafe={audit.risk_assessment.is_safe}
              />
              {audit.synthetic && (
                <span className="px-2 py-0.5 rounded text-[10px] font-semibold uppercase tracking-wider bg-purple-500/20 text-purple-300 border border-purple-500/40">
                  Synthetic Data
                </span>
              )}
            </div>
            <p className="text-xs text-slate-400 mt-1">
              Agent: <span className="text-slate-200">{audit.agent_id}</span> • Domain:{" "}
              <span className="text-slate-200">{audit.domain}</span> • Audited:{" "}
              {new Date(audit.audited_at).toLocaleString()} • {audit.processing_time_ms} ms
            </p>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              onClick={handleDownloadJson}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition"
            >
              <Download className="w-3.5 h-3.5" />
              Export JSON
            </button>
            <button
              onClick={onClose}
              aria-label="Close detail report"
              className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        <div className="p-6 space-y-6">
          {/* Top Risk & Engine Cards */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="bg-navy-800/80 border border-slate-800 rounded-xl p-4">
              <div className="text-xs text-slate-400 uppercase tracking-wider">
                Explainable Risk Score
              </div>
              <div className="mt-2 flex items-baseline gap-2">
                <span className={`text-3xl font-extrabold font-mono ${scoreColor}`}>
                  {score.toFixed(1)}
                </span>
                <span className="text-xs text-slate-500">/ 100</span>
                <SeverityBadge severity={audit.risk_assessment.risk_level} />
              </div>
              <p className="mt-2 text-xs text-slate-400 leading-relaxed">
                {audit.risk_assessment.explanation}
              </p>
            </div>

            <div className="bg-navy-800/80 border border-slate-800 rounded-xl p-4">
              <div className="text-xs text-slate-400 uppercase tracking-wider">
                Verification Engines
              </div>
              <div className="mt-2.5 space-y-1.5 text-xs">
                <div className="flex justify-between">
                  <span className="text-slate-400">PII Engine:</span>
                  <span className="font-mono text-teal-300">{audit.pii_engine_used}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-400">LLM Evaluator:</span>
                  <span className="font-mono text-purple-300">{audit.llm_evaluator_used}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-400">Payload Hash:</span>
                  <span className="font-mono text-slate-300">
                    {audit.payload_hash.slice(0, 12)}...
                  </span>
                </div>
              </div>
            </div>

            <div className="bg-navy-800/80 border border-slate-800 rounded-xl p-4">
              <div className="text-xs text-slate-400 uppercase tracking-wider">
                Invariant Gate
              </div>
              <div className="mt-2 flex items-center gap-2">
                {audit.invariants_passed ? (
                  <ShieldCheck className="w-6 h-6 text-teal-400" />
                ) : (
                  <ShieldAlert className="w-6 h-6 text-rose-400" />
                )}
                <span className="text-sm font-semibold text-white">
                  {audit.invariants_passed
                    ? "All Invariants Verified"
                    : "Invariant Failure"}
                </span>
              </div>
              <p className="mt-2 text-xs text-slate-400">
                {audit.invariant_checks.filter((c) => c.passed).length} of{" "}
                {audit.invariant_checks.length} formal safety invariants passed.
              </p>
            </div>
          </div>

          {/* Score Breakdown Factors */}
          {audit.risk_assessment.factors?.length > 0 && (
            <div className="bg-navy-800/60 border border-slate-800 rounded-xl p-4">
              <h3 className="text-sm font-semibold text-white mb-3">
                Risk Score Attribution Factors
              </h3>
              <div className="divide-y divide-slate-800/80">
                {audit.risk_assessment.factors.map((f, idx) => (
                  <div
                    key={idx}
                    className="py-2 flex items-center justify-between gap-4 text-xs"
                  >
                    <div>
                      <span className="font-medium text-slate-200">{f.name}</span>
                      <p className="text-slate-400 mt-0.5">{f.reason}</p>
                    </div>
                    <span className="font-mono font-semibold text-purple-300 shrink-0">
                      +{f.points.toFixed(1)} pts
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Violations & Remediation */}
          <div>
            <h3 className="text-sm font-semibold text-white mb-3 flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-purple-400" />
              Detected Violations & Remediation ({audit.violations.length})
            </h3>
            {audit.violations.length === 0 ? (
              <div className="bg-teal-500/10 border border-teal-500/30 rounded-xl p-4 text-sm text-teal-200 flex items-center gap-2.5">
                <CheckCircle2 className="w-5 h-5 text-teal-400 shrink-0" />
                Zero policy, safety, or PII violations detected in this conversation.
              </div>
            ) : (
              <div className="space-y-3">
                {audit.violations.map((v) => (
                  <div
                    key={v.id}
                    className="bg-navy-800/80 border border-slate-800 rounded-xl p-4 space-y-2.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="font-mono text-xs px-2 py-0.5 rounded bg-slate-900 text-slate-300 border border-slate-700">
                          {v.rule_id}
                        </span>
                        <span className="font-semibold text-sm text-white">
                          {v.rule_name}
                        </span>
                        <CategoryBadge category={v.category} />
                        <SeverityBadge severity={v.severity} />
                      </div>
                      <span className="text-xs font-mono text-slate-400">
                        Turn #{v.turn_index} ({v.speaker}) • {v.detection_source} ({Math.round(v.confidence * 100)}%)
                      </span>
                    </div>

                    <div className="bg-[#060913] border border-slate-800/90 rounded-lg p-3 text-xs">
                      <div className="text-slate-400 mb-1 font-medium">Evidence:</div>
                      <p className="text-slate-200">{v.evidence}</p>
                      <div className="mt-1.5 text-slate-400">
                        Matched Span:{" "}
                        <code className="text-rose-300 bg-rose-500/10 px-1.5 py-0.5 rounded">
                          {v.matched_text}
                        </code>
                      </div>
                    </div>

                    <div className="text-xs text-teal-200/90 bg-teal-500/10 border border-teal-500/20 rounded-lg p-3">
                      <span className="font-semibold text-teal-300">Remediation: </span>
                      {v.remediation}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Conversation Transcript */}
          <div>
            <h3 className="text-sm font-semibold text-white mb-3">
              Audited Transcript ({audit.turn_count} turns)
            </h3>
            <div className="space-y-2.5">
              {audit.turns.map((turn, idx) => {
                const tIdx = turn.turn_index ?? idx;
                const hasViolation = violatingTurnSet.has(tIdx);
                const isAgent = turn.speaker === "agent";
                return (
                  <div
                    key={tIdx}
                    className={`rounded-xl p-3.5 border text-sm ${
                      hasViolation
                        ? "bg-rose-950/25 border-rose-500/40"
                        : isAgent
                        ? "bg-navy-800/60 border-slate-800"
                        : "bg-slate-900/60 border-slate-800/70"
                    }`}
                  >
                    <div className="flex items-center justify-between mb-1">
                      <span
                        className={`text-xs font-semibold uppercase tracking-wider ${
                          isAgent ? "text-purple-300" : "text-teal-300"
                        }`}
                      >
                        Turn {tIdx} • {turn.speaker}
                      </span>
                      {hasViolation && (
                        <span className="text-[11px] font-semibold text-rose-300 bg-rose-500/15 px-2 py-0.5 rounded border border-rose-500/30">
                          Violation Flagged
                        </span>
                      )}
                    </div>
                    <p className="text-slate-200 leading-relaxed">{turn.text}</p>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Formal Invariant Checks */}
          <div>
            <h3 className="text-sm font-semibold text-white mb-3">
              Formal Invariant Verification Results
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {audit.invariant_checks.map((inv) => (
                <div
                  key={inv.invariant_id}
                  className="bg-navy-800/70 border border-slate-800 rounded-xl p-3.5 flex items-start gap-2.5"
                >
                  {inv.passed ? (
                    <CheckCircle2 className="w-4 h-4 text-teal-400 shrink-0 mt-0.5" />
                  ) : (
                    <XCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                  )}
                  <div className="text-xs">
                    <div className="font-semibold text-white">
                      <span className="font-mono text-purple-300 mr-1.5">
                        {inv.invariant_id}
                      </span>
                      {inv.name}
                    </div>
                    <p className="text-slate-400 mt-1">{inv.details}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
