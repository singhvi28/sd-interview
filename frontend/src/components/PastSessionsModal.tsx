import React, { useEffect, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import {
  X,
  History,
  Layers,
  Code2,
  FileText,
  MessageSquare,
  Clock,
  CheckCircle2,
  CircleDashed,
  RefreshCw
} from 'lucide-react';
import { Problem, TranscriptEntry, FillerMetrics } from '../types';
import { getApiUrl } from '../utils/api';

interface PastSessionSummary {
  id: string;
  track: string;
  problem_id: string;
  difficulty: string;
  status: string;
  created_at: number;
  updated_at: number;
}

interface PastSessionDetail {
  session: PastSessionSummary;
  turns: TranscriptEntry[];
  evaluation: {
    session_id: string;
    verdict: string;
    score: number;
    report_markdown: string;
    metrics: FillerMetrics;
    created_at: number;
  } | null;
}

interface PastSessionsModalProps {
  problems: Problem[];
  onClose: () => void;
}

export const PastSessionsModal: React.FC<PastSessionsModalProps> = ({ problems, onClose }) => {
  const [sessions, setSessions] = useState<PastSessionSummary[]>([]);
  const [isLoadingList, setIsLoadingList] = useState(true);
  const [listError, setListError] = useState<string | null>(null);

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<PastSessionDetail | null>(null);
  const [isLoadingDetail, setIsLoadingDetail] = useState(false);
  const [activeTab, setActiveTab] = useState<'report' | 'transcript'>('report');

  const problemTitleMap = new Map(problems.map((p) => [p.id, p.title]));

  const loadSessions = async () => {
    setIsLoadingList(true);
    setListError(null);
    try {
      const res = await fetch(getApiUrl('/api/sessions?limit=50'));
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const items: PastSessionSummary[] = data.sessions || [];
      setSessions(items);
      if (items.length > 0 && !selectedId) {
        selectSession(items[0].id);
      }
    } catch (err: any) {
      setListError(err.message || 'Failed to load past sessions');
    } finally {
      setIsLoadingList(false);
    }
  };

  const selectSession = async (sessionId: string) => {
    setSelectedId(sessionId);
    setIsLoadingDetail(true);
    try {
      const res = await fetch(getApiUrl(`/api/sessions/${encodeURIComponent(sessionId)}`));
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data: PastSessionDetail = await res.json();
      setDetail(data);
      setActiveTab(data.evaluation ? 'report' : 'transcript');
    } catch (err) {
      console.error('Failed to load session details:', err);
      setDetail(null);
    } finally {
      setIsLoadingDetail(false);
    }
  };

  useEffect(() => {
    loadSessions();
  }, []);

  const formatDate = (ts: number) => {
    try {
      return new Date(ts * 1000).toLocaleString(undefined, {
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
      });
    } catch {
      return '';
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/85 backdrop-blur-md flex items-center justify-center p-4">
      <div className="bg-slate-900 border border-slate-800 rounded-2xl w-full max-w-5xl h-[85vh] shadow-2xl flex flex-col overflow-hidden">
        {/* Header */}
        <div className="px-5 py-4 border-b border-slate-800 bg-slate-950/60 flex items-center justify-between">
          <div className="flex items-center space-x-2.5">
            <div className="w-8 h-8 rounded-xl bg-blue-600/20 border border-blue-500/30 flex items-center justify-center text-blue-400">
              <History className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">Past Interview Sessions</h2>
              <p className="text-[11px] text-slate-400">Review saved transcripts and evaluation reports</p>
            </div>
          </div>

          <div className="flex items-center space-x-2">
            <button
              onClick={loadSessions}
              className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 transition-colors"
              title="Refresh sessions"
            >
              <RefreshCw className={`w-4 h-4 ${isLoadingList ? 'animate-spin' : ''}`} />
            </button>
            <button
              onClick={onClose}
              className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 transition-colors"
              title="Close"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Body Split */}
        <div className="flex-1 flex overflow-hidden">
          {/* Left: Session List */}
          <div className="w-72 sm:w-80 border-r border-slate-800 bg-slate-950/40 overflow-y-auto p-3 space-y-2">
            {isLoadingList ? (
              <div className="p-6 text-center text-xs text-slate-500">Loading sessions...</div>
            ) : listError ? (
              <div className="p-4 rounded-xl bg-rose-950/40 border border-rose-800 text-xs text-rose-300">
                {listError}
              </div>
            ) : sessions.length === 0 ? (
              <div className="p-6 text-center text-xs text-slate-500">
                No past sessions recorded yet. Complete an interview to see it here.
              </div>
            ) : (
              sessions.map((s) => {
                const isSelected = s.id === selectedId;
                const title = problemTitleMap.get(s.problem_id) || s.problem_id || 'System Design';
                return (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => selectSession(s.id)}
                    className={`w-full text-left p-3 rounded-xl border transition-all ${
                      isSelected
                        ? 'bg-blue-600/15 border-blue-500/70 text-white'
                        : 'bg-slate-900/60 border-slate-800/80 text-slate-300 hover:border-slate-700'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <span className="inline-flex items-center space-x-1 text-[10px] font-bold uppercase px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">
                        {s.track === 'lld' ? (
                          <Code2 className="w-3 h-3 text-emerald-400" />
                        ) : (
                          <Layers className="w-3 h-3 text-blue-400" />
                        )}
                        <span>{s.track.toUpperCase()}</span>
                      </span>
                      <span className="text-[10px] uppercase font-mono text-indigo-400">{s.difficulty}</span>
                    </div>
                    <div className="font-semibold text-xs truncate text-slate-100">{title}</div>
                    <div className="mt-1.5 flex items-center justify-between text-[10px] text-slate-400">
                      <span className="flex items-center space-x-1">
                        <Clock className="w-3 h-3" />
                        <span>{formatDate(s.created_at)}</span>
                      </span>
                      <span className="flex items-center space-x-1">
                        {s.status === 'completed' ? (
                          <>
                            <CheckCircle2 className="w-3 h-3 text-emerald-400" />
                            <span className="text-emerald-400">Completed</span>
                          </>
                        ) : (
                          <>
                            <CircleDashed className="w-3 h-3 text-amber-400" />
                            <span className="text-amber-400">Active</span>
                          </>
                        )}
                      </span>
                    </div>
                  </button>
                );
              })
            )}
          </div>

          {/* Right: Session Detail */}
          <div className="flex-1 flex flex-col overflow-hidden bg-slate-900/40">
            {isLoadingDetail ? (
              <div className="flex-1 flex items-center justify-center text-xs text-slate-400">
                Loading session details...
              </div>
            ) : !detail ? (
              <div className="flex-1 flex items-center justify-center text-xs text-slate-500">
                Select a session from the left to inspect its transcript and evaluation report.
              </div>
            ) : (
              <>
                {/* Detail Tabs */}
                <div className="px-4 py-2.5 border-b border-slate-800 flex items-center justify-between bg-slate-950/40">
                  <div className="flex items-center space-x-2">
                    <button
                      onClick={() => setActiveTab('report')}
                      className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                        activeTab === 'report'
                          ? 'bg-slate-800 text-blue-400'
                          : 'text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      <FileText className="w-3.5 h-3.5" />
                      <span>Evaluation Report</span>
                    </button>
                    <button
                      onClick={() => setActiveTab('transcript')}
                      className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                        activeTab === 'transcript'
                          ? 'bg-slate-800 text-blue-400'
                          : 'text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      <MessageSquare className="w-3.5 h-3.5" />
                      <span>Transcript ({detail.turns.length})</span>
                    </button>
                  </div>
                  {detail.evaluation?.verdict && detail.evaluation.verdict !== 'Unknown' && (
                    <span className="text-[11px] font-bold px-2.5 py-1 rounded-full bg-indigo-950 text-indigo-300 border border-indigo-800">
                      {detail.evaluation.verdict}
                    </span>
                  )}
                </div>

                {/* Detail Body */}
                <div className="flex-1 overflow-y-auto p-5 select-text">
                  {activeTab === 'report' ? (
                    detail.evaluation ? (
                      <div className="prose prose-invert prose-sm max-w-none prose-headings:text-slate-100 prose-p:text-slate-300 prose-code:text-indigo-300">
                        <ReactMarkdown>{detail.evaluation.report_markdown}</ReactMarkdown>
                      </div>
                    ) : (
                      <div className="p-8 text-center text-xs text-slate-500">
                        No evaluation report was generated for this session. Switch to the Transcript tab to view the dialogue.
                      </div>
                    )
                  ) : detail.turns.length === 0 ? (
                    <div className="p-8 text-center text-xs text-slate-500">
                      No dialogue turns were recorded in this session.
                    </div>
                  ) : (
                    <div className="space-y-3">
                      {detail.turns.map((t, i) => {
                        const isInterviewer = t.role === 'interviewer';
                        return (
                          <div
                            key={i}
                            className={`p-3 rounded-xl border text-xs leading-relaxed ${
                              isInterviewer
                                ? 'bg-slate-800/70 border-slate-700/60 text-slate-100'
                                : 'bg-blue-950/40 border-blue-900/60 text-blue-100'
                            }`}
                          >
                            <div className="text-[10px] font-mono opacity-60 mb-1 flex justify-between">
                              <span>{isInterviewer ? 'Interviewer' : 'Candidate'}</span>
                              <span>{t.timestamp}s</span>
                            </div>
                            <div className="prose prose-invert prose-xs max-w-none">
                              <ReactMarkdown>{t.text}</ReactMarkdown>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
