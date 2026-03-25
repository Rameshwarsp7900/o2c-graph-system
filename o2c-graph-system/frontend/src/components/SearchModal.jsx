import { useState, useEffect, useRef } from 'react'
import axios from 'axios'

const TYPE_COLORS = {
  Customer: '#B44FFF', SalesOrder: '#4F9EFF', SalesOrderItem: '#7EC8FF',
  Product: '#FFB347', Delivery: '#3DFFC0', BillingDocument: '#FF5E7A', JournalEntry: '#C87CFF', Payment: '#FCD34D'
}

export default function SearchModal({ isOpen, onClose, onSelect, apiUrl }) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState([])
  const [loading, setLoading] = useState(false)
  const [selectedIndex, setSelectedIndex] = useState(0)
  const inputRef = useRef(null)

  useEffect(() => {
    if (isOpen) {
      setTimeout(() => inputRef.current?.focus(), 50)
      setQuery('')
      setResults([])
      setSelectedIndex(0)
    }
  }, [isOpen])

  useEffect(() => {
    const search = async () => {
      if (!query.trim()) {
        setResults([])
        return
      }
      setLoading(true)
      try {
        const res = await axios.get(`${apiUrl}/api/graph/search?q=${encodeURIComponent(query)}`)
        setResults(res.data)
        setSelectedIndex(0)
      } catch (e) {
        console.error("Search failed", e)
      } finally {
        setLoading(false)
      }
    }

    const t = setTimeout(search, 250)
    return () => clearTimeout(t)
  }, [query, apiUrl])

  useEffect(() => {
    const handleKeyDown = (e) => {
      if (!isOpen) return
      if (e.key === 'Escape') onClose()
      else if (e.key === 'ArrowDown') {
        e.preventDefault()
        setSelectedIndex(i => Math.min(i + 1, results.length - 1))
      }
      else if (e.key === 'ArrowUp') {
        e.preventDefault()
        setSelectedIndex(i => Math.max(i - 1, 0))
      }
      else if (e.key === 'Enter') {
        e.preventDefault()
        if (results[selectedIndex]) {
          const r = results[selectedIndex]
          onSelect(r.node_id, r.type, r.entity_id)
        }
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, results, selectedIndex, onClose, onSelect])

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-[15vh]"
         style={{ background: 'rgba(0,0,10,0.6)', backdropFilter: 'blur(4px)' }}
         onClick={onClose}>
      
      <div className="w-full max-w-2xl rounded-2xl overflow-hidden flex flex-col transition-all"
           style={{
             background: 'rgba(15,15,35,0.95)',
             border: '1px solid rgba(140,100,255,0.3)',
             boxShadow: '0 20px 60px rgba(0,0,0,0.6), 0 0 40px rgba(100,60,255,0.15)',
           }}
           onClick={e => e.stopPropagation()}>
        
        {/* Input area */}
        <div className="flex items-center px-4 py-3" style={{ borderBottom: '1px solid rgba(140,100,255,0.15)' }}>
          <span className="text-xl mr-3" style={{ color: 'rgba(148,163,184,0.6)' }}>⌕</span>
          <input
            ref={inputRef}
            type="text"
            className="flex-1 bg-transparent text-lg text-white placeholder-slate-500 outline-none"
            placeholder="Search for orders, customers, documents..."
            value={query}
            onChange={e => setQuery(e.target.value)}
          />
          {loading && (
            <div className="w-4 h-4 rounded-full border-2 border-slate-500 border-t-purple-500 animate-spin" />
          )}
          <span className="text-xs ml-3 px-2 py-1 rounded bg-slate-800 text-slate-400">ESC</span>
        </div>

        {/* Results */}
        {results.length > 0 ? (
          <div className="max-h-80 overflow-y-auto scrollbar-thin p-2">
            {results.map((r, i) => {
              const isActive = i === selectedIndex
              const color = TYPE_COLORS[r.type] || '#888'
              return (
                <div
                  key={r.node_id}
                  className={`flex items-center gap-3 px-3 py-2.5 rounded-xl cursor-pointer transition-colors`}
                  style={{
                    background: isActive ? 'rgba(140,100,255,0.15)' : 'transparent',
                    borderLeft: `3px solid ${isActive ? color : 'transparent'}`
                  }}
                  onMouseEnter={() => setSelectedIndex(i)}
                  onClick={() => onSelect(r.node_id, r.type, r.entity_id)}
                >
                  <div className="w-2.5 h-2.5 rounded-sm" style={{ backgroundColor: color }} />
                  <div className="flex-1 overflow-hidden">
                    <p className="text-sm font-semibold text-white truncate">{r.label}</p>
                    <p className="text-xs truncate" style={{ color: 'rgba(148,163,184,0.7)' }}>{r.node_id}</p>
                  </div>
                  <div className="px-2 py-0.5 rounded-full text-[10px] font-bold tracking-wider uppercase"
                       style={{ background: `${color}22`, color: color, border: `1px solid ${color}44` }}>
                    {r.type}
                  </div>
                </div>
              )
            })}
          </div>
        ) : query.trim() && !loading ? (
          <div className="p-8 text-center text-sm" style={{ color: 'rgba(148,163,184,0.6)' }}>
            No results found for "{query}"
          </div>
        ) : !query.trim() ? (
          <div className="px-4 py-8 flex flex-col items-center justify-center text-center opacity-60">
             <div className="flex gap-4 mb-4">
                <span className="text-xs px-2 py-1 border border-slate-700 rounded bg-slate-800 text-slate-400 font-mono">SO:10001</span>
                <span className="text-xs px-2 py-1 border border-slate-700 rounded bg-slate-800 text-slate-400 font-mono">Delivery</span>
                <span className="text-xs px-2 py-1 border border-slate-700 rounded bg-slate-800 text-slate-400 font-mono">Apple</span>
             </div>
             <p className="text-xs text-slate-400">Search by entity ID, customer name, material description...</p>
          </div>
        ) : null}

        {/* Footer */}
        <div className="px-4 py-2 text-[10px] flex justify-between" style={{ background: 'rgba(0,0,0,0.2)', color: 'rgba(148,163,184,0.5)', borderTop: '1px solid rgba(140,100,255,0.1)' }}>
          <span><kbd className="font-mono">↑↓</kbd> to navigate</span>
          <span><kbd className="font-mono">↵</kbd> to select</span>
        </div>
      </div>
    </div>
  )
}
