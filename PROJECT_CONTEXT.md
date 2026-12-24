# AgroSense — Complete Technical Audit & Project Context (`PROJECT_CONTEXT.md`)

> **Audit Mode:** Strictly read-only technical audit. No existing source, configuration, or database files were modified, refactored, formatted, or deleted. Only this file (`PROJECT_CONTEXT.md`) was created.
>
> **Primary Source of Truth:** `Reference_Docs/AgroSense - Complete Build Guide.pdf` (25-page architecture & implementation blueprint) along with brand logo assets in `Reference_Docs/`. Where the **current codebase** diverges from the PDF blueprint, both are explicitly noted below.
>
> **Environment Note:** No `.env` file exists in the repository root. Zero secret values, API keys, passwords, or tokens are included in this document.

---

## 1. Project Overview & Tech Stack

### Core Purpose (Based on Code + `Reference_Docs`)
**AgroSense** is a monolithic Python Flask web application providing offline-resilient agricultural decision support:

1. **Module 1 — Plant Leaf Disease Screening (`routes/disease_routes.py`, `modules/disease_detector.py`):**
   - Screens Tomato and Potato leaf images across 6 classes (Healthy, Early Blight, Late Blight) using a MobileNetV2 transfer-learning Keras model.
   - Supports two workflows:
     - **Standard File Upload** (`POST /detect-disease`): JPG/JPEG/PNG up to 5 MB with Pillow `im.verify()`.
     - **Live Camera Scanner** (`POST /api/scan-leaf-frame`): WebRTC `getUserMedia` video stream posting cropped 224×224 JPEG blobs every 1.5s for in-memory (`io.BytesIO`) inference with no disk or database writes.
2. **Module 2 — Rule-Validated Fertilizer Advisor (`routes/fertilizer_routes.py`, `modules/fertilizer_advisor.py`, `modules/rule_engine.py`):**
   - Takes `Crop Type`, `Soil Type`, Nitrogen (`N`), Phosphorus (`P`), Potassium (`K`), and `Soil pH`.
   - Runs a Scikit-learn `Pipeline` (`ColumnTransformer` + `OneHotEncoder` + `RandomForestClassifier(n_estimators=150)`) wrapped by a deterministic Python agronomic rule engine returning `APPROVED`, `APPROVED_WITH_ADVISORY`, or `REJECTED`.
3. **Module 3 — Hybrid RAG AI Krishi Assistant (`routes/chatbot_routes.py`, `modules/chatbot_engine.py`):**
   - Floating chat drawer available on every page via `templates/base.html`.
   - Uses offline Scikit-learn `TfidfVectorizer` + cosine similarity over SQLite knowledge tables, with optional Google Gemini API synthesis (`google-genai`, model `gemini-3.5-flash-lite`) when `GEMINI_API_KEY` is configured.
   - Enforces non-chemical preventive care and blocks exact chemical/pesticide dosage prescriptions.
4. **Module 4 — Dashboard, History & Charts (`routes/main_routes.py`, `modules/visualizer.py`):**
   - Counts predictions and generates headless Matplotlib bar charts (`disease_summary.png`, `fertilizer_summary.png`) backed by SQLite (`database/smart_agri.db`).
5. **Unwired / Work-in-Progress Module — Market Price API (`routes/market_price_routes.py`, `modules/market_price_service.py`, `modules/agmarknet_csv_adapter.py`):**
   - Contains code for querying verified Madhya Pradesh mandi/Agmarknet prices and parsing CSV/TSV market files, but the blueprint is **not registered** in `app.py` and its database table does not exist yet.

### Tech Stack & Dependencies

| Layer | Technology / Package | Version / Spec (`requirements.txt` & observed) |
| --- | --- | --- |
| **Language & Runtime** | Python | Blueprint targets `3.10`/`3.11`; current host shell runs `Python 3.14.3` |
| **Web Framework** | `Flask` | `3.1.3` |
| **Deep Learning** | `tensorflow` | Unpinned in `requirements.txt` (loads `mobilenetv2_plant.keras`) |
| **Image Processing** | `pillow` | Unpinned in `requirements.txt` |
| **Numerical / Data** | `numpy`, `pandas`, `scipy` | `numpy==2.5.5`, `pandas` (unpinned), `scipy==1.18.1` |
| **Tabular ML & NLP** | `scikit-learn`, `joblib` | `scikit-learn==1.10.0`, `joblib` (unpinned) |
| **Charts** | `matplotlib` | Unpinned (`Agg` backend) |
| **Optional LLM SDK** | `google-genai` | `3.9.0` (`gemini-3.5-flash-lite` in `chatbot_engine.py`; PDF specifies `gemini-2.5-flash`) |
| **Document Utilities** | `python-docx`, `pypdf` | Unpinned in `requirements.txt` |
| **Database** | SQLite (`sqlite3`) | Stdlib; file at `database/smart_agri.db` |
| **Frontend** | HTML5, Jinja2, CSS3, Vanilla JS, Bootstrap 5.3.0 (CDN), Google Fonts (`Plus Jakarta Sans`) | Rendered server-side by Flask |

