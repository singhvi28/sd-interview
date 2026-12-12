# 🏛️ SD Interview Studio: System Architecture & Technical Specifications

> **Document Version**: 3.0.0  
> **Status**: Systems Architecture Reference  
> **Repository Root**: `/home/singhvi28/Desktop/sd-interview`  
> **Production Deployment**: `https://sd-interview.fly.dev` (Fly.io `lhr`, persistent SQLite volume + GitHub Actions CI/CD)

---

## 1. Executive Summary & Problem Scope

The **SD Interview Studio** is a full-duplex, multimodal technical interview platform engineered for simulated **High-Level System Design (HLD)** and **Low-Level Object-Oriented Design (LLD)** interviews calibrated across `Entry`, `Junior`, `Mid`, and `Senior` engineering levels.

Traditional conversational LLM wrappers suffer from four fatal systems limitations when applied to spoken technical interviews:
1. **Turn-Taking Failures & Conversational Trampling**: Naive voice agents initiate LLM completion on every brief acoustic silence (500–1000ms), constantly interrupting candidates who are sketching architectures, calculating back-of-the-envelope capacity, or pausing to think.
2. **Untrusted Code Execution & Hijacking Vulnerabilities**: Running untrusted candidate code in unconstrained host subprocesses or passing untrusted user input to tool-equipped autonomous agents creates severe Remote Code Execution (RCE) and Cross-Site WebSocket Hijacking (CSWSH) attack surfaces.
3. **Synthetic Speech Latency & Browser Voice Fragmentation**: Waiting for an LLM to complete a full multi-paragraph response before initiating Text-to-Speech (TTS) introduces 4–8 seconds of latency, while browser-only STT/TTS varies wildly across Chrome, Brave, Firefox, and Linux.
4. **Diagram Blindness**: Text-only prompts cannot see spatial layout, visual grouping, or missing redundancy on a candidate's whiteboard.

This architecture addresses these challenges through a **single-owner session actor state machine**, **multimodal PNG + graph-topology whiteboard sync**, **native Gemini audio STT + server-side Edge-TTS (`/api/tts`) with sentence-chunked streaming and barge-in synchronization**, a **defense-in-depth Linux isolation sandbox**, **hardened SQLite WAL persistence**, and **stateless HMAC-SHA256 WebSocket authentication**.

---

## 2. High-Level System Architecture

```mermaid
flowchart TD
    subgraph Client ["Frontend: Browser Client (React 18 + Vite + Tailwind)"]
        UI[Interview Studio UI + PastSessionsModal + ChatSidebar]
        Whiteboard[Excalidraw Whiteboard + Stencils + PNG Snapshot Export]
        CodeEditor[Monaco Editor + Multi-Tab Python 3.12]
        STT[MediaRecorder Native Audio -> Gemini STT + Web Speech Fallback]
        TTS[Sentence-Chunked Edge-TTS MP3 Player + Web Speech Fallback]
        FloorCtrl[Floor Control: Mic, Thinking Mode 'T', Check-In, End Interview]
        DossierUI[Grounded Evaluation Dossier Modal]
    end

    subgraph SecurityGateway ["Security & Transport Layer (FastAPI / Uvicorn)"]
        TokenAuth["POST /api/auth/ws-token (HMAC-SHA256 Signed Ephemeral Tokens)"]
        OriginFilter["CSWSH Origin Validation (ALLOWED_ORIGINS + ALLOWED_ORIGIN_REGEX)"]
        WSGateway["WebSocket Gateway: /ws/interview (Protocol v2)"]
        TtsAPI["POST /api/tts (Edge-TTS MP3 Synthesis)"]
        SessionsAPI["GET /api/sessions & /api/sessions/{id}"]
    end

    subgraph ActorEngine ["Session Actor Engine (Single-Owner State Machine)"]
        Actor[SessionActor: Invariant State Machine]
        SeqAck[Monotonic Sequence Tracker & Ring Buffer]
        Chunker[SentenceChunker: Lookahead Sentence Boundary Buffer]
        ContextMgr[RollingContextManager: Sliding Window & System Prompt Pinning]
        RuleEngine[Graph Extractor + Architecture Linter]
        FillerEngine[FillerWordTracker: Contextual Disambiguation & Active Speaking FPM]
    end

    subgraph ExecutionPersistence ["Execution & Persistence Subsystems"]
        Sandbox[SandboxRunner: Bubblewrap / Audit Hook + POSIX rlimit Isolation]
        DB[(Hardened SQLite WAL + 4 Indexes on /data Fly Volume)]
        LLMGateway[LLM Provider Gateway: Gemini 3 Flash / Agy CLI / FakeProvider]
    end

    %% Client Security Handshake
    UI -->|1. Fetch Ephemeral HMAC Token| TokenAuth
    UI -->|2. Connect with Origin & Token| OriginFilter
    OriginFilter --> WSGateway

    %% Bi-directional WebSocket Protocol v2
    WSGateway <-->|Action Envelopes & Event Streams| Actor
    Actor <--> SeqAck
    Actor --> Chunker
    Chunker -->|interviewer_sentence chunks| WSGateway
    WSGateway --> TTS
    TTS -->|POST /api/tts| TtsAPI
    STT -->|candidate_audio / candidate_speech| WSGateway
    Whiteboard -->|diagram_update: JSON + base64 PNG| WSGateway

    %% Subsystem Interactions
    Actor <--> ContextMgr
    Actor <--> FillerEngine
    Actor --> RuleEngine
    Actor <--> DB
    Actor <--> LLMGateway
    CodeEditor -->|POST /api/run-code & /api/run-tests| Sandbox
    UI -->|Past Sessions Replay| SessionsAPI
    SessionsAPI --> DB
```

