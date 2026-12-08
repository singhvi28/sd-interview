import React, { useState } from 'react';
import {
  Scale,
  ShieldCheck,
  Cpu,
  Database,
  HardDrive,
  Zap,
  Layers,
  Globe,
  Archive,
  Smartphone,
  ChevronLeft,
  ChevronRight,
  Boxes
} from 'lucide-react';
import stencils from '../assets/system_design_stencils.json';

interface SystemDesignPaletteProps {
  onSelectStencil: (stencil: any) => void;
}

const iconMap: Record<string, React.ReactNode> = {
  Scale: <Scale className="w-4 h-4" />,
  ShieldCheck: <ShieldCheck className="w-4 h-4" />,
  Cpu: <Cpu className="w-4 h-4" />,
  Database: <Database className="w-4 h-4" />,
  HardDrive: <HardDrive className="w-4 h-4" />,
  Zap: <Zap className="w-4 h-4" />,
  Layers: <Layers className="w-4 h-4" />,
  Globe: <Globe className="w-4 h-4" />,
  Archive: <Archive className="w-4 h-4" />,
  Smartphone: <Smartphone className="w-4 h-4" />
};

export const SystemDesignPalette: React.FC<SystemDesignPaletteProps> = ({ onSelectStencil }) => {
  const [isCollapsed, setIsCollapsed] = useState(false);

  // Group stencils by category
  const categories = ['Networking', 'Compute', 'Storage', 'Messaging', 'Client'];

  return (
    <div
      className={`absolute left-3 top-3 bottom-3 z-20 flex transition-all duration-300 pointer-events-auto ${
        isCollapsed ? 'w-11' : 'w-56'
      }`}
    >
      <div className="w-full h-full bg-slate-900/95 backdrop-blur-xl border border-slate-800 rounded-2xl shadow-2xl flex flex-col overflow-hidden">
        {/* Shelf Header */}
        <div className="h-11 px-3 border-b border-slate-800/80 flex items-center justify-between select-none">
          <div className="flex items-center space-x-2 text-slate-200">
            <Boxes className="w-4 h-4 text-blue-400 shrink-0" />
            {!isCollapsed && <span className="font-semibold text-xs tracking-wide">Arch Components</span>}
          </div>
          <button
            onClick={() => setIsCollapsed(!isCollapsed)}
            className="p-1 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-slate-800 transition-colors"
            title={isCollapsed ? 'Expand Components' : 'Collapse Components'}
          >
            {isCollapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          </button>
        </div>

        {/* Shelf Stencil List */}
        {!isCollapsed ? (
          <div className="flex-1 p-2.5 overflow-y-auto space-y-3.5 select-none text-xs">
            {categories.map((cat) => {
              const catStencils = stencils.filter((s) => s.category === cat);
              if (catStencils.length === 0) return null;

              return (
                <div key={cat} className="space-y-1.5">
                  <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500 px-1">
                    {cat}
                  </div>
                  <div className="space-y-1">
                    {catStencils.map((item) => (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => onSelectStencil(item)}
                        className="w-full flex items-center space-x-2.5 px-2.5 py-1.5 rounded-xl bg-slate-800/60 hover:bg-slate-700 active:scale-[0.98] border border-slate-700/50 hover:border-slate-600 text-slate-200 text-left transition-all shadow-sm group"
                      >
                        <span
                          className="p-1.5 rounded-lg bg-slate-900/80 shrink-0 transition-transform group-hover:scale-110"
                          style={{ color: item.color }}
                        >
                          {iconMap[item.icon] || <Cpu className="w-4 h-4" />}
                        </span>
                        <div className="truncate">
                          <div className="font-medium text-xs text-slate-200">{item.name}</div>
                          <div className="text-[10px] text-slate-400 truncate opacity-80">{item.label.split('\n')[1] || ''}</div>
                        </div>
                      </button>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <div className="flex-1 py-2 flex flex-col items-center space-y-2 overflow-y-auto">
            {stencils.map((item) => (
              <button
                key={item.id}
                onClick={() => onSelectStencil(item)}
                className="p-2 rounded-xl bg-slate-800/80 hover:bg-slate-700 border border-slate-700 text-slate-200 transition-transform active:scale-95"
                title={`Add ${item.name}`}
                style={{ color: item.color }}
              >
                {iconMap[item.icon] || <Cpu className="w-4 h-4" />}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