> **Version Compatibility Note:** Attempting to unpickle `saved_models/rf_fertilizer_model.pkl` with the host's global `scikit-learn 1.8.0` fails with `TypeError: __cinit__() takes exactly 3 positional arguments (4 given)`. It was serialized with `scikit-learn==1.10.0` (matching `requirements.txt`). Always use a dedicated virtual environment matching `requirements.txt`.

---

## 2. Complete File & Folder Map (Name-Wise)

### Full Repository Tree (Excluding `.git`, `venv`, `.venv`, `node_modules`, `__pycache__`, `dist`, `build`)

```text
AgroSense/
├── .gitignore
├── app.py
├── config.py
├── requirements.txt
├── database/
│   ├── db_manager.py
│   ├── seed_data.py
│   └── smart_agri.db
├── datasets/
│   └── fertilizer_prediction.csv
├── ml_training/
│   └── train_fertilizer_rf.py
├── modules/
│   ├── agmarknet_csv_adapter.py
│   ├── chatbot_engine.py
│   ├── disease_detector.py
│   ├── fertilizer_advisor.py
│   ├── market_price_service.py
│   ├── rule_engine.py
│   └── visualizer.py
├── Reference_Docs/
│   ├── AgroSense - Complete Build Guide.pdf
│   ├── AgroSense without bg.png
│   └── AgroSense.png
├── routes/
│   ├── chatbot_routes.py
│   ├── disease_routes.py
│   ├── fertilizer_routes.py
│   ├── main_routes.py
│   └── market_price_routes.py
├── saved_models/
│   ├── disease_class_names.json
│   ├── fertilizer_encoders.pkl
│   ├── mobilenetv2_plant.keras
│   └── rf_fertilizer_model.pkl
├── static/
│   ├── charts/
│   │   ├── disease_confusion_matrix.png
│   │   ├── disease_summary.png
│   │   ├── fertilizer_confusion_matrix.png
│   │   └── fertilizer_summary.png
│   ├── css/
│   │   └── style.css
│   ├── js/                          (empty directory)
│   └── uploads/
│       ├── e626a672-48b8-490d-8314-a70ff37153f4___RS_Erly.B_7467.JPG
│       ├── f1e20811-da4e-4f0f-b8ee-f325d90f6481___RS_HL_0084.JPG
│       ├── upload_20261212_125140_01aa27d2.jpg
│       ├── upload_20261212_125141_b9e24f06.jpg
│       ├── upload_20261212_125213_dbd8ad63.jpg
│       └── upload_f482cb70-826d-462b-8dc9-d5d173df65cd___GHLB2 Leaf 8562.JPG
└── templates/
    ├── about.html
    ├── base.html
    ├── dashboard.html
    ├── detect_disease.html
    ├── history.html
    ├── index.html
    ├── recommend_fertilizer.html
    └── result.html
```

### Detailed File & Folder Inventory

