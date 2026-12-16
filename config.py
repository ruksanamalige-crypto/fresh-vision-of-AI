"""Central configuration for FreshVision AI."""

import os
from pathlib import Path


class Config:
    """Application configuration with environment variable overrides."""

    APP_NAME = "FreshVision AI"
    APP_SUBTITLE = "Intelligent Food Freshness Detection and Quality Inspection System"
    APP_VERSION = "1.0.0"

    BASE_DIR = Path(__file__).resolve().parent

    # Dataset paths
    DATASET_DIR = Path(os.getenv("FRESHVISION_DATASET_DIR", BASE_DIR / "dataset"))

    # Model artifacts
    MODEL_DIR = BASE_DIR / "model"
    MODEL_PATH = Path(os.getenv("FRESHVISION_MODEL_PATH", MODEL_DIR / "best_model.keras"))
    CLASS_NAMES_PATH = Path(os.getenv("FRESHVISION_CLASS_NAMES_PATH", MODEL_DIR / "class_names.json"))
    TRAINING_HISTORY_PATH = MODEL_DIR / "training_history.csv"

    # Reports and outputs
    REPORTS_DIR = BASE_DIR / "reports"
    PDF_REPORT_DIR = REPORTS_DIR / "pdf"
    CSV_REPORT_DIR = REPORTS_DIR / "csv"
    EVALUATION_DIR = REPORTS_DIR / "evaluation"

    # Runtime storage
    UPLOAD_DIR = BASE_DIR / "uploads"
    GENERATED_DIR = BASE_DIR / "static" / "generated"
    FRONTEND_DIST_DIR = Path(os.getenv("FRESHVISION_FRONTEND_DIST", BASE_DIR / "frontend" / "dist"))
    DATABASE_PATH = Path(os.getenv("FRESHVISION_DB_PATH", BASE_DIR / "database" / "inspections.db"))

    # Model hyperparameters & preprocessing
    IMG_HEIGHT = 224
    IMG_WIDTH = 224
    IMG_CHANNELS = 3
    IMG_SIZE = (IMG_HEIGHT, IMG_WIDTH)
    BATCH_SIZE = int(os.getenv("FRESHVISION_BATCH_SIZE", "32"))
    RANDOM_SEED = int(os.getenv("FRESHVISION_SEED", "42"))
    VALIDATION_SPLIT = 0.15
    TEST_SPLIT = 0.15

    # Training defaults
    STAGE1_EPOCHS = int(os.getenv("FRESHVISION_STAGE1_EPOCHS", "15"))
    STAGE2_EPOCHS = int(os.getenv("FRESHVISION_STAGE2_EPOCHS", "15"))
    STAGE1_LR = float(os.getenv("FRESHVISION_STAGE1_LR", "1e-3"))
    STAGE2_LR = float(os.getenv("FRESHVISION_STAGE2_LR", "1e-5"))
    UNFREEZE_TOP_LAYERS = int(os.getenv("FRESHVISION_UNFREEZE_LAYERS", "30"))
    DROPOUT_RATE = 0.3

    # Inference settings
    CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.60"))

    # Upload validation & Flask settings
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))  # 10 MB
    ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}
    ALLOWED_PIL_FORMATS = {"JPEG", "PNG"}
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "freshvision-ai-dev-secret-change-in-prod")
    HOST = os.getenv("HOST", "127.0.0.1")
    PORT = int(os.getenv("PORT", "5000"))
    DEBUG = os.getenv("FLASK_DEBUG", "false").lower() == "true"

    @classmethod
    def ensure_directories(cls) -> None:
        """Create required runtime directories if they do not exist."""
        for directory in (
            cls.MODEL_DIR,
            cls.DATASET_DIR,
            cls.REPORTS_DIR,
            cls.PDF_REPORT_DIR,
            cls.CSV_REPORT_DIR,
            cls.EVALUATION_DIR,
            cls.UPLOAD_DIR,
            cls.GENERATED_DIR,
            cls.DATABASE_PATH.parent,
        ):
            directory.mkdir(parents=True, exist_ok=True)
