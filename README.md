# ClaimNetra — AI-Powered Expense Claim Auditor

ClaimNetra is a full-stack, role-based expense auditing platform built for **Meridian Services Pvt Ltd**.

> **Core Principle:** AI extracts information → Python validates policies → Database remembers claims → Finance team makes decisions.

AI **never** independently approves or rejects reimbursements.

---

## Features

### 1. Authentication & Role-Based Access Control (JWT)
- Single login page (`/login`) with PBKDF2-HMAC-SHA256 password hashing and HS256 JWT tokens.
- Authoritative role enforcement on the backend (always verified against the database):
  - **Employee** (`Consultant`) → redirected to `/employee/dashboard`
  - **Auditor** (`Manager`, `Finance Head`) → redirected to `/auditor/dashboard`
- Protected frontend routes and strict API guards (`401` unauthenticated, `403` cross-role/cross-employee access).
- Visible **Logout** button in the top-right header of both dashboards that clears session tokens and redirects to `/login`.

### 2. Employee Dashboard (`/employee/dashboard`)
- **My Overview**: Real-time KPIs (Total, Pending, Approved, Flagged/Info, Rejected, Total Claimed) and recent personal claims.
- **Submit Claim**: Upload multiple `.jpg`, `.jpeg`, `.png`, or `.pdf` receipts with Trip/Project/Client reference and business purpose.
- **My Claims**: Personal claim history only (scoped strictly to the logged-in employee).
- **Receipt & AI Feedback**: Split-screen receipt preview (zoom, rotate, download), editable extracted fields, re-extraction, and policy audit feedback.

### 3. Auditor Dashboard (`/auditor/dashboard`)
- **Audit Overview**: Company-wide KPIs, monthly claimed vs. allowed bar chart, department distribution pie chart, and recent activity.
- **All Claims & Risk**: View all employee claims with deterministic **AI Risk Score** (`0–100`, `LOW` / `MEDIUM` / `HIGH`) and line-item audit results filterable by status and category.
- **Receipt Review**: Split-screen inspection, manual field correction, re-extraction, and re-audit.
- **Flagged & Duplicates**: Side-by-side duplicate bill comparison (invoice match, vendor+date+amount match, perceptual image hash similarity) with Confirm / Dismiss actions.
- **Approvals**: Approve, Reject, or Request Info with reviewer comments and approval history tracking.
- **Policies (P1–P12)**: View, edit limits, enable/disable rules, add custom dynamic rules (`block_category`, `limit_per_item`, `limit_per_day`, `required_field`, `max_age_days`), and maintain version history.
- **Policy Playground**: Change a policy limit, save a new version, rerun an existing claim, and compare previous vs. updated audit outcomes.
- **Employees**: Directory of all 30 seeded Meridian Services employees (`E001`–`E030`).
- **Reports & Export**: Authenticated CSV exports (Monthly, Employee-wise, Department-wise) and PDF audit reports.

### 4. Multilingual AI Receipt Extraction
- Supports **English, Hindi, Telugu, and mixed-language** receipts (JPG, JPEG, PNG, PDF).
- Powered by **Gemini API** (`google-genai`, model `gemini-3.5-flash-lite`) with structured JSON output validated by Pydantic.
- Extracts vendor, invoice number, date, total, subtotal, GST, amount excluding GST, amount in words, category, city, employee name, company GSTIN, nights, breakfast included, attendees, travel class, approval reference, line items, and confidence scores.
- Automatic fallback to PyMuPDF text extraction / manual entry when the AI service is unavailable.
- OpenCV perceptual hashing (`dHash`) detects visually similar/re-uploaded receipt images.

### 5. Deterministic Policy Engine (P1–P12)
Every line item receives exactly one primary status with strict precedence:
1. `NOT REIMBURSABLE` (prohibited categories like Alcohol, Tobacco, Minibar, Entertainment, Fines, Personal — evaluated even if GSTIN is missing)
2. `NEEDS INFO` (missing date/amount/business purpose, receipt missing > ₹200, hotel missing GSTIN/name, unknown city tier, amount-in-words mismatch)
3. `POSSIBLE DUPLICATE` (same invoice number, same vendor+date+amount, or similar image hash)
4. `OVER LIMIT` (hotel/meal/local travel/flight/laundry/client-meal/no-receipt cap/custom dynamic rule exceeded)
5. `WITHIN POLICY`

---

## Project Structure