---

## 3. Core Architectural Subsystems

### A. Single-Owner Session Actor & Protocol v2 (`backend/app/session_actor.py`)
To prevent concurrent race conditions across async events, each interview session is owned by an isolated `SessionActor` running an invariant state machine:

```
┌─────────┐       start       ┌───────────┐   LLM stream start   ┌──────────┐
│  IDLE   │ ────────────────> │ GENERATING│ ───────────────────> │ SPEAKING │
└─────────┘                   └───────────┘                      └──────────┘
     ▲                              │                                  │
     │                              │ [NO_RESPONSE]                    │ Candidate speaks
     │                              ▼                                  │ (Barge-in)
     │                        ┌───────────┐                            ▼
     └─────────────────────── │ LISTENING │ <──────────────────────────┘
            end_interview     └───────────┘      interviewer_speech_end
```

#### Protocol v2 Guarantees:
- **Strict Monotonic Ordering**: Every server envelope contains an incrementing integer `seq` and turn `epoch`.
- **Client Acknowledgments**: The browser acknowledges received sequence numbers (`action: client_ack`).
- **Resilient Resume & SQLite Rehydration**: On network interruption or server restart, the client connects with `action: client_resume`, providing `session_id` and `last_seq`. If the actor is still in memory, unacknowledged envelopes are replayed from its 100-item ring buffer; if the server restarted, `main.py` rehydrates session metadata and prior turns from SQLite before attaching the socket.

---

### B. Sandboxed Code Execution Subsystem (`backend/app/sandbox.py`, `backend/app/code_runner.py`)
Candidate-submitted Python code represents untrusted input. The execution engine enforces a multi-tiered **defense-in-depth isolation boundary**:

1. **Bubblewrap Linux Container Isolation (`bwrap`)**:
   - Filesystem: Mounts `/usr`, `/lib`, `/lib64`, and `/bin` read-only (`--ro-bind`). Mounts a minimal transient `tmpfs` at `/tmp`. The host user directory (`~/.ssh`, `~/.config`) and project source tree are completely unmapped.
   - Network Denial: Invoked with `--unshare-net` to detach the network namespace, eliminating data exfiltration risks.
   - User/PID Namespace Isolation: Runs in isolated user and PID namespaces with `--die-with-parent`.
2. **In-Process Security Guard Fallback**:
   When `/usr/bin/bwrap` or unprivileged user namespaces are unavailable (e.g., standard Docker/Fly.io containers), execution automatically falls back to a supervised security wrapper:
   - Audit Hooks (`sys.addaudithook`): Intercepts and blocks `socket.*` operations and unauthorized file reads (`/etc/shadow`, `~/.ssh`).
   - POSIX Resource Limits (`resource.setrlimit`): Enforces `RLIMIT_AS` (256 MB memory ceiling), `RLIMIT_NPROC` (16–32 processes to neutralize fork bombs), `RLIMIT_CPU` (5 seconds CPU time), and `RLIMIT_FSIZE` (2 MB file writes).
   - Process Group Supervision: Spawns the runner via `os.setsid()` and terminates rogue child/grandchild processes across the entire process group with `os.killpg()` upon timeout.

---

### C. Direct Multimodal LLM Provider Gateway & Rolling Context Manager (`backend/app/providers/`)
Inference is decoupled behind a provider-agnostic `LLMProvider` gateway:

