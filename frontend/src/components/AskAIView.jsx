import React, { useState } from 'react';
import { Sparkles, Send, BookOpen } from 'lucide-react';
import { apiFetch } from '../api.js';

const SUGGESTED = [
  'What is our Q4 2026 projected revenue and EBITDA margin?',
  'How long are audit logs retained under the InfoSec policy?',
  'What benefits and PTO do new employees receive?',
  'How should SRE handle API latency spikes?',
];

export default function AskAIView({ user }) {
  const [question, setQuestion] = useState('');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleAsk = async (q) => {
    const prompt = (q ?? question).trim();
    if (!prompt) return;
    setQuestion(prompt);
    setLoading(true);
    setError('');
    try {
      const data = await apiFetch('/api/ai/query', {
        method: 'POST',
        body: JSON.stringify({ question: prompt, top_k: 4 }),
      });
      setResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Ask AuditLens AI (RBAC-Filtered RAG)</h2>
        <p className="text-sm text-slate-500">
          ChromaDB pre-filters chunks using your <span className="font-semibold uppercase">{user.role}</span> permissions before generating answers with citations.
        </p>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
        <form
          onSubmit={(e) => { e.preventDefault(); handleAsk(); }}
          className="flex gap-2"
        >
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a question across authorized enterprise documents..."
            className="flex-1 px-4 py-2.5 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none"
          />
          <button
            type="submit"
            disabled={loading || !question.trim()}
            className="inline-flex items-center gap-2 px-5 py-2.5 bg-indigo-600 hover:bg-indigo-700 disabled:bg-indigo-400 text-white text-sm font-semibold rounded-lg transition"
          >
            <Send className="w-4 h-4" /> {loading ? 'Searching...' : 'Ask AI'}
          </button>
        </form>

        <div className="flex flex-wrap gap-2">
          {SUGGESTED.map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => handleAsk(s)}
              className="text-xs px-3 py-1.5 rounded-full bg-slate-100 hover:bg-indigo-50 hover:text-indigo-700 text-slate-600 transition"
            >
              {s}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>
      )}

      {result && (
        <div className="space-y-4">
          <div className="bg-white rounded-xl border border-indigo-200 p-6 shadow-sm">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2 text-indigo-700 font-semibold text-sm">
                <Sparkles className="w-4 h-4" /> AI Answer
              </div>
              <span className="text-[11px] font-medium px-2 py-0.5 rounded-full bg-slate-100 text-slate-600">
                Mode: {result.mode === 'openai' ? 'OpenAI LLM' : 'Local Extractive Fallback'}
              </span>
            </div>
            <p className="text-sm text-slate-800 whitespace-pre-line leading-relaxed">
              {result.answer}
            </p>
          </div>

          <div className="space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
              <BookOpen className="w-3.5 h-3.5" /> Cited Source Chunks ({result.citations.length})
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {result.citations.map((c, idx) => (
                <div key={`${c.document_id}-${c.chunk_index}-${idx}`} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
                  <div className="flex items-center justify-between gap-2 mb-1.5">
                    <span className="text-xs font-bold text-slate-900 truncate">{c.title}</span>
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 shrink-0">
                      Score {c.score}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-500 mb-2">
                    {c.category} · {c.sensitivity} · Chunk #{c.chunk_index}
                  </div>
                  <p className="text-xs text-slate-600 leading-relaxed line-clamp-4">{c.excerpt}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
