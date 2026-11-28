import { useEffect, useRef, useState } from 'react'
import { Background, MarkerType, Position, ReactFlow, type Edge, type Node } from '@xyflow/react'
import '@xyflow/react/dist/style.css'

const edges: Edge[] = [
  { id: 'design-generator', source: 'design', target: 'generator' },
  { id: 'generator-output', source: 'generator', target: 'output' },
].map(edge => ({ ...edge, type: 'straight', markerEnd: { type: MarkerType.ArrowClosed } }))

export default function Workflow({ preset, generator, writer }: { preset: string; generator: string; writer: string }) {
  const container = useRef<HTMLDivElement>(null)
  const [vertical, setVertical] = useState(false)
  useEffect(() => {
    if (!container.current) return
    const observer = new ResizeObserver(([entry]) => setVertical(entry.contentRect.width < 420))
    observer.observe(container.current)
    return () => observer.disconnect()
  }, [])

  const nodes: Node[] = [
    { id: 'design', title: 'Design', value: preset || 'Custom' },
    { id: 'generator', title: 'Generator', value: generator },
    { id: 'output', title: 'Dataset format', value: writer },
  ].map(({ id, title, value }, i) => ({
    id,
    position: vertical ? { x: 0, y: i * 77 } : { x: i * 205, y: 0 },
    type: i === 0 ? 'input' : i === 2 ? 'output' : 'default',
    sourcePosition: vertical ? Position.Bottom : Position.Right,
    targetPosition: vertical ? Position.Top : Position.Left,
    data: { label: <><small>{title}</small><strong>{value}</strong></> },
  }))
  return <div ref={container} className="studio-graph" data-vertical={vertical} role="img" aria-label={`Design ${preset || 'Custom'} runs through ${generator} and writes ${writer}.`}>
    <ReactFlow key={vertical ? 'vertical' : 'horizontal'} nodes={nodes} edges={edges} fitView fitViewOptions={{ padding: 0.12, maxZoom: 1.2 }}
      nodesDraggable={false} nodesConnectable={false} nodesFocusable={false} edgesFocusable={false}
      elementsSelectable={false} panOnDrag={false} zoomOnScroll={false} zoomOnPinch={false} zoomOnDoubleClick={false}
      preventScrolling={false}>
      <Background gap={14} size={1} color="#c7c4bc" />
    </ReactFlow>
  </div>
}
