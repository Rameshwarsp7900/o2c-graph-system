import { useState, useRef, useEffect, useCallback } from 'react'
import axios from 'axios'

const SUGGESTIONS = [
  'Which products have the most billing documents?',
  'Show sales orders delivered but not billed',
  'Trace full flow of billing document 90504248',
  'Which customers have the highest total order value?',
  'List all cancelled billing documents',
  'How many sales orders have complete delivery status?',
  'Show all payments for customer 310000108',
  'Which products appear in the most sales orders?',
]

const BOT_ICON = (
  <div className="w-7 h-7 rounded-full shrink-0 flex items-center justify-center text-xs font-black"
       style={{ background: 'linear-gradient(135deg,#7C3AED,#4F46E5)', boxShadow: '0 0 12px rgba(124,58,237,0.6)' }}>
    D
  </div>
)
const USER_ICON = (
  <div className="w-7 h-7 rounded-full shrink-0 flex items-center justify-center text-xs font-bold"
       style={{ background: 'rgba(100,80,200,0.3)', border: '1px solid rgba(100,80,200,0.4)' }}>
    U
  </div>
)

export default function ChatInterface({ onHighlight, apiUrl }) {
  const [messages, setMessages] = useState([{
    role: 'assistant',
    content: "Hi! I'm your **O2C Graph Agent**.\n\nI can analyze sales orders, deliveries, billing documents, journal entries, customers, and materials.\n\nAsk me anything about this dataset!",
    sql: null, results: null,
  }])
  const [input, setInput]   = useState('')
  const [loading, setLoading] = useState(false)
  const [showSQL, setShowSQL] = useState({})
  const bottomRef = useRef(null)
  const inputRef  = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const send = useCallback(async (text) => {
    const msg = (text || input).trim()
    if (!msg || loading) return
    setInput('')
    
    // Add user message and a placeholder bot message
    setMessages(prev => [
      ...prev, 
      { role: 'user', content: msg },
      { role: 'assistant', content: '', sql: null, results: null, result_count: null, highlighted_nodes: [] }
    ])
    setLoading(true)

    const history = messages.map(m => ({ role: m.role, content: m.content }))
    const payload = { message: msg, history: history.slice(-6) }

    try {
      // Try streaming first
      const res = await fetch(`${apiUrl}/api/chat/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })

      if (!res.ok) throw new Error('Stream endpoint error')

      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let done = false
      let gotContent = false

      while (!done) {
        const { value, done: readerDone } = await reader.read()
        done = readerDone
        if (value) {
          const chunkString = decoder.decode(value, { stream: true })
          const lines = chunkString.split('\n')
          
          for (let line of lines) {
            if (line.startsWith('data: ')) {
              const dataStr = line.slice(6).trim()
              if (!dataStr) continue
              try {
                const data = JSON.parse(dataStr)
                if (data.type === 'metadata') {
                  setMessages(prev => {
                    const newMsgs = [...prev]
                    newMsgs[newMsgs.length - 1] = {
                      ...newMsgs[newMsgs.length - 1],
                      sql: data.sql,
                      results: data.results,
                      result_count: data.result_count,
                      is_domain_relevant: data.is_domain_relevant,
                      highlighted_nodes: data.highlighted_nodes || []
                    }
                    return newMsgs
                  })
                  if (data.highlighted_nodes?.length > 0) onHighlight(data.highlighted_nodes)
                  gotContent = true
                } else if (data.type === 'token') {
                  setMessages(prev => {
                    const newMsgs = [...prev]
                    newMsgs[newMsgs.length - 1].content += data.content
                    return newMsgs
                  })
                  gotContent = true
                }
              } catch (e) {
                // ignore parse errors on individual chunks
              }
            }
          }
        }
      }

      // If streaming returned nothing useful, fall back
      if (!gotContent) throw new Error('Empty stream')

    } catch (streamErr) {
      // ── Fallback to non-streaming endpoint ──
      try {
        const res = await axios.post(`${apiUrl}/api/chat`, payload)
        const d = res.data
        setMessages(prev => {
          const newMsgs = [...prev]
          newMsgs[newMsgs.length - 1] = {
            role: 'assistant',
            content: d.answer,
            sql: d.sql,
            results: d.results,
            result_count: d.result_count,
            is_domain_relevant: d.is_domain_relevant,
            highlighted_nodes: d.highlighted_nodes || [],
          }
          return newMsgs
        })
        if (d.highlighted_nodes?.length > 0) onHighlight(d.highlighted_nodes)
      } catch {
        setMessages(prev => {
          const newMsgs = [...prev]
          newMsgs[newMsgs.length - 1].content = 'Connection error. Please make sure the backend is running.'
          return newMsgs
        })
      }
    } finally {
      setLoading(false)
      setTimeout(() => inputRef.current?.focus(), 80)
    }
  }, [input, loading, messages, onHighlight, apiUrl])

  return (
    <div className="flex flex-col h-full">

      {/* Header */}
      <div className="px-4 py-3 shrink-0"
           style={{ borderBottom: '1px solid rgba(100,80,200,0.2)' }}>
        <p className="text-xs tracking-widest uppercase mb-2"
           style={{ color: 'rgba(148,163,184,0.4)' }}>
          Chat with Graph
        </p>
        <div className="flex items-center gap-2.5">
          {BOT_ICON}
          <div>
            <p className="text-sm font-semibold text-white">Dodge AI</p>
            <p className="text-xs" style={{ color: 'rgba(148,163,184,0.5)' }}>Graph Agent · O2C</p>
          </div>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4 scrollbar-thin">
        {messages.map((msg, idx) => (
          <div key={idx} className={`flex gap-2 ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}>
            {msg.role === 'assistant' ? BOT_ICON : USER_ICON}
            <div className={`flex-1 max-w-[84%] flex flex-col gap-1 ${msg.role === 'user' ? 'items-end' : ''}`}>
              <div className="rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed"
                   style={msg.role === 'user' ? {
                     background: 'linear-gradient(135deg,rgba(79,70,229,0.7),rgba(124,58,237,0.7))',
                     border: '1px solid rgba(124,58,237,0.4)',
                     borderRadius: '18px 18px 4px 18px',
                     color: '#E2E8F0',
                   } : {
                     background: 'rgba(15,15,40,0.8)',
                     border: '1px solid rgba(100,80,200,0.2)',
                     borderRadius: '18px 18px 18px 4px',
                     color: '#CBD5E1',
                     boxShadow: '0 0 20px rgba(100,80,200,0.05)',
                   }}>
                <MsgContent text={msg.content} />
              </div>

              {/* SQL disclosure */}
              {msg.sql && (
                <div className="w-full">
                  <button
                    onClick={() => setShowSQL(p => ({ ...p, [idx]: !p[idx] }))}
                    className="text-xs flex items-center gap-1 mt-0.5 transition-colors"
                    style={{ color: showSQL[idx] ? '#A78BFA' : 'rgba(167,139,250,0.55)' }}
                  >
                    <span>{showSQL[idx] ? '▾' : '▸'}</span>
                    {showSQL[idx] ? 'Hide' : 'View'} SQL
                    {msg.result_count != null && (
                      <span className="ml-1" style={{ color: 'rgba(100,116,139,0.7)' }}>
                        · {msg.result_count} rows
                      </span>
                    )}
                  </button>
                  {showSQL[idx] && (
                    <div className="mt-1.5 rounded-xl overflow-hidden"
                         style={{ border: '1px solid rgba(100,80,200,0.25)', background: 'rgba(5,5,20,0.9)' }}>
                      <div className="px-3 py-1.5 flex items-center gap-2"
                           style={{ borderBottom: '1px solid rgba(100,80,200,0.15)', background: 'rgba(100,80,200,0.1)' }}>
                        <div className="w-1.5 h-1.5 rounded-full bg-purple-400" />
                        <span className="text-xs font-mono" style={{ color: '#A78BFA' }}>SQL</span>
                      </div>
                      <pre className="px-3 py-2 text-xs font-mono overflow-x-auto whitespace-pre-wrap"
                           style={{ color: '#4ADE80' }}>
                        {msg.sql}
                      </pre>
                      {msg.results?.length > 0 && <ResultsTable results={msg.results} />}
                    </div>
                  )}
                </div>
              )}

              {/* Highlight badge */}
              {msg.highlighted_nodes?.length > 0 && (
                <div className="flex items-center gap-1.5 mt-0.5">
                  <div className="w-1.5 h-1.5 rounded-full animate-pulse" style={{ backgroundColor: '#FFD700' }} />
                  <span className="text-xs" style={{ color: 'rgba(255,215,0,0.6)' }}>
                    {msg.highlighted_nodes.length} nodes lit in graph
                  </span>
                </div>
              )}
            </div>
          </div>
        ))}

        {/* Typing indicator */}
        {loading && (
          <div className="flex gap-2">
            {BOT_ICON}
            <div className="rounded-2xl px-4 py-3 rounded-tl-sm"
                 style={{ background: 'rgba(15,15,40,0.8)', border: '1px solid rgba(100,80,200,0.2)' }}>
              <div className="flex gap-1.5 items-center">
                {[0, 1, 2].map(i => (
                  <div key={i}
                       className="w-1.5 h-1.5 rounded-full animate-bounce"
                       style={{ backgroundColor: '#7C3AED', animationDelay: `${i * 140}ms` }} />
                ))}
              </div>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Quick suggestions */}
      <div className="px-4 py-2 shrink-0"
           style={{ borderTop: '1px solid rgba(100,80,200,0.15)' }}>
        <p className="text-xs mb-1.5 tracking-wider"
           style={{ color: 'rgba(100,116,139,0.6)' }}>
          QUICK QUERIES
        </p>
        <div className="flex flex-wrap gap-1.5">
          {SUGGESTIONS.slice(0, 3).map(s => (
            <button
              key={s}
              onClick={() => send(s)}
              disabled={loading}
              title={s}
              className="text-xs px-2.5 py-1 rounded-lg truncate max-w-[185px] transition-all disabled:opacity-30"
              style={{
                background: 'rgba(100,80,200,0.12)',
                border: '1px solid rgba(100,80,200,0.2)',
                color: 'rgba(167,139,250,0.8)',
              }}
              onMouseEnter={e => {
                e.currentTarget.style.background = 'rgba(100,80,200,0.25)'
                e.currentTarget.style.color = '#A78BFA'
              }}
              onMouseLeave={e => {
                e.currentTarget.style.background = 'rgba(100,80,200,0.12)'
                e.currentTarget.style.color = 'rgba(167,139,250,0.8)'
              }}
            >
              {s.length > 26 ? s.slice(0, 26) + '…' : s}
            </button>
          ))}
        </div>
      </div>

      {/* Input */}
      <div className="p-4 shrink-0" style={{ borderTop: '1px solid rgba(100,80,200,0.2)' }}>
        <div className="flex items-end gap-2 rounded-xl px-3 py-2 transition-all"
             style={{
               background: 'rgba(15,15,45,0.8)',
               border: '1px solid rgba(100,80,200,0.3)',
               boxShadow: '0 0 20px rgba(100,80,200,0.06)',
             }}
             onFocus={e => e.currentTarget.style.border = '1px solid rgba(124,58,237,0.6)'}
             onBlur={e => e.currentTarget.style.border = '1px solid rgba(100,80,200,0.3)'}
        >
          <textarea
            ref={inputRef}
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() } }}
            placeholder="Ask about orders, deliveries, billing…"
            disabled={loading}
            rows={1}
            className="flex-1 bg-transparent text-sm resize-none outline-none max-h-28 overflow-y-auto disabled:opacity-40"
            style={{ color: '#E2E8F0', minHeight: '20px', lineHeight: '1.4',
                     '::placeholder': { color: 'rgba(100,116,139,0.5)' } }}
            onInput={e => {
              e.target.style.height = 'auto'
              e.target.style.height = Math.min(e.target.scrollHeight, 112) + 'px'
            }}
          />
          <button
            onClick={() => send()}
            disabled={loading || !input.trim()}
            className="shrink-0 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all disabled:opacity-30 disabled:cursor-not-allowed"
            style={{
              background: 'linear-gradient(135deg,#7C3AED,#4F46E5)',
              color: '#fff',
              boxShadow: '0 0 12px rgba(124,58,237,0.4)',
            }}
          >
            Send
          </button>
        </div>
        <div className="flex items-center gap-1.5 mt-2">
          <div className={`w-1.5 h-1.5 rounded-full ${loading ? 'bg-yellow-400 animate-pulse' : 'bg-emerald-400'}`}
               style={{ boxShadow: loading ? '0 0 6px #FBBF24' : '0 0 6px #34D399' }} />
          <span className="text-xs" style={{ color: 'rgba(100,116,139,0.6)' }}>
            {loading ? 'Thinking…' : 'Dodge AI is ready'}
          </span>
        </div>
      </div>
    </div>
  )
}

