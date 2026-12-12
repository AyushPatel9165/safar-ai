# Safar AI

AI-powered travel search assistant for comparing flights, trains, buses, and hotels in one place.

## Live demo

- Frontend: `<add after deploy>`
- Backend API docs: `<add after deploy>/docs`

## Setup

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python generate_data.py
Copy-Item .env.example .env
python build_index.py
```

Set `GROQ_API_KEY` (or `LLM_API_KEY` + `LLM_BASE_URL` + `LLM_MODEL`) and `DUFFEL_API_KEY` in `.env`:

| Provider | `LLM_BASE_URL` |
| :--- | :--- |
| Groq (default) | `https://api.groq.com/openai/v1` |
| Cerebras | `https://api.cerebras.ai/v1` |
| Gemini | `https://generativelanguage.googleapis.com/v1beta/openai/` |

*(Check each provider's official docs for supported `LLM_MODEL` names.)*

## Run Locally

- **Backend:** `uvicorn api:app --reload` (API docs: `http://localhost:8000/docs`)
- **Frontend:**

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000` in your browser (Flights, Trains, Buses, and Hotels tabs). Port `8000` serves only the API and `/docs`.

- **Local CORS:** `.env.example` includes the supported localhost origins in `ALLOWED_ORIGINS`. If you change this value in `.env`, restart the backend.
- **Streamlit UI (optional):** `streamlit run app.py`
- **Evals:** `python evals/run_evals.py`
- **Docker:** `docker build -t safar-ai .` then `docker run --env-file .env -p 8000:8000 safar-ai`

## Deploy

Deploy in this order:

1. **Backend (Render):** Connect the repository using `render.yaml` (`runtime: python`, `healthCheckPath: /health`).
   - Build command: `pip install -r requirements.txt && python generate_data.py && python build_index.py`
   - Start command: `uvicorn api:app --host 0.0.0.0 --port $PORT`
   - Required env vars: `GROQ_API_KEY`, `GROQ_MODEL`, `DUFFEL_API_KEY`, `ALLOWED_ORIGINS`, `USE_REAL_TRAIN_API=false`, `RAPIDAPI_KEY` (optional).
   - `TRUST_XFF` defaults to false. Set it to `true` only behind a trusted reverse proxy that overwrites `X-Forwarded-For`.
2. **Frontend (Vercel):** Import the repository with **Root Directory** set to `frontend`, and set `NEXT_PUBLIC_API_URL` to your Render backend URL.
3. **Connect CORS:** Add your deployed Vercel URL (e.g. `https://your-app.vercel.app`) to `ALLOWED_ORIGINS` on Render and redeploy.

## Voice Input

- Click the **Speak your trip** mic button on the home page or the mic icon in the chat panel, speak your query, edit the transcript if needed, and click **Send**.
- **Browser support:** Works best in Google Chrome or Microsoft Edge (Web Speech API).
- **HTTPS / localhost:** Microphone access requires `http://localhost` or `HTTPS`.
- **Privacy:** Voice is processed by your browser's speech service.

## Official Travel Provider Links

- Bus/train chat requests keep missing trip details in the active chat session and ask only for the missing fields.
- AbhiBus and redBus have verified route/date deep links for Bhopal → Indore only. Other routes and IRCTC open official pages without pre-filled details; the UI discloses this and offers a copy-trip-details action.
- Scraped bus listing URLs are stored as `search_url`, not as individual-ticket `book_url` values.
- redBus uses `doj=DD-Mon-YYYY` for date prefill. Do NOT use `onward=` alone — it resets to the current date. `busType=Any` is intentionally omitted; `doj` + city IDs are sufficient as observed.

## Limitations

- Flights use Duffel test mode data and test orders (no real tickets or payments).
- Trains, buses, and hotels use generated sample data.
- Bookings reset when the server restarts; this is a demo.
- Free-tier backend instances sleep when idle and can take 30–60 seconds on the first request.
- Free-tier LLM providers enforce per-minute and daily rate limits.

## Roadmap

- [x] Flights search (Duffel test data)
- [x] Trains & buses search (local sample data)
- [x] Hotels search (local sample data)
- [x] RAG city guides
- [x] Guardrails (PII masking, input/output checks) & tool logging
- [x] Evals (`evals/run_evals.py`)
- [x] FastAPI backend, Next.js Web UI, Docker & Voice input
- [x] Booking flow (TEST/DEMO mode only)
- [ ] Real train/bus APIs
- [ ] Live payment gateway (Razorpay/Stripe)
