"""SQLite persistence layer for FreshVision AI inspection records."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from config import Config


def _get_connection(db_path: Path | str = Config.DATABASE_PATH) -> sqlite3.Connection:
    """Open a SQLite connection with row factory enabled."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path | str = Config.DATABASE_PATH) -> None:
    """Create the inspections table if it does not already exist."""
    with _get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS inspections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                inspection_id TEXT UNIQUE NOT NULL,
                created_at TEXT NOT NULL,
                original_filename TEXT NOT NULL,
                stored_image_path TEXT NOT NULL,
                original_preview_path TEXT NOT NULL,
                heatmap_path TEXT NOT NULL,
                overlay_path TEXT NOT NULL,
                predicted_class TEXT NOT NULL,
                produce_type TEXT NOT NULL,
                freshness TEXT NOT NULL,
                confidence REAL NOT NULL,
                quality_status TEXT NOT NULL,
                is_uncertain INTEGER NOT NULL DEFAULT 0,
                uncertainty_warning TEXT,
                prediction_message TEXT,
                gradcam_explanation TEXT,
                top_predictions_json TEXT
            )
            """
        )
        existing_cols = {
            row["name"] for row in conn.execute("PRAGMA table_info(inspections)").fetchall()
        }
        for col_name in ("prediction_message", "gradcam_explanation"):
            if col_name not in existing_cols:
                conn.execute(f"ALTER TABLE inspections ADD COLUMN {col_name} TEXT")
        conn.commit()


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    """Convert a SQLite Row into a Python dictionary."""
    data = dict(row)
    data["is_uncertain"] = bool(data.get("is_uncertain", 0))
    raw_top = data.pop("top_predictions_json", None)
    try:
        data["top_predictions"] = json.loads(raw_top) if raw_top else []
    except json.JSONDecodeError:
        data["top_predictions"] = []
    return data


def save_inspection(
    record: dict[str, Any],
    db_path: Path | str = Config.DATABASE_PATH,
) -> dict[str, Any]:
    """Insert a completed inspection record into SQLite."""
    with _get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO inspections (
                inspection_id,
                created_at,
                original_filename,
                stored_image_path,
                original_preview_path,
                heatmap_path,
                overlay_path,
                predicted_class,
                produce_type,
                freshness,
                confidence,
                quality_status,
                is_uncertain,
                uncertainty_warning,
                prediction_message,
                gradcam_explanation,
                top_predictions_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["inspection_id"],
                record["timestamp"],
                record["original_filename"],
                record["stored_image_path"],
                record["original_preview_path"],
                record["heatmap_path"],
                record["overlay_path"],
                record["predicted_class"],
                record["produce_type"],
                record["freshness"],
                float(record["confidence"]),
                record["quality_status"],
                1 if record.get("is_uncertain") else 0,
                record.get("uncertainty_warning"),
                record.get("prediction_message"),
                record.get("gradcam_explanation"),
                json.dumps(record.get("top_predictions", [])),
            ),
        )
        conn.commit()
    return record


def get_inspection(
    inspection_id: str,
    db_path: Path | str = Config.DATABASE_PATH,
) -> dict[str, Any] | None:
    """Fetch a single inspection record by its unique inspection_id."""
    with _get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM inspections WHERE inspection_id = ?",
            (inspection_id,),
        ).fetchone()
    return _row_to_dict(row) if row else None


def list_inspections(
    db_path: Path | str = Config.DATABASE_PATH,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Return inspection records ordered from newest to oldest."""
    query = "SELECT * FROM inspections ORDER BY id DESC"
    params: tuple[Any, ...] = ()
    if limit is not None:
        query += " LIMIT ?"
        params = (int(limit),)

    with _get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_dict(row) for row in rows]


def get_dashboard_stats(db_path: Path | str = Config.DATABASE_PATH) -> dict[str, Any]:
    """Calculate live inspection summary statistics from SQLite."""
    with _get_connection(db_path) as conn:
        agg = conn.execute(
            """
            SELECT
                COUNT(*) AS total_inspections,
                SUM(CASE WHEN LOWER(freshness) = 'fresh' THEN 1 ELSE 0 END) AS fresh_count,
                SUM(CASE WHEN LOWER(freshness) = 'rotten' THEN 1 ELSE 0 END) AS rotten_count,
                SUM(CASE WHEN is_uncertain = 1 THEN 1 ELSE 0 END) AS uncertain_count
            FROM inspections
            """
        ).fetchone()
        latest_row = conn.execute(
            "SELECT * FROM inspections ORDER BY id DESC LIMIT 1"
        ).fetchone()

    return {
        "total_inspections": int(agg["total_inspections"] or 0),
        "fresh_count": int(agg["fresh_count"] or 0),
        "rotten_count": int(agg["rotten_count"] or 0),
        "uncertain_count": int(agg["uncertain_count"] or 0),
        "latest_inspection": _row_to_dict(latest_row) if latest_row else None,
    }


def get_produce_breakdown(db_path: Path | str = Config.DATABASE_PATH) -> list[dict[str, Any]]:
    """Aggregate Fresh and Rotten inspection counts grouped by produce type."""
    with _get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                produce_type,
                COUNT(*) AS total,
                SUM(CASE WHEN LOWER(freshness) = 'fresh' THEN 1 ELSE 0 END) AS fresh_count,
                SUM(CASE WHEN LOWER(freshness) = 'rotten' THEN 1 ELSE 0 END) AS rotten_count
            FROM inspections
            GROUP BY produce_type
            ORDER BY total DESC, produce_type ASC
            """
        ).fetchall()
    return [
        {
            "produce_type": row["produce_type"],
            "total": int(row["total"] or 0),
            "fresh_count": int(row["fresh_count"] or 0),
            "rotten_count": int(row["rotten_count"] or 0),
        }
        for row in rows
    ]


def clear_inspections(db_path: Path | str = Config.DATABASE_PATH) -> list[dict[str, Any]]:
    """Delete all inspection records and return deleted rows for optional file cleanup."""
    records = list_inspections(db_path=db_path)
    with _get_connection(db_path) as conn:
        conn.execute("DELETE FROM inspections")
        conn.commit()
    return records
