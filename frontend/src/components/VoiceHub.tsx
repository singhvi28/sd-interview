import React from 'react';
import { Mic, MicOff, BrainCircuit, Send, Volume2, Sparkles, Activity } from 'lucide-react';
import { FillerMetrics } from '../types';

interface VoiceHubProps {
  isListening: boolean;
  isMuted: boolean;
  isThinkingMode: boolean;
  isSpeaking: boolean;
  isTranscribing?: boolean;
  micError?: string | null;
  interimTranscript: string;
  fillerMetrics: FillerMetrics | null;
  onToggleMute: () => void;
  onToggleThinkingMode: () => void;
  onManualSend: () => void;
}

export const VoiceHub: React.FC<VoiceHubProps> = ({
  isListening,
  isMuted,
  isThinkingMode,
  isTranscribing = false,
  micError = null,
  interimTranscript,
  fillerMetrics,
  onToggleMute,
  onToggleThinkingMode,
  onManualSend
}) => {
  return (
    <div className="absolute bottom-5 left-1/2 -translate-x-1/2 z-30 flex flex-col items-center pointer-events-none select-none">
      {/* Mic Error or Status Pill */}
      {micError && (
        <div className="mb-2.5 px-4 py-1.5 rounded-full bg-rose-950/95 backdrop-blur-xl border border-rose-700/60 shadow-2xl flex items-center space-x-2 text-xs text-rose-200 animate-fadeIn pointer-events-auto">
          <span>Mic error: {micError} (You can still type in the Dialogue box)</span>
        </div>
      )}
      {isTranscribing && (
        <div className="mb-2.5 px-4 py-1.5 rounded-full bg-slate-900/95 backdrop-blur-xl border border-blue-500/50 shadow-2xl flex items-center space-x-2 text-xs text-blue-200 animate-fadeIn pointer-events-auto">
          <span className="w-2 h-2 rounded-full bg-blue-400 animate-ping" />
          <span>Sending your voice & whiteboard to Gemini...</span>
        </div>
      )}
      {interimTranscript && !isTranscribing && (
        <div className="mb-2.5 px-4 py-1.5 rounded-full bg-slate-900/95 backdrop-blur-xl border border-emerald-500/50 shadow-2xl flex items-center space-x-2 text-xs text-white animate-fadeIn pointer-events-auto">
          <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping" />
          <span className="font-semibold text-emerald-400 text-[11px] uppercase tracking-wider">Listening:</span>
          <span className="italic max-w-md truncate">"{interimTranscript}"</span>
        </div>
      )}

      {/* Main Glass Floating Control Dock */}
      <div className="bg-slate-900/95 backdrop-blur-2xl border border-slate-700/80 rounded-2xl px-3 py-2 shadow-2xl flex items-center space-x-2.5 pointer-events-auto ring-1 ring-white/10">
        {/* Mute/Live Mic Button */}
        <button
          onClick={onToggleMute}
          className={`flex items-center space-x-2 px-3.5 py-2 rounded-xl text-xs font-semibold border transition-all ${
            isMuted || !isListening
              ? 'bg-rose-950/70 border-rose-800 text-rose-400 hover:bg-rose-900/70 shadow-md shadow-rose-950/50'
              : 'bg-emerald-950/70 border-emerald-700/80 text-emerald-400 hover:bg-emerald-900/70 shadow-md shadow-emerald-950/50'
          }`}
          title="Toggle Microphone (Alt+M)"
        >
          {isMuted || !isListening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4 animate-pulse" />}
          <span>{isMuted || !isListening ? 'Muted' : 'Recording'}</span>
        </button>

        <div className="h-5 w-px bg-slate-700/60" />

        {/* Thinking Out Loud Mode Button (Solves Challenge 1) */}
        <button
          onClick={onToggleThinkingMode}
          className={`flex items-center space-x-2 px-3.5 py-2 rounded-xl text-xs font-semibold border transition-all ${
            isThinkingMode
              ? 'bg-amber-500 text-slate-950 border-amber-400 shadow-lg shadow-amber-500/30 ring-2 ring-amber-400/50 scale-105'
              : 'bg-slate-800/90 border-slate-700 text-slate-300 hover:bg-slate-750 hover:text-white'
          }`}
          title="Enable to think & calculate out loud without AI interrupting"
        >
          <BrainCircuit className={`w-4 h-4 ${isThinkingMode ? 'animate-bounce' : 'text-amber-400'}`} />
          <span>{isThinkingMode ? 'Thinking Mode Active' : 'Thinking Mode'}</span>
        </button>

        {/* Check In / Yield Turn Button */}
        <button
          onClick={onManualSend}
          disabled={isTranscribing}
          className="flex items-center space-x-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold bg-blue-600 hover:bg-blue-500 active:bg-blue-700 disabled:opacity-50 text-white shadow-md shadow-blue-600/30 transition-all active:scale-95"
          title="Send your recorded voice & whiteboard to the interviewer"
        >
          <Send className="w-3.5 h-3.5" />
          <span>{isTranscribing ? 'Sending...' : 'Check In'}</span>
        </button>

        <div className="h-5 w-px bg-slate-700/60" />

        {/* Real-time Filler Word Pill (Solves Challenge 2) */}
        <div
          className="flex items-center space-x-2 px-2.5 py-1.5 rounded-xl bg-slate-950/80 border border-slate-800 text-xs"
          title="Real-time Verbal Delivery Score"
        >
          <Activity className="w-3.5 h-3.5 text-amber-400" />
          <div className="flex items-center space-x-2 font-mono text-[11px]">
            <span className="text-slate-400">FPM:</span>
            <span
              className={`font-bold ${
                (fillerMetrics?.fillers_per_minute ?? 0) > 4
                  ? 'text-rose-400'
                  : (fillerMetrics?.fillers_per_minute ?? 0) > 2
                  ? 'text-amber-400'
                  : 'text-emerald-400'
              }`}
            >
              {fillerMetrics?.fillers_per_minute ?? '0.0'}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
};
