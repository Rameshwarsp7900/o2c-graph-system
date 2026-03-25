import { useEffect, useRef, useCallback, useState } from 'react'
import cytoscape from 'cytoscape'
import fcose from 'cytoscape-fcose'

// Register the fCoSE layout — it has proper node overlap removal
cytoscape.use(fcose)

// ── Visual config per node type ───────────────────────────────────────────────
const TYPE_STYLE = {
  Customer:        { color: '#B44FFF', size: 52, shape: 'ellipse',    glow: '#B44FFF' },
  SalesOrder:      { color: '#4F9EFF', size: 36, shape: 'round-rectangle', glow: '#4F9EFF' },
  SalesOrderItem:  { color: '#7EC8FF', size: 20, shape: 'ellipse',    glow: '#7EC8FF' },
  Product:         { color: '#FFB347', size: 30, shape: 'diamond',    glow: '#FFB347' },
  Delivery:        { color: '#3DFFC0', size: 36, shape: 'round-rectangle', glow: '#3DFFC0' },
  BillingDocument: { color: '#FF5E7A', size: 36, shape: 'hexagon',    glow: '#FF5E7A' },
  JournalEntry:    { color: '#C87CFF', size: 30, shape: 'ellipse',    glow: '#C87CFF' },
  Payment:         { color: '#FCD34D', size: 28, shape: 'ellipse',    glow: '#FCD34D' },
}

function makeCyStyle() {
  return [
    {
      selector: 'node',
      style: {
        'width': 'data(size)', 'height': 'data(size)',
        'shape': 'data(shape)',
        'background-color': 'data(color)',
        'background-opacity': 0.85,
        'border-width': 2,
        'border-color': 'data(color)',
        'border-opacity': 0.9,
        'label': 'data(label)',
        'color': '#E2E8F0',
        'font-size': '9px',
        'font-family': '"Inter", system-ui, sans-serif',
        'font-weight': '500',
        'text-valign': 'bottom',
        'text-halign': 'center',
        'text-margin-y': 6,
        'text-wrap': 'ellipsis',
        'text-max-width': '80px',
        'text-background-color': 'rgba(4,4,18,0.85)',
        'text-background-opacity': 0.85,
        'text-background-padding': '3px',
        'text-background-shape': 'roundrectangle',
        'overlay-opacity': 0,
        'shadow-blur': 25,
        'shadow-color': 'data(color)',
        'shadow-opacity': 0.7,
        'shadow-offset-x': 0, 'shadow-offset-y': 0,
        'z-index': 10,
        'transition-property': 'opacity, border-width, shadow-blur, background-opacity, width, height',
        'transition-duration': '300ms',
        'transition-timing-function': 'ease-in-out-sine',
      }
    },
    // Customer nodes = bigger, brighter
    { selector: 'node[type="Customer"]',
      style: {
        'border-width': 3,
        'shadow-blur': 40,
        'shadow-opacity': 1.0,
        'font-size': '10px',
        'font-weight': '700',
      }
    },
    { selector: 'node[type="SalesOrderItem"]',
      style: { 'font-size': '7px', 'shadow-blur': 12, 'shadow-opacity': 0.4 }
    },

    // Interaction states
    { selector: 'node:selected',
      style: {
        'border-width': 4, 'border-color': '#FFFFFF',
        'shadow-blur': 50, 'shadow-opacity': 1.0,
        'background-opacity': 1,
      }
    },
    { selector: 'node.hl-chat',
      style: {
        'border-width': 5, 'border-color': '#FFD700',
        'shadow-blur': 60, 'shadow-color': '#FFD700', 'shadow-opacity': 1.0,
        'z-index': 300,
        'background-opacity': 1,
      }
    },
    { selector: 'node.hl-hover',
      style: {
        'border-width': 3, 'border-color': '#fff',
        'shadow-blur': 35, 'shadow-opacity': 0.95, 'z-index': 200,
        'background-opacity': 1,
      }
    },
    { selector: 'node.dim',
      style: { 'opacity': 0.08, 'z-index': 1 }
    },
    // Pulse animation class (toggled by JS interval)
    { selector: 'node.pulse-up',
      style: {
        'shadow-blur': 40,
        'shadow-opacity': 0.9,
        'border-width': 3,
      }
    },

    // ── Edges ────────────────────────────────────────────────────────────────
    { selector: 'edge',
      style: {
        'width': 1.2,
        'line-color': 'data(color)',
        'line-opacity': 0.4,
        'target-arrow-color': 'data(color)',
        'target-arrow-shape': 'triangle',
        'arrow-scale': 0.7,
        'curve-style': 'bezier',
        'z-index': 5,
        'shadow-blur': 12,
        'shadow-color': 'data(color)',
        'shadow-opacity': 0.3,
        'transition-property': 'line-opacity, width, shadow-opacity',
        'transition-duration': '250ms',
      }
    },
    { selector: 'edge.hl-hover',
      style: { 'line-opacity': 0.95, 'width': 2.5, 'z-index': 60, 'shadow-opacity': 0.8 }
    },
    { selector: 'edge.hl-chat',
      style: {
        'line-opacity': 1, 'width': 3, 'line-color': '#FFD700',
        'target-arrow-color': '#FFD700', 'z-index': 120,
        'shadow-color': '#FFD700', 'shadow-opacity': 1.0,
      }
    },
    { selector: 'edge.dim', style: { 'opacity': 0.03, 'z-index': 1 } },
    
    // ── Flow Tracing ────────────────────────────────────────────────────────
    { selector: 'edge.trace-active',
      style: {
        'line-color': '#34D399', // Emerald
        'width': 5,
        'line-opacity': 1,
        'shadow-blur': 25,
        'shadow-color': '#34D399',
        'shadow-opacity': 1.0,
        'target-arrow-color': '#34D399',
        'z-index': 999,
        'transition-property': 'line-color, width, line-opacity, shadow-blur',
        'transition-duration': '300ms'
      }
    },
    { selector: 'node.trace-active',
      style: {
        'border-color': '#34D399',
        'border-width': 5,
        'shadow-blur': 40,
        'shadow-color': '#34D399',
        'shadow-opacity': 1.0,
        'background-opacity': 1,
        'transition-property': 'border-color, border-width, shadow-blur',
        'transition-duration': '300ms'
      }
    }
  ]
}

