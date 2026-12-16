import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Search, FileDown, FileSpreadsheet, Trash2, Eye, FolderOpen } from "lucide-react";
import { clearInspectionHistory, fetchInspections } from "../api";

export default function HistoryPage() {
  const [records, setRecords] = useState([]);
  const [stats, setStats] = useState({ total_inspections: 0, fresh_count: 0, rotten_count: 0 });
  const [query, setQuery] = useState("");
  const [condition, setCondition] = useState("all");
  const [loading, setLoading] = useState(true);
  const [confirmClear, setConfirmClear] = useState(false);

  async function loadRecords(searchVal = query, condVal = condition) {
    setLoading(true);
    try {
      const data = await fetchInspections({ q: searchVal, condition: condVal });
      setRecords(data.records || []);
      if (data.stats) setStats(data.stats);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    const timer = setTimeout(() => {
      loadRecords(query, condition);
    }, 180);
    return () => clearTimeout(timer);
  }, [query, condition]);

  async function handleClearAll() {
    await clearInspectionHistory();
    setConfirmClear(false);
    await loadRecords("", "all");
    setQuery("");
    setCondition("all");
  }

  return (
    <div className="space-y-6 animate-fade-slide-up">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900">Inspection History</h1>
          <p className="text-sm text-slate-500">
            Search, filter, inspect, and download past PDF or CSV food quality reports.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <a
            href="/download/csv"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-forest-800 text-white text-sm font-semibold hover:bg-forest-700"
          >
            <FileSpreadsheet className="w-4 h-4" />
            <span>Export CSV</span>
          </a>
          {stats.total_inspections > 0 && (
            <button
              type="button"
              onClick={() => setConfirmClear(true)}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl border border-rose-200 text-rose-700 text-sm font-semibold hover:bg-rose-50"
            >
              <Trash2 className="w-4 h-4" />
              <span>Clear History</span>
            </button>
          )}
        </div>
      </div>

      {/* Summary Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-white rounded-2xl border border-emerald-100 p-4 shadow-sm">
          <div className="text-xs text-slate-500 font-semibold uppercase">Total Records</div>
          <div className="text-2xl font-extrabold text-slate-900 mt-1">
            {stats.total_inspections}
          </div>
        </div>
        <div className="bg-white rounded-2xl border border-emerald-100 p-4 shadow-sm">
          <div className="text-xs text-slate-500 font-semibold uppercase">Fresh Detections</div>
          <div className="text-2xl font-extrabold text-emerald-600 mt-1">{stats.fresh_count}</div>
        </div>
        <div className="bg-white rounded-2xl border border-emerald-100 p-4 shadow-sm">
          <div className="text-xs text-slate-500 font-semibold uppercase">Rotten Detections</div>
          <div className="text-2xl font-extrabold text-rose-600 mt-1">{stats.rotten_count}</div>
        </div>
      </div>

      {/* Search & Filter Controls */}
      <div className="bg-white rounded-2xl border border-emerald-100 p-5 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search by Inspection ID, food name, or filename..."
              className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
            />
          </div>
          <div className="flex gap-1.5 bg-forest-50 p-1 rounded-xl border border-emerald-100">
            {[
              { id: "all", label: "All" },
              { id: "fresh", label: "Fresh" },
              { id: "rotten", label: "Rotten" },
            ].map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => setCondition(opt.id)}
                className={`px-4 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                  condition === opt.id
                    ? "bg-forest-800 text-white"
                    : "text-slate-600 hover:bg-white"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        {loading ? (
          <div className="py-10 text-center text-sm text-slate-400">Loading history...</div>
        ) : records.length === 0 ? (
          <div className="py-12 text-center space-y-2">
            <FolderOpen className="w-10 h-10 text-slate-300 mx-auto" />
            <div className="font-bold text-slate-700">No matching inspection records</div>
            <p className="text-xs text-slate-500">
              Adjust your search/filter or upload a new produce image from the dashboard.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2.5 pr-4">Preview</th>
                  <th className="py-2.5 pr-4">Inspection ID</th>
                  <th className="py-2.5 pr-4">Filename</th>
                  <th className="py-2.5 pr-4">Food Name</th>
                  <th className="py-2.5 pr-4">Freshness</th>
                  <th className="py-2.5 pr-4">Confidence</th>
                  <th className="py-2.5 pr-4">Date &amp; Time</th>
                  <th className="py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {records.map((r) => (
                  <tr key={r.inspection_id} className="hover:bg-forest-50/50">
                    <td className="py-3 pr-4">
                      <img
                        src={r.original_url}
                        alt={r.produce_type}
                        className="w-11 h-11 rounded-lg object-cover border border-slate-200"
                      />
                    </td>
                    <td className="py-3 pr-4 font-semibold text-xs text-slate-700">
                      {r.inspection_id}
                    </td>
                    <td className="py-3 pr-4 text-xs text-slate-600 max-w-[160px] truncate">
                      {r.original_filename}
                    </td>
                    <td className="py-3 pr-4 font-semibold text-slate-900">{r.produce_type}</td>
                    <td className="py-3 pr-4">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                          r.freshness?.toLowerCase() === "fresh"
                            ? "bg-emerald-100 text-emerald-800"
                            : "bg-rose-100 text-rose-800"
                        }`}
                      >
                        {r.freshness}
                      </span>
                    </td>
                    <td className="py-3 pr-4">{Number(r.confidence).toFixed(2)}%</td>
                    <td className="py-3 pr-4 text-xs text-slate-500">
                      {r.created_at || r.timestamp}
                    </td>
                    <td className="py-3 text-right whitespace-nowrap space-x-2">
                      <Link
                        to={`/results/${r.inspection_id}`}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        <span>View</span>
                      </Link>
                      <a
                        href={r.pdf_url}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-emerald-200 text-xs font-semibold text-emerald-700 hover:bg-emerald-50"
                      >
                        <FileDown className="w-3.5 h-3.5" />
                        <span>PDF</span>
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Clear Confirmation Modal */}
      {confirmClear && (
        <div className="fixed inset-0 z-50 bg-slate-950/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-xl space-y-4">
            <h3 className="text-lg font-bold text-rose-700">Clear All Inspection History?</h3>
            <p className="text-sm text-slate-600">
              This will permanently delete all SQLite inspection records, uploaded previews, Grad-CAM
              images, and generated PDF files.
            </p>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setConfirmClear(false)}
                className="px-4 py-2 rounded-xl border border-slate-200 text-sm font-semibold text-slate-700"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleClearAll}
                className="px-4 py-2 rounded-xl bg-rose-600 text-white text-sm font-semibold hover:bg-rose-700"
              >
                Confirm Delete All
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
