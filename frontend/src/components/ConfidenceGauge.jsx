export default function ConfidenceGauge({ confidence = 0, freshness = "Fresh" }) {
  const clamped = Math.max(0, Math.min(100, Number(confidence) || 0));
  const radius = 52;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (clamped / 100) * circumference;
  const isFresh = String(freshness).toLowerCase() === "fresh";
  const strokeColor = isFresh ? "#10b981" : "#ef4444";

  return (
    <div className="relative inline-flex items-center justify-center w-36 h-36">
      <svg className="w-full h-full -rotate-90" viewBox="0 0 128 128">
        <circle
          cx="64"
          cy="64"
          r={radius}
          fill="transparent"
          stroke="#e2e8f0"
          strokeWidth="12"
        />
        <circle
          cx="64"
          cy="64"
          r={radius}
          fill="transparent"
          stroke={strokeColor}
          strokeWidth="12"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          className="transition-all duration-700 ease-out"
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
        <span className="text-2xl font-extrabold text-slate-900">
          {clamped.toFixed(1)}%
        </span>
        <span className="text-[11px] font-medium text-slate-500 uppercase tracking-wide">
          Confidence
        </span>
      </div>
    </div>
  );
}
