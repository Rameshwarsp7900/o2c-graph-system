# O2C Graph System — Dodge AI Assignment

> **Order-to-Cash Graph Visualization + AI Query Interface**  
> Built on real SAP O2C data · Multi-provider LLM · Python 3.9+ compatible

---

## 🚀 Quick Start (3 steps)

### Step 1 — Install backend
```bash
cd backend
pip install -r requirements.txt
```

### Step 2 — Add your API key to `backend/.env`
```env
# At least ONE of these is required (Groq is fastest/free):
GROQ_API_KEY=gsk_...          # https://console.groq.com
GEMINI_API_KEY=AIza...         # https://ai.google.dev
OPENROUTER_API_KEY=sk-or-...   # https://openrouter.ai
COHERE_API_KEY=...             # https://cohere.com
```

### Step 3 — Run
```bash
# Terminal 1 — Backend
cd backend && python main.py
# → http://localhost:8000  (auto-loads real SAP data, builds graph)

# Terminal 2 — Frontend
cd frontend && npm install && npm run dev
# → http://localhost:5173
```

---

## 🏗 Architecture

```
┌───────────────────────────────────────────────────────────┐
│  Browser                                                  │
│  ┌──────────────────────┐  ┌──────────────────────────┐  │
│  │  Cytoscape.js Graph  │  │  Chat Interface (React)  │  │
│  │  · 880 nodes         │  │  · NL → SQL → Answer     │  │
│  │  · Starfield bg      │  │  · Graph highlighting    │  │
│  │  · Expand/hover      │  │  · SQL disclosure        │  │
│  └──────────┬───────────┘  └──────────────┬───────────┘  │
└─────────────┼────────────────────────────────┼────────────┘
              │  REST /api/*                    │
┌─────────────▼────────────────────────────────▼────────────┐
│  FastAPI Backend                                          │
│  ┌───────────────┐ ┌──────────────────┐ ┌─────────────┐  │
│  │  GraphBuilder │ │  LLMService      │ │  SQLite DB  │  │
│  │  NetworkX     │ │  Groq/Gemini/    │ │  11 tables  │  │
│  │  DiGraph      │ │  OpenRouter/     │ │  Real SAP   │  │
│  │  880 nodes    │ │  Cohere fallback │ │  JSONL data │  │
│  └───────────────┘ └──────────────────┘ └─────────────┘  │
└───────────────────────────────────────────────────────────┘
```

---

## 📊 Real SAP Dataset

| Entity | Table | Rows |
|--------|-------|------|
| Customers | `customers` | 8 |
| Products | `products` | 69 (e.g. "SUNSCREEN GEL SPF50", "FACESERUM 30ML VIT C") |
| Plants | `plants` | 44 |
| Sales Orders | `sales_order_headers` | 100 |
| SO Items | `sales_order_items` | 167 |
| Deliveries | `delivery_headers` | 86 |
| Billing Docs | `billing_document_headers` | 163 |
| Journal Entries | `journal_entries` | 123 |
| Payments | `payments` | 120 |
| **Graph** | | **880 nodes · 926 edges** |

### O2C Flow (real SAP join pattern)
```
Customer (soldToParty)
  └─► SalesOrder (VBAK.salesOrder)
        └─► SalesOrderItem (VBAP.salesOrderItem)
              └─► DeliveryItem (LIPS.referenceSdDocument = salesOrder)
                    └─► DeliveryHeader (LIKP.deliveryDocument)
                          └─► BillingDocItem (VBRP.referenceSdDocument = deliveryDocument)
                                └─► BillingDocHeader (VBRK.billingDocument)
                                      └─► JournalEntry (BKPF.accountingDocument)
Customer ──────────────────────────────────────────────────► Payment (BSAD)
```

---

## 🤖 LLM Strategy

**Provider priority:** Groq → Gemini → OpenRouter → Cohere  
**Model (Groq):** `llama-3.3-70b-versatile`  
**Model (Gemini):** `gemini-2.0-flash`

### NL → SQL Pipeline
```
User Question
     ↓
[Guardrail Layer 1]  keyword set check (no LLM cost)
     ↓
[Gemini/Groq]  generates SQL + is_domain_relevant flag
     ↓
[Guardrail Layer 2]  LLM domain classification check
     ↓
[Guardrail Layer 3]  SELECT-only enforcement
     ↓
[SQLite]  executes query, max 50 rows
     ↓
[Gemini/Groq]  generates natural language answer
     ↓
Response + graph node highlighting
```

---

## 🛡 Guardrails

| Layer | Method | Blocks |
|-------|--------|--------|
| 1 | Keyword pre-filter | "poem", "capital of France", off-topic |
| 2 | LLM domain flag | Ambiguous non-O2C queries |
| 3 | SQL SELECT-only | DROP/INSERT/UPDATE/DELETE |
| 4 | Result grounding | Answer only from query results, never hallucinated |

---

## 💬 Example Queries

```
Which products appear in the most billing documents?
Trace the full flow of billing document 90504204
Show sales orders delivered but not yet billed
List all customers and their total order value
Which sales orders have no delivery yet?
Show all cancelled billing documents
How many deliveries have goods movement completed?
```

---

## 📁 Project Structure

```
o2c-graph-system/
├── backend/
│   ├── main.py                  FastAPI app
│   ├── database.py              SQLite schema (11 tables, SAP-aligned)
│   ├── data_loader.py           JSONL → SQLite loader
│   ├── graph_builder.py         NetworkX graph (880 nodes)
│   ├── llm_service.py           Multi-provider NL→SQL (Groq/Gemini/OpenRouter/Cohere)
│   ├── requirements.txt
│   ├── .env                     ← ADD YOUR API KEY HERE
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── App.jsx              Main layout (cosmic dark theme)
│   │   ├── components/
│   │   │   ├── GraphViewer.jsx  Cytoscape.js + starfield canvas
│   │   │   ├── ChatInterface.jsx Chat with SQL disclosure
│   │   │   ├── NodeDetailsPanel.jsx
│   │   │   └── StatsBar.jsx
│   │   └── index.css
│   └── package.json
├── data/
│   ├── o2c.db                   Pre-built SQLite (real SAP data)
│   └── raw/                     Original JSONL files
├── docker-compose.yml
└── README.md
```

---

## 🐳 Docker

```bash
# Set API key in backend/.env first, then:
docker compose up --build
# → http://localhost:3000
```

---

## 🔌 API Reference

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Health + LLM provider status |
| `/api/stats` | GET | Node/edge counts by type |
| `/api/graph` | GET | Cytoscape.js graph data |
| `/api/graph/node/{type}/{id}` | GET | Node details + connections |
| `/api/graph/expand` | POST | Expand node neighborhood |
| `/api/graph/search?q=` | GET | Search nodes by label/ID |
| `/api/chat` | POST | NL → SQL → answer |

---

*Built by Rameshwar Pawar for Dodge AI — Forward Deployed Engineer Assignment*
