import { useEffect, useRef, useCallback } from 'react';
import type { Case } from '../api/client';

interface UseCaseWebSocketOptions {
  caseId: string;
  onStatusUpdate: (update: { status: Case['status']; message?: string }) => void;
}

/**
 * M4-T2: Hook that opens a WebSocket to the API gateway for real-time case
 * status updates. Reconnects automatically on drop (max 3 retries).
 *
 * @param options - caseId and callback for status updates.
 */
export function useCaseWebSocket({ caseId, onStatusUpdate }: UseCaseWebSocketOptions) {
  const wsRef = useRef<WebSocket | null>(null);
  const retriesRef = useRef(0);
  const MAX_RETRIES = 3;

  const connect = useCallback(() => {
    const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws';
    const url = `${protocol}://${window.location.host}/ws/cases/${caseId}/status`;

    const ws = new WebSocket(url);
    wsRef.current = ws;

    ws.onopen = () => {
      retriesRef.current = 0;
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data as string);
        onStatusUpdate(data);
      } catch {
        // Ignore malformed messages
      }
    };

    ws.onclose = (event) => {
      if (!event.wasClean && retriesRef.current < MAX_RETRIES) {
        retriesRef.current += 1;
        const delay = Math.min(1000 * 2 ** retriesRef.current, 16_000);
        setTimeout(connect, delay);
      }
    };
  }, [caseId, onStatusUpdate]);

  useEffect(() => {
    connect();
    return () => {
      wsRef.current?.close(1000, 'component unmounted');
    };
  }, [connect]);
}