| Path | Size | Role & Exact Contents |
| --- | --- | --- |
| `.gitignore` | 77 B | Ignores `venv/`, `datasets/`, `__pycache__/`, `*.db`, and `static/uploads/*` (keeps `.gitkeep`). |
| `app.py` | 1,790 B | Flask entry point; configures app from `Config`, creates upload/chart dirs, calls `init_db()`, pre-loads MobileNetV2, Random Forest, and `AgroSenseChatbot`, registers `main_bp`, `disease_bp`, `fertilizer_bp`, `chatbot_bp`, registers HTTP 413 handler, runs on `127.0.0.1:5000` (`debug=True`). |
| `config.py` | 943 B | Defines `BASE_DIR` and `Config` class: `SECRET_KEY`, `GEMINI_API_KEY`, `MAX_CONTENT_LENGTH` (5 MB), `UPLOAD_FOLDER`, `CHARTS_FOLDER`, `DATABASE_PATH`, `DISEASE_MODEL_PATH`, `DISEASE_CLASSES_PATH`, `FERTILIZER_MODEL_PATH`, `FERTILIZER_ENCODERS_PATH`. |
| `requirements.txt` | 141 B | Python dependencies (`Flask==3.1.3`, `tensorflow`, `pillow`, `numpy==2.5.5`, `pandas`, `scikit-learn==1.10.0`, `scipy==1.18.1`, `matplotlib`, `joblib`, `google-genai==3.9.0`, `python-docx`, `pypdf`). |
| `Reference_Docs/AgroSense - Complete Build Guide.pdf` | 428 KB | **Main source-of-truth blueprint** (25 pages): architecture, 3-tier scope matrix, workflows, 7-table schema DDL, evaluation protocol, sample code, TC-01..TC-22 test matrix, demo script, viva Q&A. |
| `Reference_Docs/AgroSense.png` | 3.6 MB | Official AgroSense logo (with background). |
| `Reference_Docs/AgroSense without bg.png` | 974 KB | Official AgroSense logo (transparent background). |
| `database/db_manager.py` | 3,248 B | Defines `DB_PATH`, `get_db_connection()` (returns `sqlite3.Connection` with `sqlite3.Row`), `init_db()` (creates 6 tables), and `log_chat()`. |
| `database/seed_data.py` | 2,252 B | Calls `init_db()` and inserts 1 disease row (`Tomato_Early_blight`), 1 fertilizer row (`DAP`), and 3 government schemes (`PM-KISAN`, `PMFBY`, `SHC`). |
| `database/smart_agri.db` | 45 KB | Live SQLite database with 6 tables (see Section 4). |
| `datasets/fertilizer_prediction.csv` | 3,829 B | Training CSV: 1 header + 99 rows (`Temparature,Humidity ,Moisture,Soil Type,Crop Type,Nitrogen,Potassium,Phosphorous,Fertilizer Name`). |
| `ml_training/train_fertilizer_rf.py` | 2,065 B | Trains `Pipeline(ColumnTransformer(OneHotEncoder) -> RandomForestClassifier(150))` with stratified 80/20 split; saves `rf_fertilizer_model.pkl` and `fertilizer_encoders.pkl`. |
| `modules/disease_detector.py` | 1,798 B | `load_disease_model()`, `is_valid_image()`, `_prepare_tensor()`, `predict_leaf_pil()` (in-memory), `predict_leaf_disease()` (disk-backed). `LOW_CONFIDENCE = 0.60`. |
| `modules/fertilizer_advisor.py` | 334 B | `predict_fertilizer(model, crop, soil_type, n, p, k)` building a 1-row Pandas DataFrame with exact training column names. |
| `modules/rule_engine.py` | 956 B | `check_inputs(values, limits)` for bounds validation and `validate_fertilizer_recommendation()` returning `APPROVED`, `APPROVED_WITH_ADVISORY`, or `REJECTED`. |
| `modules/visualizer.py` | 1,681 B | Headless Matplotlib (`Agg`) generator for `static/charts/disease_summary.png` and `static/charts/fertilizer_summary.png`. |
| `modules/chatbot_engine.py` | 102.6 KB | Large (2,557 lines) `AgroSenseChatbot` hybrid RAG engine: local `.env` loader, TF-IDF over 8 SQLite tables, safety dosage blocker, vague-symptom prompt, greeting handler, farm-plan/advisory selector, mandi/e-NAM/MSP filters, optional Gemini synthesis (`gemini-3.5-flash-lite`), offline fallback formatter, evidence coverage checker, CLI `__main__` loop. |
| `modules/agmarknet_csv_adapter.py` | 5,026 B | CSV/TSV parser & normalizer for Madhya Pradesh Agmarknet market-price files (`normalize_header`, `map_headers`, `detect_delimiter`, `parse_date`, `parse_price`, `normalize_row`, `inspect_csv`). Marks rows `provenance_status: "unverified"`. |
| `modules/market_price_service.py` | 4,906 B | Queries verified rows from `market_prices` table (`get_latest_prices`, `format_price_response`). **Currently broken/unwired** (imports `DATABASE_PATH` instead of `DB_PATH`, table missing). |
| `routes/main_routes.py` | 1,413 B | Registered blueprint `main`: `/`, `/dashboard`, `/history`, `/about`. |
| `routes/disease_routes.py` | 3,459 B | Registered blueprint `disease`: `/detect-disease` (GET/POST), `/api/scan-leaf-frame` (POST). |
| `routes/fertilizer_routes.py` | 2,715 B | Registered blueprint `fertilizer`: `/recommend-fertilizer` (GET/POST). |
| `routes/chatbot_routes.py` | 2,843 B | Registered blueprint `chatbot`: `/api/chat` (POST). |
| `routes/market_price_routes.py` | 1,771 B | **Unregistered** blueprint `market_prices`: `/api/market-prices` (GET). |
| `saved_models/mobilenetv2_plant.keras` | 9.7 MB | Trained Keras MobileNetV2 model weights. |
| `saved_models/disease_class_names.json` | 287 B | Class index mapping (`0`–`5`) and `input_size: [224, 224]`. |
| `saved_models/rf_fertilizer_model.pkl` | 994 KB | Serialized Scikit-learn Random Forest pipeline (`scikit-learn==1.10.0`). |
| `saved_models/fertilizer_encoders.pkl` | 208 B | Dict of `supported_crops` (11) and `supported_soils` (5). |
| `static/charts/*.png` | 4 PNGs | `disease_summary.png`, `fertilizer_summary.png`, plus confusion matrices (`disease_confusion_matrix.png`, `fertilizer_confusion_matrix.png`). |
| `static/css/style.css` | 3,502 B | Green-and-white glassmorphic navbar, cards, buttons, forms, floating chat FAB & panel. |
| `static/js/` | empty | No JS files yet; client JS is currently inline in `base.html` and `detect_disease.html`. |
| `static/uploads/` | 6 JPGs | Existing uploaded leaf test images. |
| `templates/base.html` | 7,449 B | Base layout, navbar, Bootstrap 5.3.0 CDN, global floating AI Krishi Assistant drawer & inline chat JS. |
| `templates/index.html` | 558 B | Landing page with CTA to `/dashboard`. |
| `templates/dashboard.html` | 1,014 B | Disease & fertilizer counters + summary chart `<img>` tags. |
| `templates/detect_disease.html` | 4,721 B | Dual-tab upload form & WebRTC live camera scanner with inline JS polling `/api/scan-leaf-frame`. |
| `templates/recommend_fertilizer.html` | 3,032 B | Soil NPK, pH, crop, and soil type form. |
| `templates/result.html` | 2,640 B | Shared result page for `type == 'disease'` or fertilizer results. |
| `templates/history.html` | 1,742 B | Tables of `disease_predictions` and `fertilizer_records`. |
| `templates/about.html` | 598 B | Static project overview and disclaimer. |

