import React, { useState, useRef, useEffect } from 'react';
import ReactMarkdown from 'react-markdown';
import {
  Bot,
  User,
  MessageSquare,
  CheckSquare,
  BarChart2,
  Volume2,
  Sparkles,
  ChevronRight,
  ChevronLeft,
  Activity,
  Award,
  Send
} from 'lucide-react';
import { TranscriptEntry, Problem, FillerMetrics } from '../types';

interface ChatSidebarProps {
  problem: Problem | null;
  transcript: TranscriptEntry[];
  currentDelta: string;
  isInterviewerSpeaking: boolean;
  isThinkingMode: boolean;
  fillerMetrics: FillerMetrics | null;
  onSendText?: (text: string) => void;
}

export const ChatSidebar: React.FC<ChatSidebarProps> = ({
  problem,
  transcript,
  currentDelta,
  isInterviewerSpeaking,
  isThinkingMode,
  fillerMetrics,
  onSendText
}) => {
  const [activeTab, setActiveTab] = useState<'chat' | 'requirements' | 'metrics'>('chat');
  const [completedReqs, setCompletedReqs] = useState<Record<string, boolean>>({});
  const [isCollapsed, setIsCollapsed] = useState(false);
  const [draftMessage, setDraftMessage] = useState('');
  const scrollRef = useRef<HTMLDivElement>(null);

  const handleSubmitText = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = draftMessage.trim();
    if (!trimmed || !onSendText) return;
    onSendText(trimmed);
    setDraftMessage('');
  };

  useEffect(() => {
    if (activeTab === 'chat' && scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [transcript, currentDelta, activeTab]);

  const toggleReq = (req: string) => {
    setCompletedReqs((prev) => ({ ...prev, [req]: !prev[req] }));
  };

  return (
    <div
      className={`h-full bg-slate-900 border-l border-slate-800 flex flex-col transition-all duration-300 relative select-text ${
        isCollapsed ? 'w-12' : 'w-80 sm:w-96'
      }`}
    >
      {/* Collapse Toggle Button */}
      <button
        onClick={() => setIsCollapsed(!isCollapsed)}
        className="absolute -left-3 top-16 z-30 w-6 h-6 rounded-full bg-slate-800 border border-slate-700 text-slate-300 hover:text-white flex items-center justify-center shadow-lg transition-transform hover:scale-110"
        title={isCollapsed ? 'Expand Sidebar' : 'Collapse Sidebar'}
      >
        {isCollapsed ? <ChevronLeft className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
      </button>

      {isCollapsed ? (
        <div className="flex-1 py-4 flex flex-col items-center space-y-4 select-none">
          <div className="w-8 h-8 rounded-full bg-indigo-600/30 border border-indigo-500/50 flex items-center justify-center text-indigo-400">
            <Bot className="w-4 h-4" />
          </div>
          <button
            onClick={() => {
              setIsCollapsed(false);
              setActiveTab('chat');
            }}
            className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
            title="Chat Transcript"
          >
            <MessageSquare className="w-4 h-4" />
          </button>
          <button
            onClick={() => {
              setIsCollapsed(false);
              setActiveTab('requirements');
            }}
            className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
            title="Requirements Checklist"
          >
            <CheckSquare className="w-4 h-4" />
          </button>
          <button
            onClick={() => {
              setIsCollapsed(false);
              setActiveTab('metrics');
            }}
            className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
            title="Speech Metrics"
          >
            <BarChart2 className="w-4 h-4" />
          </button>
        </div>
      ) : (
        <>
          {/* Top: Interviewer Status Card */}
          <div className="p-3.5 bg-slate-950/80 border-b border-slate-800 flex items-center justify-between select-none">
            <div className="flex items-center space-x-3">
              <div className="relative">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-indigo-600 to-blue-500 p-0.5 shadow-md shadow-indigo-500/20">
                  <div className="w-full h-full bg-slate-950 rounded-[10px] flex items-center justify-center text-indigo-400">
                    <Bot className="w-5 h-5" />
                  </div>
                </div>
                {/* Status Dot */}
                <span
                  className={`absolute -bottom-0.5 -right-0.5 w-3 h-3 rounded-full border-2 border-slate-950 ${
                    isInterviewerSpeaking
                      ? 'bg-blue-400 animate-ping'
                      : isThinkingMode
                      ? 'bg-amber-400'
                      : 'bg-emerald-400'
                  }`}
                />
              </div>

              <div>
                <div className="font-semibold text-xs text-white flex items-center space-x-1.5">
                  <span>AI Interviewer</span>
                  <span className="text-[10px] px-1.5 py-0.2 rounded bg-indigo-950 text-indigo-400 border border-indigo-800 font-mono">
                    Gemini 3 Flash
                  </span>
                </div>
                <div className="text-[11px] text-slate-400 mt-0.5 flex items-center space-x-1">
                  {isInterviewerSpeaking ? (
                    <span className="text-blue-400 font-medium flex items-center space-x-1">
                      <Volume2 className="w-3 h-3 animate-pulse" />
                      <span>Speaking...</span>
                    </span>
                  ) : isThinkingMode ? (
                    <span className="text-amber-400">Candidate Thinking Out Loud</span>
                  ) : (
                    <span className="text-emerald-400">Listening to you</span>
                  )}
                </div>
              </div>
            </div>
          </div>

          {/* Navigation Tabs */}
          <div className="h-10 border-b border-slate-800 bg-slate-950/40 flex items-center px-2 space-x-1 select-none">
            <button
              onClick={() => setActiveTab('chat')}
              className={`flex-1 flex items-center justify-center space-x-1.5 py-1.5 rounded-lg text-xs font-medium transition-all ${
                activeTab === 'chat'
                  ? 'bg-slate-800 text-blue-400 shadow-sm'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/40'
              }`}
            >
              <MessageSquare className="w-3.5 h-3.5" />
              <span>Dialogue</span>
            </button>

            <button
              onClick={() => setActiveTab('requirements')}
              className={`flex-1 flex items-center justify-center space-x-1.5 py-1.5 rounded-lg text-xs font-medium transition-all ${
                activeTab === 'requirements'
                  ? 'bg-slate-800 text-blue-400 shadow-sm'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/40'
              }`}
            >
              <CheckSquare className="w-3.5 h-3.5" />
              <span>Scope & Reqs</span>
            </button>

            <button
              onClick={() => setActiveTab('metrics')}
              className={`flex-1 flex items-center justify-center space-x-1.5 py-1.5 rounded-lg text-xs font-medium transition-all ${
                activeTab === 'metrics'
                  ? 'bg-slate-800 text-blue-400 shadow-sm'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/40'
              }`}
            >
              <BarChart2 className="w-3.5 h-3.5" />
              <span>Speech</span>
            </button>
          </div>

          {/* Content Body Based on Tab */}
          <div className="flex-1 overflow-hidden flex flex-col">
            {activeTab === 'chat' && (
              <div ref={scrollRef} className="flex-1 p-3.5 overflow-y-auto space-y-3.5 select-text">
                {transcript.length === 0 && !isInterviewerSpeaking && (
                  <div className="p-4 text-center text-xs text-slate-500 mt-8 space-y-2">
                    <Sparkles className="w-6 h-6 text-slate-600 mx-auto" />
                    <div>The interviewer will greet you and present the problem statement shortly.</div>
                  </div>
                )}

                {transcript.map((entry, idx) => {
                  const isInterviewer = entry.role === 'interviewer';
                  return (
                    <div
                      key={idx}
                      className={`flex items-start space-x-2.5 ${
                        isInterviewer ? 'justify-start' : 'justify-end'
                      }`}
                    >
                      {isInterviewer && (
                        <div className="w-7 h-7 rounded-lg bg-indigo-600/30 border border-indigo-500/40 flex items-center justify-center text-indigo-400 shrink-0 mt-0.5">
                          <Bot className="w-4 h-4" />
                        </div>
                      )}

                      <div
                        className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed shadow-sm ${
                          isInterviewer
                            ? 'bg-slate-800/90 text-slate-100 border border-slate-700/60'
                            : 'bg-gradient-to-r from-blue-600 to-indigo-600 text-white'
                        }`}
                      >
                        <div className="text-[10px] opacity-60 font-mono mb-1 flex items-center justify-between">
                          <span>{isInterviewer ? 'Interviewer' : 'You'}</span>
                          <span>{entry.timestamp}s</span>
                        </div>
                        <div className="prose prose-invert prose-xs max-w-none">
                          <ReactMarkdown>{entry.text}</ReactMarkdown>
                        </div>
                      </div>

                      {!isInterviewer && (
                        <div className="w-7 h-7 rounded-lg bg-blue-600/30 border border-blue-500/40 flex items-center justify-center text-blue-300 shrink-0 mt-0.5">
                          <User className="w-4 h-4" />
                        </div>
                      )}
                    </div>
                  );
                })}

                {/* Live Streaming Delta */}
                {isInterviewerSpeaking && currentDelta && (
                  <div className="flex items-start space-x-2.5 justify-start animate-fadeIn">
                    <div className="w-7 h-7 rounded-lg bg-indigo-600/30 border border-indigo-500/40 flex items-center justify-center text-indigo-400 shrink-0 mt-0.5 animate-pulse">
                      <Bot className="w-4 h-4" />
                    </div>
                    <div className="max-w-[85%] rounded-2xl px-3.5 py-2.5 text-xs bg-slate-800/90 text-slate-100 border border-indigo-500/40 shadow-sm">
                      <div className="text-[10px] text-indigo-400 font-mono mb-1 flex items-center space-x-1.5">
                        <span className="w-1.5 h-1.5 rounded-full bg-indigo-400 animate-ping" />
                        <span>Interviewer is speaking...</span>
                      </div>
                      <div className="prose prose-invert prose-xs max-w-none text-slate-200">
                        <ReactMarkdown>{currentDelta}</ReactMarkdown>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            )}

            {activeTab === 'chat' && onSendText && (
              <form
                onSubmit={handleSubmitText}
                className="p-2.5 border-t border-slate-800 bg-slate-950/70 flex items-center space-x-2"
              >
                <input
                  type="text"
                  value={draftMessage}
                  onChange={(e) => setDraftMessage(e.target.value)}
                  placeholder="Type a response or question..."
                  className="flex-1 bg-slate-900 border border-slate-700/80 rounded-xl px-3 py-2 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-blue-500"
                />
                <button
                  type="submit"
                  disabled={!draftMessage.trim()}
                  className="p-2 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-40 text-white transition-colors shrink-0"
                  title="Send message"
                >
                  <Send className="w-3.5 h-3.5" />
                </button>
              </form>
            )}

            {activeTab === 'requirements' && problem && (
              <div className="flex-1 p-4 overflow-y-auto space-y-4 select-none text-xs">
                <div>
                  <div className="font-bold text-sm text-white">{problem.title}</div>
                  <p className="text-slate-400 text-xs mt-1 leading-relaxed">{problem.summary}</p>
                </div>

                {/* Functional Reqs */}
                <div className="space-y-2">
                  <div className="text-[11px] font-bold uppercase tracking-wider text-blue-400 flex items-center space-x-1.5">
                    <span>Functional Requirements</span>
                  </div>
                  <div className="space-y-1.5">
                    {problem.functional_reqs.map((req, idx) => (
                      <div
                        key={idx}
                        onClick={() => toggleReq(`f_${idx}`)}
                        className={`p-2.5 rounded-xl border cursor-pointer transition-all flex items-start space-x-2.5 ${
                          completedReqs[`f_${idx}`]
                            ? 'bg-emerald-950/40 border-emerald-800 text-slate-300'
                            : 'bg-slate-950/60 border-slate-800 text-slate-300 hover:border-slate-700'
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={!!completedReqs[`f_${idx}`]}
                          onChange={() => {}}
                          className="mt-0.5 rounded text-blue-600 focus:ring-0"
                        />
                        <span className={completedReqs[`f_${idx}`] ? 'line-through text-slate-400' : ''}>
                          {req}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Non-Functional Reqs */}
                <div className="space-y-2">
                  <div className="text-[11px] font-bold uppercase tracking-wider text-indigo-400 flex items-center space-x-1.5">
                    <span>Non-Functional Requirements & SLAs</span>
                  </div>
                  <div className="space-y-1.5">
                    {problem.non_functional_reqs.map((req, idx) => (
                      <div
                        key={idx}
                        className="p-2.5 rounded-xl bg-slate-950/60 border border-slate-800 text-slate-300 flex items-start space-x-2"
                      >
                        <span className="w-1.5 h-1.5 rounded-full bg-indigo-400 mt-1.5 shrink-0" />
                        <span>{req}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {activeTab === 'metrics' && (
              <div className="flex-1 p-4 overflow-y-auto space-y-4 select-none text-xs">
                <div className="flex items-center space-x-2 text-amber-400 font-bold text-xs uppercase tracking-wider">
                  <Activity className="w-4 h-4" />
                  <span>Real-Time Speech Coaching</span>
                </div>

                {/* FPM Card */}
                <div className="p-3.5 rounded-2xl bg-slate-950 border border-slate-800 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-slate-400 text-xs">Fillers Per Minute (FPM)</span>
                    <span
                      className={`font-mono text-sm font-bold ${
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
                  {/* Progress bar */}
                  <div className="w-full h-2 rounded-full bg-slate-800 overflow-hidden">
                    <div
                      className={`h-full transition-all duration-500 ${
                        (fillerMetrics?.fillers_per_minute ?? 0) > 4
                          ? 'bg-rose-500'
                          : (fillerMetrics?.fillers_per_minute ?? 0) > 2
                          ? 'bg-amber-500'
                          : 'bg-emerald-500'
                      }`}
                      style={{
                        width: `${Math.min(100, ((fillerMetrics?.fillers_per_minute ?? 0) / 8) * 100)}%`
                      }}
                    />
                  </div>
                  <div className="flex justify-between text-[10px] text-slate-500">
                    <span>0 (Crisp)</span>
                    <span>2.5 (Normal)</span>
                    <span>5.0+ (Distracting)</span>
                  </div>
                </div>

                {/* Top Crutches Breakdown */}
                <div className="space-y-2">
                  <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                    Detected Crutch Words
                  </span>
                  {fillerMetrics && fillerMetrics.top_fillers.length > 0 ? (
                    <div className="space-y-1.5">
                      {fillerMetrics.top_fillers.slice(0, 5).map((f) => (
                        <div
                          key={f.word}
                          className="flex items-center justify-between p-2 rounded-xl bg-slate-950/60 border border-slate-800"
                        >
                          <span className="font-mono text-slate-300">"{f.word}"</span>
                          <span className="px-2 py-0.5 rounded-full bg-amber-950 text-amber-400 border border-amber-800 text-[10px] font-bold">
                            {f.count}x
                          </span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="p-3 text-center text-slate-500 italic bg-slate-950/40 rounded-xl border border-slate-800/60">
                      No verbal crutches detected yet. Great composure!
                    </div>
                  )}
                </div>

                {/* Coaching Tips */}
                {fillerMetrics && fillerMetrics.coaching_tips.length > 0 && (
                  <div className="p-3 rounded-xl bg-blue-950/30 border border-blue-900/50 text-slate-300 space-y-1.5">
                    <div className="flex items-center space-x-1.5 text-blue-400 font-semibold text-[11px]">
                      <Award className="w-3.5 h-3.5" />
                      <span>Delivery Tip</span>
                    </div>
                    <p className="text-[11px] leading-relaxed text-slate-300">
                      {fillerMetrics.coaching_tips[0]}
                    </p>
                  </div>
                )}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
};
