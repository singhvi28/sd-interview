import React, { useState, useEffect } from 'react';
import { Track, SeniorityLevel, Problem } from '../types';
import { Layers, Code2, Sparkles, ChevronRight, History, X, Loader2 } from 'lucide-react';

interface SetupModalProps {
  hldProblems: Problem[];
  lldProblems: Problem[];
  initialTrack?: Track;
  isLoadingProblems?: boolean;
  onStart: (track: Track, problemId: string, difficulty: SeniorityLevel) => void;
  onClose?: () => void;
  onOpenPastSessions?: () => void;
}

export const SetupModal: React.FC<SetupModalProps> = ({
  hldProblems,
  lldProblems,
  initialTrack = 'hld',
  isLoadingProblems = false,
  onStart,
  onClose,
  onOpenPastSessions
}) => {
  const [track, setTrack] = useState<Track>(initialTrack);
  const initialList = initialTrack === 'hld' ? hldProblems : lldProblems;
  const [selectedProblemId, setSelectedProblemId] = useState<string>(
    initialList[0]?.id || ''
  );
  const [difficulty, setDifficulty] = useState<SeniorityLevel>('senior');

  const problems = track === 'hld' ? hldProblems : lldProblems;
  const currentProblem = problems.find((p) => p.id === selectedProblemId) || problems[0];

  useEffect(() => {
    setTrack(initialTrack);
    const list = initialTrack === 'hld' ? hldProblems : lldProblems;
    if (list.length > 0) {
      setSelectedProblemId(list[0].id);
    }
  }, [initialTrack]);

  useEffect(() => {
    if (problems.length > 0 && !problems.some((p) => p.id === selectedProblemId)) {
      setSelectedProblemId(problems[0].id);
    }
  }, [problems, selectedProblemId]);

  useEffect(() => {
    if (!onClose) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [onClose]);

  const handleTrackChange = (newTrack: Track) => {
    setTrack(newTrack);
    const list = newTrack === 'hld' ? hldProblems : lldProblems;
    if (list.length > 0) {
      setSelectedProblemId(list[0].id);
    }
  };

  const seniorityLevels: { id: SeniorityLevel; label: string; desc: string }[] = [
    { id: 'entry', label: 'Entry Level', desc: 'Focus on fundamentals, basic schemas & clean APIs' },
    { id: 'junior', label: 'Junior', desc: 'Caching basics, component separation, standard trade-offs' },
    { id: 'mid', label: 'Mid-Level', desc: 'Scalability, read/write ratios, partitioning, SOLID patterns' },
    { id: 'senior', label: 'Senior', desc: 'High availability, CAP/PACELC, replication, backpressure' }
  ];

  return (
    <div
      className="fixed inset-0 z-50 bg-slate-950/80 backdrop-blur-md flex items-center justify-center p-4 animate-fadeIn"
      onClick={() => onClose?.()}
    >
      <div
        className="bg-slate-900 border border-slate-800 rounded-2xl w-full max-w-2xl shadow-2xl overflow-hidden flex flex-col max-h-[90vh]"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="p-6 border-b border-slate-800 bg-gradient-to-r from-slate-900 via-blue-950/30 to-slate-900 flex items-start justify-between gap-4">
          <div>
            <div className="flex items-center space-x-2 text-blue-400 text-xs font-semibold uppercase tracking-wider mb-1">
              <Sparkles className="w-4 h-4" />
              <span>AI Technical Interview Studio</span>
            </div>
            <h2 className="text-2xl font-bold text-white tracking-tight">Configure Your Interview Session</h2>
            <p className="text-slate-400 text-xs mt-1">
              Simulate a realistic in-person technical design interview calibrated to your target seniority level.
            </p>
          </div>
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors shrink-0"
              aria-label="Close setup"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>

        {/* Body */}
        <div className="p-6 space-y-6 overflow-y-auto">
          {/* Track Selection */}
          <div>
            <label className="text-xs font-semibold uppercase tracking-wider text-slate-400 block mb-2">
              Select Interview Track
            </label>
            <div className="grid grid-cols-2 gap-3">
              <button
                type="button"
                onClick={() => handleTrackChange('hld')}
                className={`p-3.5 rounded-xl border text-left flex items-start space-x-3 transition-all ${
                  track === 'hld'
                    ? 'bg-blue-600/10 border-blue-500 text-white shadow-md shadow-blue-500/10'
                    : 'bg-slate-950/50 border-slate-800 text-slate-400 hover:border-slate-700'
                }`}
              >
                <div className="p-2 rounded-lg bg-blue-500/20 text-blue-400">
                  <Layers className="w-5 h-5" />
                </div>
                <div>
                  <div className="font-semibold text-sm">High-Level Design (HLD)</div>
                  <div className="text-xs text-slate-400 mt-0.5">Excalidraw whiteboard with System Design stencils</div>
                </div>
              </button>

              <button
                type="button"
                onClick={() => handleTrackChange('lld')}
                className={`p-3.5 rounded-xl border text-left flex items-start space-x-3 transition-all ${
                  track === 'lld'
                    ? 'bg-emerald-600/10 border-emerald-500 text-white shadow-md shadow-emerald-500/10'
                    : 'bg-slate-950/50 border-slate-800 text-slate-400 hover:border-slate-700'
                }`}
              >
                <div className="p-2 rounded-lg bg-emerald-500/20 text-emerald-400">
                  <Code2 className="w-5 h-5" />
                </div>
                <div>
                  <div className="font-semibold text-sm">Low-Level Design (LLD)</div>
                  <div className="text-xs text-slate-400 mt-0.5">Monaco code editor with Python 3.12 sandbox runner</div>
                </div>
              </button>
            </div>
          </div>

          {/* Problem Selection */}
          <div>
            <label className="text-xs font-semibold uppercase tracking-wider text-slate-400 block mb-2">
              Select Problem
            </label>
            {isLoadingProblems && problems.length === 0 ? (
              <div className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-sm text-slate-400 flex items-center space-x-2">
                <Loader2 className="w-4 h-4 animate-spin text-blue-400" />
                <span>Loading problem library…</span>
              </div>
            ) : (
              <select
                value={currentProblem?.id || selectedProblemId}
                onChange={(e) => setSelectedProblemId(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500"
              >
                {problems.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title} ({p.category})
                  </option>
                ))}
              </select>
            )}

            {currentProblem && (
              <div className="mt-2.5 p-3 rounded-lg bg-slate-950/70 border border-slate-800/80 text-xs text-slate-300">
                <span className="font-medium text-slate-200">{currentProblem.title}:</span> {currentProblem.summary}
              </div>
            )}
          </div>

          {/* Difficulty Level */}
          <div>
            <label className="text-xs font-semibold uppercase tracking-wider text-slate-400 block mb-2">
              Target Seniority Level
            </label>
            <div className="grid grid-cols-2 gap-2.5">
              {seniorityLevels.map((lvl) => (
                <button
                  key={lvl.id}
                  type="button"
                  onClick={() => setDifficulty(lvl.id)}
                  className={`p-2.5 rounded-lg border text-left transition-all ${
                    difficulty === lvl.id
                      ? 'bg-indigo-600/20 border-indigo-500 text-white shadow-sm shadow-indigo-500/20'
                      : 'bg-slate-950/40 border-slate-800 text-slate-400 hover:border-slate-700'
                  }`}
                >
                  <div className="font-semibold text-xs text-indigo-300 uppercase tracking-wide">{lvl.label}</div>
                  <div className="text-[11px] text-slate-400 mt-0.5 line-clamp-2">{lvl.desc}</div>
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="p-4 border-t border-slate-800 bg-slate-950/40 flex items-center justify-between">
          {onOpenPastSessions ? (
            <button
              type="button"
              onClick={onOpenPastSessions}
              className="flex items-center space-x-2 px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 font-medium text-xs border border-slate-700 transition-colors"
            >
              <History className="w-4 h-4 text-slate-400" />
              <span>Past Sessions</span>
            </button>
          ) : (
            <div />
          )}
          <button
            type="button"
            disabled={!currentProblem}
            onClick={() => currentProblem && onStart(track, currentProblem.id, difficulty)}
            className="flex items-center space-x-2 px-5 py-2.5 rounded-full bg-blue-600 hover:bg-blue-500 active:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed text-white font-semibold text-sm shadow-lg shadow-blue-600/30 transition-all"
          >
            <span>Start Live Interview</span>
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
};
