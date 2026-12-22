import React, { useEffect, useState } from 'react';
import {
  FileText,
  Users,
  Search,
  AlertTriangle,
  Download,
  RefreshCw,
} from 'lucide-react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts';
import { apiFetch, downloadReport } from '../api.js';

const SEVERITY_BADGES = {
  Critical: 'bg-red-100 text-red-800 border-red-200',
  High: 'bg-orange-100 text-orange-800 border-orange-200',
  Medium: 'bg-amber-100 text-amber-800 border-amber-200',
  Low: 'bg-emerald-100 text-emerald-800 border-emerald-200',
};

export default function DashboardView({ user }) {
  const [overview, setOverview] = useState(null);
  const [anomalies, setAnomalies] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [exporting, setExporting] = useState('');

  const canSeeSecurity = user.role === 'admin' || user.role === 'analyst';

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const ov = await apiFetch('/api/analytics/overview');
      setOverview(ov);
      if (canSeeSecurity) {
        const an = await apiFetch('/api/analytics/anomalies');
        setAnomalies(an);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleExport = async (format) => {
    setExporting(format);
    try {
      await downloadReport(format);
    } catch (err) {
      setError(err.message);
    } finally {
      setExporting('');
    }
  };

  if (loading) {
    return <div className="py-16 text-center text-sm text-slate-500">Loading analytics dashboard...</div>;
  }

  if (error) {
    return <div className="p-4 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;
  }

  const kpis = overview?.kpis || {};
  const cards = [
    { label: 'Accessible Documents', value: kpis.total_documents ?? 0, icon: FileText, color: 'text-indigo-600 bg-indigo-50' },
    { label: 'Active Users', value: kpis.active_users ?? 0, icon: Users, color: 'text-emerald-600 bg-emerald-50' },
    { label: 'Queries & Views Today', value: kpis.queries_today ?? 0, icon: Search, color: 'text-sky-600 bg-sky-50' },
    { label: 'Flagged Anomalies', value: kpis.flagged_anomalies ?? 0, icon: AlertTriangle, color: 'text-red-600 bg-red-50' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Security &amp; Access Overview</h2>
          <p className="text-sm text-slate-500">
            Real-time content usage, RBAC enforcement, and Isolation Forest anomaly detection.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={loadData}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium bg-white border border-slate-300 rounded-lg hover:bg-slate-50"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
          {canSeeSecurity && (
            <>
              <button
                onClick={() => handleExport('csv')}
                disabled={!!exporting}
                className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium bg-white border border-slate-300 rounded-lg hover:bg-slate-50"
              >
                <Download className="w-3.5 h-3.5" /> {exporting === 'csv' ? 'Exporting...' : 'Export CSV'}
              </button>
              <button
                onClick={() => handleExport('pdf')}
                disabled={!!exporting}
                className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-semibold bg-indigo-600 text-white rounded-lg hover:bg-indigo-700"
              >
                <Download className="w-3.5 h-3.5" /> {exporting === 'pdf' ? 'Generating...' : 'Export PDF Report'}
              </button>
            </>
          )}
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {cards.map(({ label, value, icon: Icon, color }) => (
          <div key={label} className="bg-white rounded-xl border border-slate-200 p-5 flex items-center gap-4 shadow-sm">
            <div className={`p-3 rounded-xl ${color}`}>
              <Icon className="w-5 h-5" />
            </div>
            <div>
              <p className="text-xs font-medium text-slate-500">{label}</p>
              <p className="text-2xl font-bold text-slate-900 mt-0.5">{value}</p>
            </div>
          </div>
        ))}
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-800 mb-4">Document Access Trends (Last 10 Days)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={overview.access_trends || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#64748B' }} />
                <YAxis tick={{ fontSize: 11, fill: '#64748B' }} />
                <Tooltip />
                <Area type="monotone" dataKey="views" stroke="#4F46E5" fill="#E0E7FF" name="Views" />
                <Area type="monotone" dataKey="queries" stroke="#0EA5E9" fill="#E0F2FE" name="AI / Search" />
                <Area type="monotone" dataKey="denied" stroke="#DC2626" fill="#FEE2E2" name="Denied" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-800 mb-4">Documents by Category</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={overview.category_distribution || []} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11, fill: '#64748B' }} />
                <YAxis type="category" dataKey="category" width={85} tick={{ fontSize: 11, fill: '#334155' }} />
                <Tooltip />
                <Bar dataKey="count" fill="#4F46E5" radius={[0, 6, 6, 0]} name="Docs" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Suspicious Activity Table */}
      {canSeeSecurity && (
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">Suspicious Access Alerts (Isolation Forest)</h3>
              <p className="text-xs text-slate-500">
                Aggregated daily behavior scored on off-hours access, denied events, Confidential reads, and 5-min burst rate.
              </p>
            </div>
            <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-red-50 text-red-700 border border-red-200">
              {anomalies.length} flagged
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">User</th>
                  <th className="px-4 py-3">Risk Score</th>
                  <th className="px-4 py-3">Severity</th>
                  <th className="px-4 py-3">Off-Hours / Denied</th>
                  <th className="px-4 py-3">Plain-English Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {anomalies.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-8 text-center text-slate-500 text-xs">
                      No anomalous patterns detected.
                    </td>
                  </tr>
                ) : (
                  anomalies.map((alert, idx) => (
                    <tr key={`${alert.user_email}-${alert.date}-${idx}`} className="hover:bg-slate-50">
                      <td className="px-4 py-3 whitespace-nowrap text-xs font-medium text-slate-700">{alert.date}</td>
                      <td className="px-4 py-3">
                        <div className="text-xs font-semibold text-slate-800">{alert.user_email}</div>
                        <div className="text-[11px] text-slate-400 uppercase">{alert.role}</div>
                      </td>
                      <td className="px-4 py-3 font-bold text-slate-900 text-xs">{alert.risk_score}/100</td>
                      <td className="px-4 py-3">
                        <span className={`text-[11px] font-semibold px-2 py-0.5 rounded-full border ${SEVERITY_BADGES[alert.severity] || SEVERITY_BADGES.Low}`}>
                          {alert.severity}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600">
                        {alert.off_hours_count} off-hrs / {alert.denied_count} denied
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-700 max-w-md">{alert.reason}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
