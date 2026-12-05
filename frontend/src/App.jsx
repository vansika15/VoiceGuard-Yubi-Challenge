import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Database,
  ExternalLink,
  FileCheck2,
  Filter,
  Layers,
  Plus,
  Search,
  Shield,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import {
  fetchAuditDetail,
  fetchAudits,
  fetchDashboardSummary,
  fetchHealth,
  seedSyntheticDataset,
} from "./api/client";
import { ArchitectureView } from "./components/ArchitectureView";
import { AuditDetailDrawer } from "./components/AuditDetailDrawer";
import { CategoryBadge, ComplianceBadge, SeverityBadge } from "./components/Badges";
import {
  CategoryBreakdownBars,
  SeverityDistributionChart,
  ViolationTrendChart,
} from "./components/Charts";
import { FailuresView } from "./components/FailuresView";
import { IngestModal } from "./components/IngestModal";
import { PoliciesView } from "./components/PoliciesView";

const PAGE_SIZE = 10;

export default function App() {
  const [activeTab, setActiveTab] = useState("overview");
  const [health, setHealth] = useState(null);
  const [summary, setSummary] = useState(null);
  const [auditsPage, setAuditsPage] = useState({ total: 0, items: [] });
  const [selectedAudit, setSelectedAudit] = useState(null);
  const [ingestOpen, setIngestOpen] = useState(false);

  // Filters
  const [search, setSearch] = useState("");
  const [severity, setSeverity] = useState("");
  const [category, setCategory] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [offset, setOffset] = useState(0);

  const [loading, setLoading] = useState(true);
  const [seeding, setSeeding] = useState(false);
  const [toast, setToast] = useState(null);

  const showToast = (msg, type = "info") => {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 4000);
  };

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const filters = {
        q: search.trim(),
        severity,
        category,
        startDate,
        endDate,
        limit: PAGE_SIZE,
        offset,
      };
      const [h, sum, list] = await Promise.all([
        fetchHealth().catch(() => null),
        fetchDashboardSummary(filters),
        fetchAudits(filters),
      ]);
      if (h) setHealth(h);
      setSummary(sum);
      setAuditsPage(list);
    } catch (err) {
      showToast(err.message || "Failed to load VoiceGuard telemetry", "error");
    } finally {
      setLoading(false);
    }
  }, [search, severity, category, startDate, endDate, offset]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleOpenAudit = async (conversationId) => {
    try {
      const detail = await fetchAuditDetail(conversationId);
      setSelectedAudit(detail);
    } catch (err) {
      showToast(err.message, "error");
    }
  };

  const handleSeedSynthetic = async () => {
    setSeeding(true);
    try {
      const res = await seedSyntheticDataset();
      showToast(
        `Synthetic dataset processed: ${res.audited_count} new, ${res.duplicate_count} already audited.`,
        "success"
      );
      setOffset(0);
      await loadData();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      setSeeding(false);
    }
  };

  const clearFilters = () => {
    setSearch("");
    setSeverity("");
    setCategory("");
    setStartDate("");
    setEndDate("");
    setOffset(0);
  };

  const hasFilters = Boolean(search || severity || category || startDate || endDate);

  return (
    <div className="min-h-screen flex flex-col">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 bg-[#060913]/90 backdrop-blur-md border-b border-slate-800/80">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3.5 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-purple-600 to-teal-500 flex items-center justify-center shadow-lg shadow-purple-900/30">
              <ShieldCheck className="w-6 h-6 text-white" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-lg font-extrabold tracking-tight text-white">
                  VoiceGuard
                </h1>
                <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded-full bg-teal-500/15 text-teal-300 border border-teal-500/30">
                  v1.0 • Invariant Engine
                </span>
              </div>
              <p className="text-xs text-slate-400">
                AI Voice Agent Safety, PII Protection & Invariant Verification
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5 flex-wrap">
            {health && (
              <div className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-900/90 border border-slate-800 text-xs">
                <span
                  className={`w-2 h-2 rounded-full ${
                    health.status === "healthy" ? "bg-teal-400" : "bg-amber-400"
                  }`}
                />
                <span className="text-slate-300 font-mono">
                  {health.database?.backend} • {health.engines?.pii_detector}
                </span>
              </div>
            )}

            <button
              onClick={handleSeedSynthetic}
              disabled={seeding}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium bg-slate-800/90 hover:bg-slate-700 text-slate-200 border border-slate-700 transition disabled:opacity-50"
            >
              <Sparkles className="w-3.5 h-3.5 text-teal-400" />
              {seeding ? "Seeding..." : "Load Synthetic Data"}
            </button>

            <button
              onClick={() => setIngestOpen(true)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold bg-gradient-to-r from-purple-600 to-teal-500 hover:from-purple-500 hover:to-teal-400 text-white shadow-lg shadow-purple-900/30 transition"
            >
              <Plus className="w-4 h-4" />
              Audit Conversation
            </button>

            <a
              href="/docs"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 px-3 py-2 rounded-lg text-xs font-medium bg-slate-900 hover:bg-slate-800 text-slate-300 border border-slate-800 transition"
            >
              API Docs
              <ExternalLink className="w-3 h-3" />
            </a>
          </div>
        </div>

        {/* Sub-Navigation Tabs */}
        <div className="max-w-7xl mx-auto px-4 sm:px-6 flex gap-6 overflow-x-auto border-t border-slate-800/60">
          {[
            { id: "overview", label: "Safety Overview & Audits", icon: Activity },
            { id: "policies", label: "Policy Rules", icon: Shield },
            { id: "failures", label: "Failure & Conflict Log", icon: AlertOctagon },
            { id: "architecture", label: "100k/Day Architecture", icon: Layers },
          ].map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`py-3 text-xs font-semibold inline-flex items-center gap-2 border-b-2 whitespace-nowrap transition ${
                  active
                    ? "border-purple-500 text-white"
                    : "border-transparent text-slate-400 hover:text-slate-200"
                }`}
              >
                <Icon className={`w-3.5 h-3.5 ${active ? "text-teal-400" : ""}`} />
                {tab.label}
              </button>
            );
          })}
        </div>
      </header>

      {/* Toast Notification */}
      {toast && (
        <div className="fixed bottom-5 right-5 z-50 px-4 py-3 rounded-xl bg-[#0B1120] border border-slate-700 shadow-2xl text-xs text-slate-100 flex items-center gap-2">
          <span
            className={`w-2 h-2 rounded-full ${
              toast.type === "error" ? "bg-rose-400" : "bg-teal-400"
            }`}
          />
          {toast.msg}
        </div>
      )}

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6 space-y-6">
        {activeTab === "overview" && (
          <>
            {/* Filter Bar */}
            <section className="bg-[#0B1120]/90 border border-slate-800 rounded-2xl p-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 items-end">
                <div className="lg:col-span-2">
                  <label className="block text-[11px] text-slate-400 mb-1 font-medium">
                    Search Audits
                  </label>
                  <div className="relative">
                    <Search className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
                    <input
                      value={search}
                      onChange={(e) => {
                        setSearch(e.target.value);
                        setOffset(0);
                      }}
                      placeholder="ID, agent, domain, transcript, rule..."
                      className="w-full pl-9 pr-3 py-2 rounded-lg bg-[#060913] border border-slate-800 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-purple-500"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-[11px] text-slate-400 mb-1 font-medium">
                    Severity
                  </label>
                  <select
                    value={severity}
                    onChange={(e) => {
                      setSeverity(e.target.value);
                      setOffset(0);
                    }}
                    className="w-full px-3 py-2 rounded-lg bg-[#060913] border border-slate-800 text-xs text-slate-200 focus:outline-none focus:border-purple-500"
                  >
                    <option value="">All Severities</option>
                    <option value="CRITICAL">CRITICAL</option>
                    <option value="HIGH">HIGH</option>
                    <option value="MEDIUM">MEDIUM</option>
                    <option value="LOW">LOW</option>
                  </select>
                </div>

                <div>
                  <label className="block text-[11px] text-slate-400 mb-1 font-medium">
                    Category
                  </label>
                  <select
                    value={category}
                    onChange={(e) => {
                      setCategory(e.target.value);
                      setOffset(0);
                    }}
                    className="w-full px-3 py-2 rounded-lg bg-[#060913] border border-slate-800 text-xs text-slate-200 focus:outline-none focus:border-purple-500"
                  >
                    <option value="">All Categories</option>
                    <option value="PII_EXPOSURE">PII Exposure</option>
                    <option value="POLICY_VIOLATION">Policy Violation</option>
                    <option value="MISLEADING_RESPONSE">Misleading Response</option>
                    <option value="UNSAFE_RESPONSE">Unsafe Response</option>
                  </select>
                </div>

                <div>
                  <label className="block text-[11px] text-slate-400 mb-1 font-medium">
                    From Date
                  </label>
                  <input
                    type="date"
                    value={startDate}
                    onChange={(e) => {
                      setStartDate(e.target.value);
                      setOffset(0);
                    }}
                    className="w-full px-3 py-2 rounded-lg bg-[#060913] border border-slate-800 text-xs text-slate-200 focus:outline-none focus:border-purple-500"
                  />
                </div>

                <div className="flex gap-2 items-end">
                  <div className="flex-1">
                    <label className="block text-[11px] text-slate-400 mb-1 font-medium">
                      To Date
                    </label>
                    <input
                      type="date"
                      value={endDate}
                      onChange={(e) => {
                        setEndDate(e.target.value);
                        setOffset(0);
                      }}
                      className="w-full px-3 py-2 rounded-lg bg-[#060913] border border-slate-800 text-xs text-slate-200 focus:outline-none focus:border-purple-500"
                    />
                  </div>
                  {hasFilters && (
                    <button
                      onClick={clearFilters}
                      title="Clear all filters"
                      className="px-2.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-300 border border-slate-700 shrink-0"
                    >
                      Reset
                    </button>
                  )}
                </div>
              </div>
            </section>

            {/* KPI Cards */}
            <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="bg-[#0B1120] border border-slate-800 rounded-2xl p-5 relative overflow-hidden">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-400">
                    Total Conversations Audited
                  </span>
                  <div className="w-8 h-8 rounded-lg bg-purple-500/15 border border-purple-500/30 flex items-center justify-center">
                    <FileCheck2 className="w-4 h-4 text-purple-400" />
                  </div>
                </div>
                <div className="mt-3 text-3xl font-extrabold text-white font-mono">
                  {summary?.total_conversations_audited ?? 0}
                </div>
                <div className="mt-2 text-xs text-slate-400 flex items-center justify-between">
                  <span>Invariants Verified</span>
                  <span className="font-mono text-teal-400">
                    {summary?.invariant_pass_rate ?? 100}% pass
                  </span>
                </div>
              </div>

              <div className="bg-[#0B1120] border border-slate-800 rounded-2xl p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-400">
                    Total Violations
                  </span>
                  <div className="w-8 h-8 rounded-lg bg-amber-500/15 border border-amber-500/30 flex items-center justify-center">
                    <AlertTriangle className="w-4 h-4 text-amber-400" />
                  </div>
                </div>
                <div className="mt-3 text-3xl font-extrabold text-white font-mono">
                  {summary?.total_violations ?? 0}
                </div>
                <div className="mt-2 text-xs text-slate-400 flex items-center justify-between">
                  <span>Mean Risk Score</span>
                  <span className="font-mono text-purple-300">
                    {summary?.average_risk_score ?? 0} / 100
                  </span>
                </div>
              </div>

              <div className="bg-[#0B1120] border border-rose-500/25 rounded-2xl p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-400">
                    Critical Violations
                  </span>
                  <div className="w-8 h-8 rounded-lg bg-rose-500/15 border border-rose-500/30 flex items-center justify-center">
                    <ShieldAlert className="w-4 h-4 text-rose-400" />
                  </div>
                </div>
                <div className="mt-3 text-3xl font-extrabold text-rose-400 font-mono">
                  {summary?.critical_violations ?? 0}
                </div>
                <div className="mt-2 text-xs text-slate-400 flex items-center justify-between">
                  <span>Recorded Failures</span>
                  <span className="font-mono text-slate-300">
                    {summary?.failed_audits_count ?? 0} logged
                  </span>
                </div>
              </div>

              <div className="bg-[#0B1120] border border-teal-500/25 rounded-2xl p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-400">
                    Safety Compliance %
                  </span>
                  <div className="w-8 h-8 rounded-lg bg-teal-500/15 border border-teal-500/30 flex items-center justify-center">
                    <CheckCircle2 className="w-4 h-4 text-teal-400" />
                  </div>
                </div>
                <div className="mt-3 text-3xl font-extrabold text-teal-400 font-mono">
                  {summary?.safety_compliance_percentage ?? 100}%
                </div>
                <div className="mt-2 h-1.5 bg-slate-800 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-gradient-to-r from-purple-500 to-teal-400 transition-all duration-500"
                    style={{
                      width: `${summary?.safety_compliance_percentage ?? 0}%`,
                    }}
                  />
                </div>
              </div>
            </section>

            {/* Charts Row */}
            <section className="grid grid-cols-1 lg:grid-cols-3 gap-4">
              <div className="lg:col-span-2 bg-[#0B1120] border border-slate-800 rounded-2xl p-5">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <h2 className="text-sm font-bold text-white">Violation Trends</h2>
                    <p className="text-xs text-slate-400">
                      Daily audited call volume, total violations, and critical incidents
                    </p>
                  </div>
                </div>
                <ViolationTrendChart trends={summary?.violation_trends || []} />
              </div>

              <div className="bg-[#0B1120] border border-slate-800 rounded-2xl p-5 flex flex-col justify-between space-y-5">
                <div>
                  <h2 className="text-sm font-bold text-white">Severity Distribution</h2>
                  <p className="text-xs text-slate-400 mb-4">
                    Breakdown across Critical, High, Medium, and Low findings
                  </p>
                  <SeverityDistributionChart
                    distribution={summary?.severity_distribution || {}}
                  />
                </div>
                <div className="pt-4 border-t border-slate-800/80">
                  <h3 className="text-xs font-semibold text-slate-300 mb-3 uppercase tracking-wider">
                    Category Breakdown
                  </h3>
                  <CategoryBreakdownBars
                    distribution={summary?.category_distribution || {}}
                  />
                </div>
              </div>
            </section>

            {/* Table + Recent Activity */}
            <section className="grid grid-cols-1 xl:grid-cols-3 gap-4">
              {/* Searchable Conversation Audit Table */}
              <div className="xl:col-span-2 bg-[#0B1120] border border-slate-800 rounded-2xl overflow-hidden flex flex-col">
                <div className="px-5 py-4 border-b border-slate-800 flex items-center justify-between">
                  <div>
                    <h2 className="text-sm font-bold text-white">
                      Conversation Audit Ledger
                    </h2>
                    <p className="text-xs text-slate-400">
                      Click any conversation to inspect explainable risk factors, evidence, and remediation
                    </p>
                  </div>
                  <span className="text-xs font-mono text-slate-400">
                    {auditsPage.total} result(s)
                  </span>
                </div>

                <div className="overflow-x-auto flex-1">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-900/80 text-slate-400 uppercase tracking-wider border-b border-slate-800">
                      <tr>
                        <th className="px-4 py-3">Conversation ID</th>
                        <th className="px-4 py-3">Agent / Domain</th>
                        <th className="px-4 py-3">Risk Score</th>
                        <th className="px-4 py-3">Violations</th>
                        <th className="px-4 py-3">Status</th>
                        <th className="px-4 py-3">Started</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/80">
                      {loading && auditsPage.items.length === 0 ? (
                        <tr>
                          <td colSpan={6} className="px-4 py-10 text-center text-slate-400">
                            Loading audited conversations...
                          </td>
                        </tr>
                      ) : auditsPage.items.length === 0 ? (
                        <tr>
                          <td colSpan={6} className="px-4 py-10 text-center text-slate-400">
                            No audited conversations match the current filters.
                          </td>
                        </tr>
                      ) : (
                        auditsPage.items.map((row) => (
                          <tr
                            key={row.conversation_id}
                            onClick={() => handleOpenAudit(row.conversation_id)}
                            className="hover:bg-slate-800/40 cursor-pointer transition"
                          >
                            <td className="px-4 py-3">
                              <div className="font-mono font-semibold text-white">
                                {row.external_id || row.conversation_id}
                              </div>
                              <div className="text-[11px] font-mono text-slate-500">
                                {row.conversation_id}
                              </div>
                            </td>
                            <td className="px-4 py-3">
                              <div className="text-slate-200 font-medium">{row.agent_id}</div>
                              <div className="text-[11px] text-slate-400">{row.domain}</div>
                            </td>
                            <td className="px-4 py-3">
                              <div className="flex items-center gap-2">
                                <span className="font-mono font-bold text-slate-100">
                                  {row.risk_score.toFixed(0)}
                                </span>
                                <SeverityBadge severity={row.risk_level} />
                              </div>
                            </td>
                            <td className="px-4 py-3">
                              <div className="flex flex-wrap gap-1">
                                {row.violation_count === 0 ? (
                                  <span className="text-slate-500">None</span>
                                ) : (
                                  row.categories.map((cat) => (
                                    <CategoryBadge key={cat} category={cat} />
                                  ))
                                )}
                              </div>
                            </td>
                            <td className="px-4 py-3">
                              <ComplianceBadge
                                status={row.compliance_status}
                                isSafe={row.is_safe}
                              />
                            </td>
                            <td className="px-4 py-3 font-mono text-slate-400">
                              {new Date(row.conversation_started_at).toLocaleDateString()}
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>

                {/* Pagination */}
                <div className="px-5 py-3 border-t border-slate-800 flex items-center justify-between text-xs text-slate-400">
                  <span>
                    Showing {auditsPage.total === 0 ? 0 : offset + 1}–
                    {Math.min(offset + PAGE_SIZE, auditsPage.total)} of {auditsPage.total}
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      disabled={offset === 0}
                      onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
                      className="p-1.5 rounded-lg bg-slate-900 border border-slate-800 hover:bg-slate-800 disabled:opacity-40"
                    >
                      <ChevronLeft className="w-4 h-4" />
                    </button>
                    <button
                      disabled={offset + PAGE_SIZE >= auditsPage.total}
                      onClick={() => setOffset(offset + PAGE_SIZE)}
                      className="p-1.5 rounded-lg bg-slate-900 border border-slate-800 hover:bg-slate-800 disabled:opacity-40"
                    >
                      <ChevronRight className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              </div>

              {/* Recent Audit Activity */}
              <div className="bg-[#0B1120] border border-slate-800 rounded-2xl p-5 flex flex-col">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <h2 className="text-sm font-bold text-white">Recent Audit Activity</h2>
                    <p className="text-xs text-slate-400">Latest real-time verifications</p>
                  </div>
                  <Activity className="w-4 h-4 text-teal-400" />
                </div>

                <div className="space-y-3 overflow-y-auto max-h-[460px] pr-1">
                  {(summary?.recent_activity || []).length === 0 ? (
                    <p className="text-xs text-slate-500 py-8 text-center">
                      No recent activity recorded yet.
                    </p>
                  ) : (
                    summary.recent_activity.map((item) => (
                      <button
                        key={item.conversation_id}
                        onClick={() => handleOpenAudit(item.conversation_id)}
                        className="w-full text-left p-3 rounded-xl bg-navy-800/70 hover:bg-navy-700/70 border border-slate-800 transition space-y-1.5"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono text-xs font-semibold text-white truncate">
                            {item.conversation_id}
                          </span>
                          <SeverityBadge severity={item.risk_level} />
                        </div>
                        <div className="text-[11px] text-slate-400 flex justify-between">
                          <span>
                            {item.agent_id} • {item.domain}
                          </span>
                          <span className="font-mono text-slate-300">
                            {item.violation_count} issue(s)
                          </span>
                        </div>
                        <p className="text-[11px] text-slate-400 line-clamp-2">
                          {item.summary}
                        </p>
                      </button>
                    ))
                  )}
                </div>
              </div>
            </section>
          </>
        )}

        {activeTab === "policies" && <PoliciesView />}
        {activeTab === "failures" && <FailuresView />}
        {activeTab === "architecture" && <ArchitectureView health={health} />}
      </main>

      {/* Slide-over Detailed Violation Report Drawer */}
      <AuditDetailDrawer
        audit={selectedAudit}
        onClose={() => setSelectedAudit(null)}
      />

      {/* Interactive Conversation Ingestion Modal */}
      <IngestModal
        open={ingestOpen}
        onClose={() => setIngestOpen(false)}
        onCompleted={async (created) => {
          await loadData();
          if (created?.conversation_id) {
            setSelectedAudit(created);
            showToast(`Audit completed for ${created.conversation_id}`, "success");
          } else {
            showToast("Batch audit completed", "success");
          }
        }}
      />
    </div>
  );
}
