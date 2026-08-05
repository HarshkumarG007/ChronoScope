import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { ArrowLeft, ZoomIn, ZoomOut, Maximize2, Info } from 'lucide-react';
import CytoscapeComponent from 'react-cytoscapejs';
import cytoscape, { type Core, type ElementDefinition } from 'cytoscape';
import { queryClaimsAsOf, type Claim } from '../api/client';

/** M4-T3: Graph Explorer — Cytoscape.js interactive temporal graph with time-slider. */

const GRAPH_STYLE: cytoscape.Stylesheet[] = [
  {
    selector: 'node',
    style: {
      'background-color': '#1e2a3a',
      'border-color': '#22d3ee',
      'border-width': 1.5,
      color: '#e2e8f0',
      'font-size': '10px',
      'text-valign': 'bottom',
      'text-margin-y': 6,
      label: 'data(label)',
      width: 36,
      height: 36,
    },
  },
  {
    selector: 'node[type="entity"]',
    style: { 'background-color': '#0e7490', 'border-color': '#22d3ee' },
  },
  {
    selector: 'node[type="claim"]',
    style: { 'background-color': '#1e1b4b', 'border-color': '#818cf8', shape: 'round-rectangle' },
  },
  {
    selector: 'edge',
    style: {
      'line-color': '#334155',
      'target-arrow-color': '#334155',
      'target-arrow-shape': 'triangle',
      'curve-style': 'bezier',
      'font-size': '9px',
      color: '#64748b',
      label: 'data(label)',
      'text-background-color': '#0f172a',
      'text-background-opacity': 1,
      'text-background-padding': '2px',
      width: 1.5,
    },
  },
  {
    selector: ':selected',
    style: {
      'border-color': '#f59e0b',
      'line-color': '#f59e0b',
      'target-arrow-color': '#f59e0b',
      'border-width': 2,
    },
  },
];

function claimsToElements(claims: Claim[]): ElementDefinition[] {
  const nodes = new Map<string, ElementDefinition>();
  const edges: ElementDefinition[] = [];

  claims.forEach((c, i) => {
    // Subject node
    if (!nodes.has(c.subject)) {
      nodes.set(c.subject, {
        data: { id: c.subject, label: c.subject, type: 'entity' },
      });
    }
    // Object node
    if (!nodes.has(c.object)) {
      nodes.set(c.object, {
        data: { id: c.object, label: c.object, type: 'entity' },
      });
    }
    // Claim node
    const claimId = c.id ?? `claim-${i}`;
    nodes.set(claimId, {
      data: {
        id: claimId,
        label: `${c.predicate}\n(${(c.confidence * 100).toFixed(0)}%)`,
        type: 'claim',
        confidence: c.confidence,
        source: c.source,
        asserted_time: c.asserted_time,
        valid_from: c.valid_from,
        valid_to: c.valid_to,
      },
    });
    // Edges: subject → claim → object
    edges.push({ data: { source: c.subject, target: claimId, label: '' } });
    edges.push({ data: { source: claimId, target: c.object, label: '' } });
  });

  return [...nodes.values(), ...edges];
}

