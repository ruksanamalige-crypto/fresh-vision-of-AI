import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, FileDown, FileSpreadsheet, AlertTriangle, Clock, FileImage } from "lucide-react";
import { fetchInspectionById } from "../api";
import ConfidenceGauge from "../components/ConfidenceGauge";
import GradCamPanel from "../components/GradCamPanel";

export default function ResultPage() {
  const { inspectionId } = useParams();
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    fetchInspectionById(inspectionId)
      .then((data) => {
        if (active) {
          setResult(data.result);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [inspectionId]);

  if (loading) {
    return (
      <div className="bg-white rounded-2xl border border-emerald-100 p-10 text-center text-slate-500">
        Loading inspection report...
      </div>
    );
  }

  if (error || !result) {
    return (
      <div className="bg-white rounded-2xl border border-rose-200 p-8 text-center space-y-3">
        <h2 className="text-xl font-bold text-slate-900">Inspection Not Found</h2>
        <p className="text-sm text-slate-600">{error || "Unable to load this inspection."}</p>
        <Link
          to="/history"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-forest-800 text-white text-sm font-semibold"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back to History</span>
        </Link>
      </div>
    );
  }

  const isFresh = result.freshness?.toLowerCase() === "fresh";

  return (
    <div className="space-y-6 animate-fade-slide-up">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-forest-700 hover:underline"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Back to Dashboard</span>
          </Link>
          <h1 className="text-2xl font-extrabold text-slate-900 mt-1">
            Inspection Report: {result.inspection_id}
          </h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <a
            href={result.pdf_url}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-forest-800 text-white text-sm font-semibold hover:bg-forest-700"
          >
            <FileDown className="w-4 h-4" />
            <span>Download PDF</span>
          </a>
          <a
            href="/download/csv"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl border border-emerald-600 text-emerald-700 text-sm font-semibold hover:bg-emerald-50"
          >
            <FileSpreadsheet className="w-4 h-4" />
            <span>Export CSV</span>
          </a>
        </div>
      </div>

      {result.uncertainty_warning && (
        <div className="rounded-2xl bg-amber-50 border border-amber-200 p-4 flex items-start gap-3 text-amber-900 text-sm">
          <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
          <span>{result.uncertainty_warning}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-8 bg-white rounded-2xl border border-emerald-100 p-6 shadow-sm space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                Predicted Classification
              </div>
              <h2 className="text-2xl font-extrabold text-slate-900">{result.predicted_class}</h2>
            </div>
            <span
              className={`px-4 py-1.5 rounded-full text-sm font-bold ${
                isFresh ? "bg-emerald-100 text-emerald-800" : "bg-rose-100 text-rose-800"
              }`}
            >
              {result.freshness}
            </span>
          </div>

          {result.prediction_message && (
            <div className="p-4 rounded-xl bg-forest-50 border border-emerald-100 text-sm text-slate-700">
              {result.prediction_message}
            </div>
          )}

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
              <div className="text-xs text-slate-500">Fruit / Vegetable</div>
              <div className="font-bold text-slate-900 mt-0.5">{result.produce_type}</div>
            </div>
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
              <div className="text-xs text-slate-500">Freshness Status</div>
              <div className="font-bold text-slate-900 mt-0.5">{result.freshness}</div>
            </div>
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
              <div className="text-xs text-slate-500">Confidence</div>
              <div className="font-bold text-slate-900 mt-0.5">
                {Number(result.confidence).toFixed(2)}%
              </div>
            </div>
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
              <div className="text-xs text-slate-500">Quality Status</div>
              <div
                className={`font-bold mt-0.5 ${
                  result.quality_status === "GOOD"
                    ? "text-emerald-700"
                    : result.quality_status === "POOR"
                    ? "text-rose-700"
                    : "text-amber-700"
                }`}
              >
                {result.quality_status}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-4 text-xs text-slate-500 pt-2 border-t border-slate-100">
            <span className="inline-flex items-center gap-1.5">
              <FileImage className="w-4 h-4 text-slate-400" />
              <strong>Uploaded File:</strong> {result.original_filename}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Clock className="w-4 h-4 text-slate-400" />
              <strong>Inspection Time:</strong> {result.created_at || result.timestamp}
            </span>
          </div>
        </div>

        <div className="lg:col-span-4 bg-white rounded-2xl border border-emerald-100 p-6 shadow-sm flex flex-col items-center justify-center">
          <ConfidenceGauge confidence={result.confidence} freshness={result.freshness} />
          <p className="text-xs text-slate-500 text-center mt-3 leading-relaxed">
            Softmax confidence score across trained classes (interpretability metric, not proof of microbiological safety).
          </p>
        </div>
      </div>

      <GradCamPanel result={result} />
    </div>
  );
}
