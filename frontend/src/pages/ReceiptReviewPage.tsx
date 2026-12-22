import React, { useEffect, useState } from 'react';
import { api, STATUS_COLORS, downloadAuthorizedFile } from '../api';
import { ZoomIn, ZoomOut, RotateCw, Download, RefreshCw, Play, Save, Languages } from 'lucide-react';

export default function ReceiptReviewPage({ claimId }: { claimId: number | null }) {
  const [claims, setClaims] = useState<any[]>([]);
  const [selectedClaimId, setSelectedClaimId] = useState<number | null>(claimId);
  const [detail, setDetail] = useState<any>(null);
  const [zoom, setZoom] = useState(1);
  const [rotation, setRotation] = useState(0);
  const [editingItem, setEditingItem] = useState<any>(null);
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');
  const [extracting, setExtracting] = useState(false);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  useEffect(() => {
    api.get('/claims').then(r => {
      setClaims(r.data);
      if (!selectedClaimId && r.data.length > 0) setSelectedClaimId(r.data[0].id);
    });
  }, []);

  const loadDetail = (id: number) => {
    api.get(`/claims/${id}`).then(r => {
      setDetail(r.data);
      if (r.data.line_items?.length > 0) setEditingItem({ ...r.data.line_items[0] });
    });
  };

  useEffect(() => {
    if (selectedClaimId) loadDetail(selectedClaimId);
  }, [selectedClaimId]);

  const handleSaveItem = async () => {
    if (!editingItem) return;
    await api.put(`/line-items/${editingItem.id}`, editingItem);
    setMsg('Saved corrections.');
    if (selectedClaimId) loadDetail(selectedClaimId);
  };

  const handleRunAudit = async () => {
    if (!selectedClaimId) return;
    await api.post(`/claims/${selectedClaimId}/audit`);
    setMsg('Audit completed.');
    loadDetail(selectedClaimId);
  };

  const handleReExtract = async (receiptId: number) => {
    setExtracting(true);
    setError('');
    setMsg('');
    try {
      const res = await api.post(`/receipts/${receiptId}/re-extract`);
      if (res.data.extraction_method === 'FALLBACK') {
        setError('AI extraction fell back to manual entry. Please verify or enter fields manually.');
      } else {
        setMsg('AI re-extraction completed and fields updated.');
      }
      if (selectedClaimId) loadDetail(selectedClaimId);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Re-extraction failed.');
    } finally {
      setExtracting(false);
    }
  };

  const receipt = detail?.receipts?.[0];

  useEffect(() => {
    let activeUrl: string | null = null;
    if (!receipt) {
      setPreviewUrl(null);
      return;
    }
    const cleanUrl = receipt.url.startsWith('/api') ? receipt.url.slice(4) : receipt.url;
    api.get(cleanUrl, { responseType: 'blob' })
      .then(res => {
        activeUrl = URL.createObjectURL(res.data);
        setPreviewUrl(activeUrl);
      })
      .catch(() => setPreviewUrl(null));
    return () => {
      if (activeUrl) URL.revokeObjectURL(activeUrl);
    };
  }, [receipt?.id]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">AI Receipt Audit & Review</h1>
          <p className="text-sm text-slate-500">Split-screen verification: Original receipt vs extracted fields & policy audit</p>
        </div>
        <select
          value={selectedClaimId || ''}
          onChange={e => setSelectedClaimId(Number(e.target.value))}
          className="px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
        >
          {claims.map(c => (
            <option key={c.id} value={c.id}>{c.claim_number} — {c.employee_name} (₹{c.total_claimed})</option>
          ))}
        </select>
      </div>

      {msg && <div className="p-2.5 bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm rounded-lg">{msg}</div>}
      {error && <div className="p-2.5 bg-rose-50 border border-rose-200 text-rose-800 text-sm rounded-lg">{error}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left Panel: Receipt Preview */}
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-4 flex flex-col">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <span className="text-sm font-semibold text-slate-700">Original Receipt Preview</span>
            <div className="flex items-center gap-2">
              <button onClick={() => setZoom(z => Math.min(z + 0.2, 2.5))} className="p-1.5 rounded hover:bg-slate-100"><ZoomIn className="w-4 h-4" /></button>
              <button onClick={() => setZoom(z => Math.max(z - 0.2, 0.5))} className="p-1.5 rounded hover:bg-slate-100"><ZoomOut className="w-4 h-4" /></button>
              <button onClick={() => setRotation(r => (r + 90) % 360)} className="p-1.5 rounded hover:bg-slate-100"><RotateCw className="w-4 h-4" /></button>
              {receipt && (
                <button
                  type="button"
                  onClick={() => downloadAuthorizedFile(receipt.url, receipt.filename)}
                  className="p-1.5 rounded hover:bg-slate-100 text-indigo-600"
                  title="Download receipt"
                >
                  <Download className="w-4 h-4" />
                </button>
              )}
            </div>
          </div>
          <div className="flex-1 min-h-[380px] bg-slate-100 rounded-lg mt-3 flex items-center justify-center overflow-auto p-4">
            {receipt ? (
              !previewUrl ? (
                <div className="text-sm text-slate-400">Loading receipt preview...</div>
              ) : receipt.file_type === 'pdf' ? (
                <iframe src={previewUrl} className="w-full h-[380px] rounded" title="Receipt PDF" />
              ) : (
                <img
                  src={previewUrl}
                  alt={receipt.filename}
                  style={{ transform: `scale(${zoom}) rotate(${rotation}deg)`, transition: 'transform 0.2s' }}
                  className="max-h-[360px] object-contain"
                />
              )
            ) : (
              <div className="text-sm text-slate-400">No receipt file uploaded for this claim.</div>
            )}
          </div>
        </div>

        {/* Right Panel: Editable Extracted Fields */}
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-800">Extracted Expense Fields</h2>
            <div className="flex gap-2">
              {receipt && (
                <button disabled={extracting} onClick={() => handleReExtract(receipt.id)} className="px-3 py-1.5 text-xs font-medium border border-slate-300 rounded-lg hover:bg-slate-50 disabled:opacity-50 flex items-center gap-1">
                  <RefreshCw className={`w-3.5 h-3.5 ${extracting ? 'animate-spin' : ''}`} /> {extracting ? 'Extracting...' : 'Re-extract'}
                </button>
              )}
              <button onClick={handleSaveItem} className="px-3 py-1.5 text-xs font-medium bg-slate-800 text-white rounded-lg hover:bg-slate-900 flex items-center gap-1">
                <Save className="w-3.5 h-3.5" /> Save
              </button>
              <button onClick={handleRunAudit} className="px-3 py-1.5 text-xs font-medium bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 flex items-center gap-1">
                <Play className="w-3.5 h-3.5" /> Run Audit
              </button>
            </div>
          </div>

          {editingItem ? (
            <div className="grid grid-cols-2 gap-3 text-sm">
              <div>
                <label className="block text-xs text-slate-500 mb-1">Vendor Name</label>
                <input className="w-full px-2.5 py-1.5 border rounded-lg" value={editingItem.vendor_name || ''} onChange={e => setEditingItem({ ...editingItem, vendor_name: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs text-slate-500 mb-1">Invoice Number</label>
                <input className="w-full px-2.5 py-1.5 border rounded-lg" value={editingItem.invoice_number || ''} onChange={e => setEditingItem({ ...editingItem, invoice_number: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs text-slate-500 mb-1">Expense Date</label>
                <input type="date" className="w-full px-2.5 py-1.5 border rounded-lg" value={editingItem.expense_date || ''} onChange={e => setEditingItem({ ...editingItem, expense_date: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs text-slate-500 mb-1">Category</label>
                <select className="w-full px-2.5 py-1.5 border rounded-lg" value={editingItem.category || 'Other'} onChange={e => setEditingItem({ ...editingItem, category: e.target.value })}>
                  {['Hotel', 'Meals', 'Client Meals', 'Local Travel', 'Intercity Travel', 'Laundry', 'Alcohol', 'Tobacco', 'Minibar', 'Entertainment', 'Fines', 'Personal', 'Other'].map(c => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs text-slate-500 mb-1">Total Amount (INR)</label>
                <input type="number" className="w-full px-2.5 py-1.5 border rounded-lg" value={editingItem.total_amount ?? ''} onChange={e => setEditingItem({ ...editingItem, total_amount: Number(e.target.value) })} />
              </div>
              <div>
                <label className="block text-xs text-slate-500 mb-1">GST Amount (INR)</label>
                <input type="number" className="w-full px-2.5 py-1.5 border rounded-lg" value={editingItem.gst_amount ?? ''} onChange={e => setEditingItem({ ...editingItem, gst_amount: Number(e.target.value) })} />
              </div>
              <div>
                <label className="block text-xs text-slate-500 mb-1">City</label>
                <input className="w-full px-2.5 py-1.5 border rounded-lg" value={editingItem.city || ''} onChange={e => setEditingItem({ ...editingItem, city: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs text-slate-500 mb-1">Company GSTIN on Bill</label>
                <input className="w-full px-2.5 py-1.5 border rounded-lg" value={editingItem.company_gstin_on_bill || ''} onChange={e => setEditingItem({ ...editingItem, company_gstin_on_bill: e.target.value })} />
              </div>
            </div>
          ) : (
            <div className="text-sm text-slate-400">No line items found.</div>
          )}

          {detail?.audit_results?.length > 0 && (
            <div className="pt-3 border-t border-slate-100 space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">Latest Audit Findings</h3>
              {detail.audit_results.map((ar: any) => (
                <div key={ar.id} className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-sm space-y-1">
                  <div className="flex items-center justify-between">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-semibold border ${STATUS_COLORS[ar.primary_status]}`}>{ar.primary_status}</span>
                    <span className="text-xs font-medium text-slate-500">Policy {ar.policy_id}</span>
                  </div>
                  <p className="text-slate-700">{ar.explanation}</p>
                  <div className="text-xs text-slate-500">
                    Claimed: ₹{ar.claimed_amount} • Allowed: {ar.allowed_amount !== null ? `₹${ar.allowed_amount}` : 'N/A'}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Automatic Language Detection & Side-by-Side English Translation */}
      {receipt && (
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <Languages className="w-5 h-5 text-indigo-600" />
              <h2 className="text-base font-semibold text-slate-800">Language Detection & English Translation</h2>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="px-2.5 py-1 rounded-full bg-indigo-50 text-indigo-700 border border-indigo-200 font-semibold">
                Detected: {receipt.detected_language || 'Unknown'}
              </span>
              <span className={`px-2.5 py-1 rounded-full font-semibold border ${
                receipt.language_status === 'TRANSLATION_COMPLETED' || receipt.language_status === 'LANGUAGE_DETECTED'
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                  : receipt.language_status === 'MANUAL_VERIFICATION_REQUIRED'
                  ? 'bg-amber-50 text-amber-800 border-amber-200'
                  : 'bg-rose-50 text-rose-700 border-rose-200'
              }`}>
                {(receipt.language_status || 'PENDING').replace(/_/g, ' ')}
              </span>
            </div>
          </div>

          {extracting ? (
            <div className="p-6 text-center text-sm text-indigo-600">Detecting language, extracting text, and translating to English...</div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
              <div className="space-y-1.5">
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">Original Extracted Text</div>
                <pre className="p-3 rounded-lg bg-slate-50 border border-slate-200 whitespace-pre-wrap font-sans text-xs text-slate-800 min-h-[120px] max-h-64 overflow-auto">
                  {receipt.original_text || 'No text extracted yet. Click "Re-extract" to process with AI.'}
                </pre>
              </div>
              <div className="space-y-1.5">
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">English Translated Text</div>
                <pre className="p-3 rounded-lg bg-slate-50 border border-slate-200 whitespace-pre-wrap font-sans text-xs text-slate-800 min-h-[120px] max-h-64 overflow-auto">
                  {receipt.translated_text || 'Translation unavailable. Please verify the original receipt manually.'}
                </pre>
              </div>
            </div>
          )}
          <p className="text-[11px] text-slate-500">
            Financial figures, currencies, quantities, tax amounts, and dates are preserved verbatim from the original receipt. Translation never replaces the original receipt evidence.
          </p>
        </div>
      )}
    </div>
  );
}