```text
CalimNetra project in SIM hackthon
├── backend
│   ├── app
│   │   ├── api/routes.py            # All REST API endpoints (auth, claims, audit, policies, reports)
│   │   ├── core/
│   │   │   ├── auth.py              # Password hashing, JWT creation/verification, RBAC guards
│   │   │   ├── config.py            # Env settings, DB URL anchoring, CORS origins
│   │   │   └── database.py          # SQLAlchemy engine & session setup
│   │   ├── models/models.py         # ORM tables (employees, claims, receipts, policies, audits, etc.)
│   │   ├── services/
│   │   │   ├── audit_engine.py      # Deterministic P1–P12 + custom dynamic policy engine
│   │   │   ├── extraction.py        # Gemini Vision, PyMuPDF fallback, OpenCV dHash
│   │   │   ├── reports.py           # Pandas CSV & ReportLab PDF exports
│   │   │   └── seed.py              # Meridian Services Pvt Ltd dataset & demo claims
│   │   └── main.py                  # FastAPI entry point & safe startup migrations
│   ├── tests/
│   │   ├── test_audit_scenarios.py  # 20 deterministic policy & edge-case tests
│   │   └── test_auth_and_roles.py   # 6 JWT auth & RBAC isolation tests
│   ├── requirements.txt
│   └── venv
├── frontend
│   ├── src
│   │   ├── pages/
│   │   │   ├── LoginPage.tsx
│   │   │   ├── EmployeeDashboardPage.tsx
│   │   │   ├── AuditorDashboardPage.tsx
│   │   │   ├── OverviewPage.tsx
│   │   │   ├── NewClaimPage.tsx
│   │   │   ├── ReceiptReviewPage.tsx
│   │   │   ├── ClaimsAndAuditPage.tsx
│   │   │   ├── DuplicateIntelligencePage.tsx
│   │   │   ├── ApprovalsPage.tsx
│   │   │   ├── PolicyManagementPage.tsx
│   │   │   ├── PolicyPlaygroundPage.tsx
│   │   │   └── EmployeesAndReportsPage.tsx
│   │   ├── api.ts                   # Axios client, JWT interceptor, authenticated downloads
│   │   └── App.tsx                  # Protected role-based routing
│   ├── package.json
│   └── vite.config.ts               # Dev server on 0.0.0.0:5173 with /api proxy -> 127.0.0.1:8000
├── .env.example
├── .gitignore
├── start_claimnetra.ps1             # One-click PowerShell launcher
└── README.md
```

---

## Company Dataset (Meridian Services Pvt Ltd)

- **Company**: Meridian Services Pvt Ltd
- **GSTIN**: `36AAAAA0000A1Z5`
- **Head Office**: Hyderabad
- **Currency**: INR
- **Employees**: 30 seeded employees (`E001`–`E030`, emails `emp001@example.com`–`emp030@example.com`)
- **References**: `TR-101`, `TR-102`, `TR-103` (Trips), `PR-201` (Project), `CL-301` (Client)
- **City Tiers**:
  - **Tier 1**: Mumbai, Delhi NCR, Bengaluru, Hyderabad, Chennai, Kolkata
  - **Tier 2**: Pune, Ahmedabad, Jaipur, Visakhapatnam, Kochi, Lucknow, Chandigarh
  - **Tier 3**: Known Tier 3 cities (e.g., Nagpur); unknown cities are flagged for review.

---

## Policy Limits (Editable in DB)

| Policy | Rule | Limit |
|---|---|---|
| P1 | Claim submission window | 30 days |
| P2 | Receipt required above | ₹200 |
| P2 | Monthly no-receipt cap | ₹1,000 |
| P3 | Hotel Tier 1 / 2 / 3 | ₹5,500 / ₹4,000 / ₹2,500 per night excl. GST |
| P4 | Meals Tier 1 / 2 / 3 | ₹1,000 / ₹800 / ₹600 per day |
| P5 | Client meals | ₹1,500 per person |
| P6 | Local travel | ₹1,500 per day |
| P7 | Flight pre-approval threshold | Above ₹10,000 |
| P8 | Laundry eligibility & limit | Trips > 3 nights, ₹400/day |
| P9 | Non-reimbursable | Alcohol, tobacco, minibar, entertainment, fines, personal |
| P10 | Duplicate detection | Same bill no. OR vendor+date+amount OR image hash |
| P11 | Business purpose | Valid trip/project/client ref & purpose required |
| P12 | Finance Head approval | Above ₹25,000/employee/month |

---

## Demo Login Accounts

All seeded demo accounts use the password: `password123`

