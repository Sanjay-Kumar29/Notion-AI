import React from 'react';
import { ShieldAlert, Check, X } from 'lucide-react';

export default function ConfirmationPrompt({ pendingAction, onConfirm, onCancel, loading }) {
  if (!pendingAction) return null;

  const { tool_name, arguments: args } = pendingAction;

  return (
    <div className="p-5 rounded-2xl border border-amber-500/30 bg-gradient-to-br from-amber-950/20 to-slate-900/50 glow-cyan">
      <div className="flex items-start gap-4">
        <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/20 text-amber-500">
          <ShieldAlert className="w-6 h-6 animate-pulse" />
        </div>
        <div className="flex-1">
          <h3 className="text-base font-semibold text-amber-400 flex items-center gap-1.5 font-sans">
            Destructive Action Pending Confirmation
          </h3>
          <p className="text-sm text-slate-300 mt-1 leading-relaxed">
            The AI Agent wants to execute the database write tool <code className="px-1.5 py-0.5 rounded bg-slate-950 text-amber-400 font-mono text-xs border border-slate-800">{tool_name}</code>.
          </p>

          {/* Details of args */}
          <div className="mt-3.5 p-3.5 rounded-xl bg-slate-950/60 border border-slate-800 font-mono text-xs text-slate-400 space-y-1 overflow-x-auto max-w-full">
            <span className="text-[10px] text-slate-500 uppercase tracking-wider block font-sans font-semibold mb-1">
              Parameters to execute:
            </span>
            {Object.entries(args).map(([k, v]) => (
              <div key={k} className="flex gap-2">
                <span className="text-cyan-500">{k}:</span>
                <span className="text-slate-200">{typeof v === 'object' ? JSON.stringify(v) : String(v)}</span>
              </div>
            ))}
          </div>

          <div className="flex gap-3 mt-4">
            <button
              onClick={onConfirm}
              disabled={loading}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold bg-amber-500 hover:bg-amber-400 text-slate-950 disabled:opacity-50 transition-all active:scale-95 glow-btn shadow-lg shadow-amber-500/10"
            >
              <Check className="w-4 h-4" />
              Confirm Action
            </button>
            <button
              onClick={onCancel}
              disabled={loading}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-300 disabled:opacity-50 transition-all active:scale-95 border border-slate-700"
            >
              <X className="w-4 h-4" />
              Cancel
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
