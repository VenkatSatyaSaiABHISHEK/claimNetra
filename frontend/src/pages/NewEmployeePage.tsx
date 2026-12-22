import React, { useState } from 'react';
import { UserPlus, CheckCircle2, AlertCircle } from 'lucide-react';
import { api } from '../api';

export default function NewEmployeePage({ onCreated }: { onCreated: () => void }) {
  const [form, setForm] = useState({
    full_name: '',
    employee_id: '',
    email: '',
    phone: '',
    department: 'Sales',
    designation: 'Consultant',
    city: 'Hyderabad',
    role: 'employee',
    password: '',
    confirm_password: '',
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState<string>('');

  const handleChange = (field: string, value: string) => {
    setForm(prev => ({ ...prev, [field]: value }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    if (form.password.length < 6) {
      setError('Password must be at least 6 characters long.');
      return;
    }
    if (form.password !== form.confirm_password) {
      setError('Password and Confirm Password do not match.');
      return;
    }
    setLoading(true);
    try {
      const res = await api.post('/employees', form);
      setSuccess(res.data.message);
      setForm({
        full_name: '',
        employee_id: '',
        email: '',
        phone: '',
        department: 'Sales',
        designation: 'Consultant',
        city: 'Hyderabad',
        role: 'employee',
        password: '',
        confirm_password: '',
      });
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to register employee.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Register New Employee</h1>
        <p className="text-sm text-slate-500">Admin registration • New accounts start as PENDING and follow the existing approval workflow.</p>
      </div>

      <form onSubmit={handleSubmit} className="bg-white p-6 rounded-xl border border-slate-200 shadow-sm space-y-4">
        {error && (
          <div className="p-3 bg-rose-50 border border-rose-200 text-rose-700 rounded-lg text-sm flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
        {success && (
          <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-lg text-sm flex items-center justify-between gap-3">
            <span className="flex items-center gap-2"><CheckCircle2 className="w-4 h-4 shrink-0" /> {success}</span>
            <button type="button" onClick={onCreated} className="text-xs font-semibold underline shrink-0">
              Go to Employee Management
            </button>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Full Name *</label>
            <input type="text" required value={form.full_name} onChange={e => handleChange('full_name', e.target.value)} placeholder="e.g., Arjun Rao" className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none" />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Employee ID *</label>
            <input type="text" required value={form.employee_id} onChange={e => handleChange('employee_id', e.target.value)} placeholder="e.g., E032" className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none uppercase" />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Company Email *</label>
            <input type="email" required value={form.email} onChange={e => handleChange('email', e.target.value)} placeholder="arjun@example.com" className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none" />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Phone Number *</label>
            <input type="tel" required value={form.phone} onChange={e => handleChange('phone', e.target.value)} placeholder="+91 9876543210" className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none" />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Department *</label>
            <select value={form.department} onChange={e => handleChange('department', e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-indigo-500 outline-none">
              {['Sales', 'Delivery', 'Support', 'Consulting', 'Finance', 'HR', 'Engineering'].map(d => (
                <option key={d} value={d}>{d}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Designation *</label>
            <input type="text" required value={form.designation} onChange={e => handleChange('designation', e.target.value)} placeholder="e.g., Consultant" className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none" />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Base City</label>
            <input type="text" value={form.city} onChange={e => handleChange('city', e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none" />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Role (Admin Only)</label>
            <select value={form.role} onChange={e => handleChange('role', e.target.value)} className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-indigo-500 outline-none">
              <option value="employee">employee</option>
              <option value="auditor">auditor</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Temporary Password *</label>
            <input type="password" required minLength={6} value={form.password} onChange={e => handleChange('password', e.target.value)} placeholder="Min 6 characters" className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none" />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Confirm Password *</label>
            <input type="password" required minLength={6} value={form.confirm_password} onChange={e => handleChange('confirm_password', e.target.value)} placeholder="Re-enter password" className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 outline-none" />
          </div>
        </div>

        <div className="pt-2 flex justify-end gap-3">
          <button type="button" onClick={onCreated} className="px-4 py-2 border border-slate-300 rounded-lg text-sm text-slate-700 hover:bg-slate-50">
            View Employee Management
          </button>
          <button type="submit" disabled={loading} className="px-5 py-2 bg-indigo-600 text-white rounded-lg text-sm font-semibold hover:bg-indigo-700 disabled:opacity-50 inline-flex items-center gap-2">
            <UserPlus className="w-4 h-4" />
            {loading ? 'Creating...' : 'Create Employee'}
          </button>
        </div>
      </form>
    </div>
  );
}
