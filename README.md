# 🚀 ACEA Sentinel

**Autonomous Codebase Enhancement Agent** - An AI-powered autonomous software development platform that designs, generates, tests, and self-heals code.

![ACEA Banner](docs/banner.png)

## ✨ Features

- **🏗️ Architect Agent** - Designs system architecture from natural language prompts
- **💻 Virtuoso Agent** - Generates production-ready code with targeted self-healing repair
- **🛡️ Sentinel Agent** - Scans for security vulnerabilities (XSS, injection, secrets)
- **🧪 Testing Agent** - Auto-generates and runs tests (pytest, vitest, jest); incremental on fixes
- **📊 Advisor Agent** - Deployment platform recommendation and cost estimation
- **👁️ Watcher Agent** - Validates generated code structure and quality
- **🌐 Browser Validator** - Playwright-based visual regression testing
- **🔍 Diagnostician Agent** - Root-cause analysis for self-healing loop
- **🔄 Self-Healing Loop** - Automatically fixes errors (max 3 iterations, strategy-governed)
- **☁️ + 🏠 Hybrid AI** - Groq API (multi-model routing) with Ollama local fallback
- **🔒 SandboxGuard** - Command allowlisting, path jailing, and audit trail
- **📦 Artifact Reports** - Auto-generated JSON/Markdown reports with Git diffs

## 🖥️ System Requirements

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| **GPU** | 8GB VRAM | 12GB+ VRAM (RTX 3060+) |
| **RAM** | 16GB | 32GB |
| **CPU** | 8 cores | 16+ cores |
| **Storage** | 20GB free | 50GB free |

## 📦 Installation

### 1. Clone the Repository

```bash
git clone https://github.com/saumya-200/ACEA-A-Checkpointed-Agentic-System-for-Long-Horizon-Autonomous-Codebase-Improvement.git
cd ACEA-A-Checkpointed-Agentic-System-for-Long-Horizon-Autonomous-Codebase-Improvement
```

### 2. Backend Setup

```bash
cd backend
python -m venv venv

# Windows
.\venv\Scripts\activate

# Linux/Mac
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Frontend Setup

```bash
cd frontend
npm install
```

### 4. Environment Configuration

Create `backend/.env` file:

```env
# Groq API Keys (get from https://console.groq.com/keys)
GROQ_API_KEYS="your_groq_key_1,your_groq_key_2"

# Database
DATABASE_URL=sqlite:///./acea.db

# Auth.js shared secret (must match frontend AUTH_SECRET)
AUTH_SECRET="your-shared-auth-secret"
AUTH_URL="http://localhost:3000"
ENV=dev
```

Create `frontend/.env.local` file:

```env
NEXT_PUBLIC_BACKEND_URL="http://localhost:8000"
BACKEND_URL="http://localhost:8000"
AUTH_SECRET="your-shared-auth-secret"
AUTH_URL="http://localhost:3000"
```

### 5. (Optional) Local Model Setup with Ollama

For unlimited local inference when API quotas are exhausted:

```bash
# Install Ollama
winget install Ollama.Ollama  # Windows
# or download from https://ollama.com/download

# Start Ollama server
ollama serve

# Pull the coding model (~9GB)
ollama pull qwen2.5-coder:14b
```

## 🚀 Running the Application

### Start Backend Server

```bash
cd backend
python run_backend.py
```

Backend will be available at: `http://localhost:8000`

### Start Frontend Development Server

```bash
cd frontend
npm run dev
```

Frontend will be available at: `http://localhost:3000`

## 🎮 Usage

1. Open `http://localhost:3000` in your browser
2. Navigate to the **War Room** dashboard
3. Enter a prompt like: *"Create a tic-tac-toe game"*
4. Watch the agents work in real-time!

### Example Prompts

