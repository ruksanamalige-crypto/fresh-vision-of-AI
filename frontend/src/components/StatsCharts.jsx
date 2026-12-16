export default function StatsCharts({ stats, produceBreakdown = [] }) {
  const total = stats?.total_inspections || 0;
  const fresh = stats?.fresh_count || 0;
  const rotten = stats?.rotten_count || 0;

  const freshPct = total > 0 ? (fresh / total) * 100 : 0;
  const radius = 46;
  const circumference = 2 * Math.PI * radius;
  const freshLen = (freshPct / 100) * circumference;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
      {/* Fresh vs Rotten Distribution Donut */}
      <div className="bg-white rounded-2xl border border-emerald-100 p-5 shadow-sm">
        <h3 className="font-bold text-slate-900 mb-1">Freshness Distribution</h3>
        <p className="text-xs text-slate-500 mb-4">
          Ratio of Fresh vs. Rotten inspections stored in SQLite.
        </p>

        <div className="flex flex-col sm:flex-row items-center gap-6">
          <div className="relative w-36 h-36 shrink-0">
            <svg className="w-full h-full -rotate-90" viewBox="0 0 120 120">
              <circle
                cx="60"
                cy="60"
                r={radius}
                fill="transparent"
                stroke={total > 0 ? "#ef4444" : "#e2e8f0"}
                strokeWidth="16"
              />
              {total > 0 && (
                <circle
                  cx="60"
                  cy="60"
                  r={radius}
                  fill="transparent"
                  stroke="#10b981"
                  strokeWidth="16"
                  strokeDasharray={`${freshLen} ${circumference}`}
                  className="transition-all duration-500"
                />
              )}
            </svg>
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <span className="text-xl font-extrabold text-slate-900">{total}</span>
              <span className="text-[11px] text-slate-500">Inspected</span>
            </div>
          </div>

          <div className="flex-1 w-full space-y-3">
            <div className="flex items-center justify-between p-3 rounded-xl bg-emerald-50 border border-emerald-100">
              <div className="flex items-center gap-2.5">
                <span className="w-3 h-3 rounded-full bg-emerald-500" />
                <span className="text-sm font-semibold text-slate-700">Fresh Items</span>
              </div>
              <span className="font-bold text-emerald-700">
                {fresh} ({total > 0 ? `${freshPct.toFixed(1)}%` : "0%"})
              </span>
            </div>
            <div className="flex items-center justify-between p-3 rounded-xl bg-rose-50 border border-rose-100">
              <div className="flex items-center gap-2.5">
                <span className="w-3 h-3 rounded-full bg-rose-500" />
                <span className="text-sm font-semibold text-slate-700">Rotten Items</span>
              </div>
              <span className="font-bold text-rose-700">
                {rotten} ({total > 0 ? `${(100 - freshPct).toFixed(1)}%` : "0%"})
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Produce Category Breakdown */}
      <div className="bg-white rounded-2xl border border-emerald-100 p-5 shadow-sm">
        <h3 className="font-bold text-slate-900 mb-1">Inspected Produce Breakdown</h3>
        <p className="text-xs text-slate-500 mb-4">
          Fresh vs. Rotten counts grouped by detected fruit or vegetable category.
        </p>

        {produceBreakdown.length === 0 ? (
          <div className="h-36 flex items-center justify-center text-sm text-slate-400 border border-dashed border-slate-200 rounded-xl">
            Upload produce images to populate category statistics.
          </div>
        ) : (
          <div className="space-y-3 max-h-48 overflow-y-auto pr-1">
            {produceBreakdown.slice(0, 6).map((item) => {
              const freshShare = item.total > 0 ? (item.fresh_count / item.total) * 100 : 0;
              const rottenShare = item.total > 0 ? (item.rotten_count / item.total) * 100 : 0;
              return (
                <div key={item.produce_type} className="space-y-1">
                  <div className="flex justify-between text-xs font-semibold">
                    <span className="text-slate-700">{item.produce_type}</span>
                    <span className="text-slate-500">
                      {item.fresh_count} Fresh · {item.rotten_count} Rotten
                    </span>
                  </div>
                  <div className="h-2.5 w-full bg-slate-100 rounded-full overflow-hidden flex">
                    <div
                      className="bg-emerald-500 h-full transition-all duration-500"
                      style={{ width: `${freshShare}%` }}
                    />
                    <div
                      className="bg-rose-500 h-full transition-all duration-500"
                      style={{ width: `${rottenShare}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
