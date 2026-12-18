"""Flask web application for FreshVision AI."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
from typing import Any
from uuid import uuid4

from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    send_from_directory,
    url_for,
)
from werkzeug.exceptions import RequestEntityTooLarge

from config import Config
from database.db import (
    clear_inspections,
    get_dashboard_stats,
    get_inspection,
    get_produce_breakdown,
    init_db,
    list_inspections,
    save_inspection,
)
from model.predict import FreshVisionPredictor, ModelNotReadyError
from utils.reports import generate_csv_report, generate_pdf_report
from utils.validators import UploadValidationError, validate_and_save_upload
from utils.visual_analysis import analyze_visual_features


def _wants_json_response() -> bool:
    """Return True when the client expects a JSON API response."""
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return True
    best = request.accept_mimetypes.best_match(["application/json", "text/html"])
    return (
        best == "application/json"
        and request.accept_mimetypes[best] > request.accept_mimetypes["text/html"]
    )


def _to_web_url(file_path: str | Path, app_config: dict[str, Any]) -> str:
    """Convert an artifact path inside static/generated to a Flask static URL."""
    path = Path(file_path)
    generated_dir = Path(app_config["GENERATED_DIR"])
    try:
        rel = path.resolve().relative_to(generated_dir.resolve())
        return url_for("serve_generated_file", filename=rel.as_posix())
    except ValueError:
        return url_for("serve_generated_file", filename=path.name)


def _enrich_record(record: dict[str, Any], app_config: dict[str, Any]) -> dict[str, Any]:
    """Attach web-accessible image and report download URLs to an inspection record."""
    enriched = dict(record)
    enriched["original_url"] = _to_web_url(record["original_preview_path"], app_config)
    enriched["heatmap_url"] = _to_web_url(record["heatmap_path"], app_config)
    enriched["overlay_url"] = _to_web_url(record["overlay_path"], app_config)
    enriched["pdf_url"] = url_for("download_pdf", inspection_id=record["inspection_id"])
    enriched["detail_url"] = url_for("view_inspection", inspection_id=record["inspection_id"])
    return enriched


def _load_evaluation_summary(eval_dir: Path) -> dict[str, Any] | None:
    """Load real evaluation metrics JSON if evaluate.py has been executed."""
    metrics_file = eval_dir / "evaluation_metrics.json"
    if not metrics_file.exists():
        return None
    try:
        return json.loads(metrics_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _build_dashboard_payload(app: Flask) -> dict[str, Any]:
    """Assemble live dashboard statistics, produce breakdown, and model status."""
    pred: FreshVisionPredictor = app.extensions["predictor"]
    db_path = app.config["DATABASE_PATH"]
    stats = get_dashboard_stats(db_path)
    recent_records = [
        _enrich_record(item, app.config)
        for item in list_inspections(db_path=db_path, limit=6)
    ]
    if stats["latest_inspection"]:
        stats["latest_inspection"] = _enrich_record(stats["latest_inspection"], app.config)

    eval_metrics = _load_evaluation_summary(Path(app.config["EVALUATION_DIR"]))
    validated_accuracy = (
        round(float(eval_metrics["test_accuracy"]) * 100.0, 2)
        if eval_metrics and "test_accuracy" in eval_metrics
        else None
    )

    return {
        "stats": stats,
        "recent_records": recent_records,
        "produce_breakdown": get_produce_breakdown(db_path),
        "model_ready": pred.is_ready,
        "model_error": pred.load_error,
        "confidence_threshold": round(app.config["CONFIDENCE_THRESHOLD"] * 100),
        "supported_classes": [c.display_name for c in pred.classes],
        "validated_accuracy": validated_accuracy,
        "evaluation_metrics": eval_metrics,
    }


def _serve_spa_or_template(app: Flask, template_name: str, **context: Any):
    """Serve the built React SPA when available, otherwise fall back to Jinja templates."""
    dist_dir = Path(app.config.get("FRONTEND_DIST_DIR", ""))
    if dist_dir and (dist_dir / "index.html").is_file():
        return send_from_directory(dist_dir, "index.html")
    return render_template(template_name, **context)


def create_app(
    test_config: dict[str, Any] | None = None,
    predictor: FreshVisionPredictor | None = None,
) -> Flask:
    """Application factory for FreshVision AI."""
    Config.ensure_directories()

    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    # Ensure configured runtime directories exist
    for key in ("UPLOAD_DIR", "GENERATED_DIR", "PDF_REPORT_DIR", "CSV_REPORT_DIR", "EVALUATION_DIR"):
        Path(app.config[key]).mkdir(parents=True, exist_ok=True)
    Path(app.config["DATABASE_PATH"]).parent.mkdir(parents=True, exist_ok=True)

    init_db(app.config["DATABASE_PATH"])

    # Load model once on application startup
    if predictor is None:
        predictor = FreshVisionPredictor(
            model_path=app.config["MODEL_PATH"],
            class_names_path=app.config["CLASS_NAMES_PATH"],
            confidence_threshold=app.config["CONFIDENCE_THRESHOLD"],
        )
        predictor.load()
    app.extensions["predictor"] = predictor

    @app.after_request
    def add_cors_headers(response):
        """Allow local React/Vite frontend development servers to access API routes."""
        origin = request.headers.get("Origin", "")
        allowed_origins = {"http://localhost:5173", "http://127.0.0.1:5173"}
        if origin in allowed_origins:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Accept, X-Requested-With"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        return response

    @app.route("/assets/<path:filename>")
    def serve_react_assets(filename: str):
        """Serve Vite-compiled JS/CSS assets when React production build is present."""
        assets_dir = Path(app.config["FRONTEND_DIST_DIR"]) / "assets"
        if not assets_dir.is_dir():
            return jsonify({"success": False, "error": "Frontend assets not built."}), 404
        return send_from_directory(assets_dir, filename)

    def _run_prediction_pipeline() -> tuple[dict[str, Any], int]:
        """Validate upload, execute inference + Grad-CAM, and persist inspection record."""
        pred: FreshVisionPredictor = app.extensions["predictor"]
        db_path = app.config["DATABASE_PATH"]

        try:
            safe_filename, saved_path = validate_and_save_upload(
                request.files.get("image"),
                upload_dir=app.config["UPLOAD_DIR"],
                max_bytes=app.config["MAX_CONTENT_LENGTH"],
                allowed_extensions=app.config["ALLOWED_EXTENSIONS"],
            )
        except UploadValidationError as exc:
            return {"success": False, "error": str(exc)}, 400

        inspection_id = f"FV-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:6].upper()}"

        try:
            prediction = pred.predict_image(
                image_path=saved_path,
                inspection_id=inspection_id,
                generated_dir=app.config["GENERATED_DIR"],
            )
        except ModelNotReadyError as exc:
            if saved_path.exists():
                saved_path.unlink(missing_ok=True)
            return {"success": False, "error": str(exc)}, 503
        except Exception as exc:
            if saved_path.exists():
                saved_path.unlink(missing_ok=True)
            return {"success": False, "error": f"Failed to process image: {exc}"}, 500

        record = {
            **prediction,
            "original_filename": safe_filename,
            "stored_image_path": str(saved_path),
        }
        save_inspection(record, db_path=db_path)

        stored_record = get_inspection(inspection_id, db_path=db_path) or record
        enriched = _enrich_record(stored_record, app.config)
        enriched["visual_analysis"] = analyze_visual_features(saved_path)
        stats = get_dashboard_stats(db_path)
        if stats["latest_inspection"]:
            stats["latest_inspection"] = _enrich_record(stats["latest_inspection"], app.config)

        return {
            "success": True,
            "result": enriched,
            "stats": stats,
            "produce_breakdown": get_produce_breakdown(db_path),
        }, 200

    def _execute_clear_history() -> int:
        """Delete all inspection rows and associated image/PDF artifacts."""
        deleted_rows = clear_inspections(db_path=app.config["DATABASE_PATH"])
        for row in deleted_rows:
            for key in ("stored_image_path", "original_preview_path", "heatmap_path", "overlay_path"):
                file_path = row.get(key)
                if file_path:
                    try:
                        Path(file_path).unlink(missing_ok=True)
                    except OSError:
                        pass
            pdf_file = Path(app.config["PDF_REPORT_DIR"]) / f"{row['inspection_id']}_report.pdf"
            try:
                pdf_file.unlink(missing_ok=True)
            except OSError:
                pass
        return len(deleted_rows)

    @app.errorhandler(RequestEntityTooLarge)
    def handle_file_too_large(_err: RequestEntityTooLarge):
        max_mb = app.config["MAX_CONTENT_LENGTH"] / (1024 * 1024)
        message = f"Uploaded file exceeds maximum allowed size ({max_mb:.1f} MB)."
        if _wants_json_response():
            return jsonify({"success": False, "error": message}), 413
        flash(message, "danger")
        return redirect(url_for("index")), 413

    @app.route("/generated/<path:filename>")
    def serve_generated_file(filename: str):
        """Serve generated Grad-CAM and preview PNG artifacts securely."""
        generated_dir = Path(app.config["GENERATED_DIR"]).resolve()
        target = (generated_dir / filename).resolve()
        if not str(target).startswith(str(generated_dir)) or not target.is_file():
            return jsonify({"success": False, "error": "Artifact not found."}), 404
        return send_file(target)

    @app.route("/health", methods=["GET"])
    def health():
        """Return backend, database, and model readiness diagnostics."""
        pred: FreshVisionPredictor = app.extensions["predictor"]
        stats = get_dashboard_stats(app.config["DATABASE_PATH"])
        return jsonify(
            {
                "status": "ok",
                "app": Config.APP_NAME,
                "version": Config.APP_VERSION,
                "model_ready": pred.is_ready,
                "model_error": pred.load_error,
                "num_classes": len(pred.classes),
                "confidence_threshold": app.config["CONFIDENCE_THRESHOLD"],
                "total_inspections": stats["total_inspections"],
            }
        )

    @app.route("/", methods=["GET"])
    def index():
        """Render the FreshVision AI main inspection dashboard (React SPA or Jinja fallback)."""
        payload = _build_dashboard_payload(app)
        return _serve_spa_or_template(app, "index.html", **payload)

    @app.route("/about", methods=["GET"])
    def about():
        """Render project architecture, methodology, and measured evaluation metrics."""
        pred: FreshVisionPredictor = app.extensions["predictor"]
        eval_metrics = _load_evaluation_summary(Path(app.config["EVALUATION_DIR"]))
        return _serve_spa_or_template(
            app,
            "about.html",
            model_ready=pred.is_ready,
            classes=pred.classes,
            eval_metrics=eval_metrics,
        )

    @app.route("/predict", methods=["POST"])
    def predict():
        """Validate uploaded image, run EfficientNet-B0 inference + Grad-CAM, and store record."""
        payload, status_code = _run_prediction_pipeline()
        if _wants_json_response():
            return jsonify(payload), status_code

        if not payload["success"]:
            category = "warning" if status_code == 503 else "danger"
            flash(payload["error"], category)
            return redirect(url_for("index"))

        return render_template("result.html", result=payload["result"])

    @app.route("/inspection/<inspection_id>", methods=["GET"])
    @app.route("/results/<inspection_id>", methods=["GET"])
    def view_inspection(inspection_id: str):
        """Display a previously saved inspection result."""
        record = get_inspection(inspection_id, db_path=app.config["DATABASE_PATH"])
        if not record:
            flash(f"Inspection '{inspection_id}' was not found.", "warning")
            return redirect(url_for("history"))
        return _serve_spa_or_template(app, "result.html", result=_enrich_record(record, app.config))

    @app.route("/history", methods=["GET"])
    def history():
        """Display full inspection history and summary statistics."""
        db_path = app.config["DATABASE_PATH"]
        stats = get_dashboard_stats(db_path)
        records = [_enrich_record(r, app.config) for r in list_inspections(db_path=db_path)]
        return _serve_spa_or_template(app, "history.html", records=records, stats=stats)

    @app.route("/download/pdf/<inspection_id>", methods=["GET"])
    def download_pdf(inspection_id: str):
        """Generate and serve a downloadable ReportLab PDF inspection report."""
        record = get_inspection(inspection_id, db_path=app.config["DATABASE_PATH"])
        if not record:
            return jsonify({"success": False, "error": "Inspection record not found."}), 404

        pdf_path = Path(app.config["PDF_REPORT_DIR"]) / f"{inspection_id}_report.pdf"
        generate_pdf_report(record, output_path=pdf_path)
        return send_file(
            pdf_path,
            mimetype="application/pdf",
            as_attachment=True,
            download_name=f"FreshVision_Report_{inspection_id}.pdf",
        )

    @app.route("/download/csv", methods=["GET"])
    def download_csv():
        """Generate and serve inspection history as an Excel-compatible CSV."""
        records = list_inspections(db_path=app.config["DATABASE_PATH"])
        csv_path = Path(app.config["CSV_REPORT_DIR"]) / "freshvision_inspection_history.csv"
        generate_csv_report(records, output_path=csv_path)
        return send_file(
            csv_path,
            mimetype="text/csv; charset=utf-8",
            as_attachment=True,
            download_name="FreshVision_Inspection_History.csv",
        )

    @app.route("/clear-history", methods=["POST"])
    def clear_history():
        """Clear all inspection history records and clean up generated artifacts."""
        deleted_count = _execute_clear_history()

        if _wants_json_response():
            return jsonify({"success": True, "deleted_count": deleted_count}), 200

        flash(f"Cleared {deleted_count} inspection record(s) from history.", "success")
        return redirect(url_for("history"))

    # --- JSON REST API Endpoints for React.js Frontend ---

    @app.route("/api/dashboard", methods=["GET"])
    def api_dashboard():
        """Return live dashboard statistics, recent inspections, charts, and model readiness."""
        return jsonify({"success": True, **_build_dashboard_payload(app)}), 200

    @app.route("/api/predict", methods=["POST", "OPTIONS"])
    def api_predict():
        """Run EfficientNet-B0 inference + Grad-CAM and always respond with JSON."""
        if request.method == "OPTIONS":
            return ("", 204)
        payload, status_code = _run_prediction_pipeline()
        return jsonify(payload), status_code

    @app.route("/api/inspections", methods=["GET"])
    def api_list_inspections():
        """List inspection history with optional text search (`q`) and freshness (`condition`)."""
        db_path = app.config["DATABASE_PATH"]
        query_text = (request.args.get("q") or "").strip().lower()
        condition = (request.args.get("condition") or "all").strip().lower()

        records = [_enrich_record(r, app.config) for r in list_inspections(db_path=db_path)]
        if condition in {"fresh", "rotten"}:
            records = [r for r in records if r["freshness"].lower() == condition]
        if query_text:
            records = [
                r
                for r in records
                if query_text
                in f"{r['inspection_id']} {r['original_filename']} {r['produce_type']} {r['predicted_class']}".lower()
            ]

        stats = get_dashboard_stats(db_path)
        return jsonify({"success": True, "records": records, "stats": stats}), 200

    @app.route("/api/inspections/<inspection_id>", methods=["GET"])
    def api_get_inspection(inspection_id: str):
        """Return full enriched JSON details for one inspection ID."""
        record = get_inspection(inspection_id, db_path=app.config["DATABASE_PATH"])
        if not record:
            return jsonify({"success": False, "error": f"Inspection '{inspection_id}' was not found."}), 404
        return jsonify({"success": True, "result": _enrich_record(record, app.config)}), 200

    @app.route("/api/clear-history", methods=["POST", "OPTIONS"])
    def api_clear_history():
        """Delete all inspection history records via JSON API."""
        if request.method == "OPTIONS":
            return ("", 204)
        deleted_count = _execute_clear_history()
        return jsonify({"success": True, "deleted_count": deleted_count}), 200

    @app.route("/api/about", methods=["GET"])
    def api_about():
        """Return architecture info, discovered classes, and validated evaluation metrics."""
        pred: FreshVisionPredictor = app.extensions["predictor"]
        eval_dir = Path(app.config["EVALUATION_DIR"])
        eval_metrics = _load_evaluation_summary(eval_dir)
        artifacts = {}
        if eval_metrics:
            for key, fname in (("confusion_matrix_url", "confusion_matrix.png"), ("training_curves_url", "training_curves.png")):
                if (eval_dir / fname).is_file():
                    artifacts[key] = url_for("serve_evaluation_artifact", filename=fname)

        return jsonify(
            {
                "success": True,
                "model_ready": pred.is_ready,
                "model_error": pred.load_error,
                "classes": [
                    {
                        "index": c.index,
                        "raw_name": c.raw_name,
                        "display_name": c.display_name,
                        "produce_type": c.produce_type,
                        "freshness": c.freshness,
                    }
                    for c in pred.classes
                ],
                "evaluation_metrics": eval_metrics,
                "evaluation_artifacts": artifacts,
            }
        ), 200

    @app.route("/api/evaluation-artifacts/<path:filename>", methods=["GET"])
    def serve_evaluation_artifact(filename: str):
        """Serve saved evaluation plots (confusion matrix, training curves) securely."""
        eval_dir = Path(app.config["EVALUATION_DIR"]).resolve()
        target = (eval_dir / filename).resolve()
        if not str(target).startswith(str(eval_dir)) or not target.is_file():
            return jsonify({"success": False, "error": "Evaluation artifact not found."}), 404
        return send_file(target)

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host=Config.HOST, port=Config.PORT, debug=Config.DEBUG)
