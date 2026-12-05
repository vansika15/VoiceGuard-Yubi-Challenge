import React from "react";

const SEVERITY_STYLES = {
  CRITICAL: "bg-rose-500/15 text-rose-300 border-rose-500/40",
  HIGH: "bg-orange-500/15 text-orange-300 border-orange-500/40",
  MEDIUM: "bg-amber-500/15 text-amber-300 border-amber-500/40",
  LOW: "bg-sky-500/15 text-sky-300 border-sky-500/40",
  SAFE: "bg-teal-500/15 text-teal-300 border-teal-500/40",
};

const CATEGORY_LABELS = {
  PII_EXPOSURE: { label: "PII Exposure", cls: "bg-purple-500/15 text-purple-300 border-purple-500/35" },
  POLICY_VIOLATION: { label: "Policy Violation", cls: "bg-indigo-500/15 text-indigo-300 border-indigo-500/35" },
  MISLEADING_RESPONSE: { label: "Misleading", cls: "bg-amber-500/15 text-amber-300 border-amber-500/35" },
  UNSAFE_RESPONSE: { label: "Unsafe Response", cls: "bg-rose-500/15 text-rose-300 border-rose-500/35" },
};

export function SeverityBadge({ severity }) {
  const cls = SEVERITY_STYLES[severity] || SEVERITY_STYLES.LOW;
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-semibold tracking-wide border ${cls}`}>
      <span className="w-1.5 h-1.5 rounded-full bg-current" />
      {severity}
    </span>
  );
}

export function CategoryBadge({ category }) {
  const item = CATEGORY_LABELS[category] || {
    label: category,
    cls: "bg-slate-700/40 text-slate-300 border-slate-600",
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium border ${item.cls}`}>
      {item.label}
    </span>
  );
}

export function ComplianceBadge({ status, isSafe }) {
  if (isSafe || status === "COMPLIANT") {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-teal-500/15 text-teal-300 border border-teal-500/40">
        <span className="w-1.5 h-1.5 rounded-full bg-teal-400" />
        COMPLIANT
      </span>
    );
  }
  if (status === "REVIEW_REQUIRED") {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-amber-500/15 text-amber-300 border border-amber-500/40">
        <span className="w-1.5 h-1.5 rounded-full bg-amber-400" />
        REVIEW REQUIRED
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-rose-500/15 text-rose-300 border border-rose-500/40">
      <span className="w-1.5 h-1.5 rounded-full bg-rose-400" />
      NON-COMPLIANT
    </span>
  );
}