// ── Inline markdown-ish renderer ────────────────────────────────────────────
function MsgContent({ text }) {
  return (
    <div className="space-y-1">
      {text.split('\n').map((line, i) => {
        const parts = line.split(/\*\*(.*?)\*\*/g)
        return (
          <p key={i} className={line === '' ? 'h-1' : ''}>
            {parts.map((p, j) => j % 2 === 1 ? <strong key={j} style={{ color: '#C4B5FD' }}>{p}</strong> : p)}
          </p>
        )
      })}
    </div>
  )
}

// ── Results table ────────────────────────────────────────────────────────────
function ResultsTable({ results }) {
  if (!results?.length) return null
  const cols = Object.keys(results[0])
  return (
    <div className="overflow-x-auto max-h-44 scrollbar-thin"
         style={{ borderTop: '1px solid rgba(100,80,200,0.15)' }}>
      <table className="w-full text-xs">
        <thead>
          <tr style={{ background: 'rgba(100,80,200,0.08)' }}>
            {cols.map(c => (
              <th key={c} className="px-2 py-1.5 text-left font-medium whitespace-nowrap"
                  style={{ color: 'rgba(167,139,250,0.7)' }}>{c}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {results.slice(0, 15).map((row, i) => (
            <tr key={i} style={{ borderTop: '1px solid rgba(100,80,200,0.08)' }}>
              {cols.map(c => (
                <td key={c} className="px-2 py-1 font-mono whitespace-nowrap max-w-[120px] truncate"
                    title={String(row[c] ?? '')}
                    style={{ color: 'rgba(148,163,184,0.8)' }}>
                  {row[c] ?? '—'}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {results.length > 15 && (
        <p className="px-3 py-1.5 text-xs" style={{ color: 'rgba(100,116,139,0.5)', borderTop: '1px solid rgba(100,80,200,0.1)' }}>
          Showing 15 of {results.length} rows
        </p>
      )}
    </div>
  )
}
