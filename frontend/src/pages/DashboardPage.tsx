import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Users, Activity, Building2, Stethoscope,
  Upload, AlertCircle, Calendar, ArrowRight,
  Database, ShieldCheck, Clock, Sparkles, CheckCircle2
} from 'lucide-react';
import {
  PieChart, Pie, Cell, ResponsiveContainer, Tooltip as RechartsTooltip,
  BarChart, Bar, XAxis, YAxis, CartesianGrid
} from 'recharts';
import apiClient, { DashboardStats } from '../api/client';
import DemoBanner from '../components/DemoBanner';

const ADMISSION_TYPE_COLORS = {
  Emergency: '#ef4444',
  Urgent: '#f59e0b',
  Elective: '#0ea5e9',
};

const DEMO_PIE = [
  { name: 'Emergency', value: 18450, color: '#ef4444' },
  { name: 'Urgent', value: 18520, color: '#f59e0b' },
  { name: 'Elective', value: 18530, color: '#0ea5e9' },
];

export default function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [isFallback, setIsFallback] = useState(false);

  useEffect(() => {
    apiClient.dashboardStats()
      .then(res => {
        setStats(res.data);
        setIsFallback(res.isFallback);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] gap-3">
        <div className="animate-spin rounded-full h-12 w-12 border-4 border-teal-600 border-t-transparent" />
        <p className="text-sm text-slate-500 font-medium">Connecting to Database Engine…</p>
      </div>
    );
  }

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Page Title & Actions */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-extrabold text-slate-900 tracking-tight">
            Healthcare Digital Twin Dashboard
          </h1>
          <p className="text-slate-500 text-sm mt-1">
            Real-time digital twin metrics computed directly from normalized PostgreSQL tables.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Link
            to="/import"
            className="btn-secondary flex items-center gap-2 text-sm shadow-xs"
          >
            <Upload size={16} />
            <span>Upload Dataset</span>
          </Link>
          <Link
            to="/patients"
            className="btn-primary flex items-center gap-2 text-sm shadow-md shadow-teal-700/20"
          >
            <Users size={16} />
            <span>Explore Patients</span>
          </Link>
        </div>
      </div>

      {/* Dataset & Mode Banner */}
      {isFallback ? (
        <DemoBanner message="Showing offline fallback preview metrics (not real PostgreSQL records). Start the FastAPI backend and PostgreSQL to load live database counts." />
      ) : (
        <div className="bg-emerald-50 border border-emerald-200 rounded-2xl p-4 flex items-center justify-between shadow-xs">
          <div className="flex items-center gap-3">
            <CheckCircle2 className="text-emerald-600 shrink-0" size={20} />
            <div>
              <p className="text-sm font-semibold text-emerald-900">Connected to Live PostgreSQL Database</p>
              <p className="text-xs text-emerald-700">All queries execute against 3NF normalized tables with indexed lookups.</p>
            </div>
          </div>
          <span className="badge badge-green">3NF Production Active</span>
        </div>
      )}

      {/* Metric Cards Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        <div className="card hover:border-teal-300 transition-all duration-200 group">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Total Patient Twins</p>
              <p className="text-3xl font-extrabold text-slate-900 mt-2">
                {stats?.total_patients.toLocaleString()}
              </p>
              <p className="text-xs text-teal-600 font-medium mt-1">Deduplicated Identity Hash</p>
            </div>
            <div className="p-3.5 rounded-2xl bg-teal-50 text-teal-600 group-hover:scale-105 transition-transform">
              <Users size={24} />
            </div>
          </div>
        </div>

        <div className="card hover:border-blue-300 transition-all duration-200 group">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Hospital Encounters</p>
              <p className="text-3xl font-extrabold text-slate-900 mt-2">
                {stats?.total_encounters.toLocaleString()}
              </p>
              <p className="text-xs text-blue-600 font-medium mt-1">Sourced from Kaggle CSV</p>
            </div>
            <div className="p-3.5 rounded-2xl bg-blue-50 text-blue-600 group-hover:scale-105 transition-transform">
              <Activity size={24} />
            </div>
          </div>
        </div>

        <div className="card hover:border-purple-300 transition-all duration-200 group">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Distinct Conditions</p>
              <p className="text-3xl font-extrabold text-slate-900 mt-2">
                {stats?.total_conditions.toLocaleString()}
              </p>
              <p className="text-xs text-purple-600 font-medium mt-1">Normalized Lookup Table</p>
            </div>
            <div className="p-3.5 rounded-2xl bg-purple-50 text-purple-600 group-hover:scale-105 transition-transform">
              <Stethoscope size={24} />
            </div>
          </div>
        </div>

        <div className="card hover:border-indigo-300 transition-all duration-200 group">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Partner Hospitals</p>
              <p className="text-3xl font-extrabold text-slate-900 mt-2">
                {stats?.total_hospitals.toLocaleString()}
              </p>
              <p className="text-xs text-indigo-600 font-medium mt-1">Deduplicated Entities</p>
            </div>
            <div className="p-3.5 rounded-2xl bg-indigo-50 text-indigo-600 group-hover:scale-105 transition-transform">
              <Building2 size={24} />
            </div>
          </div>
        </div>
      </div>

      {/* Charts & Recent Admissions Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Admission Distribution Pie Chart */}
        <div className="card flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-2">
              <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <Activity size={18} className="text-teal-600" />
                Admission Distribution
              </h2>
              <span className="text-xs text-slate-400 font-medium">By Triage Priority</span>
            </div>
            <p className="text-xs text-slate-500 mb-4">
              Categorization of encounter admissions across Emergency, Urgent, and Elective care.
            </p>
          </div>

          <div className="h-56 w-full flex items-center justify-center">
            {(() => {
              const counts = stats?.admission_type_counts;
              const pieData = counts && Object.keys(counts).length > 0
                ? [
                    { name: 'Emergency', value: counts.Emergency || 0, color: '#ef4444' },
                    { name: 'Urgent', value: counts.Urgent || 0, color: '#f59e0b' },
                    { name: 'Elective', value: counts.Elective || 0, color: '#0ea5e9' },
                  ].filter(d => d.value > 0)
                : (isFallback ? DEMO_PIE : []);
              if (pieData.length === 0) {
                return <p className="text-xs text-slate-400">No encounter admission types recorded yet.</p>;
              }
              return (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={pieData}
                      cx="50%"
                      cy="50%"
                      innerRadius={50}
                      outerRadius={78}
                      paddingAngle={4}
                      dataKey="value"
                    >
                      {pieData.map((entry) => (
                        <Cell key={entry.name} fill={entry.color} />
                      ))}
                    </Pie>
                    <RechartsTooltip
                      formatter={(val: any) => [`${Number(val).toLocaleString()} cases`, 'Admissions']}
                      contentStyle={{ borderRadius: '12px', border: '1px solid #e2e8f0', fontSize: '12px' }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              );
            })()}
          </div>

          {(() => {
            const counts = stats?.admission_type_counts || {};
            const emg = counts.Emergency ?? (isFallback ? 18450 : 0);
            const urg = counts.Urgent ?? (isFallback ? 18520 : 0);
            const elc = counts.Elective ?? (isFallback ? 18530 : 0);
            const total = emg + urg + elc;
            const pct = (n: number) => total > 0 ? `${((n / total) * 100).toFixed(1)}%` : '0%';
            return (
              <div className="grid grid-cols-3 gap-2 pt-3 border-t border-slate-100 text-center">
                <div>
                  <div className="w-2.5 h-2.5 rounded-full bg-red-500 mx-auto mb-1" />
                  <p className="text-xs text-slate-500">Emergency</p>
                  <p className="text-xs font-bold text-slate-800">{pct(emg)}</p>
                </div>
                <div>
                  <div className="w-2.5 h-2.5 rounded-full bg-amber-500 mx-auto mb-1" />
                  <p className="text-xs text-slate-500">Urgent</p>
                  <p className="text-xs font-bold text-slate-800">{pct(urg)}</p>
                </div>
                <div>
                  <div className="w-2.5 h-2.5 rounded-full bg-sky-500 mx-auto mb-1" />
                  <p className="text-xs text-slate-500">Elective</p>
                  <p className="text-xs font-bold text-slate-800">{pct(elc)}</p>
                </div>
              </div>
            );
          })()}
        </div>

        {/* Recent Admissions Table */}
        <div className="card lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <Calendar size={18} className="text-teal-600" />
                Recent Hospital Encounters
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Most recently recorded patient admissions in the database.
              </p>
            </div>
            <Link
              to="/patients"
              className="text-xs font-semibold text-teal-600 hover:text-teal-800 flex items-center gap-1"
            >
              <span>View All</span>
              <ArrowRight size={14} />
            </Link>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-slate-600 text-xs uppercase tracking-wider font-semibold border-b border-slate-200">
                <tr>
                  <th className="py-3 px-4">Patient Name</th>
                  <th className="py-3 px-4">Admission Date</th>
                  <th className="py-3 px-4">Type</th>
                  <th className="py-3 px-4 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {stats?.recent_admissions.map((adm, idx) => (
                  <tr key={idx} className="hover:bg-slate-50/80 transition-colors">
                    <td className="py-3.5 px-4 font-semibold text-slate-900">
                      {adm.patient_name}
                    </td>
                    <td className="py-3.5 px-4 text-slate-500 text-xs">
                      {adm.admission_date ?? 'Unspecified'}
                    </td>
                    <td className="py-3.5 px-4">
                      <span className={`badge ${
                        adm.admission_type === 'Emergency' ? 'badge-red' :
                        adm.admission_type === 'Urgent' ? 'badge-yellow' : 'badge-blue'
                      }`}>
                        {adm.admission_type}
                      </span>
                    </td>
                    <td className="py-3.5 px-4 text-right">
                      <Link
                        to={`/patients/${adm.patient_id ?? 1}`}
                        className="inline-flex items-center gap-1 text-xs font-semibold text-teal-600 hover:text-teal-800 bg-teal-50 hover:bg-teal-100 px-2.5 py-1 rounded-lg transition-colors"
                      >
                        <span>View Twin</span>
                        <ArrowRight size={12} />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* ADBMS Architecture Showcase Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="card bg-gradient-to-br from-white to-slate-50 border-slate-200">
          <div className="w-10 h-10 rounded-xl bg-teal-50 text-teal-600 flex items-center justify-center mb-3">
            <Database size={20} />
          </div>
          <h3 className="text-sm font-bold text-slate-900 mb-1">3NF Relational Normalization</h3>
          <p className="text-xs text-slate-500 leading-relaxed">
            Eliminates multi-thousand duplicate strings for hospital and doctor names through dedicated lookup entities and join tables.
          </p>
          <Link to="/database" className="inline-block text-xs font-semibold text-teal-600 mt-3 hover:underline">
            View Normalization Proof →
          </Link>
        </div>

        <div className="card bg-gradient-to-br from-white to-slate-50 border-slate-200">
          <div className="w-10 h-10 rounded-xl bg-purple-50 text-purple-600 flex items-center justify-center mb-3">
            <Sparkles size={20} />
          </div>
          <h3 className="text-sm font-bold text-slate-900 mb-1">Retrieval-Grounded AI</h3>
          <p className="text-xs text-slate-500 leading-relaxed">
            The AI assistant queries only parameterized database records, preventing hallucination and strictly avoiding arbitrary SQL execution.
          </p>
          <Link to="/patients/1" className="inline-block text-xs font-semibold text-purple-600 mt-3 hover:underline">
            Try AI Records Assistant →
          </Link>
        </div>

        <div className="card bg-gradient-to-br from-white to-slate-50 border-slate-200">
          <div className="w-10 h-10 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center mb-3">
            <ShieldCheck size={20} />
          </div>
          <h3 className="text-sm font-bold text-slate-900 mb-1">Data Fidelity & Provenance</h3>
          <p className="text-xs text-slate-500 leading-relaxed">
            Preserves authentic clinical boundaries — clearly labeling observed Kaggle records without inventing fake longitudinal lab curves.
          </p>
          <Link to="/import" className="inline-block text-xs font-semibold text-blue-600 mt-3 hover:underline">
            Inspect Import Logs →
          </Link>
        </div>
      </div>
    </div>
  );
}
