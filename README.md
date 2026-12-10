# 🎙️ SD Interview Studio: HLD & LLD Practice Suite

> A production-grade technical interview practice platform powered by **Google Gemini 3 Flash** (with optional **`agy` CLI** fallback), purpose-built for practicing **High-Level Design (HLD)** and **Low-Level Design (LLD)** interviews.
>
> 🌐 **Live Demo**: [https://sd-interview.fly.dev](https://sd-interview.fly.dev)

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
- **Multimodal Diagram Context Sync**: Canvas topology and PNG whiteboard snapshots are automatically sent to the interviewer so it can visually inspect and critique your architecture in real time.

### 2. Low-Level Design (LLD) Studio
- **Monaco Code Editor**: VS Code editor engine with Python 3.12 syntax highlighting, auto-complete, and multi-file tabs (`solution.py`, `test_solution.py`).
- **Sandboxed Python 3.12 Runner**: Executes your code inside an isolated sandbox (`bwrap` when available, with audit-hook + POSIX resource-limit fallback) and a 10-second timeout guard.
- **Integrated Terminal**: Displays stdout, stderr, execution duration (ms), and exit codes.
- **Unit Test Runner**: One-click execution of `python3 -m unittest test_solution.py` with instant pass/fail feedback.

### 3. Voice Mode, Text Chat & In-Person Simulation
- **Native Gemini Audio STT**: Records microphone audio for accurate transcription directly via Gemini (with browser Web Speech API support), plus direct text chat input in the sidebar.
- **Server-Side Edge-TTS**: Synthesizes interviewer speech to MP3 via `/api/tts` (`edge-tts`) so audio playback works reliably across Chrome, Brave, Firefox, and Linux without OS voice dependencies.
- **Barge-in / Interruption Support**: Candidate speech immediately silences the interviewer.
- **Controls**: One-click Microphone Mute/Unmute toggle.

### 4. Turn-Taking Intelligence & Floor Control
- **`[🤔 Thinking Out Loud]` Mode**:
  - Hotkey or button toggle.
  - Allows you to calculate numbers, brainstorm trade-offs, or sketch on the whiteboard out loud.
  - Transcripts and filler words are still tracked for communication scoring, while the AI interviewer is **strictly prevented from interrupting**.
- **Silence Windowing**: 3.5-second natural silence threshold before evaluating turn handoffs.
- **Prompt Guardrails & `[NO_RESPONSE]` Token**: The interviewer model outputs `[NO_RESPONSE]` when you are working through thoughts, suppressing unnecessary chatter.

### 5. Real-Time Filler Word Tracking & Speech Analytics
- **Vocalized Pauses**: Tracks `um`, `uh`, `ah`, `er`, `hmm`.
- **Discourse Crutches**: Tracks `like`, `basically`, `actually`, `literally`, `honestly`, `you know`, `right`, `sort of`, `kind of`, `I mean`, `at the end of the day`.
- **Metrics Computed**: Total fillers & per-word breakdown, **Fillers Per Minute (FPM)**, clean speech percentage, and a live FPM meter in the status bar.

### 6. Calibrated Seniority Levels, Past Sessions & Evaluation Report
- **Seniority Levels**: `Entry`, `Junior`, `Mid`, and `Senior`.
- **Persistent Session History**: Hardened SQLite (WAL mode) persistence with a **Past Sessions** UI to revisit transcripts, snapshots, and past evaluations.
- **Dedicated `[End Interview]` Button**: Concludes the session at any time and generates a calibrated report:
  - Executive summary and hiring verdict (`Strong Hire`, `Hire`, `Lean Hire`, `Lean No Hire`, `No Hire`).
  - 1-to-5 star rubric across 6 dimensions.
  - Architectural strengths, blind spots, and missed edge cases.
  - Dedicated verbal delivery and filler word scorecard with coaching recommendations.
  - Reference solution for the problem.

---

## 📦 Local Quickstart

### 1. Configure Environment
Copy `.env.example` to `.env` and add your Gemini API key:
```bash
cp .env.example .env
# Set GEMINI_API_KEY=... in .env
```

### 2. Start the Production Server
Build the frontend once (`cd frontend && npm install && npm run build`) and run:
```bash
./start.sh
```
Then open **[http://localhost:8000](http://localhost:8000)**.

### 3. Development Mode (Hot-Reload)
To run the Vite dev server with hot-reload alongside FastAPI:
```bash
./start.sh --dev
```
Then open **[http://localhost:5173](http://localhost:5173)**.

---

## 🧪 Running Automated Tests

Run the full backend test suite (SQLite persistence, session actor, security headers, code runner sandbox, filler tracker, providers, and E2E WebSocket protocol tests):
```bash
PYTHONPATH=backend python3 -m unittest discover -s backend/tests
```

---

## 🪁 Deploying on Fly.io (Recommended)

This repository includes a multi-stage [`Dockerfile`](./Dockerfile) (builds the Vite React frontend and serves it from the FastAPI backend on port `8080`) and [`fly.toml`](./fly.toml) configured with a persistent SQLite volume.

### 1. Launch & Create Persistent Volume
```bash
fly launch --no-deploy --ha=false
fly volumes create sd_interview_data --region lhr --size 1
```
Update `ALLOWED_ORIGINS` in [`fly.toml`](./fly.toml) to match your app URL (e.g., `https://<your-app>.fly.dev`).

### 2. Set Secrets & Deploy
```bash
fly secrets set \
  GEMINI_API_KEY="<your-gemini-api-key>" \
  AUTH_SECRET="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"

fly deploy --ha=false
```

### 3. Verify
```bash
fly status
curl https://<your-app>.fly.dev/api/health
```
> **Note**: Use `--ha=false` (single Machine) so in-memory WebSocket session actors and the attached SQLite volume at `/data/sd_interview.db` stay on a single node.
