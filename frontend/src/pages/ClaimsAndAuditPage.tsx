import React, { useEffect, useState } from 'react';
import { api, STATUS_COLORS } from '../api';
import { Search } from 'lucide-react';

export default function ClaimsAndAuditPage({ onInspect }: { onInspect: (id: number) => void }) {
  const [claims, setClaims] = useState<any[]>([]);
  const [audits, setAudits] = useState<any[]>([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');

  useEffect(() => {
    api.get('/claims').then(r => setClaims(r.data));
  }, []);

  useEffect(() => {
    const params: any = {};
    if (statusFilter) params.status = statusFilter;
    if (categoryFilter) params.category = categoryFilter;
    api.get('/audit-results', { params }).then(r => setAudits(r.data));
  }, [statusFilter, categoryFilter]);

  const filteredClaims = claims.filter(c => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      (c.claim_number || '').toLowerCase().includes(q) ||
      (c.employee_name || '').toLowerCase().includes(q) ||
      (c.department || '').toLowerCase().includes(q) ||
      (c.status || '').toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Expense Claims & Audit Results</h1>
          <p className="text-sm text-slate-500">All submitted claims and deterministic policy audit outcomes</p>
        </div>
        <div className="relative w-full sm:w-72">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="Search claims, employees..."
            className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-lg text-sm bg-white outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 font-semibold text-slate-800">Submitted Claims</div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-slate-500 border-b">
              <tr>
                <th className="px-4 py-3">Claim #</th>
                <th className="px-4 py-3">Employee</th>
                <th className="px-4 py-3">Department</th>
                <th className="px-4 py-3">Ref</th>
                <th className="px-4 py-3">Claimed</th>
                <th className="px-4 py-3">Allowed</th>
                <th className="px-4 py-3">AI Risk</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredClaims.map(c => (
                <tr key={c.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-medium">{c.claim_number}</td>
                  <td className="px-4 py-3">{c.employee_name}</td>
                  <td className="px-4 py-3 text-slate-500">{c.department}</td>
                  <td className="px-4 py-3 text-slate-500">{c.reference_id || '-'}</td>
                  <td className="px-4 py-3 font-medium">₹{c.total_claimed}</td>
                  <td className="px-4 py-3 text-emerald-700 font-medium">₹{c.total_allowed}</td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-semibold border ${STATUS_COLORS[c.risk_level] || 'bg-slate-100'}`}>
                      {c.risk_level || 'LOW'} ({c.risk_score ?? 0})
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-medium border ${STATUS_COLORS[c.status] || 'bg-slate-100'}`}>{c.status}</span>
                  </td>
                  <td className="px-4 py-3">
                    <button onClick={() => onInspect(c.id)} className="text-indigo-600 hover:underline font-medium">Review</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
          <span className="font-semibold text-slate-800">Line-Item Audit Results</span>
          <div className="flex gap-2">
            <select value={statusFilter} onChange={e => setStatusFilter(e.target.value)} className="px-2.5 py-1.5 border rounded-lg text-xs">
              <option value="">All Statuses</option>
              {['WITHIN POLICY', 'OVER LIMIT', 'NEEDS INFO', 'POSSIBLE DUPLICATE', 'NOT REIMBURSABLE'].map(s => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
            <select value={categoryFilter} onChange={e => setCategoryFilter(e.target.value)} className="px-2.5 py-1.5 border rounded-lg text-xs">
              <option value="">All Categories</option>
              {['Hotel', 'Meals', 'Client Meals', 'Local Travel', 'Intercity Travel', 'Laundry', 'Alcohol'].map(c => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-slate-500 border-b">
              <tr>
                <th className="px-4 py-3">Claim #</th>
                <th className="px-4 py-3">Employee</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Claimed</th>
                <th className="px-4 py-3">Allowed</th>
                <th className="px-4 py-3">Policy</th>
                <th className="px-4 py-3">Risk</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Explanation</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {audits.map(a => (
                <tr key={a.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-medium">{a.claim_number}</td>
                  <td className="px-4 py-3">{a.employee_name}</td>
                  <td className="px-4 py-3">{a.category}</td>
                  <td className="px-4 py-3">₹{a.claimed_amount}</td>
                  <td className="px-4 py-3">{a.allowed_amount !== null ? `₹${a.allowed_amount}` : 'N/A'}</td>
                  <td className="px-4 py-3 font-mono text-xs">{a.policy_id}</td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-semibold border ${STATUS_COLORS[a.risk_level] || 'bg-slate-100'}`}>
                      {a.risk_score ?? 0}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-medium border ${STATUS_COLORS[a.primary_status]}`}>{a.primary_status}</span>
                  </td>
                  <td className="px-4 py-3 text-slate-600 max-w-xs">{a.explanation}</td>
                </tr>
              ))}
              {audits.length === 0 && (
                <tr><td colSpan={9} className="px-4 py-6 text-center text-slate-400">No audit results match the selected filters.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
