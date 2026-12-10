# Safar AI

Hinglish travel agent that compares flight, train, and bus options from one prompt.

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python generate_data.py
Copy-Item .env.example .env
python build_index.py
```

`.env` mein `GROQ_API_KEY` (ya `LLM_API_KEY` + `LLM_BASE_URL` + `LLM_MODEL`) aur `DUFFEL_API_KEY` set karke app chalao:

| Provider | `LLM_BASE_URL` |
| :--- | :--- |
| Groq (default) | `https://api.groq.com/openai/v1` |
| Cerebras | `https://api.cerebras.ai/v1` |
| Gemini | `https://generativelanguage.googleapis.com/v1beta/openai/` |

*(Har provider ke liye `LLM_MODEL` unke official docs se dekhein.)*

```powershell
streamlit run app.py
```

- [x] Flights search (Duffel test data)
- [x] Trains & buses search (local sample data)
- [x] RAG city guides
- [x] Guardrails (PII masking, input/output checks) & tool logging
- [x] Evals (`evals/run_evals.py`)
- [x] FastAPI backend & Docker
- [x] Hotels search (local sample data)
- [x] Booking flow (TEST/DEMO mode only — Duffel test orders & local demo hotels)
- [ ] Real train/bus APIs
- [ ] Live payment gateway (Razorpay/Stripe)

Evals:

```powershell
python evals/run_evals.py
```

Docker:

```powershell
docker build -t safar-ai .
docker run --env-file .env -p 8000:8000 safar-ai
```

FastAPI: `uvicorn api:app --reload`

## Web UI

- **Backend:** `uvicorn api:app --reload` (API docs: `http://localhost:8000/docs`)
- **Frontend:**

```powershell
cd frontend
npm install
npm run dev
```

Website `http://localhost:3000` par khulegi (Flights, Trains, Buses aur Hotels tabs ke saath). Backend ke `8000` port par website nahi dikhegi, sirf API aur `/docs` chalega.

## Voice Input

- Home page par **Speak your trip** mic button ya chat panel ke mic button ko dabakar apna travel query bolein, phir transcript ko edit karke **Send** karein.
- **Browser requirement:** Google Chrome ya Microsoft Edge par best chalta hai (Web Speech API).
- **HTTPS / localhost:** Microphone access sirf `http://localhost` ya `HTTPS` par kaam karta hai.
- **Privacy:** Voice is processed by your browser's speech service.
