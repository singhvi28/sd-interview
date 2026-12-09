# 🏛️ SD Interview Studio: System Architecture & Technical Specifications

> **Document Version**: 2.0.0  
> **Status**: Systems Architecture Reference  
> **Repository Root**: `/home/singhvi28/Desktop/sd-interview`

---

## 1. Executive Summary & Problem Scope

The **SD Interview Studio** is a full-duplex conversational technical interview platform engineered for simulated **High-Level System Design (HLD)** and **Low-Level Object-Oriented Design (LLD)** interviews. The platform is designed to model the conversational dynamics, architectural rigor, and evaluation rubrics of senior engineering interviews at Tier-1 technology companies.

Traditional conversational LLM wrappers suffer from three fatal systems limitations when applied to spoken technical interviews:
1. **Turn-Taking Failures & Conversational Trampling**: Naive voice agents initiate LLM completion on every brief acoustic silence (500–1000ms), constantly interrupting candidates who are sketching architectures, calculating back-of-the-envelope capacity, or pausing to think.
2. **Untrusted Code Execution & Hijacking Vulnerabilities**: Running untrusted candidate code in unconstrained host subprocesses or passing untrusted user input to tool-equipped autonomous agents creates severe Remote Code Execution (RCE) and Cross-Site WebSocket Hijacking (CSWSH) attack surfaces.
3. **Synthetic Speech Latency**: Waiting for an LLM to complete an entire multi-paragraph response before initiating Text-to-Speech (TTS) introduces 4–8 seconds of latency, destroying conversational realism.

This architecture addresses these challenges through a **single-owner session actor state machine**, **sentence-chunked streaming audio with barge-in synchronization**, a **defense-in-depth Linux isolation sandbox**, and **syntactic verbal crutch disambiguation**.

---

## 2. High-Level System Architecture

