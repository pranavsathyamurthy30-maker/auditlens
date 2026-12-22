import React, { useEffect, useState } from 'react';
import {
  ShieldCheck,
  LayoutDashboard,
  FileText,
  Sparkles,
  ScrollText,
  LogOut,
} from 'lucide-react';
import { apiFetch, getToken, setToken } from './api.js';
import LoginView from './components/LoginView.jsx';
import DashboardView from './components/DashboardView.jsx';
import DocumentsView from './components/DocumentsView.jsx';
import AskAIView from './components/AskAIView.jsx';
import AuditLogsView from './components/AuditLogsView.jsx';

export default function App() {
  const [user, setUser] = useState(null);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [tab, setTab] = useState('dashboard');

  useEffect(() => {
    const token = getToken();
    if (!token) {
      setCheckingAuth(false);
      return;
    }
    apiFetch('/api/auth/me')
      .then((profile) => setUser(profile))
      .catch(() => setToken(null))
      .finally(() => setCheckingAuth(false));
  }, []);

  const handleLogout = () => {
    setToken(null);
    setUser(null);
    setTab('dashboard');
  };

  if (checkingAuth) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-sm text-slate-500">
        Initializing AuditLens...
      </div>
    );
  }

  if (!user) {
    return <LoginView onAuthSuccess={(u) => setUser(u)} />;
  }

  const navItems = [
    { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { id: 'documents', label: 'Documents', icon: FileText },
    { id: 'ai', label: 'Ask AI (RAG)', icon: Sparkles },
    ...(user.role === 'admin'
      ? [{ id: 'audit', label: 'Audit Logs', icon: ScrollText }]
      : []),
  ];

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <header className="bg-slate-900 text-white border-b border-slate-800 sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-6">
            <div className="flex items-center gap-2.5">
              <div className="p-1.5 bg-indigo-600 rounded-lg">
                <ShieldCheck className="w-5 h-5 text-white" />
              </div>
              <span className="font-bold tracking-tight text-base">AuditLens</span>
            </div>

            <nav className="hidden md:flex items-center gap-1">
              {navItems.map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  onClick={() => setTab(id)}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                    tab === id
                      ? 'bg-indigo-600 text-white'
                      : 'text-slate-300 hover:text-white hover:bg-slate-800'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" /> {label}
                </button>
              ))}
            </nav>
          </div>

          <div className="flex items-center gap-3">
            <div className="text-right hidden sm:block">
              <div className="text-xs font-semibold leading-tight">{user.full_name}</div>
              <div className="text-[10px] uppercase tracking-wider text-indigo-300 font-semibold">
                {user.role}
              </div>
            </div>
            <button
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-slate-800 hover:bg-slate-700 rounded-lg transition"
            >
              <LogOut className="w-3.5 h-3.5" /> Logout
            </button>
          </div>
        </div>

        {/* Mobile navigation */}
        <div className="md:hidden flex border-t border-slate-800 px-2 py-1.5 gap-1 overflow-x-auto">
          {navItems.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => setTab(id)}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium whitespace-nowrap ${
                tab === id ? 'bg-indigo-600 text-white' : 'text-slate-300'
              }`}
            >
              <Icon className="w-3.5 h-3.5" /> {label}
            </button>
          ))}
        </div>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-8">
        {tab === 'dashboard' && <DashboardView user={user} />}
        {tab === 'documents' && <DocumentsView user={user} />}
        {tab === 'ai' && <AskAIView user={user} />}
        {tab === 'audit' && user.role === 'admin' && <AuditLogsView />}
      </main>
    </div>
  );
}
