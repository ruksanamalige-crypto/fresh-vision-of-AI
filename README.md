# FreshVision AI — Intelligent Food Freshness Detection & Quality Inspection System

## Abstract
**FreshVision AI** is an end-to-end computer vision and explainable AI web application designed to automate fruit and vegetable quality inspection. Using an ImageNet-pretrained **EfficientNet-B0** convolutional neural network fine-tuned across 20 produce freshness categories (10 produce types in Fresh and Rotten conditions), the system identifies the produce item, classifies its visual freshness condition, computes prediction confidence scores, visualizes influential image regions via **Grad-CAM**, stores persistent audit trails in **SQLite**, and exports **ReportLab PDF** and **Excel-compatible CSV** inspection reports through a responsive **Flask + Bootstrap 5** dashboard.

---

## Problem Statement
Manual visual sorting and freshness grading in agricultural supply chains, cold storage warehouses, and retail produce distribution is slow, subjective, and inconsistent across inspectors. Furthermore, black-box deep learning classifiers often lack visual interpretability, making quality assurance teams hesitant to trust automated decisions without knowing *which* surface regions drove a prediction.

## Objectives
1. Automatically inspect produce datasets and map class folders (supporting both `train/validation/test` splits and raw class-folder layouts).
2. Train a two-stage **EfficientNet-B0** classifier (frozen transfer learning followed by low-learning-rate fine-tuning) with reproducible seeds and spoilage-preserving augmentation.
3. Evaluate trained weights on an independent test split using accuracy, weighted/macro precision, recall, F1-score, classification report, confusion matrix, and training curves.
4. Generate **Grad-CAM** visual explanations via TensorFlow `GradientTape` and OpenCV colormap overlays.
5. Deliver an integrated Flask backend with strict image upload validation, SQLite history persistence, downloadable PDF/CSV reports, and a modern SaaS-grade dashboard.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Deep Learning & CV** | Python 3.10+, TensorFlow, Keras, EfficientNet-B0, OpenCV, Pillow, NumPy |
| **Explainable AI** | Grad-CAM (`tf.GradientTape`), OpenCV `COLORMAP_JET`, Matplotlib |
| **Evaluation & Metrics** | Scikit-learn, Pandas, Matplotlib, Seaborn |
| **Backend & Storage** | Flask REST API, Werkzeug, SQLite3 |
| **Frontend UI** | React.js 18, Vite, Tailwind CSS, React Router, Lucide Icons (with Jinja2 fallback) |
| **Report Export** | ReportLab (PDF), Pandas (`utf-8-sig` CSV) |
| **Testing** | Pytest |

---

## System Architecture Diagram

```mermaid
flowchart TB
    User["User / Quality Inspector (Browser)"] -->|Upload JPG/PNG| FlaskApp["Flask Web Server (app.py)"]
    FlaskApp --> Validator["Upload Validator (utils/validators.py)"]
    Validator -->|Valid 224x224 RGB| Predictor["FreshVisionPredictor (model/predict.py)"]
    Predictor --> Model["EfficientNet-B0 (.keras)"]
    Predictor --> GradCAM["Grad-CAM GradientTape (model/gradcam.py)"]
    Predictor --> DB["SQLite Database (database/inspections.db)"]
    DB --> Reports["Report Generators (utils/reports.py)"]
    Reports --> PDF["ReportLab PDF"]
    Reports --> CSV["Pandas CSV"]
    FlaskApp -->|JSON / HTML + Visuals| User
```

## Data Flow Diagram

```mermaid
flowchart LR
    A["Uploaded Image"] --> B["Extension, Size & PIL Integrity Check"]
    B --> C["RGB Resize (224x224) + EfficientNet Preprocess"]
    C --> D["EfficientNet-B0 Softmax Inference"]
    C --> E["GradientTape Feature Map Gradients"]
    D --> F["Produce Type, Freshness, Confidence & Quality Status"]
    E --> G["Normalized Heatmap + OpenCV Overlay"]
    F --> H["SQLite Inspection Record"]
    G --> H
    H --> I["Dashboard UI / PDF Report / CSV Export"]
```

## Use Case Diagram

```mermaid
flowchart LR
    Inspector(("Quality Inspector"))
    Admin(("ML Engineer / Admin"))

    Inspector --> UC1["Upload Produce Image"]
    Inspector --> UC2["View Freshness & Confidence"]
    Inspector --> UC3["Inspect Grad-CAM Overlay"]
    Inspector --> UC4["Download PDF / CSV Report"]
    Inspector --> UC5["Browse & Clear Inspection History"]

    Admin --> UC6["Inspect Dataset Classes"]
    Admin --> UC7["Train & Fine-Tune EfficientNet-B0"]
    Admin --> UC8["Evaluate Test Metrics & Confusion Matrix"]
```

