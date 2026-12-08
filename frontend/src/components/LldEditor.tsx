import React, { useState } from 'react';
import Editor from '@monaco-editor/react';
import { Play, CheckSquare, FileCode2 } from 'lucide-react';
import { Terminal } from './Terminal';
import { ExecutionResult } from '../types';

interface LldEditorProps {
  initialFiles: Record<string, string>;
  onCodeChange?: (files: Record<string, string>) => void;
  onExecutionCompleted?: (result: ExecutionResult) => void;
}

export const LldEditor: React.FC<LldEditorProps> = ({
  initialFiles,
  onCodeChange,
  onExecutionCompleted
}) => {
  const [files, setFiles] = useState<Record<string, string>>(initialFiles);
  const [activeFile, setActiveFile] = useState<string>('solution.py');
  const [isRunning, setIsRunning] = useState(false);
  const [lastResult, setLastResult] = useState<ExecutionResult | null>(null);

  const fileList = Object.keys(files);

  const handleEditorChange = (value: string | undefined) => {
    const updated = { ...files, [activeFile]: value || '' };
    setFiles(updated);
    onCodeChange?.(updated);
  };

  const handleRunCode = async () => {
    setIsRunning(true);
    try {
      const resp = await fetch('/api/run-code', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ files, entry_file: 'solution.py' })
      });
      const data: ExecutionResult = await resp.json();
      setLastResult(data);
      onExecutionCompleted?.(data);
    } catch (e: any) {
      setLastResult({
        success: false,
        stdout: '',
        stderr: e.message || 'Network error running code',
        exit_code: -1,
        duration_ms: 0
      });
    } finally {
      setIsRunning(false);
    }
  };

  const handleRunTests = async () => {
    setIsRunning(true);
    try {
      const resp = await fetch('/api/run-tests', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ files, test_file: 'test_solution.py' })
      });
      const data: ExecutionResult = await resp.json();
      setLastResult(data);
      onExecutionCompleted?.(data);
    } catch (e: any) {
      setLastResult({
        success: false,
        stdout: '',
        stderr: e.message || 'Network error running tests',
        exit_code: -1,
        duration_ms: 0
      });
    } finally {
      setIsRunning(false);
    }
  };

  return (
    <div className="flex-1 h-full flex flex-col bg-slate-950 overflow-hidden">
      {/* Top File Tabs & Action Bar */}
      <div className="h-10 bg-slate-900 border-b border-slate-800 px-3 flex items-center justify-between select-none">
        {/* File Tabs */}
        <div className="flex items-center space-x-1">
          {fileList.map((filename) => (
            <button
              key={filename}
              onClick={() => setActiveFile(filename)}
              className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-t-md text-xs font-medium border-b-2 transition-all ${
                activeFile === filename
                  ? 'bg-slate-950 text-blue-400 border-blue-500'
                  : 'text-slate-400 border-transparent hover:text-slate-200 hover:bg-slate-800/50'
              }`}
            >
              <FileCode2 className="w-3.5 h-3.5" />
              <span>{filename}</span>
            </button>
          ))}
        </div>

        {/* Run Controls */}
        <div className="flex items-center space-x-2">
          <button
            onClick={handleRunCode}
            disabled={isRunning}
            className="flex items-center space-x-1.5 px-3 py-1 rounded-md text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 active:bg-emerald-700 disabled:opacity-50 text-white shadow-sm transition-colors"
          >
            <Play className="w-3.5 h-3.5 fill-current" />
            <span>Run Code</span>
          </button>

          {files['test_solution.py'] && (
            <button
              onClick={handleRunTests}
              disabled={isRunning}
              className="flex items-center space-x-1.5 px-3 py-1 rounded-md text-xs font-semibold bg-blue-600 hover:bg-blue-500 active:bg-blue-700 disabled:opacity-50 text-white shadow-sm transition-colors"
            >
              <CheckSquare className="w-3.5 h-3.5" />
              <span>Run Tests</span>
            </button>
          )}
        </div>
      </div>

      {/* Center: Monaco Editor */}
      <div className="flex-1 w-full overflow-hidden">
        <Editor
          height="100%"
          language="python"
          theme="vs-dark"
          value={files[activeFile] || ''}
          onChange={handleEditorChange}
          options={{
            fontSize: 13,
            fontFamily: 'JetBrains Mono, monospace',
            minimap: { enabled: false },
            lineNumbers: 'on',
            scrollBeyondLastLine: false,
            automaticLayout: true,
            tabSize: 4
          }}
        />
      </div>

      {/* Bottom: Console Terminal */}
      <Terminal result={lastResult} isRunning={isRunning} />
    </div>
  );
};
