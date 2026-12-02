"use client";

import cytoscape, { type Core, type StylesheetJson } from "cytoscape";
import { Maximize2, ZoomIn, ZoomOut } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";
import type { NetworkEdge, NetworkNode } from "@/lib/api/schemas";
import { useTheme } from "@/lib/hooks/useTheme";
import { useI18n } from "@/lib/i18n/useLang";

export interface PathHighlight {
  /** Account ids along the path, in order. */
  nodeIds: string[];
  /** Hop endpoints as [from, to] pairs. */
  hops: Array<[string, string]>;
}

interface Props {
  nodes: NetworkNode[];
  edges: NetworkEdge[];
  directed: boolean;
  selectedNodeId?: string | null;
  selectedEdgeId?: string | null;
  /** Accounts matching the search box. They are emphasized and the first one is centered. */
  matchIds?: string[];
  highlightedPath?: PathHighlight | null;
  onSelectNode?: (id: string | null) => void;
  onSelectEdge?: (id: string | null) => void;
  height?: number | string;
  /** Hide the zoom buttons (small previews). */
  compact?: boolean;
}

const SHAPES = { HIGH: "diamond", MEDIUM: "hexagon", LOW: "ellipse" } as const;

function palette() {
  const css = getComputedStyle(document.documentElement);
  const v = (name: string) => css.getPropertyValue(name).trim();
  return {
    high: v("--high"),
    medium: v("--medium"),
    low: v("--low"),
    ink: v("--ink"),
    ink3: v("--ink-3"),
    edge: v("--line-strong"),
    accent: v("--accent"),
    canvas: v("--canvas"),
  };
}

function buildStyle(c: ReturnType<typeof palette>): StylesheetJson {
  const risk = (level: "HIGH" | "MEDIUM" | "LOW", color: string) => ({
    selector: `node[risk_level = "${level}"]`,
    style: { "background-color": color, shape: SHAPES[level] },
  });
  return [
    {
      selector: "node",
      style: {
        label: "data(label)",
        color: c.ink,
        "font-size": 10,
        "text-valign": "bottom",
        "text-margin-y": 4,
        "text-outline-color": c.canvas,
        "text-outline-width": 2,
        "min-zoomed-font-size": 13,
        width: "mapData(size, 0, 1, 16, 42)",
        height: "mapData(size, 0, 1, 16, 42)",
        "border-width": 1.5,
        "border-color": c.canvas,
      },
    },
    {
      // Labels of ordinary nodes appear once the viewer zooms in; the ones that matter are always labelled.
      selector: 'node[?is_focus], node[?is_seed], node[risk_level = "HIGH"], node.match, node.picked, node.path',
      style: { "min-zoomed-font-size": 8 },
    },
    risk("HIGH", c.high),
    risk("MEDIUM", c.medium),
    risk("LOW", c.low),
    { selector: "node[?is_focus]", style: { "border-width": 4, "border-color": c.accent } },
    {
      selector: "edge",
      style: {
        width: "mapData(weight, 0, 1, 1, 6)",
        "line-color": c.edge,
        "target-arrow-color": c.edge,
        "curve-style": "bezier",
        opacity: 0.75,
      },
    },
    { selector: "edge.directed", style: { "target-arrow-shape": "triangle", "arrow-scale": 0.9 } },
    { selector: ".faded", style: { opacity: 0.12 } },
    { selector: "node.match", style: { "border-width": 4, "border-color": c.accent, "z-index": 20 } },
    {
      selector: "node.picked",
      style: { "border-width": 5, "border-color": c.accent, "z-index": 30, "font-weight": "bold" },
    },
    {
      selector: "edge.picked, edge.path",
      style: { "line-color": c.accent, "target-arrow-color": c.accent, opacity: 1, "z-index": 25, width: 5 },
    },
    { selector: "node.path", style: { "border-width": 4, "border-color": c.accent, opacity: 1, "z-index": 24 } },
  ];
}