- **Provider Hierarchy (`backend/app/providers/__init__.py`)**:
  - `GeminiProvider` (Default): Direct Google GenAI SDK (`google-genai`) streaming client targeting **`gemini-3-flash-preview`**. Supports:
    - Streaming text completions with persistent `system_instruction` across turns.
    - **Multimodal Vision**: Attaches latest whiteboard PNG snapshot (`image_bytes`, `image/png`) via `types.Part.from_bytes(...)`.
    - **Native Audio STT**: `transcribe_audio(audio_bytes, mime_type)` transcribes raw candidate audio verbatim, preserving vocalized fillers (`um`, `uh`, `like`) that browser STT typically strips.
    - Zero agentic shell tools to eliminate prompt-injection RCE paths.
  - `AgyCLIProvider`: Optional local fallback utilizing `agy` in headless NDJSON stream mode when no `GEMINI_API_KEY` is configured.
  - `FakeProvider`: Deterministic in-memory test double for zero-cost, hermetic unit and E2E testing.
- **Rolling Context Manager (`backend/app/providers/context_manager.py`)**:
  - Enforces a bounded sliding window of recent turns plus summary compaction while preserving the pinned system prompt and problem rubric on every stateless `GeminiProvider` turn.

---

### D. Streaming Audio Pipeline, Edge-TTS & Barge-In Synchronization (`backend/app/sentence_chunker.py`, `backend/app/main.py`, `frontend/src/hooks/`)
To achieve sub-second conversational latency and cross-browser audio reliability:

1. **Dual-Path Candidate STT (`useSpeechRecognition.ts`)**:
   - Records raw microphone audio via `MediaRecorder` and sends base64 audio (`action: "candidate_audio"`) to `SessionActor._action_candidate_audio`, which transcribes verbatim via `GeminiProvider.transcribe_audio()` so filler disfluencies are preserved.
   - Supports browser Web Speech API fallback and direct typed text input in `ChatSidebar.tsx`.
2. **Lookahead Sentence Boundary Buffering (`SentenceChunker`)**:
   - Buffers initial tokens against `[NO_RESPONSE]` prefix to guarantee zero UI flicker on suppressed turns.
   - Splits streaming tokens on true sentence boundaries (`.`, `!`, `?`), filtering false positives (`e.g.`, `i.e.`, `vs.`, `3.14`), and immediately dispatches `interviewer_sentence` envelopes.
3. **Server-Side Edge-TTS (`POST /api/tts`)**:
   - Synthesizes each sentence chunk to MP3 audio via `edge-tts` (`en-US-AndrewNeural`, `rate="+5%"`), eliminating OS/browser voice failures on Brave, Firefox, and Linux, with Web Speech fallback.
4. **Sub-50ms Barge-In Cancellation**:
   - When the candidate interrupts, the client immediately halts active audio playback, clears its sentence queue, and sends `tts_interrupted` / `candidate_speech`. The actor cancels the in-flight LLM generation task and truncates the canonical transcript to `spoken_chars`.

---

### E. Graph Topology Extraction & Architecture Rules Engine (`backend/app/analysis/`)
Whiteboard stencils are converted into a directed graph $G = (V, E)$ alongside periodic PNG snapshots (`image_png BLOB` in `diagram_snapshots`):

- **Adjacency & Direction Analysis (`graph_extractor.py`)**: Parses Excalidraw shapes and arrow `startBinding`/`endBinding` links into typed nodes and directed edges.
- **Automated Anti-Pattern Verification (`arch_lint.py`)**:
  - *Single Point of Failure (SPOF)*: Critical stateful/routing nodes with no redundant replica siblings.
  - *Unbuffered Asynchronous Ingestion*: Heavy compute workers writing directly to databases without intermediate queueing.
  - *Client Direct-to-Database Exposure*: Client nodes directly connecting to storage layers without an API Gateway or Load Balancer.
  - *Orphan Nodes & Circular Dependencies*: Disconnected components and directed cycles.

---

### F. Contextual Verbal Crutch Disambiguation (`backend/app/filler_tracker.py`)
- **Contextual Syntactic Filtering**: Disambiguates `like` (preposition/verb vs hesitation crutch), `right` (adjective/adverb vs trailing tag `"..., right?"`), `well` (adverb vs leading filler), and `actually`.
- **Active Speaking Time Normalization**: Accumulates **Active Candidate Speaking Minutes** from utterance `duration_sec` rather than wall-clock session time so silent diagramming or interviewer speech never dilutes FPM.

---

