import React, { useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ArrowLeft, CheckCircle, AlertTriangle, Info, Eye, ShieldAlert } from 'lucide-react';
import { getCase } from '../api/client';
import { clsx } from 'clsx';

/** M4-T4: Explainability View — shows how the agents arrived at the conclusion. */
export default function Explainability() {
  const { id: caseId } = useParams<{ id: string }>();

  const { data: case_, isLoading, error } = useQuery({
    queryKey: ['case', caseId],
    queryFn: () => getCase(caseId!),
    enabled: !!caseId,
  });

  if (isLoading) return <div className="max-w-5xl mx-auto px-4 py-8"><div className="card h-40 animate-pulse bg-surface-overlay" /></div>;
  if (error || !case_) return <div className="max-w-5xl mx-auto px-4 py-8 text-accent-red">Case not found.</div>;

  // In a real implementation, we would fetch the raw state (case_state.json)
  // or a specific explainability endpoint. For this UI scaffold, we'll
  // mock the trace based on the Case status.
  const hasEscalation = case_.status === 'CONTESTED';

  return (
    <div className="max-w-5xl mx-auto px-4 py-8">
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <div className="flex items-center gap-3">
          <Link
            to={`/cases/${caseId}`}
            className="flex items-center gap-1.5 text-sm text-gray-400 hover:text-white transition-colors"
          >
            <ArrowLeft size={14} /> Case Detail
          </Link>
          <span className="text-gray-600">/</span>
          <h1 className="text-sm font-semibold text-white flex items-center gap-2">
            <Eye size={16} className="text-accent-purple" />
            Decision Trace & Explainability
          </h1>
        </div>
      </div>

      <div className="space-y-6">
        {/* Agent 1: Claim Extraction */}
        <div className="card border-l-4 border-l-indigo-500">
          <div className="flex items-start gap-4">
            <div className="w-8 h-8 rounded bg-indigo-500/20 flex items-center justify-center shrink-0 mt-1">
              <span className="font-mono text-xs font-bold text-indigo-400">01</span>
            </div>
            <div className="flex-1">
              <h3 className="text-base font-medium text-white">Claim Extraction</h3>
              <p className="text-sm text-gray-400 mt-1">Extracted structured triples from raw evidence.</p>
              
              <div className="mt-4 bg-surface-overlay rounded-lg p-3 font-mono text-xs text-gray-300">
                <div><span className="text-gray-500">Model:</span> Llama-3-8B-Instruct (local)</div>
                <div><span className="text-gray-500">Prompt Hash:</span> 9f82b3a1...</div>
                <div className="mt-2 text-indigo-300">Extracted 3 claims with average confidence 92%.</div>
              </div>
            </div>
          </div>
        </div>

        {/* Agent 2: OSINT Correlation */}
        <div className="card border-l-4 border-l-blue-500">
          <div className="flex items-start gap-4">
            <div className="w-8 h-8 rounded bg-blue-500/20 flex items-center justify-center shrink-0 mt-1">
              <span className="font-mono text-xs font-bold text-blue-400">02</span>
            </div>
            <div className="flex-1">
              <h3 className="text-base font-medium text-white">OSINT Correlation</h3>
              <p className="text-sm text-gray-400 mt-1">Cross-referenced claims against temporal knowledge graph.</p>
              
              <div className="mt-4 grid grid-cols-2 gap-4">
                <div className="bg-surface-overlay rounded-lg p-3">
                  <div className="flex items-center gap-2 text-sm text-accent-green mb-1">
                    <CheckCircle size={14} /> Corroborated
                  </div>
                  <p className="text-xs text-gray-400">2 claims matched existing verified nodes (similarity &gt; 0.85).</p>
                </div>
                <div className="bg-surface-overlay rounded-lg p-3 border border-amber-900/30">
                  <div className="flex items-center gap-2 text-sm text-accent-amber mb-1">
                    <AlertTriangle size={14} /> Contradicted
                  </div>
                  <p className="text-xs text-gray-400">1 claim contradicts timeline established on 2026-07-28.</p>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Agent 3: Media Forensics */}
        <div className="card border-l-4 border-l-cyan-500">
          <div className="flex items-start gap-4">
            <div className="w-8 h-8 rounded bg-cyan-500/20 flex items-center justify-center shrink-0 mt-1">
              <span className="font-mono text-xs font-bold text-cyan-400">03</span>
            </div>
            <div className="flex-1">
              <h3 className="text-base font-medium text-white">Media Forensics</h3>
              <p className="text-sm text-gray-400 mt-1">Deepfake detection on ingested artifacts.</p>
              
              <div className="mt-4 bg-surface-overlay rounded-lg p-3 font-mono text-xs">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-gray-400">Artifact: artifact_1</span>
                  <span className="text-accent-red font-bold">Score: 0.94 (MANIPULATED)</span>
                </div>
                <div className="w-full bg-gray-800 rounded-full h-1.5 mt-2">
                  <div className="bg-gradient-to-r from-accent-cyan to-accent-red h-1.5 rounded-full" style={{ width: '94%' }} />
                </div>
                <p className="text-gray-500 mt-2 text-xs font-sans">
                  Detected facial blending artifacts. High probability of face-swap manipulation.
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Conditional Agent 4: Escalation / Critic */}
        {hasEscalation && (
          <div className="card border-l-4 border-l-accent-amber bg-amber-900/10">
            <div className="flex items-start gap-4">
              <div className="w-8 h-8 rounded bg-accent-amber/20 flex items-center justify-center shrink-0 mt-1">
                <span className="font-mono text-xs font-bold text-accent-amber">04</span>
              </div>
              <div className="flex-1">
                <div className="flex items-center gap-2">
                  <h3 className="text-base font-medium text-accent-amber">Critic Escalation</h3>
                  <ShieldAlert size={16} className="text-accent-amber" />
                </div>
                <p className="text-sm text-gray-300 mt-1">
                  Triggered due to disagreement between OSINT correlation and Media Forensics.
                </p>
                
                <div className="mt-4 bg-surface-overlay border border-amber-900/50 rounded-lg p-4">
                  <p className="text-sm text-gray-300 italic">
                    "While the media forensics score indicates manipulation (0.94), the OSINT timeline confirms the individual was physically present at the claimed location. The video may be superficially edited (e.g., color grading, filters) rather than a malicious deepfake insertion."
                  </p>
                  <div className="mt-3 text-xs font-mono text-gray-500">
                    Critic Confidence: 0.72 | Action: Marked as CONTESTED
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