### Files Referenced in `Reference_Docs` PDF That Are **Not Yet Present**
- `database/schema.sql`
- `ml_training/train_disease_mobilenetv2.ipynb`
- `ml_training/evaluate_models.py`
- `static/js/main.js`
- `static/images/logo.png` (currently referenced by `templates/base.html`!)
- `templates/413.html`

---

## 3. Backend Architecture & Complete API Contract

### Entry Point & Server Details
- **Entry point:** `app.py`
- **Framework:** Flask `3.1.3` with Blueprints
- **Host / Port / Mode:** `host='127.0.0.1'`, `port=5000`, `debug=True`
- **Upload Limit:** `MAX_CONTENT_LENGTH = 5 * 1024 * 1024` (5 MB); global `@app.errorhandler(413)` flashes an error and renders `detect_disease.html` with HTTP `413`.
- **Registered Blueprints:** `main_bp`, `disease_bp`, `fertilizer_bp`, `chatbot_bp`.
- **Unregistered Blueprint:** `market_price_bp` (exists in `routes/market_price_routes.py`, NOT registered in `app.py`).
- **Run Command:**
  ```powershell
  python app.py
  ```

### Complete Endpoint Reference

#### A. Page / HTML Routes (Registered)

| Method & Path | Blueprint | Auth | Request Format | Response |
| --- | --- | --- | --- | --- |
| `GET /` | `main` | None | None | `200 OK` HTML (`index.html`) |
| `GET /dashboard` | `main` | None | None | Regenerates `static/charts/disease_summary.png` & `fertilizer_summary.png`, returns `200 OK` HTML (`dashboard.html`) with `disease_count`, `fert_count`. |
| `GET /history` | `main` | None | None | `200 OK` HTML (`history.html`) with `disease_logs` (`disease_predictions` DESC) and `fert_logs` (`fertilizer_records` DESC). |
| `GET /about` | `main` | None | None | `200 OK` HTML (`about.html`) |
| `GET /detect-disease` | `disease` | None | None | `200 OK` HTML (`detect_disease.html`) |
| `POST /detect-disease` | `disease` | None | `multipart/form-data` with file field `leaf_image` (`.png`, `.jpg`, `.jpeg`, max 5 MB) | **Success:** Saves file to `static/uploads/upload_<YYYYMMDD_HHMMSS>_<8hex>.<ext>`, inserts 1 row into `disease_predictions`, returns `200 OK` HTML (`result.html` with `type='disease'`, `result`, `kb`, `image_url`).<br>**Errors:** Re-renders `detect_disease.html` (`200 OK`) with `error` context (missing/invalid/unloaded model) — **bug:** template does not display `{{ error }}`. Files > 5 MB return HTTP `413`. |
| `GET /recommend-fertilizer` | `fertilizer` | None | None | `200 OK` HTML (`recommend_fertilizer.html`) |
| `POST /recommend-fertilizer` | `fertilizer` | None | `application/x-www-form-urlencoded`: `crop` (str), `soil_type` (str), `n` (float, 0–140), `p` (float, 0–145), `k` (float, 0–205), `soil_ph` (float, 3.5–9.5) | **Success:** Predicts fertilizer via RF pipeline, runs rule engine, inserts 1 row into `fertilizer_records`, returns `200 OK` HTML (`result.html` with `type='fertilizer'`, `crop`, `soil`, `n`, `p`, `k`, `ph`, `pred_fert`, `validation`, `kb`).<br>**Errors:** Re-renders `recommend_fertilizer.html` (`200 OK`) with `error` string if non-numeric, out of bounds, or model not loaded. |

