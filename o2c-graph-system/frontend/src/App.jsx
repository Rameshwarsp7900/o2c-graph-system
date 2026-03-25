import { useState, useEffect, useCallback } from 'react'
import GraphViewer from './components/GraphViewer'
import ChatInterface from './components/ChatInterface'
import NodeDetailsPanel from './components/NodeDetailsPanel'
import FlowHealthPanel from './components/FlowHealthPanel'
import SearchModal from './components/SearchModal'
import axios from 'axios'

const API = import.meta.env.VITE_API_URL || ''

// Entity type colors matching the graph
const TYPE_COLORS = {
  Customer: '#B44FFF', SalesOrder: '#4F9EFF', SalesOrderItem: '#7EC8FF',
  Material: '#FFB347', Delivery: '#3DFFC0', BillingDocument: '#FF5E7A', JournalEntry: '#C87CFF',
}

export default function App() {
  const [graphData, setGraphData]   = useState({ nodes: [], edges: [] })
  const [stats, setStats]           = useState(null)
  const [loading, setLoading]       = useState(true)
  const [error, setError]           = useState(null)
  const [selectedNode, setSelectedNode]   = useState(null)
  const [nodeDetails, setNodeDetails]     = useState(null)
  const [highlightedNodes, setHighlightedNodes] = useState([])
  const [expandedNodes, setExpandedNodes] = useState(new Set())
  const [chatOpen, setChatOpen]     = useState(true)
  const [tracePath, setTracePath]   = useState([])
  const [searchOpen, setSearchOpen] = useState(false)

  // ── Keyboard shortcuts ────────────────────────────────────────────────────
  useEffect(() => {
    const handleKeyDown = (e) => {
      // Cmd+K or Ctrl+K
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault()
        setSearchOpen(true)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [])

  // ── Load initial graph ────────────────────────────────────────────────────
  useEffect(() => {
    const load = async () => {
      try {
        setLoading(true)
        const [gRes, sRes] = await Promise.all([
          axios.get(`${API}/api/graph?limit=300`),
          axios.get(`${API}/api/stats`),
        ])
        setGraphData(gRes.data)
        setStats(sRes.data)
      } catch (e) {
        setError('Cannot connect to backend. Make sure the server is running on :8000')
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  const handleNodeClick = useCallback(async (nodeId, nodeType, entityId) => {
    setSelectedNode({ nodeId, nodeType, entityId })
    try {
      const res = await axios.get(`${API}/api/graph/node/${nodeType}/${entityId}`)
      setNodeDetails(res.data)
    } catch (e) { console.error(e) }
  }, [])

  const handleExpandNode = useCallback(async (nodeId) => {
    if (expandedNodes.has(nodeId)) return
    try {
      const res = await axios.post(`${API}/api/graph/expand`, { node_id: nodeId })
      const { nodes: newNodes, edges: newEdges } = res.data
      setGraphData(prev => {
        const existingNodeIds = new Set(prev.nodes.map(n => n.data.id))
        const existingEdgeIds = new Set(prev.edges.map(e => e.data.id))
        return {
          nodes: [...prev.nodes, ...newNodes.filter(n => !existingNodeIds.has(n.data.id))],
          edges: [...prev.edges, ...newEdges.filter(e => !existingEdgeIds.has(e.data.id))],
        }
      })
      setExpandedNodes(prev => new Set([...prev, nodeId]))
    } catch (e) { console.error(e) }
  }, [expandedNodes])

  const handleHighlight = useCallback((nodeIds) => {
    setHighlightedNodes(nodeIds)
    setTracePath([]) // clear trace
    setTimeout(() => setHighlightedNodes([]), 10000)
  }, [])

  const handleTraceFlow = useCallback(async (nodeId) => {
    if (!nodeId) return
    try {
      setTracePath([]) // reset previous
      const res = await axios.post(`${API}/api/graph/trace`, { node_id: nodeId })
      
      const { trace_nodes, trace_edges } = res.data
      if (trace_nodes?.length > 0) {
        // Expand the traced nodes if not in graph
        const expandRes = await axios.post(`${API}/api/graph/expand`, { node_id: nodeId })
        const { nodes: newNodes, edges: newEdges } = expandRes.data
        setGraphData(prev => {
          const existingNodeIds = new Set(prev.nodes.map(n => n.data.id))
          const existingEdgeIds = new Set(prev.edges.map(e => e.data.id))
          return {
            nodes: [...prev.nodes, ...newNodes.filter(n => !existingNodeIds.has(n.data.id))],
            edges: [...prev.edges, ...newEdges.filter(e => !existingEdgeIds.has(e.data.id))],
          }
        })
      }
      
      // small delay to let graph update
      setTimeout(() => setTracePath(trace_edges || []), 300)
    } catch (e) { console.error(e) }
  }, [])

  // ── Error screen ──────────────────────────────────────────────────────────
  if (error) return (
    <div className="flex items-center justify-center h-screen" style={{ background: '#040412' }}>
      <div className="text-center p-8 rounded-2xl max-w-md"
           style={{ background: 'rgba(20,10,50,0.9)', border: '1px solid rgba(255,60,100,0.3)',
                    boxShadow: '0 0 40px rgba(255,60,100,0.1)' }}>
        <div className="text-5xl mb-4">⚠</div>
        <h2 className="text-white text-xl font-semibold mb-2">Connection Error</h2>
        <p className="text-sm mb-4" style={{ color: '#94A3B8' }}>{error}</p>
        <button onClick={() => window.location.reload()}
                className="px-5 py-2 rounded-xl text-sm font-medium transition-all"
                style={{ background: 'linear-gradient(135deg,#6D28D9,#4F46E5)', color: '#fff' }}>
          Retry
        </button>
      </div>
    </div>
  )

  return (
    <div className="flex flex-col h-screen overflow-hidden" style={{ background: '#040412' }}>

      {/* ══ Header ══════════════════════════════════════════════════════════ */}
      <header className="flex items-center justify-between px-5 py-2.5 shrink-0"
              style={{
                background: 'rgba(8,8,28,0.95)',
                borderBottom: '1px solid rgba(100,80,200,0.2)',
                backdropFilter: 'blur(12px)',
                boxShadow: '0 1px 0 rgba(100,80,200,0.1)',
              }}>
        {/* Logo + breadcrumb */}
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-xl flex items-center justify-center font-black text-sm"
               style={{ background: 'linear-gradient(135deg,#7C3AED,#4F46E5)',
                        boxShadow: '0 0 16px rgba(124,58,237,0.6)' }}>
            D
          </div>
          <div className="flex items-center gap-2 text-sm">
            <span style={{ color: 'rgba(148,163,184,0.6)' }}>Mapping</span>
            <span style={{ color: 'rgba(148,163,184,0.3)' }}>/</span>
            <span className="font-semibold" style={{ color: '#E2E8F0' }}>Order to Cash</span>
          </div>
        </div>

        {/* Stats pill */}
        {stats && (
          <div className="flex items-center gap-5">
            {/* Type counts */}
            <div className="hidden md:flex items-center gap-3">
              {Object.entries(TYPE_COLORS).map(([type, color]) => {
                const count = stats.type_counts?.[type] || 0
                if (!count) return null
                return (
                  <div key={type} className="flex items-center gap-1.5" title={type}>
                    <div className="w-2 h-2 rounded-full" style={{ backgroundColor: color, boxShadow: `0 0 5px ${color}` }} />
                    <span className="text-xs tabular-nums" style={{ color: 'rgba(203,213,225,0.6)' }}>{count}</span>
                  </div>
                )
              })}
            </div>
            {/* Total pill */}
            <div className="flex items-center gap-2 px-3 py-1 rounded-full"
                 style={{ background: 'rgba(100,80,200,0.15)', border: '1px solid rgba(100,80,200,0.25)' }}>
              <div className="w-1.5 h-1.5 rounded-full bg-green-400 animate-pulse" />
              <span className="text-xs" style={{ color: 'rgba(167,139,250,0.9)' }}>
                {stats.node_count?.toLocaleString()} nodes · {stats.edge_count?.toLocaleString()} edges
              </span>
            </div>
          </div>
        )}

        <div className="flex items-center gap-4">
          {/* 3D View Link */}
          <a href="/graph3d.html"
             target="_blank"
             rel="noreferrer"
             className="hidden sm:flex items-center gap-2 px-4 py-1.5 font-semibold text-xs rounded-lg transition-all"
             style={{
               background: 'linear-gradient(135deg, rgba(124,58,237,0.2), rgba(79,70,229,0.2))',
               border: '1px solid rgba(124,58,237,0.5)',
               color: '#e2e8f0',
               boxShadow: '0 0 15px rgba(124,58,237,0.15)',
               textDecoration: 'none'
             }}>
            <span>✨ 3D Cinematic View</span>
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path><polyline points="15 3 21 3 21 9"></polyline><line x1="10" y1="14" x2="21" y2="3"></line></svg>
          </a>

          {/* Global Search shortcut hint */}
          <div className="hidden sm:flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs"
               style={{ background: 'rgba(255,255,255,0.03)', borderColor: 'rgba(148,163,184,0.1)', color: 'rgba(148,163,184,0.6)', cursor: 'pointer' }}
               onClick={() => setSearchOpen(true)}>
            <span>Search</span>
            <kbd className="font-mono px-1.5 py-0.5 rounded bg-slate-800 text-[10px]">⌘K</kbd>
          </div>
        </div>

        {/* Chat toggle */}
        <button
          onClick={() => setChatOpen(v => !v)}
          className="px-3 py-1.5 rounded-xl text-xs font-medium transition-all"
          style={{
            background: chatOpen ? 'rgba(100,80,200,0.3)' : 'rgba(30,30,60,0.6)',
            border: '1px solid rgba(100,80,200,0.3)',
            color: chatOpen ? '#A78BFA' : '#64748B',
          }}
        >
          {chatOpen ? '⊠ Hide Chat' : '⊞ Show Chat'}
        </button>
      </header>

      {/* ══ Body ════════════════════════════════════════════════════════════ */}
      <div className="flex flex-1 overflow-hidden">

        {/* Graph panel */}
        <div className="relative flex-1 overflow-hidden">
          {loading ? (
            <div className="flex flex-col items-center justify-center h-full"
                 style={{ background: '#040412' }}>
              {/* Pulsing ring loader */}
              <div className="relative w-20 h-20 mb-6">
                {[0,1,2].map(i => (
                  <div key={i}
                       className="absolute inset-0 rounded-full border-2 animate-ping"
                       style={{
                         borderColor: ['#7C3AED','#4F9EFF','#3DFFC0'][i],
                         animationDelay: `${i * 200}ms`,
                         animationDuration: '1.4s',
                         opacity: 0.6,
                       }} />
                ))}
                <div className="absolute inset-0 rounded-full flex items-center justify-center"
                     style={{ background: 'rgba(124,58,237,0.2)', border: '2px solid rgba(124,58,237,0.5)' }}>
                  <span className="text-lg">D</span>
                </div>
              </div>
              <p className="text-sm font-medium" style={{ color: '#A78BFA' }}>Building Graph...</p>
              <p className="text-xs mt-1" style={{ color: 'rgba(148,163,184,0.4)' }}>
                Loading O2C entities and relationships
              </p>
            </div>
          ) : (
            <GraphViewer
              graphData={graphData}
              highlightedNodes={highlightedNodes}
              traceFlowEdges={tracePath}
              onNodeClick={handleNodeClick}
              onNodeExpand={handleExpandNode}
              selectedNode={selectedNode?.nodeId}
            />
          )}

          {/* Node details overlay */}
          {nodeDetails && (
            <NodeDetailsPanel
              details={nodeDetails}
              onClose={() => { setNodeDetails(null); setSelectedNode(null); setTracePath([]); }}
              onExpand={() => handleExpandNode(selectedNode?.nodeId)}
              onTrace={() => handleTraceFlow(selectedNode?.nodeId)}
            />
          )}

          {/* Flow Health Analytics Overlay */}
          <FlowHealthPanel 
            onHighlightNodes={handleHighlight}
            apiUrl={API}
          />

          {/* Smart Search Modal */}
          <SearchModal
            isOpen={searchOpen}
            onClose={() => setSearchOpen(false)}
            apiUrl={API}
            onSelect={(nodeId, nodeType, entityId) => {
              setSearchOpen(false)
              handleNodeClick(nodeId, nodeType, entityId)
            }}
          />
        </div>

        {/* Chat panel */}
        {chatOpen && (
          <div className="w-96 shrink-0 flex flex-col"
               style={{
                 borderLeft: '1px solid rgba(100,80,200,0.2)',
                 background: 'rgba(6,6,20,0.98)',
               }}>
            <ChatInterface onHighlight={handleHighlight} apiUrl={API} />
          </div>
        )}
      </div>
    </div>
  )
}