## Application Workflow

```mermaid
flowchart TD
    Start(["Start Flask App"]) --> LoadModel{"best_model.keras exists?"}
    LoadModel -->|Yes| Ready["Load Model & class_names.json Once"]
    LoadModel -->|No| Warn["Display Training Required Banner (HTTP 503 on /predict)"]
    Ready --> Upload["User Uploads Image via Drag-and-Drop"]
    Upload --> Validate{"Valid JPG/PNG <= 10MB?"}
    Validate -->|No| Err["Return HTTP 400 Validation Error"]
    Validate -->|Yes| Infer["Run Prediction + Grad-CAM"]
    Infer --> Save["Save Record to SQLite & Artifacts to static/generated"]
    Save --> Display["Render Results, Confidence Chart & Grad-CAM Comparison"]
    Display --> Export["Optional: Download PDF or Export CSV"]
```

---

## Dataset Requirements & Automatic Class Mapping
The expected 20-class dataset spans 10 produce types in Fresh and Rotten conditions:
- **Fruits:** Apple, Banana, Orange, Mango, Grape
- **Vegetables:** Tomato, Potato, Carrot, Cucumber, Bell Pepper

`model/dataset_utils.py` automatically inspects `dataset/` and supports:
1. **Split directory layout:** `dataset/train/<class>/`, `dataset/validation/<class>/`, `dataset/test/<class>/`
2. **Class-folder layout:** `dataset/<class>/` (automatically stratified-split into train, validation, and test sets using `RANDOM_SEED = 42`).

Run dataset inspection anytime with:
```bash
python -m model.dataset_utils --inspect
```

---

## Model Architecture & Two-Stage Training

```text
Input Image (224 x 224 x 3 RGB)
  -> [Training Only] Subtle Augmentation (Flip, Rotation, Zoom, Translation, Brightness, Contrast)
  -> EfficientNet-B0 Backbone (ImageNet weights, include_top=False)
  -> GlobalAveragePooling2D
  -> BatchNormalization
  -> Dropout (0.3)
  -> Dense (256, ReLU)
  -> Dropout (0.15)
  -> Dense (N_classes, Softmax)
```

1. **Stage 1 (Transfer Learning):** EfficientNet-B0 backbone frozen; custom head trained with `Adam(lr=1e-3)` and `SparseCategoricalCrossentropy`.
2. **Stage 2 (Fine-Tuning):** Top 30 backbone layers unfrozen (with `BatchNormalization` layers kept frozen for stability) and trained with `Adam(lr=1e-5)`.
3. **Callbacks:** `ModelCheckpoint` (`model/best_model.keras`), `EarlyStopping`, `ReduceLROnPlateau`, and `CSVLogger` (`model/training_history.csv`).

---

## Grad-CAM Explainable AI
`model/gradcam.py` uses `tf.GradientTape` to compute gradients of the predicted class logit with respect to the last 4D convolutional feature map (`top_conv` / `top_activation`) of EfficientNet-B0, applies channel-wise global average pooling, passes through ReLU, normalizes to `[0, 1]`, resizes to the image dimensions, applies `cv2.COLORMAP_JET`, and blends an overlay onto the original RGB image.

> **Important Note:** Grad-CAM highlights visual regions influencing the model's prediction; it is an interpretability aid rather than proof of microbiological food safety. Likewise, softmax confidence is not a calibrated probability of safety.

---

## Project Structure

```text
FreshVision-AI/
├── app.py                              # Flask application factory, REST API & SPA server
├── config.py                           # Central configuration & thresholds
├── requirements.txt                    # Python dependencies
├── README.md                           # Project documentation
├── .env.example                        # Environment variable template
├── frontend/                           # React.js + Tailwind CSS SPA
│   ├── package.json                    # Vite, React 18, Tailwind CSS, Lucide
│   ├── vite.config.js                  # Dev proxy to Flask (:5000)
│   └── src/
│       ├── api.js                      # Backend REST client
│       ├── components/                 # SidebarLayout, UploadDropzone, GradCamPanel, Charts
│       └── pages/                      # DashboardPage, ResultPage, HistoryPage, AboutPage
├── model/
│   ├── dataset_utils.py                # Dataset inspection, mapping & tf.data loader
│   ├── model_architecture.py           # EfficientNet-B0 + augmentation + fine-tuning
│   ├── train.py                        # Two-stage training pipeline
│   ├── evaluate.py                     # Scikit-learn metrics & matplotlib plots
│   ├── gradcam.py                      # TensorFlow GradientTape Grad-CAM
│   └── predict.py                      # Reusable prediction + quality status service
├── database/
│   └── db.py                           # SQLite CRUD & live dashboard stats
├── utils/
│   ├── validators.py                   # Secure upload & PIL integrity verification
│   └── reports.py                      # ReportLab PDF & Pandas CSV generators
├── templates/                          # Bootstrap 5 Jinja2 templates
├── static/
│   ├── css/style.css                   # Forest & Lime enterprise dashboard styling
│   ├── js/script.js                    # Drag-drop, AJAX inference, Chart.js & filters
│   └── generated/                      # Runtime Grad-CAM & preview PNGs
├── reports/
│   ├── pdf/                            # Generated PDF reports
│   ├── csv/                            # Exported CSV files
│   └── evaluation/                     # Confusion matrix, curves & metrics JSON
├── notebooks/
│   └── FreshVision_AI_Training.ipynb   # Colab / Jupyter training notebook
└── tests/                              # Pytest unit & integration tests
```