#### B. JSON API Endpoints (Registered)

##### 1. `POST /api/scan-leaf-frame` (`routes/disease_routes.py`)
- **Purpose:** Throttled live-camera frame inference purely in RAM (zero disk writes, zero SQLite inserts).
- **Auth:** None.
- **Request:** `multipart/form-data` with file field `frame` (JPEG/image blob, browser sends 224×224 JPEG every 1.5s).
- **Responses:**
  - `200 OK` (normal):
    ```json
    {
      "class_name": "Tomato_Early_blight",
      "confidence": 87.42,
      "low_confidence": false
    }
    ```
  - `200 OK` (model not loaded):
    ```json
    {
      "class_name": "Model Loading...",
      "confidence": 0.0,
      "low_confidence": true
    }
    ```
  - `400 Bad Request` (`frame` missing):
    ```json
    { "error": "No frame provided" }
    ```
  - `500 Internal Server Error`:
    ```json
    { "error": "<exception string>" }
    ```

##### 2. `POST /api/chat` (`routes/chatbot_routes.py`)
- **Purpose:** AI Krishi Assistant query handler. Checks hardcoded scheme keywords (`scheme`, `sheme`, `pm-kisan`, `pmfby`, `govt`, `government`) first against SQLite `gov_schemes` (returns HTML-formatted top 3 schemes); otherwise delegates to `current_app.chatbot.ask(user_message)`. Logs every turn to `chat_logs`.
- **Auth:** None.
- **Request:** `application/json`
  ```json
  { "message": "How to prevent Tomato Early Blight?" }
  ```
- **Responses:**
  - `200 OK`:
    ```json
    {
      "reply": "<plain text or HTML string>",
      "sources": "General | gov_schemes | <comma-joined titles>",
      "mode": "Offline KB | offline | gemini | conversation"
    }
    ```
    *(Note: `sources` is currently a **string**, not an array.)*
  - `400 Bad Request` (empty/whitespace message):
    ```json
    { "reply": "Please type a question before sending." }
    ```

#### C. JSON API Endpoint (Defined, **Not Registered** in `app.py`)

##### `GET /api/market-prices` (`routes/market_price_routes.py`)
- **Purpose:** Fetch verified Madhya Pradesh mandi/Agmarknet prices for the latest available `arrival_date`.
- **Auth:** None.
- **Query Params:**
  - `commodity` (required, string)
  - `state` (optional, default `"Madhya Pradesh"`)
  - `district` (optional, string)
  - `mandi` (optional, string)
  - `limit` (optional, integer `1`–`100`, default `20`)
- **Responses:**
  - `200 OK` (`status: "success"` or `"no_data"`):
    ```json
    {
      "status": "success",
      "commodity": "...",
      "state": "Madhya Pradesh",
      "latest_arrival_date": "YYYY-MM-DD",
      "data_age_days": 1,
      "freshness": "recent | aging | stale | unknown",
      "warning": null,
      "record_count": 0,
      "records": [ { "commodity": "...", "state": "...", "district": "...", "mandi_name": "...", "arrival_date": "...", "min_price": 0, "max_price": 0, "modal_price": 0, "unit": "...", "source_url": "...", "source_name": "...", "fetched_at": "...", "variety": "...", "grade": "...", "unit_verified": 1, "provenance_status": "verified" } ]
    }
    ```
  - `400 Bad Request` (`status: "invalid"`): missing `commodity`, non-integer `limit`, or `limit` outside `1`–`100`.
  - `500 Internal Server Error` (`status: "error"`): `{ "status": "error", "message": "Market price data is temporarily unavailable.", "records": [] }`.

#### D. Blueprint Endpoint Not Yet Implemented
- `POST /api/capture-leaf-scan` (specified in `Reference_Docs/AgroSense - Complete Build Guide.pdf` to save a live camera snapshot, insert 1 row into `disease_predictions`, and redirect to `/result/disease/<prediction_id>`).

---

## 4. Database Schema & Data Models

- **Engine:** SQLite (`database/smart_agri.db`), connected via `sqlite3.connect(...)` in `database/db_manager.py` (with `conn.row_factory = sqlite3.Row`). Note: `routes/main_routes.py`, `disease_routes.py`, `fertilizer_routes.py`, and `modules/visualizer.py` also open direct `sqlite3.connect(DB_PATH)` connections instead of consistently reusing `get_db_connection()`.
- **Migrations:** None (no Alembic/Flask-Migrate). Schema is initialized idempotently via `init_db()` (`CREATE TABLE IF NOT EXISTS ...`) on app startup.
- **Seed Script:** `database/seed_data.py` (run directly with `python database/seed_data.py`).
- **PRAGMA foreign_keys:** Not explicitly enabled in `get_db_connection()`.