### G. Hardened SQLite WAL Persistence (`backend/app/db/`)
All sessions, turns, code snapshots, diagram snapshots (including `image_png BLOB`), and evaluations are stored in SQLite via `aiosqlite`:
- **Per-Connection PRAGMAs (`database.py`)**: `foreign_keys = ON` (enforces `ON DELETE CASCADE`), `busy_timeout = 10000` (10s retry on write contention), `synchronous = NORMAL` (safe in WAL mode without per-commit fsync stalls), `temp_store = MEMORY`.
- **WAL Mode + Graceful Shutdown Checkpoint**: `PRAGMA journal_mode = WAL;` on init and `PRAGMA wal_checkpoint(TRUNCATE);` in FastAPI `lifespan` shutdown.
- **Schema Versioning & Secondary Indexes**: `PRAGMA user_version = 1` (`SCHEMA_VERSION = 1`) plus 4 indexes (`idx_sessions_created_at`, `idx_turns_session_id`, `idx_code_snapshots_session_id`, `idx_diagram_snapshots_session_id`) eliminating full table scans on Past Sessions listing and session detail hydration.

---

## 4. Threat Model & Security Boundary

```
[Untrusted Webpage]         [Untrusted Candidate]
        │                            │
        │ CSWSH Attack               │ Audio / Canvas / Code Input
        ▼                            ▼
┌────────────────────────────────────────────────────────────────┐
│ Perimeter Security Gate                                        │
│ - Localhost Default (127.0.0.1); 0.0.0.0:8080 inside Fly.io    │
│ - Origin Header Verification (ALLOWED_ORIGINS + REGEX)         │
│ - Stateless HMAC-SHA256 Signed Ephemeral Tokens (60s TTL, jti) │
└──────────────────────────────┬─────────────────────────────────┘
                               │
                               ▼
┌────────────────────────────────────────────────────────────────┐
│ Application Boundary                                           │
│ - Zero-Tool LLM Gateway (No RCE via Prompt Injection)          │
│ - Sandboxed Code Runner (bwrap / Audit Hook + rlimit + killpg) │
│ - Parameterized SQLite Queries + Bounded Base64 Blob Decoding  │
└────────────────────────────────────────────────────────────────┘
```

### Attack Vectors & Mitigations
| Threat | Attack Path | Mitigation |
| :--- | :--- | :--- |
| **Cross-Site WebSocket Hijacking (CSWSH)** | Malicious third-party website opens a WebSocket to `/ws/interview`. | Strict `Origin` validation against `ALLOWED_ORIGINS` / `ALLOWED_ORIGIN_REGEX`. Mandatory 60s HMAC-SHA256 signed token (`POST /api/auth/ws-token`) verified with `hmac.compare_digest` and single-use `jti` replay guard. |
| **Remote Code Execution via Prompt Injection** | Candidate speaks or inputs prompt injection instructing LLM to run shell commands. | `GeminiProvider` operates with zero system tools or command-execution primitives enabled. |
| **Sandbox Breakout / Host Compromise** | Candidate runs `open("~/.ssh/id_rsa")`, fork bomb, or outbound socket exfiltration. | `bwrap` namespace isolation (`--unshare-net`, read-only binds) with automatic fallback to `sys.addaudithook`, POSIX `RLIMIT_AS`/`RLIMIT_NPROC`/`RLIMIT_CPU`, and `os.killpg` process-group termination. |
| **Memory Exhaustion via Multimodal Payloads** | Oversized base64 PNG or audio payloads over WebSocket. | `_decode_base64_blob()` enforces strict byte caps before decoding or persisting to SQLite. |

---

## 5. Physical Latency Budget

| Pipeline Stage | Budget | Architectural Optimization |
| :--- | :--- | :--- |
| **STT Finalization** | 150–450ms | Native Gemini audio transcription (`transcribe_audio`) or browser interim STT finalization. |
| **Network Transit** | 5–40ms | Collocated WebSocket transport (Fly.io `lhr` edge TLS termination). |
| **Turn Intent & Floor Control** | 2–5ms | In-memory regex intent and thinking-mode evaluation. |
| **LLM First-Token Latency (TTFT)** | 250–400ms | `gemini-3-flash-preview` streaming via `google-genai` async client. |
| **Sentence Chunker Processing** | 100–180ms | Incremental lookahead buffering; releases Sentence 1 (~10 words) immediately. |
| **Audio Synthesis Startup** | 80–250ms | Server-side Edge-TTS (`/api/tts`) MP3 synthesis per sentence chunk (or Web Speech fallback). |
| **Total System Turn Latency** | **~600–1,300ms** | **Pipelined sentence-by-sentence playback begins well before full LLM completion.** |

---

## 6. Deployment & CI/CD Architecture

