import React, { useState, useEffect } from 'react';
import { Send, Sparkles, Server, Terminal, ShieldAlert, Cpu, AlertCircle } from 'lucide-react';
import DatabaseSelector from './components/DatabaseSelector';
import ChatWindow from './components/ChatWindow';
import ConfirmationPrompt from './components/ConfirmationPrompt';

const API_BASE = import.meta.env.DEV ? 'http://localhost:8000' : '';

export default function App() {
  const [databases, setDatabases] = useState([]);
  const [selectedDb, setSelectedDb] = useState(null);
  const [messages, setMessages] = useState([]);
  const [inputText, setInputText] = useState('');
  const [loading, setLoading] = useState(false);
  const [dbLoading, setDbLoading] = useState(false);
  const [pendingAction, setPendingAction] = useState(null);
  const [sessionLogs, setSessionLogs] = useState([]);
  const [error, setError] = useState(null);

  // Helper to add session logs
  const addSessionLog = (action, status, details) => {
    const timestamp = new Date().toLocaleTimeString();
    setSessionLogs(prev => [{ timestamp, action, status, details }, ...prev]);
  };

  // Fetch Databases on mount
  const fetchDatabases = async () => {
    setDbLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/databases`);
      if (!res.ok) throw new Error(await res.text() || 'Failed to fetch databases');
      const data = await res.json();
      setDatabases(data.databases || []);
      addSessionLog('Fetch Databases', 'SUCCESS', `${data.databases?.length || 0} databases loaded`);
      if (data.databases?.length > 0 && !selectedDb) {
        setSelectedDb(data.databases[0]);
      }
    } catch (err) {
      console.error(err);
      setError(err.message);
      addSessionLog('Fetch Databases', 'FAILED', err.message);
    } finally {
      setDbLoading(false);
    }
  };

  useEffect(() => {
    fetchDatabases();
  }, []);

  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (!inputText.trim() || loading || pendingAction) return;

    const userMsgText = inputText;
    setInputText('');
    setError(null);

    // Append user message
    const userMessage = { role: 'user', content: userMsgText };
    const updatedMessages = [...messages, userMessage];
    setMessages(updatedMessages);
    setLoading(true);
    addSessionLog('Chat Input', 'SENT', userMsgText);

    try {
      // Clean history for API consumption (remove custom rendering fields like chart)
      const cleanHistory = messages.map(m => ({
        role: m.role,
        content: m.content
      }));

      // Inject database context if selected
      let finalMessage = userMsgText;
      if (selectedDb) {
        finalMessage = `[Active Database ID: ${selectedDb.id} (${selectedDb.title})] ${userMsgText}`;
      }

      const res = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: finalMessage,
          history: cleanHistory
        })
      });

      if (!res.ok) throw new Error(await res.text() || 'Server failed to respond');
      const data = await res.json();

      if (data.pending_confirmation) {
        setPendingAction(data.confirmation_data);
        addSessionLog('Action Intercepted', 'PENDING', data.confirmation_data.tool_name);
        setMessages(prev => [...prev, {
          role: 'assistant',
          content: `I need your approval to execute: **${data.confirmation_data.tool_name}**.`
        }]);
      } else {
        setMessages(prev => [...prev, {
          role: 'assistant',
          content: data.text,
          chart: data.chart
        }]);
        addSessionLog('Chat Output', 'RECEIVED', data.text.substring(0, 50) + '...');
      }
    } catch (err) {
      console.error(err);
      setError(err.message);
      addSessionLog('Chat Request', 'FAILED', err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleConfirmAction = async () => {
    if (!pendingAction) return;
    setLoading(true);
    setError(null);
    const actionName = pendingAction.tool_name;
    addSessionLog('Execute Action', 'CONFIRMED', actionName);

    try {
      const res = await fetch(`${API_BASE}/confirm`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(pendingAction)
      });

      if (!res.ok) throw new Error(await res.text() || 'Action execution failed');
      const data = await res.json();

      setPendingAction(null);
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: data.text,
        chart: data.chart
      }]);
      addSessionLog('Action Result', 'SUCCESS', actionName);
    } catch (err) {
      console.error(err);
      setError(err.message);
      addSessionLog('Action Result', 'FAILED', err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleCancelAction = () => {
    if (!pendingAction) return;
    const actionName = pendingAction.tool_name;
    setPendingAction(null);
    setMessages(prev => [...prev, {
      role: 'assistant',
      content: `❌ Write operation **${actionName}** cancelled by user. No modifications were made in Notion.`
    }]);
    addSessionLog('Execute Action', 'CANCELLED', actionName);
  };

  const handleSuggestClick = (suggestion) => {
    setInputText(suggestion);
  };

  return (
    <div className="flex h-screen w-screen bg-[#030712] overflow-hidden text-slate-100 font-sans">
      
      {/* 1. Left Sidebar: Database List */}
      <aside className="w-80 border-r border-slate-800/80 bg-[#090d16]/95 backdrop-blur-xl flex flex-col p-5 h-full shrink-0">
        <div className="flex items-center gap-3 mb-6">
          <div className="p-2.5 rounded-2xl bg-cyan-500/10 border border-cyan-500/20 text-cyan-400 glow-cyan">
            <Sparkles className="w-5 h-5 animate-pulse" />
          </div>
          <div>
            <h1 className="font-bold text-base text-slate-100 font-sans tracking-wide leading-none">Notion AI</h1>
            <span className="text-[10px] uppercase font-bold text-cyan-400/80 tracking-wider">Agent Analyst</span>
          </div>
        </div>

        <div className="flex-1 overflow-hidden">
          <DatabaseSelector
            databases={databases}
            selectedDb={selectedDb}
            onSelectDb={setSelectedDb}
            onRefresh={fetchDatabases}
            loading={dbLoading}
          />
        </div>

        {/* Server connection indicator */}
        <div className="mt-4 pt-4 border-t border-slate-800/80 flex items-center justify-between text-xs text-slate-500">
          <div className="flex items-center gap-1.5 font-sans">
            <Server className={`w-3.5 h-3.5 ${error ? 'text-rose-500' : 'text-emerald-500'}`} />
            <span>Backend Status:</span>
          </div>
          <span className={`font-semibold ${error ? 'text-rose-500' : 'text-emerald-500'}`}>
            {error ? 'DISCONNECTED' : 'CONNECTED'}
          </span>
        </div>
      </aside>

      {/* 2. Middle Panel: Chat Window */}
      <main className="flex-1 flex flex-col h-full bg-gradient-to-b from-[#0b0f19] to-[#040813] overflow-hidden relative">
        {/* Top Header */}
        <header className="h-16 border-b border-slate-800/60 bg-[#090d16]/50 backdrop-blur-md flex items-center justify-between px-6 shrink-0 z-10">
          <div className="flex items-center gap-3">
            <div className="w-2.5 h-2.5 rounded-full bg-cyan-500 animate-ping" />
            <h2 className="text-sm font-semibold text-slate-200 font-sans">
              {selectedDb ? `Analyzing: ${selectedDb.title}` : 'Select a Database to Query'}
            </h2>
          </div>
          {selectedDb && (
            <span className="text-[10px] font-mono px-2 py-1 rounded-md bg-slate-900 border border-slate-800 text-slate-500">
              ID: {selectedDb.id.substring(0, 8)}...
            </span>
          )}
        </header>

        {/* Alert Error banner */}
        {error && (
          <div className="mx-6 mt-4 p-3.5 rounded-xl border border-rose-500/20 bg-rose-950/10 text-rose-400 text-xs flex items-start gap-2.5">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <div className="flex-1">
              <span className="font-semibold">Connection Error:</span> {error}
              <p className="mt-1 text-[10px] text-rose-500 leading-relaxed">
                Ensure the backend FastAPI server is running on <code className="px-1 py-0.5 rounded bg-slate-950 font-mono text-[9px]">http://localhost:8000</code>.
              </p>
            </div>
          </div>
        )}

        {/* Chat Feed */}
        <div className="flex-1 overflow-hidden flex flex-col">
          <ChatWindow messages={messages} loading={loading} />
        </div>

        {/* Floating Confirmation Banner */}
        {pendingAction && (
          <div className="px-6 pb-4">
            <ConfirmationPrompt
              pendingAction={pendingAction}
              onConfirm={handleConfirmAction}
              onCancel={handleCancelAction}
              loading={loading}
            />
          </div>
        )}

        {/* suggestions & input bar */}
        <div className="p-6 pt-0 bg-gradient-to-t from-[#040813] to-transparent shrink-0">
          {/* Suggestion Chips */}
          {messages.length === 0 && selectedDb && (
            <div className="flex flex-wrap gap-2 mb-4 justify-center">
              {selectedDb.title.toLowerCase() === 'sales' ? (
                <>
                  <button
                    onClick={() => handleSuggestClick("What's my total revenue this month?")}
                    className="text-xs px-3 py-1.5 rounded-xl bg-slate-900/60 border border-slate-800/80 hover:border-cyan-500/30 hover:bg-slate-800/40 text-slate-400 hover:text-cyan-400 transition-all font-sans"
                  >
                    📈 Monthly Revenue
                  </button>
                  <button
                    onClick={() => handleSuggestClick("Show me units sold per product as a bar chart")}
                    className="text-xs px-3 py-1.5 rounded-xl bg-slate-900/60 border border-slate-800/80 hover:border-cyan-500/30 hover:bg-slate-800/40 text-slate-400 hover:text-cyan-400 transition-all font-sans"
                  >
                    📊 Units Sold Chart
                  </button>
                  <button
                    onClick={() => handleSuggestClick("Add a new sale: Product 'Monitor', Revenue 450, Month 'May', Units Sold 1")}
                    className="text-xs px-3 py-1.5 rounded-xl bg-slate-900/60 border border-slate-800/80 hover:border-cyan-500/30 hover:bg-slate-800/40 text-slate-400 hover:text-cyan-400 transition-all font-sans"
                  >
                    ➕ Log Sale (Write)
                  </button>
                </>
              ) : (
                <>
                  <button
                    onClick={() => handleSuggestClick("Which tasks are overdue?")}
                    className="text-xs px-3 py-1.5 rounded-xl bg-slate-900/60 border border-slate-800/80 hover:border-cyan-500/30 hover:bg-slate-800/40 text-slate-400 hover:text-cyan-400 transition-all font-sans"
                  >
                    ⚠️ Overdue Tasks
                  </button>
                  <button
                    onClick={() => handleSuggestClick("Delete all tasks marked Rejected")}
                    className="text-xs px-3 py-1.5 rounded-xl bg-slate-900/60 border border-slate-800/80 hover:border-cyan-500/30 hover:bg-slate-800/40 text-slate-400 hover:text-cyan-400 transition-all font-sans"
                  >
                    🗑️ Purge Rejected (Delete)
                  </button>
                </>
              )}
            </div>
          )}

          {/* Form Input */}
          <form onSubmit={handleSendMessage} className="relative flex items-center max-w-3xl mx-auto">
            <input
              type="text"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              disabled={loading || pendingAction !== null}
              placeholder={
                pendingAction
                  ? "Action pending confirmation... Click Confirm/Cancel above"
                  : selectedDb
                  ? `Message Notion Agent regarding database '${selectedDb.title}'...`
                  : "Please select a Notion database from the sidebar..."
              }
              className="w-full pl-5 pr-14 py-4 rounded-2xl border border-slate-800/80 bg-slate-950/60 text-slate-100 placeholder-slate-500 focus:outline-none focus:border-cyan-500/50 focus:ring-1 focus:ring-cyan-500/20 disabled:opacity-50 text-sm font-sans tracking-wide transition-all shadow-xl"
            />
            <button
              type="submit"
              disabled={!inputText.trim() || loading || pendingAction !== null}
              className="absolute right-2 px-3 py-2 rounded-xl bg-cyan-500 hover:bg-cyan-400 disabled:bg-slate-800 text-slate-950 disabled:text-slate-600 disabled:opacity-40 transition-all active:scale-95 glow-btn"
            >
              <Send className="w-4 h-4" />
            </button>
          </form>
        </div>
      </main>

      {/* 3. Right Sidebar: Live Operations Console */}
      <aside className="w-80 border-l border-slate-800/80 bg-[#090d16]/95 backdrop-blur-xl flex flex-col p-5 h-full shrink-0">
        <div className="flex items-center gap-2 mb-4 border-b border-slate-800 pb-4">
          <Terminal className="w-5 h-5 text-cyan-400" />
          <h2 className="text-lg font-semibold text-slate-100 font-sans">Session Logs</h2>
        </div>

        {/* Mock/Live stats widgets */}
        <div className="grid grid-cols-2 gap-3.5 mb-5 shrink-0">
          <div className="p-3.5 rounded-xl border border-slate-800 bg-slate-950/40 flex flex-col gap-1">
            <div className="flex items-center justify-between text-[9px] font-bold text-slate-500 uppercase tracking-wider font-sans">
              <span>Token Audit</span>
              <Cpu className="w-3 h-3 text-cyan-500/60" />
            </div>
            <span className="text-sm font-bold font-mono text-emerald-400">ACTIVE</span>
            <span className="text-[9px] text-slate-500 font-sans">Notion integration ready</span>
          </div>
          <div className="p-3.5 rounded-xl border border-slate-800 bg-slate-950/40 flex flex-col gap-1">
            <span className="text-[9px] font-bold text-slate-500 uppercase tracking-wider font-sans">MCP Engine</span>
            <span className="text-sm font-bold font-mono text-cyan-400">STDIO TRP</span>
            <span className="text-[9px] text-slate-500 font-sans">8 Notion tools loaded</span>
          </div>
        </div>

        {/* Session Log items */}
        <div className="flex-1 overflow-hidden flex flex-col">
          <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-2.5 block font-sans">
            System Events (Latest First):
          </span>
          <div className="flex-1 overflow-y-auto space-y-3.5 pr-1">
            {sessionLogs.length === 0 ? (
              <div className="text-center py-10 text-slate-600 font-mono text-xs">
                &gt; Listening for events...
              </div>
            ) : (
              sessionLogs.map((log, idx) => (
                <div key={idx} className="font-mono text-[11px] leading-relaxed border-b border-slate-900 pb-2.5 last:border-0">
                  <div className="flex items-center justify-between gap-1 text-[10px]">
                    <span className="text-slate-500">[{log.timestamp}]</span>
                    <span className={`font-semibold ${
                      log.status === 'SUCCESS' || log.status === 'CONFIRMED'
                        ? 'text-emerald-400'
                        : log.status === 'PENDING'
                        ? 'text-amber-400'
                        : 'text-rose-400'
                    }`}>
                      {log.status}
                    </span>
                  </div>
                  <div className="text-slate-300 mt-0.5 font-sans font-semibold text-xs">
                    {log.action}
                  </div>
                  <div className="text-slate-500 text-[10px] truncate max-w-full font-sans" title={log.details}>
                    {log.details}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </aside>

    </div>
  );
}
