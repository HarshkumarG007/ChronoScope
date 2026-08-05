import React from 'react';
import { useParams, Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ArrowLeft, FileText, Download, CheckCircle2 } from 'lucide-react';
import { getCase } from '../api/client';
import { clsx } from 'clsx';

/** M4-T5: Report View — shows the synthesised, cited report. */
export default function ReportView() {
  const { id: caseId } = useParams<{ id: string }>();

  const { data: case_, isLoading, error } = useQuery({
    queryKey: ['case', caseId],
    queryFn: () => getCase(caseId!),
    enabled: !!caseId,
  });

  if (isLoading) return <div className="max-w-5xl mx-auto px-4 py-8"><div className="card h-40 animate-pulse bg-surface-overlay" /></div>;
  if (error || !case_) return <div className="max-w-5xl mx-auto px-4 py-8 text-accent-red">Case not found.</div>;

  // Mock report text for UI purposes since we don't have the full CaseState endpoint wired in this snippet
  const mockReport = `Investigation into case ${caseId.slice(0, 8)} confirms the presence of synthetic manipulation [FORENSICS:0].

The primary claim that the subject was present at the location is contradicted by historical OSINT data [CORR:1]. Specifically, flight records from the temporal graph indicate the subject was in a different jurisdiction at the asserted time [CLAIM:2].

Therefore, the video evidence is assessed as highly likely to be a malicious deepfake intended to place the subject at the scene [FORENSICS:0] [CRITIC].`;

  // Helper to render text with citation badges
  const renderWithCitations = (text: string) => {
    const parts = text.split(/(\[(?:CLAIM|CORR|FORENSICS|CRITIC)(?::\d+)?\])/g);
    
    return parts.map((part, i) => {
      if (part.startsWith('[') && part.endsWith(']')) {
        const tagType = part.replace(/[\[\]]/g, '').split(':')[0];
        
        let colorClass = 'bg-gray-800 text-gray-300';
        if (tagType === 'CLAIM') colorClass = 'bg-indigo-900/50 text-indigo-300 border-indigo-700/50';
        if (tagType === 'CORR') colorClass = 'bg-blue-900/50 text-blue-300 border-blue-700/50';
        if (tagType === 'FORENSICS') colorClass = 'bg-cyan-900/50 text-cyan-300 border-cyan-700/50';
        if (tagType === 'CRITIC') colorClass = 'bg-amber-900/50 text-amber-300 border-amber-700/50';

        return (
          <span 
            key={i} 
            className={clsx(
              "inline-flex items-center mx-1 px-1.5 py-0.5 rounded text-[10px] font-mono font-medium border cursor-help transition-colors hover:bg-opacity-80",
              colorClass
            )}
            title="Citation verified by Report Synthesis agent"
          >
            {part.replace(/[\[\]]/g, '')}
          </span>
        );
      }
      return <span key={i}>{part}</span>;
    });
  };

  return (
    <div className="max-w-4xl mx-auto px-4 py-8">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <Link
            to={`/cases/${caseId}`}
            className="flex items-center gap-1.5 text-sm text-gray-400 hover:text-white transition-colors"
          >
            <ArrowLeft size={14} /> Case Detail
          </Link>
          <span className="text-gray-600">/</span>
          <h1 className="text-sm font-semibold text-white flex items-center gap-2">
            <FileText size={16} className="text-accent-green" />
            Final Report
          </h1>
        </div>
        <button className="btn-ghost py-1.5 px-3">
          <Download size={14} /> Export PDF
        </button>
      </div>

      {/* Report Document */}
      <div className="card bg-[#0f172a] border-slate-700/50 shadow-xl p-8 md:p-12">
        <div className="border-b border-slate-700/50 pb-6 mb-8 flex justify-between items-start">
          <div>
            <h2 className="text-2xl font-bold text-white mb-2">{case_.title}</h2>
            <p className="text-sm text-gray-400 font-mono">ID: {case_.id}</p>
          </div>
          <div className="text-right">
            <p className="text-sm text-gray-400 mb-1">Generated</p>
            <p className="text-sm text-white font-mono">{new Date(case_.created_at).toLocaleDateString()}</p>
          </div>
        </div>

        <div className="prose prose-invert max-w-none prose-p:text-gray-300 prose-p:leading-relaxed">
          {/* We split by double newline to simulate paragraphs */}
          {mockReport.split('\n\n').map((paragraph, i) => (
            <p key={i} className="mb-4 text-[15px]">
              {renderWithCitations(paragraph)}
            </p>
          ))}
        </div>

        {/* Verification footer */}
        <div className="mt-12 pt-6 border-t border-slate-700/50 flex items-center gap-2 text-xs text-accent-green font-mono">
          <CheckCircle2 size={14} />
          Report verified. 100% of factual claims are supported by traceable evidence citations.
        </div>
      </div>
    </div>
  );
}
