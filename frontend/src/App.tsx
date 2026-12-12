import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Header } from './components/Header';
import { LandingPage } from './components/LandingPage';
import { SetupModal } from './components/SetupModal';
import { ConfirmEndModal } from './components/ConfirmEndModal';
import { VoiceHub } from './components/VoiceHub';
import { HldCanvas } from './components/HldCanvas';
import { LldEditor } from './components/LldEditor';
import { ChatSidebar } from './components/ChatSidebar';
import { ReportModal } from './components/ReportModal';
import { PastSessionsModal } from './components/PastSessionsModal';
import { useSpeechRecognition } from './hooks/useSpeechRecognition';
import { useSpeechSynthesis } from './hooks/useSpeechSynthesis';
import { useInterviewSocket } from './hooks/useInterviewSocket';
import { Track, SeniorityLevel, Problem, TranscriptEntry, FillerMetrics, ExecutionResult } from './types';
import { getApiUrl } from './utils/api';
import { BrainCircuit, AlertTriangle, X } from 'lucide-react';

export const App: React.FC = () => {
  const [hldProblems, setHldProblems] = useState<Problem[]>([]);
  const [lldProblems, setLldProblems] = useState<Problem[]>([]);
  const [isLoadingProblems, setIsLoadingProblems] = useState<boolean>(true);
  const [view, setView] = useState<'landing' | 'studio'>('landing');
  const [showSetupModal, setShowSetupModal] = useState<boolean>(false);
  const [setupInitialTrack, setSetupInitialTrack] = useState<Track>('hld');
  const [showConfirmEnd, setShowConfirmEnd] = useState<boolean>(false);
  const [showPastSessions, setShowPastSessions] = useState(false);

  const [track, setTrack] = useState<Track>('hld');
  const [activeProblem, setActiveProblem] = useState<Problem | null>(null);
  const [difficulty, setDifficulty] = useState<SeniorityLevel>('senior');
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const sessionStartTimeRef = useRef<number>(Date.now());
  const diagramSnapshotRef = useRef<string | null>(null);

  const [transcript, setTranscript] = useState<TranscriptEntry[]>([]);
  const [currentDelta, setCurrentDelta] = useState<string>('');
  const [isInterviewerActive, setIsInterviewerActive] = useState<boolean>(false);

  const [diagramSummary, setDiagramSummary] = useState<string>('');
  const [lldFiles, setLldFiles] = useState<Record<string, string>>({});
  const [lastTestResult, setLastTestResult] = useState<string>('');

  const [fillerMetrics, setFillerMetrics] = useState<FillerMetrics | null>(null);
  const [reportMarkdown, setReportMarkdown] = useState<string | null>(null);
  const [isGeneratingReport, setIsGeneratingReport] = useState<boolean>(false);
  const [reportGeneratingStatus, setReportGeneratingStatus] = useState<string>('');
  const [isTranscribing, setIsTranscribing] = useState<boolean>(false);

  // Fetch problem library on mount (with retry for cold-starting backends)
  useEffect(() => {
    let isCancelled = false;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;

    const loadProblems = async (attempt = 0) => {
      try {
        const res = await fetch(getApiUrl('/api/problems'));
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        const data = await res.json();
        if (!isCancelled) {
          setHldProblems(data.hld || []);
          setLldProblems(data.lld || []);
          setIsLoadingProblems(false);
        }
      } catch (err) {
        console.error('Failed to load problems:', err);
        if (!isCancelled && attempt < 5) {
          const delayMs = Math.min(10000, 2000 * (attempt + 1));
          retryTimer = setTimeout(() => loadProblems(attempt + 1), delayMs);
        }
      }
    };

    loadProblems();
    return () => {
      isCancelled = true;
      if (retryTimer) clearTimeout(retryTimer);
    };
  }, []);

  const reportTtsInterruptedRef = useRef<((chars: number) => void) | null>(null);

  // TTS Speech Synthesis Engine with low-latency streaming sentence playback and barge-in
  const { isSpeaking, speak, enqueueSentence, cancel: cancelTTS } = useSpeechSynthesis({
    onBargeInInterrupted: (chars) => reportTtsInterruptedRef.current?.(chars)
  });

  // Full-duplex WebSocket connection
  const {
    isConnected,
    isThinkingMode,
    isMuted,
    startInterview,
    sendCandidateSpeech,
    sendCandidateAudio,
    sendDiagramSnapshot,
    toggleThinkingMode,
    toggleMute,
    endInterview,
    reportTtsInterrupted
  } = useInterviewSocket({
    onInterviewerSpeechStart: () => {
      setIsTranscribing(false);
      setIsInterviewerActive(true);
      setCurrentDelta('');
    },
    onInterviewerDelta: (delta: string) => {
      setCurrentDelta((prev) => prev + delta);
    },
    onInterviewerSentence: (sentence: string) => {
      enqueueSentence(sentence);
    },
    onInterviewerSpeechEnd: (fullText: string) => {
      setIsInterviewerActive(false);
      setCurrentDelta('');
      if (fullText && fullText.trim()) {
        const elapsed = Math.round(((Date.now() - sessionStartTimeRef.current) / 1000) * 10) / 10;
        setTranscript((prev) => [
          ...prev,
          { role: 'interviewer', text: fullText.trim(), timestamp: elapsed }
        ]);
      }
    },
    onInterviewerSuppressed: () => {
      setIsInterviewerActive(false);
      setCurrentDelta('');
      cancelTTS(false);
    },
    onFillerUpdate: (metrics: FillerMetrics) => {
      setFillerMetrics(metrics);
    },
    onTranscriptEntry: (entry: TranscriptEntry) => {
      setTranscript((prev) => [...prev, entry]);
    },
    onReportGenerating: (msg: string) => {
      setIsGeneratingReport(true);
      setReportGeneratingStatus(msg);
    },
    onReportReady: (markdown: string, metrics: FillerMetrics) => {
      setIsGeneratingReport(false);
      setReportMarkdown(markdown);
      setFillerMetrics(metrics);
    },
    onError: (msg: string) => {
      setIsTranscribing(false);
      setIsInterviewerActive(false);
      setIsGeneratingReport(false);
      setCurrentDelta('');
      setErrorBanner(msg);
    }
  });

  useEffect(() => {
    reportTtsInterruptedRef.current = reportTtsInterrupted;
  }, [reportTtsInterrupted]);

  // Candidate Turn Dispatcher (for typed chat or explicit Check In)
  const dispatchCandidateUtterance = useCallback(
    (text: string, durationSec?: number, bypassMute: boolean = true) => {
      if (!text.trim()) return;

      const codeContextStr = track === 'lld' ? JSON.stringify(lldFiles, null, 2) : '';
      const pngSnapshot = track === 'hld' ? diagramSnapshotRef.current : null;
      sendCandidateSpeech(text, true, diagramSummary, codeContextStr, durationSec, pngSnapshot, bypassMute);
    },
    [track, lldFiles, diagramSummary, sendCandidateSpeech]
  );

  // Periodic whiteboard PNG snapshot handler
  const handleSnapshotChange = useCallback(
    (pngBase64: string | null) => {
      diagramSnapshotRef.current = pngBase64;
      if (pngBase64 && view === 'studio' && !showSetupModal) {
        sendDiagramSnapshot(diagramSummary, pngBase64);
      }
    },
    [diagramSummary, view, showSetupModal, sendDiagramSnapshot]
  );

  // Browser-agnostic MediaRecorder hook (works in Brave, Firefox, Chrome, Linux)
  const {
    isListening,
    micError,
    interimTranscript,
    startListening,
    stopListening,
    flushAudio
  } = useSpeechRecognition();

  // Handle Mute toggle
  const handleToggleMute = () => {
    const nextMute = !isMuted;
    toggleMute(nextMute);
    if (nextMute) {
      stopListening();
    } else {
      startListening();
    }
  };

  // Keyboard shortcut listener (Alt+T / Alt+M so typing in Excalidraw/Monaco never triggers)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (!e.altKey) return;
      if (e.key === 't' || e.key === 'T') {
        e.preventDefault();
        toggleThinkingMode(!isThinkingMode);
      } else if (e.key === 'm' || e.key === 'M') {
        e.preventDefault();
        handleToggleMute();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isThinkingMode, isMuted, toggleThinkingMode]);

  // Start interview from setup modal
  const handleStartInterview = (
    selTrack: Track,
    problemId: string,
    selDifficulty: SeniorityLevel
  ) => {
    setTrack(selTrack);
    setDifficulty(selDifficulty);
    setErrorBanner(null);
    diagramSnapshotRef.current = null;
    sessionStartTimeRef.current = Date.now();
    const problems = selTrack === 'hld' ? hldProblems : lldProblems;
    const prob = problems.find((p) => p.id === problemId) || problems[0];
    setActiveProblem(prob);

    if (selTrack === 'lld' && prob.starter_files) {
      setLldFiles(prob.starter_files);
    }

    setShowSetupModal(false);
    setView('studio');
    startInterview(selTrack, problemId, selDifficulty);
    startListening();
  };

  const openSetupForTrack = (initialTrack?: Track) => {
    if (initialTrack) {
      setSetupInitialTrack(initialTrack);
    }
    setShowSetupModal(true);
  };

  const handleReturnHome = () => {
    stopListening();
    cancelTTS();
    setShowConfirmEnd(false);
    setShowSetupModal(false);
    setView('landing');
  };

  const handleManualCheckIn = async () => {
    if (isSpeaking) {
      cancelTTS(true);
    }

    const codeContextStr = track === 'lld' ? JSON.stringify(lldFiles, null, 2) : '';
    const pngSnapshot = track === 'hld' ? diagramSnapshotRef.current : null;

    if (isListening && !isMuted) {
      setIsTranscribing(true);
      try {
        const clip = await flushAudio();
        if (clip) {
          sendCandidateAudio(
            clip.base64,
            clip.mimeType,
            diagramSummary,
            codeContextStr,
            clip.durationSec,
            pngSnapshot
          );
          return;
        }
      } catch (err) {
        console.warn('Failed to flush recorded audio:', err);
      }
      setIsTranscribing(false);
    }

    dispatchCandidateUtterance(
      'Please review what I have on the whiteboard/editor so far and let me know your thoughts.',
      undefined,
      true
    );
  };

  const handleEndInterviewClick = () => {
    setShowConfirmEnd(true);
  };

  const handleConfirmEndInterview = () => {
    setShowConfirmEnd(false);
    stopListening();
    cancelTTS();
    const codeContext = track === 'lld' ? JSON.stringify(lldFiles, null, 2) : '';
    const pngSnapshot = track === 'hld' ? diagramSnapshotRef.current : null;
    endInterview(diagramSummary, codeContext, lastTestResult, pngSnapshot);
  };

  if (view === 'landing') {
    return (
      <>
        <LandingPage
          hldCount={hldProblems.length}
          lldCount={lldProblems.length}
          isLoadingProblems={isLoadingProblems}
          onStartInterview={openSetupForTrack}
          onOpenPastSessions={() => setShowPastSessions(true)}
        />

        {showSetupModal && (
          <SetupModal
            hldProblems={hldProblems}
            lldProblems={lldProblems}
            initialTrack={setupInitialTrack}
            isLoadingProblems={isLoadingProblems}
            onStart={handleStartInterview}
            onClose={() => setShowSetupModal(false)}
            onOpenPastSessions={() => {
              setShowSetupModal(false);
              setShowPastSessions(true);
            }}
          />
        )}

        {showPastSessions && (
          <PastSessionsModal
            problems={[...hldProblems, ...lldProblems]}
            onClose={() => setShowPastSessions(false)}
          />
        )}
      </>
    );
  }

  return (
    <div className="w-screen h-screen flex flex-col bg-[#090d16] text-slate-100 overflow-hidden font-sans select-none">
      {/* Top Header */}
      <Header
        track={track}
        problem={activeProblem}
        difficulty={difficulty}
        isConnected={isConnected}
        onEndInterview={handleEndInterviewClick}
        onOpenPastSessions={() => setShowPastSessions(true)}
        onReturnHome={handleReturnHome}
        isThinkingMode={isThinkingMode}
        isSpeaking={isSpeaking || isInterviewerActive}
      />

      {/* Error Banner */}
      {errorBanner && (
        <div className="bg-rose-950/95 border-b border-rose-800 px-4 py-2 text-rose-200 text-xs flex items-center justify-between z-30 animate-fadeIn">
          <div className="flex items-center space-x-2">
            <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0" />
            <span>{errorBanner}</span>
          </div>
          <button
            onClick={() => setErrorBanner(null)}
            className="p-1 rounded hover:bg-rose-900 text-rose-300"
            title="Dismiss error"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {/* Thinking Mode Active Notification Banner */}
      {isThinkingMode && (
        <div className="bg-gradient-to-r from-amber-600 to-amber-700 px-4 py-1 text-slate-950 font-bold text-xs flex items-center justify-center space-x-2 shadow-md z-30 animate-fadeIn">
          <BrainCircuit className="w-4 h-4 animate-bounce" />
          <span>Thinking Out Loud Mode: ON — The AI interviewer is paused and will not interrupt while you calculate or brainstorm.</span>
        </div>
      )}

      {/* Main Studio Workspace */}
      <div className="flex-1 flex overflow-hidden relative">
        {/* Left Canvas / Editor Area */}
        <div className="flex-1 h-full relative overflow-hidden">
          {track === 'hld' ? (
            <HldCanvas
              onElementsChange={setDiagramSummary}
              onSnapshotChange={handleSnapshotChange}
            />
          ) : (
            <LldEditor
              key={activeProblem?.id || 'lld'}
              initialFiles={lldFiles}
              onCodeChange={setLldFiles}
              onExecutionCompleted={(res: ExecutionResult) => {
                setLastTestResult(res.stdout + '\n' + res.stderr);
              }}
            />
          )}

          {/* Floating Voice Hub Controls */}
          <VoiceHub
            isListening={isListening}
            isMuted={isMuted}
            isThinkingMode={isThinkingMode}
            isSpeaking={isSpeaking || isInterviewerActive}
            isTranscribing={isTranscribing}
            micError={micError}
            interimTranscript={interimTranscript}
            fillerMetrics={fillerMetrics}
            onToggleMute={handleToggleMute}
            onToggleThinkingMode={() => toggleThinkingMode(!isThinkingMode)}
            onManualSend={handleManualCheckIn}
          />
        </div>

        {/* Right Interviewer & Scoping Sidebar */}
        <ChatSidebar
          problem={activeProblem}
          transcript={transcript}
          currentDelta={currentDelta}
          isInterviewerSpeaking={isInterviewerActive}
          isThinkingMode={isThinkingMode}
          fillerMetrics={fillerMetrics}
          onSendText={(text) => {
            if (isSpeaking) cancelTTS(true);
            dispatchCandidateUtterance(text);
          }}
        />
      </div>

      {/* Setup Modal (when reopened from ReportModal) */}
      {showSetupModal && (
        <SetupModal
          hldProblems={hldProblems}
          lldProblems={lldProblems}
          initialTrack={setupInitialTrack}
          isLoadingProblems={isLoadingProblems}
          onStart={handleStartInterview}
          onClose={() => {
            setShowSetupModal(false);
            setView('landing');
          }}
          onOpenPastSessions={() => setShowPastSessions(true)}
        />
      )}

      {/* Confirm End Interview Modal */}
      {showConfirmEnd && (
        <ConfirmEndModal
          onConfirm={handleConfirmEndInterview}
          onCancel={() => setShowConfirmEnd(false)}
        />
      )}

      {/* Past Sessions History Modal */}
      {showPastSessions && (
        <PastSessionsModal
          problems={[...hldProblems, ...lldProblems]}
          onClose={() => setShowPastSessions(false)}
        />
      )}

      {/* Report Generating Loading Overlay */}
      {isGeneratingReport && (
        <div className="fixed inset-0 z-50 bg-slate-950/85 backdrop-blur-md flex flex-col items-center justify-center space-y-4">
          <div className="w-12 h-12 rounded-full border-4 border-blue-500 border-t-transparent animate-spin" />
          <div className="text-lg font-bold text-white tracking-tight">Synthesizing Evaluation Report...</div>
          <div className="text-xs text-slate-400 font-mono">{reportGeneratingStatus}</div>
        </div>
      )}

      {/* Final Post-Interview Report Modal */}
      {reportMarkdown && (
        <ReportModal
          reportMarkdown={reportMarkdown}
          metrics={fillerMetrics}
          onRestart={() => {
            setReportMarkdown(null);
            setTranscript([]);
            setFillerMetrics(null);
            setShowSetupModal(true);
          }}
        />
      )}
    </div>
  );
};

export default App;
