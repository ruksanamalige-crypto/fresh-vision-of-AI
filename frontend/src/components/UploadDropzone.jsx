import { useRef, useState } from "react";
import { UploadCloud, RefreshCw, Trash2, Sparkles, Image as ImageIcon } from "lucide-react";

const ALLOWED_TYPES = new Set(["image/jpeg", "image/png"]);

export default function UploadDropzone({
  modelReady,
  isAnalyzing,
  onAnalyze,
  onValidationError,
}) {
  const inputRef = useRef(null);
  const [dragOver, setDragOver] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);

  function formatBytes(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function handleFileSelected(file) {
    if (!file) return;
    const ext = file.name.split(".").pop()?.toLowerCase() || "";
    const validExt = ["jpg", "jpeg", "png"].includes(ext);
    if (!validExt || (file.type && !ALLOWED_TYPES.has(file.type))) {
      onValidationError?.("Unsupported file type. Please upload a JPG, JPEG, or PNG image.");
      clearSelection();
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      onValidationError?.("File exceeds the 10 MB upload limit.");
      clearSelection();
      return;
    }

    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(file);
    setPreviewUrl(URL.createObjectURL(file));
    onValidationError?.(null);
  }

  function clearSelection() {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(null);
    setPreviewUrl(null);
    if (inputRef.current) inputRef.current.value = "";
  }

  function handleSubmit(e) {
    e.preventDefault();
    if (!selectedFile) {
      onValidationError?.("Please select a JPG, JPEG, or PNG produce image first.");
      return;
    }
    onAnalyze(selectedFile);
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="bg-white rounded-2xl border border-emerald-100 p-5 sm:p-6 shadow-sm flex flex-col justify-between h-full"
    >
      <div>
        <div className="flex items-center justify-between mb-1">
          <h2 className="text-lg font-bold text-slate-900 flex items-center gap-2">
            <ImageIcon className="w-5 h-5 text-emerald-700" />
            <span>Upload Produce Image</span>
          </h2>
          <span className="text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
            JPG · JPEG · PNG
          </span>
        </div>
        <p className="text-xs text-slate-500 mb-4">
          Drag and drop a fruit or vegetable photo, preview it, or replace before analyzing.
        </p>

        <input
          ref={inputRef}
          type="file"
          accept=".jpg,.jpeg,.png,image/jpeg,image/png"
          className="hidden"
          onChange={(e) => handleFileSelected(e.target.files?.[0])}
        />

        <div
          role="button"
          tabIndex={0}
          onClick={() => inputRef.current?.click()}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              inputRef.current?.click();
            }
          }}
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragOver(false);
            handleFileSelected(e.dataTransfer.files?.[0]);
          }}
          className={`rounded-2xl border-2 border-dashed p-5 text-center cursor-pointer transition-all duration-200 ${
            dragOver
              ? "border-emerald-500 bg-emerald-50 scale-[1.01]"
              : "border-emerald-200 bg-forest-50/60 hover:border-emerald-400 hover:bg-emerald-50/40"
          }`}
        >
          {previewUrl ? (
            <div className="space-y-2">
              <img
                src={previewUrl}
                alt="Produce preview"
                className="mx-auto max-h-52 rounded-xl object-contain bg-white p-1 border border-emerald-100 shadow-sm"
              />
              <div className="text-sm font-semibold text-slate-800 truncate">
                {selectedFile?.name}
              </div>
              <div className="text-xs text-slate-500">
                {selectedFile ? formatBytes(selectedFile.size) : ""}
              </div>
            </div>
          ) : (
            <div className="py-6">
              <div className="w-14 h-14 mx-auto mb-3 rounded-full bg-emerald-100 flex items-center justify-center text-emerald-700">
                <UploadCloud className="w-7 h-7" />
              </div>
              <p className="text-sm font-semibold text-slate-800">
                Drag &amp; drop produce image here
              </p>
              <p className="text-xs text-slate-500 mt-1">
                or click to browse from your device (max 10 MB)
              </p>
            </div>
          )}
        </div>
      </div>

      <div className="mt-4 space-y-3">
        {selectedFile && (
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => inputRef.current?.click()}
              disabled={isAnalyzing}
              className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold border border-slate-200 text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              <span>Replace Image</span>
            </button>
            <button
              type="button"
              onClick={clearSelection}
              disabled={isAnalyzing}
              className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold border border-rose-200 text-rose-700 hover:bg-rose-50 disabled:opacity-50"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>Remove</span>
            </button>
          </div>
        )}

        <button
          type="submit"
          disabled={!modelReady || isAnalyzing || !selectedFile}
          className="w-full inline-flex items-center justify-center gap-2 px-4 py-3 rounded-xl font-semibold text-sm bg-gradient-to-r from-forest-800 to-forest-500 text-white shadow-sm hover:shadow-md transition-all disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <Sparkles className="w-4 h-4" />
          <span>{isAnalyzing ? "Running EfficientNet-B0 & Grad-CAM..." : "Analyze Freshness"}</span>
        </button>

        {isAnalyzing && (
          <div className="w-full h-1.5 bg-emerald-100 rounded-full overflow-hidden">
            <div className="h-full bg-emerald-600 animate-pulse w-full" />
          </div>
        )}
      </div>
    </form>
  );
}