export function NetworkCanvas({
  nodes,
  edges,
  directed,
  selectedNodeId = null,
  selectedEdgeId = null,
  matchIds = [],
  highlightedPath = null,
  onSelectNode,
  onSelectEdge,
  height = 560,
  compact = false,
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const cyRef = useRef<Core | null>(null);
  const handlers = useRef({ onSelectNode, onSelectEdge });
  const theme = useTheme();
  const { t } = useI18n();

  useEffect(() => {
    handlers.current = { onSelectNode, onSelectEdge };
  });

  // Create the instance once.
  useEffect(() => {
    if (!containerRef.current) return;
    const cy = cytoscape({
      container: containerRef.current,
      elements: [],
      style: buildStyle(palette()),
      minZoom: 0.1,
      maxZoom: 4,
    });
    cy.on("tap", "node", (e) => handlers.current.onSelectNode?.(e.target.id()));
    cy.on("tap", "edge", (e) => handlers.current.onSelectEdge?.(e.target.id()));
    cy.on("tap", (e) => {
      if (e.target === cy) {
        handlers.current.onSelectNode?.(null);
        handlers.current.onSelectEdge?.(null);
      }
    });
    cyRef.current = cy;
    // Test hook for browser tests. Not present in production builds.
    if (process.env.NODE_ENV !== "production") (containerRef.current as unknown as { __cy?: Core }).__cy = cy;
    return () => {
      cy.destroy();
      cyRef.current = null;
    };
  }, []);

  // Restyle when the theme flips. Colors are read from the CSS tokens.
  useEffect(() => {
    cyRef.current?.style(buildStyle(palette()));
  }, [theme]);

  // Replace the elements and lay them out whenever the data changes.
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;
    const maxTx = Math.max(1, ...nodes.map((n) => n.transaction_count));
    const maxAmount = Math.max(1, ...edges.map((e) => e.amount));
    cy.batch(() => {
      cy.elements().remove();
      cy.add(
        nodes.map((n) => ({
          group: "nodes" as const,
          data: { ...n, size: Math.sqrt(n.transaction_count / maxTx) },
        })),
      );
      const known = new Set(nodes.map((n) => n.id));
      cy.add(
        edges
          .filter((e) => known.has(e.source) && known.has(e.target))
          .map((e) => ({
            group: "edges" as const,
            data: { ...e, weight: Math.sqrt(e.amount / maxAmount) },
            classes: directed ? "directed" : "",
          })),
      );
    });
    if (nodes.length > 0) {
      cy.layout({
        name: "cose",
        animate: false,
        fit: true,
        padding: 30,
        randomize: true,
        nodeRepulsion: () => 45000,
        idealEdgeLength: () => 120,
        nodeOverlap: 20,
        gravity: 0.35,
        numIter: 1500,
      }).run();
    }
  }, [nodes, edges, directed]);

  // Selection, search matches and highlighted candidate path.
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;
    cy.batch(() => {
      cy.elements().removeClass("faded match picked path");
      const matches = new Set(matchIds);
      if (matches.size) cy.nodes().filter((n) => matches.has(n.id())).addClass("match");

      if (highlightedPath) {
        const nodeSet = new Set(highlightedPath.nodeIds);
        const hopKey = (a: string, b: string) => (directed ? `${a}>${b}` : [a, b].sort().join("~"));
        const hopSet = new Set(highlightedPath.hops.map(([a, b]) => hopKey(a, b)));
        const onPath = cy.nodes().filter((n) => nodeSet.has(n.id()));
        const pathEdges = cy.edges().filter((e) => hopSet.has(hopKey(e.data("source"), e.data("target"))));
        cy.elements().not(onPath).not(pathEdges).addClass("faded");
        onPath.addClass("path");
        pathEdges.addClass("path");
        return;
      }

      if (selectedEdgeId) {
        const edge = cy.getElementById(selectedEdgeId);
        if (edge.nonempty()) {
          const keep = edge.connectedNodes().union(edge);
          cy.elements().not(keep).addClass("faded");
          edge.addClass("picked");
          edge.connectedNodes().addClass("picked");
        }
      } else if (selectedNodeId) {
        const node = cy.getElementById(selectedNodeId);
        if (node.nonempty()) {
          const keep = node.closedNeighborhood();
          cy.elements().not(keep).addClass("faded");
          node.addClass("picked");
        }
      }
    });
  }, [selectedNodeId, selectedEdgeId, matchIds, highlightedPath, directed, nodes, edges]);

  // Center on the first search match.
  const firstMatch = matchIds[0];
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy || !firstMatch) return;
    const node = cy.getElementById(firstMatch);
    if (node.nonempty()) cy.animate({ center: { eles: node }, zoom: Math.max(cy.zoom(), 1.1) }, { duration: 250 });
  }, [firstMatch]);

  const zoomBy = (factor: number) => {
    const cy = cyRef.current;
    if (!cy) return;
    cy.zoom({ level: cy.zoom() * factor, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } });
  };

  const fitView = () => {
    cyRef.current?.fit(undefined, 30);
  };

  return (
    <div className="momo-canvas-grid relative overflow-hidden rounded-xl border border-line" style={{ height }}>
      <div
        ref={containerRef}
        className="h-full w-full"
        role="img"
        aria-label={t.networkCanvas.ariaLabel}
      />
      {nodes.length === 0 && (
        <p className="pointer-events-none absolute inset-0 grid place-items-center text-sm text-ink-3">
          {t.networkCanvas.empty}
        </p>
      )}
      {!compact && (
        <div className="absolute right-2.5 top-2.5 flex flex-col gap-1.5">
          <ControlButton label={t.networkCanvas.zoomIn} onClick={() => zoomBy(1.3)}><ZoomIn size={15} aria-hidden="true" /></ControlButton>
          <ControlButton label={t.networkCanvas.zoomOut} onClick={() => zoomBy(1 / 1.3)}><ZoomOut size={15} aria-hidden="true" /></ControlButton>
          <ControlButton label={t.networkCanvas.fitView} onClick={fitView}><Maximize2 size={15} aria-hidden="true" /></ControlButton>
        </div>
      )}
    </div>
  );
}

function ControlButton({ label, onClick, children }: { label: string; onClick: () => void; children: ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={label}
      className="grid h-8 w-8 place-items-center rounded-lg border border-line-strong bg-surface/90 text-ink-2 shadow-xs backdrop-blur-xs transition-all duration-150 hover:scale-105 hover:border-accent/40 hover:text-accent active:scale-95"
    >
      {children}
    </button>
  );
}

export function NetworkLegend({ directed }: { directed: boolean }) {
  const { t } = useI18n();
  const items = [
    { shape: "rotate-45 rounded-[2px]", color: "bg-high", label: t.networkCanvas.legendHigh },
    { shape: "rounded-[4px]", color: "bg-medium", label: t.networkCanvas.legendMed },
    { shape: "rounded-full", color: "bg-low", label: t.networkCanvas.legendLow },
  ];
  return (
    <ul className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-ink-2" aria-label={t.common.legend}>
      {items.map((i) => (
        <li key={i.label} className="flex items-center gap-1.5">
          <span className={`inline-block h-3 w-3 ${i.shape} ${i.color}`} aria-hidden="true" />
          {i.label}
        </li>
      ))}
      <li>{t.networkCanvas.legendSize}</li>
      <li>{t.networkCanvas.legendWidth}</li>
      <li>{directed ? t.networkCanvas.legendDirected : t.networkCanvas.legendUndirected}</li>
    </ul>
  );
}
