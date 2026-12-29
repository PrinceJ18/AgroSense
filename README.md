# AgroSense 🌱

**Smart Crop Health Screening, Rule-Validated Soil Fertilizer Advisory & AI Krishi Assistant**

AgroSense is an offline-resilient, full-stack agricultural decision-support web application built with **Python (Flask)**, **TensorFlow / Keras (MobileNetV2)**, **Scikit-learn (Random Forest & TF-IDF)**, and **SQLite**. It brings together dual-mode leaf disease screening, soil nutrient evaluation with deterministic agronomic guardrails, interactive dual-theme vector analytics, and verified Indian government farmer scheme guidance in a single responsive interface.

---

## ✨ Key Features

### 1. Dual-Mode Leaf Disease Screening
- **Standard Photo Upload (`POST /detect-disease`):** Validates `.jpg`, `.jpeg`, and `.png` images up to **5 MB** with byte-level Pillow integrity checks (`im.verify()`).
- **Live Camera Scanner (`POST /api/scan-leaf-frame`):** Uses WebRTC (`getUserMedia`) to stream cropped `224×224` JPEG frames every 1.5s for **in-memory (`io.BytesIO`) inference** with zero disk or database writes during live preview.
- **6 Supported Classes:** Detects **Early Blight**, **Late Blight**, and **Healthy** foliage across **Tomato** and **Potato** leaves.
- **Safety Confidence Threshold:** Predictions below **60%** confidence automatically display a clear amber warning recommending a clearer single-leaf photo.

### 2. Rule-Validated Soil Fertilizer Advisor
- **Synchronized Inputs & Sliders:** Configure Nitrogen (`N`: 0–140), Phosphorus (`P`: 0–145), Potassium (`K`: 0–205), and Soil pH (`3.5–9.5`) across **11 supported crops** and **5 soil types** (`Black`, `Clayey`, `Loamy`, `Red`, `Sandy`).
- **Interactive 5-Zone Soil pH Scale:** Real-time needle indicator showing Acidic Advisory (`< 5.5`), Optimal (`5.5–8.0`), Alkaline Advisory (`> 8.0`), and Outside Safe Range (`< 3.5` / `> 9.5`).
- **Deterministic Agronomic Guardrails:** Wraps the Random Forest pipeline (`Urea`, `DAP`, `14-35-14`, `28-28`, `17-17-17`, `20-20`, `10-26-26`) with a Python rule engine returning **`Approved`**, **`Approved with Advisory`**, or **`Outside Safe Range`**.

### 3. Interactive Dual-Theme Analytics Dashboard & History
- **Offline-Safe SVG Chart Engine:** Zero-dependency Vanilla JS + inline SVG charts powered by live read-only SQLite aggregations (`chart_data`) with floating viewport-clamped hover tooltips:
  - **Leaf Screening Mix** (interactive donut chart with dynamic center readout)
  - **Fertilizer Recommendations** (ranked horizontal bar chart)
  - **Activity Trend** (grouped bars by active recorded date)
  - **Screening Confidence Tiers** (`< 60%`, `60–79%`, `≥ 80%` with Min / Avg / Max)
  - **Soil pH & Safety Balance** (segmented distribution + status pills)
  - **Crop & Soil Coverage** breakdowns + **Recent Activity** feed
- **Saved History Filtering:** Instant client-side category pills (`All`, `Leaf Screenings`, `Soil Advisories`) and live keyword search with `Escape`-to-clear.
- **Seamless Light & Dark Mode:** Theme preference persists automatically via `localStorage`, and charts re-theme live via `MutationObserver` without reloading the page.

### 4. AI Krishi Assistant (Floating Chat Drawer)
- Accessible on every page via the floating drawer with safe `DOMParser` link rendering.
- Provides quick access to official Indian government farmer schemes (**PM-KISAN**, **PMFBY**, **Soil Health Card**) with clickable `https://` portals.
- Designed around offline **TF-IDF + cosine similarity** retrieval over SQLite, with **optional Google Gemini synthesis** (`google-genai`) when `GEMINI_API_KEY` is configured.
- Built-in safety layer emphasizing **non-chemical preventive care** and blocking exact chemical pesticide dosage prescriptions.

