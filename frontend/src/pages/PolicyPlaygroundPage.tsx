import React, { useEffect, useState } from 'react';
import { api, STATUS_COLORS } from '../api';
import { Play } from 'lucide-react';

export default function PolicyPlaygroundPage() {
  const [policies, setPolicies] = useState<any[]>([]);
  const [claims, setClaims] = useState<any[]>([]);
  const [policyId, setPolicyId] = useState<number>(0);
  const [claimId, setClaimId] = useState<number>(0);
  const [newLimit, setNewLimit] = useState<string>('');
  const [result, setResult] = useState<any>(null);

  useEffect(() => {
    api.get('/policies').then(r => {
      setPolicies(r.data);
      if (r.data.length > 0) {
        setPolicyId(r.data[0].id);
        setNewLimit(String(r.data[0].limit_value ?? 0));
      }
    });
    api.get('/claims').then(r => {
      setClaims(r.data);
      if (r.data.length > 0) setClaimId(r.data[0].id);
    });
  }, []);

  const handleRerun = async () => {
    const res = await api.post('/playground/rerun', {
      claim_id: claimId,
      policy_id: policyId,
      new_limit_value: Number(newLimit),
    });
    setResult(res.data);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Policy Playground</h1>
        <p className="text-sm text-slate-500">Simulate policy limit changes, save a new version, and compare before vs after audit outcomes</p>
      </div>

      <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm grid grid-cols-1 md:grid-cols-4 gap-4 items-end">
        <div>
          <label className="block text-xs font-medium text-slate-500 mb-1">Select Policy</label>
          <select
            value={policyId}
            onChange={e => {
              const id = Number(e.target.value);
              setPolicyId(id);
              const p = policies.find(x => x.id === id);
              if (p) setNewLimit(String(p.limit_value ?? 0));
            }}
            className="w-full px-3 py-2 border rounded-lg text-sm"
          >
            {policies.map(p => (
              <option key={p.id} value={p.id}>{p.policy_code} — {p.title}</option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-500 mb-1">New Limit Value</label>
          <input type="number" value={newLimit} onChange={e => setNewLimit(e.target.value)} className="w-full px-3 py-2 border rounded-lg text-sm" />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-500 mb-1">Target Claim</label>
          <select value={claimId} onChange={e => setClaimId(Number(e.target.value))} className="w-full px-3 py-2 border rounded-lg text-sm">
            {claims.map(c => (
              <option key={c.id} value={c.id}>{c.claim_number} — {c.employee_name}</option>
            ))}
          </select>
        </div>

        <button onClick={handleRerun} className="px-4 py-2 bg-indigo-600 text-white text-sm font-medium rounded-lg hover:bg-indigo-700 flex items-center justify-center gap-2">
          <Play className="w-4 h-4" /> Save & Rerun Audit
        </button>
      </div>

      {result && (
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-4">
          <div className="text-sm text-slate-700">
            Updated <span className="font-semibold">{result.policy_title}</span> from <span className="font-mono">₹{result.old_limit}</span> to <span className="font-mono font-semibold text-indigo-600">₹{result.new_limit}</span> (v{result.policy_version})
          </div>
          <table className="w-full text-sm text-left border-t">
            <thead className="bg-slate-50 text-slate-500 border-b">
              <tr>
                <th className="px-4 py-2.5">Line Item</th>
                <th className="px-4 py-2.5">Claimed</th>
                <th className="px-4 py-2.5">Previous Status</th>
                <th className="px-4 py-2.5">New Status</th>
                <th className="px-4 py-2.5">Changed?</th>
                <th className="px-4 py-2.5">Explanation</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {result.comparisons.map((c: any, idx: number) => (
                <tr key={idx}>
                  <td className="px-4 py-2.5">#{c.line_item_id}</td>
                  <td className="px-4 py-2.5">₹{c.claimed_amount}</td>
                  <td className="px-4 py-2.5">
                    <span className={`px-2 py-0.5 rounded-full text-xs border ${STATUS_COLORS[c.previous_status] || 'bg-slate-100'}`}>{c.previous_status}</span>
                  </td>
                  <td className="px-4 py-2.5">
                    <span className={`px-2 py-0.5 rounded-full text-xs border ${STATUS_COLORS[c.new_status]}`}>{c.new_status}</span>
                  </td>
                  <td className="px-4 py-2.5 font-semibold">{c.changed ? 'Yes' : 'No'}</td>
                  <td className="px-4 py-2.5 text-slate-600">{c.explanation}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
