import React, { useEffect, useState, useCallback } from 'react';
import { api, AuthUser, downloadAuthorizedFile } from '../api';
import { Activity, AlertTriangle, ShieldAlert, Search, RefreshCw, Download, X } from 'lucide-react';
import { PageHeader } from '../components/ui';

const ACTION_TYPES = [
  'REGISTER',
  'LOGIN',
  'LOGOUT',
  'CLAIM_SUBMITTED',
  'LINE_ITEM_ADDED',
  'BILL_UPLOADED',
  'CLAIM_MODIFIED',
  'CLAIM_APPROVED',
  'CLAIM_REJECTED',
  'CLAIM_REQUESTED_INFO',
  'DUPLICATE_RESOLVED',
  'UNAUTHORIZED_MODIFICATION',
  'ADMIN_POLICY_CREATED',
];

const STATUS_BADGE: Record<string, string> = {
  SUCCESS: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  FLAGGED: 'bg-amber-50 text-amber-800 border-amber-200',
  DENIED: 'bg-rose-50 text-rose-700 border-rose-200',
};

export default function ActivityLogPage({
  user,
  onInspectClaim,
}: {
  user: AuthUser;
  onInspectClaim?: (claimId: number) => void;
}) {
  const isAuditor = user.role === 'auditor';
  const [logs, setLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Filters
  const [employeeId, setEmployeeId] = useState('');
  const [claimId, setClaimId] = useState('');
  const [actionType, setActionType] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  // Claim change history drawer/modal
  const [historyData, setHistoryData] = useState<any | null>(null);
  const [historyLoading, setHistoryLoading] = useState(false);

  const loadLogs = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const params: any = {};
      if (isAuditor && employeeId.trim()) params.employee_id = employeeId.trim();
      if (claimId.trim()) params.claim_id = Number(claimId.trim());
      if (actionType) params.action_type = actionType;
      if (dateFrom) params.date_from = dateFrom;
      if (dateTo) params.date_to = dateTo;
      const res = await api.get('/activity-logs', { params });
      setLogs(res.data);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to load activity logs.');
    } finally {
      setLoading(false);
    }
  }, [isAuditor, employeeId, claimId, actionType, dateFrom, dateTo]);

  useEffect(() => {
    loadLogs();
  }, [loadLogs]);

  const openClaimHistory = async (cid: number) => {
    setHistoryLoading(true);
    setHistoryData(null);
    try {
      const res = await api.get(`/claims/${cid}/history`);
      setHistoryData(res.data);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to load claim change history.');
    } finally {
      setHistoryLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title={isAuditor ? 'Activity Log & Change Tracking' : 'My Activity History'}
        subtitle={
          isAuditor
            ? 'Append-only company-wide audit trail with claim modifications and amount mismatch alerts.'
            : 'Personal append-only history of your logins, claims, receipts, and modifications.'
        }
        action={
          <button
            type="button"
            onClick={loadLogs}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl border border-slate-300 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50 transition"
          >
            <RefreshCw className="w-4 h-4" /> Refresh
          </button>
        }
      />

      {error && (
        <div className="p-3 bg-rose-50 border border-rose-200 text-rose-700 rounded-xl text-sm">
          {error}
        </div>
      )}

      {/* Filters */}
      <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        {isAuditor && (
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={employeeId}
              onChange={e => setEmployeeId(e.target.value)}
              placeholder="Employee ID (e.g., E001)"
              className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-lg text-sm uppercase outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>
        )}
        <input
          type="number"
          value={claimId}
          onChange={e => setClaimId(e.target.value)}
          placeholder="Claim ID"
          className="px-3 py-2 border border-slate-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-indigo-500"
        />
        <select
          value={actionType}
          onChange={e => setActionType(e.target.value)}
          className="px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white outline-none focus:ring-2 focus:ring-indigo-500"
        >
          <option value="">All Actions</option>
          {ACTION_TYPES.map(a => (
            <option key={a} value={a}>{a.replace(/_/g, ' ')}</option>
          ))}
        </select>
        <input
          type="date"
          value={dateFrom}
          onChange={e => setDateFrom(e.target.value)}
          className="px-3 py-2 border border-slate-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-indigo-500"
          aria-label="Date from"
        />
        <input
          type="date"
          value={dateTo}
          onChange={e => setDateTo(e.target.value)}
          className="px-3 py-2 border border-slate-300 rounded-lg text-sm outline-none focus:ring-2 focus:ring-indigo-500"
          aria-label="Date to"
        />
      </div>

      {/* Activity Table */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Timestamp (UTC)</th>
                <th className="px-4 py-3">User</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Description</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Claim History</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr><td colSpan={6} className="px-4 py-10 text-center text-slate-400">Loading activity logs...</td></tr>
              ) : logs.length === 0 ? (
                <tr><td colSpan={6} className="px-4 py-10 text-center text-slate-400">No activity records match the current filters.</td></tr>
              ) : (
                logs.map(log => (
                  <tr key={log.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 text-xs font-mono text-slate-500 whitespace-nowrap">
                      {log.created_at?.replace('T', ' ').slice(0, 19)}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <div className="font-medium text-slate-900">{log.user_name || log.user_id || 'System'}</div>
                      <div className="text-[11px] text-slate-500">{log.user_id || ''} {log.user_role ? `• ${log.user_role}` : ''}</div>
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-700">
                        {log.status === 'FLAGGED' ? (
                          <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
                        ) : log.status === 'DENIED' ? (
                          <ShieldAlert className="w-3.5 h-3.5 text-rose-600" />
                        ) : (
                          <Activity className="w-3.5 h-3.5 text-indigo-500" />
                        )}
                        {log.action_type.replace(/_/g, ' ')}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-slate-700 max-w-md">{log.description}</td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold border ${STATUS_BADGE[log.status] || 'bg-slate-100'}`}>
                        {log.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      {log.claim_id ? (
                        <button
                          type="button"
                          onClick={() => openClaimHistory(log.claim_id)}
                          className="text-xs font-semibold text-indigo-600 hover:underline"
                        >
                          Claim #{log.claim_id} Changes
                        </button>
                      ) : (
                        <span className="text-xs text-slate-400">—</span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Claim Change History Modal */}
      {(historyLoading || historyData) && (
        <div className="fixed inset-0 bg-slate-900/50 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-2xl p-6 space-y-5 max-h-[85vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h2 className="text-lg font-bold text-slate-900">
                  {historyData ? `Change History — ${historyData.claim_number}` : 'Loading History...'}
                </h2>
                <p className="text-xs text-slate-500">Original receipt amounts are preserved and never overwritten.</p>
              </div>
              <button
                type="button"
                onClick={() => { setHistoryData(null); setHistoryLoading(false); }}
                className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-500"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {historyLoading ? (
              <div className="p-8 text-center text-sm text-slate-400">Loading claim history...</div>
            ) : (
              <>
                <div className="space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">Amount Verification Summary</h3>
                  {historyData.items?.map((it: any) => (
                    <div
                      key={it.line_item_id}
                      className={`p-3 rounded-xl border text-sm flex flex-wrap items-center justify-between gap-3 ${
                        it.is_amount_mismatch ? 'bg-amber-50 border-amber-200' : 'bg-slate-50 border-slate-200'
                      }`}
                    >
                      <div>
                        <div className="font-semibold text-slate-900">{it.vendor_name || it.category}</div>
                        <div className="text-xs text-slate-600 mt-0.5">
                          Original Receipt: <strong>{it.original_amount !== null ? `₹${it.original_amount}` : 'N/A'}</strong>
                          {'  →  '}
                          Current Claim: <strong>{it.current_amount !== null ? `₹${it.current_amount}` : 'N/A'}</strong>
                          {it.is_amount_mismatch && (
                            <span className="ml-2 px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 font-semibold text-[11px]">
                              MISMATCH (Δ ₹{it.difference})
                            </span>
                          )}
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        {it.receipt_url && (
                          <button
                            type="button"
                            onClick={() => downloadAuthorizedFile(it.receipt_url, `claim_${historyData.claim_id}_receipt`)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-300 bg-white text-xs font-medium text-indigo-600 hover:bg-indigo-50"
                          >
                            <Download className="w-3.5 h-3.5" /> Receipt
                          </button>
                        )}
                        {onInspectClaim && (
                          <button
                            type="button"
                            onClick={() => { setHistoryData(null); onInspectClaim(historyData.claim_id); }}
                            className="px-2.5 py-1 rounded-lg bg-indigo-600 text-white text-xs font-medium hover:bg-indigo-700"
                          >
                            Inspect
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>

                <div className="space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">Field Modification Timeline</h3>
                  {historyData.changes?.length === 0 ? (
                    <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-500 text-center">
                      No field modifications recorded for this claim yet.
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {historyData.changes.map((ch: any) => (
                        <div key={ch.id} className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-1">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold text-slate-900">
                              {ch.field_name}
                              {ch.is_amount_mismatch && (
                                <span className="ml-2 px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 text-[10px]">MISMATCH</span>
                              )}
                            </span>
                            <span className="font-mono text-slate-400">{ch.created_at?.replace('T', ' ').slice(0, 19)}</span>
                          </div>
                          <div className="text-slate-700">
                            <span className="line-through text-slate-400">{ch.previous_value ?? 'empty'}</span>
                            {'  →  '}
                            <span className="font-semibold text-indigo-700">{ch.new_value ?? 'empty'}</span>
                          </div>
                          <div className="text-[11px] text-slate-500">
                            Changed by: {ch.changed_by_name} ({ch.changed_by_id} • {ch.changed_by_role})
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
