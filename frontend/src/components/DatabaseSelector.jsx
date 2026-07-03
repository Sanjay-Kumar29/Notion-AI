import React from 'react';
import { Database, RefreshCw, Copy, Check, Info } from 'lucide-react';

export default function DatabaseSelector({ databases, selectedDb, onSelectDb, onRefresh, loading }) {
  const [copiedId, setCopiedId] = React.useState(null);

  const copyToClipboard = (id, e) => {
    e.stopPropagation();
    navigator.clipboard.writeText(id);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  return (
    <div className="flex flex-col h-full text-slate-300">
      <div className="flex items-center justify-between pb-4 mb-4 border-b border-slate-800">
        <div className="flex items-center gap-2">
          <Database className="w-5 h-5 text-cyan-400" />
          <h2 className="text-lg font-semibold text-slate-100 font-sans">Notion Databases</h2>
        </div>
        <button
          onClick={onRefresh}
          disabled={loading}
          className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 disabled:opacity-50 transition-colors text-slate-400 hover:text-cyan-400"
          title="Reload databases"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
        </button>
      </div>

      {loading && databases.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-12 text-slate-500 gap-3">
          <div className="w-8 h-8 rounded-full border-2 border-slate-700 border-t-cyan-500 animate-spin" />
          <p className="text-sm">Fetching shared databases...</p>
        </div>
      ) : databases.length === 0 ? (
        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 text-center">
          <Info className="w-8 h-8 text-amber-500 mx-auto mb-2 opacity-80" />
          <p className="text-sm text-slate-400 font-medium font-sans">No databases found</p>
          <p className="text-xs text-slate-500 mt-1 leading-relaxed">
            Make sure you shared your Notion page with your Integration Token, and that you've run the setup script!
          </p>
        </div>
      ) : (
        <div className="flex-1 overflow-y-auto space-y-2 pr-1">
          {databases.map((db) => (
            <div
              key={db.id}
              onClick={() => onSelectDb(db)}
              className={`p-3.5 rounded-xl cursor-pointer transition-all flex flex-col gap-1.5 ${
                selectedDb?.id === db.id
                  ? 'bg-gradient-to-r from-cyan-950/40 to-slate-900/40 border border-cyan-500/30 shadow-md'
                  : 'bg-slate-900/30 hover:bg-slate-800/40 border border-transparent hover:border-slate-800'
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <span className="font-semibold text-slate-200 text-sm line-clamp-1">
                  {db.title}
                </span>
                <button
                  onClick={(e) => copyToClipboard(db.id, e)}
                  className="p-1 rounded bg-slate-800/50 hover:bg-slate-700/60 transition-colors text-slate-500 hover:text-cyan-400"
                  title="Copy Database ID"
                >
                  {copiedId === db.id ? (
                    <Check className="w-3.5 h-3.5 text-emerald-400" />
                  ) : (
                    <Copy className="w-3.5 h-3.5" />
                  )}
                </button>
              </div>
              <div className="flex flex-col gap-1">
                <span className="text-[10px] font-mono text-slate-500 select-all block truncate">
                  ID: {db.id}
                </span>
                <div className="flex flex-wrap gap-1 mt-1">
                  {Object.keys(db.properties || {}).slice(0, 3).map((prop) => (
                    <span
                      key={prop}
                      className="text-[9px] px-1.5 py-0.5 rounded bg-slate-800 text-slate-400 border border-slate-700"
                    >
                      {prop}
                    </span>
                  ))}
                  {Object.keys(db.properties || {}).length > 3 && (
                    <span className="text-[9px] px-1.5 py-0.5 rounded bg-slate-800 text-slate-500">
                      +{Object.keys(db.properties).length - 3} more
                    </span>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
