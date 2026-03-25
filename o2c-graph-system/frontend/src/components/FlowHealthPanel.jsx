import { useState, useEffect } from 'react'
import axios from 'axios'

export default function FlowHealthPanel({ onHighlightNodes, apiUrl }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [isOpen, setIsOpen] = useState(false) // Collapsible sidebar

  useEffect(() => {
    const fetchHealth = async () => {
      try {
        setLoading(true)
        const res = await axios.get(`${apiUrl}/api/analytics/flow-health`)
        setData(res.data)
      } catch (err) {
        setError('Failed to load flow health data')
      } finally {
        setLoading(false)
      }
    }
    fetchHealth()
  }, [apiUrl])

  if (!isOpen) {
    return (
      <div className="absolute top-24 left-16 z-20">
        <button onClick={() => setIsOpen(true)}
                className="px-3 py-2 rounded-xl text-xs font-semibold flex items-center gap-2 transition-colors"
                style={{ background: 'rgba(10,10,35,0.92)', border: '1px solid rgba(140,100,255,0.35)', color: '#A78BFA', backdropFilter: 'blur(12px)', boxShadow: '0 0 12px rgba(140,100,255,0.15)' }}>
          <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
          O2C Flow Health
        </button>
      </div>
    )
  }

  return (
    <div className="absolute top-24 left-16 z-20 w-80 rounded-2xl flex flex-col overflow-hidden transition-all duration-300"
         style={{ background: 'rgba(6,6,22,0.95)', border: '1px solid rgba(140,100,255,0.2)', backdropFilter: 'blur(16px)', boxShadow: '0 0 40px rgba(0,0,0,0.5), 0 0 20px rgba(100,60,255,0.1)' }}>
      
      {/* Header */}
      <div className="px-4 py-3 flex justify-between items-center" style={{ borderBottom: '1px solid rgba(140,100,255,0.15)' }}>
        <div className="flex items-center gap-2">
          <div className="w-6 h-6 rounded-lg flex items-center justify-center font-bold text-white text-xs"
               style={{ background: 'linear-gradient(135deg, #10B981, #059669)' }}>✦</div>
          <span className="text-sm font-semibold text-white tracking-wide">Flow Health</span>
        </div>
        <button onClick={() => setIsOpen(false)} style={{ color: 'rgba(255,255,255,0.5)' }} className="hover:text-white transition-colors">✕</button>
      </div>

      <div className="p-4 flex flex-col gap-4">
        {loading ? (
          <div className="flex flex-col items-center justify-center py-8">
             <div className="w-6 h-6 border-2 border-emerald-400 border-t-transparent rounded-full animate-spin mb-2" />
             <span className="text-xs text-slate-400">Analyzing O2C graphs...</span>
          </div>
        ) : error ? (
          <div className="text-xs text-red-400 py-4 text-center">{error}</div>
        ) : data ? (
          <>
            <div className="text-center pb-2" style={{ borderBottom: '1px dashed rgba(255,255,255,0.1)' }}>
               <span className="text-3xl font-light text-white">{data.total_sales_orders}</span>
               <p className="text-[10px] text-slate-400 uppercase tracking-widest mt-1">Total Sales Orders</p>
            </div>

            <div className="flex flex-col gap-2.5">
              {data.metrics.map(m => (
                <div key={m.label} 
                     className="group p-2.5 rounded-xl cursor-pointer transition-all border border-transparent"
                     style={{ background: 'rgba(255,255,255,0.03)' }}
                     onMouseEnter={e => {
                        e.currentTarget.style.background = 'rgba(255,255,255,0.08)';
                        e.currentTarget.style.borderColor = `${m.color}55`;
                     }}
                     onMouseLeave={e => {
                        e.currentTarget.style.background = 'rgba(255,255,255,0.03)';
                        e.currentTarget.style.borderColor = 'transparent';
                     }}
                     onClick={() => onHighlightNodes(m.nodes)}>
                  
                  <div className="flex justify-between items-start mb-1">
                    <span className="text-xs font-medium text-slate-200">{m.label}</span>
                    <span className="text-xs font-bold" style={{ color: m.color }}>{m.count}</span>
                  </div>
                  
                  <div className="flex justify-between items-center text-[10px] text-slate-500 mb-2">
                    <span>{m.description}</span>
                    <span>{m.percentage}%</span>
                  </div>
                  
                  {/* Mini Progress Bar */}
                  <div className="w-full h-1.5 rounded-full overflow-hidden" style={{ background: 'rgba(255,255,255,0.05)' }}>
                    <div className="h-full rounded-full transition-all duration-1000" style={{ width: `${m.percentage}%`, background: m.color }} />
                  </div>
                </div>
              ))}
            </div>
            <p className="text-[9px] text-center text-slate-500 italic mt-1">Click a metric to highlight nodes</p>
          </>
        ) : null}
      </div>
    </div>
  )
}
