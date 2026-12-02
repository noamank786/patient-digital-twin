import React, { useEffect, useState } from 'react';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, PieChart, Pie, Cell, Legend
} from 'recharts';
import { Activity, Stethoscope, Zap, Database, TrendingUp, Info, RefreshCw } from 'lucide-react';
import apiClient, {
  AdmissionMonthly, ConditionFrequency, QueryPerformance, MaterializedDashboardStats
} from '../api/client';
import DemoBanner from '../components/DemoBanner';

const COLORS = ['#0d9488', '#3b82f6', '#8b5cf6', '#f59e0b', '#ef4444', '#10b981', '#6366f1'];

export default function AnalyticsPage() {
  const [monthly, setMonthly] = useState<AdmissionMonthly[]>([]);
  const [conditions, setConditions] = useState<ConditionFrequency[]>([]);
  const [queryPerf, setQueryPerf] = useState<QueryPerformance[]>([]);
  const [matView, setMatView] = useState<MaterializedDashboardStats | null>(null);
  const [refreshingMv, setRefreshingMv] = useState(false);
  const [isFallback, setIsFallback] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      apiClient.admissionMonthly(),
      apiClient.conditionFrequency(),
      apiClient.queryPerformance(),
      apiClient.materializedDashboard(),
    ]).then(([m, c, q, mv]) => {
      setMonthly(m.data);
      setConditions(c.data);
      setQueryPerf(q.data);
      setMatView(mv.data);
      setIsFallback(m.isFallback || c.isFallback || q.isFallback || mv.isFallback);
    }).finally(() => setLoading(false));
  }, []);

  const handleRefreshMv = async () => {
    setRefreshingMv(true);
    try {
      const res = await apiClient.refreshMaterializedView();
      setMatView(res.data);
    } catch {
      // ignore if offline
    } finally {
      setRefreshingMv(false);
    }
  };

  if (loading) return (
    <div className="flex flex-col items-center justify-center min-h-[60vh] gap-3">
      <div className="animate-spin rounded-full h-12 w-12 border-4 border-teal-600 border-t-transparent" />
      <p className="text-sm text-slate-500 font-medium">Running Analytical SQL Aggregations…</p>
    </div>
  );

  return (
    <div className="space-y-8 animate-fadeIn">
      {isFallback && <DemoBanner />}

      {/* Header */}
      <div>
        <h1 className="text-3xl font-extrabold text-slate-900 tracking-tight">Database Analytics</h1>
        <p className="text-slate-500 text-sm mt-1">
          High-performance analytical aggregations and live PostgreSQL query execution plan benchmarks.
        </p>
      </div>

      {/* Materialized View Snapshot Card */}
      {matView && (
        <div className="card shadow-xs border-teal-100 bg-gradient-to-r from-teal-50/40 to-white">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
            <div>
              <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <Database size={18} className="text-teal-600" />
                <span>Read-Only Materialized View (<code className="text-teal-700">mv_dashboard_analytics</code>)</span>
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Precomputed snapshot updated via <code className="bg-slate-100 px-1 rounded">refresh_dashboard_analytics()</code> • Last refreshed: {new Date(matView.refreshed_at).toLocaleString()}
              </p>
            </div>
            <button
              onClick={handleRefreshMv}
              disabled={refreshingMv || isFallback}
              className="btn-secondary text-xs flex items-center gap-1.5 py-2 px-3 shrink-0 disabled:opacity-50"
            >
              <RefreshCw size={14} className={refreshingMv ? 'animate-spin' : ''} />
              <span>{refreshingMv ? 'Refreshing…' : 'Refresh Materialized View'}</span>
            </button>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-center">
            <div className="p-3 bg-white rounded-xl border border-slate-200">
              <p className="text-lg font-extrabold text-slate-900">{matView.total_patients.toLocaleString()}</p>
              <p className="text-[11px] text-slate-500">Cached Patients</p>
            </div>
            <div className="p-3 bg-white rounded-xl border border-slate-200">
              <p className="text-lg font-extrabold text-slate-900">{matView.total_encounters.toLocaleString()}</p>
              <p className="text-[11px] text-slate-500">Cached Encounters</p>
            </div>
            <div className="p-3 bg-white rounded-xl border border-slate-200">
              <p className="text-lg font-extrabold text-red-600">{matView.emergency_encounters.toLocaleString()}</p>
              <p className="text-[11px] text-slate-500">Emergency Cases</p>
            </div>
            <div className="p-3 bg-white rounded-xl border border-slate-200">
              <p className="text-lg font-extrabold text-amber-600">{matView.urgent_encounters.toLocaleString()}</p>
              <p className="text-[11px] text-slate-500">Urgent Cases</p>
            </div>
            <div className="p-3 bg-white rounded-xl border border-slate-200">
              <p className="text-lg font-extrabold text-teal-700">
                {matView.avg_billing_amount !== null ? `$${matView.avg_billing_amount.toLocaleString()}` : '—'}
              </p>
              <p className="text-[11px] text-slate-500">Avg Billing</p>
            </div>
          </div>
        </div>
      )}

      {/* Monthly Admissions Chart */}
      <div className="card shadow-xs">
        <div className="flex items-center justify-between mb-2">
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <Activity size={18} className="text-teal-600" />
            <span>Monthly Admission Influx & Emergency Distribution</span>
          </h2>
          <span className="badge badge-gray text-xs">Aggregated by DATE_TRUNC</span>
        </div>
        <p className="text-xs text-slate-500 mb-4">
          Trends calculated using PostgreSQL database view <code className="bg-slate-100 px-1 py-0.5 rounded text-teal-800">admission_monthly_stats</code>.
        </p>

        {monthly.length === 0 ? (
          <p className="text-slate-400 text-sm py-12 text-center">No admission records found. Import data to populate.</p>
        ) : (
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={monthly} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip
                  formatter={(val: any, name: any) => [
                    `${Number(val).toLocaleString()} cases`,
                    name === 'admissions' ? 'Total Inflow' : 'Emergency Triage'
                  ]}
                  contentStyle={{ borderRadius: '12px', border: '1px solid #e2e8f0', fontSize: '12px' }}
                />
                <Legend wrapperStyle={{ fontSize: '12px', paddingTop: '10px' }} />
                <Bar dataKey="admissions" name="Total Inflow" fill="#0d9488" radius={[4, 4, 0, 0]} />
                <Bar dataKey="emergency_count" name="Emergency Triage" fill="#ef4444" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      {/* Conditions Breakdown Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Conditions Pie Chart */}
        <div className="card shadow-xs">
          <h2 className="text-base font-bold text-slate-900 mb-1 flex items-center gap-2">
            <Stethoscope size={18} className="text-teal-600" />
            <span>Medical Condition Prevalence</span>
          </h2>
          <p className="text-xs text-slate-500 mb-4">
            Percentage share across all normalized encounter records.
          </p>

          {conditions.length === 0 ? (
            <p className="text-slate-400 text-sm py-12 text-center">No condition records found.</p>
          ) : (
            <>
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={conditions}
                      dataKey="encounter_count"
                      nameKey="condition_name"
                      cx="50%"
                      cy="50%"
                      innerRadius={50}
                      outerRadius={80}
                      paddingAngle={3}
                      label={(entry: { condition_name?: string; percent?: number }) =>
                        `${entry.condition_name ?? ''} (${((entry.percent ?? 0) * 100).toFixed(0)}%)`}
                      labelLine={false}
                    >
                      {conditions.map((_, i) => (
                        <Cell key={i} fill={COLORS[i % COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip formatter={(v: any, n: any) => [`${Number(v).toLocaleString()} encounters`, n]} />
                  </PieChart>
                </ResponsiveContainer>
              </div>

              <div className="mt-4 pt-3 border-t border-slate-100 grid grid-cols-2 gap-2 text-xs">
                {conditions.map((c, i) => (
                  <div key={c.condition_name} className="flex items-center justify-between p-1.5 bg-slate-50 rounded-lg">
                    <div className="flex items-center gap-1.5">
                      <div className="w-2.5 h-2.5 rounded-full" style={{ background: COLORS[i % COLORS.length] }} />
                      <span className="font-semibold text-slate-800">{c.condition_name}</span>
                    </div>
                    <span className="text-slate-500 font-mono">{c.encounter_count.toLocaleString()}</span>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>

        {/* Condition Horizontal Bar Chart */}
        <div className="card shadow-xs flex flex-col justify-between">
          <div>
            <h2 className="text-base font-bold text-slate-900 mb-1 flex items-center gap-2">
              <TrendingUp size={18} className="text-teal-600" />
              <span>Ranked Encounter Volumes</span>
            </h2>
            <p className="text-xs text-slate-500 mb-4">
              Two-level join query joining <code className="bg-slate-100 px-1 py-0.5 rounded text-teal-800">conditions</code> and <code className="bg-slate-100 px-1 py-0.5 rounded text-teal-800">encounter_conditions</code>.
            </p>
          </div>

          {conditions.length === 0 ? (
            <p className="text-slate-400 text-sm py-12 text-center">No condition records found.</p>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={conditions} layout="vertical" margin={{ left: 10, right: 20, top: 0, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#f1f5f9" />
                  <XAxis type="number" tick={{ fontSize: 11 }} />
                  <YAxis dataKey="condition_name" type="category" width={95} tick={{ fontSize: 11, fontWeight: 600 }} />
                  <Tooltip formatter={(v: any) => [`${Number(v).toLocaleString()} encounters`, 'Total Count']} />
                  <Bar dataKey="encounter_count" fill="#0d9488" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}

          <div className="p-3 bg-teal-50 border border-teal-200 rounded-xl text-xs text-teal-900 mt-2">
            💡 <strong>ADBMS Viva Note:</strong> In 1NF, conditions were isolated into a dedicated relation so queries like these group in milliseconds without costly string tokenization.
          </div>
        </div>
      </div>

      {/* Query Optimization & Performance Benchmarks */}
      <div className="card shadow-xs">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-4">
          <div>
            <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <Zap size={18} className="text-teal-600" />
              <span>PostgreSQL EXPLAIN ANALYZE Performance Telemetry</span>
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Real execution metrics comparing query engine cost models and index scans.
            </p>
          </div>
          <span className="badge badge-green text-xs font-semibold">Indexed Execution</span>
        </div>

        <div className="space-y-4">
          {queryPerf.map(q => (
            <div key={q.query_name} className="border border-slate-200 rounded-2xl p-4 bg-slate-50/50 hover:bg-white transition-colors">
              <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-2 mb-2.5">
                <div>
                  <p className="font-bold text-slate-900 text-sm">{q.query_name}</p>
                  <p className="text-xs text-slate-500 mt-0.5">{q.description}</p>
                </div>
                <div className="flex items-center sm:flex-col sm:items-end gap-2 shrink-0">
                  <span className="text-base font-extrabold text-teal-700 font-mono">
                    {q.execution_time_ms.toFixed(2)} ms
                  </span>
                  <span className={`badge ${q.has_index ? 'badge-green' : 'badge-yellow'} text-[11px]`}>
                    {q.has_index ? '✓ Index Scan' : 'Sequential Scan'}
                  </span>
                </div>
              </div>

              <div className="relative">
                <pre className="bg-slate-900 text-teal-400 rounded-xl p-3 text-xs overflow-x-auto font-mono leading-relaxed border border-slate-800">
                  {q.plan_summary}
                </pre>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
