import React, { useEffect, useState } from 'react';
import { api, STATUS_COLORS } from '../api';
import { Check, X } from 'lucide-react';

export default function DuplicateIntelligencePage() {
  const [matches, setMatches] = useState<any[]>([]);
  const [note, setNote] = useState('');

  const load = () => api.get('/duplicates').then(r => setMatches(r.data));
  useEffect(() => { load(); }, []);

  const resolve = async (id: number, action: 'CONFIRMED' | 'DISMISSED') => {
    await api.post(`/duplicates/${id}/resolve`, { action, reviewer_note: note });
    setNote('');
    load();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Duplicate Intelligence</h1>
        <p className="text-sm text-slate-500">Side-by-side comparison of flagged duplicate bills and similar receipt images (Policy P10)</p>
      </div>

      {matches.length === 0 ? (
        <div className="bg-white p-8 rounded-xl border border-slate-200 text-center text-slate-500">
          No duplicate matches detected yet.
        </div>
      ) : (
        <div className="space-y-4">
          {matches.map(m => (
            <div key={m.id} className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-4">
              <div className="flex items-center justify-between">
                <span className="text-sm font-semibold text-orange-700">{m.match_reason}</span>
                <span className={`px-2.5 py-0.5 rounded-full text-xs font-medium border ${STATUS_COLORS[m.status] || 'bg-slate-100'}`}>{m.status}</span>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
                <div className="p-3 bg-slate-50 rounded-lg border">
                  <div className="text-xs font-semibold text-slate-500 mb-1">Current Claim: {m.current.claim_number}</div>
                  <div>Employee: {m.current.employee_name}</div>
                  <div>Vendor: {m.current.vendor_name || 'N/A'}</div>
                  <div>Invoice: {m.current.invoice_number || 'N/A'}</div>
                  <div>Date: {m.current.expense_date || 'N/A'} • Amount: ₹{m.current.amount}</div>
                </div>
                <div className="p-3 bg-slate-50 rounded-lg border">
                  <div className="text-xs font-semibold text-slate-500 mb-1">Matched Claim: {m.matched.claim_number}</div>
                  <div>Employee: {m.matched.employee_name}</div>
                  <div>Vendor: {m.matched.vendor_name || 'N/A'}</div>
                  <div>Invoice: {m.matched.invoice_number || 'N/A'}</div>
                  <div>Date: {m.matched.expense_date || 'N/A'} • Amount: ₹{m.matched.amount}</div>
                </div>
              </div>

              {m.status === 'PENDING' && (
                <div className="flex flex-wrap items-center gap-3 pt-2">
                  <input
                    type="text"
                    placeholder="Add reviewer note..."
                    value={note}
                    onChange={e => setNote(e.target.value)}
                    className="flex-1 min-w-[200px] px-3 py-1.5 border rounded-lg text-sm"
                  />
                  <button onClick={() => resolve(m.id, 'CONFIRMED')} className="px-3 py-1.5 bg-rose-600 text-white text-xs font-medium rounded-lg hover:bg-rose-700 flex items-center gap-1">
                    <Check className="w-3.5 h-3.5" /> Confirm Duplicate
                  </button>
                  <button onClick={() => resolve(m.id, 'DISMISSED')} className="px-3 py-1.5 bg-emerald-600 text-white text-xs font-medium rounded-lg hover:bg-emerald-700 flex items-center gap-1">
                    <X className="w-3.5 h-3.5" /> Dismiss Flag
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
