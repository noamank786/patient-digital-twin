import React, { useEffect, useState } from 'react';
import { BrowserRouter, Routes, Route, NavLink, Link, useLocation } from 'react-router-dom';
import {
  LayoutDashboard, Users, Database, Upload,
  Activity, HeartPulse, Search, Server, Sparkles,
  ExternalLink, ShieldCheck
} from 'lucide-react';

import DashboardPage from './pages/DashboardPage';
import PatientsPage from './pages/PatientsPage';
import PatientDetailPage from './pages/PatientDetailPage';
import AnalyticsPage from './pages/AnalyticsPage';
import ImportPage from './pages/ImportPage';
import DatabaseConceptsPage from './pages/DatabaseConceptsPage';
import DemoBanner from './components/DemoBanner';
import apiClient from './api/client';

const navLinks = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/patients', label: 'Patients', icon: Users },
  { to: '/analytics', label: 'Analytics', icon: Activity },
  { to: '/import', label: 'Import Data', icon: Upload },
  { to: '/database', label: 'DB Concepts', icon: Database },
];

function HeaderBar({ isLive }: { isLive: boolean }) {
  return (
    <header className="h-16 bg-white border-b border-slate-200 sticky top-0 z-20 px-8 flex items-center justify-between shadow-xs">
      <div className="flex items-center gap-4">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-teal-700 bg-teal-50 px-2.5 py-1 rounded-md border border-teal-200">
            ADBMS Academic Project
          </span>
          <span className="hidden sm:inline-block text-xs text-slate-500 font-medium">
            B.Tech Computer Science
          </span>
        </div>
      </div>

      <div className="flex items-center gap-4">
        {/* Backend connectivity badge */}
        <div className={`flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium border ${
          isLive
            ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
            : 'bg-amber-50 text-amber-800 border-amber-200'
        }`}>
          <span className={`w-2 h-2 rounded-full ${isLive ? 'bg-emerald-500 animate-pulse' : 'bg-amber-500'}`} />
          <span>{isLive ? 'PostgreSQL Live Connected' : 'Demo / Standalone Mode'}</span>
        </div>

        <Link
          to="/database"
          className="hidden md:flex items-center gap-1.5 text-xs text-slate-600 hover:text-teal-700 font-medium bg-slate-100 hover:bg-slate-200 px-3 py-1.5 rounded-lg transition-colors"
        >
          <Database size={13} />
          <span>Schema & Queries</span>
        </Link>
      </div>
    </header>
  );
}

export default function App() {
  const [isLive, setIsLive] = useState(true);
  const [healthChecked, setHealthChecked] = useState(false);

  useEffect(() => {
    apiClient.health()
      .then(() => setIsLive(true))
      .catch(() => setIsLive(false))
      .finally(() => setHealthChecked(true));

    const handleConnection = (e: Event) => {
      const detail = (e as CustomEvent<{ isLive: boolean }>).detail;
      if (detail && typeof detail.isLive === 'boolean') {
        setIsLive(detail.isLive);
        setHealthChecked(true);
      }
    };
    window.addEventListener('pdt:connection', handleConnection);
    return () => window.removeEventListener('pdt:connection', handleConnection);
  }, []);

  return (
    <BrowserRouter>
      <div className="min-h-screen flex bg-slate-50 text-slate-900 font-sans">
        {/* Sidebar */}
        <aside className="w-64 bg-slate-900 text-white flex flex-col fixed h-full z-30 shadow-xl border-r border-slate-800">
          {/* Logo */}
          <div className="p-6 border-b border-slate-800">
            <Link to="/" className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-teal-500 flex items-center justify-center text-white shadow-md shadow-teal-500/30">
                <HeartPulse size={24} />
              </div>
              <div>
                <h1 className="text-sm font-bold text-white tracking-tight">Patient Twin DB</h1>
                <p className="text-xs text-teal-400 font-medium">AI-Based ADBMS System</p>
              </div>
            </Link>
          </div>

          {/* Navigation Links */}
          <nav className="flex-1 p-4 space-y-1.5 overflow-y-auto">
            <p className="px-3 text-[11px] font-semibold text-slate-400 uppercase tracking-wider mb-2">
              System Modules
            </p>
            {navLinks.map(({ to, label, icon: Icon, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all ${
                    isActive
                      ? 'bg-teal-600 text-white shadow-md shadow-teal-900/40 font-semibold'
                      : 'text-slate-300 hover:bg-slate-800/80 hover:text-white'
                  }`
                }
              >
                <Icon size={18} />
                <span>{label}</span>
              </NavLink>
            ))}

            <div className="pt-6">
              <p className="px-3 text-[11px] font-semibold text-slate-400 uppercase tracking-wider mb-2">
                Features & Compliance
              </p>
              <div className="px-3.5 py-3 rounded-xl bg-slate-800/50 border border-slate-700/60 text-xs text-slate-300 space-y-2">
                <div className="flex items-center gap-2 text-teal-400 font-medium">
                  <ShieldCheck size={14} />
                  <span>3NF Relational DB</span>
                </div>
                <div className="flex items-center gap-2 text-emerald-400 font-medium">
                  <Sparkles size={14} />
                  <span>Grounded AI Assistant</span>
                </div>
                <div className="flex items-center gap-2 text-blue-400 font-medium">
                  <Server size={14} />
                  <span>Kaggle 55.5k Records</span>
                </div>
              </div>
            </div>
          </nav>

          {/* Sidebar Footer */}
          <div className="p-4 border-t border-slate-800 bg-slate-950/60">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>PostgreSQL 16</span>
              <span className="text-teal-400">v1.0.0</span>
            </div>
            <p className="text-[11px] text-slate-500 mt-1">
              Academic prototype • No clinical advice
            </p>
          </div>
        </aside>

        {/* Main Content Area */}
        <div className="ml-64 flex-1 flex flex-col min-w-0">
          <HeaderBar isLive={isLive} />
          <main className="flex-1 p-8 max-w-7xl w-full mx-auto space-y-6">
            {healthChecked && !isLive && <DemoBanner />}
            <Routes>
              <Route path="/" element={<DashboardPage />} />
              <Route path="/patients" element={<PatientsPage />} />
              <Route path="/patients/:id" element={<PatientDetailPage />} />
              <Route path="/analytics" element={<AnalyticsPage />} />
              <Route path="/import" element={<ImportPage />} />
              <Route path="/database" element={<DatabaseConceptsPage />} />
            </Routes>
          </main>
        </div>
      </div>
    </BrowserRouter>
  );
}
