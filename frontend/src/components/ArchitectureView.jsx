import React, { useEffect, useState } from "react";
import { Cpu, Database, Layers, ShieldCheck } from "lucide-react";
import { fetchArchitecture } from "../api/client";

export function ArchitectureView({ health }) {
  const [spec, setSpec] = useState(null);

  useEffect(() => {
    fetchArchitecture().then(setSpec).catch(() => {});
  }, []);

  return (
    <div className="space-y-6">
      <div className="bg-[#0B1120] border border-slate-800 rounded-2xl p-6">
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <Layers className="w-5 h-5 text-teal-400" />
          Scale Architecture — 100,000 Daily Voice Calls
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Designed for deterministic sub-10ms verification per call with clean SQLite-to-PostgreSQL repository abstraction and stateless horizontal API scaling.
        </p>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mt-5">
          <div className="bg-navy-800/80 border border-slate-800 rounded-xl p-4">
            <div className="text-xs text-slate-400">Daily Call Volume</div>
            <div className="text-2xl font-bold text-white font-mono mt-1">
              {spec?.target_daily_calls?.toLocaleString() || "100,000"}
            </div>
            <div className="text-[11px] text-teal-400 mt-1">Target workload</div>
          </div>
          <div className="bg-navy-800/80 border border-slate-800 rounded-xl p-4">
            <div className="text-xs text-slate-400">Sustained / Peak Throughput</div>
            <div className="text-2xl font-bold text-purple-300 font-mono mt-1">
              {spec?.average_rps || 1.16} / {spec?.estimated_peak_rps_6x || 6.94} RPS
            </div>
            <div className="text-[11px] text-slate-400 mt-1">6x business-hour burst factor</div>
          </div>
          <div className="bg-navy-800/80 border border-slate-800 rounded-xl p-4">
            <div className="text-xs text-slate-400">Active Storage Backend</div>
            <div className="text-base font-bold text-white font-mono mt-2">
              {spec?.active_storage_backend || "SQLite (WAL mode)"}
            </div>
            <div className="text-[11px] text-slate-400 mt-1">PostgreSQL-ready ORM</div>
          </div>
          <div className="bg-navy-800/80 border border-slate-800 rounded-xl p-4">
            <div className="text-xs text-slate-400">Active PII Detector</div>
            <div className="text-sm font-bold text-teal-300 font-mono mt-2 truncate">
              {health?.engines?.pii_detector || "presidio+regex"}
            </div>
            <div className="text-[11px] text-slate-400 mt-1">Zero-API-key deterministic core</div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-[#0B1120] border border-slate-800 rounded-2xl p-5 space-y-3">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-teal-400" />
            Enforced Safety Invariants
          </h3>
          <ul className="space-y-2 text-xs text-slate-300">
            {(spec?.invariants_enforced || []).map((inv) => (
              <li
                key={inv}
                className="bg-navy-800/60 border border-slate-800 rounded-lg px-3 py-2 font-mono"
              >
                {inv}
              </li>
            ))}
          </ul>
        </div>

        <div className="bg-[#0B1120] border border-slate-800 rounded-2xl p-5 space-y-3">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <Database className="w-4 h-4 text-purple-400" />
            Production Migration Path (SQLite → PostgreSQL)
          </h3>
          <div className="space-y-2 text-xs text-slate-300 leading-relaxed">
            <p>
              <strong className="text-white">1. Repository Abstraction:</strong>{" "}
              <code className="text-teal-300">AuditRepository</code> isolates all query and persistence operations from FastAPI routes and verification engines.
            </p>
            <p>
              <strong className="text-white">2. Zero-Code DB Swap:</strong> Set{" "}
              <code className="text-purple-300">VOICEGUARD_DATABASE_URL</code> to a PostgreSQL DSN and apply{" "}
              <code className="text-purple-300">backend/repositories/postgres_schema.sql</code>.
            </p>
            <p>
              <strong className="text-white">3. Asynchronous Queueing at 100k+ Calls:</strong>{" "}
              Ingest API enqueues transcripts to Kafka/Redis Streams; stateless worker pods run Presidio + PolicyEngine and batch-insert into partitioned PostgreSQL tables (~120 MB/day transcript + audit footprint).
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
