import React, { useEffect, useState, useCallback } from 'react';
import { Link } from 'react-router-dom';
import {
  Search, ChevronLeft, ChevronRight, User, AlertCircle,
  Filter, SlidersHorizontal, ArrowUpDown, Droplets, Activity,
  Stethoscope, Sparkles
} from 'lucide-react';
import apiClient, { PatientSummary, PatientListResponse } from '../api/client';
import DemoBanner from '../components/DemoBanner';

const BLOOD_TYPES = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'];
const GENDERS = ['Male', 'Female'];

export default function PatientsPage() {
  const [data, setData] = useState<PatientListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isFallback, setIsFallback] = useState(false);

  const [search, setSearch] = useState('');
  const [gender, setGender] = useState('');
  const [bloodType, setBloodType] = useState('');
  const [page, setPage] = useState(1);
  const [sortBy, setSortBy] = useState('name');
  const [sortOrder, setSortOrder] = useState('asc');

  const fetchPatients = useCallback(() => {
    setLoading(true);
    const params: Record<string, string | number> = {
      page, page_size: 20, sort_by: sortBy, sort_order: sortOrder,
    };
    if (search) params.search = search;
    if (gender) params.gender = gender;
    if (bloodType) params.blood_type = bloodType;

    apiClient.listPatients(params)
      .then(r => {
        setData(r.data);
        setIsFallback(r.isFallback);
      })
      .catch(e => setError(e.message))
      .finally(() => setLoading(false));
  }, [page, search, gender, bloodType, sortBy, sortOrder]);

  useEffect(() => { fetchPatients(); }, [fetchPatients]);
  useEffect(() => { setPage(1); }, [search, gender, bloodType]);

  return (
    <div className="space-y-6 animate-fadeIn">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-extrabold text-slate-900 tracking-tight">Patient Digital Twins</h1>
          <p className="text-slate-500 text-sm mt-1">
            Browse and search virtual patient profiles reconstructed from hospital admission records.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="badge badge-blue text-xs px-3 py-1.5 font-semibold">
            {data ? `${data.total.toLocaleString()} Patients Found` : 'Loading…'}
          </span>
        </div>
      </div>

      {isFallback && <DemoBanner />}

      {/* Filter and Search Bar */}
      <div className="card shadow-xs space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
          {/* Search input */}
          <div className="md:col-span-5 relative">
            <Search size={18} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              placeholder="Search by patient name (e.g. Bobby Jackson)…"
              value={search}
              onChange={e => setSearch(e.target.value)}
              className="w-full pl-10 pr-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-teal-500 focus:bg-white transition-all"
            />
          </div>

          {/* Gender Filter */}
          <div className="md:col-span-2">
            <select
              value={gender}
              onChange={e => setGender(e.target.value)}
              className="w-full px-3 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-teal-500 transition-all text-slate-700"
            >
              <option value="">All Genders</option>
              {GENDERS.map(g => <option key={g} value={g}>{g}</option>)}
            </select>
          </div>

          {/* Blood Type Filter */}
          <div className="md:col-span-2">
            <select
              value={bloodType}
              onChange={e => setBloodType(e.target.value)}
              className="w-full px-3 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-teal-500 transition-all text-slate-700"
            >
              <option value="">All Blood Types</option>
              {BLOOD_TYPES.map(bt => <option key={bt} value={bt}>{bt}</option>)}
            </select>
          </div>

          {/* Sorting */}
          <div className="md:col-span-3">
            <select
              value={`${sortBy}_${sortOrder}`}
              onChange={e => {
                const [by, order] = e.target.value.split('_');
                setSortBy(by); setSortOrder(order);
              }}
              className="w-full px-3 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-teal-500 transition-all text-slate-700"
            >
              <option value="name_asc">Sort: Name (A → Z)</option>
              <option value="name_desc">Sort: Name (Z → A)</option>
              <option value="age_asc">Sort: Age (Youngest)</option>
              <option value="age_desc">Sort: Age (Oldest)</option>
            </select>
          </div>
        </div>
      </div>

      {/* Patient List Table */}
      <div className="card p-0 overflow-hidden shadow-xs border border-slate-200">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs font-bold uppercase tracking-wider text-slate-600">
              <tr>
                <th className="py-3.5 px-6">Patient Identification</th>
                <th className="py-3.5 px-4">Demographics</th>
                <th className="py-3.5 px-4">Blood Group</th>
                <th className="py-3.5 px-4">Total Visits</th>
                <th className="py-3.5 px-4">Latest Encounter</th>
                <th className="py-3.5 px-6 text-right">Digital Twin</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={6} className="py-16 text-center text-slate-400">
                    <div className="animate-spin rounded-full h-8 w-8 border-4 border-teal-600 border-t-transparent mx-auto mb-2" />
                    <p className="text-xs font-medium">Retrieving patient records…</p>
                  </td>
                </tr>
              ) : data?.items.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-16 text-center text-slate-400">
                    <User className="mx-auto mb-2 text-slate-300" size={36} />
                    <p className="text-slate-600 font-medium">No patient records match your criteria.</p>
                    <p className="text-xs text-slate-400 mt-1">Try clearing your filters or search query.</p>
                  </td>
                </tr>
              ) : (
                data?.items.map(p => (
                  <tr key={p.patient_id} className="hover:bg-slate-50/80 transition-colors">
                    {/* Name + Avatar */}
                    <td className="py-4 px-6">
                      <div className="flex items-center gap-3">
                        <div className="w-9 h-9 rounded-xl bg-teal-100 text-teal-700 flex items-center justify-center font-bold text-sm shrink-0">
                          {p.name.charAt(0)}
                        </div>
                        <div>
                          <p className="font-semibold text-slate-900 leading-tight hover:text-teal-700 transition-colors">
                            {p.name}
                          </p>
                          <p className="text-[11px] text-slate-400 font-mono mt-0.5">
                            ID #{p.patient_id}
                          </p>
                        </div>
                      </div>
                    </td>

                    {/* Demographics */}
                    <td className="py-4 px-4 text-slate-600">
                      <span className="font-medium text-slate-800">{p.age ?? '—'} yrs</span>
                      <span className="text-slate-400 mx-1.5">•</span>
                      <span>{p.gender ?? '—'}</span>
                    </td>

                    {/* Blood Type */}
                    <td className="py-4 px-4">
                      {p.blood_type ? (
                        <span className="badge badge-blue font-semibold text-xs inline-flex items-center gap-1">
                          <Droplets size={12} />
                          {p.blood_type}
                        </span>
                      ) : (
                        <span className="text-slate-400 text-xs">Unknown</span>
                      )}
                    </td>

                    {/* Encounters Count */}
                    <td className="py-4 px-4">
                      <span className="badge badge-gray font-medium text-xs">
                        {p.total_encounters} {p.total_encounters === 1 ? 'admission' : 'admissions'}
                      </span>
                    </td>

                    {/* Latest Admission */}
                    <td className="py-4 px-4 text-xs text-slate-500">
                      {p.last_admission ?? '—'}
                    </td>

                    {/* Digital Twin Link */}
                    <td className="py-4 px-6 text-right">
                      <Link
                        to={`/patients/${p.patient_id}`}
                        className="inline-flex items-center gap-1.5 text-xs font-semibold text-teal-700 bg-teal-50 hover:bg-teal-100 px-3 py-1.5 rounded-xl border border-teal-200 transition-colors"
                      >
                        <Sparkles size={13} />
                        <span>View Twin</span>
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination Bar */}
        {data && data.pages > 1 && (
          <div className="px-6 py-4 bg-slate-50/50 border-t border-slate-200 flex items-center justify-between text-xs text-slate-500">
            <span>
              Showing Page <strong>{data.page}</strong> of <strong>{data.pages}</strong> ({data.total.toLocaleString()} total profiles)
            </span>
            <div className="flex items-center gap-2">
              <button
                onClick={() => setPage(p => Math.max(1, p - 1))}
                disabled={page === 1}
                className="btn-secondary py-1.5 px-3 text-xs flex items-center gap-1 disabled:opacity-40"
              >
                <ChevronLeft size={14} />
                <span>Previous</span>
              </button>
              <button
                onClick={() => setPage(p => Math.min(data.pages, p + 1))}
                disabled={page === data.pages}
                className="btn-secondary py-1.5 px-3 text-xs flex items-center gap-1 disabled:opacity-40"
              >
                <span>Next</span>
                <ChevronRight size={14} />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