export default function GraphExplorer() {
  const { id: caseId } = useParams<{ id: string }>();
  const cyRef = useRef<Core | null>(null);

  // Time-slider state (ISO date string)
  const now = new Date().toISOString().slice(0, 10);
  const [asOf, setAsOf] = useState(now);
  const [sliderDate, setSliderDate] = useState(now);

  const [elements, setElements] = useState<ElementDefinition[]>([]);
  const [loading, setLoading] = useState(false);
  const [selectedNode, setSelectedNode] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Fetch graph data for the current as-of timestamp
  const fetchGraph = useCallback(async (dateStr: string) => {
    setLoading(true);
    setError(null);
    try {
      const claims = await queryClaimsAsOf(`${dateStr}T23:59:59Z`);
      setElements(claimsToElements(claims));
    } catch (e) {
      setError('Failed to load graph. Check graph-service connectivity.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchGraph(asOf);
  }, [asOf, fetchGraph]);

  // Apply layout whenever elements change
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy || elements.length === 0) return;
    cy.layout({ name: 'cose', animate: true, animationDuration: 400, padding: 40 }).run();
  }, [elements]);

  function handleNodeTap(data: Record<string, unknown>) {
    setSelectedNode(data);
  }

  return (
    <div className="max-w-7xl mx-auto px-4 py-6">
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <Link
            to={`/cases/${caseId}`}
            className="flex items-center gap-1.5 text-sm text-gray-400 hover:text-white transition-colors"
          >
            <ArrowLeft size={14} /> Case Detail
          </Link>
          <span className="text-gray-600">/</span>
          <h1 className="text-sm font-semibold text-white">Knowledge Graph</h1>
        </div>
        <div className="flex items-center gap-2">
          <button
            className="btn-ghost py-1 px-2"
            onClick={() => cyRef.current?.zoom(cyRef.current.zoom() * 1.2)}
            title="Zoom in"
          >
            <ZoomIn size={14} />
          </button>
          <button
            className="btn-ghost py-1 px-2"
            onClick={() => cyRef.current?.zoom(cyRef.current.zoom() * 0.8)}
            title="Zoom out"
          >
            <ZoomOut size={14} />
          </button>
          <button
            className="btn-ghost py-1 px-2"
            onClick={() => cyRef.current?.fit(undefined, 40)}
            title="Fit to screen"
          >
            <Maximize2 size={14} />
          </button>
        </div>
      </div>

      {/* Time-slider */}
      <div className="card mb-4">
        <p className="section-title">Temporal View — As of</p>
        <div className="flex items-center gap-4">
          <input
            id="time-slider"
            type="range"
            min="2020-01-01"
            max={now}
            step="1"
            value={sliderDate}
            className="flex-1 accent-cyan-400 h-1 cursor-pointer"
            onChange={(e) => setSliderDate(e.target.value)}
            onMouseUp={() => setAsOf(sliderDate)}
            onKeyUp={() => setAsOf(sliderDate)}
          />
          <span className="font-mono text-accent-cyan text-sm min-w-[100px] text-right">
            {sliderDate}
          </span>
        </div>
        <p className="text-xs text-gray-600 mt-2">
          Drag to scrub through the temporal graph. The graph shows the knowledge state on the selected date.
        </p>
      </div>

      <div className="flex gap-4" style={{ height: '60vh' }}>
        {/* Graph canvas */}
        <div className="flex-1 rounded-xl border border-border-subtle overflow-hidden bg-surface-raised relative">
          {loading && (
            <div className="absolute inset-0 flex items-center justify-center bg-surface-raised/80 z-10">
              <div className="w-6 h-6 border-2 border-accent-cyan border-t-transparent rounded-full animate-spin" />
            </div>
          )}
          {error && (
            <div id="graph-error" className="absolute inset-0 flex items-center justify-center text-accent-red text-sm">
              {error}
            </div>
          )}
          {elements.length === 0 && !loading && !error && (
            <div className="absolute inset-0 flex flex-col items-center justify-center text-gray-600 text-sm gap-2">
              <Info size={20} />
              No claims in the graph for this date.
            </div>
          )}
          <CytoscapeComponent
            elements={elements}
            style={{ width: '100%', height: '100%' }}
            stylesheet={GRAPH_STYLE}
            cy={(cy) => {
              cyRef.current = cy;
              cy.on('tap', 'node', (evt) => {
                handleNodeTap(evt.target.data() as Record<string, unknown>);
              });
            }}
          />
        </div>

        {/* Inspector panel */}
        <div className="w-64 shrink-0">
          <div className="card h-full overflow-auto">
            <p className="section-title">Node Inspector</p>
            {selectedNode ? (
              <dl className="space-y-2 text-xs">
                {Object.entries(selectedNode)
                  .filter(([k]) => !['id'].includes(k))
                  .map(([k, v]) => (
                    <div key={k}>
                      <dt className="text-gray-500 uppercase tracking-wide">{k.replace(/_/g, ' ')}</dt>
                      <dd className="font-mono text-gray-300 break-all mt-0.5">
                        {String(v ?? '—')}
                      </dd>
                    </div>
                  ))}
              </dl>
            ) : (
              <p className="text-xs text-gray-600">Click a node to inspect its properties.</p>
            )}
          </div>
        </div>
      </div>

      {/* Legend */}
      <div className="flex items-center gap-6 mt-4 text-xs text-gray-500">
        <span className="flex items-center gap-1.5">
          <span className="w-3 h-3 rounded-full bg-cyan-700 border border-accent-cyan" /> Entity
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-3 h-5 rounded bg-indigo-900 border border-indigo-400" /> Claim (predicate)
        </span>
      </div>
    </div>
  );
}
