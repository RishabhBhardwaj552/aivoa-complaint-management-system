# AI-Powered Customer Complaint Management System

An AI-assisted complaint intake system for pharmaceutical manufacturing QMS
(Quality Management System). A reviewer pastes or uploads a raw customer
complaint (email, letter, PDF), and an agentic pipeline extracts the
structured fields a QMS complaint record needs, then runs a set of
downstream QA checks (completeness, risk classification, root cause and
CAPA suggestion, duplicate detection) before the reviewer saves the record.

## Why this exists

Complaint intake in a pharma QMS is currently manual: a quality associate
reads an incoming complaint and re-types it field by field into a form,
following the requirements of standards like ICH Q10 and 21 CFR 211.198.
That's slow and error-prone at the point of entry, which matters because
downstream investigation, CAPA, and regulatory reporting timelines all
start from this record. This project automates the extraction step and
adds a first-pass AI risk/completeness/duplicate check, while keeping a
human reviewer in the loop to verify and correct before anything is saved.

## Architecture

```
React (Redux Toolkit)  --->  FastAPI  --->  LangGraph pipeline  --->  Groq LLM
      |                         |
      |                         +--> Postgres/MySQL (complaint records)
      |
      +--> renders extracted fields + AI insight cards
      +--> AI copilot chat panel (separate stateless endpoint)
```

### LangGraph pipeline

The intake assistant is a six-node graph, not a single prompt call. Each
node reads and writes a shared state object, so later nodes have full
context from earlier ones (the risk classifier sees the extracted fields,
the duplicate checker sees the risk assessment, etc.):

```
extract_fields -> completeness_check -> risk_classification -> summarize
    -> root_cause_and_capa -> duplicate_check -> END
```

| Node | Model call | What it does |
|---|---|---|
| `extract_fields` | Groq `gemma2-9b-it` | Parses raw text into the 14 structured complaint fields, with a per-field confidence score |
| `completeness_check` | rule-based + Groq | Deterministically scores which required fields are present; LLM writes a short compliance-risk note for whatever is missing |
| `risk_classification` | Groq `gemma2-9b-it` | Scores 0-100 risk and assigns a label (Low/Medium/High/Critical), weighted toward patient-safety signals over cosmetic defects |
| `summarize` | Groq `gemma2-9b-it` | Two-sentence reviewer-facing summary |
| `root_cause_and_capa` | Groq `gemma2-9b-it` | Suggests a root-cause category and a draft CAPA recommendation (skipped if the description is too short to reason about) |
| `duplicate_check` | Groq `gemma2-9b-it` | Compares against the 15 most recent complaint records and flags a likely duplicate |

`extract_fields` uses the smaller/faster model since it's a structured
parsing task. The reasoning-heavier nodes (risk, root cause) could be
pointed at `llama-3.3-70b-versatile` instead by changing
`GROQ_REASONING_MODEL`; they currently default to the same fast model to
keep end-to-end latency low for the demo.

The AI copilot chat panel is a separate, stateless endpoint. It isn't part
of the extraction graph since it's a follow-up Q&A surface, not a
pipeline step: it receives the current form state and conversation history
on every call and answers questions about the complaint on screen.

## Tech stack

- **Frontend:** React 18, Redux Toolkit, Vite, Axios
- **Backend:** FastAPI, SQLAlchemy
- **AI orchestration:** LangGraph
- **LLM:** Groq (`gemma2-9b-it` for extraction/classification, `llama-3.3-70b-versatile` available for heavier reasoning)
- **Database:** PostgreSQL (MySQL also works; swap `DATABASE_URL`)
- **Font:** Google Inter

## Project structure

```
backend/
  app/
    main.py                 FastAPI app, CORS, router registration
    config.py                Settings loaded from environment
    database.py               SQLAlchemy engine/session
    models.py                  Complaint ORM model
    schemas.py                 Pydantic request/response schemas
    routers/
      complaints.py             Extraction + CRUD endpoints
      chat.py                    AI copilot endpoint
    services/
      groq_client.py             Groq API wrapper (structured JSON + chat)
      langgraph_pipeline.py      The 6-node LangGraph pipeline
      document_parser.py         PDF/DOCX/TXT/EML -> plain text
  requirements.txt
  .env.example

frontend/
  src/
    App.jsx
    main.jsx
    store/
      store.js
      complaintSlice.js         Form state, extraction, save flow
      chatSlice.js               Copilot chat state
    components/
      ComplaintForm.jsx          Left panel: the complaint form
      AIIntakeAssistant.jsx      Right panel: upload/paste + AI insights
      ChatPanel.jsx               Copilot chat UI
      StatusBadge.jsx
    api/api.js                  Axios client
    styles/index.css            Design tokens + global styles

samples/                       Realistic sample complaint texts for demo/testing
docker-compose.yml              Local Postgres
```

## Setup

### Database

```
docker compose up -d
```

This starts Postgres on `localhost:5432` with database `aivoa_complaints`
(user/password `postgres`/`postgres`, matching `.env.example`). Tables are
created automatically on backend startup.

### Backend

```
cd backend
python -m venv venv
source venv/bin/activate        # venv\Scripts\activate on Windows
pip install -r requirements.txt
cp .env.example .env            # then set GROQ_API_KEY
uvicorn app.main:app --reload
```

API runs at `http://localhost:8000`. Interactive docs at `/docs`.

### Frontend

```
cd frontend
npm install
npm run dev
```

App runs at `http://localhost:5173`.

## API reference

| Method | Path | Description |
|---|---|---|
| POST | `/api/complaints/extract` | `{ text }` -> runs the LangGraph pipeline on pasted text |
| POST | `/api/complaints/extract-file` | multipart file upload (PDF/DOCX/TXT/EML) -> parsed to text, then same pipeline |
| POST | `/api/complaints` | Saves a complaint record (post human review/edit) |
| GET | `/api/complaints` | Lists saved complaints, most recent first |
| GET | `/api/complaints/{id}` | Fetch a single complaint |
| POST | `/api/chat` | AI copilot: `{ complaint_context, history, message }` -> `{ reply }` |

## Sample data

`samples/` has three realistic complaint texts to exercise different paths
through the pipeline:

- `complaint_1_contamination.txt`: complete record, should classify as high risk
- `complaint_2_packaging.txt`: complete record, low-risk packaging/labeling issue
- `complaint_3_incomplete.txt`: missing batch number and several required fields, exercises the completeness checker

## Design notes

- **Field confidence as UI signal, not just metadata**: each extracted
  field carries a 0-1 confidence score from the extraction node. The form
  renders this as a colored left border on the input (green/amber/red)
  rather than a separate confidence panel, so the reviewer's eye goes
  straight to the fields worth double-checking.
- **Completeness scoring is deterministic, not LLM-judged**: whether a
  required field is empty is a fact, not something that needs a model's
  opinion. The LLM's role in that node is limited to explaining *why* a
  gap matters in a QMS context, which is where language actually adds value.
- **Duplicate detection is scoped to recent records**: comparing against
  every historical complaint on every submission doesn't scale as a
  prompt-stuffing approach. It's currently the 15 most recent records; a
  production version would pre-filter by product/batch match or use
  embedding similarity before the LLM comparison step.
