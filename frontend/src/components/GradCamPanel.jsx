import { BrainCircuit, Flame } from "lucide-react";

export default function GradCamPanel({ result }) {
  if (!result) return null;

  const bust = result.inspection_id ? `?id=${encodeURIComponent(result.inspection_id)}` : "";

  return (
    <section className="bg-white rounded-2xl border border-emerald-100 p-5 sm:p-6 shadow-sm animate-fade-slide-up">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div>
          <h3 className="text-lg font-bold text-slate-900 flex items-center gap-2">
            <BrainCircuit className="w-5 h-5 text-emerald-700" />
            <span>Grad-CAM Explainable AI Visualization</span>
          </h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Red and yellow regions indicate the visual features that most strongly influenced the EfficientNet-B0 prediction.
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200">
          <Flame className="w-3.5 h-3.5 text-amber-500" />
          <span>TensorFlow GradientTape</span>
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-center">
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
          <img
            src={`${result.original_url}${bust}`}
            alt="Original uploaded produce"
            className="w-full h-56 object-contain rounded-lg bg-white mb-2"
          />
          <div className="text-sm font-semibold text-slate-800">Original Uploaded Image</div>
          <div className="text-xs text-slate-500">224×224 RGB Input</div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
          <img
            src={`${result.heatmap_url}${bust}`}
            alt="Grad-CAM heatmap"
            className="w-full h-56 object-contain rounded-lg bg-white mb-2"
          />
          <div className="text-sm font-semibold text-slate-800">Grad-CAM Heatmap</div>
          <div className="text-xs text-slate-500">Red / Yellow = High Model Focus</div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
          <img
            src={`${result.overlay_url}${bust}`}
            alt="Grad-CAM combined overlay"
            className="w-full h-56 object-contain rounded-lg bg-white mb-2"
          />
          <div className="text-sm font-semibold text-slate-800">Combined Heatmap Overlay</div>
          <div className="text-xs text-slate-500">Surface Attribution Regions</div>
        </div>
      </div>

      {result.gradcam_explanation && (
        <div className="mt-4 p-4 rounded-xl bg-forest-900 text-emerald-50 text-sm leading-relaxed">
          <span className="font-semibold text-emerald-300">Region Attribution Summary: </span>
          {result.gradcam_explanation}
        </div>
      )}
    </section>
  );
}
