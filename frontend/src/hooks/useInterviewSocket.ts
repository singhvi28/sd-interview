import { useState, useEffect, useRef, useCallback } from 'react';
import { Problem, Track, SeniorityLevel, TranscriptEntry, FillerMetrics, SessionActorState } from '../types';
import { getApiUrl, getWebSocketUrl } from '../utils/api';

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
  onError?: (message: string) => void;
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
  onReportGenerating,
  onError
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
  const pendingMessagesRef = useRef<string[]>([]);
  const lastSeqRef = useRef<number>(0);
  const sessionIdRef = useRef<string>('');
  const sessionMetaRef = useRef<{
    track: Track;
    problemId: string;
    difficulty: SeniorityLevel;
  } | null>(null);

  const callbacksRef = useRef({
    onInterviewerSpeechStart,
    onInterviewerDelta,
    onInterviewerSentence,
    onInterviewerSpeechEnd,
    onInterviewerSuppressed,
    onFillerUpdate,
    onTranscriptEntry,
    onReportReady,
    onReportGenerating,
    onError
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
      onReportGenerating,
      onError
    };
  });

  useEffect(() => {
    let ws: WebSocket | null = null;
    let isCancelled = false;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let retryAttempt = 0;

    const scheduleReconnect = () => {
      if (isCancelled || retryAttempt >= 6) return;
      const delayMs = Math.min(15000, 1500 * Math.pow(2, retryAttempt));
      retryAttempt += 1;
      reconnectTimer = setTimeout(() => {
        if (!isCancelled) {
          establishConnection();
        }
      }, delayMs);
    };

    async function establishConnection() {
      try {
        const tokenRes = await fetch(getApiUrl('/api/auth/ws-token'), { method: 'POST' });
        if (!tokenRes.ok) {
          console.error('Failed to obtain WebSocket authentication token');
          scheduleReconnect();
          return;
        }
        const tokenData = await tokenRes.json();
        const token = tokenData.token;
        if (isCancelled) return;

        const wsUrl = getWebSocketUrl(`/ws/interview?token=${encodeURIComponent(token)}`);

        ws = new WebSocket(wsUrl);
        socketRef.current = ws;

        ws.onopen = () => {
          console.log('WebSocket connected to interview server');
          retryAttempt = 0;
          setIsConnected(true);
          // Flush any messages queued while connecting (e.g. initial 'start' action)
          while (pendingMessagesRef.current.length > 0 && ws?.readyState === WebSocket.OPEN) {
            const queued = pendingMessagesRef.current.shift();
            if (queued) ws.send(queued);
          }
          // If we have an existing session and sequence number, trigger protocol v2 resume
          if (sessionIdRef.current && lastSeqRef.current > 0) {
            ws?.send(
              JSON.stringify({
                action: 'client_resume',
                session_id: sessionIdRef.current,
                last_seq: lastSeqRef.current,
                ...(sessionMetaRef.current
                  ? {
                      track: sessionMetaRef.current.track,
                      problem_id: sessionMetaRef.current.problemId,
                      difficulty: sessionMetaRef.current.difficulty
                    }
                  : {})
              })
            );
          }
        };

        ws.onclose = () => {
          console.log('WebSocket closed');
          setIsConnected(false);
          if (!isCancelled) {
            scheduleReconnect();
          }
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
            } else if (type === 'error') {
              callbacksRef.current.onError?.(data.message || 'An unexpected server error occurred.');
            }
          } catch (e) {
            console.error('Failed to parse WS message:', e);
          }
        };
      } catch (err) {
        console.error('WebSocket connection initialization error:', err);
        scheduleReconnect();
      }
    }

    establishConnection();

    return () => {
      isCancelled = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (ws) {
        ws.close();
      }
    };
  }, []);

  const sendOrQueue = useCallback((payload: Record<string, unknown>) => {
    const serialized = JSON.stringify(payload);
    if (socketRef.current?.readyState === WebSocket.OPEN) {
      socketRef.current.send(serialized);
    } else {
      pendingMessagesRef.current.push(serialized);
    }
  }, []);

  const startInterview = useCallback((track: Track, problemId: string, difficulty: SeniorityLevel) => {
    sessionMetaRef.current = {
      track,
      problemId,
      difficulty
    };
    sendOrQueue({
      action: 'start',
      track,
      problem_id: problemId,
      difficulty
    });
  }, [sendOrQueue]);

  const sendCandidateSpeech = useCallback(
    (
      text: string,
      isFinal: boolean,
      diagramSummary: string = '',
      codeContext: string = '',
      durationSec?: number,
      diagramImageBase64?: string | null,
      bypassMute: boolean = false
    ) => {
      if (socketRef.current?.readyState === WebSocket.OPEN && text.trim()) {
        socketRef.current.send(
          JSON.stringify({
            action: 'candidate_speech',
            text,
            is_final: isFinal,
            diagram_summary: diagramSummary,
            diagram_image_base64: diagramImageBase64 || undefined,
            code_context: codeContext,
            duration_sec: durationSec,
            bypass_mute: bypassMute
          })
        );
      }
    },
    []
  );

  const sendCandidateAudio = useCallback(
    (
      audioBase64: string,
      audioMimeType: string,
      diagramSummary: string = '',
      codeContext: string = '',
      durationSec?: number,
      diagramImageBase64?: string | null
    ) => {
      if (socketRef.current?.readyState === WebSocket.OPEN && audioBase64) {
        socketRef.current.send(
          JSON.stringify({
            action: 'candidate_audio',
            audio_base64: audioBase64,
            audio_mime_type: audioMimeType,
            diagram_summary: diagramSummary,
            diagram_image_base64: diagramImageBase64 || undefined,
            code_context: codeContext,
            duration_sec: durationSec
          })
        );
      }
    },
    []
  );

  const sendDiagramSnapshot = useCallback(
    (diagramSummary: string, diagramImageBase64: string | null) => {
      if (socketRef.current?.readyState === WebSocket.OPEN && diagramImageBase64) {
        socketRef.current.send(
          JSON.stringify({
            action: 'diagram_snapshot',
            diagram_summary: diagramSummary,
            diagram_image_base64: diagramImageBase64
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
    (
      finalDiagram: string = '',
      finalCode: string = '',
      testResults: string = '',
      finalDiagramImageBase64?: string | null
    ) => {
      if (socketRef.current?.readyState === WebSocket.OPEN) {
        socketRef.current.send(
          JSON.stringify({
            action: 'end_interview',
            final_diagram: finalDiagram,
            final_diagram_image_base64: finalDiagramImageBase64 || undefined,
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
    sendCandidateAudio,
    sendDiagramSnapshot,
    toggleThinkingMode,
    toggleMute,
    endInterview,
    reportTtsInterrupted
  };
}
