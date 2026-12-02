import React from 'react';
import { AlertTriangle } from 'lucide-react';
import { Link } from 'react-router-dom';

export default function DemoBanner({ message }: { message?: string }) {
  return (
    <div
      role="alert"
      data-testid="demo-data-banner"
      className="bg-amber-50 border border-amber-300 rounded-2xl p-4 flex items-start gap-3 shadow-xs"
    >
      <AlertTriangle className="text-amber-600 mt-0.5 shrink-0" size={20} />
      <div className="flex-1 text-sm text-amber-950">
        <p className="font-bold">Demo data - not real records</p>
        <p className="text-amber-800 text-xs mt-0.5">
          {message ||
            'Backend PostgreSQL API is currently unreachable. Displaying local demonstration fallback data only — do not treat these values as database records.'}
        </p>
      </div>
      <Link
        to="/database"
        className="text-xs font-semibold text-amber-900 underline hover:text-amber-950 shrink-0"
      >
        View DB Setup →
      </Link>
    </div>
  );
}
