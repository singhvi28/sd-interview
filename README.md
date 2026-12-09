# 🎙️ SD Interview Studio: HLD & LLD Practice Suite

> An authentic, production-grade technical interview practice platform powered by the **`agy` CLI** and **Google Gemini 3.8 Flash**, purpose-built for practicing **High-Level Design (HLD)** and **Low-Level Design (LLD)** interviews at top tech companies (Google, Meta, Amazon, etc.).

---

## 🚀 Key Features

### 1. High-Level Design (HLD) Studio
- **Excalidraw Whiteboard**: Integrated infinite whiteboard canvas.
- **System Design Stencils Palette**: One-click quick-palette for standard cloud architecture components:
  - *Compute*: Microservices (Stateless), API Gateways.
  - *Networking*: L4/L7 Load Balancers, Reverse Proxies, CDN Edge PoPs.
  - *Databases*: Relational DB (Primary/Replica), NoSQL Stores.
  - *Caching & Memory*: Redis Clusters, In-Memory Caches.
  - *Messaging*: Kafka, RabbitMQ, Pub/Sub Event Buses.
  - *Storage*: S3 / Object Stores.
  - *Clients*: Web, Mobile, IoT devices.
- **Diagram Context Sync**: Canvas topology is automatically summarized and provided to the interviewer so it can critique your actual design choices in real time.

### 2. Low-Level Design (LLD) Studio
- **Monaco Code Editor**: Professional VS Code editor engine with Python 3.12 syntax highlighting, auto-complete, and multi-file tabs (`solution.py`, `test_solution.py`).
- **Global Python 3.12.3 Runner**: Runs your code directly on the host machine using `/usr/bin/python3` inside an isolated sandbox with a 10-second timeout guard.
- **Integrated Terminal**: Displays stdout, stderr, execution duration (ms), and exit codes.
- **Unit Test Runner**: One-click execution of `python3 -m unittest test_solution.py` with instant pass/fail feedback.

### 3. Voice Mode & In-Person Simulation
- **Speech-to-Text (STT)**: Instant browser microphone recognition with real-time interim speech preview.
- **Text-to-Speech (TTS)**: Zero-latency spoken interviewer responses using the Browser Web Speech API (`window.speechSynthesis`).
- **Barge-in / Interruption Support**: Candidate speech immediately silences the interviewer.
- **Controls**: One-click Microphone Mute/Unmute toggle.

### 4. Turn-Taking Intelligence & Floor Control (Solving Problem 1)
- **`[🤔 Thinking Out Loud]` Mode**:
  - Hotkey or button toggle.
  - Allows you to calculate numbers, brainstorm trade-offs, or sketch on the whiteboard out loud.
  - Transcripts and filler words are still tracked for communication scoring, but the AI interviewer is **strictly prevented from interrupting**.
- **Silence Windowing**: 3.5-second natural silence threshold before evaluating turn handoffs.
- **Prompt Guardrails & `[NO_RESPONSE]` Token**: Interviewer model is instructed to output `[NO_RESPONSE]` when you are working through thoughts, suppressing audio chatter.

### 5. Real-Time Filler Word Tracking & Speech Analytics (Solving Problem 2)
- **Vocalized Pauses**: Tracks `um`, `uh`, `ah`, `er`, `hmm`.
- **Discourse Crutches**: Tracks `like`, `basically`, `actually`, `literally`, `honestly`, `you know`, `right`, `sort of`, `kind of`, `I mean`, `at the end of the day`.
- **Metrics Computed**:
  - Total fillers & per-word breakdown.
  - **Fillers Per Minute (FPM)**.
  - Clean speech percentage.
  - Live FPM meter in the status bar.

### 6. Calibrated Seniority Levels & End-of-Interview Report
- **Seniority Levels**: `Entry`, `Junior`, `Mid`, `Senior`, `Staff`, and `Staff+`.
- **Dedicated `[End Interview]` Button**: Concludes the session at any time.
- **FAANG-Calibrated Report**:
  - Executive summary and clear hiring verdict (`Strong Hire`, `Hire`, `Lean Hire`, `Lean No Hire`, `No Hire`).
  - 1-to-5 star rubric across 6 dimensions.
  - Architectural strengths, blind spots, and missed edge cases.
  - Dedicated verbal delivery and filler word scorecard with coaching recommendations.
  - Reference Staff-level solution for that problem.

---

## 📦 Quickstart

### 1. Start the Production Server
Run the single start script:
```bash
./start.sh
```
Then open:
👉 **[http://localhost:8000](http://localhost:8000)**

### 2. Development Mode (Hot-Reload)
To run Vite with hot-reload alongside FastAPI:
```bash
./start.sh --dev
```
Then open:
👉 **[http://localhost:5173](http://localhost:5173)**

---

## 🧪 Running Automated Tests

Run the full test suite (backend unit tests, agy CLI stream-json lifecycle, Python code runner sandbox, filler tracker, and end-to-end interview flow):
```bash
PYTHONPATH=backend python3 -m unittest discover -s backend/tests
```

---

## ▲ Deploying Frontend & Backend Separately on Vercel

Create **two separate Vercel projects** from this repository (`sd-interview/`):

### 1. Backend Project (FastAPI + Fluid Compute WebSockets)
- **Root Directory**: `backend`
- **Fluid Compute**: Ensure **Fluid Compute** is enabled in Vercel Project Settings (required for WebSockets; enabled by default on new projects).
- **Config**: [`backend/vercel.json`](./backend/vercel.json) sets `maxDuration: 300` (5 min max on Hobby; Pro users can raise up to `800`) and excludes `tests/**` from the function bundle. [`backend/requirements.txt`](./backend/requirements.txt) and [`backend/.python-version`](./backend/.python-version) configure Python 3.12 and dependencies.
- **Environment Variables**:
  - `LLM_PROVIDER=gemini`
  - `GEMINI_API_KEY=<your-api-key>`
  - `GEMINI_MODEL=gemini-2.5-flash`
  - `AUTH_SECRET=<random-secret>` *(used to verify WebSocket tokens across serverless instances)*
  - `ALLOWED_ORIGINS=https://<your-frontend>.vercel.app`
  - Optional for Vercel Preview deployments: `ALLOWED_ORIGIN_REGEX=^https://<your-frontend>.*\.vercel\.app$`

### 2. Frontend Project (Vite React SPA)
- **Root Directory**: `frontend`
- **Framework Preset**: `Vite` (configured in [`frontend/vercel.json`](./frontend/vercel.json))
- **Environment Variable**:
  - `VITE_API_BASE_URL=https://<your-backend>.vercel.app`
- Redeploy the frontend whenever `VITE_API_BASE_URL` changes (Vite bakes `VITE_*` variables at build time).

### Serverless Caveats on Vercel
- **Session Duration & State**: WebSocket connections close when the function hits `maxDuration` (300s Hobby / 800s Pro). SQLite automatically falls back to ephemeral `/tmp/sd_interview.db` when `VERCEL` is set, so cross-instance reconnects or cold starts will not preserve durable session history unless backed by an external database/store.
- **LLD Sandbox**: `/usr/bin/bwrap` is unavailable in Vercel Functions, so code execution automatically falls back to `sys.executable` with `sys.addaudithook` and POSIX `resource` limits inside `/tmp`.
