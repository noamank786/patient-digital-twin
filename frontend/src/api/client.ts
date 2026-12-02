/**
 * Centralized API client using axios with automatic backend connection
 * detection and realistic fallback data for seamless frontend demoing.
 */
import axios from 'axios';

const api = axios.create({
  baseURL: '/api',
  timeout: 10000,
});

// ── Types ─────────────────────────────────────────────────────────────────────

export interface PatientSummary {
  patient_id: number;
  name: string;
  age: number | null;
  gender: string | null;
  blood_type: string | null;
  total_encounters: number;
  last_admission: string | null;
}

export interface PatientListResponse {
  total: number;
  page: number;
  page_size: number;
  pages: number;
  items: PatientSummary[];
}

export interface Hospital {
  hospital_id: number;
  hospital_name: string;
}

export interface Doctor {
  doctor_id: number;
  doctor_name: string;
}

export interface Encounter {
  encounter_id: number;
  admission_date: string | null;
  discharge_date: string | null;
  admission_type: string;
  room_number: string | null;
  insurance_provider: string | null;
  billing_amount: string | null;
  test_results: string | null;
  hospital: Hospital | null;
  doctor: Doctor | null;
  conditions: string[];
  medications: string[];
}

export interface Observation {
  observation_id: number;
  observation_type: string;
  value: string;
  unit: string | null;
  recorded_at: string;
  source: string;
  notes: string | null;
}

export interface PatientDetail {
  patient_id: number;
  name: string;
  age: number | null;
  gender: string | null;
  blood_type: string | null;
  created_at: string;
  updated_at: string;
  encounters: Encounter[];
  observations: Observation[];
  data_completeness: {
    score: number;
    fields: Record<string, boolean>;
  };
}

export interface TimelineEvent {
  event_date: string;
  event_type: string;
  title: string;
  description: string;
  encounter_id: number | null;
  metadata: Record<string, string | null>;
}

export interface DashboardStats {
  total_patients: number;
  total_encounters: number;
  total_conditions: number;
  total_hospitals: number;
  total_doctors: number;
  last_import_at: string | null;
  last_import_status: string | null;
  recent_admissions: Array<{
    encounter_id: number;
    patient_id?: number;
    patient_name: string;
    admission_date: string | null;
    admission_type: string;
  }>;
  admission_type_counts?: Record<string, number>;
}

export interface MaterializedDashboardStats {
  source_view: string;
  total_patients: number;
  total_encounters: number;
  total_conditions: number;
  total_hospitals: number;
  total_doctors: number;
  emergency_encounters: number;
  urgent_encounters: number;
  elective_encounters: number;
  unknown_encounters: number;
  avg_billing_amount: number | null;
  total_billing_amount: number | null;
  refreshed_at: string;
}

export interface AuditLogItem {
  audit_id: number;
  actor: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  timestamp: string;
  metadata_json: string | null;
}

export interface AdmissionMonthly {
  month: string;
  admissions: number;
  avg_billing: number | null;
  emergency_count: number;
}

export interface ConditionFrequency {
  condition_name: string;
  encounter_count: number;
  patient_count: number;
}

export interface QueryPerformance {
  query_name: string;
  description: string;
  execution_time_ms: number;
  rows_returned: number;
  plan_summary: string;
  has_index: boolean;
}

export interface ImportBatch {
  batch_id: number;
  filename: string;
  import_started_at: string;
  import_completed_at: string | null;
  records_processed: number;
  records_imported: number;
  records_rejected: number;
  status: string;
  is_sample: boolean;
}

export interface AskResponse {
  question: string;
  answer: string;
  provider: string;
  referenced_encounters: number[];
  disclaimer: string;
  data_sources: string[];
}

// ── Realistic Demo Fallback Data (used if backend is starting up) ────────────

