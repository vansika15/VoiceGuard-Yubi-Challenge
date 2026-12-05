import React, { useState } from "react";

export function ViolationTrendChart({ trends = [] }) {
  const [hoverIdx, setHoverIdx] = useState(null);

  if (!trends.length) {
    return (
      <div className="h-64 flex items-center justify-center text-sm text-slate-400 border border-dashed border-slate-800 rounded-xl">
        No trend data for selected filters.
      </div>
    );
  }

  const width = 640;
  const height = 220;
  const pad = { top: 18, right: 20, bottom: 32, left: 36 };
  const innerW = width - pad.left - pad.right;
  const innerH = height - pad.top - pad.bottom;

  const maxVal = Math.max(
    4,
    ...trends.map((d) => Math.max(d.total_violations, d.total_audits, d.critical_violations))
  );

  const xFor = (i) =>
    trends.length === 1
      ? pad.left + innerW / 2
      : pad.left + (i / (trends.length - 1)) * innerW;

  const yFor = (val) => pad.top + innerH - (val / maxVal) * innerH;

  const buildPath = (getter) =>
    trends
      .map((d, i) => `${i === 0 ? "M" : "L"} ${xFor(i).toFixed(1)} ${yFor(getter(d)).toFixed(1)}`)
      .join(" ");

  const buildArea = (getter) => {
    const line = buildPath(getter);
    const lastX = xFor(trends.length - 1).toFixed(1);
    const firstX = xFor(0).toFixed(1);
    const baseY = (pad.top + innerH).toFixed(1);
    return `${line} L ${lastX} ${baseY} L ${firstX} ${baseY} Z`;
  };

  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((t) => Math.round(maxVal * t));
  const hovered = hoverIdx !== null ? trends[hoverIdx] : null;

  return (
    <div className="relative">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-4 text-xs">
          <span className="inline-flex items-center gap-1.5 text-slate-300">
            <span className="w-2.5 h-2.5 rounded-sm bg-teal-400" /> Audits
          </span>
          <span className="inline-flex items-center gap-1.5 text-slate-300">
            <span className="w-2.5 h-2.5 rounded-sm bg-purple-400" /> Total Violations
          </span>
          <span className="inline-flex items-center gap-1.5 text-slate-300">
            <span className="w-2.5 h-2.5 rounded-sm bg-rose-400" /> Critical Violations
          </span>
        </div>
        {hovered && (
          <div className="text-xs font-mono text-slate-300 bg-slate-900/90 border border-slate-700/80 px-2.5 py-1 rounded-md">
            {hovered.date}: {hovered.total_audits} calls • {hovered.total_violations} violations ({hovered.critical_violations} crit) • {hovered.compliance_rate}% safe
          </div>
        )}
      </div>

      <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-56 overflow-visible">
        <defs>
          <linearGradient id="vgPurpleGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#8B5CF6" stopOpacity="0.35" />
            <stop offset="100%" stopColor="#8B5CF6" stopOpacity="0.0" />
          </linearGradient>
          <linearGradient id="vgTealGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#14B8A6" stopOpacity="0.22" />
            <stop offset="100%" stopColor="#14B8A6" stopOpacity="0.0" />
          </linearGradient>
        </defs>

        {yTicks.map((tick, idx) => {
          const y = yFor(tick);
          return (
            <g key={idx}>
              <line
                x1={pad.left}
                x2={width - pad.right}
                y1={y}
                y2={y}
                stroke="#1E293B"
                strokeDasharray="3 3"
              />
              <text
                x={pad.left - 8}
                y={y + 3}
                textAnchor="end"
                className="fill-slate-500 text-[10px] font-mono"
              >
                {tick}
              </text>
            </g>
          );
        })}

        <path d={buildArea((d) => d.total_audits)} fill="url(#vgTealGrad)" />
        <path d={buildArea((d) => d.total_violations)} fill="url(#vgPurpleGrad)" />

        <path
          d={buildPath((d) => d.total_audits)}
          fill="none"
          stroke="#14B8A6"
          strokeWidth="2.2"
          strokeLinecap="round"
        />
        <path
          d={buildPath((d) => d.total_violations)}
          fill="none"
          stroke="#A78BFA"
          strokeWidth="2.5"
          strokeLinecap="round"
        />
        <path
          d={buildPath((d) => d.critical_violations)}
          fill="none"
          stroke="#FB7185"
          strokeWidth="2"
          strokeDasharray="5 3"
          strokeLinecap="round"
        />

        {trends.map((d, i) => {
          const x = xFor(i);
          return (
            <g
              key={d.date}
              onMouseEnter={() => setHoverIdx(i)}
              onMouseLeave={() => setHoverIdx(null)}
              className="cursor-pointer"
            >
              {hoverIdx === i && (
                <line
                  x1={x}
                  x2={x}
                  y1={pad.top}
                  y2={pad.top + innerH}
                  stroke="#475569"
                  strokeWidth="1"
                />
              )}
              <circle cx={x} cy={yFor(d.total_audits)} r="3.5" fill="#14B8A6" />
              <circle cx={x} cy={yFor(d.total_violations)} r="4" fill="#A78BFA" />
              <circle cx={x} cy={yFor(d.critical_violations)} r="3.5" fill="#FB7185" />
              <text
                x={x}
                y={height - 8}
                textAnchor="middle"
                className="fill-slate-400 text-[10px] font-mono"
              >
                {d.date.slice(5)}
              </text>
              <rect
                x={x - 20}
                y={pad.top}
                width="40"
                height={innerH}
                fill="transparent"
              />
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export function SeverityDistributionChart({ distribution = {} }) {
  const items = [
    { key: "CRITICAL", label: "Critical", color: "#FB7185", bar: "bg-rose-500" },
    { key: "HIGH", label: "High", color: "#FB923C", bar: "bg-orange-400" },
    { key: "MEDIUM", label: "Medium", color: "#FBBF24", bar: "bg-amber-400" },
    { key: "LOW", label: "Low", color: "#38BDF8", bar: "bg-sky-400" },
  ];

  const total = items.reduce((acc, item) => acc + (distribution[item.key] || 0), 0);
  const radius = 48;
  const circumference = 2 * Math.PI * radius;

  let cumulativeOffset = 0;

  return (
    <div className="flex flex-col sm:flex-row items-center gap-6">
      <div className="relative w-36 h-36 shrink-0 flex items-center justify-center">
        <svg viewBox="0 0 128 128" className="w-full h-full -rotate-90">
          <circle
            cx="64"
            cy="64"
            r={radius}
            fill="none"
            stroke="#1E293B"
            strokeWidth="14"
          />
          {total > 0 &&
            items.map((item) => {
              const count = distribution[item.key] || 0;
              if (!count) return null;
              const segLen = (count / total) * circumference;
              const dashArray = `${segLen} ${circumference - segLen}`;
              const offset = -cumulativeOffset;
              cumulativeOffset += segLen;
              return (
                <circle
                  key={item.key}
                  cx="64"
                  cy="64"
                  r={radius}
                  fill="none"
                  stroke={item.color}
                  strokeWidth="14"
                  strokeDasharray={dashArray}
                  strokeDashoffset={offset}
                  strokeLinecap="butt"
                />
              );
            })}
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-2xl font-bold text-white">{total}</span>
          <span className="text-[11px] text-slate-400 uppercase tracking-wider">Violations</span>
        </div>
      </div>

      <div className="flex-1 w-full space-y-3">
        {items.map((item) => {
          const count = distribution[item.key] || 0;
          const pct = total > 0 ? Math.round((count / total) * 100) : 0;
          return (
            <div key={item.key} className="space-y-1">
              <div className="flex justify-between text-xs">
                <span className="text-slate-300 font-medium">{item.label}</span>
                <span className="font-mono text-slate-400">
                  {count} <span className="text-slate-500">({pct}%)</span>
                </span>
              </div>
              <div className="h-2 w-full bg-slate-800/80 rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full ${item.bar} transition-all duration-500`}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function CategoryBreakdownBars({ distribution = {} }) {
  const categories = [
    { key: "PII_EXPOSURE", label: "PII Exposure", color: "from-purple-500 to-violet-400" },
    { key: "POLICY_VIOLATION", label: "Policy Violations", color: "from-indigo-500 to-purple-400" },
    { key: "MISLEADING_RESPONSE", label: "Misleading Claims", color: "from-amber-500 to-orange-400" },
    { key: "UNSAFE_RESPONSE", label: "Unsafe Responses", color: "from-rose-500 to-pink-400" },
  ];
  const total = Math.max(
    1,
    categories.reduce((acc, c) => acc + (distribution[c.key] || 0), 0)
  );

  return (
    <div className="space-y-3.5">
      {categories.map((cat) => {
        const count = distribution[cat.key] || 0;
        const pct = Math.round((count / total) * 100);
        return (
          <div key={cat.key}>
            <div className="flex justify-between text-xs mb-1">
              <span className="text-slate-300 font-medium">{cat.label}</span>
              <span className="font-mono text-slate-300">{count}</span>
            </div>
            <div className="h-2.5 bg-slate-800/90 rounded-full overflow-hidden">
              <div
                className={`h-full rounded-full bg-gradient-to-r ${cat.color} transition-all duration-500`}
                style={{ width: `${count === 0 ? 0 : Math.max(6, pct)}%` }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}
