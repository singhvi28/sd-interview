import { useState, useEffect, useRef, useCallback } from 'react';
import { Problem, Track, SeniorityLevel, TranscriptEntry, FillerMetrics } from '../types';

interface UseInterviewSocketProps {
  onInterviewerSpeechStart?: () => void;
  onInterviewerDelta?: (delta: string) => void;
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
  const [currentProblem, setCurrentProblem] = useState<Problem | null>(null);
  const [currentDifficulty, setCurrentDifficulty] = useState<SeniorityLevel>('senior');
  const [currentTrack, setCurrentTrack] = useState<Track>('hld');
  const socketRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/interview`;

    const ws = new WebSocket(wsUrl);
    socketRef.current = ws;

    ws.onopen = () => {
      console.log('WebSocket connected to interview server');
      setIsConnected(true);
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
        const { type } = data;

        if (type === 'init') {
          setCurrentProblem(data.problem);
          setCurrentDifficulty(data.difficulty);
          setCurrentTrack(data.track);
        } else if (type === 'interviewer_speech_start') {
          onInterviewerSpeechStart?.();
        } else if (type === 'interviewer_delta') {
          onInterviewerDelta?.(data.delta);
        } else if (type === 'interviewer_speech_end') {
          onInterviewerSpeechEnd?.(data.full_text);
        } else if (type === 'interviewer_speech_suppressed') {
          onInterviewerSuppressed?.();
        } else if (type === 'filler_update') {
          onFillerUpdate?.(data.metrics);
        } else if (type === 'transcript_entry') {
          onTranscriptEntry?.(data.entry);
        } else if (type === 'state_update') {
          if (data.is_thinking_mode !== undefined) setIsThinkingMode(data.is_thinking_mode);
          if (data.is_muted !== undefined) setIsMuted(data.is_muted);
        } else if (type === 'report_generating') {
          onReportGenerating?.(data.message);
        } else if (type === 'interview_report') {
          onReportReady?.(data.report_markdown, data.metrics);
        }
      } catch (e) {
        console.error('Failed to parse WS message:', e);
      }
    };

    return () => {
      ws.close();
    };
  }, [
    onInterviewerSpeechStart,
    onInterviewerDelta,
    onInterviewerSpeechEnd,
    onInterviewerSuppressed,
    onFillerUpdate,
    onTranscriptEntry,
    onReportReady,
    onReportGenerating
  ]);

  const startInterview = useCallback((track: Track, problemId: string, difficulty: SeniorityLevel) => {
    if (socketRef.current?.readyState === WebSocket.OPEN) {
      socketRef.current.send(
        JSON.stringify({
          action: 'start',
          track,
          problem_id: problemId,
          difficulty
        })
      );
    }
  }, []);

  const sendCandidateSpeech = useCallback(
    (text: string, isFinal: boolean, diagramSummary: string = '', codeContext: string = '') => {
      if (socketRef.current?.readyState === WebSocket.OPEN && text.trim()) {
        socketRef.current.send(
          JSON.stringify({
            action: 'candidate_speech',
            text,
            is_final: isFinal,
            diagram_summary: diagramSummary,
            code_context: codeContext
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

  return {
    isConnected,
    isThinkingMode,
    isMuted,
    currentProblem,
    currentDifficulty,
    currentTrack,
    startInterview,
    sendCandidateSpeech,
    toggleThinkingMode,
    toggleMute,
    endInterview
  };
}