### Actual Tables in `database/smart_agri.db` (6 Tables)

| Table | Row Count | Columns (Actual DB DDL) | Keys / Foreign Keys |
| --- | --- | --- | --- |
| `disease_information` | **1** (`Tomato_Early_blight` only) | `class_name TEXT`, `crop_name TEXT`, `title TEXT`, `symptoms TEXT`, `preventive_care TEXT`, `disclaimer TEXT` | PK: `class_name` |
| `fertilizer_information` | **1** (`DAP` only) | `fertilizer_name TEXT`, `nutrient_profile TEXT`, `suitable_crops TEXT`, `usage_notes TEXT`, `sustainability_note TEXT` | PK: `fertilizer_name` |
| `gov_schemes` | **3** (`PM-KISAN`, `PMFBY`, `SHC`) | `scheme_id INTEGER`, `scheme_code TEXT UNIQUE NOT NULL`, `scheme_name TEXT NOT NULL`, `category TEXT NOT NULL`, `benefits TEXT NOT NULL`, `eligibility TEXT NOT NULL`, `how_to_apply TEXT NOT NULL`, `official_portal TEXT NOT NULL` | PK: `scheme_id` (AUTOINCREMENT) |
| `disease_predictions` | **6** | `prediction_id INTEGER`, `user_id INTEGER`, `predicted_class TEXT`, `confidence REAL`, `image_name TEXT`, `created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP` | PK: `prediction_id` (AUTOINCREMENT); FK: `predicted_class` → `disease_information(class_name)` |
| `fertilizer_records` | **5** | `record_id INTEGER`, `user_id INTEGER`, `crop TEXT`, `soil_type TEXT`, `n REAL`, `p REAL`, `k REAL`, `soil_ph REAL`, `predicted_fertilizer TEXT`, `rule_status TEXT`, `explanation TEXT`, `created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP` | PK: `record_id` (AUTOINCREMENT); FK: `predicted_fertilizer` → `fertilizer_information(fertilizer_name)` |
| `chat_logs` | **2** | `chat_id INTEGER`, `user_message TEXT NOT NULL`, `bot_reply TEXT NOT NULL`, `matched_topic TEXT`, `engine_mode TEXT`, `created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP` | PK: `chat_id` (AUTOINCREMENT) |

### Tables Referenced by Code / Blueprint That Are **Missing** from `smart_agri.db`
- `users` (Tier 2 optional table in PDF blueprint)
- **Queried unconditionally by `modules/chatbot_engine.py` (`reload_knowledge_base()`):**
  - `agriculture_knowledge`
  - `mandi_information`
  - `enam_directory_listings`
  - `msp_information`
  - `farmer_services`
- **Queried by `modules/market_price_service.py`:**
  - `market_prices`

> **Impact:** When `app.py` initializes `AgroSenseChatbot(app.config['DATABASE_PATH'])`, `reload_knowledge_base()` throws `sqlite3.OperationalError: no such table: agriculture_knowledge`. `app.py` catches this and sets `app.chatbot = None`.

### Validation Rules (`modules/rule_engine.py` & `routes/fertilizer_routes.py`)
- Input bounds (`INPUT_LIMITS`): `N` in `[0, 140]`, `P` in `[0, 145]`, `K` in `[0, 205]`, `soil_ph` in `[3.5, 9.5]`.
- `validate_fertilizer_recommendation(crop, soil_ph, predicted_fert, kb_entry)`:
  - `soil_ph` outside `[3.5, 9.5]` → `REJECTED`.
  - `crop.lower()` not in `kb_entry['suitable_crops'].lower()` → adds agronomic warning flag.
  - `soil_ph < 5.5` or `soil_ph > 8.0` → adds extreme pH soil-testing flag.
  - Any flags → `APPROVED_WITH_ADVISORY`; no flags → `APPROVED`.

---

## 5. ML Model & Inference Pipeline

### Model 1 — Plant Leaf Disease Classification (MobileNetV2)
- **Files:**
  - Model weights: `saved_models/mobilenetv2_plant.keras` (9,718,508 B)
  - Class mapping: `saved_models/disease_class_names.json` (287 B)
  - Training notebook: Not present in repo (documented as Google Colab T4 GPU notebook in `Reference_Docs`).
- **Loading:** Loaded once at startup in `app.py` via `modules.disease_detector.load_disease_model(model_path, classes_path)`.
- **Preprocessing (`_prepare_tensor`):**
  1. Convert to `RGB` if `pil_img.mode != 'RGB'`.
  2. Resize to `(224, 224)` with `Image.Resampling.BILINEAR`.
  3. Convert to `np.float32` array, `np.expand_dims(..., axis=0)` → shape `(1, 224, 224, 3)`.
  4. Apply `tf.keras.applications.mobilenet_v2.preprocess_input(img_batch)` (scales pixels to `[-1.0, 1.0]`).