---

## 🛠️ Tech Stack

| Layer | Technology | Role |
| :--- | :--- | :--- |
| **Backend** | Python, Flask (Blueprints) | Routing, request validation, ML orchestration, Jinja2 SSR |
| **Deep Learning** | TensorFlow / Keras (`MobileNetV2`) | 6-class Tomato & Potato leaf disease classification |
| **Image Processing** | Pillow (`PIL`), NumPy | Byte verification, RGB standardization, `224×224` tensor prep |
| **Tabular ML & NLP** | Scikit-learn, Pandas, Joblib | `RandomForestClassifier` pipeline + `TfidfVectorizer` retriever |
| **Optional LLM** | Google GenAI SDK (`google-genai`) | Optional online response synthesis when `GEMINI_API_KEY` is set |
| **Database** | SQLite (`smart_agri.db`) | Portable relational storage for predictions, logs & knowledge base |
| **Frontend & Charts** | HTML5, CSS3, Bootstrap 5, Vanilla JS, SVG, WebRTC | Responsive dual-theme UI, live camera HUD & offline vector charts |
| **Production WSGI** | Gunicorn + Nginx *(recommended)* | Single-worker Linux deployment for ML memory efficiency |

---

## 🧠 Architecture & ML Pipeline

```text
Browser (Light/Dark UI + WebRTC + Offline SVG Charts)
                    │
                    ▼
          Flask Application (app.py)
   ┌────────────────┼───────────────────┐
   ▼                ▼                   ▼
Disease BP    Fertilizer BP         Chatbot BP
(MobileNetV2) (RF + Rule Engine)    (TF-IDF / Optional Gemini)
   │                │                   │
   └────────────────┴─────────┬─────────┘
                              ▼
                  SQLite (smart_agri.db)
```

1. **Leaf Disease Classifier (`mobilenetv2_plant.keras`):**
   - Preprocesses uploaded/captured images to RGB `224×224` float32 tensors scaled to `[-1.0, 1.0]` using `mobilenet_v2.preprocess_input`.
   - Flags `low_confidence = True` whenever the top softmax probability falls below `0.60`.
2. **Fertilizer Pipeline (`rf_fertilizer_model.pkl`):**
   - Scikit-learn `Pipeline` combining `ColumnTransformer` (`OneHotEncoder(handle_unknown='ignore')` on `Crop Type` and `Soil Type`) with `RandomForestClassifier(n_estimators=150, random_state=42)`.
   - Validated post-prediction by `modules/rule_engine.py` for agronomic pH and crop compatibility.

---

## 🔌 Routes & API Reference

| Method & Path | Description |
| :--- | :--- |
| `GET /` | Landing page with product preview and quick actions |
| `GET /dashboard` | Executive analytics dashboard with interactive SVG charts & Recent Activity |
| `GET /history` | Chronological screening & soil logs with client-side search & category pills |
| `GET /about` | Overview, 3-step workflow guide, and responsible-use notice |
| `GET /detect-disease` | Leaf upload drop-zone & live WebRTC camera scanner |
| `POST /detect-disease` | `multipart/form-data` (`leaf_image`, max 5 MB) → full screening report |
| `POST /api/scan-leaf-frame` | `multipart/form-data` (`frame`) → in-memory JSON `{ class_name, confidence, low_confidence }` |
| `GET /recommend-fertilizer` | Synchronized NPK/pH form with live 5-zone Soil pH Scale |
| `POST /recommend-fertilizer` | Predicts fertilizer + rule-engine validation → advisory report |
| `POST /api/chat` | JSON `{ "message": "..." }` → assistant reply, source & mode |

---

## 📂 Repository Structure

