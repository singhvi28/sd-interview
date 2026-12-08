import React, { useEffect } from 'react';
import ReactMarkdown from 'react-markdown';
import confetti from 'canvas-confetti';
import { Award, CheckCircle2, Copy, RefreshCw, BarChart2, Mic } from 'lucide-react';
import { FillerMetrics } from '../types';

interface ReportModalProps {
  reportMarkdown: string;
  metrics: FillerMetrics | null;
  onRestart: () => void;
}

export const ReportModal: React.FC<ReportModalProps> = ({
  reportMarkdown,
  metrics,
  onRestart
}) => {
  useEffect(() => {
    // If verdict is Hire or Strong Hire, trigger confetti
    if (reportMarkdown.toLowerCase().includes('strong hire') || reportMarkdown.toLowerCase().includes('verdict: hire')) {
      confetti({
        particleCount: 100,
        spread: 70,
        origin: { y: 0.6 }
      });
    }
  }, [reportMarkdown]);

  const handleCopy = () => {
    navigator.clipboard.writeText(reportMarkdown);
    alert('Report markdown copied to clipboard!');
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/85 backdrop-blur-md flex items-center justify-center p-4">
      <div className="bg-slate-900 border border-slate-800 rounded-2xl w-full max-w-4xl shadow-2xl flex flex-col max-h-[92vh] overflow-hidden">
        {/* Header */}
        <div className="p-5 border-b border-slate-800 bg-gradient-to-r from-slate-900 via-indigo-950/40 to-slate-900 flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 rounded-xl bg-indigo-600/20 border border-indigo-500/40 flex items-center justify-center text-indigo-400">
              <Award className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-xl font-bold text-white tracking-tight">Interview Evaluation Dossier</h2>
              <p className="text-xs text-slate-400">FAANG Bar-Raiser Assessment & Speech Coaching Scorecard</p>
            </div>
          </div>

          <div className="flex items-center space-x-2">
            <button
              onClick={handleCopy}
              className="flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold border border-slate-700 transition-colors"
            >
              <Copy className="w-3.5 h-3.5" />
              <span>Copy Report</span>
            </button>
            <button
              onClick={onRestart}
              className="flex items-center space-x-1.5 px-3.5 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold shadow-md shadow-blue-600/30 transition-colors"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              <span>New Session</span>
            </button>
          </div>
        </div>

        {/* Filler Word Quick Summary Banner */}
        {metrics && (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 p-4 bg-slate-950 border-b border-slate-800/80 select-none">
            <div className="p-2.5 rounded-lg bg-slate-900/60 border border-slate-800 flex items-center space-x-2.5">
              <Mic className="w-4 h-4 text-amber-400 shrink-0" />
              <div>
                <div className="text-[10px] text-slate-400 uppercase font-bold tracking-wider">Total Fillers</div>
                <div className="text-sm font-bold text-slate-100">{metrics.total_fillers}</div>
              </div>
            </div>

            <div className="p-2.5 rounded-lg bg-slate-900/60 border border-slate-800 flex items-center space-x-2.5">
              <BarChart2 className="w-4 h-4 text-indigo-400 shrink-0" />
              <div>
                <div className="text-[10px] text-slate-400 uppercase font-bold tracking-wider">Fillers / Min</div>
                <div
                  className={`text-sm font-bold ${
                    metrics.fillers_per_minute > 4 ? 'text-rose-400' : 'text-emerald-400'
                  }`}
                >
                  {metrics.fillers_per_minute}
                </div>
              </div>
            </div>

            <div className="p-2.5 rounded-lg bg-slate-900/60 border border-slate-800 flex items-center space-x-2.5">
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
              <div>
                <div className="text-[10px] text-slate-400 uppercase font-bold tracking-wider">Clean Speech</div>
                <div className="text-sm font-bold text-slate-100">{metrics.clean_speech_percentage}%</div>
              </div>
            </div>

            <div className="p-2.5 rounded-lg bg-slate-900/60 border border-slate-800 flex items-center space-x-2.5">
              <Award className="w-4 h-4 text-blue-400 shrink-0" />
              <div>
                <div className="text-[10px] text-slate-400 uppercase font-bold tracking-wider">Primary Crutch</div>
                <div className="text-sm font-bold text-amber-300 truncate">
                  {metrics.top_fillers[0]?.word || 'None'}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Report Content Body */}
        <div className="flex-1 p-6 overflow-y-auto select-text prose prose-invert prose-sm max-w-none prose-headings:text-slate-100 prose-headings:font-bold prose-p:text-slate-300 prose-code:text-indigo-300 prose-pre:bg-slate-950 prose-pre:border prose-pre:border-slate-800 prose-table:border prose-table:border-slate-800 prose-th:bg-slate-950 prose-th:p-2 prose-td:p-2">
          <ReactMarkdown>{reportMarkdown}</ReactMarkdown>
        </div>
      </div>
    </div>
  );
};
