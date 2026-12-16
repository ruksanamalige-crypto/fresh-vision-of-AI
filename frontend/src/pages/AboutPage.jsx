import { useEffect, useState } from "react";
import { Layers, BarChart3, Apple } from "lucide-react";
import { fetchAboutInfo } from "../api";

export default function AboutPage() {
  const [info, setInfo] = useState(null);

  useEffect(() => {
    fetchAboutInfo().then(setInfo).catch(() => {});
  }, []);

  const evalMetrics = info?.evaluation_metrics;
  const artifacts = info?.evaluation_artifacts || {};
  const classes = info?.classes || [];

  return (
    <div className="space-y-6 animate-fade-slide-up">
      <section className="rounded-3xl bg-gradient-to-br from-forest-950 via-forest-800 to-forest-700 text-white p-6 sm:p-8 shadow-md">
        <h1 className="text-2xl sm:text-3xl font-extrabold">About FreshVision AI</h1>
        <p className="text-sm text-emerald-100/85 mt-2 max-w-2xl">
          Academic &amp; production-structured Deep Learning system combining ImageNet-pretrained
          EfficientNet-B0 transfer learning, TensorFlow GradientTape Grad-CAM, SQLite persistence,
          and ReportLab/Pandas reporting.
        </p>
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="bg-white rounded-2xl border border-emerald-100 p-6 shadow-sm space-y-3">
          <h2 className="text-lg font-bold text-slate-900 flex items-center gap-2">
            <Layers className="w-5 h-5 text-emerald-700" />
            <span>Model Architecture &amp; Training</span>
          </h2>
          <ul className="space-y-2.5 text-sm text-slate-700">
            <li>
              <strong>Backbone:</strong> EfficientNet-B0 (224×224×3 RGB, ImageNet weights)
            </li>
            <li>
              <strong>Classification Head:</strong> GlobalAveragePooling2D → BatchNormalization →
              Dropout(0.3) → Dense(256, ReLU) → Dropout(0.15) → Softmax
            </li>
            <li>
              <strong>Two-Stage Training:</strong> Stage 1 frozen transfer learning (`lr=1e-3`)
              followed by Stage 2 fine-tuning of the top 30 layers (`lr=1e-5`, BN frozen)
            </li>
            <li>
              <strong>Explainability:</strong> Grad-CAM gradients over the final 4D convolutional
              feature map (`top_conv` / `top_activation`) blended with OpenCV `COLORMAP_JET`
            </li>
          </ul>
        </div>

        <div className="bg-white rounded-2xl border border-emerald-100 p-6 shadow-sm space-y-3">
          <h2 className="text-lg font-bold text-slate-900 flex items-center gap-2">
            <BarChart3 className="w-5 h-5 text-emerald-700" />
            <span>Validated Test Metrics</span>
          </h2>
          {evalMetrics ? (
            <div className="grid grid-cols-2 gap-3">
              <div className="p-3.5 rounded-xl bg-forest-50 border border-emerald-100">
                <div className="text-xs text-slate-500">Test Accuracy</div>
                <div className="text-2xl font-extrabold text-emerald-700">
                  {(evalMetrics.test_accuracy * 100).toFixed(2)}%
                </div>
              </div>
              <div className="p-3.5 rounded-xl bg-forest-50 border border-emerald-100">
                <div className="text-xs text-slate-500">Weighted F1-Score</div>
                <div className="text-2xl font-extrabold text-forest-800">
                  {(evalMetrics.weighted_f1_score * 100).toFixed(2)}%
                </div>
              </div>
              <div className="p-3.5 rounded-xl bg-forest-50 border border-emerald-100">
                <div className="text-xs text-slate-500">Weighted Precision</div>
                <div className="text-xl font-bold text-slate-800">
                  {(evalMetrics.weighted_precision * 100).toFixed(2)}%
                </div>
              </div>
              <div className="p-3.5 rounded-xl bg-forest-50 border border-emerald-100">
                <div className="text-xs text-slate-500">Test Samples</div>
                <div className="text-xl font-bold text-slate-800">
                  {evalMetrics.num_test_samples}
                </div>
              </div>
            </div>
          ) : (
            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 text-sm text-slate-600">
              No measured evaluation report found yet. After training your model, run{" "}
              <code className="text-emerald-700 font-semibold">python -m model.evaluate</code> to
              generate real test metrics, confusion matrix, and training curves.
            </div>
          )}
        </div>
      </div>

      {(artifacts.training_curves_url || artifacts.confusion_matrix_url) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {artifacts.training_curves_url && (
            <div className="bg-white rounded-2xl border border-emerald-100 p-5 shadow-sm">
              <h3 className="font-bold text-slate-900 mb-3">Training &amp; Validation Curves</h3>
              <img
                src={artifacts.training_curves_url}
                alt="Training curves"
                className="w-full rounded-xl border border-slate-100"
              />
            </div>
          )}
          {artifacts.confusion_matrix_url && (
            <div className="bg-white rounded-2xl border border-emerald-100 p-5 shadow-sm">
              <h3 className="font-bold text-slate-900 mb-3">Test Set Confusion Matrix</h3>
              <img
                src={artifacts.confusion_matrix_url}
                alt="Confusion matrix"
                className="w-full rounded-xl border border-slate-100"
              />
            </div>
          )}
        </div>
      )}

      <div className="bg-white rounded-2xl border border-emerald-100 p-6 shadow-sm">
        <h2 className="text-lg font-bold text-slate-900 flex items-center gap-2 mb-3">
          <Apple className="w-5 h-5 text-emerald-700" />
          <span>Supported Produce Classes</span>
        </h2>
        {classes.length > 0 ? (
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2.5">
            {classes.map((c) => (
              <div
                key={c.index}
                className="p-2.5 rounded-xl border border-slate-200 flex items-center justify-between text-xs font-medium"
              >
                <span className="text-slate-800">{c.display_name}</span>
                <span
                  className={`px-2 py-0.5 rounded-full font-semibold ${
                    c.freshness?.toLowerCase() === "fresh"
                      ? "bg-emerald-100 text-emerald-800"
                      : "bg-rose-100 text-rose-800"
                  }`}
                >
                  {c.freshness}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-slate-500">
            Train the model to populate `model/class_names.json` with your 20 produce classes.
          </p>
        )}
      </div>
    </div>
  );
}