- **Supported Classes (`saved_models/disease_class_names.json`):**
  - `"0"`: `Potato___Early_blight`
  - `"1"`: `Potato___Late_blight`
  - `"2"`: `Potato___healthy`
  - `"3"`: `Tomato_Early_blight`
  - `"4"`: `Tomato_Late_blight`
  - `"5"`: `Tomato_healthy`
- **Raw Output:** Softmax vector of length 6 (`model.predict(tensor, verbose=0)[0]`).
- **Formatted Output (`predict_leaf_pil`):**
  ```json
  {
    "class_name": "<string label>",
    "confidence": 87.42,
    "low_confidence": false
  }
  ```
  - `confidence` is `round(float(probs[top_idx]) * 100, 2)`.
  - `low_confidence` is `true` when raw probability `< 0.60`.

### Model 2 — Fertilizer Recommendation (Random Forest Pipeline)
- **Files:**
  - Dataset: `datasets/fertilizer_prediction.csv` (99 rows, 9 columns).
  - Training script: `ml_training/train_fertilizer_rf.py`.
  - Saved pipeline: `saved_models/rf_fertilizer_model.pkl` (994,131 B).
  - Metadata: `saved_models/fertilizer_encoders.pkl` (208 B).
- **Pipeline Architecture (`ml_training/train_fertilizer_rf.py`):**
  - Stratified 80/20 `train_test_split(..., random_state=42, stratify=y)`.
  - `ColumnTransformer`: `OneHotEncoder(handle_unknown='ignore')` on `['Crop Type', 'Soil Type']`, `remainder='passthrough'` on numeric columns.
  - Estimator: `RandomForestClassifier(n_estimators=150, random_state=42)`.
- **Exact Input Features (`modules/fertilizer_advisor.py`):**
  - Single-row Pandas `DataFrame` with columns: `"Crop Type"` (str), `"Soil Type"` (str), `"Nitrogen"` (float), `"Phosphorous"` (float — note spelling), `"Potassium"` (float).
- **Supported Categories (from `saved_models/fertilizer_encoders.pkl`):**
  - `supported_crops`: `['Barley', 'Cotton', 'Ground Nuts', 'Maize', 'Millets', 'Oil seeds', 'Paddy', 'Pulses', 'Sugarcane', 'Tobacco', 'Wheat']`
  - `supported_soils`: `['Black', 'Clayey', 'Loamy', 'Red', 'Sandy']`
- **Target Classes (in `datasets/fertilizer_prediction.csv`):** `Urea`, `DAP`, `14-35-14`, `28-28`, `17-17-17`, `20-20`, `10-26-26`.
- **Output:** Single string label from `model.predict(row)[0]`, then validated by `rule_engine.validate_fertilizer_recommendation()`.

### Model 3 — Hybrid RAG Chatbot (`modules/chatbot_engine.py`)
- **Retriever:** `TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)` with cosine similarity (`SIMILARITY_THRESHOLD = 0.12`, `TOP_K = 3`).
- **Optional Generator:** `google.genai.Client` calling `gemini-3.5-flash-lite` with up to 30 retrieved documents (truncated to 65,000 chars).
- **Safety Layer (`handle_safety`):** Regex blocks pesticide/chemical/fungicide/insecticide/spray dosage requests (`<= 350` chars, respecting negation) and prompts follow-up questions for vague yellowing/wilting symptoms.

---

## 6. Auth, CORS, Middleware & Environment Variables

### Authentication & Authorization
- **Current state:** **None implemented.** No login routes, no session usage, no JWT/OAuth/API key checks. All routes and endpoints are publicly accessible. `user_id` columns in `disease_predictions` and `fertilizer_records` remain `NULL`.

### CORS Configuration
- **Current state:** **No CORS middleware configured.** `flask-cors` is not in `requirements.txt` and not imported anywhere.
- **Frontend Impact:** If a separate frontend origin (e.g., React/Vite on `http://localhost:3000` or `:5173`) calls Flask on `http://127.0.0.1:5000`, browsers will block requests unless either `flask-cors` is added or a dev proxy is configured.

### Environment Variables (NAMES ONLY — No Values)

| Variable Name | Referenced In | Purpose |
| --- | --- | --- |
| `SECRET_KEY` | `config.py` | Flask session/flash signing key (currently has a hardcoded fallback when unset). |
| `GEMINI_API_KEY` | `config.py`, `modules/chatbot_engine.py` | Optional Google Gemini API key for online RAG synthesis in `AgroSenseChatbot`. `chatbot_engine.py` also reads this from a local `.env` file via `load_local_env()`. |

---

## 7. Frontend Integration Notes & Current Gaps

### Bugs, Mismatches & Technical Debt Found During Audit