- "Make a simple todo app with task management"
- "Create a weather dashboard with API integration"
- "Build an e-commerce product page with cart functionality"

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      ACEA SENTINEL CORE                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   User Prompt                                                   │
│        ↓                                                        │
│   ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐ │
│   │Architect │───▶│Virtuoso  │───▶│Sentinel  │───▶│ Watcher  │ │
│   │(Design)  │    │(Generate)│    │(Security)│    │(Verify)  │ │
│   └──────────┘    └──────────┘    └──────────┘    └──────────┘ │
│                        ▲                               │        │
│                        │         Self-Healing          │        │
│                        └───────────────────────────────┘        │
│                                                                 │
│   ┌─────────────────────────────────────────────────────────┐  │
│   │                 Hybrid Model Client                      │  │
│   │   Groq API (Primary) ──▶ Ollama Local (Fallback)        │  │
│   │   Per-Agent Model Routing (6 Tiers)                      │  │
│   └─────────────────────────────────────────────────────────┘  │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

## 📁 Project Structure

```
ACEA/
├── backend/
│   ├── app/
│   │   ├── agents/               # AI Agents
│   │   │   ├── architect.py      # System design from prompts
│   │   │   ├── virtuoso.py       # Code generation + targeted repair
│   │   │   ├── sentinel.py       # Security scanning
│   │   │   ├── testing_agent.py  # Test generation & execution
│   │   │   ├── advisor.py        # Deployment advisory
│   │   │   ├── watcher.py        # Code validation
│   │   │   ├── browser_validator.py # Playwright visual testing
│   │   │   ├── diagnostician.py  # Self-healing root-cause analysis
│   │   │   └── state.py          # AgentState dataclass
│   │   ├── core/
│   │   │   ├── orchestrator.py    # LangGraph state machine
│   │   │   ├── HybridModelClient.py # Groq + Ollama with retry
│   │   │   ├── groq_client.py     # Per-agent Groq model routing
│   │   │   ├── sandbox_guard.py  # Security policy enforcement
│   │   │   ├── strategy_engine.py # Self-healing governance
│   │   │   ├── checkpoint_manager.py # State persistence
│   │   │   ├── artifact_generator.py # Report generation
│   │   │   ├── key_manager.py    # API key rotation
│   │   │   └── socket_manager.py # Real-time events
│   │   └── api/
│   │       └── endpoints.py      # REST + Socket.IO routes
│   └── main.py                   # FastAPI entry point
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── page.tsx          # Landing page
│   │   │   └── war-room/page.tsx # Main dashboard
│   │   ├── components/
│   │   │   └── war-room/         # Dashboard widgets
│   │   └── lib/                  # Socket, events, utils
│   └── package.json
├── ARCHITECTURE.md               # Detailed architecture docs
└── README.md
```

## 🔧 Configuration Options

### API Key Configuration

Add multiple Groq API keys for automatic rotation on rate limits:

```env
GROQ_API_KEYS="key1,key2"
```

### Groq Model Routing

Each agent is routed to the optimal Groq-hosted model:

| Agent | Model | Tier |
|-------|-------|------|
| Virtuoso (Generator) | `moonshotai/kimi-k2-instruct-0905` | Heavy Code Gen |
| Virtuoso (Repairer) | `openai/gpt-oss-120b` | Reasoning |
| Diagnostician | `openai/gpt-oss-120b` | Reasoning |
| Planner | `openai/gpt-oss-120b` | Reasoning |
| Sentinel / Testing / Watcher | `qwen/qwen3-32b` | Code-Aware |
| Browser Validator | `meta-llama/llama-4-scout-17b-16e-instruct` | Vision |
| Architect / Advisor / Documenter | `llama-3.3-70b-versatile` | General |
| Oracle | `llama-3.1-8b-instant` | Ultra-Light |

## 🛠️ Tech Stack

**Backend:**
- Python 3.12
- FastAPI
- LangGraph
- Groq API (langchain-groq)
- Ollama (Local Fallback)
- Socket.IO

**Frontend:**
- Next.js 15
- React
- Tailwind CSS 4
- TypeScript
- Lucide Icons

## 📄 License

MIT License - see [LICENSE](LICENSE) for details.

## 🤝 Contributing

Contributions are welcome! Please read our contributing guidelines before submitting PRs.

## 📧 Contact

- **Author**: Srikant
- **GitHub**: [@Srikant-03](https://github.com/Srikant-03)
