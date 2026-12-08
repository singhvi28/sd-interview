import React, { useState, useEffect } from 'react';
import { Track, SeniorityLevel, Problem } from '../types';
import { Mic, PhoneOff, Clock, Award, Layers, Code2, Sparkles, UserCheck } from 'lucide-react';

interface HeaderProps {
  track: Track;
  problem: Problem | null;
  difficulty: SeniorityLevel;
  isConnected: boolean;
  onEndInterview: () => void;
  isThinkingMode: boolean;
  isSpeaking: boolean;
}

export const Header: React.FC<HeaderProps> = ({
  track,
  problem,
  difficulty,
  isConnected,
  onEndInterview,
  isThinkingMode,
  isSpeaking
}) => {
  const [elapsedSeconds, setElapsedSeconds] = useState(0);

  useEffect(() => {
    const timer = setInterval(() => {
      setElapsedSeconds((prev) => prev + 1);
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  const formatTime = (secs: number) => {
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
  };

  const difficultyColors: Record<SeniorityLevel, string> = {
    entry: 'bg-emerald-950/80 text-emerald-400 border-emerald-800',
    junior: 'bg-teal-950/80 text-teal-400 border-teal-800',
    mid: 'bg-blue-950/80 text-blue-400 border-blue-800',
    senior: 'bg-indigo-950/80 text-indigo-400 border-indigo-750',
    staff: 'bg-purple-950/80 text-purple-400 border-purple-800',
    'staff+': 'bg-rose-950/80 text-rose-400 border-rose-800'
  };

  return (
    <header className="h-14 bg-slate-900/90 backdrop-blur-md border-b border-slate-800 px-4 flex items-center justify-between select-none z-20">
      {/* Left: Branding & Track & Level */}
      <div className="flex items-center space-x-3">
        <div className="flex items-center space-x-2">
          <div className="w-8 h-8 rounded-xl bg-gradient-to-tr from-blue-600 to-indigo-500 flex items-center justify-center shadow-lg shadow-blue-500/20">
            <Sparkles className="w-4 h-4 text-white" />
          </div>
          <div>
            <span className="font-bold text-xs tracking-tight text-white block">SD Interview Studio</span>
            <span className="text-[10px] text-slate-400 font-mono -mt-1 block">agy cli copilot</span>
          </div>
        </div>

        <div className="h-4 w-px bg-slate-800" />

        {/* Track Badge */}
        <div className="flex items-center space-x-1.5 px-2.5 py-1 rounded-lg bg-slate-800 border border-slate-700 text-xs font-semibold text-slate-200">
          {track === 'hld' ? (
            <>
              <Layers className="w-3.5 h-3.5 text-blue-400" />
              <span>System Design (HLD)</span>
            </>
          ) : (
            <>
              <Code2 className="w-3.5 h-3.5 text-emerald-400" />
              <span>Object Design (Python 3.12)</span>
            </>
          )}
        </div>

        {/* Difficulty Pill */}
        <div
          className={`px-2.5 py-0.5 rounded-md text-[11px] font-bold uppercase tracking-wider border shadow-sm ${
            difficultyColors[difficulty] || difficultyColors.senior
          }`}
        >
          {difficulty}
        </div>
      </div>

      {/* Center: Problem Title */}
      {problem && (
        <div className="hidden lg:flex items-center space-x-2 text-xs font-medium text-slate-300 bg-slate-950/70 px-4 py-1.5 rounded-full border border-slate-800 shadow-inner max-w-md truncate">
          <span className="w-2 h-2 rounded-full bg-blue-500 animate-pulse shrink-0" />
          <span className="truncate">{problem.title}</span>
        </div>
      )}

      {/* Right: Timer & Dedicated End Button */}
      <div className="flex items-center space-x-3">
        {/* Timer */}
        <div className="flex items-center space-x-1.5 font-mono text-xs text-slate-300 bg-slate-950 px-3 py-1.5 rounded-lg border border-slate-800 shadow-sm">
          <Clock className="w-3.5 h-3.5 text-slate-400" />
          <span>{formatTime(elapsedSeconds)}</span>
        </div>

        {/* Dedicated End Button */}
        <button
          onClick={onEndInterview}
          className="flex items-center space-x-1.5 px-3.5 py-1.5 rounded-xl bg-gradient-to-r from-rose-600 to-red-600 hover:from-rose-500 hover:to-red-500 active:scale-95 text-white text-xs font-bold shadow-lg shadow-rose-600/25 transition-all"
        >
          <PhoneOff className="w-3.5 h-3.5" />
          <span>End Interview</span>
        </button>
      </div>
    </header>
  );
};