```mermaid
flowchart TD
    subgraph Client ["Frontend: Browser Client (React 18 + Vite + Tailwind)"]
        UI[Interview Studio UI]
        Whiteboard[Excalidraw Whiteboard + Arch Stencils]
        CodeEditor[Monaco Editor + Multi-Tab Python]
        STT[Web Speech STT + Interim Stream]
        TTS[Sentence-Chunked Audio Synthesizer]
        FloorCtrl[Floor Control: Mic, Thinking Mode 'T', End Interview]
        DossierUI[Grounded Evaluation Dossier Modal]
    end

    subgraph SecurityGateway ["Security & Transport Layer (FastAPI 127.0.0.1)"]
        TokenAuth[HTTP POST /api/auth/ws-token Ephemeral Single-Use Tokens]
        OriginFilter[CSWSH Origin Validation Middleware]
        WSGateway["WebSocket Gateway: /ws/interview (Protocol v2)"]
    end

    subgraph ActorEngine ["Session Actor Engine (Single-Owner State Machine)"]
        Actor[SessionActor: Invariant State Machine]
        SeqAck[Monotonic Sequence Tracker & Resume Buffer]
        Chunker[StreamingSentenceChunker: Lookahead Sentence Boundary Buffer]
        ContextMgr[RollingContextManager: Token Budget & Candidate Pinning]
        RuleEngine[ArchitectureRuleEngine: Graph Anti-Pattern Detection]
        FillerEngine[FillerWordTracker: Contextual Disambiguation & Speaking Time FPM]
    end

    subgraph ExecutionPersistence ["Execution & Persistence Subsystems"]
        Sandbox[Dedicated SandboxRunner: Bubblewrap & POSIX Audit Hook Isolation]
        DB[(Durable SQLite Persistence: WAL Mode + SessionRepository)]
        LLMGateway[LLM Provider Gateway: Direct SDK / CLI Fallback / FakeProvider]
    end

    %% Client Security Handshake
    UI -->|1. Fetch Ephemeral Token| TokenAuth
    UI -->|2. Connect with Origin & Token| OriginFilter
    OriginFilter --> WSGateway

    %% Bi-directional WebSocket Protocol v2
    WSGateway <-->|Action Envelopes & Event Streams| Actor
    Actor <--> SeqAck
    Actor --> Chunker
    Chunker -->|interviewer_sentence chunks| WSGateway
    WSGateway --> TTS
    STT -->|candidate_speech + duration_sec| WSGateway

    %% Subsystem Interactions
    Actor <--> ContextMgr
    Actor <--> FillerEngine
    Actor --> RuleEngine
    Actor <--> DB
    Actor <--> LLMGateway
    CodeEditor -->|POST /api/run-code| Sandbox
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
- **Strict Monotonic Ordering**: Every server envelope contains an incrementing integer `seq`.
- **Client Acknowledgments**: The browser acknowledges received sequence numbers (`action: client_ack`).
- **Resilient Resume**: On network interruption or page reload, the client connects with `action: client_resume`, providing `session_id` and `last_seq`. The actor replays unacknowledged envelopes from its ring buffer without dropping turns.

---

### B. Sandboxed Code Execution Subsystem (`backend/app/code_runner.py`)
Candidate-submitted Python code represents untrusted input. The execution engine enforces a multi-tiered **defense-in-depth isolation boundary**:

1. **Bubblewrap Linux Container Isolation (`bwrap`)**:
   - Filesystem: Mounts `/usr`, `/lib`, `/lib64`, and `/bin` read-only (`--ro-bind`). Mounts a minimal transient `tmpfs` at `/tmp`. The host user directory (`~/.ssh`, `~/.config`) and project source tree are completely unmapped.
   - Network Denial: Invoked with `--unshare-net` to detach the network namespace, completely eliminating data exfiltration risks.
   - User Namespace Isolation: Runs in an isolated user and PID namespace (`--unshare-user`, `--unshare-pid`).
2. **In-Process Security Guard Fallback**:
   When unprivileged user namespaces are prohibited in nested container environments, execution falls back to a supervised security wrapper:
   - Audit Hooks (`sys.addaudithook`): Intercepts and blocks all `socket.*` operations and unauthorized file reads (`/etc/shadow`, `~/.ssh`).
   - POSIX Resource Limits (`resource.setrlimit`): Enforces `RLIMIT_AS` (256 MB memory ceiling), `RLIMIT_NPROC` (16 processes to neutralize fork bombs), `RLIMIT_CPU` (5 seconds CPU time), and `RLIMIT_FSIZE` (2 MB file writes).
   - Process Group Supervision: Spawns the runner via `os.setsid()` and terminates rogue child/grandchild processes across the entire process group with `os.killpg()` upon timeout.

---

### C. Direct LLM Provider Gateway & Rolling Context Manager (`backend/app/llm_gateway.py`, `backend/app/context_manager.py`)
Inference is decoupled from heavyweight CLI agent wrappers via a provider-agnostic gateway:

- **Provider Hierarchy**:
  - `GeminiProvider`: Direct API client leveraging Google GenAI SDK with streaming text completions. Operates without agentic shell tools to eliminate prompt injection RCE paths.
  - `AgyCLIProvider`: Fallback provider utilizing `agy` in headless NDJSON stream mode.
  - `FakeProvider`: Deterministic in-memory test double for zero-cost, hermetic integration testing.
- **Rolling Context Manager**:
  - Enforces a fixed token budget (default 8,192 tokens) using sliding-window compaction.
  - Anchors foundational system instructions and initial problem requirements.
  - Prioritizes recent conversational turns and Whiteboard/Code context deltas, preventing unbounded context expansion and mid-session context exhaustion.

---

### D. Streaming Audio Pipeline & Barge-In Synchronization (`backend/app/sentence_chunker.py`, `frontend/src/hooks/useSpeechSynthesis.ts`)
To achieve sub-second conversational latency, generation is coupled with sentence-chunked streaming:

1. **Lookahead Sentence Boundary Buffering**:
   As the LLM emits token deltas, the `StreamingSentenceChunker` accumulates text and scans for valid English sentence terminators (`.`, `!`, `?`). A regex lookahead engine filters false positives (e.g., abbreviations like `e.g.`, `i.e.`, `vs.`, and decimals `3.14`).
2. **Pipelined Playback**:
   The first completed sentence (~8–15 words) is immediately dispatched over WebSocket as an `interviewer_sentence` event. The browser synthesizes and speaks sentence 1 while the backend and LLM continue generating sentence 2.
3. **Sub-50ms Barge-In Cancellation**:
   When the candidate begins speaking, the browser client immediately cancels local speech synthesis (`speechSynthesis.cancel()`), discards queued audio buffers, and transmits a barge-in truncation notice to the backend. The actor cancels in-flight LLM generations and returns to `LISTENING`.

---

### E. Graph Topology Extraction & Architecture Rules Engine (`backend/app/graph_extractor.py`, `backend/app/rule_engine.py`)
Whiteboard stencils are converted into a directed graph structure $G = (V, E)$, enabling automated rule evaluation:

- **Adjacency & Direction Analysis**: Elements (Compute, Database, Cache, Load Balancer, Queue) are parsed into nodes with incoming and outgoing directional edges.
- **Automated Anti-Pattern Verification**:
  - *Single Point of Failure (SPOF)*: Nodes with in-degree > 1 but zero redundant replica siblings.
  - *Unbuffered Asynchronous Ingestion*: Heavy compute workers communicating directly with write databases without intermediate queueing (e.g., Kafka / SQS).
  - *Client Direct-to-Database Exposure*: Client nodes directly connecting to storage layers without an API Gateway or Load Balancer.
  - *Circular Architectural Dependency*: Cycle detection over directed edges indicating deadlock or distributed race risks.

---

### F. Contextual Verbal Crutch Disambiguation (`backend/app/filler_tracker.py`)
Chrome's cloud Speech-to-Text normalizes away vocal disfluencies (`um`, `uh`). Naive regexes measuring `like`, `right`, and `actually` suffer from unacceptable false-positive rates. The tracking engine implements syntactic disambiguation:

1. **Contextual Syntactic Filtering**:
   - `like`: Differentiates comparative prepositions ("like a B-tree", "a cache like Redis") and verbs ("looks like") from filler hedges (hesitation comma `like, `, adjacent disfluencies `like uh`).
   - `right`: Differentiates adjectives ("the right shard") and adverbs ("right now") from terminal confirmation crutches ("..., right?").
   - `well`: Differentiates performance adverbs ("scales well") from leading discourse fillers ("Well, I think...").
   - `actually`: Differentiates factual verb modifiers ("it actually fails over") from filler crutches.
2. **Active Speaking Time Normalization**:
   Rather than dividing total fillers by wall-clock session duration (which artificially deflates FPM during long thinking pauses or interviewer monologues), the denominator accumulates **Active Candidate Speaking Minutes** directly from utterance durations.

---

## 4. Threat Model & Security Boundary

```
[Untrusted Webpage]         [Untrusted Candidate]
        │                            │
        │ CSWSH Attack               │ Spoken / Canvas / Code Input
        ▼                            ▼
