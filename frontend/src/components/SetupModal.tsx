import React, { useState } from 'react';
import { Track, SeniorityLevel, Problem } from '../types';
import { Layers, Code2, Sparkles, ChevronRight } from 'lucide-react';

interface SetupModalProps {
  hldProblems: Problem[];
  lldProblems: Problem[];
  onStart: (track: Track, problemId: string, difficulty: SeniorityLevel, personaId?: string) => void;
}

export const SetupModal: React.FC<SetupModalProps> = ({
  hldProblems,
  lldProblems,
  onStart
}) => {
  const [track, setTrack] = useState<Track>('hld');
  const [selectedProblemId, setSelectedProblemId] = useState<string>(
    hldProblems[0]?.id || 'rate_limiter'
  );
  const [difficulty, setDifficulty] = useState<SeniorityLevel>('senior');
  const [personaId, setPersonaId] = useState<string>('chen');

  const problems = track === 'hld' ? hldProblems : lldProblems;
  const currentProblem = problems.find((p) => p.id === selectedProblemId) || problems[0];

  const personas = [
    {
      id: 'chen',
      name: 'Dr. Sarah Chen',
      title: 'Pragmatic Tech Lead',
      desc: 'Focuses on trade-offs, simplicity, operation & monitoring.'
    },
    {
      id: 'vance',
      name: 'Marcus Vance',
      title: 'Scalability Bar-Raiser',
      desc: 'Drills deep into 1M QPS bottlenecks, tail latency & failover.'
    },
    {
      id: 'rostova',
      name: 'Elena Rostova',
      title: 'Principal Architect',
      desc: 'Focuses on clean API contracts, schemas & consistency models.'
    }
  ];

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
    { id: 'senior', label: 'Senior', desc: 'High availability, CAP/PACELC, replication, backpressure' },
    { id: 'staff', label: 'Staff', desc: 'Multi-region failover, cost modeling, zero-downtime, SLOs' },
    { id: 'staff+', label: 'Staff+', desc: 'Organizational boundaries, cross-system resilience, extreme edge cases' }
  ];

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/80 backdrop-blur-md flex items-center justify-center p-4">
      <div className="bg-slate-900 border border-slate-800 rounded-2xl w-full max-w-2xl shadow-2xl overflow-hidden flex flex-col max-h-[90vh]">
        {/* Header */}
        <div className="p-6 border-b border-slate-800 bg-gradient-to-r from-slate-900 via-blue-950/30 to-slate-900">
          <div className="flex items-center space-x-2 text-blue-400 text-xs font-semibold uppercase tracking-wider mb-1">
            <Sparkles className="w-4 h-4" />
            <span>AI Technical Interview Studio</span>
          </div>
          <h2 className="text-2xl font-bold text-white tracking-tight">Configure Your Interview Session</h2>
          <p className="text-slate-400 text-xs mt-1">
            Simulate a realistic in-person FAANG technical design interview with phase-aware calibrated personas.
          </p>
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
            <select
              value={selectedProblemId}
              onChange={(e) => setSelectedProblemId(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-sm text-white focus:outline-none focus:border-blue-500"
            >
              {problems.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.title} ({p.category})
                </option>
              ))}
            </select>

            {currentProblem && (
              <div className="mt-2.5 p-3 rounded-lg bg-slate-950/70 border border-slate-800/80 text-xs text-slate-300">
                <span className="font-medium text-slate-200">{currentProblem.title}:</span> {currentProblem.summary}
              </div>
            )}
          </div>

          {/* Persona Selection */}
          <div>
            <label className="text-xs font-semibold uppercase tracking-wider text-slate-400 block mb-2">
              Interviewer Persona
            </label>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              {personas.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => setPersonaId(p.id)}
                  className={`p-3 rounded-xl border text-left transition-all ${
                    personaId === p.id
                      ? 'bg-purple-600/20 border-purple-500 text-white shadow-sm shadow-purple-500/20'
                      : 'bg-slate-950/40 border-slate-800 text-slate-400 hover:border-slate-700'
                  }`}
                >
                  <div className="font-semibold text-xs text-purple-300">{p.name}</div>
                  <div className="text-[11px] font-medium text-slate-300 mt-0.5">{p.title}</div>
                  <div className="text-[11px] text-slate-400 mt-1 line-clamp-2">{p.desc}</div>
                </button>
              ))}
            </div>
          </div>

          {/* Difficulty Level */}
          <div>
            <label className="text-xs font-semibold uppercase tracking-wider text-slate-400 block mb-2">
              Target Seniority Level
            </label>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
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
        <div className="p-4 border-t border-slate-800 bg-slate-950/40 flex justify-end">
          <button
            onClick={() => onStart(track, selectedProblemId, difficulty, personaId)}
            className="flex items-center space-x-2 px-5 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 active:bg-blue-700 text-white font-semibold text-sm shadow-lg shadow-blue-600/30 transition-all"
          >
            <span>Start Live Interview</span>
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
};
