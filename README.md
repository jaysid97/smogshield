# SmogShield — Winter Smog & Urban Air Quality GenAI Assistant

> **Challenge Vertical:** Severe Winter Smog & Urban Air Pollution — Helping families and communities navigate winter smog with low-emission daily routines, indoor air quality (IAQ) hacks, sustainable alternatives, and transparent direct-impact explanations.

---

## 1. Chosen Vertical & Problem Statement

During severe winter smog and temperature-inversion episodes, urban families—especially households with children, elderly members, pregnant individuals, or respiratory conditions (asthma/COPD)—face hazardous PM2.5 levels both outdoors and indoors. General AQI apps show a single number without explaining **what to do hour-by-hour**, **how to clean indoor air on any budget**, or **how everyday choices reduce both personal exposure and neighborhood emissions**.

**SmogShield** solves this by combining live air-quality lookup, a deterministic exposure & emissions calculator, and Google Gemini GenAI into a lightweight, accessible web assistant.

---

## 2. Approach and Logic

SmogShield uses a **Hybrid Grounded-GenAI Architecture**:

1. **Context Ingestion (`app/models.py`)**:
   - Captures location (`city`), optional manual or live AQI/PM2.5, household size, vulnerable groups, home type, primary cooking fuel, commute mode, budget tier (`low`, `medium`, `high`), and whether the household already owns an air purifier.
2. **Live Air Quality Lookup (`app/aqi_service.py`)**:
   - Queries Open-Meteo's free Geocoding + Air Quality APIs (`us_aqi`, `pm2_5`) with a strict 4-second timeout.
   - Falls back gracefully to curated winter-smog regional baselines if offline or rate-limited.
3. **Deterministic Decision & Impact Engine (`app/engine.py`)**:
   - **Risk & Inversion Timing**: Classifies AQI into 6 EPA tiers and aligns routines to winter boundary-layer physics (avoiding 6:00–9:30 AM and 6:00–10:30 PM ground-level inversions; targeting 1:00–4:00 PM for brief cross-ventilation when appropriate).
   - **Budget-Tiered IAQ Hacks**: Recommends zero-cost sealing & wet-mopping, DIY Corsi-Rosenthal box fans (`$25–$40`) for low-budget households, or single-room "Clean-Air Safe Room" optimization if an air purifier is already owned.
   - **Quantified Direct Impact**: Computes:
     - Estimated indoor PM2.5 before vs. after (`µg/m³`) and `%` exposure reduction
     - Daily `kg CO₂e` saved and `g PM2.5` avoided from sustainable commute, cooking, and waste swaps
     - Clean-air hours gained per day
     - Community ripple effect (scaled to 50–100 neighboring households)
4. **GenAI Synthesis & Contextual Q&A (`app/genai_client.py`)**:
   - When `GEMINI_API_KEY` is set, calls Google Gemini (`gemini-2.5-flash` by default) with strict system instructions grounded in the deterministic impact numbers.
   - When `GEMINI_API_KEY` is not set (e.g., offline evaluation), seamlessly falls back to a built-in contextual reasoning engine so every feature works 100% out-of-the-box.

---

## 3. How the Solution Works

```text
User Context (City, Vulnerabilities, Fuel, Commute, Budget)
        │
        ▼
[Open-Meteo AQI API / Offline Winter Baseline]
        │
        ▼
[Deterministic Engine: Routines, IAQ Hacks, Swaps, Impact Math]
        │
        ▼
[Gemini GenAI (or Built-in Contextual Fallback)] ──► Accessible Web UI & REST API
```

### Key Endpoints (`app/main.py`)
- `GET /` — Serves the accessible single-page web application (`static/index.html`)
- `GET /api/health` — Service health check
- `GET /api/aqi?city=<name>` — Live or fallback US AQI & PM2.5 lookup
- `POST /api/plan` — Generates the full personalized routine, IAQ hacks, sustainable swaps, community actions, and quantified impact summary
- `POST /api/chat` — Answers natural-language follow-up questions grounded in the family's current AQI and profile

---

## 4. Assumptions Made

1. **Indoor Infiltration Factor**: Unmitigated winter urban homes are modeled with an indoor-to-outdoor PM2.5 infiltration factor of `0.65`, plus indoor source additions (`+85 µg/m³` for biomass/wood, `+14 µg/m³` for unvented gas, `+5 µg/m³` for electric/induction).
2. **Combined IAQ Reduction Cap**: Combining multiple IAQ interventions (draft sealing, wet mopping, zero-combustion rule, HEPA/Corsi-Rosenthal filtration) is modeled multiplicatively and conservatively capped at `85%` total reduction with a `4.0 µg/m³` floor.
3. **Diurnal Winter Inversion Pattern**: Assumes typical winter urban boundary-layer behavior where ground-level smog peaks during early morning and late evening, and partially disperses in early-to-mid afternoon.
4. **Medical Disclaimer**: SmogShield provides environmental-health and emission-reduction guidance, not clinical medical diagnoses.

---

## 5. Setup, Running & Testing

### Prerequisites
- Python 3.10+ (tested on Python 3.12)

### Install & Run Locally
```bash
pip install -r requirements.txt
# Optional: set GEMINI_API_KEY in .env or environment for live Gemini GenAI responses
uvicorn app.main:app --reload --port 8000
```
Open `http://127.0.0.1:8000` in your browser.

### Run Automated Tests
```bash
python -m unittest discover -s tests -v
```

---

## 6. Security, Efficiency & Accessibility Highlights

- **Security**: No hardcoded secrets (`GEMINI_API_KEY` via env var only), strict Pydantic v2 input validation, security headers middleware (`CSP`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`), and safe DOM rendering (`textContent` only—no `innerHTML` with user/AI output).
- **Efficiency**: Zero heavy frontend frameworks or `node_modules`; total repository size is **~140 KB** (well under the 10 MB limit).
- **Accessibility**: Semantic HTML5 landmarks, skip-to-content link, keyboard-accessible ARIA `tablist`/`tabpanel` controls, `aria-live="polite"` status regions, WCAG AA+ contrast, and `prefers-reduced-motion` support.
