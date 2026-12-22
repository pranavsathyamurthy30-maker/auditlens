# AuditLens — AI-Powered Enterprise Content Access Analytics Platform

AuditLens is a full-stack enterprise document governance and AI analytics platform. It combines **role-based access control (RBAC)**, **immutable audit logging**, **ChromaDB-backed RAG search**, **automated document classification**, and **Isolation Forest anomaly detection** inside a clean, interview-friendly codebase.

---

## Architecture

```mermaid
flowchart LR
    U["React + Vite Frontend\n(Tailwind + Recharts)"] -->|JWT Bearer Token| API["FastAPI Backend\n(RBAC + Audit Logger)"]
    API --> DB[("PostgreSQL\nUsers, Docs, Audit Logs")]
    API --> VDB[("ChromaDB Vector Store\nRBAC-Filtered Chunks")]
    API --> ML["Scikit-Learn Engine\nTF-IDF Classifier + Isolation Forest"]
    API --> LLM["LangChain RAG Pipeline\nOpenAI or Local Extractive Fallback"]
    API --> REP["Report Engine\nCSV & PDF Compliance Exports"]
```

---

## 3-Step Setup (Docker Compose)

1. **Copy the environment template**
   ```bash
   cp .env.example .env
   ```
   *(Optional: add `OPENAI_API_KEY` to `.env` for live LLM answers. Leave it blank to run cleanly in local fallback mode.)*

2. **Build and start all services**
   ```bash
   docker compose up --build
   ```
   The backend automatically runs `seed.py` on startup to create demo users, sample enterprise documents, and 140+ synthetic audit logs (including injected midnight mass-access anomalies).

3. **Open the app**
   - Frontend Dashboard: **http://localhost:5173**
   - FastAPI Swagger Docs: **http://localhost:8000/docs**

### Demo Accounts

| Role | Email | Password | Permissions |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin@auditlens.local` | `Admin@123` | Full access (`Public`, `Internal`, `Confidential`), delete docs, full compliance audit logs, exports |
| **Analyst** | `analyst@auditlens.local` | `Analyst@123` | Upload & query all sensitivity tiers, analytics dashboard, anomaly alerts, exports |
| **Viewer** | `viewer@auditlens.local` | `Viewer@123` | Read & query `Public` and `Internal` only (`Confidential` blocked & logged as `ACCESS_DENIED`) |

---

## Local Non-Docker Setup

### Backend (Python 3.11+)
```bash
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example .env     # Uses sqlite:///./auditlens.db by default
python seed.py
uvicorn app.main:app --reload --port 8000
```

### Frontend (Node 18+)
```bash
cd frontend
npm install
npm run dev
```

---

## API Endpoint Summary

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/register` | Public | Register a new user account (`viewer` by default) |
| `POST` | `/api/auth/login` | Public | Authenticate with email/password and receive JWT |
| `GET` | `/api/auth/me` | Authenticated | Return current user profile and role |
| `POST` | `/api/documents/upload` | `admin`, `analyst` | Upload PDF/TXT/MD, auto-classify, extract tags, index in ChromaDB |
| `GET` | `/api/documents` | Authenticated | List documents filtered by user's RBAC sensitivity rules |
| `GET` | `/api/documents/{id}` | Authenticated | View document metadata & extracted text (`403` + `ACCESS_DENIED` log if unauthorized) |
| `DELETE` | `/api/documents/{id}` | `admin` | Delete document from DB, disk, and ChromaDB |
| `POST` | `/api/ai/search` | Authenticated | RBAC-filtered semantic search across ChromaDB chunks |
| `POST` | `/api/ai/query` | Authenticated | RAG Q&A with source citations (OpenAI or local extractive fallback) |
| `GET` | `/api/analytics/overview` | Authenticated | KPI cards, daily access trends, category distribution |
| `GET` | `/api/analytics/anomalies` | `admin`, `analyst` | Run Isolation Forest on audit logs & return flagged activity |
| `GET` | `/api/analytics/audit-logs` | `admin` | Paginated full compliance audit trail with filters |
| `GET` | `/api/analytics/export/csv` | `admin`, `analyst` | Download audit logs as CSV |
| `GET` | `/api/analytics/export/pdf` | `admin`, `analyst` | Download executive compliance report as PDF |

---

## How It Works (Interview Walkthrough)

1. **RBAC & Immutable Audit Logging (`app/auth.py`, `app/audit.py`)**
   - Every login issues a signed JWT containing the user's `user_id` and `role`.
   - Protected routes use FastAPI dependencies (`get_current_user` and `require_roles`) to decode the token and verify permissions before executing any business logic.
   - Each document has a sensitivity tier (`Public`, `Internal`, `Confidential`). `viewer` accounts can only touch `Public` and `Internal`. Whenever a `viewer` tries to open a `Confidential` document, the server denies the request (`HTTP 403`) **and** records an `ACCESS_DENIED` event with IP address and timestamp in PostgreSQL.

2. **RBAC-Filtered RAG Pipeline (`app/ai/rag.py`, `app/ai/classifier.py`)**
   - On upload, a Scikit-Learn `TF-IDF + LogisticRegression` pipeline classifies the document (`Finance`, `HR`, `Legal`, `Engineering`, `Policy`), assigns sensitivity using keyword heuristics, and extracts top TF-IDF tags.
   - LangChain's `RecursiveCharacterTextSplitter` breaks the text into overlapping chunks and stores them in **ChromaDB** along with `sensitivity` metadata.
   - During a semantic search or AI Q&A query, ChromaDB applies a **metadata pre-filter** (`where={"sensitivity": {"$in": allowed_levels}}`). Unauthorized chunks are never retrieved or passed to the answer generator—preventing data leakage inside RAG.
   - If `OPENAI_API_KEY` is missing, a deterministic local embedding function and extractive summarizer run cleanly so demos never fail.

3. **Isolation Forest Anomaly Detection (`app/ai/anomaly.py`)**
   - Audit logs are grouped per `(user_id, date)` into five security features:
     1. Total daily actions
     2. Off-hours actions (22:00–06:00)
     3. Repeated `ACCESS_DENIED` events
     4. `Confidential` document accesses
     5. Burst rate (maximum actions inside any 5-minute window)
   - Scikit-Learn's unsupervised **Isolation Forest** isolates rare feature combinations in fewer tree splits than normal behavior. Negative decision scores are normalized into a `0–100` risk score and paired with plain-English explanations (for example, highlighting midnight mass-access spikes or denied attempts).