| Role | Name | Email | Redirect |
|---|---|---|---|
| **Employee** | Aarav Mehta (Consultant) | `emp001@example.com` | `/employee/dashboard` |
| **Auditor** | Shalini Gupta (Manager) | `emp029@example.com` | `/auditor/dashboard` |
| **Auditor** | Rahul Verghese (Finance Head) | `emp028@example.com` | `/auditor/dashboard` |
| **Auditor** | Venkatesh N (Manager) | `emp030@example.com` | `/auditor/dashboard` |

---

## Tech Stack

- **Frontend**: React 18, TypeScript, Tailwind CSS, Vite, Axios, Recharts, Lucide Icons
- **Backend**: Python, FastAPI, Pydantic, SQLAlchemy, SQLite (PostgreSQL-ready via `DATABASE_URL`)
- **AI & Processing**: Google Gemini API (`google-genai`), PyMuPDF, OpenCV, Pillow, NumPy
- **Reporting**: Pandas (CSV), ReportLab (PDF)
- **Testing**: Pytest, FastAPI TestClient

---

## Local Setup & Run Instructions (Windows PowerShell)

### 1. Configure Environment Variables
Copy `.env.example` to `backend/.env` and set your keys:
```env
GEMINI_API_KEY=your_gemini_api_key_here
JWT_SECRET_KEY=change-this-to-a-strong-random-secret
DATABASE_URL=sqlite:///./claimnetra.db
UPLOAD_DIR=./uploads
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```
*(Never commit `.env` or `backend/.env` to git — both are listed in `.gitignore`.)*

### 2. Backend Setup
```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
.\venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload
```
- API Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/health`

### 3. Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```
- Web App: `http://localhost:5173` (also reachable at `http://127.0.0.1:5173`)

### Quick Start (Both Servers)
From the project root in PowerShell:
```powershell
.\start_claimnetra.ps1
```

---

## Key API Endpoints

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| `GET` | `/api/health` | Public | Backend health check |
| `POST` | `/api/auth/login` | Public | Authenticate & receive JWT + redirect URL |
| `GET` | `/api/auth/me` | Authenticated | Get current user profile & DB role |
| `GET` | `/api/employee/summary` | Authenticated | Employee personal KPIs & recent claims |
| `GET/POST` | `/api/claims` | Authenticated | List (role-scoped) / create claim |
| `GET` | `/api/claims/{id}` | Owner / Auditor | Claim details, receipts, audits, approvals |
| `POST` | `/api/claims/{id}/receipts` | Owner / Auditor | Upload receipt & run AI extraction |
| `POST` | `/api/receipts/{id}/re-extract` | Owner / Auditor | Re-run extraction & update line item |
| `POST` | `/api/claims/{id}/audit` | Owner / Auditor | Run deterministic policy engine |
| `GET` | `/api/dashboard` | Auditor only | Company analytics & KPIs |
| `GET` | `/api/audit-results` | Auditor only | Filterable line-item audit findings |
| `GET` | `/api/duplicates` | Auditor only | Pending & resolved duplicate matches |
| `POST` | `/api/duplicates/{id}/resolve` | Auditor only | Confirm or dismiss duplicate flag |
| `POST` | `/api/claims/{id}/decision` | Auditor only | Approve, Reject, or Request Info |
| `GET` | `/api/policies` | Authenticated | List company policies |
| `POST/PUT` | `/api/policies` | Auditor only | Create / update policies & versions |
| `POST` | `/api/playground/rerun` | Auditor only | Simulate policy change & compare audit |
| `GET` | `/api/reports/csv`, `/api/reports/pdf` | Auditor only | Export CSV & PDF audit reports |

---

## Running Tests & Builds

```powershell
# Backend test suite (26 tests: policies P1-P12, custom rules, JWT auth & RBAC)
cd backend
.\venv\Scripts\python.exe -m pytest -v

# Frontend TypeScript check & production build
cd frontend
npm run build
```

---

## Deployment Guide (Public Link with Persistent DB)

1. **Database**: Create a PostgreSQL database on **Neon** or **Supabase** and copy the `DATABASE_URL` (`postgresql://...`).
2. **Backend (Render / Railway)**:
   - Root directory: `backend`
   - Build command: `pip install -r requirements.txt`
   - Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Env vars: `DATABASE_URL`, `GEMINI_API_KEY`, `JWT_SECRET_KEY`, `CORS_ORIGINS=https://<your-frontend-url>`
3. **Frontend (Vercel / Netlify)**:
   - Root directory: `frontend`
   - Build command: `npm run build`
   - Output directory: `dist`
   - Env var: `VITE_API_URL=https://<your-backend-url>/api`
