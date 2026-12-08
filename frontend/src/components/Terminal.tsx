import React from 'react';
import { Terminal as TerminalIcon, CheckCircle2, XCircle, Clock } from 'lucide-react';
import { ExecutionResult } from '../types';

interface TerminalProps {
  result: ExecutionResult | null;
  isRunning: boolean;
}

export const Terminal: React.FC<TerminalProps> = ({ result, isRunning }) => {
  return (
    <div className="h-48 bg-slate-950 border-t border-slate-800 flex flex-col font-mono text-xs select-text">
      {/* Terminal Title Bar */}
      <div className="h-8 bg-slate-900 border-b border-slate-800 px-3 flex items-center justify-between">
        <div className="flex items-center space-x-2 text-slate-300">
          <TerminalIcon className="w-3.5 h-3.5 text-emerald-400" />
          <span className="font-semibold text-[11px]">Python 3.12.3 Console</span>
        </div>

        {result && !isRunning && (
          <div className="flex items-center space-x-3 text-[11px]">
            <div className="flex items-center space-x-1 text-slate-400">
              <Clock className="w-3 h-3" />
              <span>{result.duration_ms} ms</span>
            </div>
            {result.success ? (
              <div className="flex items-center space-x-1 text-emerald-400">
                <CheckCircle2 className="w-3 h-3" />
                <span>Exit 0</span>
              </div>
            ) : (
              <div className="flex items-center space-x-1 text-rose-400">
                <XCircle className="w-3 h-3" />
                <span>Exit {result.exit_code}</span>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Output Content */}
      <div className="flex-1 p-3 overflow-y-auto space-y-1 text-slate-200">
        {isRunning ? (
          <div className="text-blue-400 animate-pulse">Running script with /usr/bin/python3...</div>
        ) : !result ? (
          <div className="text-slate-500 italic">Click "Run Code" or "Run Tests" to execute Python code.</div>
        ) : (
          <>
            {result.stdout && (
              <pre className="whitespace-pre-wrap font-mono text-slate-100">{result.stdout}</pre>
            )}
            {result.stderr && (
              <pre className="whitespace-pre-wrap font-mono text-rose-400">{result.stderr}</pre>
            )}
          </>
        )}
      </div>
    </div>
  );
};