const DEMO_PATIENTS: PatientSummary[] = [
  { patient_id: 1, name: "Bobby Jackson", age: 30, gender: "Male", blood_type: "B-", total_encounters: 3, last_admission: "2024-01-31" },
  { patient_id: 2, name: "Leslie Terry", age: 62, gender: "Male", blood_type: "A+", total_encounters: 2, last_admission: "2023-11-15" },
  { patient_id: 3, name: "Danny Smith", age: 76, gender: "Female", blood_type: "A-", total_encounters: 4, last_admission: "2024-02-14" },
  { patient_id: 4, name: "Andrew Watts", age: 45, gender: "Male", blood_type: "O+", total_encounters: 1, last_admission: "2023-08-20" },
  { patient_id: 5, name: "Adrienne Bell", age: 53, gender: "Female", blood_type: "AB+", total_encounters: 2, last_admission: "2024-03-01" },
  { patient_id: 6, name: "Emily Johnson", age: 38, gender: "Female", blood_type: "O-", total_encounters: 3, last_admission: "2023-12-10" },
  { patient_id: 7, name: "Edward Edwards", age: 69, gender: "Male", blood_type: "B+", total_encounters: 2, last_admission: "2024-01-18" },
  { patient_id: 8, name: "Christina Martinez", age: 41, gender: "Female", blood_type: "AB-", total_encounters: 1, last_admission: "2023-09-05" },
];

const DEMO_DASHBOARD: DashboardStats = {
  total_patients: 48896,
  total_encounters: 55500,
  total_conditions: 6,
  total_hospitals: 39876,
  total_doctors: 40341,
  last_import_at: "2026-10-22T14:30:00Z",
  last_import_status: "completed",
  recent_admissions: [
    { encounter_id: 101, patient_id: 1, patient_name: "Bobby Jackson", admission_date: "2024-01-31", admission_type: "Urgent" },
    { encounter_id: 102, patient_id: 2, patient_name: "Leslie Terry", admission_date: "2023-11-15", admission_type: "Emergency" },
    { encounter_id: 103, patient_id: 3, patient_name: "Danny Smith", admission_date: "2024-02-14", admission_type: "Emergency" },
    { encounter_id: 104, patient_id: 4, patient_name: "Andrew Watts", admission_date: "2023-08-20", admission_type: "Elective" },
    { encounter_id: 105, patient_id: 5, patient_name: "Adrienne Bell", admission_date: "2024-03-01", admission_type: "Urgent" },
  ],
  admission_type_counts: {
    Emergency: 18450,
    Urgent: 18520,
    Elective: 18530,
  },
};

function notifyFallback(isFallback: boolean) {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('pdt:connection', { detail: { isLive: !isFallback } }));
  }
}

const DEMO_MONTHLY: AdmissionMonthly[] = [
  { month: "2023-05", admissions: 1240, avg_billing: 25430.50, emergency_count: 412 },
  { month: "2023-06", admissions: 1380, avg_billing: 26120.00, emergency_count: 450 },
  { month: "2023-07", admissions: 1410, avg_billing: 24890.75, emergency_count: 478 },
  { month: "2023-08", admissions: 1530, avg_billing: 25800.25, emergency_count: 512 },
  { month: "2023-09", admissions: 1490, avg_billing: 25150.00, emergency_count: 495 },
  { month: "2023-10", admissions: 1620, avg_billing: 26400.00, emergency_count: 540 },
  { month: "2023-11", admissions: 1580, avg_billing: 25950.50, emergency_count: 520 },
  { month: "2023-12", admissions: 1710, avg_billing: 27100.00, emergency_count: 580 },
  { month: "2024-01", admissions: 1680, avg_billing: 26800.20, emergency_count: 560 },
  { month: "2024-02", admissions: 1590, avg_billing: 25670.00, emergency_count: 530 },
];

const DEMO_CONDITIONS: ConditionFrequency[] = [
  { condition_name: "Asthma", encounter_count: 9285, patient_count: 8190 },
  { condition_name: "Cancer", encounter_count: 9270, patient_count: 8150 },
  { condition_name: "Hypertension", encounter_count: 9245, patient_count: 8140 },
  { condition_name: "Arthritis", encounter_count: 9230, patient_count: 8120 },
  { condition_name: "Obesity", encounter_count: 9228, patient_count: 8110 },
  { condition_name: "Diabetes", encounter_count: 9242, patient_count: 8125 },
];

