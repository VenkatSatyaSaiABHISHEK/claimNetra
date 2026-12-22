import React, { useEffect, useState } from 'react';
import { api, STATUS_COLORS } from '../api';

export default function ApprovalsPage({ role }: { role: string }) {
  const [claims, setClaims] = useState<any[]>([]);
  const [comment, setComment] = useState('');

  const load = () => api.get('/claims').then(r => setClaims(r.data));
  useEffect(() => { load(); }, []);

  const decide = async (claimId: number, action: 'APPROVED' | 'REJECTED' | 'REQUESTED_INFO') => {
    if (action === 'REJECTED' && !window.confirm('Are you sure you want to reject this claim?')) {
      return;
    }
    await api.post(`/claims/${claimId}/decision`, {
      action,
      actor_role: role,
      actor_name: role === 'Finance Head' ? 'Rahul Verghese' : 'Shalini Gupta',
      comment: comment || `${action} by ${role}`,
    });
    setComment('');
    load();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Approval Workspace</h1>
        <p className="text-sm text-slate-500">Acting as: <span className="font-semibold text-indigo-600">{role}</span> (Demo Role Switch)</p>
      </div>

      <div className="bg-white p-4 rounded-xl border border-slate-200">
        <input
          type="text"
          value={comment}
          onChange={e => setComment(e.target.value)}
          placeholder="Optional reviewer comment for next approval/rejection action..."
          className="w-full px-3 py-2 border rounded-lg text-sm"
        />
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 text-slate-500 border-b">
            <tr>
              <th className="px-4 py-3">Claim #</th>
              <th className="px-4 py-3">Employee</th>
              <th className="px-4 py-3">Purpose</th>
              <th className="px-4 py-3">Claimed</th>
              <th className="px-4 py-3">Allowed</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Decision</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {claims.map(c => (
              <tr key={c.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-medium">{c.claim_number}</td>
                <td className="px-4 py-3">{c.employee_name}</td>
                <td className="px-4 py-3 text-slate-600 max-w-xs truncate">{c.business_purpose || '-'}</td>
                <td className="px-4 py-3">₹{c.total_claimed}</td>
                <td className="px-4 py-3 text-emerald-700 font-medium">₹{c.total_allowed}</td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-0.5 rounded-full text-xs font-medium border ${STATUS_COLORS[c.status]}`}>{c.status}</span>
                </td>
                <td className="px-4 py-3 flex gap-2">
                  <button onClick={() => decide(c.id, 'APPROVED')} className="px-2.5 py-1 bg-emerald-600 text-white text-xs rounded hover:bg-emerald-700">Approve</button>
                  <button onClick={() => decide(c.id, 'REJECTED')} className="px-2.5 py-1 bg-rose-600 text-white text-xs rounded hover:bg-rose-700">Reject</button>
                  <button onClick={() => decide(c.id, 'REQUESTED_INFO')} className="px-2.5 py-1 bg-sky-600 text-white text-xs rounded hover:bg-sky-700">Request Info</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      </div>
    </div>
  );
}
