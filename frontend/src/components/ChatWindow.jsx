import React, { useRef, useEffect } from 'react';
import { Bot, User, Sparkles, AlertCircle } from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  AreaChart,
  Area,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend
} from 'recharts';

// Custom CSS-based Tooltip for Recharts
const CustomTooltip = ({ active, payload, label }) => {
  if (active && payload && payload.length) {
    return (
      <div className="p-3 rounded-xl border border-slate-700 bg-slate-950/90 shadow-xl backdrop-blur-md text-xs font-sans text-slate-300">
        <p className="font-semibold text-slate-100 mb-1">{label}</p>
        {payload.map((item, index) => (
          <div key={index} className="flex items-center gap-2 mt-0.5">
            <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: item.color || item.fill }} />
            <span>{item.name}:</span>
            <span className="font-mono text-cyan-400 font-semibold">
              {typeof item.value === 'number' ? item.value.toLocaleString() : item.value}
            </span>
          </div>
        ))}
      </div>
    );
  }
  return null;
};

// Simple Markdown + Table Parser Helper
function parseMarkdown(text) {
  if (!text) return '';

  const lines = text.split('\n');
  const elements = [];
  let currentList = [];
  let inTable = false;
  let tableHeaders = [];
  let tableRows = [];

  const flushList = (key) => {
    if (currentList.length > 0) {
      elements.push(
        <ul key={`ul-${key}`} className="list-disc pl-5 my-2 space-y-1 text-slate-300 text-sm">
          {currentList.map((item, idx) => (
            <li key={idx} dangerouslySetInnerHTML={{ __html: item }} />
          ))}
        </ul>
      );
      currentList = [];
    }
  };

  const flushTable = (key) => {
    if (inTable) {
      elements.push(
        <div key={`table-wrapper-${key}`} className="my-4 overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/40">
          <table className="min-w-full divide-y divide-slate-800 text-left text-xs font-sans">
            <thead className="bg-slate-900/80 text-slate-400 font-semibold uppercase tracking-wider">
              <tr>
                {tableHeaders.map((h, idx) => (
                  <th key={idx} className="px-4 py-3 border-r border-slate-800 last:border-0">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800 text-slate-300">
              {tableRows.map((row, rIdx) => (
                <tr key={rIdx} className="hover:bg-slate-800/30 transition-colors odd:bg-slate-950/20">
                  {row.map((cell, cIdx) => (
                    <td key={cIdx} className="px-4 py-2.5 border-r border-slate-800 last:border-0 font-medium">{cell}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      inTable = false;
      tableHeaders = [];
      tableRows = [];
    }
  };

  for (let i = 0; i < lines.length; i++) {
    let line = lines[i].trim();

    // Handle Markdown Tables
    if (line.startsWith('|')) {
      flushList(i);
      inTable = true;
      const cells = line.split('|').map(c => c.trim()).filter((_, idx, arr) => idx > 0 && idx < arr.length - 1);
      
      // Skip separator row (e.g. |---|---|)
      if (cells.every(c => c.startsWith('-'))) {
        continue;
      }
      
      if (tableHeaders.length === 0) {
        tableHeaders = cells;
      } else {
        tableRows.push(cells);
      }
      continue;
    } else {
      flushTable(i);
    }

    // Headers
    if (line.startsWith('### ')) {
      flushList(i);
      elements.push(<h4 key={i} className="text-sm font-bold text-cyan-400 mt-4 mb-2 uppercase tracking-wider">{line.replace('### ', '')}</h4>);
    } else if (line.startsWith('## ')) {
      flushList(i);
      elements.push(<h3 key={i} className="text-base font-semibold text-slate-100 mt-5 mb-2">{line.replace('## ', '')}</h3>);
    } else if (line.startsWith('# ')) {
      flushList(i);
      elements.push(<h2 key={i} className="text-lg font-bold text-slate-500 mt-6 mb-3">{line.replace('# ', '')}</h2>);
    } 
    // Bullet lists
    else if (line.startsWith('- ') || line.startsWith('* ')) {
      const content = line.substring(2);
      // parse bold inline
      const parsedContent = content.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
      currentList.push(parsedContent);
    } 
    // Linebreaks / codeblocks (simple rendering)
    else if (line.startsWith('```')) {
      flushList(i);
      // skip block boundary markers, let system code tag handle inline formats
    }
    // Standard text paragraph
    else if (line !== '') {
      flushList(i);
      // parse bold inline
      const parsedLine = line.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
      elements.push(
        <p key={i} className="text-sm text-slate-300 my-2 leading-relaxed" dangerouslySetInnerHTML={{ __html: parsedLine }} />
      );
    }
  }

  flushList(lines.length);
  flushTable(lines.length);

  return elements;
}

export default function ChatWindow({ messages, loading }) {
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  const COLORS = ['#06b6d4', '#8b5cf6', '#10b981', '#f59e0b', '#ec4899', '#3b82f6'];

  const renderChart = (chart) => {
    if (!chart || !chart.data || chart.data.length === 0) return null;

    const { chart_type, data, x_key, y_keys, title } = chart;

    return (
      <div className="my-5 p-5 rounded-2xl border border-slate-800 bg-slate-900/30 backdrop-blur-sm">
        <h4 className="text-sm font-semibold text-slate-200 mb-4 font-sans text-center">
          {title}
        </h4>
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            {chart_type === 'bar' ? (
              <BarChart data={data} margin={{ top: 10, right: 10, left: -10, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                <XAxis dataKey={x_key} stroke="#64748b" tickLine={false} style={{ fontSize: '10px' }} />
                <YAxis stroke="#64748b" tickLine={false} style={{ fontSize: '10px' }} />
                <Tooltip content={<CustomTooltip />} />
                <Legend iconSize={10} style={{ fontSize: '10px' }} />
                {y_keys.map((key, idx) => (
                  <Bar key={key} dataKey={key} fill={COLORS[idx % COLORS.length]} radius={[4, 4, 0, 0]} />
                ))}
              </BarChart>
            ) : chart_type === 'line' ? (
              <LineChart data={data} margin={{ top: 10, right: 10, left: -10, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                <XAxis dataKey={x_key} stroke="#64748b" tickLine={false} style={{ fontSize: '10px' }} />
                <YAxis stroke="#64748b" tickLine={false} style={{ fontSize: '10px' }} />
                <Tooltip content={<CustomTooltip />} />
                <Legend iconSize={10} style={{ fontSize: '10px' }} />
                {y_keys.map((key, idx) => (
                  <Line
                    key={key}
                    type="monotone"
                    dataKey={key}
                    stroke={COLORS[idx % COLORS.length]}
                    strokeWidth={2}
                    activeDot={{ r: 6 }}
                  />
                ))}
              </LineChart>
            ) : chart_type === 'area' ? (
              <AreaChart data={data} margin={{ top: 10, right: 10, left: -10, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                <XAxis dataKey={x_key} stroke="#64748b" tickLine={false} style={{ fontSize: '10px' }} />
                <YAxis stroke="#64748b" tickLine={false} style={{ fontSize: '10px' }} />
                <Tooltip content={<CustomTooltip />} />
                <Legend iconSize={10} style={{ fontSize: '10px' }} />
                {y_keys.map((key, idx) => (
                  <Area
                    key={key}
                    type="monotone"
                    dataKey={key}
                    stroke={COLORS[idx % COLORS.length]}
                    fill={COLORS[idx % COLORS.length]}
                    fillOpacity={0.1}
                    strokeWidth={2}
                  />
                ))}
              </AreaChart>
            ) : chart_type === 'pie' ? (
              <PieChart>
                <Pie
                  data={data}
                  cx="50%"
                  cy="50%"
                  innerRadius={60}
                  outerRadius={80}
                  paddingAngle={4}
                  dataKey={y_keys[0]}
                  nameKey={x_key}
                >
                  {data.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip content={<CustomTooltip />} />
                <Legend style={{ fontSize: '10px' }} />
              </PieChart>
            ) : null}
          </ResponsiveContainer>
        </div>
      </div>
    );
  };

  return (
    <div className="flex-1 overflow-y-auto p-6 space-y-6">
      {messages.length === 0 ? (
        <div className="h-full flex flex-col items-center justify-center text-center max-w-md mx-auto space-y-4 py-20">
          <div className="p-4 rounded-3xl bg-cyan-950/20 border border-cyan-500/20 text-cyan-400">
            <Sparkles className="w-10 h-10 animate-pulse" />
          </div>
          <div>
            <h3 className="text-xl font-bold text-slate-100 font-sans">Notion AI Analyst</h3>
            <p className="text-sm text-slate-400 mt-2 leading-relaxed">
              Ask natural language questions or give commands regarding your Notion databases.
            </p>
            <div className="mt-6 flex flex-wrap justify-center gap-2">
              <span className="text-xs px-3 py-1.5 rounded-full bg-slate-900 border border-slate-800 text-slate-400">
                "What's my total revenue this month?"
              </span>
              <span className="text-xs px-3 py-1.5 rounded-full bg-slate-900 border border-slate-800 text-slate-400">
                "Which tasks are overdue?"
              </span>
              <span className="text-xs px-3 py-1.5 rounded-full bg-slate-900 border border-slate-800 text-slate-400">
                "Show monthly sales as a chart"
              </span>
            </div>
          </div>
        </div>
      ) : (
        messages.map((msg, index) => (
          <div
            key={index}
            className={`flex gap-4 max-w-3xl ${
              msg.role === 'user' ? 'ml-auto flex-row-reverse' : 'mr-auto'
            }`}
          >
            {/* Avatar */}
            <div
              className={`w-9 h-9 rounded-xl flex items-center justify-center shrink-0 border ${
                msg.role === 'user'
                  ? 'bg-cyan-950/30 border-cyan-500/20 text-cyan-400'
                  : 'bg-slate-900 border-slate-800 text-slate-400'
              }`}
            >
              {msg.role === 'user' ? <User className="w-5 h-5" /> : <Bot className="w-5 h-5" />}
            </div>

            {/* Bubble */}
            <div
              className={`p-4.5 rounded-2xl border flex flex-col gap-2 max-w-[85%] ${
                msg.role === 'user'
                  ? 'bg-slate-900/60 border-slate-800 text-slate-200 rounded-tr-none'
                  : 'glass-panel text-slate-300 rounded-tl-none glow-cyan'
              }`}
            >
              <div className="prose prose-invert max-w-none">
                {parseMarkdown(msg.content)}
              </div>

              {/* Render chart if available */}
              {msg.chart && renderChart(msg.chart)}
            </div>
          </div>
        ))
      )}

      {loading && (
        <div className="flex gap-4 max-w-lg mr-auto">
          <div className="w-9 h-9 rounded-xl flex items-center justify-center shrink-0 bg-slate-900 border border-slate-800 text-cyan-400">
            <Bot className="w-5 h-5 animate-bounce" />
          </div>
          <div className="p-4 rounded-2xl glass-panel text-slate-400 rounded-tl-none flex items-center gap-3">
            <div className="flex gap-1">
              <span className="w-2 h-2 rounded-full bg-cyan-500 animate-bounce [animation-delay:-0.3s]" />
              <span className="w-2 h-2 rounded-full bg-cyan-500 animate-bounce [animation-delay:-0.15s]" />
              <span className="w-2 h-2 rounded-full bg-cyan-500 animate-bounce" />
            </div>
            <span className="text-xs font-sans tracking-wide font-medium">AI is analyzing database and plotting results...</span>
          </div>
        </div>
      )}

      <div ref={bottomRef} />
    </div>
  );
}