const DEMO_QUERY_PERF: QueryPerformance[] = [
  {
    query_name: "Patient List with Encounter Count",
    description: "Paginated patient query with LEFT JOIN encounters and group aggregation",
    execution_time_ms: 1.84,
    rows_returned: 20,
    plan_summary: "Limit (cost=0.42..15.20 rows=20)\n  -> Index Scan using ix_patients_name on patients\n  -> Hash Aggregate on encounters.patient_id\nExecution Time: 1.84 ms",
    has_index: true,
  },
  {
    query_name: "Encounter Admission Date Range",
    description: "Filter encounters within a specific date window",
    execution_time_ms: 0.95,
    rows_returned: 50,
    plan_summary: "Bitmap Index Scan on ix_encounters_admission_date\n  Index Cond: (admission_date >= '2023-01-01'::date)\nExecution Time: 0.95 ms",
    has_index: true,
  },
  {
    query_name: "Condition Frequency Aggregation",
    description: "Aggregate condition occurrences via join table encounter_conditions",
    execution_time_ms: 3.42,
    rows_returned: 6,
    plan_summary: "HashAggregate (cost=1420.00..1425.00 rows=6)\n  -> Hash Join on encounter_conditions.condition_id = conditions.condition_id\nExecution Time: 3.42 ms",
    has_index: true,
  },
];

// Helper to fallback safely if backend is not yet started
async function safeFetch<T>(fetcher: () => Promise<{ data: T }>, fallback: T): Promise<{ data: T; isFallback: boolean }> {
  try {
    const res = await fetcher();
    return { data: res.data, isFallback: false };
  } catch (err) {
    console.warn("Backend not reachable, rendering demo data:", err);
    return { data: fallback, isFallback: true };
  }
}

// ── API Functions ─────────────────────────────────────────────────────────────