1. **Chatbot Fails to Load on Startup (`modules/chatbot_engine.py`):**
   - `reload_knowledge_base()` queries 5 tables (`agriculture_knowledge`, `mandi_information`, `enam_directory_listings`, `msp_information`, `farmer_services`) that do not exist in `database/smart_agri.db`.
   - Caught by `app.py` (`app.chatbot = None`), so non-scheme chatbot queries fall back to a generic static string.
2. **Incomplete Seed Data (`database/seed_data.py` & `database/smart_agri.db`):**
   - `disease_information` only has 1 of 6 disease classes (`Tomato_Early_blight`).
   - `fertilizer_information` only has 1 of 7 fertilizer categories (`DAP`).
   - `gov_schemes` only has 3 schemes (`PM-KISAN`, `PMFBY`, `SHC`), missing `KCC`, `PMKSY`, `PKVY`, `e-NAM` described in the PDF.
3. **Crop / Soil Form Mismatch (`templates/recommend_fertilizer.html` vs. `fertilizer_encoders.pkl`):**
   - Form lists `Tomato` and `Potato`, which are **not** in the Random Forest training dataset (handled silently by `OneHotEncoder(handle_unknown='ignore')`).
   - Form lists soil `Clay`, while dataset uses `Clayey`.
   - 9 of 11 supported crops (`Barley`, `Cotton`, `Ground Nuts`, `Millets`, `Oil seeds`, `Paddy`, `Pulses`, `Sugarcane`, `Tobacco`) and soil `Red` are missing from the UI dropdown.
4. **Missing Static Assets & CSS Variable Mismatches:**
   - `templates/base.html` references `static/images/logo.png`, which does not exist (`Reference_Docs/` holds `AgroSense.png` and `AgroSense without bg.png`).
   - `index.html`, `dashboard.html`, `history.html`, and `about.html` reference `var(--header-color)` and `.btn-custom`, which are undefined in `static/css/style.css`.
5. **Unwired Market Price Feature:**
   - `routes/market_price_routes.py` (`market_price_bp`) is not registered in `app.py`.
   - `modules/market_price_service.py` imports `DATABASE_PATH` from `database.db_manager` (which exports `DB_PATH`).
   - `market_prices` table is not created in `init_db()`.
6. **App Global vs. App Attribute Pattern:**
   - `app.py` stores `disease_model`, `disease_classes`, and `fert_model` as module-level globals rather than `app.*` attributes, forcing `disease_routes.py` and `fertilizer_routes.py` to import back from `app`.
7. **Error Display Gap on Disease Upload:**
   - `routes/disease_routes.py` and `app.py`'s `413` handler pass `error=...` to `detect_disease.html`, which never renders `{{ error }}`.
8. **Missing Endpoint from Blueprint:**
   - `POST /api/capture-leaf-scan` (live camera snapshot save + DB log + redirect) is not implemented yet.
9. **Chat Response Formatting & XSS Risk:**
   - `routes/chatbot_routes.py` returns raw HTML (`<strong>`, `<br>`, `<a>`) inside `reply` for scheme queries, and `templates/base.html` appends both user input and replies via `innerHTML` without escaping.
   - `sources` is returned as a string rather than a JSON array.
10. **CWD-Dependent Paths in `modules/visualizer.py`:**
    - Writes charts to relative `'static/charts/...'` instead of deriving paths from `BASE_DIR` / `Config.CHARTS_FOLDER`.
11. **No `flask-cors` & No REST JSON Variants for Disease/Fertilizer:**
    - `/detect-disease` and `/recommend-fertilizer` only return HTML pages (`render_template`), not JSON. A decoupled SPA frontend would need JSON endpoints or form-encoded handlers.
12. **Python / Scikit-learn Version Pinning:**
    - `requirements.txt` pins `scikit-learn==1.10.0`, `numpy==2.5.5`, `scipy==1.18.1`, while the global Python `3.14.3` environment has `scikit-learn 1.8.0` and fails to unpickle `rf_fertilizer_model.pkl`.

### Recommended Commands to Run & Verify Backend Locally

```powershell
# 1. Create and activate virtual environment (Python 3.10/3.11 recommended per Reference_Docs)
python -m venv venv
venv\Scripts\activate

# 2. Install pinned dependencies
pip install -r requirements.txt

# 3. Optional: set Gemini API key for online chatbot synthesis (leave unset for offline mode)
$env:GEMINI_API_KEY="YOUR_KEY_HERE"

# 4. Seed / verify SQLite DB (safe idempotent init)
python database/seed_data.py

# 5. Start Flask server
python app.py

# 6. Verify it is running (in a separate terminal)
Invoke-WebRequest http://127.0.0.1:5000/ | Select-Object StatusCode
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5000/api/chat `
  -ContentType "application/json" `
  -Body '{"message":"New government schemes"}'
```