┌─────────────────────────────────────────────────────────────┐
│ Perimeter Security Gate                                     │
│ - Localhost Binding (127.0.0.1)                             │
│ - Origin Header Verification (CSWSH Defense)                │
│ - Ephemeral Single-Use Auth Tokens (/api/auth/ws-token)     │
└─────────────────────────────┬───────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│ Application Boundary                                        │
│ - Zero-Tool LLM Gateway (No RCE via Prompt Injection)       │
│ - Sandboxed Code Runner (Bubblewrap / Net Unshare / Limits) │
│ - Parameterized SQLite Queries (SQLi Prevention)            │
└─────────────────────────────────────────────────────────────┘
```

### A. Attack Vectors & Mitigations
| Threat | Attack Path | Mitigation |
| :--- | :--- | :--- |
| **Cross-Site WebSocket Hijacking (CSWSH)** | Malicious third-party website connects to `ws://127.0.0.1:8000/ws/interview` via visitor's browser. | Strict `Origin` header validation against `ALLOWED_ORIGINS`. Mandatory single-use ephemeral tokens issued via HTTP POST. |
| **Remote Code Execution via Prompt Injection** | Candidate speaks or inputs prompt injection payload instructing LLM to execute shell commands. | LLM client operates as a pure text-completion model with zero system tools or command-execution primitives enabled. |
| **Sandbox Breakout / Host Compromise** | Candidate writes malicious Python code (`open("~/.ssh/id_rsa")`, fork bomb, socket exfiltration). | Bubblewrap namespace isolation, `--unshare-net` network denial, POSIX `RLIMIT_NPROC` and `RLIMIT_AS`, process-group SIGKILL supervision. |
| **Denial of Service (DoS)** | Client floods WebSocket with rapid connection loops or massive payloads. | Single-owner session isolation, ephemeral single-use token lifecycle, payload size limits. |

---

## 5. Physical Latency Budget

To maintain realistic conversational cadence, the system targets a total voice turn-around latency under **800ms**:

```
[Candidate Yields Turn]
   │
   ├─ STT Final Transcript Emission: 150ms ──────────┐
   ├─ WebSocket Transport: 5ms ──────────────────────┤
   ├─ Intent Filter & Floor Control: 2ms ────────────┤ Sub-turn overhead: ~160ms
   ├─ LLM Time-To-First-Token (TTFT): 280ms ─────────┤
   ├─ Sentence Boundary Chunker Accumulation: 120ms ─┘ First sentence ready: ~560ms
   ├─ WebSocket Delta Transit: 5ms ──────────────────┐
   └─ Browser SpeechSynthesis Startup: 45ms ─────────┴─ Audio output starts: ~610ms
```

