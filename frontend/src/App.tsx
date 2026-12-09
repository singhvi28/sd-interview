import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Header } from './components/Header';
import { SetupModal } from './components/SetupModal';
import { VoiceHub } from './components/VoiceHub';
import { HldCanvas } from './components/HldCanvas';
import { LldEditor } from './components/LldEditor';
import { ChatSidebar } from './components/ChatSidebar';
import { ReportModal } from './components/ReportModal';
import { useSpeechRecognition } from './hooks/useSpeechRecognition';
import { useSpeechSynthesis } from './hooks/useSpeechSynthesis';
import { useInterviewSocket } from './hooks/useInterviewSocket';
import { Track, SeniorityLevel, Problem, TranscriptEntry, FillerMetrics, ExecutionResult } from './types';
import { getApiUrl } from './utils/api';
import { BrainCircuit } from 'lucide-react';

export const App: React.FC = () => {
  const [hldProblems, setHldProblems] = useState<Problem[]>([]);
  const [lldProblems, setLldProblems] = useState<Problem[]>([]);
  const [isConfiguring, setIsConfiguring] = useState(true);

  const [track, setTrack] = useState<Track>('hld');
  const [activeProblem, setActiveProblem] = useState<Problem | null>(null);
  const [difficulty, setDifficulty] = useState<SeniorityLevel>('senior');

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

  const silenceTimeoutRef = useRef<any>(null);
  const latestSpokenTextRef = useRef<string>('');
  const lastUtteranceDurationRef = useRef<number>(0);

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
    toggleThinkingMode,
    toggleMute,
    endInterview,
    reportTtsInterrupted
  } = useInterviewSocket({
    onInterviewerSpeechStart: () => {
      setIsInterviewerActive(true);
      setCurrentDelta('');
    },
    onInterviewerDelta: (delta: string) => {
      setCurrentDelta((prev) => prev + delta);
    },
    onInterviewerSentence: (sentence: string) => {
      enqueueSentence(sentence);
    },
    onInterviewerSpeechEnd: () => {
      setIsInterviewerActive(false);
      setCurrentDelta('');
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
    }
  });

  useEffect(() => {
    reportTtsInterruptedRef.current = reportTtsInterrupted;
  }, [reportTtsInterrupted]);

  // Candidate Turn Dispatcher
  const dispatchCandidateUtterance = useCallback(
    (text: string, durationSec?: number) => {
      if (!text.trim()) return;

      const codeContextStr = track === 'lld' ? JSON.stringify(lldFiles, null, 2) : '';
      sendCandidateSpeech(text, true, diagramSummary, codeContextStr, durationSec);
      latestSpokenTextRef.current = '';
    },
    [track, lldFiles, diagramSummary, sendCandidateSpeech]
  );

  // Speech-to-Text Recognition Hook
  const handleCandidateUtterance = useCallback(
    (spokenText: string, isFinal: boolean, durationSec?: number) => {
      // Barge-in: if candidate speaks, immediately silence the interviewer and report truncation
      if (isSpeaking) {
        cancelTTS(true);
      }

      latestSpokenTextRef.current = spokenText;
      if (durationSec && durationSec > 0) {
        lastUtteranceDurationRef.current = durationSec;
      }

      // Reset auto-silence timer
      if (silenceTimeoutRef.current) {
        clearTimeout(silenceTimeoutRef.current);
      }

      if (isFinal) {
        // If not in thinking mode, wait 3.5s of natural silence before auto-yielding
        if (!isThinkingMode && !isMuted) {
          silenceTimeoutRef.current = setTimeout(() => {
            dispatchCandidateUtterance(latestSpokenTextRef.current, lastUtteranceDurationRef.current);
            lastUtteranceDurationRef.current = 0;
          }, 3500);
        }
      }
    },
    [isSpeaking, cancelTTS, isThinkingMode, isMuted, dispatchCandidateUtterance]
  );

  const {
    isListening,
    interimTranscript,
    startListening,
    stopListening
  } = useSpeechRecognition({
    onUtterance: handleCandidateUtterance
  });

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

  // Keyboard shortcut listener
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) {
        return;
      }
      if (e.key === 't' || e.key === 'T') {
        toggleThinkingMode(!isThinkingMode);
      } else if (e.key === 'm' || e.key === 'M') {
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
    selDifficulty: SeniorityLevel,
    personaId?: string
  ) => {
    setTrack(selTrack);
    setDifficulty(selDifficulty);
    const problems = selTrack === 'hld' ? hldProblems : lldProblems;
    const prob = problems.find((p) => p.id === problemId) || problems[0];
    setActiveProblem(prob);

    if (selTrack === 'lld' && prob.starter_files) {
      setLldFiles(prob.starter_files);
    }

    setIsConfiguring(false);
    startInterview(selTrack, problemId, selDifficulty, personaId);
    startListening();
  };

  const handleManualCheckIn = () => {
    if (silenceTimeoutRef.current) {
      clearTimeout(silenceTimeoutRef.current);
    }
    const textToSend = latestSpokenTextRef.current || 'I have completed this section. What do you think?';
    dispatchCandidateUtterance(textToSend);
  };

  const handleEndInterviewClick = () => {
    if (window.confirm('Are you ready to conclude this interview and generate your performance report?')) {
      stopListening();
      cancelTTS();
      const codeContext = track === 'lld' ? JSON.stringify(lldFiles, null, 2) : '';
      endInterview(diagramSummary, codeContext, lastTestResult);
    }
  };

  return (
    <div className="w-screen h-screen flex flex-col bg-[#090d16] text-slate-100 overflow-hidden font-sans select-none">
      {/* Top Header */}
      <Header
        track={track}
        problem={activeProblem}
        difficulty={difficulty}
        isConnected={isConnected}
        onEndInterview={handleEndInterviewClick}
        isThinkingMode={isThinkingMode}
        isSpeaking={isSpeaking || isInterviewerActive}
      />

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
            <HldCanvas onElementsChange={setDiagramSummary} />
          ) : (
            <LldEditor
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
        />
      </div>

      {/* Setup Modal on Initial Load */}
      {isConfiguring && (
        <SetupModal
          hldProblems={hldProblems}
          lldProblems={lldProblems}
          onStart={handleStartInterview}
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
            setIsConfiguring(true);
            setTranscript([]);
            setFillerMetrics(null);
          }}
        />
      )}
    </div>
  );
};

export default App;
