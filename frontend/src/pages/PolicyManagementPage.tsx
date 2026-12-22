import React, { useEffect, useState } from 'react';
import { api } from '../api';
import { ShieldCheck, Pencil, Check, X } from 'lucide-react';

export default function PolicyManagementPage() {
  const [policies, setPolicies] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [limitVal, setLimitVal] = useState<string>('');
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');

  const load = () => {
    setLoading(true);
    api.get('/policies')
      .then(r => setPolicies(r.data))
      .catch(err => setError(err?.response?.data?.detail || 'Failed to load policies.'))
      .finally(() => setLoading(false));
  };
  useEffect(() => { load(); }, []);

  const savePolicy = async (p: any) => {
    setError('');
    setMsg('');
    try {
      await api.put(`/policies/${p.id}`, {
        limit_value: Number(limitVal),
        change_note: `Updated ${p.title} to ${limitVal}`,
      });
      setEditingId(null);
      setMsg(`Updated ${p.policy_code} — ${p.title}.`);
      load();
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to update policy.');
    }
  };

  const toggleActive = async (p: any) => {
    setError('');
    setMsg('');
    try {
      await api.put(`/policies/${p.id}`, {
        is_active: !p.is_active,
        change_note: `${!p.is_active ? 'Enabled' : 'Disabled'} ${p.title}`,
      });
      load();
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to toggle policy status.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Policy Management</h1>
          <p className="text-sm text-slate-500">Editable Meridian Services expense rules (P1–P12) with version history</p>
        </div>
        <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-indigo-50 text-indigo-700 border border-indigo-200 text-xs font-semibold">
          <ShieldCheck className="w-4 h-4" />
          {policies.filter(p => p.is_active).length} Active Rules
        </div>
      </div>

      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-lg text-sm">{msg}</div>}
      {error && <div className="p-3 bg-rose-50 border border-rose-200 text-rose-700 rounded-lg text-sm">{error}</div>}

      {loading ? (
        <div className="p-10 text-center text-sm text-slate-500">Loading company policies...</div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {policies.map(p => (
            <div key={p.id} className="bg-white rounded-xl border border-slate-200 shadow-sm p-5 flex flex-col justify-between gap-4 hover:border-indigo-300 transition">
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="px-2.5 py-0.5 rounded-md bg-slate-900 text-white font-mono text-xs font-semibold">
                    {p.policy_code}
                  </span>
                  <div className="flex items-center gap-2">
                    <span className="text-[11px] font-mono text-slate-400">v{p.version}</span>
                    <button
                      type="button"
                      onClick={() => toggleActive(p)}
                      className={`px-2.5 py-0.5 rounded-full text-[11px] font-semibold border transition ${
                        p.is_active
                          ? 'bg-emerald-50 text-emerald-700 border-emerald-200 hover:bg-emerald-100'
                          : 'bg-slate-100 text-slate-600 border-slate-200 hover:bg-slate-200'
                      }`}
                    >
                      {p.is_active ? 'Active' : 'Disabled'}
                    </button>
                  </div>
                </div>
                <h3 className="text-sm font-semibold text-slate-900">{p.title}</h3>
                <p className="text-xs text-slate-500 leading-relaxed">{p.description}</p>
              </div>

              <div className="pt-3 border-t border-slate-100 flex items-center justify-between gap-2">
                {editingId === p.id ? (
                  <div className="flex items-center gap-2 w-full">
                    <input
                      type="number"
                      value={limitVal}
                      onChange={e => setLimitVal(e.target.value)}
                      className="flex-1 min-w-0 px-2.5 py-1.5 border border-indigo-400 rounded-lg text-sm outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                    <button
                      type="button"
                      onClick={() => savePolicy(p)}
                      className="p-1.5 rounded-lg bg-emerald-600 text-white hover:bg-emerald-700"
                      title="Save limit"
                    >
                      <Check className="w-4 h-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditingId(null)}
                      className="p-1.5 rounded-lg border border-slate-300 text-slate-600 hover:bg-slate-50"
                      title="Cancel"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  </div>
                ) : (
                  <>
                    <div className="text-sm font-bold text-slate-900">
                      {p.limit_value !== null && p.limit_value !== undefined ? `${p.limit_value} ${p.unit || ''}` : 'Rule Flag'}
                    </div>
                    <button
                      type="button"
                      onClick={() => { setEditingId(p.id); setLimitVal(String(p.limit_value ?? 0)); }}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-200 text-xs font-medium text-indigo-600 hover:bg-indigo-50 transition"
                    >
                      <Pencil className="w-3 h-3" /> Edit
                    </button>
                  </>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
