import React, { useEffect, useState, useCallback } from 'react';
import { api, downloadAuthorizedFile, STATUS_COLORS } from '../api';
import { Download, Search, CheckCircle2, XCircle, Pencil, Power, History, X } from 'lucide-react';

export default function EmployeesAndReportsPage({ mode }: { mode: 'employees' | 'reports' | 'settings'; role?: string; setRole?: (r: string) => void }) {
  const [employees, setEmployees] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [msg, setMsg] = useState('');
  const [downloading, setDownloading] = useState('');

  // Filters
  const [search, setSearch] = useState('');
  const [deptFilter, setDeptFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  // Edit modal
  const [editing, setEditing] = useState<any | null>(null);
  const [saving, setSaving] = useState(false);

  // Action logs modal
  const [logsEmp, setLogsEmp] = useState<any | null>(null);
  const [logs, setLogs] = useState<any[]>([]);

  const loadEmployees = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const params: any = {};
      if (search.trim()) params.search = search.trim();
      if (deptFilter) params.department = deptFilter;
      if (statusFilter) params.status = statusFilter;
      const r = await api.get('/employees', { params });
      setEmployees(r.data);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to load employees.');
    } finally {
      setLoading(false);
    }
  }, [search, deptFilter, statusFilter]);

  useEffect(() => {
    if (mode === 'employees') loadEmployees();
  }, [mode, loadEmployees]);

  const handleReview = async (emp: any, action: 'APPROVE' | 'REJECT') => {
    if (action === 'REJECT') {
      const ok = window.confirm(`Are you sure you want to reject registration for ${emp.name} (${emp.id})?`);
      if (!ok) return;
    }
    setError('');
    setMsg('');
    try {
      await api.post(`/employees/${emp.id}/review`, { action, note: `${action === 'APPROVE' ? 'Approved' : 'Rejected'} via Admin Portal` });
      setMsg(`${emp.name} (${emp.id}) has been ${action === 'APPROVE' ? 'approved' : 'rejected'}.`);
      loadEmployees();
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to update registration status.');
    }
  };

  const handleToggleActive = async (emp: any) => {
    const isActive = emp.account_status === 'APPROVED';
    const nextStatus = isActive ? 'DEACTIVATED' : 'APPROVED';
    if (isActive) {
      const ok = window.confirm(`Are you sure you want to deactivate ${emp.name} (${emp.id})? They will no longer be able to log in.`);
      if (!ok) return;
    }
    setError('');
    setMsg('');
    try {
      await api.post(`/employees/${emp.id}/status`, { account_status: nextStatus });
      setMsg(`${emp.name} (${emp.id}) is now ${nextStatus}.`);
      loadEmployees();
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to change account status.');
    }
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    setSaving(true);
    setError('');
    setMsg('');
    try {
      await api.put(`/employees/${editing.id}`, {
        name: editing.name,
        email: editing.email,
        phone: editing.phone,
        department: editing.department,
        designation: editing.designation,
        city: editing.city,
        role: editing.role,
      });
      setMsg(`Updated ${editing.name} (${editing.id}).`);
      setEditing(null);
      loadEmployees();
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to save employee changes.');
    } finally {
      setSaving(false);
    }
  };

  const openLogs = async (emp: any) => {
    setLogsEmp(emp);
    setLogs([]);
    try {
      const res = await api.get(`/employees/${emp.id}/logs`);
      setLogs(res.data);
    } catch {
      setLogs([]);
    }
  };

  const handleDownload = async (href: string, filename: string, label: string) => {
    setError('');
    setDownloading(label);
    try {
      await downloadAuthorizedFile(href, filename);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to export report.');
    } finally {
      setDownloading('');
    }
  };

  if (mode === 'reports') {
    const reports = [
      { label: 'Monthly Claims CSV', desc: 'All claims with claimed vs. allowed INR totals', href: '/api/reports/csv?report_type=monthly', filename: 'claimnetra_monthly_report.csv' },
      { label: 'Employee-wise CSV', desc: 'Aggregated spend breakdown per employee', href: '/api/reports/csv?report_type=employee', filename: 'claimnetra_employee_report.csv' },
      { label: 'Department-wise CSV', desc: 'Department expense summary & compliance', href: '/api/reports/csv?report_type=department', filename: 'claimnetra_department_report.csv' },
      { label: 'Monthly Audit PDF', desc: 'Presentation-ready executive audit PDF', href: '/api/reports/pdf', filename: 'claimnetra_monthly_report.pdf' },
    ];
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Analytics & Reports</h1>
          <p className="text-sm text-slate-500">Export real-time CSV and PDF audit reports for Meridian Services Pvt Ltd</p>
        </div>
        {error && <div className="p-3 bg-rose-50 border border-rose-200 text-rose-700 rounded-xl text-sm">{error}</div>}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {reports.map((r, i) => (
            <button
              key={i}
              type="button"
              disabled={downloading === r.label}
              onClick={() => handleDownload(r.href, r.filename, r.label)}
              className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm hover:border-indigo-400 hover:shadow-md disabled:opacity-60 flex flex-col justify-between gap-4 transition text-left"
            >
              <div className="space-y-1">
                <div className="font-semibold text-slate-900 text-sm">
                  {downloading === r.label ? 'Exporting...' : r.label}
                </div>
                <div className="text-xs text-slate-500">{r.desc}</div>
              </div>
              <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600">
                <Download className="w-4 h-4" /> Download
              </div>
            </button>
          ))}
        </div>
      </div>
    );
  }

  const pendingCount = employees.filter(e => e.account_status === 'PENDING').length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Employee Management</h1>
          <p className="text-sm text-slate-500">Meridian Services Pvt Ltd • Approve registrations, manage roles & account status</p>
        </div>
        {pendingCount > 0 && (
          <button
            type="button"
            onClick={() => setStatusFilter('PENDING')}
            className="px-3 py-1.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-800 border border-amber-300"
          >
            {pendingCount} Pending Approval
          </button>
        )}
      </div>

      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-lg text-sm">{msg}</div>}
      {error && <div className="p-3 bg-rose-50 border border-rose-200 text-rose-700 rounded-lg text-sm">{error}</div>}

      {/* Search & Filters */}
      <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-wrap gap-3 items-center">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="Search by name, employee ID, or email..."
            className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>
        <select
          value={deptFilter}
          onChange={e => setDeptFilter(e.target.value)}
          className="px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
        >
          <option value="">All Departments</option>
          {['Sales', 'Delivery', 'Support', 'Consulting', 'Finance', 'HR', 'Engineering'].map(d => (
            <option key={d} value={d}>{d}</option>
          ))}
        </select>
        <select
          value={statusFilter}
          onChange={e => setStatusFilter(e.target.value)}
          className="px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
        >
          <option value="">All Statuses</option>
          <option value="PENDING">Pending</option>
          <option value="APPROVED">Approved</option>
          <option value="REJECTED">Rejected</option>
          <option value="DEACTIVATED">Deactivated</option>
        </select>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-slate-500 border-b">
              <tr>
                <th className="px-4 py-3">ID</th>
                <th className="px-4 py-3">Employee</th>
                <th className="px-4 py-3">Department</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr><td colSpan={6} className="px-4 py-8 text-center text-slate-400">Loading employees...</td></tr>
              ) : employees.length === 0 ? (
                <tr><td colSpan={6} className="px-4 py-8 text-center text-slate-400">No employees match the current filters.</td></tr>
              ) : (
                employees.map(e => (
                  <tr key={e.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-mono text-xs font-semibold">{e.id}</td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">{e.name}</div>
                      <div className="text-xs text-slate-500">{e.email}{e.phone ? ` • ${e.phone}` : ''}</div>
                    </td>
                    <td className="px-4 py-3">
                      <div>{e.department}</div>
                      <div className="text-xs text-slate-500">{e.designation}</div>
                    </td>
                    <td className="px-4 py-3">
                      <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${e.role === 'auditor' ? 'bg-indigo-100 text-indigo-800' : 'bg-slate-100 text-slate-700'}`}>
                        {e.role}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className={`px-2 py-0.5 rounded-full text-xs font-medium border ${STATUS_COLORS[e.account_status] || 'bg-slate-100'}`}>
                        {e.account_status}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        {e.account_status === 'PENDING' && (
                          <>
                            <button
                              type="button"
                              onClick={() => handleReview(e, 'APPROVE')}
                              className="inline-flex items-center gap-1 px-2 py-1 text-xs font-medium bg-emerald-600 text-white rounded hover:bg-emerald-700"
                            >
                              <CheckCircle2 className="w-3.5 h-3.5" /> Approve
                            </button>
                            <button
                              type="button"
                              onClick={() => handleReview(e, 'REJECT')}
                              className="inline-flex items-center gap-1 px-2 py-1 text-xs font-medium bg-rose-600 text-white rounded hover:bg-rose-700"
                            >
                              <XCircle className="w-3.5 h-3.5" /> Reject
                            </button>
                          </>
                        )}
                        <button
                          type="button"
                          onClick={() => setEditing({ ...e })}
                          className="p-1.5 rounded border border-slate-200 hover:bg-slate-100 text-slate-600"
                          title="Edit employee"
                        >
                          <Pencil className="w-3.5 h-3.5" />
                        </button>
                        {e.account_status !== 'PENDING' && (
                          <button
                            type="button"
                            onClick={() => handleToggleActive(e)}
                            className={`p-1.5 rounded border border-slate-200 hover:bg-slate-100 ${e.account_status === 'APPROVED' ? 'text-rose-600' : 'text-emerald-600'}`}
                            title={e.account_status === 'APPROVED' ? 'Deactivate' : 'Activate'}
                          >
                            <Power className="w-3.5 h-3.5" />
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => openLogs(e)}
                          className="p-1.5 rounded border border-slate-200 hover:bg-slate-100 text-indigo-600"
                          title="Action history"
                        >
                          <History className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Edit Employee Modal */}
      {editing && (
        <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
          <form onSubmit={handleSaveEdit} className="bg-white rounded-2xl shadow-xl w-full max-w-md p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-900">Edit Employee ({editing.id})</h2>
              <button type="button" onClick={() => setEditing(null)} className="p-1 rounded hover:bg-slate-100"><X className="w-5 h-5" /></button>
            </div>
            <div className="grid grid-cols-1 gap-3 text-sm">
              <input className="px-3 py-2 border rounded-lg" value={editing.name || ''} onChange={e => setEditing({ ...editing, name: e.target.value })} placeholder="Full Name" required />
              <input className="px-3 py-2 border rounded-lg" type="email" value={editing.email || ''} onChange={e => setEditing({ ...editing, email: e.target.value })} placeholder="Email" required />
              <input className="px-3 py-2 border rounded-lg" value={editing.phone || ''} onChange={e => setEditing({ ...editing, phone: e.target.value })} placeholder="Phone" />
              <input className="px-3 py-2 border rounded-lg" value={editing.department || ''} onChange={e => setEditing({ ...editing, department: e.target.value })} placeholder="Department" required />
              <input className="px-3 py-2 border rounded-lg" value={editing.designation || ''} onChange={e => setEditing({ ...editing, designation: e.target.value })} placeholder="Designation" required />
              <input className="px-3 py-2 border rounded-lg" value={editing.city || ''} onChange={e => setEditing({ ...editing, city: e.target.value })} placeholder="City" />
              <select className="px-3 py-2 border rounded-lg bg-white" value={editing.role || 'employee'} onChange={e => setEditing({ ...editing, role: e.target.value })}>
                <option value="employee">employee</option>
                <option value="auditor">auditor</option>
              </select>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setEditing(null)} className="px-4 py-2 border rounded-lg text-sm">Cancel</button>
              <button type="submit" disabled={saving} className="px-4 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50">
                {saving ? 'Saving...' : 'Save Changes'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Action Logs Modal */}
      {logsEmp && (
        <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-md p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-900">History — {logsEmp.name}</h2>
              <button type="button" onClick={() => setLogsEmp(null)} className="p-1 rounded hover:bg-slate-100"><X className="w-5 h-5" /></button>
            </div>
            <div className="max-h-72 overflow-y-auto space-y-2 text-sm">
              {logs.length === 0 ? (
                <div className="text-slate-400 text-center py-6">No recorded admin actions yet.</div>
              ) : (
                logs.map(l => (
                  <div key={l.id} className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-indigo-700 text-xs">{l.action}</span>
                      <span className="text-[11px] text-slate-400">{l.created_at}</span>
                    </div>
                    <div className="text-slate-700 mt-1">{l.details}</div>
                    <div className="text-[11px] text-slate-500 mt-0.5">By: {l.actor_name}</div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
