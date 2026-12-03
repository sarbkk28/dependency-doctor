import { graphlib, layout } from '@dagrejs/dagre'
import { Background, Controls, MarkerType, Position, ReactFlow, type Edge, type Node } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { useMemo } from 'react'
import { ROOT, type Report } from '../types'

const W = 170
const H = 46

type Tone = 'root' | 'conflict' | 'vulnerable' | 'direct' | 'transitive'

// Inline colours: React Flow's default node CSS would override utility classes.
const TONE: Record<Tone, { background: string; color: string; borderColor: string }> = {
  root: { background: '#1c1917', color: '#ffffff', borderColor: '#1c1917' },
  conflict: { background: '#fef2f2', color: '#7f1d1d', borderColor: '#ef4444' },
  vulnerable: { background: '#fffbeb', color: '#78350f', borderColor: '#f59e0b' },
  direct: { background: '#ffffff', color: '#1c1917', borderColor: '#292524' },
  transitive: { background: '#ffffff', color: '#57534e', borderColor: '#d6d3d1' },
}

const shorten = (spec: string) => (spec.length > 18 ? spec.slice(0, 17) + '…' : spec)

/** Lay the graph out left-to-right with dagre, then hand it to React Flow. */
function buildLayout(report: Report): { nodes: Node[]; edges: Edge[] } {
  const conflicted = new Set(report.conflicts.map((c) => c.package))
  const vulnerable = new Set(report.vulnerabilities.map((v) => v.package))
  const versions = new Map(report.graph.nodes.map((n) => [n.name, n]))

  const g = new graphlib.Graph()
  g.setGraph({ rankdir: 'LR', nodesep: 14, ranksep: 70 })
  g.setDefaultEdgeLabel(() => ({}))
  g.setNode(ROOT, { width: W, height: H })
  report.graph.nodes.forEach((n) => g.setNode(n.name, { width: W, height: H }))
  report.graph.edges.forEach((e) => g.setEdge(e.parent, e.child))
  layout(g)

  const nodes: Node[] = g.nodes().map((id) => {
    const { x, y } = g.node(id)
    const info = versions.get(id)
    const tone: Tone =
      id === ROOT ? 'root'
      : conflicted.has(id) ? 'conflict'
      : vulnerable.has(id) ? 'vulnerable'
      : info?.direct ? 'direct'
      : 'transitive'
    return {
      id,
      position: { x: x - W / 2, y: y - H / 2 },
      sourcePosition: Position.Right,
      targetPosition: Position.Left,
      data: {
        label: (
          <div className="leading-tight">
            <div className="truncate font-medium">{id === ROOT ? 'your project' : id}</div>
            {info && <div className="font-mono text-[11px] opacity-70">{info.version}</div>}
          </div>
        ),
      },
      style: {
        ...TONE[tone],
        width: W,
        borderWidth: 1.5,
        borderStyle: 'solid',
        borderRadius: 6,
        padding: '4px 8px',
        fontSize: 12,
        textAlign: 'left',
        boxShadow: 'none',
      },
    }
  })

  const edges: Edge[] = report.graph.edges.map((e, i) => {
    const bad = conflicted.has(e.child)
    return {
      id: `e${i}`,
      source: e.parent,
      target: e.child,
      label: e.specifier ? shorten(e.specifier) : undefined,
      labelStyle: { fontSize: 10, fontFamily: 'ui-monospace, monospace', fill: bad ? '#b91c1c' : '#78716c' },
      labelBgStyle: { fill: '#fafaf9' },
      style: { stroke: bad ? '#ef4444' : '#d6d3d1', strokeWidth: bad ? 1.5 : 1 },
      markerEnd: { type: MarkerType.ArrowClosed, color: bad ? '#ef4444' : '#a8a29e' },
    }
  })
  return { nodes, edges }
}

export default function DependencyGraph({ report }: { report: Report }) {
  const { nodes, edges } = useMemo(() => buildLayout(report), [report])
  return (
    <div className="h-[560px] rounded-lg border border-stone-200 bg-stone-50">
      <ReactFlow nodes={nodes} edges={edges} fitView minZoom={0.2} nodesConnectable={false} proOptions={{ hideAttribution: true }}>
        <Background gap={20} color="#e7e5e4" />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  )
}

export function GraphLegend() {
  const items: [Tone, string][] = [
    ['conflict', 'version conflict'],
    ['vulnerable', 'known vulnerability'],
    ['direct', 'declared by you'],
    ['transitive', 'pulled in indirectly'],
  ]
  return (
    <div className="flex flex-wrap gap-4 text-xs text-stone-600">
      {items.map(([tone, text]) => (
        <span key={tone} className="flex items-center gap-1.5">
          <span className="inline-block h-3 w-3 rounded-sm border-[1.5px] border-solid" style={TONE[tone]} />
          {text}
        </span>
      ))}
    </div>
  )
}
