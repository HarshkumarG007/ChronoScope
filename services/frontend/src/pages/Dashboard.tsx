import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Search, RefreshCw } from 'lucide-react';
import { listCases, createCase, ingestFile, type Case } from '../api/client';
import { CaseCard } from '../components/CaseCard';
import { DropZone } from '../components/DropZone';

/** M4-T1: Dashboard — case listing grid + quick-ingest drop zone. */
export default function Dashboard() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState('');
  const [showCreate, setShowCreate] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [newDesc, setNewDesc] = useState('');
  const [selectedCaseId, setSelectedCaseId] = useState<string | null>(null);
  const [uploadStatus, setUploadStatus] = useState<string | null>(null);

  // Fetch cases
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['cases'],
    queryFn: () => listCases(),
    refetchInterval: 10_000, // Poll for status updates every 10s
  });

  // Create case mutation
  const createMutation = useMutation({
    mutationFn: () => createCase({ title: newTitle, description: newDesc }),
    onSuccess: (newCase) => {
      queryClient.invalidateQueries({ queryKey: ['cases'] });
      setSelectedCaseId(newCase.id);
      setShowCreate(false);
      setNewTitle('');
      setNewDesc('');
    },
  });

  // File upload mutation
  const uploadMutation = useMutation({
    mutationFn: (file: File) => ingestFile(selectedCaseId!, file),
    onSuccess: (result) => {
      setUploadStatus(result.dedup_hit ? 'Duplicate detected — reusing existing artifact.' : `Ingested: ${result.artifact_id.slice(0, 8)}…`);
      queryClient.invalidateQueries({ queryKey: ['cases'] });
    },
    onError: (err: Error) => {
      setUploadStatus(`Upload failed: ${err.message}`);
    },
  });

  const filtered = (data?.items ?? []).filter((c: Case) =>
    c.title.toLowerCase().includes(search.toLowerCase()),
  );

  return (
    <div className="max-w-7xl mx-auto px-4 py-8">
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold text-white">Investigations</h1>
          <p className="text-sm text-gray-400 mt-1">
            {data?.total ?? 0} cases · <span className="text-accent-cyan">Chronoscope</span>
          </p>
        </div>
        <div className="flex gap-3">
          <button onClick={() => refetch()} className="btn-ghost" id="refresh-btn" title="Refresh">
            <RefreshCw size={14} />
          </button>
          <button onClick={() => setShowCreate(true)} className="btn-primary" id="new-case-btn">
            <Plus size={14} /> New Case
          </button>
        </div>
      </div>

      {/* Create case panel */}
      {showCreate && (
        <div className="card mb-6 animate-slide-in">
          <p className="section-title">New Investigation Case</p>
          <div className="space-y-3">
            <input
              id="case-title-input"
              className="input"
              placeholder="Case title *"
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
            />
            <textarea
              id="case-desc-input"
              className="input resize-none"
              rows={2}
              placeholder="Description (optional)"
              value={newDesc}
              onChange={(e) => setNewDesc(e.target.value)}
            />
            <div className="flex gap-2">
              <button
                id="create-case-submit"
                className="btn-primary"
                disabled={!newTitle.trim() || createMutation.isPending}
                onClick={() => createMutation.mutate()}
              >
                {createMutation.isPending ? 'Creating…' : 'Create Case'}
              </button>
              <button className="btn-ghost" onClick={() => setShowCreate(false)}>Cancel</button>
            </div>
          </div>
        </div>
      )}

      {/* Quick ingest drop zone (shown when a case is selected) */}
      {selectedCaseId && (
        <div className="card mb-6 border-accent-cyan/30 animate-slide-in">
          <p className="section-title">Quick Ingest — Case {selectedCaseId.slice(0, 8)}…</p>
          <DropZone
            onFile={(file) => { setUploadStatus(null); uploadMutation.mutate(file); }}
            uploading={uploadMutation.isPending}
          />
          {uploadStatus && (
            <p id="upload-status" className="mt-2 text-sm text-accent-green font-mono">{uploadStatus}</p>
          )}
        </div>
      )}

      {/* Search */}
      <div className="relative mb-6">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" size={14} />
        <input
          id="case-search"
          className="input pl-8"
          placeholder="Search cases…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      {/* Cases grid */}
      {isLoading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="card h-36 animate-pulse bg-surface-overlay" />
          ))}
        </div>
      ) : error ? (
        <div id="cases-error" className="card border-accent-red/40 text-accent-red text-sm">
          Failed to load cases. Check API gateway connectivity.
        </div>
      ) : filtered.length === 0 ? (
        <div className="text-center py-16 text-gray-500">
          <p className="mb-2">No cases found.</p>
          <button className="btn-primary" onClick={() => setShowCreate(true)}>
            <Plus size={14} /> Create your first case
          </button>
        </div>
      ) : (
        <div id="cases-grid" className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {filtered.map((c: Case) => (
            <div key={c.id} onClick={() => setSelectedCaseId(c.id)}>
              <CaseCard case_={c} />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
