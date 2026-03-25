const TYPE_COLORS = {
  Customer: '#6366F1',
  SalesOrder: '#3B82F6',
  Material: '#F59E0B',
  Delivery: '#10B981',
  BillingDocument: '#EF4444',
  JournalEntry: '#8B5CF6',
}

export default function StatsBar({ stats }) {
  if (!stats) return null
  const { type_counts = {}, node_count, edge_count } = stats

  return (
    <div className="flex items-center gap-4">
      <div className="flex items-center gap-1.5 text-xs text-gray-500">
        <span className="text-gray-300 font-medium">{node_count?.toLocaleString()}</span> nodes
        <span className="mx-1 text-gray-700">·</span>
        <span className="text-gray-300 font-medium">{edge_count?.toLocaleString()}</span> edges
      </div>
      <div className="flex items-center gap-2">
        {Object.entries(TYPE_COLORS).map(([type, color]) => {
          const count = type_counts[type] || 0
          if (!count) return null
          return (
            <div key={type} className="flex items-center gap-1" title={`${type}: ${count}`}>
              <div className="w-2 h-2 rounded-full" style={{ backgroundColor: color }} />
              <span className="text-xs text-gray-500">{count}</span>
            </div>
          )
        })}
      </div>
    </div>
  )
}
