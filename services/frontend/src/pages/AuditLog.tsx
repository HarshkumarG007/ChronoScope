import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ShieldCheck, Server, Key, FileText, Database } from 'lucide-react';
import { listAuditLog } from '../api/client';
import { clsx } from 'clsx';

/** M4: Audit Log Viewer — WORM log transparency. */
export default function AuditLog() {
  const [page, setPage] = useState(1);

  const { data, isLoading, error } = useQuery({
    queryKey: ['audit', page],
    queryFn: () => listAuditLog(page, 50),
    refetchInterval: 10_000,
  });

  const getActionIcon = (action: string) => {
    if (action.includes('login')) return <Key size={14} className="text-accent-cyan" />;
    if (action.includes('case')) return <FileText size={14} className="text-indigo-400" />;
    if (action.includes('ingest')) return <Database size={14} className="text-accent-green" />;
    return <Server size={14} className="text-gray-400" />;
  };

  return (
    <div className="max-w-6xl mx-auto px-4 py-8">
      <div className="flex items-center gap-3 mb-6">
        <ShieldCheck size={24} className="text-accent-cyan" />
        <div>
          <h1 className="text-xl font-bold text-white">Immutable Audit Log</h1>
          <p className="text-sm text-gray-400">WORM-protected system activity records.</p>
        </div>
      </div>

      <div className="card overflow-hidden p-0">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-surface-overlay/50 border-b border-border-subtle text-xs uppercase tracking-wider text-gray-500 font-mono">
              <tr>
                <th className="px-4 py-3 font-semibold">Timestamp (UTC)</th>
                <th className="px-4 py-3 font-semibold">Actor</th>
                <th className="px-4 py-3 font-semibold">Action</th>
                <th className="px-4 py-3 font-semibold">Resource</th>
                <th className="px-4 py-3 font-semibold text-right">Req Hash</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-subtle font-mono text-[13px]">
              {isLoading ? (
                <tr><td colSpan={5} className="px-4 py-8 text-center text-gray-500">Loading audit trail...</td></tr>
              ) : error ? (
                <tr><td colSpan={5} className="px-4 py-8 text-center text-accent-red">Failed to load audit logs.</td></tr>
              ) : data?.items.length === 0 ? (
                <tr><td colSpan={5} className="px-4 py-8 text-center text-gray-500">No audit events recorded.</td></tr>
              ) : (
                data?.items.map((log) => (
                  <tr key={log.id} className="hover:bg-surface-overlay/30 transition-colors">
                    <td className="px-4 py-3 whitespace-nowrap text-gray-400">
                      {new Date(log.timestamp).toISOString().replace('T', ' ').slice(0, 19)}
                    </td>
                    <td className="px-4 py-3 text-gray-300">
                      {log.actor_id === 'system' ? (
                        <span className="text-accent-cyan bg-cyan-900/30 px-1.5 py-0.5 rounded">SYSTEM</span>
                      ) : (
                        log.actor_id.slice(0, 8)
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        {getActionIcon(log.action)}
                        <span className={clsx(
                          log.action.includes('failed') ? 'text-accent-red' : 'text-gray-300'
                        )}>{log.action}</span>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-gray-400 truncate max-w-[200px]" title={log.resource}>
                      {log.resource}
                    </td>
                    <td className="px-4 py-3 text-right text-gray-500 text-xs truncate max-w-[100px]" title={log.request_hash}>
                      {log.request_hash?.slice(0, 8) ?? '—'}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        
        {/* Pagination mock */}
        <div className="px-4 py-3 border-t border-border-subtle flex items-center justify-between bg-surface-overlay/20">
          <span className="text-xs text-gray-500">
            Showing page {page} {data ? `of ${Math.ceil(data.total / 50)}` : ''}
          </span>
          <div className="flex gap-2">
            <button 
              className="btn-ghost py-1 px-3 text-xs" 
              disabled={page === 1}
              onClick={() => setPage(p => Math.max(1, p - 1))}
            >
              Prev
            </button>
            <button 
              className="btn-ghost py-1 px-3 text-xs"
              disabled={!data || page >= Math.ceil(data.total / 50)}
              onClick={() => setPage(p => p + 1)}
            >
              Next
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
