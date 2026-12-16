import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  PackageCheck,
  CheckCircle2,
  XCircle,
  Gauge,
  AlertTriangle,
  FileDown,
  FileSpreadsheet,
  ExternalLink,
  Sprout,
  Clock,
} from "lucide-react";
import { fetchDashboard, predictProduceImage } from "../api";
import UploadDropzone from "../components/UploadDropzone";
import ConfidenceGauge from "../components/ConfidenceGauge";
import GradCamPanel from "../components/GradCamPanel";
import StatsCharts from "../components/StatsCharts";

export default function DashboardPage({ onModelReadyChange }) {
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [errorMsg, setErrorMsg] = useState(null);
  const [latestResult, setLatestResult] = useState(null);

  async function loadDashboard() {
    try {
      const data = await fetchDashboard();
      setDashboard(data);
      onModelReadyChange?.(Boolean(data.model_ready));
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadDashboard();
  }, []);

  async function handleAnalyze(file) {
    setIsAnalyzing(true);
    setErrorMsg(null);
    try {
      const data = await predictProduceImage(file);
      setLatestResult(data.result);
      setDashboard((prev) => ({
        ...(prev || {}),
        stats: data.stats,
        produce_breakdown: data.produce_breakdown ?? prev?.produce_breakdown ?? [],
        recent_records: [
          data.result,
          ...((prev?.recent_records || []).filter(
            (r) => r.inspection_id !== data.result.inspection_id
          )),
        ].slice(0, 6),
      }));
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setIsAnalyzing(false);
    }
  }

  const stats = dashboard?.stats || {
    total_inspections: 0,
    fresh_count: 0,
    rotten_count: 0,
  };
  const modelReady = Boolean(dashboard?.model_ready);
  const validatedAcc = dashboard?.validated_accuracy;

  return (
    <div className="space-y-6 animate-fade-slide-up">
      {/* Dark-Green Hero Banner */}
      <section className="rounded-3xl bg-gradient-to-br from-forest-950 via-forest-800 to-forest-700 text-white p-6 sm:p-8 shadow-md">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="max-w-2xl">
            <span className="inline-flex items-center gap-2 text-xs font-semibold px-3 py-1 rounded-full bg-white/15 text-emerald-200 mb-3">
              EfficientNet-B0 · OpenCV · Grad-CAM Explainable AI
            </span>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
              Intelligent Food Freshness Detection &amp; Quality Inspection
            </h1>
            <p className="text-sm text-emerald-100/85 mt-2 leading-relaxed">
              Upload a fruit or vegetable image to identify its produce category, classify Fresh vs. Rotten
              condition, inspect Grad-CAM visual attribution, and export audit-ready PDF &amp; CSV reports.
            </p>
          </div>
          <div className="shrink-0 rounded-2xl bg-white/10 border border-white/15 backdrop-blur px-4 py-3 text-sm">
            <div className="text-[11px] uppercase tracking-wider text-emerald-200 font-semibold">
              Confidence Threshold
            </div>
            <div className="text-xl font-bold mt-0.5">
              {dashboard?.confidence_threshold ?? 60}%
            </div>
            <div className="text-xs text-emerald-100/80">
              {dashboard?.supported_classes?.length || 0} trained classes loaded
            </div>
          </div>
        </div>
      </section>

      {/* Untrained Model Notice */}
      {!loading && !modelReady && (
        <div className="rounded-2xl bg-amber-50 border border-amber-200 p-4 flex items-start gap-3 text-amber-900">
          <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
          <div className="text-sm">
            <div className="font-bold">Trained Model Required</div>
            <p className="mt-0.5 text-amber-800">
              {dashboard?.model_error ||
                "No trained model weights detected. Place your 20-class dataset in dataset/ and run `python -m model.train`."}
            </p>
          </div>
        </div>
      )}

      {/* Error Banner */}
      {errorMsg && (
        <div className="rounded-2xl bg-rose-50 border border-rose-200 p-4 flex items-center justify-between gap-3 text-rose-900 text-sm">
          <div className="flex items-center gap-2.5">
            <XCircle className="w-5 h-5 text-rose-600 shrink-0" />
            <span>{errorMsg}</span>
          </div>
          <button
            type="button"
            onClick={() => setErrorMsg(null)}
            className="text-xs font-semibold text-rose-700 hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* KPI Cards */}
      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl border border-emerald-100 p-5 shadow-sm transition-card">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Total Images Analyzed
            </span>
            <span className="p-2 rounded-xl bg-emerald-50 text-emerald-700">
              <PackageCheck className="w-5 h-5" />
            </span>
          </div>
          <div className="text-3xl font-extrabold text-slate-900 mt-2">
            {stats.total_inspections}
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-emerald-100 p-5 shadow-sm transition-card">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Total Fresh Items
            </span>
            <span className="p-2 rounded-xl bg-emerald-100 text-emerald-700">
              <CheckCircle2 className="w-5 h-5" />
            </span>
          </div>
          <div className="text-3xl font-extrabold text-emerald-600 mt-2">
            {stats.fresh_count}
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-emerald-100 p-5 shadow-sm transition-card">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Total Rotten Items
            </span>
            <span className="p-2 rounded-xl bg-rose-100 text-rose-600">
              <XCircle className="w-5 h-5" />
            </span>
          </div>
          <div className="text-3xl font-extrabold text-rose-600 mt-2">
            {stats.rotten_count}
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-emerald-100 p-5 shadow-sm transition-card">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Validated Accuracy
            </span>
            <span className="p-2 rounded-xl bg-slate-100 text-slate-700">
              <Gauge className="w-5 h-5" />
            </span>
          </div>
          {validatedAcc !== null && validatedAcc !== undefined ? (
            <>
              <div className="text-3xl font-extrabold text-forest-800 mt-2">
                {validatedAcc.toFixed(2)}%
              </div>
              <div className="text-[11px] text-slate-500 mt-0.5">
                Measured on held-out test set
              </div>
            </>
          ) : (
            <>
              <div className="text-lg font-bold text-slate-600 mt-2">Not Yet Validated</div>
              <div className="text-[11px] text-slate-500 mt-0.5">
                Run <code className="text-emerald-700">python -m model.evaluate</code>
              </div>
            </>
          )}
        </div>
      </section>

      {/* Upload + Live Classification Result */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-5">
          <UploadDropzone
            modelReady={modelReady}
            isAnalyzing={isAnalyzing}
            onAnalyze={handleAnalyze}
            onValidationError={setErrorMsg}
          />
        </div>

        <div className="lg:col-span-7 bg-white rounded-2xl border border-emerald-100 p-5 sm:p-6 shadow-sm flex flex-col justify-center">
          {!latestResult ? (
            <div className="text-center py-10 px-4">
              <div className="w-16 h-16 mx-auto mb-4 rounded-full bg-emerald-50 flex items-center justify-center text-emerald-700">
                <Sprout className="w-8 h-8" />
              </div>
              <h3 className="text-lg font-bold text-slate-900">Awaiting Produce Sample</h3>
              <p className="text-sm text-slate-500 max-w-md mx-auto mt-1.5">
                Upload an image on the left to detect the fruit or vegetable, classify its freshness,
                compute prediction confidence, and generate Grad-CAM visualizations.
              </p>
            </div>
          ) : (
            <div className="space-y-4 animate-fade-slide-up">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Inspection ID: {latestResult.inspection_id}
                  </div>
                  <h3 className="text-2xl font-extrabold text-slate-900 mt-0.5">
                    {latestResult.predicted_class}
                  </h3>
                </div>
                <span
                  className={`px-3.5 py-1.5 rounded-full text-sm font-bold ${
                    latestResult.freshness?.toLowerCase() === "fresh"
                      ? "bg-emerald-100 text-emerald-800"
                      : "bg-rose-100 text-rose-800"
                  }`}
                >
                  {latestResult.freshness}
                </span>
              </div>

              {latestResult.prediction_message && (
                <div
                  className={`p-3.5 rounded-xl text-sm border ${
                    latestResult.is_uncertain
                      ? "bg-amber-50 border-amber-200 text-amber-900"
                      : latestResult.freshness?.toLowerCase() === "fresh"
                      ? "bg-emerald-50 border-emerald-200 text-emerald-900"
                      : "bg-rose-50 border-rose-200 text-rose-900"
                  }`}
                >
                  {latestResult.prediction_message}
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-12 gap-4 items-center">
                <div className="sm:col-span-7 grid grid-cols-2 gap-3">
                  <div className="p-3 rounded-xl bg-forest-50 border border-emerald-100">
                    <div className="text-xs text-slate-500">Detected Object</div>
                    <div className="font-bold text-slate-900 mt-0.5">
                      {latestResult.produce_type}
                    </div>
                  </div>
                  <div className="p-3 rounded-xl bg-forest-50 border border-emerald-100">
                    <div className="text-xs text-slate-500">Freshness</div>
                    <div className="font-bold text-slate-900 mt-0.5">
                      {latestResult.freshness}
                    </div>
                  </div>
                  <div className="p-3 rounded-xl bg-forest-50 border border-emerald-100">
                    <div className="text-xs text-slate-500">Quality Status</div>
                    <div
                      className={`font-bold mt-0.5 ${
                        latestResult.quality_status === "GOOD"
                          ? "text-emerald-700"
                          : latestResult.quality_status === "POOR"
                          ? "text-rose-700"
                          : "text-amber-700"
                      }`}
                    >
                      {latestResult.quality_status}
                    </div>
                  </div>
                  <div className="p-3 rounded-xl bg-forest-50 border border-emerald-100">
                    <div className="text-xs text-slate-500">Inspected At</div>
                    <div className="font-semibold text-xs text-slate-800 mt-1 flex items-center gap-1">
                      <Clock className="w-3.5 h-3.5 text-slate-400" />
                      <span>{latestResult.created_at || latestResult.timestamp}</span>
                    </div>
                  </div>
                </div>

                <div className="sm:col-span-5 flex justify-center">
                  <ConfidenceGauge
                    confidence={latestResult.confidence}
                    freshness={latestResult.freshness}
                  />
                </div>
              </div>

              {/* Top-3 Predictions */}
              {latestResult.top_predictions?.length > 0 && (
                <div className="space-y-2 pt-1">
                  <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Top Class Probabilities
                  </div>
                  {latestResult.top_predictions.map((item) => (
                    <div key={item.class_name}>
                      <div className="flex justify-between text-xs font-medium mb-1">
                        <span className="text-slate-700">{item.class_name}</span>
                        <span className="text-slate-600">{Number(item.confidence).toFixed(2)}%</span>
                      </div>
                      <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                        <div
                          className={`h-full rounded-full transition-all duration-500 ${
                            item.freshness?.toLowerCase() === "fresh"
                              ? "bg-emerald-500"
                              : "bg-rose-500"
                          }`}
                          style={{ width: `${Math.min(100, item.confidence)}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}

              <div className="flex flex-wrap gap-2.5 pt-2">
                <a
                  href={latestResult.pdf_url}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold bg-forest-800 text-white hover:bg-forest-700 transition-colors"
                >
                  <FileDown className="w-4 h-4" />
                  <span>Download PDF</span>
                </a>
                <a
                  href="/download/csv"
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold border border-emerald-600 text-emerald-700 hover:bg-emerald-50 transition-colors"
                >
                  <FileSpreadsheet className="w-4 h-4" />
                  <span>Export CSV</span>
                </a>
                <Link
                  to={`/results/${latestResult.inspection_id}`}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold border border-slate-200 text-slate-700 hover:bg-slate-50 transition-colors"
                >
                  <ExternalLink className="w-4 h-4" />
                  <span>Dedicated Results Page</span>
                </Link>
              </div>
            </div>
          )}
        </div>
      </section>

      {/* Grad-CAM Visualization */}
      <GradCamPanel result={latestResult} />

      {/* Visual Statistics & Charts */}
      <StatsCharts stats={stats} produceBreakdown={dashboard?.produce_breakdown || []} />

      {/* Recent Inspection History */}
      <section className="bg-white rounded-2xl border border-emerald-100 p-5 sm:p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <div>
            <h3 className="text-lg font-bold text-slate-900">Recent Inspection History</h3>
            <p className="text-xs text-slate-500">Latest fruit and vegetable quality checks.</p>
          </div>
          <div className="flex gap-2">
            <Link
              to="/history"
              className="px-3 py-1.5 rounded-xl text-xs font-semibold border border-slate-200 text-slate-700 hover:bg-slate-50"
            >
              View All History
            </Link>
            <a
              href="/download/csv"
              className="px-3 py-1.5 rounded-xl text-xs font-semibold bg-emerald-600 text-white hover:bg-emerald-500"
            >
              Export CSV
            </a>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="py-2.5 pr-4">Inspection ID</th>
                <th className="py-2.5 pr-4">Food Name</th>
                <th className="py-2.5 pr-4">Freshness</th>
                <th className="py-2.5 pr-4">Confidence</th>
                <th className="py-2.5 pr-4">Date &amp; Time</th>
                <th className="py-2.5 text-right">Reports</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(dashboard?.recent_records || []).length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-slate-400">
                    No inspections yet. Upload a produce image above to begin.
                  </td>
                </tr>
              ) : (
                dashboard.recent_records.map((rec) => (
                  <tr key={rec.inspection_id} className="hover:bg-forest-50/50">
                    <td className="py-3 pr-4 font-semibold text-xs text-slate-700">
                      {rec.inspection_id}
                    </td>
                    <td className="py-3 pr-4 font-medium text-slate-900">{rec.produce_type}</td>
                    <td className="py-3 pr-4">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                          rec.freshness?.toLowerCase() === "fresh"
                            ? "bg-emerald-100 text-emerald-800"
                            : "bg-rose-100 text-rose-800"
                        }`}
                      >
                        {rec.freshness}
                      </span>
                    </td>
                    <td className="py-3 pr-4">{Number(rec.confidence).toFixed(2)}%</td>
                    <td className="py-3 pr-4 text-xs text-slate-500">
                      {rec.created_at || rec.timestamp}
                    </td>
                    <td className="py-3 text-right whitespace-nowrap space-x-2">
                      <Link
                        to={`/results/${rec.inspection_id}`}
                        className="text-xs font-semibold text-forest-700 hover:underline"
                      >
                        View
                      </Link>
                      <a
                        href={rec.pdf_url}
                        className="text-xs font-semibold text-emerald-700 hover:underline"
                      >
                        PDF
                      </a>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