- **Container Packaging (`Dockerfile`, `.dockerignore`)**: Multi-stage build — Stage 1 (`node:20-slim`) runs `npm ci && npm run build` for the Vite React SPA; Stage 2 (`python:3.12-slim`) installs `backend/requirements.txt` and serves both FastAPI APIs/WebSockets and static `frontend/dist` on `0.0.0.0:8080`.
- **Fly.io Runtime (`fly.toml`)**: Single-Machine (`--ha=false`) `shared-cpu-1x` (1 GB RAM) in `lhr` with `auto_stop_machines = 'stop'`, `auto_start_machines = true`, `/api/health` HTTP checks every 30s, and a 1 GB encrypted persistent Fly Volume (`sd_interview_data`) mounted at `/data` (`SQLITE_DB_PATH=/data/sd_interview.db`). Secrets (`GEMINI_API_KEY`, `AUTH_SECRET`) are injected via `fly secrets`.
- **GitHub Actions CI/CD (`.github/workflows/ci-cd.yml`)**:
  - Runs `backend-test` (Python 3.12, 57 unit + E2E tests) and `frontend-build` (Node 20, `tsc && vite build`) in parallel on pushes and PRs to `main` (ignoring `**.md`).
  - Gates `deploy` (`flyctl deploy --remote-only --ha=false`) on both CI jobs passing on `main`, followed by a 5-attempt live health verification against `https://sd-interview.fly.dev/api/health`.

---

## 7. Failure Modes & Graceful Degradation

1. **Abrupt WebSocket Disconnection / Container Restart**: Client reconnects with a fresh HMAC token and sends `action: client_resume` with `session_id` and `last_seq`. In-memory actors replay from the 100-item ring buffer; after a cold restart, `main.py` rehydrates session metadata and turns from SQLite on `/data/sd_interview.db`.
2. **LLM Provider API Error / Rate Limit**: `SessionActor` catches provider exceptions, emits an explicit `error` envelope to the UI, and returns cleanly to `LISTENING` without wedging the state machine.
3. **Sandbox Timeout / Infinite Loop**: Hard timeout triggers `SIGKILL` across the entire process group (`os.killpg`) without blocking the FastAPI event loop.
4. **TTS Unavailable**: If `/api/tts` returns 503 or audio playback is blocked, the frontend falls back to browser SpeechSynthesis while streaming full text to `ChatSidebar`.

---

## 8. Repository Structure Reference

```
sd-interview/
├── .github/workflows/ci-cd.yml  # GitHub Actions CI/CD (tests, build, gated Fly.io deploy)
├── Dockerfile                   # Multi-stage Node 20 + Python 3.12 production image
├── .dockerignore                # Excludes tests, node_modules, local DBs, transcripts
├── fly.toml                     # Fly.io config (lhr, /data volume, /api/health check)
├── backend/
│   ├── app/
│   │   ├── config.py            # Zero-dep .env loader, HOST/PORT, GEMINI_MODEL, CORS
│   │   ├── auth.py              # Stateless HMAC-SHA256 WS tokens + jti replay guard + CSWSH
│   │   ├── session_actor.py     # Single-owner state machine, audio STT, PNG snapshots, Protocol v2
│   │   ├── providers/           # LLM Gateway: Base, Gemini 3 Flash, Agy CLI, Fake, ContextManager
│   │   ├── analysis/            # Topology extraction (graph_extractor.py) & Rules (arch_lint.py)
│   │   ├── db/                  # Hardened SQLite WAL (database.py, models.py, repository.py)
│   │   ├── sentence_chunker.py  # Streaming sentence boundary chunker & lookahead buffer
│   │   ├── sandbox.py           # Defense-in-depth sandbox runner (bwrap + audit hooks + rlimit)
│   │   ├── code_runner.py       # Python code and unittest runner wrapping sandbox
│   │   ├── filler_tracker.py    # Syntactic verbal crutch analyzer & active speaking FPM
│   │   ├── report_generator.py  # Entry–Senior anchored rubrics & grounded citation validator
│   │   └── main.py              # FastAPI REST, /api/tts, /ws/interview, static SPA mount
│   └── tests/                   # 57 automated unit, persistence, security, chaos & E2E tests
├── frontend/
│   ├── src/
│   │   ├── components/          # Header, SetupModal, HldCanvas, LldEditor, VoiceHub, ChatSidebar, PastSessionsModal, ReportModal
│   │   ├── hooks/               # useInterviewSocket, useSpeechRecognition, useSpeechSynthesis
│   │   └── App.tsx              # Main studio orchestration container
└── ARCH.md                      # Systems architecture & technical specifications
```