// ── fCoSE Layout: proper non-overlapping force-directed ───────────────────────
const LAYOUT = {
  name: 'fcose',
  animate: true,
  animationDuration: 1800,
  animationEasing: 'ease-out-cubic',
  quality: 'default',
  // Node separation — the key to non-overlapping
  nodeSeparation: 120,
  nodeRepulsion: () => 450000,
  idealEdgeLength: () => 200,
  edgeElasticity: () => 0.45,
  gravity: 0.15,
  gravityRange: 3.8,
  numIter: 2500,
  fit: true,
  padding: 80,
  randomize: true,
  sampleSize: 25,
  nodeDimensionsIncludeLabels: true,
  uniformNodeDimensions: false,
  packComponents: true,
  componentSpacing: 150,
  tile: true,
  tilingPaddingVertical: 20,
  tilingPaddingHorizontal: 20,
}

// ── Expand layout (partial re-run) ────────────────────────────────────────────
const EXPAND_LAYOUT = {
  ...LAYOUT,
  fit: false,
  animate: true,
  animationDuration: 900,
  numIter: 1200,
  randomize: false,
}

export default function GraphViewer({ graphData, highlightedNodes, onNodeClick, onNodeExpand, selectedNode, traceFlowEdges }) {
  const containerRef = useRef(null)
  const canvasRef    = useRef(null)
  const cyRef        = useRef(null)
  const rafRef       = useRef(null)
  const pulseRef     = useRef(null)
  const [counts, setCounts] = useState({ nodes: 0, edges: 0, zoom: 1 })

  // ── 3D Particle Wave Canvas ─────────────────────────────────────────────────
  useEffect(() => {
    const cv = canvasRef.current; if (!cv) return
    const ctx = cv.getContext('2d')
    let W = cv.width = cv.offsetWidth
    let H = cv.height = cv.offsetHeight

    const PARTICLE_COUNT = 350
    const MAX_DIST = 160
    const Z_START = 50
    const Z_END = 1600
    
    const particles = []
    for (let i = 0; i < PARTICLE_COUNT; i++) {
        particles.push({
            x: (Math.random() - 0.5) * 3500,
            z: Math.random() * (Z_END - Z_START) + Z_START,
            vz: Math.random() * 0.5 + 0.2,
            colorType: Math.random(),
            isHighlight: Math.random() > 0.95,
            offset: Math.random() * Math.PI * 2
        })
    }

    let t = 0
    let mouseX = W / 2
    let mouseY = H / 2

    const onMouseMove = (e) => {
      const rect = cv.getBoundingClientRect()
      mouseX = e.clientX - rect.left
      mouseY = e.clientY - rect.top
    }
    cv.addEventListener('mousemove', onMouseMove)

    const draw = () => {
      ctx.clearRect(0, 0, W, H)
      
      const bg = ctx.createRadialGradient(W/2, H/2 - 100, 0, W/2, H/2, Math.max(W, H) * 0.9)
      bg.addColorStop(0, '#101B30')
      bg.addColorStop(0.5, '#0A1121') 
      bg.addColorStop(1, '#040712')
      ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H)

      t += 0.008

      const projected = []
      for (let i = 0; i < particles.length; i++) {
        let p = particles[i]
        p.z -= p.vz
        if (p.z < Z_START) {
            p.z = Z_END
            p.x = (Math.random() - 0.5) * 3500
        }
        
        const waveX = p.x * 0.0015
        const waveZ = p.z * 0.0015
        let yWave = Math.sin(waveX + t) * 300 + 
                    Math.cos(waveX * 1.5 - t * 0.7) * 150 + 
                    Math.sin(waveZ + t * 0.5) * 200 +
                    Math.sin(waveX * 3 + waveZ * 3 + p.offset) * 30
        
        let actualY = 250 + yWave
        const fov = 500
        const scale = fov / p.z
        const camX = (mouseX - W/2) * 0.3
        const camY = (mouseY - H/2) * 0.3
        const px = ((p.x - camX) * scale) + W / 2
        const py = ((actualY - camY) * scale) + H / 2 + 150 

        projected.push({ ...p, px, py, scale, actualY })
      }

      for (let i = 0; i < projected.length; i++) {
        const p1 = projected[i]
        if (p1.px < -200 || p1.px > W + 200 || p1.py < -200 || p1.py > H + 200) continue;

        for (let j = i + 1; j < projected.length; j++) {
            const p2 = projected[j]
            const dx = p1.x - p2.x
            const dy = p1.actualY - p2.actualY
            const dz = p1.z - p2.z
            const dist3d = Math.sqrt(dx*dx + dy*dy + dz*dz)

            if (dist3d < MAX_DIST) {
                let alpha = (1 - dist3d / MAX_DIST) * p1.scale * 1.2
                if (alpha > 0.6) alpha = 0.6
                if (alpha < 0) alpha = 0
                const isRed = p1.colorType < 0.08 || p2.colorType < 0.08
                ctx.beginPath()
                ctx.moveTo(p1.px, p1.py)
                ctx.lineTo(p2.px, p2.py)
                if (isRed) {
                    ctx.strokeStyle = `rgba(255, 80, 80, ${alpha * 1.5})`
                } else {
                    ctx.strokeStyle = `rgba(130, 200, 255, ${alpha})`
                }
                ctx.lineWidth = Math.max(0.5, p1.scale * 1.2)
                ctx.stroke()
            }
        }
        
        let a = p1.scale * 1.5
        if (a > 1) a = 1
        ctx.beginPath()
        const nodeRad = p1.isHighlight ? p1.scale * 3.5 : p1.scale * 2
        if (nodeRad > 0.2) {
            ctx.arc(p1.px, p1.py, nodeRad, 0, Math.PI * 2)
            if (p1.colorType < 0.08) {
                ctx.fillStyle = `rgba(255, 60, 60, ${a})`
                if (p1.isHighlight) {
                    ctx.shadowBlur = 15; ctx.shadowColor = '#FF3C3C'
                } else { ctx.shadowBlur = 0 }
            } else if (p1.colorType > 0.85) {
                ctx.fillStyle = `rgba(255, 255, 255, ${a})`
                ctx.shadowBlur = 10; ctx.shadowColor = '#FFFFFF'
            } else {
                ctx.fillStyle = `rgba(150, 220, 255, ${a * 0.6})`
                ctx.shadowBlur = 0
            }
            ctx.fill()
            ctx.shadowBlur = 0
        }
      }
      rafRef.current = requestAnimationFrame(draw)
    }
    draw()
    
    const onResize = () => { W = cv.width = cv.offsetWidth; H = cv.height = cv.offsetHeight }
    window.addEventListener('resize', onResize)
    return () => { 
        cancelAnimationFrame(rafRef.current)
        window.removeEventListener('resize', onResize)
        cv.removeEventListener('mousemove', onMouseMove)
    }
  }, [])

  // ── Init Cytoscape ────────────────────────────────────────────────────────
  useEffect(() => {
    if (!containerRef.current) return

    const cy = cytoscape({
      container: containerRef.current,
      elements: [],
      style: makeCyStyle(),
      layout: { name: 'preset' },
      userZoomingEnabled: true,
      userPanningEnabled: true,
      boxSelectionEnabled: false,
      wheelSensitivity: 0.12,
      minZoom: 0.05,
      maxZoom: 5,
      pixelRatio: 'auto',
    })

    // ── Events ─────────────────────────────────────────────────────────────
    cy.on('tap', 'node', e => {
      const d = e.target.data()
      onNodeClick(d.id, d.type, d.entity_id)
    })
    cy.on('dblclick', 'node', e => onNodeExpand(e.target.data('id')))
    cy.on('tap', e => {
      if (e.target === cy) cy.elements().removeClass('hl-hover hl-chat dim')
    })
    cy.on('mouseover', 'node', e => {
      const n = e.target
      const hood = n.closedNeighborhood()
      cy.elements().not(hood).addClass('dim')
      hood.edges().addClass('hl-hover')
      hood.nodes().not(n).addClass('hl-hover')
      containerRef.current.style.cursor = 'pointer'
    })
    cy.on('mouseout', 'node', () => {
      cy.elements().removeClass('hl-hover dim')
      containerRef.current.style.cursor = 'default'
    })
    cy.on('zoom pan', () => {
      setCounts(c => ({ ...c, zoom: Math.round(cy.zoom() * 100) / 100 }))
    })

    // ── Subtle breathing pulse animation ─────────────────────────────────
    let pulsePhase = 0
    pulseRef.current = setInterval(() => {
      if (!cy || cy.destroyed()) return
      pulsePhase++
      const nodes = cy.nodes()
      if (!nodes.length) return
      // Toggle pulse class on ~20% of nodes each tick for a wave effect
      nodes.forEach((n, i) => {
        const offset = (i * 7 + pulsePhase) % 20
        if (offset < 5) {
          n.addClass('pulse-up')
        } else {
          n.removeClass('pulse-up')
        }
      })
    }, 800)

    cyRef.current = cy
    return () => {
      clearInterval(pulseRef.current)
      cy.destroy()
      cyRef.current = null
    }
  }, []) // eslint-disable-line

  // ── Load graph data ───────────────────────────────────────────────────────
  useEffect(() => {
    const cy = cyRef.current; if (!cy) return
    const existingIds = new Set(cy.elements().map(el => el.id()))
    const toAdd = [
      ...graphData.nodes.filter(n => !existingIds.has(n.data.id)),
      ...graphData.edges.filter(e => !existingIds.has(e.data.id)),
    ]
    if (toAdd.length === 0) return

    cy.add(toAdd)

    const isFirstLoad = existingIds.size === 0
    const layout = cy.layout(isFirstLoad ? LAYOUT : EXPAND_LAYOUT)
    
    // After layout finishes, do a gentle fit
    layout.on('layoutstop', () => {
      setCounts({ nodes: cy.nodes().length, edges: cy.edges().length, zoom: Math.round(cy.zoom() * 100) / 100 })
      if (isFirstLoad) {
        cy.animate({ fit: { padding: 80 }, duration: 600, easing: 'ease-out-cubic' })
      }
    })
    layout.run()
  }, [graphData])

  // ── Chat highlighting ─────────────────────────────────────────────────────
  useEffect(() => {
    const cy = cyRef.current; if (!cy) return
    cy.elements().removeClass('hl-chat dim')
    if (!highlightedNodes.length) return
    const targets = cy.nodes().filter(n => highlightedNodes.includes(n.id()))
    if (!targets.length) return
    const hood = targets.closedNeighborhood()
    cy.elements().not(hood).addClass('dim')
    targets.addClass('hl-chat')
    hood.edges().addClass('hl-chat')
    cy.animate({ fit: { eles: targets, padding: 120 }, duration: 700, easing: 'ease-in-out-cubic' })
  }, [highlightedNodes])

  // ── Selected node focus ───────────────────────────────────────────────────
  useEffect(() => {
    const cy = cyRef.current; if (!cy || !selectedNode) return
    cy.nodes().unselect()
    const n = cy.getElementById(selectedNode)
    if (n.length) {
      n.select()
      cy.animate({ center: { eles: n }, zoom: Math.max(cy.zoom(), 1.8), duration: 400 })
    }
  }, [selectedNode])

  // ── Flow Tracing Animation ────────────────────────────────────────────────
  useEffect(() => {
    const cy = cyRef.current; if (!cy) return
    cy.elements().removeClass('trace-active')
    
    if (!traceFlowEdges || traceFlowEdges.length === 0) return

    cy.elements().addClass('dim')
    
    let i = 0;
    let traceTimeout;
    
    const animateNext = () => {
      if (!cy || cy.destroyed() || i >= traceFlowEdges.length) return
      
      const edgeId = traceFlowEdges[i]
      const edge = cy.getElementById(edgeId)
      
      if (edge.length) {
        edge.removeClass('dim').addClass('trace-active')
        edge.source().removeClass('dim').addClass('trace-active')
        edge.target().removeClass('dim').addClass('trace-active')
        
        // Pan to edge
        cy.animate({ center: { eles: edge }, duration: 500, easing: 'ease-in-out-cubic' })
      }
      
      i++
      traceTimeout = setTimeout(animateNext, 800)
    }
    
    // Start animation step-by-step
    animateNext()

    return () => {
      clearTimeout(traceTimeout)
      if (cy && !cy.destroyed()) {
        cy.elements().removeClass('trace-active dim')
      }
    }
  }, [traceFlowEdges])

  const fitAll   = useCallback(() => cyRef.current?.animate({ fit: { padding: 80 }, duration: 500, easing: 'ease-out-cubic' }), [])
  const zIn      = useCallback(() => { const cy = cyRef.current; if (cy) cy.animate({ zoom: cy.zoom()*1.4, duration: 250, easing: 'ease-out-cubic' }) }, [])
  const zOut     = useCallback(() => { const cy = cyRef.current; if (cy) cy.animate({ zoom: cy.zoom()*0.7, duration: 250, easing: 'ease-out-cubic' }) }, [])
  const reLayout = useCallback(() => cyRef.current?.layout(LAYOUT).run(), [])

  return (
    <div className="relative w-full h-full overflow-hidden" style={{ background: '#040412' }}>

      {/* 3D Particle Wave Background */}
      <canvas ref={canvasRef} className="absolute inset-0 w-full h-full" style={{ zIndex: 0 }} />

      {/* Graph layer */}
      <div ref={containerRef} className="absolute inset-0 w-full h-full"
           style={{ zIndex: 1, background: 'transparent' }} />

      {/* ── Top-left controls ────────────────────────────────────────── */}
      <div className="absolute top-4 left-4 flex flex-col gap-1.5" style={{ zIndex: 20 }}>
        {[
          { ic: '⊡', tip: 'Fit All',    fn: fitAll,   key: 'fit' },
          { ic: '+', tip: 'Zoom In',    fn: zIn,      key: 'zin' },
          { ic: '−', tip: 'Zoom Out',   fn: zOut,     key: 'zout' },
          { ic: '⟳', tip: 'Re-Layout',  fn: reLayout, key: 'rl' },
        ].map(b => (
          <button key={b.key} onClick={b.fn} title={b.tip}
                  className="w-9 h-9 rounded-xl text-sm font-bold flex items-center justify-center"
                  style={{
                    background: 'rgba(10,10,35,0.92)',
                    border: '1px solid rgba(140,100,255,0.35)',
                    color: '#A78BFA', backdropFilter: 'blur(12px)',
                    boxShadow: '0 0 12px rgba(140,100,255,0.15)',
                    transition: 'all 0.2s ease',
                  }}
                  onMouseEnter={e => { e.currentTarget.style.background='rgba(100,60,220,0.55)'; e.currentTarget.style.boxShadow='0 0 22px rgba(140,100,255,0.55)'; e.currentTarget.style.transform='scale(1.1)' }}
                  onMouseLeave={e => { e.currentTarget.style.background='rgba(10,10,35,0.92)'; e.currentTarget.style.boxShadow='0 0 12px rgba(140,100,255,0.15)'; e.currentTarget.style.transform='scale(1)' }}>
            {b.ic}
          </button>
        ))}
      </div>

      {/* ── Legend ───────────────────────────────────────────────────── */}
      <div className="absolute bottom-4 left-4 rounded-2xl p-3" style={{ zIndex: 20,
            background:'rgba(6,6,22,0.92)', border:'1px solid rgba(140,100,255,0.2)',
            backdropFilter:'blur(16px)', boxShadow:'0 0 30px rgba(100,60,255,0.08)' }}>
        <p className="text-xs font-semibold mb-2 tracking-widest uppercase"
           style={{ color:'rgba(167,139,250,0.7)', fontSize:'9px' }}>Entity Types</p>
        <div className="grid grid-cols-2 gap-x-4 gap-y-1.5">
          {Object.entries(TYPE_STYLE).map(([t, s]) => (
            <div key={t} className="flex items-center gap-1.5">
              <div className="w-2.5 h-2.5 rounded-sm shrink-0"
                   style={{ backgroundColor: s.color, boxShadow: `0 0 6px ${s.color}99`,
                            borderRadius: t==='Material' ? '0' : t==='Customer'||t==='JournalEntry' ? '50%' : '2px' }} />
              <span className="text-xs" style={{ color:'rgba(203,213,225,0.65)', fontSize:'10px' }}>
                {t.replace('Document','Doc').replace('SalesOrderItem','SO Item').replace('SalesOrder','SO')}
              </span>
            </div>
          ))}
        </div>
        <p className="mt-2 pt-1.5 text-xs italic"
           style={{ color:'rgba(100,116,139,0.45)', fontSize:'9px',
                    borderTop:'1px solid rgba(140,100,255,0.12)' }}>
          Double-click to expand · Hover to trace
        </p>
      </div>

      {/* ── Stats bar (bottom-right) ──────────────────────────────────── */}
      <div className="absolute bottom-4 right-4 flex gap-4 rounded-xl px-4 py-2" style={{ zIndex: 20,
            background:'rgba(6,6,22,0.92)', border:'1px solid rgba(140,100,255,0.2)',
            backdropFilter:'blur(16px)' }}>
        {[
          { label:'NODES', val: counts.nodes, color:'#A78BFA' },
          { label:'EDGES', val: counts.edges, color:'#67E8F9' },
          { label:'ZOOM',  val: `${Math.round(counts.zoom*100)}%`, color:'#86EFAC' },
        ].map(s => (
          <div key={s.label} className="text-center">
            <p className="font-bold tabular-nums" style={{ color:s.color, fontSize:'12px' }}>{s.val}</p>
            <p style={{ color:'rgba(148,163,184,0.4)', fontSize:'9px', letterSpacing:'0.08em' }}>{s.label}</p>
          </div>
        ))}
      </div>
    </div>
  )
}