```text
AgroSense/
├── app.py                         # Flask entry point, model preloading & blueprints
├── config.py                      # Paths, upload limits & environment variable hooks
├── requirements.txt               # Pinned dependencies (incl. scikit-learn==1.10.0)
├── database/
│   ├── db_manager.py              # SQLite schema init & connection helper
│   └── seed_data.py               # Idempotent knowledge base & scheme seeder
├── modules/
│   ├── chatbot_engine.py          # TF-IDF retriever, safety layer & optional Gemini client
│   ├── disease_detector.py        # MobileNetV2 loading & image preprocessing
│   ├── fertilizer_advisor.py      # Random Forest pipeline inference wrapper
│   ├── rule_engine.py             # Deterministic soil pH & crop compatibility guardrails
│   └── visualizer.py              # Matplotlib summary chart generator
├── routes/
│   ├── main_routes.py             # Home, Dashboard analytics, History & About
│   ├── disease_routes.py          # Upload screening & RAM-only camera frame API
│   ├── fertilizer_routes.py       # Fertilizer prediction & advisory report route
│   └── chatbot_routes.py          # /api/chat endpoint & chat audit logging
├── saved_models/
│   ├── mobilenetv2_plant.keras    # Trained MobileNetV2 weights
│   ├── disease_class_names.json   # Ordered 6-class label mapping
│   ├── rf_fertilizer_model.pkl    # Serialized Random Forest pipeline
│   └── fertilizer_encoders.pkl    # Supported crops & soil types metadata
├── static/
│   ├── css/style.css              # Dual-theme design system & chart tokens
│   ├── js/
│   │   ├── theme-init.js          # Pre-paint theme loader
│   │   ├── main.js                # Upload/camera scanner, pH scale, history filter & chat
│   │   └── dashboard-charts.js    # Zero-dependency SVG chart engine & tooltips
│   └── images/                    # Brand assets
└── templates/                     # 8 responsive Jinja2 templates (base + 7 pages)
```

---

## 🚀 Quick Start (Local Development)

### Prerequisites
- A dedicated **virtual environment** matching `requirements.txt` is **strongly recommended**. *(The serialized `rf_fertilizer_model.pkl` requires `scikit-learn==1.10.0`—mismatched global versions will fail to unpickle the model.)*
- Python **3.10+** (verified on Python **3.14.3** with the pinned package versions).

### 1. Clone the Repository
```bash
git clone https://github.com/YOUR-USERNAME/YOUR-REPO.git
cd AgroSense
```

### 2. Create & Activate a Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Initialize Database Seed Data
```bash
python -m database.seed_data
```

### 5. Optional: Enable Online Gemini Synthesis
AgroSense runs offline out of the box. To enable optional Gemini synthesis in the assistant, set `GEMINI_API_KEY` before launching (never commit API keys):

**Windows (PowerShell):**
```powershell
$env:GEMINI_API_KEY="YOUR_KEY_HERE"
```

**macOS / Linux:**
```bash
export GEMINI_API_KEY="YOUR_KEY_HERE"
```

### 6. Run the Server
```bash
python app.py
```
Open **`http://127.0.0.1:5000`** in your browser.

*(Note: Live camera scanning works over `localhost` / `127.0.0.1` on desktop browsers. Mobile browsers require **HTTPS** for `getUserMedia()`, or can use the Upload Leaf Image tab directly.)*

---

## 🌐 Production Deployment Note

For cloud deployment (e.g., **AWS EC2 Ubuntu**, Linux VPS, or Docker), run AgroSense behind **Gunicorn** with a single worker (`--workers 1`) so TensorFlow loads into RAM once, and configure Nginx with `client_max_body_size 10M;` to support 5 MB leaf photo uploads:

```bash
pip install gunicorn
gunicorn --workers 1 --timeout 120 --bind 127.0.0.1:5000 app:app
```

---

## ⚖️ Responsible Use Notice

AgroSense provides **preliminary educational crop health screening and soil-nutrient guidance** using non-chemical preventive care only.
- It does **not** prescribe chemical pesticide dosages, brand mixtures, or spray schedules.
- It does **not** replace certified laboratory soil testing or consultation with a local agriculture officer or **Krishi Vigyan Kendra (KVK)** agronomist.