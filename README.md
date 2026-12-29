# AgroSense

AgroSense is a lightweight web application for preliminary crop leaf health screening, soil fertilizer guidance, and Indian government farmer scheme information—with built-in Light and Dark mode support.

## Key Features

- **Leaf Disease Screening:** Upload a JPG or PNG leaf photo (up to 5 MB) or use the live camera scanner to check Tomato and Potato leaves for Early Blight, Late Blight, or healthy foliage. Low-confidence results (below 60%) show a clear warning advising a clearer single-leaf photo.
- **Soil Fertilizer Advisor:** Enter your crop, soil type (11 supported crops, 5 soil types), Nitrogen (N), Phosphorus (P), Potassium (K), and Soil pH using synchronized numeric inputs and range sliders—complete with an interactive 5-zone Soil pH Scale and automatic soil-safety advisories.
- **Activity Dashboard & History:** Monitor live screening totals with interactive, theme-adaptive vector charts—including a Leaf Screening Mix donut, ranked Fertilizer Recommendations, Activity Trend by recorded date, Screening Confidence tiers, Soil pH Safety zones, Crop & Soil coverage, and a Recent Activity feed—alongside saved logs with instant category filtering (`All`, `Leaf Screenings`, `Soil Advisories`) and live keyword search.
- **AI Krishi Assistant:** Access quick guidance on central government agricultural schemes and non-chemical crop care from the floating chat drawer on any page.
- **Light & Dark Mode:** Switch seamlessly between Light and Dark themes from the top navigation bar; your preference is saved automatically.

## Quick Start

### Prerequisites
- Python **3.10+** (recommended: Python 3.10 or 3.11)

### 1. Create & Activate a Virtual Environment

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

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Optional: Configure Online Assistant Key
AgroSense works offline out of the box. To enable optional Gemini synthesis in the assistant, set `GEMINI_API_KEY` before launching:

**Windows (PowerShell):**
```powershell
$env:GEMINI_API_KEY="YOUR_KEY_HERE"
```

**macOS / Linux:**
```bash
export GEMINI_API_KEY="YOUR_KEY_HERE"
```

### 4. Run the Application
```bash
python app.py
```
Open **`http://127.0.0.1:5000`** in your browser.

*(Note: Live camera access works over `localhost` / `127.0.0.1` on desktop browsers. Mobile devices require HTTPS or can use the Upload Leaf Image tab.)*

## Responsible Use Notice

AgroSense provides preliminary educational crop screening and soil-nutrient guidance using non-chemical preventive care only. It does **not** prescribe chemical pesticide dosages, brand mixtures, or spray schedules, and it does **not** replace certified laboratory soil testing or consultation with a local Krishi Vigyan Kendra (KVK) agronomist.
