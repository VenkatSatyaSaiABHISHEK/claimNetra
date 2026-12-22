import React, { useEffect, useState } from 'react';
import { api } from '../api';
import { UploadCloud, CheckCircle2, AlertCircle, Plus, X, FileText } from 'lucide-react';
import { PageHeader, Card } from '../components/ui';

export default function NewClaimPage({
  onClaimCreated,
  currentUser,
}: {
  onClaimCreated: (claimId: number) => void;
  currentUser?: { id: string; name: string; role: 'employee' | 'auditor' };
}) {
  const isAuditor = currentUser?.role === 'auditor';
  const [employees, setEmployees] = useState<any[]>([]);
  const [references, setReferences] = useState<any[]>([]);
  const [employeeId, setEmployeeId] = useState(currentUser?.id || 'E001');
  const [referenceId, setReferenceId] = useState('TR-101');
  const [businessPurpose, setBusinessPurpose] = useState('');
  const [notes, setNotes] = useState('');
  const [files, setFiles] = useState<File[]>([]);
  const [dragging, setDragging] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [statusMsg, setStatusMsg] = useState('');

  useEffect(() => {
    if (isAuditor) {
      api.get('/employees').then(r => setEmployees(r.data)).catch(() => {});
    }
    api.get('/references').then(r => setReferences(r.data)).catch(() => {});
  }, [isAuditor]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      setStatusMsg('Creating claim...');
      const res = await api.post('/claims', {
        employee_id: employeeId,
        reference_id: referenceId || null,
        business_purpose: businessPurpose,
        employee_notes: notes,
      });
      const claimId = res.data.id;

      for (let i = 0; i < files.length; i++) {
        setStatusMsg(`Uploading & extracting receipt ${i + 1} of ${files.length}...`);
        const fd = new FormData();
        fd.append('file', files[i]);
        await api.post(`/claims/${claimId}/receipts`, fd, {
          headers: { 'Content-Type': 'multipart/form-data' },
        });
      }

      setStatusMsg('Running deterministic policy audit...');
      await api.post(`/claims/${claimId}/audit`);
      onClaimCreated(claimId);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to submit claim.');
    } finally {
      setSubmitting(false);
      setStatusMsg('');
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <PageHeader
        title="Submit New Expense Claim"
        subtitle="Upload multilingual receipts (JPG, JPEG, PNG, PDF) for automatic OCR, English translation, and policy audit."
      />

      <form onSubmit={handleSubmit} className="bg-white p-6 md:p-7 rounded-2xl border border-slate-200 shadow-sm space-y-5">
        {error && (
          <div className="p-3 bg-rose-50 border border-rose-200 text-rose-700 rounded-lg text-sm flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" /> {error}
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Employee</label>
            {isAuditor ? (
              <select
                value={employeeId}
                onChange={e => setEmployeeId(e.target.value)}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
              >
                {employees.map(emp => (
                  <option key={emp.id} value={emp.id}>{emp.id} — {emp.name} ({emp.department})</option>
                ))}
              </select>
            ) : (
              <input
                type="text"
                disabled
                value={`${currentUser?.id || employeeId} — ${currentUser?.name || 'Employee'}`}
                className="w-full px-3 py-2 border border-slate-200 bg-slate-50 text-slate-600 rounded-lg text-sm"
              />
            )}
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Trip / Project / Client Reference</label>
            <select
              value={referenceId}
              onChange={e => setReferenceId(e.target.value)}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
            >
              <option value="">-- None (Will flag P11) --</option>
              {references.map(ref => (
                <option key={ref.id} value={ref.id}>{ref.id} ({ref.ref_type}) — {ref.description} [{ref.location}]</option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Business Purpose</label>
          <input
            type="text"
            value={businessPurpose}
            onChange={e => setBusinessPurpose(e.target.value)}
            placeholder="e.g., Client workshop travel and accommodation in Hyderabad"
            className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Employee Notes (Any Language)</label>
          <textarea
            rows={2}
            value={notes}
            onChange={e => setNotes(e.target.value)}
            placeholder="Optional notes..."
            className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-2">Upload Receipts (JPG, JPEG, PNG, PDF)</label>
          <label
            onDragOver={e => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={e => {
              e.preventDefault();
              setDragging(false);
              const dropped = Array.from(e.dataTransfer.files || []).filter(f =>
                /\.(jpe?g|png|pdf)$/i.test(f.name)
              );
              if (dropped.length > 0) setFiles(prev => [...prev, ...dropped]);
            }}
            className={`flex flex-col items-center justify-center border-2 border-dashed rounded-2xl p-8 cursor-pointer transition ${
              dragging ? 'border-indigo-500 bg-indigo-50/50' : 'border-slate-300 hover:border-indigo-500 hover:bg-indigo-50/30'
            }`}
          >
            <div className="w-12 h-12 rounded-2xl bg-indigo-50 text-indigo-600 flex items-center justify-center mb-3">
              <UploadCloud className="w-6 h-6" />
            </div>
            <span className="text-sm font-semibold text-slate-800">Drag & drop receipts here, or click to browse</span>
            <span className="text-xs text-slate-500 mt-1">Supports English, Hindi, Telugu, Tamil, Kannada & 11+ languages</span>
            <input
              type="file"
              multiple
              accept=".jpg,.jpeg,.png,.pdf"
              className="hidden"
              onChange={e => setFiles(prev => [...prev, ...Array.from(e.target.files || [])])}
            />
          </label>
          {files.length > 0 && (
            <ul className="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-2 text-sm text-slate-700">
              {files.map((f, i) => (
                <li key={i} className="flex items-center justify-between gap-2 p-2.5 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="flex items-center gap-2 min-w-0">
                    {f.type.startsWith('image/') ? (
                      <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                    ) : (
                      <FileText className="w-4 h-4 text-indigo-600 shrink-0" />
                    )}
                    <div className="min-w-0">
                      <div className="text-xs font-medium truncate">{f.name}</div>
                      <div className="text-[11px] text-slate-400">{(f.size / 1024).toFixed(1)} KB</div>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setFiles(prev => prev.filter((_, idx) => idx !== i))}
                    className="p-1 rounded hover:bg-slate-200 text-slate-400 hover:text-rose-600"
                    aria-label="Remove file"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="flex items-center justify-between pt-2">
          <span className="text-sm text-indigo-600 font-medium">{statusMsg}</span>
          <button
            type="submit"
            disabled={submitting}
            className="px-5 py-2.5 bg-indigo-600 text-white text-sm font-medium rounded-lg hover:bg-indigo-700 disabled:opacity-50 flex items-center gap-2"
          >
            <Plus className="w-4 h-4" /> {submitting ? 'Processing...' : 'Submit & Audit Claim'}
          </button>
        </div>
      </form>
    </div>
  );
}