| Pipeline Stage | Budget | Architectural Optimization |
| :--- | :--- | :--- |
| **STT Finalization** | 150–250ms | Client-side debounced final transcript emission upon speech cessation. |
| **Network Transit** | 5–15ms | Localhost / collocated WebSocket transport. |
| **Turn Intent Validation** | 2–5ms | In-memory regex intent and handoff evaluation. |
| **LLM First-Token Latency (TTFT)**| 250–350ms | Streamed completions with optimized system prompt length and medium reasoning tiers. |
| **Sentence Chunker Processing** | 100–180ms | Incremental lookahead buffering; releases Sentence 1 (~10 words) immediately. |
| **Audio Synthesis Startup** | 40–80ms | Browser Web Speech synthesis invoked immediately on first sentence delivery. |
| **Total System Turn Latency** | **550–880ms** | **Candidate hears response in < 900ms (within human conversational bounds).** |

---

## 6. Failure Modes & Graceful Degradation

1. **Abrupt WebSocket Disconnection (Wi-Fi Blip / Tab Refresh)**:
   - *Failure*: Browser connection closes unexpectedly mid-interview.
   - *Recovery*: Session state remains active in `active_sessions` and durable SQLite storage. Client establishes a new WebSocket connection with a fresh token, sending `action: client_resume` with the session ID and last acknowledged sequence number. The actor replays dropped packets and resumes turn-taking.
2. **LLM Provider API Outage or Rate Limit (429 / 503)**:
   - *Failure*: Primary Gemini SDK endpoint returns rate-limit or network timeout.
   - *Recovery*: LLM gateway triggers fallback sequence (retries with exponential backoff and jitter, falling back to local provider before reporting an intelligible conversational error to the candidate).
3. **Sandbox Code Execution Timeout or Infinite Loop**:
   - *Failure*: Candidate code runs `while True: pass` or attempts deadlocked thread joins.
   - *Recovery*: Subprocess supervisor enforces hard 10-second timeout, issuing `SIGKILL` across the entire process group (`os.killpg`). A structured timeout error is returned to the Monaco terminal without hanging the main FastAPI event loop.
4. **Speech Synthesis Crash or Missing Voice Hardware**:
   - *Failure*: Client browser fails to initialize Web Speech synthesis.
   - *Recovery*: Full dialogue text continues to stream synchronously to the chat transcript sidebar, allowing text-based continuation without conversational blocking.

---

## 7. Known Limitations & Future Systems Roadmap

1. **Browser Speech Recognition Normalization**:
   Browser-native `SpeechRecognition` normalizes some spoken disfluencies before emitting transcripts. Transitioning to a high-throughput server-side Whisper streaming engine over WebRTC would enable raw acoustic disfluency scoring.
2. **Single-Node Persistence Ceiling**:
   SQLite with WAL mode provides robust persistence for local studio sessions. Scaling to multi-tenant cloud deployments will require migrating session actors to a distributed partitioned store (e.g., PostgreSQL with Redis pub/sub).
3. **Nested Container Namespace Availability**:
   Bubblewrap requires unprivileged user namespace permissions (`sysctl kernel.unprivileged_userns_clone = 1`). In strictly sandboxed container environments where user namespaces are restricted, the runner relies on its POSIX audit hook and resource limit fallback.

---

## 8. Repository Structure Reference

```
sd-interview/
├── backend/
│   ├── app/
│   │   ├── config.py            # Localhost binding (127.0.0.1) & ALLOWED_ORIGINS
│   │   ├── auth.py              # Ephemeral single-use WebSocket tokens & CSWSH defense
│   │   ├── session_actor.py     # Single-owner state machine & WebSocket Protocol v2
│   │   ├── llm_gateway.py       # Direct LLM Provider Gateway (Gemini, CLI, FakeProvider)
│   │   ├── context_manager.py   # Rolling context manager with token budget & anchoring
│   │   ├── sentence_chunker.py  # Streaming sentence boundary chunker & audio buffer
│   │   ├── code_runner.py       # Defense-in-depth sandbox runner (bwrap + audit hooks)
│   │   ├── db.py                # Durable SQLite persistence layer (WAL mode)
│   │   ├── graph_extractor.py   # Excalidraw directed graph topology extractor
│   │   ├── rule_engine.py       # Architecture rule engine (SPOF, cycles, anti-patterns)
│   │   ├── personas.py          # Calibrated FAANG interviewer personas (Chen, Vance, Rostova)
│   │   ├── filler_tracker.py    # Syntactic verbal crutch analyzer & active speaking FPM
│   │   ├── report_generator.py  # Anchored rubrics & grounded citation validator
│   │   └── main.py              # FastAPI endpoints, security middleware & WS router
│   └── tests/                   # Automated unit, security, and lifecycle test suites
├── frontend/
│   ├── src/
│   │   ├── components/          # React studio components (Whiteboard, Code, VoiceHub)
│   │   ├── hooks/               # WebSocket v2, STT, and streaming sentence TTS hooks
│   │   └── App.tsx              # Main studio orchestration container
└── ARCH.md                      # Systems architecture & technical specifications
```
