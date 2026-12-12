import React from 'react';
import { Track } from '../types';
import {
  ArrowUpRight,
  Sparkles,
  Layers,
  Code2,
  History,
  Mic,
  CheckCircle2
} from 'lucide-react';

interface LandingPageProps {
  hldCount: number;
  lldCount: number;
  isLoadingProblems: boolean;
  onStartInterview: (track?: Track) => void;
  onOpenPastSessions: () => void;
}

export const LandingPage: React.FC<LandingPageProps> = ({
  hldCount,
  lldCount,
  isLoadingProblems,
  onStartInterview,
  onOpenPastSessions
}) => {
  const prepGaps = [
    {
      num: '01',
      title: 'Static guides stay passive',
      body: 'Videos and blog posts teach theory, but never test thinking out loud or drawing under time pressure.'
    },
    {
      num: '02',
      title: 'Text chatbots miss the room',
      body: 'Standard LLM chats interrupt when you pause, ignore filler words (um, uh, like), and cannot inspect your whiteboard or run your Python.'
    },
    {
      num: '03',
      title: 'Paid mock platforms price out students',
      body: 'Built for unlimited, on-demand practice — with Thinking Out Loud floor control and real Filler-Word Analytics from day one.'
    }
  ];

  const steps = [
    {
      num: '01',
      title: 'Pick track & seniority',
      body: 'Choose High-Level Design or Low-Level Design and calibrate the bar from Entry to Senior.'
    },
    {
      num: '02',
      title: 'Speak, draw, or run code live',
      body: 'Talk naturally with barge-in support, sketch on Excalidraw with stencils, or execute Python 3.12 unit tests.'
    },
    {
      num: '03',
      title: 'Review your grounded scorecard',
      body: 'End the session for a rubric report backed by verbatim transcript quotes, diagram citations, and active-time FPM.'
    }
  ];

  return (
    <div className="min-h-screen w-full bg-[#020617] text-slate-100 overflow-x-hidden selection:bg-blue-500/30 selection:text-white">
      {/* Subtle Ambient Background Glow */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute -top-40 left-1/2 -translate-x-1/2 w-[720px] h-[420px] rounded-full bg-blue-600/10 blur-[120px]" />
        <div className="absolute top-[40%] -right-40 w-[460px] h-[460px] rounded-full bg-indigo-600/8 blur-[120px]" />
      </div>

      {/* Floating Translucent Pill Navbar (Lightbox-inspired) */}
      <header className="sticky top-0 z-30 w-full px-5 md:px-12 py-4">
        <div className="max-w-6xl mx-auto flex items-center justify-between">
          {/* Brand */}
          <a
            href="#top"
            className="flex items-center space-x-2.5 group focus:outline-none"
          >
            <div className="w-8 h-8 rounded-xl bg-gradient-to-tr from-blue-600 to-indigo-500 flex items-center justify-center shadow-lg shadow-blue-500/20">
              <Sparkles className="w-4 h-4 text-white" />
            </div>
            <span className="font-semibold text-sm tracking-tight text-white">
              SD Interview Studio
            </span>
          </a>

          {/* Center Floating Pill Nav */}
          <nav
            aria-label="Primary"
            className="hidden md:flex items-center space-x-8 bg-slate-900/75 backdrop-blur-md border border-slate-800/80 rounded-full px-7 py-2.5 shadow-lg shadow-slate-950/40"
          >
            <a
              href="#tracks"
              className="text-sm text-slate-400 hover:text-white transition-colors"
            >
              Tracks
            </a>
            <a
              href="#why"
              className="text-sm text-slate-400 hover:text-white transition-colors"
            >
              Why
            </a>
            <a
              href="#how-it-works"
              className="text-sm text-slate-400 hover:text-white transition-colors"
            >
              How it works
            </a>
            <button
              type="button"
              onClick={onOpenPastSessions}
              className="text-sm text-slate-400 hover:text-white transition-colors"
            >
              History
            </button>
          </nav>

          {/* Right CTA */}
          <button
            type="button"
            onClick={() => onStartInterview()}
            className="inline-flex items-center space-x-1.5 rounded-full bg-blue-600 hover:bg-blue-500 active:scale-[0.98] text-white text-sm font-medium px-4 py-2 shadow-lg shadow-blue-600/20 transition-all"
          >
            <span>Start Interview</span>
            <ArrowUpRight className="w-4 h-4" />
          </button>
        </div>
      </header>

      <main id="top" className="relative z-10">
        {/* Editorial Hero */}
        <section className="max-w-5xl mx-auto px-5 md:px-10 min-h-[78vh] flex flex-col items-center justify-center text-center py-16">
          <div className="inline-flex items-center space-x-2 rounded-full bg-slate-900/80 border border-slate-800 px-3.5 py-1.5 text-xs text-slate-300 mb-7">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
            <span>Gemini 3 Flash</span>
            <span className="text-slate-600">•</span>
            <span>Voice</span>
            <span className="text-slate-600">•</span>
            <span>Whiteboard</span>
            <span className="text-slate-600">•</span>
            <span>Python Sandbox</span>
          </div>

          <h1 className="text-4xl sm:text-6xl lg:text-[68px] font-semibold tracking-tight leading-[1.08] text-white max-w-4xl">
            Practice System Design Like the Real Room.
          </h1>

          <p className="mt-6 max-w-xl text-base md:text-lg text-slate-400 leading-relaxed">
            Full-duplex voice interviews with live whiteboard topology critique,
            sandboxed Python 3.12 execution, and calibrated Entry-to-Senior rubrics.
          </p>

          <div className="mt-9 flex flex-wrap items-center justify-center gap-3.5">
            <button
              type="button"
              onClick={() => onStartInterview()}
              className="inline-flex items-center justify-center space-x-2 rounded-full bg-blue-600 hover:bg-blue-500 active:scale-[0.98] text-white font-medium text-sm md:text-base h-12 px-7 shadow-xl shadow-blue-600/25 transition-all"
            >
              <span>Start Interview</span>
              <ArrowUpRight className="w-4 h-4" />
            </button>

            <button
              type="button"
              onClick={onOpenPastSessions}
              className="inline-flex items-center justify-center space-x-2 rounded-full border border-slate-800 bg-slate-900/70 hover:bg-slate-800/80 hover:border-slate-700 text-slate-200 font-medium text-sm md:text-base h-12 px-7 transition-all"
            >
              <History className="w-4 h-4 text-slate-400" />
              <span>Past Sessions</span>
            </button>
          </div>
        </section>

        {/* 2-Column Editorial Track Showcase */}
        <section id="tracks" className="max-w-6xl mx-auto px-5 md:px-10 py-14 scroll-mt-24">
          <div className="flex items-end justify-between mb-8">
            <div>
              <p className="text-xs font-semibold uppercase tracking-widest text-blue-400">
                Interview Tracks
              </p>
              <h2 className="text-2xl md:text-3xl font-semibold text-white tracking-tight mt-1">
                Pick a room and start talking.
              </h2>
            </div>
            <span className="hidden sm:inline text-xs text-slate-500">
              Click a track to configure
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* HLD Card */}
            <button
              type="button"
              onClick={() => onStartInterview('hld')}
              className="group text-left rounded-2xl border border-slate-800/90 bg-slate-900/50 hover:bg-slate-900/80 hover:border-blue-500/50 p-6 transition-all flex flex-col justify-between"
            >
              {/* Minimal Schematic Preview */}
              <div className="w-full h-48 rounded-xl bg-slate-950/90 border border-slate-800/80 p-5 flex flex-col justify-between overflow-hidden relative mb-6">
                <div className="flex items-center justify-between text-[11px] font-mono text-slate-500">
                  <span className="flex items-center space-x-1.5 text-blue-400">
                    <Layers className="w-3.5 h-3.5" />
                    <span>excalidraw.canvas</span>
                  </span>
                  <span className="px-2 py-0.5 rounded-full bg-blue-500/10 text-blue-300 border border-blue-500/20">
                    PNG + Graph Lint
                  </span>
                </div>

                <div className="flex items-center justify-center space-x-3 my-auto">
                  <div className="px-3 py-2 rounded-lg bg-slate-900 border border-slate-700 text-xs font-mono text-slate-200">
                    Client
                  </div>
                  <div className="w-6 h-px bg-blue-500/60" />
                  <div className="px-3 py-2 rounded-lg bg-blue-500/10 border border-blue-500/40 text-xs font-mono text-blue-300">
                    API GW
                  </div>
                  <div className="w-6 h-px bg-blue-500/60" />
                  <div className="flex flex-col space-y-2">
                    <div className="px-3 py-1.5 rounded-lg bg-indigo-500/10 border border-indigo-500/40 text-[11px] font-mono text-indigo-300">
                      Redis
                    </div>
                    <div className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-[11px] font-mono text-slate-300">
                      Primary DB
                    </div>
                  </div>
                </div>

                <div className="flex items-center justify-between text-[11px] text-slate-500">
                  <span className="flex items-center space-x-1.5">
                    <Mic className="w-3 h-3 text-blue-400" />
                    <span>Live topology & SPOF checks</span>
                  </span>
                  <span className="font-mono text-slate-400">
                    {isLoadingProblems ? '…' : `${hldCount} problems`}
                  </span>
                </div>
              </div>

              <div className="flex items-start justify-between gap-4">
                <div>
                  <h3 className="text-lg font-semibold text-white group-hover:text-blue-300 transition-colors">
                    High-Level Design (HLD)
                  </h3>
                  <p className="text-sm text-slate-400 mt-1 leading-relaxed">
                    Infinite Excalidraw whiteboard with cloud stencils, multimodal PNG inspection, and automated SPOF linting.
                  </p>
                </div>
                <div className="p-2 rounded-full border border-slate-800 text-slate-400 group-hover:border-blue-500/50 group-hover:text-blue-300 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 transition-all shrink-0">
                  <ArrowUpRight className="w-4 h-4" />
                </div>
              </div>
            </button>

            {/* LLD Card */}
            <button
              type="button"
              onClick={() => onStartInterview('lld')}
              className="group text-left rounded-2xl border border-slate-800/90 bg-slate-900/50 hover:bg-slate-900/80 hover:border-emerald-500/50 p-6 transition-all flex flex-col justify-between"
            >
              {/* Minimal Code Preview */}
              <div className="w-full h-48 rounded-xl bg-slate-950/90 border border-slate-800/80 p-5 flex flex-col justify-between overflow-hidden relative mb-6">
                <div className="flex items-center justify-between text-[11px] font-mono text-slate-500">
                  <span className="flex items-center space-x-1.5 text-emerald-400">
                    <Code2 className="w-3.5 h-3.5" />
                    <span>solution.py</span>
                  </span>
                  <span className="px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-300 border border-emerald-500/20">
                    Python 3.12 Sandbox
                  </span>
                </div>

                <pre className="text-[11px] leading-relaxed font-mono text-slate-300 my-auto overflow-hidden">
                  <code>
                    <span className="text-indigo-400">class</span>{' '}
                    <span className="text-emerald-300">RateLimiter</span>:{'\n'}
                    {'    '}
                    <span className="text-indigo-400">def</span>{' '}
                    <span className="text-blue-300">allow</span>(self, user_id: str) -&gt; bool:{'\n'}
                    {'        '}
                    <span className="text-slate-500"># token bucket refill &amp; atomic check</span>
                    {'\n'}
                    {'        '}
                    <span className="text-indigo-400">return</span> self._consume(user_id)
                  </code>
                </pre>

                <div className="flex items-center justify-between text-[11px] text-slate-500">
                  <span className="flex items-center space-x-1.5 text-emerald-400/90">
                    <CheckCircle2 className="w-3 h-3" />
                    <span>unittest runner + 256MB / 5s guard</span>
                  </span>
                  <span className="font-mono text-slate-400">
                    {isLoadingProblems ? '…' : `${lldCount} problems`}
                  </span>
                </div>
              </div>

              <div className="flex items-start justify-between gap-4">
                <div>
                  <h3 className="text-lg font-semibold text-white group-hover:text-emerald-300 transition-colors">
                    Low-Level Design (LLD)
                  </h3>
                  <p className="text-sm text-slate-400 mt-1 leading-relaxed">
                    Multi-tab Monaco editor with isolated Python 3.12 execution, instant unit tests, and live design review.
                  </p>
                </div>
                <div className="p-2 rounded-full border border-slate-800 text-slate-400 group-hover:border-emerald-500/50 group-hover:text-emerald-300 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 transition-all shrink-0">
                  <ArrowUpRight className="w-4 h-4" />
                </div>
              </div>
            </button>
          </div>
        </section>

        {/* Minimal "Why I Built This" Editorial Section */}
        <section id="why" className="max-w-6xl mx-auto px-5 md:px-10 py-16 scroll-mt-24">
          <div className="border-t border-slate-800/80 pt-14 grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-14">
            <div className="lg:col-span-5">
              <p className="text-xs font-semibold uppercase tracking-widest text-blue-400">
                Why I Built This
              </p>
              <h2 className="text-2xl md:text-3xl font-semibold text-white tracking-tight mt-2 leading-snug">
                HLD &amp; LLD aren&apos;t just for senior loops anymore.
              </h2>
              <p className="text-sm text-slate-400 mt-4 leading-relaxed">
                New grads and entry-level engineers are now expected to articulate API contracts,
                data models, caching trade-offs, and clean Python while thinking out loud under time
                pressure.
              </p>
              <p className="text-sm text-slate-400 mt-3 leading-relaxed">
                Sparked by free student access to Google AI Pro and Gemini, this started as a
                focused local <span className="font-mono text-slate-300">agy</span> CLI wrapper
                before evolving into a full-duplex, sandboxed, cloud-deployed interview studio.
              </p>
            </div>

            <div className="lg:col-span-7 divide-y divide-slate-800/80">
              {prepGaps.map((gap) => (
                <div
                  key={gap.num}
                  className="py-5 first:pt-0 last:pb-0 flex items-start space-x-5"
                >
                  <span className="font-mono text-xs text-slate-500 pt-1 shrink-0">
                    {gap.num}
                  </span>
                  <div>
                    <h3 className="text-base font-medium text-white">{gap.title}</h3>
                    <p className="text-sm text-slate-400 mt-1 leading-relaxed">{gap.body}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Minimal 3-Step Strip */}
        <section id="how-it-works" className="max-w-6xl mx-auto px-5 md:px-10 py-14 scroll-mt-24">
          <div className="border-t border-slate-800/80 pt-14">
            <p className="text-xs font-semibold uppercase tracking-widest text-blue-400 mb-8">
              How It Works
            </p>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
              {steps.map((step) => (
                <div key={step.num} className="space-y-2">
                  <span className="font-mono text-xs text-slate-500">{step.num}</span>
                  <h3 className="text-base font-semibold text-white">{step.title}</h3>
                  <p className="text-sm text-slate-400 leading-relaxed">{step.body}</p>
                </div>
              ))}
            </div>
          </div>
        </section>
      </main>

      {/* Minimal Footer */}
      <footer className="relative z-10 border-t border-slate-800/80 mt-10">
        <div className="max-w-6xl mx-auto px-5 md:px-10 py-7 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-slate-500">
          <div className="flex items-center space-x-2">
            <span className="text-slate-300 font-medium">SD Interview Studio</span>
            <span>•</span>
            <span>Built by Akshit Singhvi</span>
          </div>
          <div className="flex items-center space-x-5">
            <span>Entry → Senior Calibration</span>
            <a
              href="https://github.com/singhvi28/sd-interview"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center space-x-1 text-slate-400 hover:text-white transition-colors"
            >
              <span>GitHub</span>
              <ArrowUpRight className="w-3.5 h-3.5" />
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
};
