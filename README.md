# 🛍️ ShopSense — AI Shopping Intelligence Platform

> **Upload a photo, paste a URL, or describe what you want.** ShopSense finds the best deals, analyzes reviews, and tells you whether to **buy**, **wait**, or **skip**.

[![CI/CD](https://github.com/your-repo/shopsense/actions/workflows/ci.yml/badge.svg)](https://github.com/your-repo/shopsense/actions)

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 🖼️ **Visual Search** | Upload a product image → CLIP identifies it → finds matching products |
| 💰 **Price Intelligence** | Compares prices across 20+ retailers with outlier detection |
| 📊 **Price Trends** | Historical price tracking with 90-day trend analysis |
| ⭐ **Review Analysis** | AI-summarized pros, cons, sentiment scores from real reviews |
| 🎯 **Smart Recommendations** | Data-driven BUY / CONSIDER / SKIP verdicts with reasoning |
| 🔔 **Price Alerts** | Set target prices, get notified when prices drop |
| 📱 **Responsive UI** | Premium dark-mode interface with glassmorphism design |

---

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────────┐
│                    Next.js Frontend                       │
│  React Query · Zustand · TailwindCSS · Recharts          │
└────────────────────────┬─────────────────────────────────┘
                         │ REST API
┌────────────────────────▼─────────────────────────────────┐
│                   FastAPI Backend                         │
│  Pydantic v2 · SQLAlchemy 2.0 · JWT Auth                 │
├──────────────────────────────────────────────────────────┤
│              LangGraph Agent Pipeline                     │
│  ┌───────┐ ┌───────┐ ┌───────┐ ┌───────┐ ┌───────────┐ │
│  │ Input │→│ Image │→│Search │→│ Price │→│   Review   │ │
│  │ Agent │ │ Agent │ │ Agent │ │ Agent │ │   Agent    │ │
│  └───────┘ └───────┘ └───────┘ └───────┘ └─────┬─────┘ │
│                                                  ▼       │
│                              ┌──────────┐ ┌──────────┐  │
│                              │ Recommend│→│ Formatter│  │
│                              │  Agent   │ │  Agent   │  │
│                              └──────────┘ └──────────┘  │
├──────────────────────────────────────────────────────────┤
│  PostgreSQL 15    Redis 7     Celery      Prometheus     │
│  (+ pgvector)     (Cache)    (Tasks)     (Monitoring)    │
└──────────────────────────────────────────────────────────┘
```

---

## 🚀 Quick Start

### Prerequisites
- Docker & Docker Compose
- OpenAI API key
- SerpAPI key

### 1. Clone & Configure
```bash
git clone https://github.com/your-repo/shopsense.git
cd shopsense
cp .env.example .env
# Edit .env with your API keys
```

### 2. Start All Services
```bash
docker-compose up --build
```

### 3. Access
- **Frontend:** http://localhost:3000
- **API Docs:** http://localhost:8000/docs
- **Grafana:** http://localhost:3001 (admin/admin)
- **Prometheus:** http://localhost:9090

### Development Mode (without Docker)
```bash
# Backend
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
uvicorn backend.app.main:app --reload --port 8000

# Frontend
cd frontend
npm install
npm run dev
```

---

## 📁 Project Structure

```
shopsense/
├── backend/
│   ├── ai/                     # AI Core (Phase 1)
│   │   ├── agents/             # 7 LangGraph agents
│   │   ├── embeddings/         # CLIP encoder + vector store
│   │   ├── prompts/            # GPT-4 prompt templates
│   │   └── workflows/          # LangGraph state + graph
│   ├── app/                    # FastAPI App (Phase 2)
│   │   ├── api/v1/routes/      # Route handlers
│   │   ├── core/               # Config, security, deps
│   │   ├── models/             # SQLAlchemy models
│   │   ├── schemas/            # Pydantic schemas
│   │   └── main.py             # App entry point
│   ├── tasks/                  # Celery tasks
│   ├── tests/                  # Test suite
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/                   # Next.js 14 (Phase 3)
│   ├── app/                    # Pages (App Router)
│   ├── components/             # React components
│   ├── lib/                    # API client + hooks
│   ├── store/                  # Zustand store
│   └── Dockerfile
├── infra/                      # Infrastructure (Phase 4)
│   └── prometheus/
├── .github/workflows/          # CI/CD
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## 🔧 Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 14, TailwindCSS, React Query, Zustand, Recharts |
| Backend | Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.0 |
| AI/ML | CLIP, GPT-4o, LangGraph, LangChain |
| Search | SerpAPI, Playwright, BeautifulSoup4 |
| Database | PostgreSQL 15 + pgvector, Redis 7 |
| Tasks | Celery + Redis broker, Celery Beat |
| Infra | Docker, GitHub Actions, Prometheus, Grafana |

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/analyze/text` | Analyze product by text query |
| POST | `/api/v1/analyze/image` | Analyze product by image upload |
| POST | `/api/v1/analyze/url` | Analyze product by URL |
| GET | `/api/v1/analyze/results/{id}` | Poll for analysis results |
| POST | `/api/v1/alerts` | Create price drop alert |
| GET | `/api/v1/alerts` | List active alerts |
| DELETE | `/api/v1/alerts/{id}` | Delete an alert |
| GET | `/api/v1/users/{id}/dashboard` | Get user dashboard |
| GET | `/api/v1/health` | System health check |

---

## 🧪 Testing

```bash
cd backend
pytest tests/ -v --tb=short
```

---

## 📄 License

MIT
