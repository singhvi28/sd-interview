export type Track = 'hld' | 'lld';

export type SeniorityLevel = 'entry' | 'junior' | 'mid' | 'senior' | 'staff' | 'staff+';

export interface Problem {
  id: string;
  title: string;
  category: string;
  summary: string;
  functional_reqs: string[];
  non_functional_reqs: string[];
  starter_files?: Record<string, string>;
}

export interface TranscriptEntry {
  role: 'interviewer' | 'candidate' | 'system';
  text: string;
  timestamp: number;
  metadata?: Record<string, any>;
}

export interface FillerMetrics {
  total_fillers: number;
  total_words: number;
  fillers_per_minute: number;
  clean_speech_percentage: number;
  duration_minutes: number;
  breakdown: Record<string, number>;
  top_fillers: Array<{ word: string; count: number }>;
  coaching_tips: string[];
}

export interface ExecutionResult {
  success: boolean;
  stdout: string;
  stderr: string;
  exit_code: number;
  duration_ms: number;
}

export type SessionActorState = 'idle' | 'listening' | 'thinking' | 'generating' | 'speaking' | 'ended';

export interface WsEnvelope<T = any> {
  seq: number;
  epoch: number;
  session_id: string;
  type: string;
  [key: string]: any;
}
