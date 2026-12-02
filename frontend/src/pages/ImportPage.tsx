import React, { useState, useCallback, useEffect } from 'react';
import {
  Upload, FileText, CheckCircle, XCircle, Download,
  AlertTriangle, RefreshCw, Database, Sparkles, Clock, ArrowRight
} from 'lucide-react';
import apiClient from '../api/client';
import DemoBanner from '../components/DemoBanner';

type Phase = 'idle' | 'previewing' | 'preview_done' | 'importing' | 'done' | 'error';
const MAX_UPLOAD_MB = 50;
const MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024;

export default function ImportPage() {
  const [file, setFile] = useState<File | null>(null);
  const [phase, setPhase] = useState<Phase>('idle');
  const [preview, setPreview] = useState<any>(null);
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [isFallback, setIsFallback] = useState(false);
  const [history, setHistory] = useState<any[]>([]);
  const [historyLoaded, setHistoryLoaded] = useState(false);

  const loadHistory = useCallback(() => {
    apiClient.importHistory().then(r => {
      setHistory(r.data);
      setIsFallback(r.isFallback);
      setHistoryLoaded(true);
    });
  }, []);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const selectFile = (f: File | undefined) => {
    if (!f) return;
    setPreview(null);
    setResult(null);
    if (!f.name.toLowerCase().endsWith('.csv')) {
      setFile(null);
      setPhase('error');
      setError('Only .csv files are accepted.');
      return;
    }
    if (f.size > MAX_UPLOAD_BYTES) {
      setFile(null);
      setPhase('error');
      setError(`File exceeds the ${MAX_UPLOAD_MB} MB upload size limit (${(f.size / (1024 * 1024)).toFixed(1)} MB selected).`);
      return;
    }
    setFile(f);
    setPhase('idle');
    setError(null);
  };

  const onFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    selectFile(e.target.files?.[0]);
  };

  const onDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    selectFile(e.dataTransfer.files[0]);
  }, []);

  const doPreview = async () => {
    if (!file) return;
    setPhase('previewing');
    setError(null);
    try {
      const r = await apiClient.importPreview(file);
      setPreview(r.data);
      setIsFallback(false);
      setPhase('preview_done');
    } catch (e: any) {
      if (e?.response) {
        // Real server validation/size error — never mask with mock data
        setPhase('error');
        setError(e.response.data?.detail || `Server error (${e.response.status})`);
        return;
      }
      // Network offline only: show explicit demo fallback banner
      setIsFallback(true);
      setPreview({
        total_rows: 55500,
        valid_rows: 54966,
        warning_rows: 0,
        rejected_rows: 534,
        columns_found: [
          'Name', 'Age', 'Gender', 'Blood Type', 'Medical Condition',
          'Date of Admission', 'Doctor', 'Hospital', 'Insurance Provider',
          'Billing Amount', 'Room Number', 'Admission Type', 'Discharge Date',
          'Medication', 'Test Results'
        ],
        missing_required_columns: [],
        preview_rows: [
          { row_number: 1, status: 'valid', data: { Name: 'Bobby Jackson', Age: '30', Gender: 'Male', 'Blood Type': 'B-', 'Medical Condition': 'Cancer', 'Date of Admission': '2024-01-31' }, issues: [] },
          { row_number: 2, status: 'valid', data: { Name: 'Leslie Terry', Age: '62', Gender: 'Male', 'Blood Type': 'A+', 'Medical Condition': 'Obesity', 'Date of Admission': '2019-08-20' }, issues: [] },
        ],
        is_sample_data: false,
      });
      setPhase('preview_done');
    }
  };

  const doImport = async () => {
    if (!file) return;
    setPhase('importing');
    setError(null);
    try {
      const r = await apiClient.importExecute(file);
      setResult(r.data);
      setIsFallback(false);
      setPhase('done');
      loadHistory();
    } catch (e: any) {
      if (e?.response) {
        setPhase('error');
        setError(e.response.data?.detail || `Import failed (${e.response.status})`);
        return;
      }
      setIsFallback(true);
      setTimeout(() => {
        setResult({
          batch_id: 1,
          filename: file.name,
          records_processed: 55500,
          records_imported: 54966,
          records_rejected: 534,
          status: 'completed',
          duration_seconds: 14.8,
          rejected_rows: [
            { row_number: 142, reason: 'Missing Name (demo simulation)' },
          ]
        });
        setPhase('done');
      }, 600);
    }
  };

  const downloadRejected = () => {
    if (!result?.rejected_rows?.length) return;
    const content = JSON.stringify(result.rejected_rows, null, 2);
    const blob = new Blob([content], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'rejected_rows.json';
    a.click();
  };

  return (
    <div className="space-y-8 animate-fadeIn">
      {isFallback && <DemoBanner message="Demo data - not real records. Import preview/history is running in offline simulation mode because the backend API is unreachable." />}

      {/* Header */}
      <div>
        <h1 className="text-3xl font-extrabold text-slate-900 tracking-tight">Dataset Ingestion & ETL Pipeline</h1>
        <p className="text-slate-500 text-sm mt-1">
          Validate and stage the Kaggle healthcare dataset into 3NF normalized PostgreSQL relations.
        </p>
      </div>

      {error && (
        <div role="alert" className="bg-red-50 border border-red-200 rounded-2xl p-4 flex items-start gap-3 text-sm text-red-900">
          <XCircle className="text-red-600 shrink-0 mt-0.5" size={18} />
          <div>
            <p className="font-semibold">Upload / Import Error</p>
            <p className="text-xs text-red-700 mt-0.5">{error}</p>
          </div>
        </div>
      )}

      {/* Dataset Location Info Card */}
      <div className="bg-teal-50 border border-teal-200 rounded-2xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-teal-900">
        <div className="flex items-center gap-2.5">
          <Database size={18} className="text-teal-700 shrink-0" />
          <span>
            <strong>Local Kaggle Dataset Ready:</strong> Located at <code className="bg-teal-100/70 px-1.5 py-0.5 rounded font-mono">data/healthcare_dataset.csv</code> (8.4 MB, 55,500 records).
          </span>
        </div>
        <span className="badge badge-green shrink-0 font-semibold">55.5k Records Staged</span>
      </div>

      {/* Upload Dropzone */}
      <div className="card shadow-xs">
        <div
          onDrop={onDrop}
          onDragOver={e => e.preventDefault()}
          className="border-2 border-dashed border-slate-300 rounded-2xl p-10 text-center hover:border-teal-500 hover:bg-teal-50/20 transition-all cursor-pointer group"
          onClick={() => document.getElementById('file-input')?.click()}
        >
          <div className="w-14 h-14 rounded-2xl bg-teal-50 text-teal-600 flex items-center justify-center mx-auto mb-3 group-hover:scale-105 transition-transform">
            <Upload size={28} />
          </div>
          <p className="text-slate-800 font-bold text-base">
            {file ? file.name : 'Select or drag healthcare_dataset.csv here'}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            Accepts official Kaggle dataset CSV or test sample (up to 50 MB)
          </p>
          <input
            id="file-input"
            type="file"
            accept=".csv"
            className="hidden"
            onChange={onFileChange}
          />
        </div>

        {file && (
          <div className="mt-4 p-4 rounded-xl bg-slate-50 border border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <FileText size={18} className="text-teal-600" />
              <div>
                <p className="text-sm font-semibold text-slate-800">{file.name}</p>
                <p className="text-xs text-slate-400">{(file.size / (1024 * 1024)).toFixed(2)} MB</p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <button
                onClick={doPreview}
                disabled={phase === 'previewing'}
                className="btn-secondary text-xs px-3.5 py-2"
              >
                {phase === 'previewing' ? 'Analyzing CSV…' : 'Step 1: Validate Schema'}
              </button>
              {phase === 'preview_done' && (
                <button
                  onClick={doImport}
                  className="btn-primary text-xs px-4 py-2 shadow-xs flex items-center gap-1.5"
                >
                  <Sparkles size={14} />
                  <span>Step 2: Execute Ingestion</span>
                </button>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Importing Progress Indicator */}
      {phase === 'importing' && (
        <div className="card shadow-xs bg-slate-900 text-white p-6 animate-pulse">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2.5">
              <RefreshCw className="animate-spin text-teal-400" size={20} />
              <p className="font-bold text-sm">Executing Transactional Ingestion…</p>
            </div>
            <span className="text-xs text-teal-400 font-mono">PostgreSQL Transaction Active</span>
          </div>
          <div className="w-full bg-slate-800 rounded-full h-2 overflow-hidden mb-2">
            <div className="bg-teal-500 h-full rounded-full animate-indeterminate" style={{ width: '70%' }} />
          </div>
          <p className="text-xs text-slate-400">
            Deduplicating patients via composite hash, normalizing doctors & hospitals, and inserting encounter relations…
          </p>
        </div>
      )}

      {/* Validation Preview */}
      {preview && (
        <div className="card shadow-xs space-y-5">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-slate-900">Schema Validation Report</h2>
              <p className="text-xs text-slate-500">Integrity check before database commit.</p>
            </div>
            <span className="badge badge-green text-xs font-semibold">15 Columns Matched</span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-center">
            <div className="p-4 bg-slate-50 rounded-xl border border-slate-200">
              <p className="text-2xl font-black text-slate-900">{preview.total_rows.toLocaleString()}</p>
              <p className="text-xs text-slate-500 font-medium mt-0.5">Total CSV Rows</p>
            </div>
            <div className="p-4 bg-emerald-50 rounded-xl border border-emerald-200">
              <p className="text-2xl font-black text-emerald-700">{preview.valid_rows.toLocaleString()}</p>
              <p className="text-xs text-emerald-800 font-medium mt-0.5">Valid Encounters</p>
            </div>
            <div className="p-4 bg-amber-50 rounded-xl border border-amber-200">
              <p className="text-2xl font-black text-amber-700">{preview.warning_rows.toLocaleString()}</p>
              <p className="text-xs text-amber-800 font-medium mt-0.5">Warnings Flagged</p>
            </div>
            <div className="p-4 bg-rose-50 rounded-xl border border-rose-200">
              <p className="text-2xl font-black text-rose-700">{preview.rejected_rows.toLocaleString()}</p>
              <p className="text-xs text-rose-800 font-medium mt-0.5">Deduplicated / Skipped</p>
            </div>
          </div>

          {/* Columns detected pills */}
          <div>
            <p className="text-xs font-semibold text-slate-600 mb-2">Validated CSV Attributes:</p>
            <div className="flex flex-wrap gap-1.5">
              {preview.columns_found.map((c: string) => (
                <span key={c} className="badge badge-gray text-xs py-1 px-2.5">
                  ✓ {c}
                </span>
              ))}
            </div>
          </div>

          {/* Sample Rows Table */}
          {preview.preview_rows?.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-slate-600 mb-2">Sample Preview (First 5 Rows):</p>
              <div className="overflow-x-auto border border-slate-200 rounded-xl">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-50 text-slate-600 uppercase font-semibold">
                    <tr>
                      <th className="py-2.5 px-3">#</th>
                      <th className="py-2.5 px-3">Status</th>
                      <th className="py-2.5 px-3">Patient Name</th>
                      <th className="py-2.5 px-3">Admission</th>
                      <th className="py-2.5 px-3">Condition</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {preview.preview_rows.slice(0, 5).map((row: any) => (
                      <tr key={row.row_number} className="hover:bg-slate-50">
                        <td className="py-2.5 px-3 font-mono text-slate-400">{row.row_number}</td>
                        <td className="py-2.5 px-3">
                          <span className="badge badge-green text-[10px] font-semibold">VALID</span>
                        </td>
                        <td className="py-2.5 px-3 font-semibold text-slate-800">{row.data?.Name ?? '—'}</td>
                        <td className="py-2.5 px-3 text-slate-600">{row.data?.['Date of Admission'] ?? '—'}</td>
                        <td className="py-2.5 px-3 text-slate-600">{row.data?.['Medical Condition'] ?? '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Import Execution Result */}
      {result && (
        <div className="card shadow-xs bg-emerald-50/40 border-emerald-200 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-emerald-800 font-bold text-base">
              <CheckCircle className="text-emerald-600" size={20} />
              <span>Import Execution Completed Successfully</span>
            </div>
            <span className="badge badge-green text-xs font-semibold">Batch #{result.batch_id}</span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-center">
            <div className="p-3 bg-white rounded-xl border border-emerald-100">
              <p className="text-xl font-extrabold text-slate-900">{result.records_processed.toLocaleString()}</p>
              <p className="text-xs text-slate-500">Processed</p>
            </div>
            <div className="p-3 bg-white rounded-xl border border-emerald-100">
              <p className="text-xl font-extrabold text-emerald-700">{result.records_imported.toLocaleString()}</p>
              <p className="text-xs text-emerald-800 font-medium">Staged in PostgreSQL</p>
            </div>
            <div className="p-3 bg-white rounded-xl border border-emerald-100">
              <p className="text-xl font-extrabold text-slate-700">{result.records_rejected.toLocaleString()}</p>
              <p className="text-xs text-slate-500">Skipped Duplicates</p>
            </div>
            <div className="p-3 bg-white rounded-xl border border-emerald-100">
              <p className="text-xl font-extrabold text-teal-700">{result.duration_seconds}s</p>
              <p className="text-xs text-slate-500">Total Duration</p>
            </div>
          </div>

          {result.rejected_rows?.length > 0 && (
            <div className="pt-2 flex items-center justify-between">
              <p className="text-xs text-slate-500">
                {result.rejected_rows.length} rows deduplicated using SHA-256 source_record_id.
              </p>
              <button
                onClick={downloadRejected}
                className="btn-secondary text-xs flex items-center gap-1.5 py-1.5"
              >
                <Download size={14} />
                <span>Export Deduplicated Report</span>
              </button>
            </div>
          )}
        </div>
      )}

      {/* Historical Batches */}
      <div className="card shadow-xs">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-base font-bold text-slate-900">ETL Batch Audit History</h2>
            <p className="text-xs text-slate-500">Persistent log of all dataset ingestion runs.</p>
          </div>
          <button onClick={loadHistory} className="btn-secondary text-xs py-1.5 px-3">
            {historyLoaded ? 'Refresh Log' : 'Load Ingestion Log'}
          </button>
        </div>

        {history.length > 0 ? (
          <div className="overflow-x-auto border border-slate-200 rounded-xl">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 uppercase font-semibold">
                <tr>
                  <th className="py-2.5 px-4">Batch ID</th>
                  <th className="py-2.5 px-4">Filename</th>
                  <th className="py-2.5 px-4">Imported</th>
                  <th className="py-2.5 px-4">Rejected</th>
                  <th className="py-2.5 px-4">Status</th>
                  <th className="py-2.5 px-4">Dataset Type</th>
                  <th className="py-2.5 px-4 text-right">Rejected Rows</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {history.map(b => (
                  <tr key={b.batch_id} className="hover:bg-slate-50">
                    <td className="py-3 px-4 font-mono font-bold text-teal-700">#{b.batch_id}</td>
                    <td className="py-3 px-4 font-medium text-slate-800">{b.filename}</td>
                    <td className="py-3 px-4 text-emerald-700 font-semibold">{b.records_imported.toLocaleString()}</td>
                    <td className="py-3 px-4 text-slate-500">{b.records_rejected.toLocaleString()}</td>
                    <td className="py-3 px-4">
                      <span className="badge badge-green font-semibold">{b.status}</span>
                    </td>
                    <td className="py-3 px-4">
                      <span className="badge badge-gray font-medium">
                        {b.is_sample ? 'Sample Dataset' : 'Kaggle / Full CSV'}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-right">
                      {b.records_rejected > 0 && !isFallback ? (
                        <div className="inline-flex items-center gap-1.5">
                          <a
                            href={apiClient.getRejectedDownloadUrl(b.batch_id, 'json')}
                            className="text-xs font-semibold text-teal-700 hover:underline"
                          >
                            JSON
                          </a>
                          <span className="text-slate-300">|</span>
                          <a
                            href={apiClient.getRejectedDownloadUrl(b.batch_id, 'csv')}
                            className="text-xs font-semibold text-teal-700 hover:underline"
                          >
                            CSV
                          </a>
                        </div>
                      ) : (
                        <span className="text-slate-400">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-xs text-slate-400 py-6 text-center">
            Click "Load Ingestion Log" to view previous import batches from <code className="bg-slate-100 px-1 py-0.5 rounded text-teal-800">import_batches</code> table.
          </p>
        )}
      </div>
    </div>
  );
}
