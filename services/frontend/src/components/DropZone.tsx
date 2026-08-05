import React, { useCallback, useState } from 'react';
import { Upload, FileCheck, AlertTriangle } from 'lucide-react';
import { clsx } from 'clsx';

interface DropZoneProps {
  /** Called when a file is dropped or selected. */
  onFile: (file: File) => void;
  /** Whether an upload is in progress. */
  uploading?: boolean;
  /** Accepted MIME types, comma-separated. */
  accept?: string;
}

/**
 * Drag-and-drop file upload zone for evidence ingestion.
 * Provides visual feedback on drag-over and upload states.
 */
export function DropZone({ onFile, uploading = false, accept = 'image/*,video/*,audio/*,.pdf' }: DropZoneProps) {
  const [dragging, setDragging] = useState(false);
  const [lastFile, setLastFile] = useState<string | null>(null);

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragging(false);
      const file = e.dataTransfer.files[0];
      if (file) {
        setLastFile(file.name);
        onFile(file);
      }
    },
    [onFile],
  );

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      setLastFile(file.name);
      onFile(file);
    }
  };

  return (
    <label
      id="drop-zone"
      htmlFor="file-input"
      onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
      className={clsx(
        'flex flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed cursor-pointer',
        'min-h-[160px] px-6 py-8 transition-all duration-200',
        dragging
          ? 'border-accent-cyan bg-accent-cyan/10 scale-[1.01]'
          : 'border-border-subtle hover:border-accent-cyan/50 hover:bg-surface-overlay',
      )}
    >
      <input
        id="file-input"
        type="file"
        accept={accept}
        className="hidden"
        onChange={handleChange}
        disabled={uploading}
      />

      {uploading ? (
        <>
          <div className="w-8 h-8 border-2 border-accent-cyan border-t-transparent rounded-full animate-spin" />
          <p className="text-sm text-gray-400">Uploading…</p>
        </>
      ) : lastFile ? (
        <>
          <FileCheck className="text-accent-green" size={28} />
          <p className="text-sm text-gray-300 font-mono truncate max-w-[240px]">{lastFile}</p>
          <p className="text-xs text-gray-500">Click to replace</p>
        </>
      ) : (
        <>
          <Upload className="text-gray-500" size={28} />
          <div className="text-center">
            <p className="text-sm text-gray-300">Drop evidence file here</p>
            <p className="text-xs text-gray-500 mt-1">or click to browse — images, video, audio, PDF</p>
          </div>
        </>
      )}
    </label>
  );
}
