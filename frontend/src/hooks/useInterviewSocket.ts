import { useState, useEffect, useRef, useCallback } from 'react';
import { Problem, Track, SeniorityLevel, TranscriptEntry, FillerMetrics, SessionActorState } from '../types';

interface UseInterviewSocketProps {
  onInterviewerSpeechStart?: () => void;
  onInterviewerDelta?: (delta: string) => void;
  onInterviewerSentence?: (sentence: string, index: number) => void;
  onInterviewerSpeechEnd?: (fullText: string) => void;
  onInterviewerSuppressed?: () => void;
  onFillerUpdate?: (metrics: FillerMetrics) => void;
  onTranscriptEntry?: (entry: TranscriptEntry) => void;
  onReportReady?: (markdown: string, metrics: FillerMetrics) => void;
  onReportGenerating?: (msg: string) => void;
}

export function useInterviewSocket({
  onInterviewerSpeechStart,
  onInterviewerDelta,
  onInterviewerSentence,
  onInterviewerSpeechEnd,
  onInterviewerSuppressed,
  onFillerUpdate,
  onTranscriptEntry,
  onReportReady,
  onReportGenerating
}: UseInterviewSocketProps = {}) {
  const [isConnected, setIsConnected] = useState(false);
  const [isThinkingMode, setIsThinkingMode] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [actorState, setActorState] = useState<SessionActorState>('idle');
  const [sessionId, setSessionId] = useState<string>('');
  const [currentProblem, setCurrentProblem] = useState<Problem | null>(null);
  const [currentDifficulty, setCurrentDifficulty] = useState<SeniorityLevel>('senior');
  const [currentTrack, setCurrentTrack] = useState<Track>('hld');
  const socketRef = useRef<WebSocket | null>(null);
  const lastSeqRef = useRef<number>(0);
  const sessionIdRef = useRef<string>('');

  const callbacksRef = useRef({
    onInterviewerSpeechStart,
    onInterviewerDelta,
    onInterviewerSentence,
    onInterviewerSpeechEnd,
    onInterviewerSuppressed,
    onFillerUpdate,
    onTranscriptEntry,
    onReportReady,
    onReportGenerating
  });

  useEffect(() => {
    callbacksRef.current = {
      onInterviewerSpeechStart,
      onInterviewerDelta,
      onInterviewerSentence,
      onInterviewerSpeechEnd,
      onInterviewerSuppressed,
      onFillerUpdate,
      onTranscriptEntry,
      onReportReady,
      onReportGenerating
    };
  });

  useEffect(() => {
    let ws: WebSocket | null = null;
    let isCancelled = false;

    async function establishConnection() {
      try {
        const tokenRes = await fetch('/api/auth/ws-token', { method: 'POST' });
        if (!tokenRes.ok) {
          console.error('Failed to obtain WebSocket authentication token');
          return;
        }
        const tokenData = await tokenRes.json();
        const token = tokenData.token;
        if (isCancelled) return;

        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${window.location.host}/ws/interview?token=${encodeURIComponent(token)}`;

        ws = new WebSocket(wsUrl);
        socketRef.current = ws;

        ws.onopen = () => {
          console.log('WebSocket connected to interview server');
          setIsConnected(true);
          // If we have an existing session and sequence number, trigger protocol v2 resume
          if (sessionIdRef.current && lastSeqRef.current > 0) {
            ws?.send(
              JSON.stringify({
                action: 'client_resume',
                session_id: sessionIdRef.current,
                last_seq: lastSeqRef.current
              })
            );
          }
        };

        ws.onclose = () => {
          console.log('WebSocket closed');
          setIsConnected(false);
        };

        ws.onerror = (err) => {
          console.error('WebSocket error:', err);
        };

        ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            const { type, seq, session_id } = data;

            // Monotonic sequence tracking and session tracking
            if (session_id) {
              sessionIdRef.current = session_id;
              setSessionId(session_id);
            }
            if (typeof seq === 'number') {
              if (seq > lastSeqRef.current) {
                lastSeqRef.current = seq;
                // Send lightweight client ack
                if (ws && ws.readyState === WebSocket.OPEN) {
                  ws.send(JSON.stringify({ action: 'client_ack', last_seq: seq }));
                }
              }
            }

            if (type === 'init') {
              setCurrentProblem(data.problem);
              setCurrentDifficulty(data.difficulty);
              setCurrentTrack(data.track);
            } else if (type === 'interviewer_speech_start') {
              callbacksRef.current.onInterviewerSpeechStart?.();
            } else if (type === 'interviewer_delta') {
              callbacksRef.current.onInterviewerDelta?.(data.delta);
            } else if (type === 'interviewer_sentence') {
              callbacksRef.current.onInterviewerSentence?.(data.text, data.sentence_index);
            } else if (type === 'interviewer_speech_end') {
              callbacksRef.current.onInterviewerSpeechEnd?.(data.full_text);
            } else if (type === 'interviewer_speech_suppressed') {
              callbacksRef.current.onInterviewerSuppressed?.();
            } else if (type === 'filler_update') {
              callbacksRef.current.onFillerUpdate?.(data.metrics);
            } else if (type === 'transcript_entry') {
              callbacksRef.current.onTranscriptEntry?.(data.entry);
            } else if (type === 'state_update') {
              if (data.state) setActorState(data.state as SessionActorState);
              if (data.is_thinking_mode !== undefined) setIsThinkingMode(data.is_thinking_mode);
              if (data.is_muted !== undefined) setIsMuted(data.is_muted);
            } else if (type === 'report_generating') {
              callbacksRef.current.onReportGenerating?.(data.message);
            } else if (type === 'interview_report') {
              callbacksRef.current.onReportReady?.(data.report_markdown, data.metrics);
            }
          } catch (e) {
            console.error('Failed to parse WS message:', e);
          }
        };
      } catch (err) {
        console.error('WebSocket connection initialization error:', err);
      }
    }

    establishConnection();

    return () => {
      isCancelled = true;
      if (ws) {
        ws.close();
      }
    };
  }, []);

  const startInterview = useCallback((track: Track, problemId: string, difficulty: SeniorityLevel, personaId?: string) => {
    if (socketRef.current?.readyState === WebSocket.OPEN) {
      socketRef.current.send(
        JSON.stringify({
          action: 'start',
          track,
          problem_id: problemId,
          difficulty,
          persona_id: personaId || 'chen'
        })
      );
    }
  }, []);

  const sendCandidateSpeech = useCallback(
    (text: string, isFinal: boolean, diagramSummary: string = '', codeContext: string = '', durationSec?: number) => {
      if (socketRef.current?.readyState === WebSocket.OPEN && text.trim()) {
        socketRef.current.send(
          JSON.stringify({
            action: 'candidate_speech',
            text,
            is_final: isFinal,
            diagram_summary: diagramSummary,
            code_context: codeContext,
            duration_sec: durationSec
          })
        );
      }
    },
    []
  );

  const toggleThinkingMode = useCallback((enabled: boolean) => {
    setIsThinkingMode(enabled);
    if (socketRef.current?.readyState === WebSocket.OPEN) {
      socketRef.current.send(
        JSON.stringify({
          action: 'thinking_mode_toggle',
          enabled
        })
      );
    }
  }, []);

  const toggleMute = useCallback((enabled: boolean) => {
    setIsMuted(enabled);
    if (socketRef.current?.readyState === WebSocket.OPEN) {
      socketRef.current.send(
        JSON.stringify({
          action: 'mute_toggle',
          enabled
        })
      );
    }
  }, []);

  const endInterview = useCallback(
    (finalDiagram: string = '', finalCode: string = '', testResults: string = '') => {
      if (socketRef.current?.readyState === WebSocket.OPEN) {
        socketRef.current.send(
          JSON.stringify({
            action: 'end_interview',
            final_diagram: finalDiagram,
            final_code: finalCode,
            test_results: testResults
          })
        );
      }
    },
    []
  );

  const reportTtsInterrupted = useCallback((spokenChars: number) => {
    if (socketRef.current?.readyState === WebSocket.OPEN && spokenChars > 0) {
      socketRef.current.send(
        JSON.stringify({
          action: 'tts_interrupted',
          spoken_chars: spokenChars
        })
      );
    }
  }, []);

  return {
    isConnected,
    isThinkingMode,
    isMuted,
    actorState,
    sessionId,
    currentProblem,
    currentDifficulty,
    currentTrack,
    startInterview,
    sendCandidateSpeech,
    toggleThinkingMode,
    toggleMute,
    endInterview,
    reportTtsInterrupted
  };
}