---

## Installation & Execution Steps

### 1. Environment Setup (Python 3.10+)
```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Prepare Dataset
Place your 20-class produce dataset under `dataset/` (either `dataset/train/<class>/...` or `dataset/<class>/...`), then inspect it:
```bash
python -m model.dataset_utils --inspect
```

### 3. Train & Evaluate the Model
```bash
python -m model.train --stage1-epochs 15 --stage2-epochs 15 --batch-size 32
```
To re-run evaluation independently:
```bash
python -m model.evaluate
```
This saves `model/best_model.keras`, `model/class_names.json`, `model/training_history.csv`, and evaluation artifacts in `reports/evaluation/`.

### 4. Build & Start the React.js + Flask Application

**Option A — Single-Server Production Mode (Flask serves built React bundle):**
```bash
cd frontend
npm install
npm run build
cd ..
python app.py
```
Open `http://127.0.0.1:5000` in your browser.

**Option B — Two-Terminal Development Mode (Vite HMR + Flask API):**
```bash
# Terminal 1 (Flask Backend on :5000)
python app.py

# Terminal 2 (React + Tailwind Dev Server on :5173)
cd frontend
npm install
npm run dev
```
Open `http://127.0.0.1:5173` in your browser.

---

## Testing Procedure
Run the automated test suite using Pytest:
```bash
pytest -v
```
Covered test modules:
- `tests/test_upload.py`: Valid JPG/PNG uploads, path sanitization, rejection of invalid extensions, 0-byte files, oversized files, and corrupted payloads.
- `tests/test_prediction.py`: Class label parsing, dataset auto-splitting, missing dataset/model errors, quality status thresholds, EfficientNet-B0 forward pass, and Grad-CAM generation.
- `tests/test_reports.py`: SQLite CRUD, dashboard stats, ReportLab PDF verification, and Pandas CSV export verification.
- `tests/test_routes.py`: End-to-end Flask `/`, `/about`, `/history`, `/health`, `/predict`, `/download/pdf/<id>`, `/download/csv`, and `/clear-history`.

---

## Optional Cloud Deployment (GCP Cloud Run & Vertex AI)
Local execution via `python app.py` requires no cloud setup. For optional cloud scaling:
- **Vertex AI:** Run `notebooks/FreshVision_AI_Training.ipynb` or `model/train.py` on a Vertex AI Workbench / Custom Training GPU job and export `best_model.keras` + `class_names.json`.
- **Cloud Run:** Containerize with a `Dockerfile` running `gunicorn --bind :$PORT app:app` and mount or bundle the trained `model/` artifacts.

---

## Limitations & Future Enhancements
- **Current Limitations:** Predictions depend on the visual distribution and lighting conditions of the training dataset; internal spoilage without external visual symptoms cannot be detected from RGB images alone.
- **Future Enhancements:** Multi-object detection (YOLO + classification per item), live webcam/RTSP conveyor belt streaming, temperature/humidity IoT sensor fusion, and calibrated uncertainty estimation (temperature scaling).

---

## Troubleshooting
- **Python not found on Windows:** Install Python 3.10 or 3.11 from python.org (check *"Add Python to PATH"*) and recreate `.venv`.
- **`ModelNotReadyError` (HTTP 503 on `/predict`):** Ensure `model/best_model.keras` and `model/class_names.json` exist by running `python -m model.train`.
- **`DatasetNotFoundError`:** Verify that `dataset/` contains image subdirectories (`Fresh Apple`, `Rotten Apple`, etc.) or `train/`, `validation/`, `test/` folders.
- **Out of Memory during training:** Reduce batch size via `--batch-size 16` or `--batch-size 8`.
