import React, { useEffect, useState } from 'react';
import { Upload, Eye, Trash2, X, FileText, ShieldAlert } from 'lucide-react';
import { apiFetch } from '../api.js';

const SENS_BADGE = {
  Public: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Internal: 'bg-sky-50 text-sky-700 border-sky-200',
  Confidential: 'bg-red-50 text-red-700 border-red-200',
};

export default function DocumentsView({ user }) {
  const [docs, setDocs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedDoc, setSelectedDoc] = useState(null);

  // Upload state
  const [file, setFile] = useState(null);
  const [title, setTitle] = useState('');
  const [sensitivity, setSensitivity] = useState('');
  const [uploading, setUploading] = useState(false);

  const canUpload = user.role === 'admin' || user.role === 'analyst';
  const canDelete = user.role === 'admin';

  const loadDocs = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await apiFetch('/api/documents');
      setDocs(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDocs();
  }, []);

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    setError('');
    try {
      const form = new FormData();
      form.append('file', file);
      if (title.trim()) form.append('title', title.trim());
      if (sensitivity) form.append('sensitivity', sensitivity);
      await apiFetch('/api/documents/upload', { method: 'POST', body: form });
      setFile(null);
      setTitle('');
      setSensitivity('');
      await loadDocs();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const handleView = async (docId) => {
    setError('');
    try {
      const detail = await apiFetch(`/api/documents/${docId}`);
      setSelectedDoc(detail);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDelete = async (docId) => {
    if (!window.confirm('Delete this document from database and ChromaDB?')) return;
    try {
      await apiFetch(`/api/documents/${docId}`, { method: 'DELETE' });
      await loadDocs();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Enterprise Documents</h2>
        <p className="text-sm text-slate-500">
          Filtered by your RBAC role (<span className="font-semibold uppercase">{user.role}</span>). Every view and upload is logged.
        </p>
      </div>

      {error && (
        <div className="flex items-center gap-2 p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">
          <ShieldAlert className="w-4 h-4 shrink-0" /> {error}
        </div>
      )}

      {canUpload && (
        <form onSubmit={handleUpload} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-800 mb-3 flex items-center gap-2">
            <Upload className="w-4 h-4 text-indigo-600" /> Upload &amp; Auto-Classify Document
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
            <input
              type="file"
              accept=".pdf,.txt,.md"
              required
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="text-xs border border-slate-300 rounded-lg p-2 file:mr-2 file:px-2 file:py-1 file:border-0 file:bg-indigo-50 file:text-indigo-700 file:rounded"
            />
            <input
              type="text"
              placeholder="Optional custom title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="text-xs border border-slate-300 rounded-lg px-3 py-2 outline-none focus:ring-2 focus:ring-indigo-500"
            />
            <select
              value={sensitivity}
              onChange={(e) => setSensitivity(e.target.value)}
              className="text-xs border border-slate-300 rounded-lg px-3 py-2 bg-white outline-none focus:ring-2 focus:ring-indigo-500"
            >
              <option value="">Auto-detect sensitivity</option>
              <option value="Public">Public</option>
              <option value="Internal">Internal</option>
              <option value="Confidential">Confidential</option>
            </select>
            <button
              type="submit"
              disabled={uploading || !file}
              className="bg-indigo-600 hover:bg-indigo-700 disabled:bg-indigo-400 text-white text-xs font-semibold rounded-lg px-4 py-2 transition"
            >
              {uploading ? 'Indexing...' : 'Upload & Index'}
            </button>
          </div>
        </form>
      )}

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Document</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Sensitivity</th>
                <th className="px-4 py-3">Tags</th>
                <th className="px-4 py-3">Chunks</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr><td colSpan={6} className="px-4 py-8 text-center text-xs text-slate-500">Loading documents...</td></tr>
              ) : docs.length === 0 ? (
                <tr><td colSpan={6} className="px-4 py-8 text-center text-xs text-slate-500">No accessible documents found.</td></tr>
              ) : (
                docs.map((doc) => (
                  <tr key={doc.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <FileText className="w-4 h-4 text-slate-400 shrink-0" />
                        <div>
                          <div className="text-xs font-semibold text-slate-900">{doc.title}</div>
                          <div className="text-[11px] text-slate-400">{doc.filename}</div>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs font-medium text-slate-700">{doc.category}</td>
                    <td className="px-4 py-3">
                      <span className={`text-[11px] font-semibold px-2 py-0.5 rounded-full border ${SENS_BADGE[doc.sensitivity] || SENS_BADGE.Internal}`}>
                        {doc.sensitivity}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1">
                        {doc.tags.slice(0, 3).map((tag) => (
                          <span key={tag} className="text-[10px] px-1.5 py-0.5 bg-slate-100 text-slate-600 rounded">
                            {tag}
                          </span>
                        ))}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">{doc.chunk_count}</td>
                    <td className="px-4 py-3 text-right whitespace-nowrap space-x-1">
                      <button
                        onClick={() => handleView(doc.id)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium text-indigo-700 bg-indigo-50 hover:bg-indigo-100 rounded-md"
                      >
                        <Eye className="w-3.5 h-3.5" /> View
                      </button>
                      {canDelete && (
                        <button
                          onClick={() => handleDelete(doc.id)}
                          className="inline-flex items-center gap-1 px-2 py-1 text-xs font-medium text-red-700 bg-red-50 hover:bg-red-100 rounded-md"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Document Viewer Modal */}
      {selectedDoc && (
        <div className="fixed inset-0 bg-slate-900/60 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-2xl w-full max-h-[80vh] flex flex-col shadow-2xl overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 flex items-start justify-between gap-4">
              <div>
                <h3 className="font-bold text-slate-900">{selectedDoc.title}</h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  {selectedDoc.category} · {selectedDoc.sensitivity} · {selectedDoc.chunk_count} vector chunks
                </p>
              </div>
              <button onClick={() => setSelectedDoc(null)} className="p-1 rounded-lg hover:bg-slate-100">
                <X className="w-5 h-5 text-slate-500" />
              </button>
            </div>
            <div className="p-6 overflow-y-auto space-y-4">
              <div className="p-3 bg-indigo-50/60 border border-indigo-100 rounded-lg text-xs text-indigo-900">
                <strong>AI Summary:</strong> {selectedDoc.summary}
              </div>
              <pre className="whitespace-pre-wrap font-sans text-xs leading-relaxed text-slate-700">
                {selectedDoc.content_text}
              </pre>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