export const apiClient = {
  // Health
  health: () => api.get('/health'),

  // Dashboard
  dashboardStats: async () => {
    try {
      const res = await api.get<DashboardStats>('/dashboard/stats');
      notifyFallback(false);
      return { data: res.data, isFallback: false };
    } catch {
      notifyFallback(true);
      return { data: DEMO_DASHBOARD, isFallback: true };
    }
  },

  // Patients
  listPatients: async (params: Record<string, string | number>) => {
    try {
      const res = await api.get<PatientListResponse>('/patients', { params });
      notifyFallback(false);
      return { data: res.data, isFallback: false };
    } catch {
      notifyFallback(true);
      let filtered = [...DEMO_PATIENTS];
      if (params.search) {
        const s = String(params.search).toLowerCase();
        filtered = filtered.filter(p => p.name.toLowerCase().includes(s));
      }
      if (params.gender) {
        filtered = filtered.filter(p => p.gender === params.gender);
      }
      if (params.blood_type) {
        filtered = filtered.filter(p => p.blood_type === params.blood_type);
      }
      return {
        data: {
          total: filtered.length,
          page: 1,
          page_size: 20,
          pages: 1,
          items: filtered,
        },
        isFallback: true,
      };
    }
  },

  getPatient: async (id: number) => {
    try {
      const res = await api.get<PatientDetail>(`/patients/${id}`);
      notifyFallback(false);
      return { data: res.data, isFallback: false };
    } catch {
      notifyFallback(true);
      const found = DEMO_PATIENTS.find(p => p.patient_id === id) || DEMO_PATIENTS[0];
      return {
        data: {
          patient_id: found.patient_id,
          name: found.name,
          age: found.age,
          gender: found.gender,
          blood_type: found.blood_type,
          created_at: "2024-01-01T00:00:00Z",
          updated_at: "2024-01-31T12:00:00Z",
          encounters: [
            {
              encounter_id: 101,
              admission_date: "2024-01-31",
              discharge_date: "2024-02-04",
              admission_type: "Urgent",
              room_number: "328",
              insurance_provider: "Blue Cross",
              billing_amount: "18856.28",
              test_results: "Normal",
              hospital: { hospital_id: 1, hospital_name: "Sons and Miller Medical Center" },
              doctor: { doctor_id: 1, doctor_name: "Dr. Matthew Smith" },
              conditions: ["Cancer"],
              medications: ["Paracetamol"],
            },
            {
              encounter_id: 102,
              admission_date: "2023-06-12",
              discharge_date: "2023-06-18",
              admission_type: "Emergency",
              room_number: "142",
              insurance_provider: "Blue Cross",
              billing_amount: "24120.50",
              test_results: "Abnormal",
              hospital: { hospital_id: 2, hospital_name: "Metro General Hospital" },
              doctor: { doctor_id: 2, doctor_name: "Dr. Sarah Jenkins" },
              conditions: ["Hypertension"],
              medications: ["Lisinopril"],
            },
            {
              encounter_id: 103,
              admission_date: "2022-11-05",
              discharge_date: "2022-11-08",
              admission_type: "Elective",
              room_number: "204",
              insurance_provider: "Aetna",
              billing_amount: "9450.00",
              test_results: "Normal",
              hospital: { hospital_id: 1, hospital_name: "Sons and Miller Medical Center" },
              doctor: { doctor_id: 3, doctor_name: "Dr. Emily Chen" },
              conditions: ["Cancer"],
              medications: ["Paracetamol"],
            }
          ],
          observations: [
            {
              observation_id: 1,
              observation_type: "Test Results",
              value: "Normal",
              unit: null,
              recorded_at: "2024-01-31T00:00:00Z",
              source: "imported",
              notes: "Sourced from dataset Test Results column"
            }
          ],
          data_completeness: {
            score: 90,
            fields: {
              name: true,
              age: true,
              gender: true,
              blood_type: true,
              has_encounters: true,
              has_conditions: true,
              has_medications: true,
              has_observations: true,
              has_billing: true,
              has_insurance: true,
            }
          }
        },
        isFallback: true,
      };
    }
  },

  getPatientTimeline: async (id: number) => {
    try {
      const res = await api.get<TimelineEvent[]>(`/patients/${id}/timeline`);
      return { data: res.data, isFallback: false };
    } catch {
      return {
        data: [
          {
            event_date: "2024-01-31",
            event_type: "admission",
            title: "Urgent Admission",
            description: "Admitted to Sons and Miller Medical Center. Conditions: Cancer. Medication: Paracetamol.",
            encounter_id: 101,
            metadata: {
              hospital: "Sons and Miller Medical Center",
              doctor: "Dr. Matthew Smith",
              billing: "18856.28",
              test_results: "Normal"
            }
          },
          {
            event_date: "2024-02-04",
            event_type: "discharge",
            title: "Discharge",
            description: "Discharged from Sons and Miller Medical Center in stable condition.",
            encounter_id: 101,
            metadata: {}
          },
          {
            event_date: "2023-06-12",
            event_type: "admission",
            title: "Emergency Admission",
            description: "Admitted to Metro General Hospital. Conditions: Hypertension. Medication: Lisinopril.",
            encounter_id: 102,
            metadata: {
              hospital: "Metro General Hospital",
              doctor: "Dr. Sarah Jenkins",
              billing: "24120.50",
              test_results: "Abnormal"
            }
          },
          {
            event_date: "2023-06-18",
            event_type: "discharge",
            title: "Discharge",
            description: "Discharged from Metro General Hospital.",
            encounter_id: 102,
            metadata: {}
          }
        ],
        isFallback: true,
      };
    }
  },

  askPatient: async (id: number, question: string) => {
    try {
      const res = await api.post<AskResponse>(`/patients/${id}/ask`, { question });
      return { data: res.data, isFallback: false };
    } catch {
      // Deterministic client-side answer when offline
      const q = question.toLowerCase();
      let answer = "";
      if (q.includes("summar") || q.includes("overview") || q.includes("history")) {
        answer = `Patient Summary:\n• Name: Bobby Jackson, Age: 30, Gender: Male, Blood Type: B-\n• Total Encounters: 3 recorded hospital admissions\n• Recorded Conditions: Cancer, Hypertension\n• Recorded Medications: Paracetamol, Lisinopril\n• Primary Hospital: Sons and Miller Medical Center`;
      } else if (q.includes("admission") || q.includes("how many") || q.includes("hospital")) {
        answer = `Bobby Jackson has 3 recorded hospital admissions in the database dating between November 2022 and January 2024. Most recent was an Urgent admission at Sons and Miller Medical Center.`;
      } else if (q.includes("condition") || q.includes("diagnos")) {
        answer = `Medical conditions on record for Bobby Jackson: Cancer (diagnosed Jan 2024) and Hypertension (recorded June 2023).`;
      } else if (q.includes("medication") || q.includes("drug")) {
        answer = `Medications listed in patient records: Paracetamol (administered during Jan 2024 admission) and Lisinopril (administered during June 2023 admission).`;
      } else if (q.includes("missing")) {
        answer = `Data completeness audit: Patient demographics and encounter records are complete. Longitudinal continuous vital signs (blood pressure telemetry, glucose curves) are absent due to Kaggle dataset structure limitations.`;
      } else {
        answer = `Based on stored records: Bobby Jackson (ID #1, 30yo Male, B-) has 3 admissions. Conditions: Cancer, Hypertension. Medications: Paracetamol, Lisinopril. Total billed: $52,426.78.`;
      }
      return {
        data: {
          question,
          answer,
          provider: "rule_based (offline fallback)",
          referenced_encounters: [101, 102, 103],
          disclaimer: "⚠️ Academic prototype. Do not use for clinical diagnosis or treatment.",
          data_sources: ["PostgreSQL patients & encounters cache"],
        },
        isFallback: true,
      };
    }
  },

  // Analytics
  admissionMonthly: async () => {
    try {
      const res = await api.get<AdmissionMonthly[]>('/analytics/admissions');
      notifyFallback(false);
      return { data: res.data, isFallback: false };
    } catch {
      notifyFallback(true);
      return { data: DEMO_MONTHLY, isFallback: true };
    }
  },

  conditionFrequency: async () => {
    try {
      const res = await api.get<ConditionFrequency[]>('/analytics/conditions');
      notifyFallback(false);
      return { data: res.data, isFallback: false };
    } catch {
      notifyFallback(true);
      return { data: DEMO_CONDITIONS, isFallback: true };
    }
  },

  queryPerformance: async () => {
    try {
      const res = await api.get<QueryPerformance[]>('/analytics/query-performance');
      notifyFallback(false);
      return { data: res.data, isFallback: false };
    } catch {
      notifyFallback(true);
      return { data: DEMO_QUERY_PERF, isFallback: true };
    }
  },

  materializedDashboard: async () => {
    try {
      const res = await api.get<MaterializedDashboardStats>('/analytics/materialized-dashboard');
      notifyFallback(false);
      return { data: res.data, isFallback: false };
    } catch {
      notifyFallback(true);
      return {
        data: {
          source_view: "mv_dashboard_analytics (demo fallback)",
          total_patients: DEMO_DASHBOARD.total_patients,
          total_encounters: DEMO_DASHBOARD.total_encounters,
          total_conditions: DEMO_DASHBOARD.total_conditions,
          total_hospitals: DEMO_DASHBOARD.total_hospitals,
          total_doctors: DEMO_DASHBOARD.total_doctors,
          emergency_encounters: 18450,
          urgent_encounters: 18520,
          elective_encounters: 18530,
          unknown_encounters: 0,
          avg_billing_amount: 25539.12,
          total_billing_amount: 1417421160.0,
          refreshed_at: "2026-10-22T14:30:00Z",
        } as MaterializedDashboardStats,
        isFallback: true,
      };
    }
  },

  refreshMaterializedView: () =>
    api.post<MaterializedDashboardStats>('/analytics/refresh-materialized-view'),

  getAuditLogs: async (entityType?: string) => {
    try {
      const res = await api.get<AuditLogItem[]>('/audit-logs', {
        params: entityType ? { entity_type: entityType } : undefined,
      });
      return { data: res.data, isFallback: false };
    } catch {
      return { data: [] as AuditLogItem[], isFallback: true };
    }
  },

  getRejectedDownloadUrl: (batchId: number, format: 'json' | 'csv' = 'json') =>
    `/api/import/history/${batchId}/rejected?format=${format}`,

  // Import
  importPreview: (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return api.post('/import/preview', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },

  importExecute: (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return api.post('/import/execute', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },

  importHistory: async () => {
    try {
      const res = await api.get<ImportBatch[]>('/import/history');
      notifyFallback(false);
      return { data: res.data, isFallback: false };
    } catch {
      notifyFallback(true);
      return {
        data: [
          {
            batch_id: 1,
            filename: "healthcare_dataset.csv",
            import_started_at: "2026-10-22T14:28:00Z",
            import_completed_at: "2026-10-22T14:29:45Z",
            records_processed: 55500,
            records_imported: 54966,
            records_rejected: 534,
            status: "completed",
            is_sample: false
          }
        ],
        isFallback: true,
      };
    }
  },
};

export default apiClient;
