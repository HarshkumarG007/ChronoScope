import React, { useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { useQuery, useMutation } from '@tanstack/react-query';
import { ArrowLeft, Play, Network, Eye, FileText, Clock } from 'lucide-react';
import { getCase, runCase, type Case } from '../api/client';
import { useCaseWebSocket } from '../hooks/useCaseWebSocket';
import { clsx } from 'clsx';

const STATUS_COLOR: Record<Case['status'], string> = {
  PENDING: 'text-gray-400',
  PROCESSING: 'text-blue-400',
  COMPLETE: 'text-accent-green',
  CONTESTED: 'text-accent-amber',
  ERROR: 'text-accent-red',
};

const STATUS_DOT: Record<Case['status'], string> = {
  PENDING: 'bg-gray-500',
  PROCESSING: 'bg-blue-400 animate-pulse',
  COMPLETE: 'bg-accent-green',
  CONTESTED: 'bg-accent-amber animate-pulse-slow',
  ERROR: 'bg-accent-red',
};

/** M4-T2: Case Detail page with real-time WebSocket status updates. */
export default function CaseDetail() {
  const { id } = useParams<{ id: string }>();
  const [wsStatus, setWsStatus] = useState<string | null>(null);

  const { data: case_, isLoading, error } = useQuery({
    queryKey: ['case', id],
    queryFn: () => getCase(id!),
    enabled: !!id,
    refetchInterval: (data) =>
      data?.status === 'PROCESSING' ? 3_000 : false,
  });

  const runMutation = useMutation({
    mutationFn: () => runCase(id!),
    onSuccess: () => setWsStatus('Pipeline triggered — monitoring status…'),
  });

  // Real-time WebSocket updates (M4-T2 acceptance criterion: <1s update latency)
  useCaseWebSocket({
    caseId: id!,
    onStatusUpdate: (update) => {
      setWsStatus(`[${new Date().toLocaleTimeString()}] Status → ${update.status}${update.message ? ': ' + update.message : ''}`);
    },
  });

  if (isLoading) return <div className="max-w-5xl mx-auto px-4 py-8"><div className="card h-40 animate-pulse bg-surface-overlay" /></div>;
  if (error || !case_) return <div className="max-w-5xl mx-auto px-4 py-8 text-accent-red">Case not found.</div>;

  return (
    <div className="max-w-5xl mx-auto px-4 py-8">
      {/* Back */}
      <Link to="/" className="flex items-center gap-1.5 text-sm text-gray-400 hover:text-white mb-6 transition-colors">
        <ArrowLeft size={14} /> All Cases
      </Link>

      {/* Header */}
      <div className="flex items-start justify-between gap-4 mb-6">
        <div>
          <h1 className="text-xl font-bold text-white">{case_.title}</h1>
          {case_.description && <p className="text-sm text-gray-400 mt-1">{case_.description}</p>}
        </div>
        <div className="flex items-center gap-3 shrink-0">
          {/* Status indicator */}
          <div id="case-status-badge" className="flex items-center gap-2">
            <span className={clsx('w-2 h-2 rounded-full', STATUS_DOT[case_.status])} />
            <span className={clsx('text-sm font-mono font-medium', STATUS_COLOR[case_.status])}>
              {case_.status}
            </span>
          </div>
          {/* Run pipeline */}
          {case_.status === 'PENDING' && (
            <button
              id="run-pipeline-btn"
              className="btn-primary"
              onClick={() => runMutation.mutate()}
              disabled={runMutation.isPending}
            >
              <Play size={12} />
              {runMutation.isPending ? 'Starting…' : 'Run Pipeline'}
            </button>
          )}
        </div>
      </div>

      {/* WebSocket status stream */}
      {wsStatus && (
        <div id="ws-status-stream" className="card border-blue-800/40 mb-4 font-mono text-xs text-blue-300 flex items-start gap-2">
          <Clock size={12} className="mt-0.5 shrink-0 text-blue-400" />
          {wsStatus}
        </div>
      )}

      {/* Action navigation */}
      <div id="evidence-list" className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
        {[
          { to: `/cases/${id}/graph`, label: 'Knowledge Graph', icon: Network, color: 'text-accent-cyan' },
          { to: `/cases/${id}/explainability`, label: 'Explainability', icon: Eye, color: 'text-accent-purple' },
          { to: `/cases/${id}/report`, label: 'Report', icon: FileText, color: 'text-accent-green' },
        ].map(({ to, label, icon: Icon, color }) => (
          <Link
            key={to}
            to={to}
            className="card hover:border-accent-cyan/30 hover:bg-surface-overlay transition-all duration-200 flex flex-col items-center gap-2 py-4 text-center"
          >
            <Icon size={20} className={color} />
            <span className="text-xs text-gray-300 font-medium">{label}</span>
          </Link>
        ))}
      </div>

      {/* Metadata */}
      <div className="card">
        <p className="section-title">Metadata</p>
        <dl className="grid grid-cols-2 gap-x-6 gap-y-2 text-sm">
          <div className="flex justify-between">
            <dt className="text-gray-500">ID</dt>
            <dd className="font-mono text-gray-300 text-xs">{case_.id}</dd>
          </div>
          <div className="flex justify-between">
            <dt className="text-gray-500">Created</dt>
            <dd className="text-gray-300 text-xs">{new Date(case_.created_at).toLocaleString()}</dd>
          </div>
          <div className="flex justify-between">
            <dt className="text-gray-500">Team</dt>
            <dd className="text-gray-300 text-xs">{case_.team_id ?? '—'}</dd>
          </div>
        </dl>
      </div>
    </div>
  );
}
