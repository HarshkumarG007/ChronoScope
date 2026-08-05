import React from 'react';
import { Link } from 'react-router-dom';
import { formatDistanceToNow } from 'date-fns';
import { type Case } from '../api/client';
import { clsx } from 'clsx';

const STATUS_BADGE: Record<Case['status'], string> = {
  PENDING: 'badge-pending',
  PROCESSING: 'badge-processing',
  COMPLETE: 'badge-complete',
  CONTESTED: 'badge-contested',
  ERROR: 'badge-error',
};

interface CaseCardProps {
  /** The case data to display. */
  case_: Case;
}

/** Card representing a single investigation case in the dashboard grid. */
export function CaseCard({ case_ }: CaseCardProps) {
  return (
    <Link
      to={`/cases/${case_.id}`}
      id={`case-card-${case_.id}`}
      className="card group hover:border-accent-cyan/40 hover:bg-surface-overlay transition-all duration-200 animate-fade-in"
    >
      {/* Header row */}
      <div className="flex items-start justify-between gap-3 mb-3">
        <h3 className="font-semibold text-sm text-white group-hover:text-accent-cyan transition-colors line-clamp-2 flex-1">
          {case_.title}
        </h3>
        <span className={STATUS_BADGE[case_.status]}>{case_.status}</span>
      </div>

      {/* Description */}
      {case_.description && (
        <p className="text-xs text-gray-400 mb-3 line-clamp-2">{case_.description}</p>
      )}

      {/* Footer */}
      <div className="flex items-center justify-between mt-auto pt-2 border-t border-border-muted">
        <span className="text-xs font-mono text-gray-500">
          {formatDistanceToNow(new Date(case_.created_at), { addSuffix: true })}
        </span>
        <span className="text-xs text-gray-600 font-mono truncate max-w-[120px]">{case_.id.slice(0, 8)}&hellip;</span>
      </div>
    </Link>
  );
}
