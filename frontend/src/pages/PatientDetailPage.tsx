import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import {
  ArrowLeft, User, Droplets, Calendar, Activity,
  Stethoscope, Pill, Building2, Send, Bot,
  AlertCircle, CheckCircle, XCircle, Info, Clock,
  Sparkles, ShieldCheck, DollarSign, FileText, ChevronRight
} from 'lucide-react';
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis,
  Tooltip as RechartsTooltip, Cell, PieChart, Pie, CartesianGrid
} from 'recharts';
import apiClient, {
  PatientDetail, TimelineEvent, AskResponse
} from '../api/client';
import DemoBanner from '../components/DemoBanner';

// ── Completeness Bar Component ───────────────────────────────────────────────

function CompletenessBar({ score, fields }: { score: number; fields: Record<string, boolean> }) {
  const color = score >= 80 ? 'bg-emerald-500' : score >= 50 ? 'bg-amber-500' : 'bg-rose-500';

  return (
    <div className="card shadow-xs">
      <div className="flex items-center justify-between mb-2">
        <h3 className="font-bold text-slate-900 text-sm flex items-center gap-2">
          <ShieldCheck size={16} className="text-teal-600" />
          <span>Twin Data Completeness</span>
        </h3>
        <span className="text-sm font-extrabold text-teal-700">{score}%</span>
      </div>

      <div className="w-full bg-slate-100 rounded-full h-2.5 mb-4 overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-500 ${color}`}
          style={{ width: `${score}%` }}
        />
      </div>

      <div className="grid grid-cols-2 gap-2 text-xs">
        {Object.entries(fields).map(([field, has]) => (
          <div key={field} className="flex items-center gap-1.5 py-0.5">
            {has ? (
              <CheckCircle size={13} className="text-emerald-500 shrink-0" />
            ) : (
              <XCircle size={13} className="text-slate-300 shrink-0" />
            )}
            <span className={has ? 'text-slate-700 font-medium' : 'text-slate-400'}>
              {field.replace(/_/g, ' ').replace(/^has /, '')}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

// ── AI Assistant Component ───────────────────────────────────────────────────

function AIAssistant({ patientId, patientName }: { patientId: number; patientName: string }) {
  const [question, setQuestion] = useState('');
  const [response, setResponse] = useState<AskResponse | null>(null);
  const [loading, setLoading] = useState(false);

  const EXAMPLE_QUESTIONS = [
    `Summarize this patient's medical history`,
    `How many hospital admissions are recorded?`,
    `What medical conditions appear in the records?`,
    `Which medications are listed?`,
    `What data is missing from this profile?`,
  ];

  const ask = async (qText?: string) => {
    const targetQ = qText || question;
    if (!targetQ.trim()) return;
    setLoading(true);
    try {
      const r = await apiClient.askPatient(patientId, targetQ);
      setResponse(r.data);
    } catch (e: any) {
      setResponse({
        question: targetQ,
        answer: `Error contacting AI engine: ${e.message}`,
        provider: 'system_error',
        referenced_encounters: [],
        disclaimer: 'Academic prototype only.',
        data_sources: [],
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="card shadow-xs border-teal-100 bg-gradient-to-b from-teal-50/30 to-white">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <div className="p-2 rounded-xl bg-teal-600 text-white shadow-xs">
            <Bot size={18} />
          </div>
          <div>
            <h3 className="font-bold text-slate-900 text-sm">Grounded AI Records Assistant</h3>
            <p className="text-[11px] text-slate-500">Queries internal PostgreSQL patient records only</p>
          </div>
        </div>
        <span className="badge badge-blue text-[11px]">Provider-Independent</span>
      </div>

      <div className="bg-amber-50 border border-amber-200 rounded-xl px-3 py-2 mb-3 text-xs text-amber-900 flex items-start gap-2">
        <Info size={14} className="shrink-0 mt-0.5 text-amber-600" />
        <p>
          <strong>Academic Prototype Notice:</strong> All responses are extracted strictly from database records.
          No hallucinated measurements or unsolicited diagnostic advice.
        </p>
      </div>

      {/* Quick Prompts */}
      <div className="space-y-1.5 mb-3">
        <p className="text-xs font-semibold text-slate-500">Suggested Questions:</p>
        <div className="flex flex-wrap gap-1.5">
          {EXAMPLE_QUESTIONS.map(q => (
            <button
              key={q}
              onClick={() => {
                setQuestion(q);
                ask(q);
              }}
              className="text-xs px-2.5 py-1 bg-white border border-slate-200 hover:border-teal-400 hover:bg-teal-50 text-slate-700 rounded-lg transition-all text-left"
            >
              {q}
            </button>
          ))}
        </div>
      </div>

      {/* Input */}
      <div className="flex gap-2">
        <input
          type="text"
          value={question}
          onChange={e => setQuestion(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && ask()}
          placeholder={`Ask about ${patientName}'s admissions, conditions, medications…`}
          className="flex-1 bg-white border border-slate-200 rounded-xl px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500 shadow-xs"
        />
        <button
          onClick={() => ask()}
          disabled={loading || !question.trim()}
          className="btn-primary flex items-center gap-1.5 text-sm shadow-xs disabled:opacity-50 px-4"
        >
          {loading ? (
            <span className="animate-spin">⏳</span>
          ) : (
            <>
              <Send size={14} />
              <span>Ask</span>
            </>
          )}
        </button>
      </div>

      {/* Answer Output */}
      {response && (
        <div className="mt-4 p-4 rounded-xl bg-slate-900 text-slate-100 space-y-2.5 animate-fadeIn">
          <div className="flex items-center justify-between text-xs text-slate-400 pb-2 border-b border-slate-800">
            <span className="flex items-center gap-1.5 font-medium text-teal-400">
              <Sparkles size={12} />
              <span>Grounded Answer ({response.provider})</span>
            </span>
            {response.referenced_encounters.length > 0 && (
              <span>Encounters: #{response.referenced_encounters.join(', #')}</span>
            )}
          </div>
          <p className="text-sm text-slate-200 whitespace-pre-line leading-relaxed font-sans">
            {response.answer}
          </p>
          <div className="pt-2 border-t border-slate-800/80 flex flex-col sm:flex-row sm:items-center justify-between text-[11px] text-slate-400 gap-1">
            <span>{response.disclaimer}</span>
            {response.data_sources.length > 0 && (
              <span className="text-slate-400 font-mono">Source: {response.data_sources.join(', ')}</span>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

// ── Main Patient Digital Twin Page ───────────────────────────────────────────

export default function PatientDetailPage() {
  const { id } = useParams<{ id: string }>();
  const patientId = parseInt(id || '1', 10);

  const [patient, setPatient] = useState<PatientDetail | null>(null);
  const [timeline, setTimeline] = useState<TimelineEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isFallback, setIsFallback] = useState(false);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      apiClient.getPatient(patientId),
      apiClient.getPatientTimeline(patientId),
    ])
      .then(([pRes, tRes]) => {
        setPatient(pRes.data);
        setTimeline(tRes.data);
        setIsFallback(pRes.isFallback || tRes.isFallback);
      })
      .catch(e => setError(e.message))
      .finally(() => setLoading(false));
  }, [patientId]);

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] gap-3">
        <div className="animate-spin rounded-full h-12 w-12 border-4 border-teal-600 border-t-transparent" />
        <p className="text-sm text-slate-500 font-medium">Reconstructing Patient Digital Twin…</p>
      </div>
    );
  }

  if (error || !patient) {
    return (
      <div className="card border-red-200 bg-red-50 flex gap-3 p-6">
        <AlertCircle className="text-red-500 shrink-0 mt-0.5" size={20} />
        <div>
          <h2 className="font-bold text-red-900">Patient Twin Not Found</h2>
          <p className="text-sm text-red-700 mt-1">{error || 'No record matching this identifier.'}</p>
          <Link to="/patients" className="btn-secondary text-xs mt-3 inline-block">
            ← Back to Patient Directory
          </Link>
        </div>
      </div>
    );
  }

  // Derive unique clinical elements
  const allConditions = Array.from(new Set(patient.encounters.flatMap(e => e.conditions)));
  const allMedications = Array.from(new Set(patient.encounters.flatMap(e => e.medications)));
  const allHospitals = Array.from(new Set(patient.encounters.map(e => e.hospital?.hospital_name).filter(Boolean)));
  const allDoctors = Array.from(new Set(patient.encounters.map(e => e.doctor?.doctor_name).filter(Boolean)));

  // Test results summary for chart
  const testResultsCounts = patient.encounters.reduce((acc: Record<string, number>, e) => {
    const res = e.test_results || 'Unknown';
    acc[res] = (acc[res] || 0) + 1;
    return acc;
  }, {});

  const testChartData = Object.entries(testResultsCounts).map(([name, count]) => ({
    name,
    count,
    color: name === 'Normal' ? '#10b981' : name === 'Abnormal' ? '#ef4444' : '#f59e0b',
  }));

  const totalBilling = patient.encounters
    .filter(e => e.billing_amount)
    .reduce((sum, e) => sum + parseFloat(e.billing_amount || '0'), 0);

  return (
    <div className="space-y-6 animate-fadeIn">
      {isFallback && <DemoBanner />}

      {/* Navigation Breadcrumb */}
      <div>
        <Link
          to="/patients"
          className="inline-flex items-center gap-2 text-xs font-semibold text-slate-500 hover:text-teal-700 transition-colors"
        >
          <ArrowLeft size={14} />
          <span>Back to All Patients</span>
        </Link>
      </div>

      {/* Patient Twin Profile Header */}
      <div className="card shadow-xs bg-white border border-slate-200 p-6">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="flex items-center gap-4">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-tr from-teal-600 to-teal-400 text-white flex items-center justify-center font-bold text-2xl shadow-md shadow-teal-700/20">
              {patient.name.charAt(0)}
            </div>
            <div>
              <div className="flex items-center gap-3">
                <h1 className="text-2xl font-extrabold text-slate-900 tracking-tight">
                  {patient.name}
                </h1>
                <span className="badge badge-green text-xs font-semibold">Active Twin</span>
              </div>
              <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500 mt-1.5">
                <span className="font-semibold text-slate-700">Internal ID: #{patient.patient_id}</span>
                <span>•</span>
                <span>{patient.gender ?? 'Unspecified'}</span>
                <span>•</span>
                <span>{patient.age ? `${patient.age} years old` : 'Age unknown'}</span>
                {patient.blood_type && (
                  <>
                    <span>•</span>
                    <span className="badge badge-blue inline-flex items-center gap-1 font-semibold">
                      <Droplets size={11} />
                      {patient.blood_type}
                    </span>
                  </>
                )}
              </div>
            </div>
          </div>

          <div className="flex flex-row md:flex-col items-end justify-between md:justify-center border-t md:border-t-0 pt-3 md:pt-0 border-slate-100 gap-1 text-xs text-slate-500">
            <p className="font-semibold text-slate-700">
              {patient.encounters.length} Recorded Hospital {patient.encounters.length === 1 ? 'Visit' : 'Visits'}
            </p>
            <p className="text-[11px] text-slate-400">
              Last Profile Update: {new Date(patient.updated_at).toLocaleDateString()}
            </p>
          </div>
        </div>
      </div>

      {/* Main Grid: Clinical Overview & Sidebar */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left 2 Columns: Clinical Twin Modules */}
        <div className="lg:col-span-2 space-y-6">
          {/* Medical Conditions & Medications */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="card shadow-xs">
              <h3 className="text-sm font-bold text-slate-900 mb-3 flex items-center gap-2">
                <Stethoscope size={16} className="text-teal-600" />
                <span>Recorded Conditions</span>
              </h3>
              {allConditions.length > 0 ? (
                <div className="flex flex-wrap gap-2">
                  {allConditions.map(c => (
                    <span key={c} className="badge badge-red font-semibold py-1 px-2.5 text-xs">
                      {c}
                    </span>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-400">No medical conditions recorded.</p>
              )}
            </div>

            <div className="card shadow-xs">
              <h3 className="text-sm font-bold text-slate-900 mb-3 flex items-center gap-2">
                <Pill size={16} className="text-teal-600" />
                <span>Prescribed Medications</span>
              </h3>
              {allMedications.length > 0 ? (
                <div className="flex flex-wrap gap-2">
                  {allMedications.map(m => (
                    <span key={m} className="badge badge-green font-semibold py-1 px-2.5 text-xs">
                      {m}
                    </span>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-400">No medications on record.</p>
              )}
            </div>
          </div>

          {/* Clinical Visualizations & Observations */}
          <div className="card shadow-xs">
            <div className="flex items-center justify-between mb-3">
              <div>
                <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                  <Activity size={16} className="text-teal-600" />
                  <span>Encounter Test Results Distribution</span>
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Aggregate laboratory and diagnostic status across all visits
                </p>
              </div>
              <span className="text-xs text-slate-400">Source: Staged Test Results</span>
            </div>

            <div className="h-44 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={testChartData} layout="vertical" margin={{ left: 20, right: 20, top: 10, bottom: 10 }}>
                  <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#f1f5f9" />
                  <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="name" width={90} tick={{ fontSize: 11, fontWeight: 600 }} />
                  <RechartsTooltip formatter={(v: any) => [`${v} encounter(s)`, 'Frequency']} />
                  <Bar dataKey="count" radius={[0, 6, 6, 0]}>
                    {testChartData.map((entry) => (
                      <Cell key={entry.name} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>

            {/* Informative Provenance Notice */}
            <div className="mt-4 p-3 bg-slate-50 rounded-xl border border-slate-200 text-xs text-slate-600">
              <p className="font-semibold text-slate-800 mb-0.5">Digital Twin Fidelity Note:</p>
              <p>
                The Kaggle Healthcare Dataset captures episodic admission records with a categorical "Test Results" outcome.
                Continuous longitudinal telemetry (e.g. repeated ambulatory blood pressure or continuous glucose curves) is not present in the dataset.
                In adherence to system engineering principles, no synthetic vital signs curves are fabricated.
              </p>
            </div>
          </div>

          {/* AI Records Assistant */}
          <AIAssistant patientId={patient.patient_id} patientName={patient.name} />

          {/* Chronological Event Timeline */}
          <div className="card shadow-xs">
            <h3 className="text-sm font-bold text-slate-900 mb-4 flex items-center gap-2">
              <Clock size={16} className="text-teal-600" />
              <span>Chronological Encounter Timeline</span>
            </h3>
            <div className="relative pl-6 space-y-6 before:absolute before:left-2.5 before:top-2 before:bottom-2 before:w-0.5 before:bg-slate-200">
              {timeline.map((ev, idx) => (
                <div key={idx} className="relative">
                  {/* Dot */}
                  <div className={`absolute -left-6 top-1 w-3.5 h-3.5 rounded-full border-2 border-white ${
                    ev.event_type === 'admission' ? 'bg-teal-600' : 'bg-slate-400'
                  }`} />
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-slate-900 text-xs">{ev.title}</span>
                      <span className="text-[11px] text-slate-400">{ev.event_date}</span>
                    </div>
                    <p className="text-xs text-slate-600 mt-1 leading-relaxed">{ev.description}</p>
                    {ev.metadata.billing && (
                      <span className="inline-block text-[11px] text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-md mt-1 font-medium">
                        Billed: ${parseFloat(ev.metadata.billing).toLocaleString()}
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Detailed Encounter History Table */}
          <div className="card shadow-xs p-0 overflow-hidden">
            <div className="p-4 border-b border-slate-100 flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <Calendar size={16} className="text-teal-600" />
                <span>Hospital Admission History ({patient.encounters.length})</span>
              </h3>
              <span className="text-xs text-slate-400">Normalized 3NF Table</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-600 uppercase font-semibold">
                  <tr>
                    <th className="py-2.5 px-4">Dates</th>
                    <th className="py-2.5 px-4">Triage</th>
                    <th className="py-2.5 px-4">Hospital & Doctor</th>
                    <th className="py-2.5 px-4">Condition</th>
                    <th className="py-2.5 px-4">Test Result</th>
                    <th className="py-2.5 px-4 text-right">Billing</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {patient.encounters.map(enc => (
                    <tr key={enc.encounter_id} className="hover:bg-slate-50/80">
                      <td className="py-3 px-4">
                        <p className="font-medium text-slate-800">{enc.admission_date ?? '—'}</p>
                        <p className="text-slate-400 text-[10px]">to {enc.discharge_date ?? 'ongoing'}</p>
                      </td>
                      <td className="py-3 px-4">
                        <span className={`badge ${
                          enc.admission_type === 'Emergency' ? 'badge-red' :
                          enc.admission_type === 'Urgent' ? 'badge-yellow' : 'badge-blue'
                        }`}>
                          {enc.admission_type}
                        </span>
                      </td>
                      <td className="py-3 px-4">
                        <p className="font-medium text-slate-800">{enc.hospital?.hospital_name ?? 'Hospital'}</p>
                        <p className="text-slate-400 text-[10px]">{enc.doctor?.doctor_name ?? 'Physician'}</p>
                      </td>
                      <td className="py-3 px-4">
                        {enc.conditions.map(c => (
                          <span key={c} className="badge badge-red mr-1">{c}</span>
                        ))}
                      </td>
                      <td className="py-3 px-4">
                        <span className={`badge ${
                          enc.test_results === 'Normal' ? 'badge-green' :
                          enc.test_results === 'Abnormal' ? 'badge-red' : 'badge-yellow'
                        }`}>
                          {enc.test_results ?? '—'}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-right font-semibold text-slate-800">
                        {enc.billing_amount ? `$${parseFloat(enc.billing_amount).toLocaleString()}` : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        {/* Right Column: Metadata & Completeness */}
        <div className="space-y-6">
          <CompletenessBar
            score={patient.data_completeness.score}
            fields={patient.data_completeness.fields}
          />

          {/* Billing & Insurance Summary Card */}
          <div className="card shadow-xs">
            <h3 className="text-sm font-bold text-slate-900 mb-3 flex items-center gap-2">
              <DollarSign size={16} className="text-teal-600" />
              <span>Billing & Insurance</span>
            </h3>
            <div className="space-y-3 text-xs">
              <div className="flex justify-between py-1.5 border-b border-slate-100">
                <span className="text-slate-500">Cumulative Billed</span>
                <span className="font-bold text-slate-900 text-sm">
                  ${totalBilling.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </span>
              </div>
              <div className="flex justify-between py-1 border-b border-slate-100">
                <span className="text-slate-500">Active Insurance</span>
                <span className="font-medium text-slate-800">
                  {patient.encounters[0]?.insurance_provider || 'Self-pay'}
                </span>
              </div>
              <div className="flex justify-between py-1 border-b border-slate-100">
                <span className="text-slate-500">Encounter Coverage</span>
                <span className="font-medium text-slate-800">
                  {patient.encounters.length} claims filed
                </span>
              </div>
            </div>
          </div>

          {/* Doctors & Hospitals History */}
          <div className="card shadow-xs space-y-4">
            <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <Building2 size={16} className="text-teal-600" />
              <span>Care Network History</span>
            </h3>

            <div>
              <p className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider mb-1.5">
                Attending Physicians
              </p>
              <div className="space-y-1">
                {allDoctors.map(d => (
                  <p key={d} className="text-xs text-slate-700 font-medium bg-slate-50 px-2.5 py-1 rounded-lg">
                    {d}
                  </p>
                ))}
              </div>
            </div>

            <div>
              <p className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider mb-1.5">
                Admitting Facilities
              </p>
              <div className="space-y-1">
                {allHospitals.map(h => (
                  <p key={h} className="text-xs text-slate-700 font-medium bg-slate-50 px-2.5 py-1 rounded-lg">
                    {h}
                  </p>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
