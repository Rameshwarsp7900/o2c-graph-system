const TYPE_META = {
  Customer:        { icon: '◎', color: '#B44FFF', glow: 'rgba(180,79,255,0.3)' },
  SalesOrder:      { icon: '▣', color: '#4F9EFF', glow: 'rgba(79,158,255,0.3)' },
  SalesOrderItem:  { icon: '◇', color: '#7EC8FF', glow: 'rgba(126,200,255,0.2)' },
  Material:        { icon: '◆', color: '#FFB347', glow: 'rgba(255,179,71,0.3)' },
  Delivery:        { icon: '▶', color: '#3DFFC0', glow: 'rgba(61,255,192,0.3)' },
  BillingDocument: { icon: '▩', color: '#FF5E7A', glow: 'rgba(255,94,122,0.3)' },
  JournalEntry:    { icon: '⬡', color: '#C87CFF', glow: 'rgba(200,124,255,0.3)' },
}
const SKIP = new Set(['color','shape','size','label','type','id'])

export default function NodeDetailsPanel({ details, onClose, onExpand, onTrace }) {
  if (!details) return null
  const meta = TYPE_META[details.type] || { icon: '●', color: '#888', glow: 'rgba(136,136,136,0.2)' }
  const props = details.properties || {}
  const fmt = v => (v == null || v === '') ? '—' : (typeof v === 'number' ? v.toLocaleString('en-IN') : String(v))

  return (
    <div
      className="absolute top-4 right-4 w-80 rounded-2xl overflow-hidden"
      style={{
        background: 'rgba(8,8,28,0.96)',
        border: `1px solid ${meta.color}44`,
        boxShadow: `0 0 40px ${meta.glow}, 0 20px 60px rgba(0,0,0,0.5)`,
        backdropFilter: 'blur(16px)',
        zIndex: 20,
      }}
    >
      {/* Header */}
      <div className="px-4 py-3 flex items-center justify-between"
           style={{
             background: `linear-gradient(135deg, ${meta.color}18, transparent)`,
             borderBottom: `1px solid ${meta.color}25`,
           }}>
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl flex items-center justify-center text-lg font-bold"
               style={{
                 background: `${meta.color}22`,
                 border: `1px solid ${meta.color}55`,
                 color: meta.color,
                 boxShadow: `0 0 12px ${meta.glow}`,
               }}>
            {meta.icon}
          </div>
          <div>
            <p className="text-xs font-semibold tracking-widest uppercase"
               style={{ color: meta.color }}>
              {details.type}
            </p>
            <p className="text-sm font-semibold text-white truncate max-w-[180px]">
              {details.label}
            </p>
          </div>
        </div>
        <button onClick={onClose}
                className="w-7 h-7 rounded-lg flex items-center justify-center text-xl leading-none transition-all"
                style={{ color: 'rgba(148,163,184,0.5)' }}
                onMouseEnter={e => e.currentTarget.style.color = '#fff'}
                onMouseLeave={e => e.currentTarget.style.color = 'rgba(148,163,184,0.5)'}>
          ×
        </button>
      </div>

      {/* Properties */}
      <div className="overflow-y-auto max-h-60 scrollbar-thin px-4 py-3 space-y-0">
        {Object.entries(props)
          .filter(([k]) => !SKIP.has(k))
          .map(([k, v]) => (
            <div key={k} className="flex justify-between py-1.5"
                 style={{ borderBottom: '1px solid rgba(100,80,200,0.1)' }}>
              <span className="text-xs capitalize shrink-0 mr-2"
                    style={{ color: 'rgba(148,163,184,0.5)' }}>
                {k.replace(/_/g, ' ')}
              </span>
              <span className="text-xs font-mono text-right truncate max-w-[160px]"
                    title={fmt(v)}
                    style={{ color: 'rgba(203,213,225,0.85)' }}>
                {fmt(v)}
              </span>
            </div>
          ))}
      </div>

      {/* Connections */}
      {details.connections?.length > 0 && (
        <div style={{ borderTop: '1px solid rgba(100,80,200,0.15)' }}>
          <div className="px-4 py-2">
            <p className="text-xs tracking-widest uppercase mb-2"
               style={{ color: 'rgba(148,163,184,0.4)' }}>
              Connections ({details.connection_count})
            </p>
            <div className="space-y-1.5 max-h-32 overflow-y-auto scrollbar-thin">
              {details.connections.map((c, i) => {
                const cm = TYPE_META[c.type] || { color: '#888' }
                return (
                  <div key={i} className="flex items-center gap-2.5 py-0.5">
                    <div className="w-2 h-2 rounded-full shrink-0"
                         style={{ backgroundColor: cm.color, boxShadow: `0 0 4px ${cm.color}` }} />
                    <div className="flex-1 min-w-0">
                      <p className="text-xs truncate text-white">{c.label}</p>
                      <p className="text-xs" style={{ color: 'rgba(100,116,139,0.7)' }}>
                        {c.direction === 'in' ? '← ' : '→ '}{c.rel}
                      </p>
                    </div>
                  </div>
                )
              })}
            </div>
          </div>
        </div>
      )}

      {/* Actions */}
      <div className="px-4 py-3 flex gap-2"
           style={{ borderTop: '1px solid rgba(100,80,200,0.15)' }}>
        <button
          onClick={onExpand}
          className="flex-1 py-2 rounded-xl text-xs font-semibold transition-all"
          style={{
            background: `${meta.color}18`,
            border: `1px solid ${meta.color}40`,
            color: meta.color,
          }}
          onMouseEnter={e => e.currentTarget.style.background = `${meta.color}30`}
          onMouseLeave={e => e.currentTarget.style.background = `${meta.color}18`}
        >
          ⊕ Expand
        </button>
        {onTrace && (
          <button
            onClick={onTrace}
            className="flex-1 py-2 rounded-xl text-xs font-semibold transition-all"
            style={{
              background: `rgba(52,211,153,0.1)`,
              border: `1px solid rgba(52,211,153,0.3)`,
              color: '#34D399',
            }}
            onMouseEnter={e => e.currentTarget.style.background = `rgba(52,211,153,0.2)`}
            onMouseLeave={e => e.currentTarget.style.background = `rgba(52,211,153,0.1)`}
          >
            〰 Trace
          </button>
        )}
        <button
          onClick={onClose}
          className="px-4 py-2 rounded-xl text-xs font-medium transition-all"
          style={{
            background: 'rgba(100,80,200,0.1)',
            border: '1px solid rgba(100,80,200,0.2)',
            color: 'rgba(148,163,184,0.7)',
          }}
          onMouseEnter={e => e.currentTarget.style.background = 'rgba(100,80,200,0.2)'}
          onMouseLeave={e => e.currentTarget.style.background = 'rgba(100,80,200,0.1)'}
        >
          Close
        </button>
      </div>
    </div>
  )
}
